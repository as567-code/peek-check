import { check, compile, randomBars, scramble, rng, yearly } from "./check.mjs";

const ALL = ["open", "high", "low", "close", "volume"];
self.onmessage = ({ data: { id, code, seed } }) => {
  try {
    const bars = randomBars(260, seed);
    const strategy = compile(code);
    const r = check(strategy, bars, { seed });
    // For the picture: one bar, a few rewritten futures, and what the strategy does in each.
    const bar = r.peeks.length ? r.peeks[Math.floor(r.peeks.length / 2)].bar : 180;
    const random = rng(seed + 99);
    const futures = [];
    for (let i = 0; i < 60 && futures.length < 7; i++) {
      const f = scramble(bars, bar, ALL, random);
      const end = Math.min(bar + 25, 259);
      const last = f.close[end] / bars.close[bar - 1];
      if (last > 1.6 || last < 0.55) continue; // keep the chart readable
      futures.push({ close: f.close.slice(bar, end + 1), position: strategy(f)[bar] });
    }
    self.postMessage({ id, ok: true, result: { ...r, bar, futures, close: bars.close, yearly: yearly(r.base, bars.close) } });
  } catch (e) {
    self.postMessage({ id, ok: false, error: e instanceof Error ? e.message : String(e) });
  }
};
