// Simulated readers practising sight words under different schedulers.
// Word Burn runs on its real rules (public/engine.js). The comparison methods are the published flashcard procedures.
// The reader is the ACT-R memory model with activation-dependent decay (Pavlik & Anderson 2005, 2008).
// A simulation can rule out a bad scheduler. It cannot show that real children learn faster.
import * as E from "../public/engine.js";
const KEYS = E.ALLKEYS;

function rngOf(seed) { let a = seed >>> 0; const u = () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  u.n = () => Math.sqrt(-2 * Math.log(u() + 1e-12)) * Math.cos(2 * Math.PI * u()); return u; }
const Phi = z => { const x = Math.abs(z) / Math.SQRT2, t = 1 / (1 + 0.3275911 * x), e = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-x * x); return 0.5 * (1 + Math.sign(z) * e); };
const shuffle = (a, r) => { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };

// Time one card takes, the same for every method: a right read costs the read plus 1.5 s; a miss costs a 3 s wait plus 5 s of being told the word and repeating it.
const TIMEOUT = 3, AFTER_OK = 1.5, AFTER_MISS = 5, BASE = 0.6, NOISE = 0.3;

export class Reader {
  // P: { a, c, tau, s, h, F } memory parameters. The child's starting knowledge is drawn from the seed alone, so every method meets the same child.
  constructor(seed, P) {
    this.P = P; this.r = rngOf(seed); this.clock = 1e6; this.used = 0; this.it = new Map();
    const r = rngOf(seed * 7919 + 1), level = Math.min(400, Math.max(20, 150 + 60 * r.n()));
    KEYS.forEach((k, i) => {
      const known = r() < 1 / (1 + Math.exp((i - level) / 40));
      const b = known ? 2 + 0.5 * r.n() : r() < 0.2 ? -1 + 0.4 * r.n() : -Infinity;      // known well; shaky; or never learned
      this.it.set(k, { B: Math.exp(b), beta: 0.3 * r.n(), t: [], d: [] });
    });
  }
  act(k) { const it = this.it.get(k); let s = it.B; for (let i = 0; i < it.t.length; i++) s += Math.max(1, this.clock - it.t[i]) ** -it.d[i]; return s > 0 ? Math.log(s) + it.beta : -Infinity; }
  pass(sec, inSession) { this.clock += inSession ? sec : sec * this.P.h; }
  // Show a card: the child reads it or not, is told the word if not, and time passes.
  card(k) {
    const P = this.P, m = this.act(k), p = 1 / (1 + Math.exp((P.tau - m) / P.s));
    const lat = BASE + P.F * Math.exp(-m) * Math.exp(NOISE * this.r.n()), ok = this.r() < p && lat <= TIMEOUT;
    const it = this.it.get(k); it.t.push(this.clock); it.d.push(P.c * Math.exp(m) + P.a);
    const cost = ok ? lat + AFTER_OK : TIMEOUT + AFTER_MISS; this.pass(cost, true); this.used += cost;
    return { ok, lat };
  }
  // Expected words read right, and read right within `cut` seconds, if the whole list were tested now (no feedback, nothing changes).
  test(cut = 1.5) { let right = 0, instant = 0; for (const k of KEYS) { const m = this.act(k); if (m === -Infinity) continue; const p = 1 / (1 + Math.exp((this.P.tau - m) / this.P.s)); right += p; instant += p * Phi((Math.log((cut - BASE) / this.P.F) + m) / NOISE); } return { right, instant }; }
}

// ---- Word Burn, on its real rules. gate=false is the same game with the speed rule switched off (any right read counts as instant). ----
export function wordBurn(gate = true) {
  const S = E.fresh();
  return (L, budget, today) => {
    while (L.used < budget) {
      const R = E.newRound();
      for (let i = 0; i < E.ROUND && L.used < budget; i++) {
        const c = E.pick(S, R, today, L.r); if (!c) return;
        const limit = E.instantMs(S) / 1000, r = L.card(c.key);
        E.apply(S, R, c, !r.ok ? "miss" : !gate || r.lat <= limit ? "fast" : "slow", r.lat * 1000, today);
      }
    }
  };
}

// ---- The flashcard methods share how they find words to teach and how they check them the next day. ----
function intake() {
  const st = { ptr: 0, known: [], redo: [], check: [] };
  st.next = (L, budget) => {                                    // the next word to teach: one that failed its check, else the next word on the list the child cannot read within 2 s
    if (st.redo.length) return st.redo.shift();
    while (st.ptr < KEYS.length && L.used < budget) { const k = KEYS[st.ptr++], r = L.card(k); if (r.ok && r.lat <= 2) st.known.unshift(k); else return k; }
    return null;
  };
  st.recheck = (L, budget) => { const c = st.check; st.check = []; for (const k of c) { if (L.used >= budget) { st.redo.push(k); continue; } if (!L.card(k).ok) st.redo.push(k); } };
  return st;
}
// Traditional drill: a deck of 8 unknown words, cycled until each is read right 3 times running.
export function drill() {
  const st = intake();
  return (L, budget) => {
    st.recheck(L, budget); const deck = [], streak = new Map();
    for (;;) {
      while (deck.length < 8 && L.used < budget) { const k = st.next(L, budget); if (!k) break; deck.push(k); streak.set(k, 0); }
      if (!deck.length || L.used >= budget) break;
      for (const k of shuffle([...deck], L.r)) { if (L.used >= budget) break; const r = L.card(k); streak.set(k, r.ok ? streak.get(k) + 1 : 0); if (streak.get(k) >= 3) { deck.splice(deck.indexOf(k), 1); st.check.push(k); } }
    }
    st.redo.push(...deck);
  };
}
// Incremental rehearsal: one unknown word folded in among nine known ones (U K1, U K1 K2, ... U K1..K9), then it becomes the first known.
export function incremental() {
  const st = intake();
  return (L, budget) => {
    st.recheck(L, budget);
    while (L.used < budget) {
      const u = st.next(L, budget); if (!u) break; const K = st.known.slice(0, 9); let done = true;
      for (let n = 1; n <= Math.max(1, K.length) && done; n++) { L.card(u); for (let j = 0; j < n && j < K.length; j++) { if (L.used >= budget) { done = false; break; } L.card(K[j]); } }
      if (done) { st.check.push(u); st.known.unshift(u); } else st.redo.push(u);
    }
  };
}
// Strategic incremental rehearsal: unknown words only. A new word joins the deck once every word in it has been read right in one pass.
export function strategic() {
  const st = intake();
  return (L, budget) => {
    st.recheck(L, budget); const deck = [];
    while (L.used < budget) {
      const u = st.next(L, budget); if (!u) break; deck.push(u); if (deck.length > 10) st.check.push(deck.shift());
      for (let all = false; !all && L.used < budget;) { all = true; for (const k of shuffle([...deck], L.r)) { if (L.used >= budget) { all = false; break; } if (!L.card(k).ok) all = false; } }
    }
    st.check.push(...deck);
  };
}

// One child, one method: `weeks` of weekday sessions of `minutes`, then the whole list tested a week after the last session.
export function run(seed, P, make, { weeks = 8, minutes = 10 } = {}) {
  const L = new Reader(seed, P), session = make ? make() : null, DAY = 86400;
  for (let d = 0; d < weeks * 7; d++) {
    L.used = 0; if (session && d % 7 < 5) session(L, minutes * 60, 20000 + d);
    L.pass(DAY - L.used, false);
  }
  L.pass(4 * DAY, false);                                         // the last session was a Friday: 2 weekend days already passed, 4 more makes a week
  return L.test();
}
