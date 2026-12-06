// Builds dist/ from public/. The game's script files get a fingerprint in their names, and the page asks
// version.json (never cached) which fingerprint is current. So a phone that reopens the game always gets the
// newest version, with no need to remove and re-add the home-screen icon.
import fs from "node:fs"; import path from "node:path"; import crypto from "node:crypto";
const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), ".."), src = path.join(root, "public"), out = path.join(root, "dist");
const read = f => fs.readFileSync(path.join(src, f), "utf8");
const scripts = ["words.js", "engine.js", "mountain.js", "hearing.js", "game.js"];
const v = crypto.createHash("sha1").update(scripts.map(read).join("\n")).digest("hex").slice(0, 8);
fs.rmSync(out, { recursive: true, force: true }); fs.mkdirSync(out, { recursive: true });
for (const f of fs.readdirSync(src)) if (!scripts.includes(f) && f !== "index.html") fs.copyFileSync(path.join(src, f), path.join(out, f));
const named = f => f.replace(/\.js$/, "." + v + ".js");
for (const f of scripts) {
  let text = read(f);
  for (const g of scripts) text = text.split('"./' + g + '"').join('"./' + named(g) + '"');
  if (f === "game.js") { if (!text.includes('const BUILD = "dev";')) throw new Error("game.js has no BUILD line"); text = text.replace('const BUILD = "dev";', 'const BUILD = "' + v + '";');
    // The family store's address, for the app and GitHub Pages: data/store-url.txt (written once the store is first deployed), or WB_STORE.
    const urlFile = path.join(root, "data", "store-url.txt");
    const store = (process.env.WB_STORE || (fs.existsSync(urlFile) ? fs.readFileSync(urlFile, "utf8") : "")).trim();
    if (store) { if (!/^https:\/\/[a-z0-9.-]+\/?$/i.test(store)) throw new Error("WB_STORE should be like https://word-burn.example.workers.dev/"); text = text.replace('const STORE = "";', "const STORE = " + JSON.stringify(store) + ";"); } }
  fs.writeFileSync(path.join(out, named(f)), text);
}
const tag = '<script type="module" src="game.js"></script>', page = read("index.html");
if (!page.includes(tag)) throw new Error("index.html has no game script tag");
const loader = `<script type="module">
const boot = v => import("./game." + v + ".js");
let loaded = "${v}";
const current = () => fetch("version.json?t=" + Date.now(), { cache: "no-store" }).then(r => r.json()).then(j => j.v);
current().then(v => { loaded = v; return boot(v); }, () => boot(loaded));
// A phone often brings the page back from memory instead of loading it again. When it comes back, check for a
// newer version and reload, unless a round is being played.
const recheck = () => { if (document.hidden || document.getElementById("card")) return; current().then(v => { if (v !== loaded) location.reload(); }, () => {}); };
document.addEventListener("visibilitychange", recheck); addEventListener("pageshow", e => { if (e.persisted) recheck(); });
</script>`;
fs.writeFileSync(path.join(out, "index.html"), page.replace(tag, loader));
fs.writeFileSync(path.join(out, "version.json"), JSON.stringify({ v }) + "\n");
console.log("built dist/ version " + v);
