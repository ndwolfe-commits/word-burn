// Records every word in the game once with ElevenLabs, into ios/voice/, so the iPhone app speaks with a real voice.
// Run by the "Voice" workflow (Actions, Voice, Run workflow), which commits the recordings. Words already recorded with the
// same voice are skipped, so a rerun only records new words. Needs the repository secret ELEVENLABS_API_KEY.
//   node scripts/voice.mjs [--check]     --check: list what would be recorded, call nothing
import fs from "node:fs"; import path from "node:path";
import { ALLKEYS } from "../public/engine.js";

const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), ".."), dir = path.join(root, "ios", "voice");
const VOICE = process.env.VOICE_ID || "JBFqnCBsd6RMkjVDRZzb";        // ElevenLabs "George": a warm British voice. Change with the workflow's voice box.
const MODEL = process.env.VOICE_MODEL || "eleven_multilingual_v2";
const KEY = process.env.ELEVENLABS_API_KEY, check = process.argv.includes("--check");

// A file name for each word, the same on every computer: lower case, apostrophes as "_", anything else as "-".
const fileFor = w => w.toLowerCase().replace(/[’']/g, "_").replace(/[^a-z0-9_]/g, "-") + (w !== w.toLowerCase() ? "-cap" : "") + ".mp3";
{ const seen = new Map(); for (const w of ALLKEYS) { const f = fileFor(w); if (seen.has(f)) throw new Error("two words share a file name: " + seen.get(f) + ", " + w); seen.set(f, w); } }

fs.mkdirSync(dir, { recursive: true });
const manPath = path.join(dir, "voice.json");
const man = fs.existsSync(manPath) ? JSON.parse(fs.readFileSync(manPath, "utf8")) : { files: {} };
if (man.voice !== VOICE || man.model !== MODEL) { man.files = {}; }                // a new voice: record everything again
man.voice = VOICE; man.model = MODEL;

// Said on its own, a very short word can come out clipped or as a letter name; a full stop makes it a word said on its own.
const spoken = w => (w === "I" ? "I." : w.replace(/’/g, "'") + ".");
const todo = ALLKEYS.filter(w => !man.files[w] || !fs.existsSync(path.join(dir, man.files[w])));
console.log(todo.length + " of " + ALLKEYS.length + " words to record with voice " + VOICE + " (" + MODEL + ")");
if (check || !todo.length) process.exit(0);
if (!KEY) { console.error("The secret ELEVENLABS_API_KEY is missing. Add it in the repository's Settings, Secrets and variables, Actions."); process.exit(1); }

let done = 0;
for (const w of todo) {
  let tries = 0;
  for (;;) {
    const r = await fetch(`https://api.elevenlabs.io/v1/text-to-speech/${VOICE}?output_format=mp3_44100_128`, {
      method: "POST", headers: { "xi-api-key": KEY, "content-type": "application/json", accept: "audio/mpeg" },
      body: JSON.stringify({ text: spoken(w), model_id: MODEL, voice_settings: { stability: 0.7, similarity_boost: 0.8, speed: 0.9 } }),
    });
    if (r.ok) { const f = fileFor(w); fs.writeFileSync(path.join(dir, f), Buffer.from(await r.arrayBuffer())); man.files[w] = f; break; }
    const msg = (await r.text()).slice(0, 300);
    if ((r.status === 429 || r.status >= 500) && ++tries < 5) { await new Promise(res => setTimeout(res, 2000 * tries)); continue; }
    fs.writeFileSync(manPath, JSON.stringify(man, null, 1) + "\n");                  // keep what was recorded so far
    console.error(`ElevenLabs said ${r.status} for "${w}": ${msg}`); process.exit(1);
  }
  if (++done % 50 === 0) { console.log(done + " recorded"); fs.writeFileSync(manPath, JSON.stringify(man, null, 1) + "\n"); }
}
fs.writeFileSync(manPath, JSON.stringify(man, null, 1) + "\n");
console.log("recorded " + done + " words");
