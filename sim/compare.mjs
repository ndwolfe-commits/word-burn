import { run, wordBurn, drill, incremental, strategic } from "./sim.mjs";
const METHODS = { "Word Burn": () => wordBurn(true), "Word Burn, no speed rule": () => wordBurn(false), "Strategic incremental rehearsal": strategic, "Incremental rehearsal": incremental, "Traditional drill": drill };
// Memory parameters. "Published" are the values I recall from Pavlik & Anderson (2008) for adults learning vocabulary; check them against the paper before relying on them.
const BASE = { a: 0.177, c: 0.217, tau: -0.704, s: 0.255, h: 0.025, F: 1.29 };
const WORLDS = { "Published values": BASE, "Forgets faster": { ...BASE, a: 0.27 }, "Forgets more overnight": { ...BASE, h: 0.06 }, "No benefit from spacing": { ...BASE, c: 0, a: 0.3 }, "Quicker reads (speed scale 0.5)": { ...BASE, F: 0.5 }, "Quicker reads, forgets faster": { ...BASE, F: 0.5, a: 0.27 } };
const N = +process.argv[2] || 30, opt = { weeks: +process.argv[3] || 8, minutes: +process.argv[4] || 10 };
const mean = a => a.reduce((x, y) => x + y, 0) / a.length, sd = a => { const m = mean(a); return Math.sqrt(mean(a.map(x => (x - m) ** 2))); };
const out = {};
for (const [w, P] of Object.entries(WORLDS)) {
  out[w] = {};
  const base = Array.from({ length: N }, (_, i) => run(i + 1, P, null, opt));
  for (const [name, make] of Object.entries(METHODS)) {
    const g = base.map((b, i) => { const r = run(i + 1, P, make, opt); return { right: r.right - b.right, instant: r.instant - b.instant }; });
    out[w][name] = { instant: +mean(g.map(x => x.instant)).toFixed(1), instantSd: +sd(g.map(x => x.instant)).toFixed(1), right: +mean(g.map(x => x.right)).toFixed(1) };
  }
  console.log("\n" + w + "  (start: " + mean(base.map(b => b.instant)).toFixed(0) + " words instant)"); console.table(out[w]);
}
import("node:fs").then(fs => fs.writeFileSync(new URL("./results.json", import.meta.url), JSON.stringify({ children: N, ...opt, hoursOfPractice: opt.weeks * 5 * opt.minutes / 60, gains: out }, null, 1)));
