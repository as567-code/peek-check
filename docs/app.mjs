import { EXAMPLES } from "./examples.mjs";

const $ = (id) => document.getElementById(id);
let seed = 3; // a flat random market where the first example earns close to its typical 50% a year
let id = 0;
let worker = null;
let guard = 0;
let shown = null;

function run() {
  worker?.terminate();
  clearTimeout(guard);
  id += 1;
  worker = new Worker("worker.mjs", { type: "module" });
  worker.onmessage = ({ data }) => {
    if (data.id !== id) return;
    clearTimeout(guard);
    data.ok ? show(data.result) : problem(data.error);
  };
  worker.onerror = (e) => problem(e.message || "The code could not run.");
  guard = setTimeout(() => {
    worker.terminate();
    problem("Stopped after 8 seconds. Is there a loop that never ends?");
  }, 8000);
  $("run").textContent = "Checking";
  worker.postMessage({ id, code: $("code").value, seed });
}

function set(kind, text, detail) {
  $("run").textContent = "Check it";
  $("verdict").className = `verdict ${kind}`;
  $("verdict").textContent = text;
  $("detail").textContent = detail;
}
function problem(message) {
  clearTimeout(guard);
  shown = null;
  set("bad", "This code didn't run.", message);
  $("title").textContent = "These prices are random. Does your strategy know that?";
  $("caption").textContent = "";
  for (const c of ["chart", "equity"]) surface($(c));
}

function heading(r, y) {
  const title = $("title");
  const how = "To check, rewrite the future many times. If today's position changes, the strategy was peeking.";
  if (r.found && y > 0) {
    const hero = document.createElement("span");
    hero.textContent = `${y}% a year`;
    title.replaceChildren("These prices are random. So why is this strategy making ", hero, "?");
    $("lede").textContent = "Because it looks at prices it couldn't have had yet. To catch that, rewrite the future many times. If today's position changes, the strategy was peeking.";
  } else if (r.found) {
    title.textContent = "This strategy uses prices it couldn't have had yet.";
    $("lede").textContent = `Peeking doesn't always make money, but it always makes the result meaningless. ${how}`;
  } else {
    title.textContent = "These prices are random, and this strategy plays fair.";
    $("lede").textContent = `So any profit or loss below is just luck. ${how}`;
  }
}

const word = (p) => (p > 0 ? "in" : p < 0 ? "short" : "out");
function show(r) {
  shown = r;
  if (r.unstable) {
    set("bad", "Can't check: it gives different answers on the same data.", "Remove the randomness, or fix its seed, and try again.");
  } else if (r.found) {
    const far = Math.max(...r.peeks.map((p) => p.ahead));
    const columns = [...new Set(r.peeks.flatMap((p) => p.columns))];
    const when = far === 0 ? "the same bar it trades" : far > 20 ? `${far} or more bars ahead` : `${far} bar${far === 1 ? "" : "s"} ahead`;
    set("bad", `Peeking: it sees ${when}.`, `Found at ${r.found} of ${r.tested} bars tested${columns.length ? `, through ${columns.join(", ")}` : ""}.`);
  } else {
    set("ok", "No peeking found.", `Tested ${r.tested} bars. Rewriting the future never changed a position.`);
  }
  const y = Math.round(100 * r.yearly);
  heading(r, y);
  const seen = [...new Set(r.futures.map((f) => word(f.position)))];
  $("caption").textContent = seen.length > 1
    ? `One past, ${r.futures.length} rewritten futures. At the dotted line the strategy is ${seen.join(" or ")}, depending on what happens next. It shouldn't know.`
    : `One past, ${r.futures.length} rewritten futures. At the dotted line the strategy does the same thing in all of them (${seen[0]}).`;
  draw();
}

function surface(canvas) {
  const scale = Math.min(3, devicePixelRatio || 1);
  const { width, height } = canvas.getBoundingClientRect();
  canvas.width = width * scale;
  canvas.height = height * scale;
  const c = canvas.getContext("2d");
  c.scale(scale, scale);
  return { c, width, height };
}

function draw() {
  if (!shown) return;
  const r = shown;
  {
    const { c, width, height } = surface($("chart"));
    const from = Math.max(0, r.bar - 45);
    const past = r.close.slice(from, r.bar);
    const all = [...past, ...r.futures.flatMap((f) => f.close)].map(Math.log);
    const lo = Math.min(...all), hi = Math.max(...all);
    const steps = past.length - 1 + Math.max(1, ...r.futures.map((f) => f.close.length));
    const right = width - 46;
    const x = (i) => 4 + (i / steps) * (right - 4);
    const y = (v) => height - 12 - ((Math.log(v) - lo) / (hi - lo || 1)) * (height - 26);
    const now = past.length - 1;
    c.lineJoin = "round";
    c.font = "13px Seravek, 'Segoe UI', sans-serif";
    c.textBaseline = "middle";
    const labels = [];
    for (const f of r.futures) {
      c.strokeStyle = f.position > 0 ? "#c2255c" : f.position < 0 ? "#e8590c" : "#8a94a3";
      c.lineWidth = 1.6;
      c.beginPath();
      c.moveTo(x(now), y(past[now]));
      f.close.forEach((v, i) => c.lineTo(x(now + 1 + i), y(v)));
      c.stroke();
      labels.push({ y: y(f.close[f.close.length - 1]), text: word(f.position), color: c.strokeStyle });
    }
    labels.sort((a, b) => a.y - b.y);
    labels.forEach((l, i) => { if (i) l.y = Math.max(l.y, labels[i - 1].y + 14); });
    const over = labels.length ? labels[labels.length - 1].y - (height - 8) : 0;
    labels.forEach((l) => { c.fillStyle = l.color; c.fillText(l.text, right + 6, l.y - Math.max(0, over)); });
    c.strokeStyle = "#111827";
    c.lineWidth = 2.2;
    c.beginPath();
    past.forEach((v, i) => (i ? c.lineTo(x(i), y(v)) : c.moveTo(x(i), y(v))));
    c.stroke();
    c.setLineDash([3, 4]);
    c.lineWidth = 1;
    c.beginPath();
    c.moveTo(x(now), 0);
    c.lineTo(x(now), height);
    c.stroke();
  }
  {
    const { c, width, height } = surface($("equity"));
    let v = 100, h = 100;
    const mine = [100], hold = [100];
    for (let i = 1; i < r.close.length; i++) {
      const move = r.close[i] / r.close[i - 1] - 1;
      mine.push((v *= 1 + r.base[i] * move));
      hold.push((h *= 1 + move));
    }
    const lo = Math.min(...mine, ...hold), hi = Math.max(...mine, ...hold);
    const x = (i) => 4 + (i / (mine.length - 1)) * (width - 90);
    const y = (p) => height - 10 - ((p - lo) / (hi - lo || 1)) * (height - 22);
    c.font = "13px Seravek, 'Segoe UI', sans-serif";
    c.textBaseline = "middle";
    const ends = [[hold, "#8a94a3", "prices"], [mine, r.found ? "#c2255c" : "#2b6e4f", "strategy"]];
    const at = ends.map(([p]) => y(p[p.length - 1]));
    if (Math.abs(at[0] - at[1]) < 15) at[0] = at[1] + (at[0] >= at[1] && at[1] < height - 20 ? 15 : -15);
    ends.forEach(([p, color, name], k) => {
      c.strokeStyle = c.fillStyle = color;
      c.lineWidth = 2;
      c.beginPath();
      p.forEach((q, i) => (i ? c.lineTo(x(i), y(q)) : c.moveTo(x(i), y(q))));
      c.stroke();
      c.fillText(`${name} $${p[p.length - 1].toFixed(0)}`, width - 82, at[k]);
    });
  }
}

EXAMPLES.forEach((e, i) => $("pick").append(new Option(e.name, i)));
$("pick").append(new Option("Your own", "own"));
function load() {
  const e = EXAMPLES[$("pick").value];
  $("note").textContent = e ? e.note : "Edit the code, then check it.";
  if (e) $("code").value = e.code;
  run();
}
$("pick").addEventListener("change", load);
$("code").addEventListener("input", () => { $("pick").value = "own"; $("note").textContent = "Edited. Press Check it."; });
$("run").addEventListener("click", run);
$("prices").addEventListener("click", () => { seed += 1; run(); });
addEventListener("resize", draw);
load();

const { profit, libraries } = await (await fetch("results.json")).json();
const row = (cells) => {
  const tr = document.createElement("tr");
  cells.forEach(([text, cls], i) => {
    const cell = document.createElement(i ? "td" : "th");
    if (!i) cell.scope = "row";
    cell.textContent = text;
    if (cls) cell.className = cls;
    tr.append(cell);
  });
  return tr;
};
for (const [key, label] of [["dip, default setting", "Default setting (peeks)"], ["dip, centered=False", "Centering turned off"]]) {
  const p = profit.rules[key];
  $("profit").append(row([[label], [`${(100 * p.medianYearlyReturn).toFixed(1)}%`, key.includes("default") ? "big bad" : "big"], [`${Math.round(p.shareProfitable * profit.markets)} of ${profit.markets}`]]));
}
for (const l of libraries) $("libs").append(row([[`${l.name} ${l.version}`], [String(l.checked)], [l.peeking.length ? `${l.peeking.length}: ${l.peeking.join(", ")}` : "None"]]));
