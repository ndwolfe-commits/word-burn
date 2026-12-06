// The app's ears and voice. One microphone channel feeds two things at once:
//  - sound levels every hundredth of a second, each with the time it was heard, so the game can time the start of speech;
//  - Apple's on-phone speech recogniser, started afresh for each word and told which word to expect.
// The game (the web page) asks with messages {cmd: "open" | "vocab" | "word" | "settle" | "say" | "sfx" | "close"} and is answered
// through window.__ears.
import AVFoundation
import Speech
import WebKit

final class Ears: NSObject, WKScriptMessageHandler, AVSpeechSynthesizerDelegate {
    weak var page: WKWebView?
    private let engine = AVAudioEngine()
    private let recognizer = SFSpeechRecognizer(locale: Locale(identifier: "en-GB"))
    private let voice = AVSpeechSynthesizer()
    private let lock = NSLock()
    private var request: SFSpeechAudioBufferRecognitionRequest?   // read on the audio thread, so guarded by `lock`
    private var task: SFSpeechRecognitionTask?
    private var requestStart: Double = 0                            // clock time (s) of the first sound given to `request`, guarded by `lock`
    private var vocab: SFSpeechLanguageModel.Configuration?          // the game's whole word list, made into a language model once
    private var vocabBusy = false
    private var tapped = false
    // Speech is made into sound here, turned up, and played through the same audio engine as the microphone,
    // because the phone's own speaking was too quiet next to the microphone (29 Nov 2026).
    private let player = AVAudioPlayerNode()
    private let playFormat = AVAudioFormat(standardFormatWithSampleRate: 22050, channels: 1)!
    private var speakingID = 0
    private let effects = AVAudioPlayerNode()                      // sound effects, on their own player so they never cut the voice

    override init() { super.init(); voice.delegate = self }

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        guard let body = message.body as? [String: Any], let cmd = body["cmd"] as? String else { return }
        switch cmd {
        case "open": open()
        case "word": listen(for: body["key"] as? String ?? "")
        case "settle": settle()
        case "vocab": prepareVocab(body["words"] as? [String] ?? [])
        case "say": say(body["text"] as? String ?? "")
        case "sfx": sfx(body["tones"] as? [[Double]] ?? [])
        case "close": close()
        default: break
        }
    }

    private func send(_ name: String, _ args: String) {
        page?.evaluateJavaScript("window.__ears&&window.__ears.\(name)(\(args))", completionHandler: nil)
    }

    private func open() {
        SFSpeechRecognizer.requestAuthorization { status in
            AVAudioApplication.requestRecordPermission { granted in
                DispatchQueue.main.async {
                    guard status == .authorized, granted else { self.send("state", "\"not allowed\""); return }
                    do { try self.start(); self.send("state", "\"on\"") } catch { self.send("state", "\"microphone failed\"") }
                }
            }
        }
    }

    private func start() throws {
        let session = AVAudioSession.sharedInstance()
        // .default, not .measurement: measurement mode made the spoken word very quiet on a real iPhone (29 Nov 2026).
        try session.setCategory(.playAndRecord, mode: .default, options: [.defaultToSpeaker])
        try? session.setPreferredIOBufferDuration(0.01)
        try session.setActive(true)
        if !tapped {
            engine.attach(player)
            engine.connect(player, to: engine.mainMixerNode, format: playFormat)
            engine.attach(effects)
            engine.connect(effects, to: engine.mainMixerNode, format: playFormat)
            let input = engine.inputNode
            input.installTap(onBus: 0, bufferSize: 512, format: input.outputFormat(forBus: 0)) { [weak self] buffer, when in
                self?.hear(buffer, when)
            }
            tapped = true
            engine.prepare()
        }
        if !engine.isRunning { try engine.start() }
        if !recorded.isEmpty { send("voice", "\"recorded words (\(recorded.count)), else the phone's voice\"") }
        else if let v = bestVoice { send("voice", "\"" + v.name.replacingOccurrences(of: "\"", with: "") + " (" + quality(v) + ")\"") }
    }

    private func quality(_ v: AVSpeechSynthesisVoice) -> String { v.quality == .premium ? "premium" : v.quality == .enhanced ? "enhanced" : "standard" }

    /// Runs on the audio thread for every chunk of sound.
    private func hear(_ buffer: AVAudioPCMBuffer, _ when: AVAudioTime) {
        let count = Int(buffer.frameLength), rate = buffer.format.sampleRate, step = max(1, Int(rate / 100))
        // Chunks can arrive late and in bursts, so each level carries the clock time at which it was heard.
        let clockNow = Date().timeIntervalSince1970, hostNow = AVAudioTime.seconds(forHostTime: mach_absolute_time())
        let began = when.isHostTimeValid ? clockNow - hostNow + AVAudioTime.seconds(forHostTime: when.hostTime) : clockNow - Double(count) / rate
        lock.lock(); let current = request; if current != nil && requestStart == 0 { requestStart = began }; lock.unlock()
        current?.append(buffer)
        guard let samples = buffer.floatChannelData?[0] else { return }
        var levels: [String] = []
        var i = 0
        while i < count {
            let n = min(step, count - i)
            var sum: Float = 0
            for j in i..<(i + n) { sum += samples[j] * samples[j] }
            levels.append(String(format: "[%.5f,%.1f]", (sum / Float(n)).squareRoot(), (began + Double(i + n) / rate) * 1000))
            i += n
        }
        let script = "window.__ears&&window.__ears.levels([" + levels.joined(separator: ",") + "])"
        DispatchQueue.main.async { self.page?.evaluateJavaScript(script, completionHandler: nil) }
    }

    private func listen(for key: String) {
        task?.cancel(); task = nil
        guard let recognizer, recognizer.isAvailable else { send("state", "\"no speech recogniser\""); return }
        let fresh = SFSpeechAudioBufferRecognitionRequest()
        fresh.shouldReportPartialResults = true
        fresh.addsPunctuation = false
        if !key.isEmpty { fresh.contextualStrings = [key] }
        if recognizer.supportsOnDeviceRecognition {
            fresh.requiresOnDeviceRecognition = true                    // the sound never leaves the phone
            if let vocab { fresh.customizedLanguageModel = vocab }      // and the recogniser leans towards the game's own words
        }
        lock.lock(); let old = request; request = fresh; requestStart = 0; lock.unlock()
        old?.endAudio()
        var mine: SFSpeechRecognitionTask?
        mine = recognizer.recognitionTask(with: fresh) { [weak self] result, _ in
            guard let self, let result else { return }
            let texts = result.transcriptions.prefix(3).map { $0.formattedString }
            // The top guess word by word, with when each word began, so the game can time the right word rather than the first sound.
            self.lock.lock(); let start = self.requestStart; self.lock.unlock()
            let segs: [[Any]] = result.bestTranscription.segments.compactMap { seg in
                guard start > 0, seg.duration > 0 else { return nil }
                return [seg.substring, (start + seg.timestamp) * 1000, seg.duration * 1000]
            }
            guard let data = try? JSONSerialization.data(withJSONObject: Array(texts)), let json = String(data: data, encoding: .utf8),
                  let segData = try? JSONSerialization.data(withJSONObject: segs), let segJson = String(data: segData, encoding: .utf8) else { return }
            let final = result.isFinal
            DispatchQueue.main.async {
                guard self.task === mine else { return }                 // a late answer about an earlier word is dropped
                self.send("text", json + "," + (final ? "true" : "false") + "," + segJson)
            }
        }
        task = mine
    }

    /// The game has heard its word: stop feeding this request so the recogniser gives its final guess, with word timings, now.
    private func settle() {
        lock.lock(); let current = request; request = nil; lock.unlock()
        current?.endAudio()
    }

    /// Make the game's word list into a custom language model on the phone (iOS 17 and later), once per launch. Until it is ready,
    /// and if anything about it fails, listening works as before with just the expected word as a hint.
    private func prepareVocab(_ words: [String]) {
        guard vocab == nil, !vocabBusy, !words.isEmpty, recognizer?.supportsOnDeviceRecognition == true else { return }
        vocabBusy = true
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent("wordburn-vocab", isDirectory: true)
        let asset = dir.appendingPathComponent("words.bin"), model = dir.appendingPathComponent("model")
        Task.detached(priority: .utility) { [weak self] in
            do {
                try? FileManager.default.removeItem(at: dir)
                try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
                var data = SFCustomLanguageModelData(locale: Locale(identifier: "en-GB"), identifier: "net.nathanwolfe.wordburn", version: "1")
                for w in words { data.insert(phraseCount: SFCustomLanguageModelData.PhraseCount(phrase: w, count: 100)) }
                try await data.export(to: asset)
                let config = SFSpeechLanguageModel.Configuration(languageModel: model)
                try await SFSpeechLanguageModel.prepareCustomLanguageModel(for: asset, clientIdentifier: "net.nathanwolfe.wordburn", configuration: config)
                await MainActor.run { self?.vocab = config; self?.vocabBusy = false; self?.send("state", "\"vocab ready\"") }
            } catch {
                let why = String(describing: error).replacingOccurrences(of: "\"", with: "'").prefix(120)
                await MainActor.run { self?.vocabBusy = false; self?.send("state", "\"vocab failed: \(why)\"") }
            }
        }
    }

    // The best British voice on this phone: a Premium or Enhanced one if it has been downloaded in Settings, else the standard one.
    private lazy var bestVoice: AVSpeechSynthesisVoice? = {
        let gb = AVSpeechSynthesisVoice.speechVoices().filter { $0.language == "en-GB" }
        return gb.first { $0.quality == .premium } ?? gb.first { $0.quality == .enhanced } ?? AVSpeechSynthesisVoice(language: "en-GB")
    }()

    // The words recorded once with ElevenLabs (scripts/voice.mjs), shipped inside the app in the "voice" folder.
    private lazy var recorded: [String: URL] = {
        guard let dir = Bundle.main.resourceURL?.appendingPathComponent("voice", isDirectory: true),
              let data = try? Data(contentsOf: dir.appendingPathComponent("voice.json")),
              let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              let files = obj["files"] as? [String: String] else { return [:] }
        return files.mapValues { dir.appendingPathComponent($0) }
    }()

    private func readRecording(_ url: URL) -> AVAudioPCMBuffer? {
        guard let file = try? AVAudioFile(forReading: url),
              let pcm = AVAudioPCMBuffer(pcmFormat: file.processingFormat, frameCapacity: AVAudioFrameCount(file.length)),
              (try? file.read(into: pcm)) != nil, pcm.frameLength > 0 else { return nil }
        return toPlayFormat(pcm)
    }

    private func say(_ text: String) {
        let line = AVSpeechUtterance(string: text)
        line.voice = bestVoice
        line.volume = 1
        line.rate = AVSpeechUtteranceDefaultSpeechRate * 0.85
        voice.stopSpeaking(at: .immediate)
        player.stop()
        speakingID += 1
        let id = speakingID
        guard engine.isRunning else { voice.speak(line); return }
        // A recorded word, if there is one; the phone's own voice for anything else.
        if let url = recorded[text], let pcm = readRecording(url) { play([pcm], id: id, fallback: line); return }
        var parts: [AVAudioPCMBuffer] = []
        voice.write(line) { [weak self] buffer in
            guard let self, let pcm = buffer as? AVAudioPCMBuffer else { return }
            if pcm.frameLength > 0 { if let f = self.toPlayFormat(pcm) { parts.append(f) }; return }
            DispatchQueue.main.async { self.play(parts, id: id, fallback: line) }   // an empty buffer marks the end
        }
    }

    // Join the pieces, bring the loudest point up to full scale, then lift the quieter parts with a gentle limiter.
    private func play(_ parts: [AVAudioPCMBuffer], id: Int, fallback: AVSpeechUtterance) {
        guard id == speakingID else { return }
        let total = parts.reduce(0) { $0 + Int($1.frameLength) }
        guard total > 0, let out = AVAudioPCMBuffer(pcmFormat: playFormat, frameCapacity: AVAudioFrameCount(total)), let dst = out.floatChannelData?[0]
        else { voice.speak(fallback); return }
        var n = 0, peak: Float = 0
        for p in parts { if let src = p.floatChannelData?[0] { for k in 0..<Int(p.frameLength) { dst[n] = src[k]; peak = max(peak, abs(src[k])); n += 1 } } }
        out.frameLength = AVAudioFrameCount(n)
        let scale: Float = peak > 0.0001 ? 1 / peak : 1, drive: Float = 2.2, norm = tanhf(drive)
        for k in 0..<n { dst[k] = tanhf(dst[k] * scale * drive) / norm * 0.97 }
        player.scheduleBuffer(out, at: nil, options: [], completionCallbackType: .dataPlayedBack) { [weak self] _ in
            DispatchQueue.main.async { if let self, id == self.speakingID { self.send("said", "") } }
        }
        player.volume = 1
        player.play()
    }

    // The game's little tunes: each tone is [frequency, start, length, loudness, shape] (shape 0 triangle, 1 sine), fading out.
    private func sfx(_ tones: [[Double]]) {
        guard engine.isRunning, !tones.isEmpty else { return }
        let rate = playFormat.sampleRate
        let seconds = tones.map { ($0.count > 2 ? $0[1] + $0[2] : 0) }.max() ?? 0
        let frames = Int(seconds * rate) + 1
        guard frames > 1, let buf = AVAudioPCMBuffer(pcmFormat: playFormat, frameCapacity: AVAudioFrameCount(frames)), let out = buf.floatChannelData?[0] else { return }
        buf.frameLength = AVAudioFrameCount(frames)
        for k in 0..<frames { out[k] = 0 }
        for t in tones where t.count >= 5 {
            let f = t[0], start = Int(t[1] * rate), n = Int(t[2] * rate), vol = Float(t[3]) * 3.5, sine = t[4] == 1
            guard n > 0 else { continue }
            for k in 0..<n where start + k < frames {
                let ph = (Double(k) / rate * f).truncatingRemainder(dividingBy: 1)
                let w = sine ? sin(2 * .pi * ph) : (ph < 0.5 ? 4 * ph - 1 : 3 - 4 * ph)
                let env = Float(pow(0.01, Double(k) / Double(n)))       // the same fade as the web version: to a hundredth over the tone
                out[start + k] += Float(w) * vol * env
            }
        }
        for k in 0..<frames { out[k] = tanhf(out[k]) }
        effects.scheduleBuffer(buf, at: nil, options: [], completionHandler: nil)
        effects.volume = 1
        if !effects.isPlaying { effects.play() }
    }

    private func toPlayFormat(_ pcm: AVAudioPCMBuffer) -> AVAudioPCMBuffer? {
        if pcm.format == playFormat { return pcm }
        guard let conv = AVAudioConverter(from: pcm.format, to: playFormat) else { return nil }
        let cap = AVAudioFrameCount(Double(pcm.frameLength) * playFormat.sampleRate / pcm.format.sampleRate) + 64
        guard let out = AVAudioPCMBuffer(pcmFormat: playFormat, frameCapacity: cap) else { return nil }
        var given = false
        conv.convert(to: out, error: nil) { _, status in
            if given { status.pointee = .endOfStream; return nil }
            given = true; status.pointee = .haveData; return pcm
        }
        return out
    }

    func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didFinish utterance: AVSpeechUtterance) {
        DispatchQueue.main.async { self.send("said", "") }
    }

    private func close() {
        task?.cancel(); task = nil
        lock.lock(); let old = request; request = nil; requestStart = 0; lock.unlock()
        old?.endAudio()
        engine.pause()
    }
}
