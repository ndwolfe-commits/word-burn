# Where Word Burn stands (6 Dec 2026)

Read this first in a new session. It records what is built, what was decided and why, and what comes next.

## Live
- iPhone app: build 10 (game v25) submitted to Apple's TestFlight beta review on 6 Dec 2026. Build 11 (game v26, below) uploaded the same evening for the internal Family group; not yet played on a phone.
- Web game v25 at https://ndwolfe-commits.github.io/word-burn/ (branch `gh-pages`, built from `main` by `scripts/build.mjs`; publish steps are in the README). v26 is not published to the web yet.
- 52 tests (`npm test`). A phone-like voice test lives outside the repo and should be rebuilt as a proper test.

## The words
- `scripts/make-words.py` builds `public/words.js` from `data/school-lists.json` (the school's sheet: Letters and Sounds high-frequency words plus the national curriculum spelling lists) and the 200 commonest English words the sheet leaves out.
- 557 reading words, commonest first; the school's 150 rare spelling words come last. Settings shows progress against the school's 507 as well.
- Frequency is from general adult English (`wordfreq`). Redoing it with a children's-book count is parked.

## How a round works
- Instant read on first sight: burned, checked once a week later, then locked. Slow or wrong: practised until read instantly three times in a row, then spaced checks.
- Words of four letters or more lead; the very short ones are a five-card sprint at the end of each round.
- After a miss: one word the reader already owns (one due its check, if any), and the reader says the missed word back.
- The last eight cards set the pace: more hard words when nearly all are instant, none on a bad day.
- A new word is held back while a look-alike is in practice.
- Hearing: exact match; or the reader's own learned way of saying it; or a near miss given the benefit of the doubt, which puts the word on a shorter leash. A different word from the list is never forgiven. These three are on probation: remove them if the first real child's record shows they never fire.

## The mountain (built in v15)
- The first screen. One step for every burned word, 707 to the summit; a camp where each set ends (100, 200, 300, 400, 500, 557). It reads the engine's counts and changes no rule.
- After a round the climber walks from where he was to where he is, lighting stones and stopping to cheer at a camp. He never walks down: if words were forgotten he simply stands lower next time.
- Words in practice show as gems on the stones ahead ("words to pick up"); ones burned in the round are collected as he passes.
- Two numbers: steps climbed and school words burned, without totals since v25 (the totals are in Settings). The small map in the corner fills up the whole mountain and counts down the steps to the next camp (added in v16: a round was too small to see on the map alone).
- `public/mountain.js` holds the path, camps and drawing; `game.js` puts it on screen. The climber is a stand-in drawn by one function, `climber()`: the child chooses the real one.
- Checked in a phone-sized Chrome on a computer (new player, part way, summit, small screen, a tapped round crossing a camp). Not yet seen on a real iPhone, and the walk has not been seen after a voice round.

## First round on a real iPhone (v15, Safari, an adult reading)
- The mountain and the walk worked. All 20 words were heard right first time, but the reader had to be close to the phone and speak clearly; the loudest levels in the record were low (0.010 to 0.025).
- Not yet known whether the weak link is the phone's dictation or the game's own voice-start line. A v17 trial switch asking the phone to turn a quiet voice up was tried on the phone and removed in v18: the sound levels were the same with it on (0.008 to 0.030), so the iPhone ignores the request. What the records do show is the phone's dictation failing on very short words said alone: "or" gave no text twice, "to" came back as "Dog". Volume is not the problem; the recogniser is. The iPhone app listens differently (it tells the recogniser which word to expect), so judge it there first.
- Wispr Flow was looked at as a replacement: its API is by approval only and runs on their servers, which breaks "the voice never leaves the phone". Not pursued.

## Fixed in v18: a whole round marked "too slow"
- Seen on a real iPhone in v17, second round in a row: the phone put the sound meter (the Web Audio context) to sleep while dictation carried on. Every word was heard, none could be timed (`peak: 0`, `onset: null` in the record), and each counted as slow.
- Now the meter is woken whenever it sleeps and checked before every word; if it will not wake, a "Keep going" tap is asked for, and failing that the round switches to tapping. A read the meter could not time is shown again, never graded.
- Still open: a word that dictation hears but whose voice never crosses the voice-start line (meter awake, voice quiet) still counts as slow. That may be the "have to sit close" complaint; the quieter-voices trial is aimed at it.

## Changed in v19, from four real rounds on an iPhone (all in `game.js`, none tried on a phone before publishing)
- First word of every round after the first got a voice but no words, twice, and counted as a miss. In the records dictation went deaf whenever the microphone was opened within 40 ms of dictation starting, and never when it was 0.7 s or more later. The microphone is now opened 0.7 s after dictation is on. As a net: a voice with no words makes dictation start afresh before "Say it again".
- The word before, settling late, could start the wrong-answer clock on the next word ("think" lost to a late "Harass"). Such a text is now ignored.
- A long word could run over the edge of the card. It is now measured and shrunk to fit.
- After a miss the game goes on to "Your turn" by itself once the phone has said the word; if the phone will not listen again without a tap, the "Now you say it" button comes back.
- The spoken voice: uses a Premium or Enhanced British voice if the phone offers one, else the phone's default as before. The real fix would be recorded words; not started.
- An adult's practice pile was swollen by the v17 all-slow round, which is why words seemed to repeat quickly.

## Fixed in v20: "never fast enough" in a noisy room
- Real round on v19: the room was about ten times louder than in earlier rounds (0.0013 to 0.0034 against 0.0001 to 0.0003) with the voice as loud as before (about 0.02). The live voice-start rule needs sound 12 times the room, so it never fired and 17 of 20 right reads counted as slow.
- Now, when words arrive and there was no live start, the start is worked out by looking back through the word's sound levels (`public/hearing.js`, tested with those numbers). The live rule is unchanged. Recreated in a test browser with a noisy sound file: v19 timed 0 of 20, v20 timed 20 of 20.
- The v19 change of opening the microphone 0.7 s after dictation held up in that round: the first word was heard first time. One round only.

## The iPhone app
- `ios/` is a thin shell: a web view showing the same game, with listening and speaking done natively (`ios/App/Ears.swift`). The page talks to it through `window.webkit.messageHandlers.ears` and `window.__ears`.
- It compiles on GitHub's Macs (`.github/workflows/ios.yml`). It has never run on a phone.
- Bundle ID agreed: `net.nathanwolfe.wordburn`.
- First upload to TestFlight succeeded on 29 Nov 2026 (build 4, version 0.1; App Store Connect name "WordBurn", Apple ID 6840564979), from `.github/workflows/testflight.yml`. Not yet installed or played on a phone.
- To upload a new build: GitHub, Actions, TestFlight, Run workflow (or push a tag starting `ios-`). It runs the tests, builds with Xcode 26, signs and uploads.
- Signing: each run makes a distribution certificate and App Store profile through the API (`scripts/signing.py`) and removes them at the end, so nothing is kept between runs. Automatic signing was tried first and needs a registered iPhone.
- Apple key: the repository secrets `ASC_KEY_ID`, `ASC_ISSUER_ID`, `ASC_KEY_P8` (team key, Admin), added by the owner on 29 Nov 2026.
- Apple warns that from April 2027 uploads need Xcode 27; the workflow picks the newest Xcode 26 or later on the build machine, so it should move up by itself once GitHub has it.

## First round in the iPhone app (29 Nov 2026, build 4)
- Worked end to end: listening, timing, the say-back after a miss without a tap.
- Problems: the spoken word was very quiet and robotic; "than" was always heard as "then" and "will" as "well", so right reads counted as misses (both pairs are in the engine's confusion GROUPS, never forgiven); one "to" timed at 1.4 s, cause unknown.
- Changed in the next build: audio mode `.default` instead of `.measurement` (suspected cause of the quiet voice), and the best installed British voice (Premium or Enhanced if downloaded). Untested on a phone.
- Decided (owner left it to Claude, 29 Nov 2026): hearing "then" for "than" or "well" for "will" (either way round) counts as a soft read (`SOUNDALIKE` in `engine.js`). Widened in v22 / build 7 to think/thank (seen in a record) and five pairs one short vowel apart (man/men, bad/bed, set/sat, and/end, went/want). Other confusion pairs stay strict; add a pair only when a real record shows the phone hearing one for the other.

## Second round in the app (29 Nov 2026, build 7): much better
- The owner said it was the best round so far. Remaining: the voice still sounds like a computer and is still too quiet at full volume; after a deliberate miss and a correct say-back, the next word was sometimes timed as slow when it was not (seen in earlier versions too). No record was pasted for that round, so the cause is not yet known.
- Build 8: speech is now made into sound by the app, brought up to full scale with a gentle limiter, and played through the same audio engine as the microphone. The record now names the voice used (`app voice`), with its quality (standard, enhanced or premium). Untested on a phone.

## Slow after a miss (v24 / build 9)
- Records from builds 4 and 7: the card straight after a miss and say-back is read about 0.15 to 0.5 s slower than usual (811, 874, 716, 756 ms against about 570; once 1055 ms, which counted as too slow). The timing itself checks out; this is the reader, the well-known slowing after an error.
- The owner's call: start the next card later rather than allow it more time. After a miss there is now an extra second ("Next one…") before the next word; the instant limit is unchanged.
- Also seen in build 7: with the audio mode changed to `.default`, sound levels are about 20 times higher (peaks 0.2 to 0.45, room about 0.002). Timing was unaffected.

## Sarra's round and changes (v25 / build 10, 29 Nov 2026)
- Sarra's round (build 9) was clean. Practice words (I'll, thanks) came back three times each, as the rules intend. The card after her miss was fast: the one-second pause looked right, one case only. The app voice was "Daniel (standard)": no Premium voice is installed on that phone.
- Owner's and Sarra's asks, done: the player is no longer shown which words will come back (the "Coming back" and "To pick up" word lists are gone; the gems and their count stay); no totals for the child ("of 707", "of 507", "Summit · 707", "Camp 2 · 200" are gone; the totals are in Settings); sound effects now play in the iPhone app (the page's own sound engine was silent there, so the app plays them). Untested on a phone.

## Agreed, not started
1. The child picks the climber for the mountain.
2. Family sync: the Worker in `src/worker.js` is written and tested locally; it needs `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` as GitHub secrets.
3. A second app, Senet (its own repository), through the same App Store pipeline.

## Dropped
- Diagnostics (made-up words, a reading profile page). A Settings list of accepted pronunciations. An across-words speech rule.

## Parked
- Spelling as a second game. A paid speech engine built for children. A model of which kinds of word trip a reader. A write-up for the school.

## Rules
- No names, school names or other personal details of any child in this repository. It is public.
- The owner is not a software engineer: plain words, click-by-click steps, say what was and was not tested.

## Simulation (30 Nov 2026)

`sim/` compares Word Burn's scheduler with the published flashcard methods on simulated readers. First run: the ranking turns on how fast a child retrieves a newly learned word, which is not yet measured. See `sim/README.md`. Next step: fit the reader model to real game records.

## First test with a young player, and the next build (6 Dec 2026)

The phone heard a child's voice well. Real reading slips were caught. The game was too lenient on about 1 card in 10.

What slipped through:
- Self-corrections given full credit (a wrong word, then the right one).
- Sounding out timed from the first sound, so a slow, sounded-out read scored as instant.
- A lower guess from the phone rescuing a wrong top guess (the app sends the top three).
- Leftover speech scored as an impossible 0.19 s read.

Next build (one TestFlight build, then beta review). The owner changed the order on 6 Dec 2026: submit build 10 for beta review first, then build these, ElevenLabs last.
1. Hearing: only the phone's top guess can pass a word (a lower guess at most makes it come back); a wrong word then the right one counts as right but slow; time runs to the start of the right word; under 0.3 s is noise. The right word said twice is fine. **Done in v26 / build 11.**
2. Cycling: a first-sight instant read is trusted with one check only for about the first 150 words on the list. Every other word needs instant reads the next day, after 3 days and after a week before it counts as known. Self-corrected, sounded-out or "close" reads count as slow. Days are days the game is played, not calendar days (owner, 6 Dec). **Done in v26 / build 11.**
3. Voice: all words pre-recorded once with ElevenLabs and built into the app. **Built; waiting on the key.** The account holder puts the key in GitHub secrets as `ELEVENLABS_API_KEY`, then Actions, Voice, Run workflow records the words and commits them; the next TestFlight build speaks with them.
4. Apple custom vocabulary for the word list. **Done in v26 / build 11** (compiles; untested on a phone).
5. Family sync (one family code per phone), so a player is the same on any phone. **App side done; waiting on Cloudflare.** Needs `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` in GitHub secrets; then the address goes in `data/store-url.txt`.
6. Submit for TestFlight beta review; share the public link with family. **Build 10 submitted 6 Dec 2026** (Waiting for review). Public link: https://testflight.apple.com/join/RAgQGfrs (group "Friends", limit 10; works once approved). Tooling: `scripts/beta.py` and the "TestFlight outside testers" workflow (status, setup, info, submit, link), copied from Senet; test information in `docs/beta-info.json`.

## App Store (13 Dec 2026)

Version 1.0 (build 16, game v30) submitted to App Store review on 13 Dec 2026: Waiting for Review.
- Listing in `docs/appstore/listing.json` (name "Word Burn", Education, free); screenshots `docs/appstore/*.png` (from the web build, 1320x2868); privacy and help pages `public/privacy.html`, `public/support.html` (live on the Cloudflare site).
- `scripts/appstore.py` and the "App Store" workflow: status, prepare, shots, eu, submit.
- Set on the website (Apple allows no API): App Privacy (name and gameplay content, app functionality, linked, no tracking; published) and the EU trader status (non-trader).
- Available everywhere except China mainland (needs a government ICP filing plus security and AI-content assessments).
- Age rating 4+; not in the Kids category (so no "for kids" wording in the listing).
- A leftover empty draft submission from a first, blocked attempt sits in App Store Connect; harmless.

## v30 (9 Dec 2026): spelling words as summit cards

Probes had leapt past the reading lists into the school spelling words (Asa met "possession", "controversy", "peculiar"), which made the edge estimate noisy and filled the comeback pile. Owner's choice (9 Dec): keep a taste of the summit without the drag.
- Probes and the edge estimate stay inside the reading lists (`SPELL`, `READ_N` in `engine.js`).
- One "summit" card a round from the spelling words, only while the round is going well; a burned one gets double fireworks.
- A missed spelling word is not in the comeback pile (it does not hold up new words); it comes back as a later summit card.

## v29 (8 Dec 2026): how to play, and joining the family from the first screen

- A 25-second demonstration plays itself before a phone's first round (and from "How to play" on the start screen): an instant read burns, a slow read comes back, a wrong read is spoken by the phone and said back. The phone's recorded voice stands in for the reader; nothing is heard or scored. Skip goes home.
- "Who's playing?" on a phone not in a family has the family code box right there. Joining a family with one player picks that player.
- Settings in a family: "Send the invite to family" opens the share sheet (or copies) with the TestFlight link and the code.

## v28 (8 Dec 2026): family sync switched on

The family store is live at https://word-burn.ndwolfe.workers.dev (Cloudflare account ndwolfe@gmail.com, KV namespace word-burn-wb-kv, created by the first deploy). Its address is in `data/store-url.txt`, so the app and the GitHub Pages copy use it.

## v27 / build 12 (8 Dec 2026), after Asa's first v26 rounds

Asa's v26 rounds: word timings and the custom vocabulary both work on his phone ("vocab ready"). Two reads passed that should not have, by the owner's judgement:
- "while" said wrong, heard as "whale" (a "close" hearing), counted right but slow. Now a "close" hearing on show is a miss: the word is spoken and said back.
- "controversy" sounded out inside one word: the phone gave one 1.95 s segment starting at 0.67 s, so it counted as fast. Now a word that takes longer than 0.7 s + 80 ms per letter to say is right but slow (`drawnOut` in `engine.js`). His fluent reads took 0.4-1.0 s.

## What v26 / build 11 changed (6 Dec 2026), all tested by `npm test` only, not on a phone

Hearing (`judge` in `engine.js`, `listen` in `game.js`, `Ears.swift`):
- The top guess must name the word, and be the word alone (said twice is fine; "um", "er" ignored). A lower guess naming it, anything else in the top guess, or a merely "close" hearing: right but slow, so the word comes back.
- The app now asks the recogniser to finish as soon as the word is heard (`settle`), and judges its final guess. If the final guess takes the word back, it is a miss.
- The app sends the top guess word by word with when each word began (Apple's segment timings). The read is timed to the start of the right word if that is later than the first sound: sounding out and false starts now count as slow. If the phone gives no timings, timing is as before.
- No voice start counts in the first 0.3 s after the word appears (live and looking back).
- A "close" read no longer teaches the game the reader's own way of saying a word; only the say-back after a miss does.

Cycling (`grade`, `playDay` in `engine.js`):
- Trusted on first sight (one check a week later): only the commonest 150 words (`TRUST`). Any other word read instantly on first sight is burned, then must be instant again after 1, 3 and 7 play days. "Known" (locked) now means stage 5 or more.
- `S.pd` counts play days; it moves on once per calendar day a round is started. Saved progress from before is converted once: each due date becomes that many play days from now.
- A simulated reader now burns about 94 words in 12 rounds rather than 100+: more checks, fewer new words. Intended.

Vocabulary: when listening opens, the page sends the whole word list; the app makes it into an on-phone custom language model (iOS 17 `SFCustomLanguageModelData`), used for every word once ready. The record shows "vocab ready" or "vocab failed: …". If it fails, listening works as before.

Family sync plumbing: the store answers the app's page (CORS). The app and the GitHub Pages copy use the address in `data/store-url.txt` (empty: Settings says sync is not switched on). The CI deploy step prints the address after the first Cloudflare deploy.

Voice plumbing: `scripts/voice.mjs` and the Voice workflow record every word (voice "George", British, `eleven_multilingual_v2`; another voice ID can be given when running it) into `ios/voice/` with `voice.json`; `Ears.swift` plays a recorded word if there is one, else the phone's voice. Only the words are spoken: the game speaks no other lines.

Held back: a children's recogniser (KeenASR, price not public) unless 1 to 4 still leave misses.
