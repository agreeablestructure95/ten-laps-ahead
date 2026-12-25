const $ = (id) => document.getElementById(id), W3 = "http://www.w3.org/2000/svg";
const COMPOUND = { S: "Soft", M: "Medium", H: "Hard", I: "Intermediate", W: "Wet" };
const time = (ms, d = 1) => `${Math.floor(ms / 60000)}:${((ms % 60000) / 1000).toFixed(d).padStart(d ? 3 + d : 2, "0")}`;
const sign = (ms) => { const s = (Math.abs(ms) / 1000).toFixed(2); return s === "0.00" ? "0.00" : (ms < 0 ? "−" : "+") + s; };
const mean = (a) => a.reduce((x, y) => x + y, 0) / a.length;
let index, race, driver, lap = 20, timer = 0, geometry;

/** Rows for the running order at the end of a lap; cars a lap or more down come after. */
export function order(race, lap) {
  const on = race.order[lap - 1] ?? [], seen = new Set(on), down = [];
  for (let l = lap - 1; l >= Math.max(1, lap - 4); l--) for (const n of race.order[l - 1]) if (!seen.has(n)) {
    seen.add(n); const d = race.drivers.find((x) => x.n === n);
    if (lap - l <= 3 && (lap === race.laps || d.laps.at(-1)[0] > l || lap - l === 1)) down.push(n);
  }
  return [...on, ...down];
}
/** The last lap a driver did on the tyres they had at a lap. */
export function until(d, lap) {
  const at = new Map(d.laps.map((l) => [l[0], l])), now = at.get(lap); let l = lap;
  while (now && at.get(l + 1)?.[2] === now[2] && at.get(l + 1)[3] === now[3] + l + 1 - lap) l++;
  return l;
}
/** How the forecast made at a lap turned out, over the clean laps on the same tyres. */
export function outcome(d, lap) {
  const f = d.f[lap]; if (!f) return null;
  const at = new Map(d.laps.map((l) => [l[0], l])), end = until(d, lap), pairs = [];
  for (let k = 1; k <= f[1].length; k++) {
    const l = at.get(lap + k);
    if (!l || lap + k > end) break; // new tyres, or out of the race
    if (l[4]) pairs.push([f[1][k - 1] - l[1], f[0] - l[1], l[1] >= f[2][k - 1] && l[1] <= f[3][k - 1]]);
  }
  return pairs.length ? { n: pairs.length, model: mean(pairs.map((p) => Math.abs(p[0]))), simple: mean(pairs.map((p) => Math.abs(p[1]))), inside: pairs.filter((p) => p[2]).length } : null;
}

const el = (name, a = {}, text) => { const e = document.createElementNS(W3, name); for (const k in a) e.setAttribute(k, a[k]); if (text != null) e.textContent = text; return e; };

function draw() {
  const svg = $("chart"), w = svg.clientWidth, h = svg.clientHeight, L = 62, R = 14, T = 22, B = 30, d = driver, small = w < 620;
  svg.setAttribute("viewBox", `0 0 ${w} ${h}`); svg.replaceChildren();
  const clean = d.laps.filter((l) => l[4]), f = d.f[lap], ts = clean.map((l) => l[1]).sort((a, b) => a - b);
  if (!ts.length) return;
  const q = (p) => ts[Math.round(p * (ts.length - 1))];
  let lo = Math.min(q(0.01), ...(f ? f[2] : [])) - 250, hi = Math.max(q(0.99), ...(f ? f[3] : [])) + 250;
  // phones show the laps around the forecast; wider screens the whole race
  const from = small ? Math.max(1, Math.min(lap - 18, race.laps - 30)) : 1, to = small ? Math.min(race.laps, from + 30) : race.laps;
  const x = (l) => L + ((l - from + 0.5) / (to - from + 1)) * (w - L - R), y = (t) => T + ((t - lo) / (hi - lo)) * (h - T - B), step = x(from + 1) - x(from);
  const flip = (t) => h - B - (y(t) - T); // slower laps sit higher
  geometry = { x, step, from, to, w };
  const every = [250, 500, 1000, 2000, 5000, 10000].find((s) => (hi - lo) / s <= 7) ?? 20000;
  for (let t = Math.ceil(lo / every) * every; t < hi; t += every) svg.append(el("path", { d: `M${L} ${flip(t)}H${w - R}`, class: "grid" }), el("text", { x: L - 8, y: flip(t) + 4, "text-anchor": "end" }, time(t, every < 1000 ? (every === 250 ? 2 : 1) : 0)));
  for (let l = from === 1 ? 0 : Math.ceil(from / 5) * 5; l <= to; l += small ? 5 : 10) if (l >= from && Math.abs(l - lap) > (small ? 2 : 3)) svg.append(el("text", { x: x(l), y: h - 8, "text-anchor": "middle" }, l));
  const visible = d.laps.filter((l) => l[0] >= from && l[0] <= to);
  for (const l of visible) if (l[5]) svg.append(el("rect", { x: x(l[0]) - step / 2, y: T, width: step + 0.5, height: h - T - B, class: "slow" }));
  // tyre changes
  let last = null, labelAt = -99;
  for (const l of visible) {
    const change = last === null || l[2] !== last[2] || (l[3] ?? 0) <= (last[3] ?? 0);
    if (change) {
      if (last) svg.append(el("path", { d: `M${x(l[0]) - step / 2} ${T}V${h - B}`, class: "stop" }));
      const px = last ? x(l[0]) - step / 2 : L; if (px - labelAt > 62) { svg.append(el("text", { x: px + 4, y: T - 8, class: `t t-${l[2]}`, style: "fill:currentColor" }, COMPOUND[l[2]] ?? "")); labelAt = px; }
    }
    last = l;
  }
  if (f) {
    const n = f[1].map((_, k) => k).filter((k) => lap + k + 1 <= to), pt = (k, a) => `${x(lap + k + 1)} ${flip(a[k])}`, start = `${x(lap)} ${flip(f[0])}`;
    svg.append(el("path", { d: `M${start}L${n.map((k) => pt(k, f[3])).join("L")}L${[...n].reverse().map((k) => pt(k, f[2])).join("L")}Z`, class: "band" }));
    svg.append(el("path", { d: `M${start}H${x(lap + n.length)}`, class: "flat" }), el("path", { d: `M${start}L${n.map((k) => pt(k, f[1])).join("L")}`, class: "fline" }));
  }
  const reach = f ? Math.min(lap + f[1].length, until(d, lap)) : lap, r = Math.min(4.5, step * 0.36);
  for (const l of visible) if (l[4]) {
    if (l[1] < lo || l[1] > hi) continue;
    if (l[0] <= lap) svg.append(el("circle", { cx: x(l[0]), cy: flip(l[1]), r, class: "seen" }));
    else if (l[0] <= reach) svg.append(el("circle", { cx: x(l[0]), cy: flip(l[1]), r: Math.max(3, r), class: "later" }));
    else svg.append(el("circle", { cx: x(l[0]), cy: flip(l[1]), r: Math.max(1.5, r - 2), class: "after" }));
  }
  svg.append(el("path", { d: `M${x(lap)} ${T}V${h - B}`, class: "nowline" }), el("text", { x: x(lap), y: h - 8, "text-anchor": "middle", class: "now" }, `Lap ${lap}`));
}

function tell() {
  const d = driver, now = d.laps.find((l) => l[0] === lap), f = d.f[lap], o = outcome(d, lap);
  $("who").innerHTML = ""; $("who").append(d.code, Object.assign(document.createElement("span"), { textContent: `  ${d.team}` }));
  const say = $("say"); say.replaceChildren();
  if (!now) return void say.append("Not running at this lap.");
  if (!f) return void say.append(lap >= race.laps ? "The race is over." : `No forecast here. It needs three clean laps on dry tyres since the last stop${now[5] ? ", and the race is running slowly" : ""}.`);
  const k = f[1].length, tyre = `${COMPOUND[now[2]].toLowerCase()}s, ${now[3]} lap${now[3] === 1 ? "" : "s"} old`;
  say.append(`On ${tyre}. Forecast for lap ${lap + k}: `, Object.assign(document.createElement("b"), { textContent: time(f[1][k - 1]) }), `, ${sign(f[1][k - 1] - f[0])} s on the current pace. `);
  if (o) say.append(`What happened: over ${o.n === 1 ? "the one clean lap" : `the ${o.n} clean laps`} that followed, the forecast was off by ${(o.model / 1000).toFixed(2)} s on average. Guessing no change was off by ${(o.simple / 1000).toFixed(2)} s.`);
  else {
    const end = until(d, lap); say.append(end < d.laps.at(-1)[0] ? `They came in for new tyres on lap ${end}, before a clean lap could test it.` : "No clean laps followed.");
  }
}

function tower() {
  const rows = order(race, lap).map((n, i) => {
    const d = race.drivers.find((x) => x.n === n), l = d.laps.find((x) => x[0] === lap) ?? d.laps.findLast((x) => x[0] <= lap), f = d.f[lap], tr = document.createElement("tr"), up = f ? f[1].at(-1) - f[0] : 0;
    if (d === driver) tr.setAttribute("aria-current", "true");
    tr.style.setProperty("--team", d.colour);
    const cell = (text, c) => { const td = document.createElement("td"); td.textContent = text; if (c) td.className = c; tr.append(td); return td; };
    cell(i + 1); const b = document.createElement("button"); b.type = "button"; b.textContent = d.code; b.dataset.n = n; b.setAttribute("aria-label", `${d.code}, ${d.team}`); cell("").append(b);
    cell(`${l[2]} ${String(l[3] ?? "").padStart(2, "\u2007")}`, `t-${l[2]}`).title = COMPOUND[l[2]] ?? "";
    cell(l[1] ? time(l[1], 3) : "no time", l[1] ? "" : "none"); cell(f ? sign(up) : l[5] ? "slow" : "wait", f ? (up > 50 ? "up" : up < -50 ? "down" : "") : "none");
    tr.onclick = () => pick(n); return tr;
  });
  const held = document.activeElement?.dataset?.n; $("rows").replaceChildren(...rows); if (held) $("rows").querySelector(`[data-n="${held}"]`)?.focus({ preventScroll: true });
  $("ahead").textContent = lap >= race.laps ? "" : `By lap ${Math.min(race.laps, lap + 10)}`;
}

function show() {
  $("lap").value = lap; $("lap").style.setProperty("--at", `${((lap - 5) / (race.laps - 5)) * 100}%`); $("lapno").textContent = `${lap}/${race.laps}`; $("tip").hidden = true;
  tower(); tell(); draw(); history.replaceState(null, "", `#${race.id}/${lap}/${driver.code}`);
}
function pick(n) { driver = race.drivers.find((d) => d.n === Number(n)); show(); }
function stop() { clearInterval(timer); timer = 0; $("play").textContent = "Run the race"; }

async function open(id, at, code) {
  stop(); const r = await fetch(`data/${id}.json`); if (!r.ok) return;
  race = await r.json(); $("race").value = id; $("lap").max = race.laps; lap = Math.max(5, Math.min(race.laps, at || 20));
  driver = race.drivers.find((d) => d.code === code) ?? race.drivers.find((d) => d.n === order(race, lap).find((n) => race.drivers.find((x) => x.n === n).f[lap])) ?? race.drivers[0];
  show();
}

function hover(e) {
  if (!geometry) return; const box = $("chart").getBoundingClientRect(), l = Math.round((e.clientX - box.left - geometry.x(geometry.from)) / geometry.step) + geometry.from, tip = $("tip");
  const a = driver.laps.find((q) => q[0] === l), f = driver.f[lap], k = l - lap; if (l < geometry.from || l > geometry.to || (!a && !(f && k > 0 && k <= f[1].length))) return void (tip.hidden = true);
  const lines = [`Lap ${l}`]; if (a) lines.push(a[1] ? `Driven ${time(a[1], 3)}${a[4] ? "" : a[5] ? " (field slowed)" : " (not a clean lap)"}` : "No time recorded");
  if (f && k > 0 && k <= f[1].length) lines.push(`Forecast ${time(f[1][k - 1], 3)}`, `Range ${time(f[2][k - 1])} to ${time(f[3][k - 1])}`);
  tip.textContent = lines.join("\n"); tip.hidden = false; const px = geometry.x(l); tip.style.left = px > geometry.w / 2 ? "" : `${px + 14}px`; tip.style.right = px > geometry.w / 2 ? `${geometry.w - px + 14}px` : "";
}

function scores() {
  const r = index.results, y = r["2026"], names = [["Model", "The model"], ["Median of the last three", "No change from the last three laps"], ["Same as the last lap", "Same as the last lap"], ["Circuit history", "Tyre wear seen here in past years"], ["Continue the stint's trend", "Carry on the current trend"]];
  $("scores").innerHTML = `<thead><tr><th scope="col">Method</th><th scope="col">Next lap</th><th scope="col">5 laps on</th><th scope="col">10 laps on</th><th scope="col">All</th></tr></thead><tbody>${names.map(([k, n], i) => `<tr${i ? "" : ' class="best"'}><th scope="row">${n}</th>${[0, 4, 9].map((j) => `<td>${y.by_k[k][j].toFixed(2)}</td>`).join("")}<td>${y[k].toFixed(3)}</td></tr>`).join("")}</tbody>`;
  const best = Math.min(...names.slice(1).map(([k]) => y[k])), won = index.races.filter((q) => q.model < q.simple).length;
  $("verdict").textContent = `Yes, by a little. Over ${y.n.toLocaleString("en")} forecasts in ${y.races} races it is off by ${y.Model.toFixed(2)} s on average, against ${best.toFixed(2)} s for the best simple guess. That is ${Math.round((1 - y.Model / best) * 100)}% less error. It did better than guessing no change in ${won} of ${y.races} races. Its 8-in-10 range held ${Math.round(y.band * 100)}% of the laps.`;
  const top = Math.max(...index.races.map((q) => q.simple)), X = (v) => 6 + (v / top) * 308;
  $("races").innerHTML = `<thead><tr><th scope="col">Race</th><th scope="col">Model</th><th scope="col">No change</th><th scope="col" style="text-align:left">Error: model <span style="color:var(--cyan)">●</span>, no change ○</th></tr></thead><tbody>${index.races.map((q) => `<tr><th scope="row"><a href="#${q.id}/20/">${q.name}</a></th><td>${q.model.toFixed(2)}</td><td>${q.simple.toFixed(2)}</td><td aria-hidden="true"><svg width="320" height="16"><path d="M${X(q.model)} 8H${X(q.simple)}" stroke="#9aa0a6" stroke-width="2"/><circle cx="${X(q.simple)}" cy="8" r="4.2" fill="#000" stroke="#fff" stroke-width="1.6"/><circle cx="${X(q.model)}" cy="8" r="4.6" fill="#00e0ff" stroke="#000"/></svg></td></tr>`).join("")}</tbody>`;
}

async function start() {
  index = await (await fetch("data/index.json")).json();
  $("race").append(...index.races.map((r, i) => new Option(`${i + 1} ${r.name}`, r.id)));
  $("race").onchange = (e) => open(e.target.value, 20);
  $("lap").oninput = (e) => { stop(); lap = Number(e.target.value); show(); };
  $("play").onclick = () => { if (timer) return stop(); if (lap >= race.laps) lap = 5; $("play").textContent = "Stop"; timer = setInterval(() => { if (lap >= race.laps) return stop(); lap++; show(); }, 700); };
  $("chart").onpointermove = hover; $("chart").onpointerdown = hover; $("chart").onpointerleave = () => ($("tip").hidden = true);
  addEventListener("resize", () => race && draw());
  const go = () => { const [id, at, code] = location.hash.slice(1).split("/"); const ok = index.races.some((r) => String(r.id) === id); return open(ok ? id : 11436, ok ? Number(at) : 20, code); };
  addEventListener("hashchange", () => { go(); scrollTo({ top: 0 }); });
  scores(); await go();
}
if (typeof document !== "undefined") start();
