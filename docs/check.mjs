// The browser version of the same test. A strategy gets arrays (open, high, low, close, volume)
// and helper functions, and returns the position held during each bar.
export function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), a | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
export const normal = (r) => Math.sqrt(-2 * Math.log(1 - r())) * Math.cos(2 * Math.PI * r());

export function randomBars(n = 260, seed = 1, vol = 0.01) {
  const r = rng(seed);
  const b = { open: [], high: [], low: [], close: [], volume: [] };
  let last = 100;
  for (let i = 0; i < n; i++) {
    const o = last * Math.exp((normal(r) * vol) / 5);
    const c = last * Math.exp(normal(r) * vol);
    b.open.push(o);
    b.close.push(c);
    b.high.push(Math.max(o, c) * Math.exp((Math.abs(normal(r)) * vol) / 2));
    b.low.push(Math.min(o, c) * Math.exp((-Math.abs(normal(r)) * vol) / 2));
    b.volume.push(Math.round(Math.exp(10 + 0.5 * normal(r))));
    last = c;
  }
  return b;
}

const fill = (n, f) => Array.from({ length: n }, (_, i) => f(i));
export const helpers = {
  // shift(x, 1) moves values one bar later; shift(x, -1) pulls them back from the future.
  shift: (x, k) => fill(x.length, (i) => x[i - k] ?? NaN),
  mean: (x, n) => fill(x.length, (i) => (i < n - 1 ? NaN : x.slice(i - n + 1, i + 1).reduce((t, v) => t + v, 0) / n)),
  highest: (x, n) => fill(x.length, (i) => (i < n - 1 ? NaN : Math.max(...x.slice(i - n + 1, i + 1)))),
  lowest: (x, n) => fill(x.length, (i) => (i < n - 1 ? NaN : Math.min(...x.slice(i - n + 1, i + 1)))),
  average: (x) => x.reduce((t, v) => t + v, 0) / x.length,
  hold: (n, f) => fill(n, (i) => (f(i) ? 1 : 0)),
};

export function compile(code) {
  const f = new Function("bars", ...Object.keys(helpers), `"use strict";\nconst { open, high, low, close, volume } = bars;\nconst n = close.length;\n${code}`);
  return (bars) => {
    const copy = Object.fromEntries(Object.entries(bars).map(([k, v]) => [k, [...v]]));
    const out = f(copy, ...Object.values(helpers));
    if (!Array.isArray(out) || out.length !== bars.close.length) throw new Error("Return one position per bar.");
    return out.map((v) => (Number.isFinite(+v) ? +v : 0));
  };
}

export function scramble(bars, start, columns, r) {
  const out = { ...bars };
  const jump = (r() < 0.5 ? -1 : 1) * Math.exp(Math.log(0.02) + r() * Math.log(75));
  let walk = jump;
  const path = bars.close.map((_, i) => (i < start ? 1 : Math.exp((walk += 0.03 * normal(r)))));
  for (const c of columns) out[c] = bars[c].map((v, i) => (i < start ? v : v * path[i] * (columns.length > 1 ? Math.exp(0.02 * normal(r)) : 1)));
  if (columns.length === 5) {
    out.high = out.high.map((v, i) => (i < start ? v : Math.max(v, out.open[i], out.close[i])));
    out.low = out.low.map((v, i) => (i < start ? v : Math.min(v, out.open[i], out.close[i])));
  }
  return out;
}

const ALL = ["open", "high", "low", "close", "volume"];
export function check(strategy, bars, { tests = 40, tries = 4, seed = 7, detail = 10, furthest = 128 } = {}) {
  const r = rng(seed);
  const n = bars.close.length;
  const base = strategy(bars);
  if (strategy(bars).some((v, i) => v !== base[i])) return { unstable: true, base, peeks: [], tested: 0, found: 0 };
  const moved = (t, start, columns, rounds) => {
    for (let k = 0; k < rounds; k++) {
      let now;
      try {
        now = strategy(scramble(bars, start, columns, r));
      } catch {
        continue;
      }
      if (Math.abs(now[t] - base[t]) > 1e-9) return now[t];
    }
    return null;
  };
  const first = Math.floor(n / 4);
  const pick = new Set();
  const turns = base.map((v, i) => (i >= first && v !== base[i - 1] ? i : 0)).filter(Boolean);
  while (turns.length && pick.size < tests / 2) pick.add(turns.splice(Math.floor(r() * turns.length), 1)[0]);
  while (pick.size < Math.min(tests, n - first - 1)) pick.add(first + Math.floor(r() * (n - first - 1)));
  const found = [...pick].sort((a, b) => a - b).map((t) => [t, moved(t, t, ALL, tries)]).filter(([, v]) => v !== null);
  const sample = found.length <= detail ? found : Array.from({ length: detail }, (_, i) => found[Math.round((i * (found.length - 1)) / (detail - 1))]);
  const peeks = sample.map(([t, after]) => {
    let low = 0;
    let step = 1;
    while (step <= furthest && t + step < n && moved(t, t + step, ALL, tries * 2) !== null) {
      low = step;
      step *= 2;
    }
    let high = Math.min(step, n - t);
    while (high - low > 1) {
      const mid = (low + high) >> 1;
      if (moved(t, t + mid, ALL, tries * 2) !== null) low = mid;
      else high = mid;
    }
    return { bar: t, ahead: low, before: base[t], after, columns: ALL.filter((c) => moved(t, t, [c], tries * 2) !== null) };
  });
  return { base, peeks, tested: pick.size, found: found.length };
}

export function yearly(positions, close) {
  let v = 1;
  for (let i = 1; i < close.length; i++) v *= 1 + positions[i] * (close[i] / close[i - 1] - 1);
  return v ** (252 / (close.length - 1)) - 1;
}
