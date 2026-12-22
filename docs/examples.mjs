// `ahead` is the known answer: bars into the future counted from the bar being traded.
// null means clean; Infinity means it uses the whole history.
export const EXAMPLES = [
  { name: "Buy the dip (library default)", ahead: 10, note: "The Detrended Price Oscillator, computed the way one popular library does by default.",
    code: `// Detrended Price Oscillator, "centered"
const t = 11;
const trend = mean(close, 20);
const raw = shift(close, t)
  .map((c, i) => c - trend[i]);
const dpo = shift(raw, -t);   // from the future

// Buy when price is below its trend, one bar later.
return shift(dpo.map(d => d < 0 ? 1 : 0), 1);` },
  { name: "Buy the dip (fixed)", ahead: null, note: "The same rule without pulling values back from the future.",
    code: `// Detrended Price Oscillator, not centered
const t = 11;
const trend = mean(close, 20);
const dpo = shift(close, t)
  .map((c, i) => c - trend[i]);

return shift(dpo.map(d => d < 0 ? 1 : 0), 1);` },
  { name: "Z-score over all history", ahead: Infinity, note: "The average includes years that haven't happened yet.",
    code: `const avg = average(close);  // whole history
return shift(close.map(c => c < avg ? 1 : 0), 1);` },
  { name: "Trades the bar it measured", ahead: 0, note: "The signal needs today's close, but it takes today's move.",
    code: `const fast = mean(close, 5);
const slow = mean(close, 20);

// Missing: shift(..., 1)
return hold(n, i => fast[i] > slow[i]);` },
  { name: "Moving average cross", ahead: null, note: "A textbook rule, done properly.",
    code: `const fast = mean(close, 5);
const slow = mean(close, 20);
return shift(
  hold(n, i => fast[i] > slow[i]), 1);` },
  { name: "Breakout", ahead: null, note: "Compares yesterday's close with the 20 days before it.",
    code: `const top = shift(highest(high, 20), 1);
return shift(
  hold(n, i => close[i] > top[i]), 1);` },
];
