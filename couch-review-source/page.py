# Couch Review - control Anki reviews from your phone
# Copyright (C) 2026 Couch Review contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The page shown on the phone. Self-contained, nothing is loaded from the internet."""
import base64
import hashlib

SCRIPT = r"""
"use strict";
function sha256(bytes) {
  const K = [], H = [];
  for (let n = 2; K.length < 64; n++) {
    let prime = true;
    for (let d = 2; d * d <= n; d++) if (n % d === 0) { prime = false; break; }
    if (!prime) continue;
    if (H.length < 8) H.push((Math.pow(n, 1 / 2) % 1 * 4294967296) >>> 0);
    K.push((Math.pow(n, 1 / 3) % 1 * 4294967296) >>> 0);
  }
  const len = ((bytes.length + 9 + 63) >> 6) << 6;
  const data = new Uint8Array(len);
  data.set(bytes);
  data[bytes.length] = 0x80;
  new DataView(data.buffer).setUint32(len - 4, bytes.length * 8);
  const view = new DataView(data.buffer), w = new Uint32Array(64);
  const rot = (x, n) => (x >>> n) | (x << (32 - n));
  for (let off = 0; off < len; off += 64) {
    for (let i = 0; i < 16; i++) w[i] = view.getUint32(off + i * 4);
    for (let i = 16; i < 64; i++) {
      const s0 = rot(w[i - 15], 7) ^ rot(w[i - 15], 18) ^ (w[i - 15] >>> 3);
      const s1 = rot(w[i - 2], 17) ^ rot(w[i - 2], 19) ^ (w[i - 2] >>> 10);
      w[i] = w[i - 16] + s0 + w[i - 7] + s1;
    }
    let [a, b, c, d, e, f, g, h] = H;
    for (let i = 0; i < 64; i++) {
      const t1 = (h + (rot(e, 6) ^ rot(e, 11) ^ rot(e, 25)) + ((e & f) ^ (~e & g)) + K[i] + w[i]) | 0;
      const t2 = ((rot(a, 2) ^ rot(a, 13) ^ rot(a, 22)) + ((a & b) ^ (a & c) ^ (b & c))) | 0;
      h = g; g = f; f = e; e = (d + t1) | 0; d = c; c = b; b = a; a = (t1 + t2) | 0;
    }
    [a, b, c, d, e, f, g, h].forEach((v, i) => { H[i] = (H[i] + v) >>> 0; });
  }
  const out = new Uint8Array(32);
  H.forEach((v, i) => new DataView(out.buffer).setUint32(i * 4, v));
  return out;
}
function hmacHex(key, msg) {
  const enc = new TextEncoder();
  let k = enc.encode(key);
  if (k.length > 64) k = sha256(k);
  const pad = x => { const p = new Uint8Array(64).fill(x); k.forEach((b, i) => { p[i] ^= b; }); return p; };
  const join = (a, b) => { const r = new Uint8Array(a.length + b.length); r.set(a); r.set(b, a.length); return r; };
  const mac = sha256(join(pad(0x5c), sha256(join(pad(0x36), enc.encode(msg)))));
  return Array.from(mac, b => b.toString(16).padStart(2, "0")).join("");
}

const $ = id => document.getElementById(id);
let key = location.hash.slice(1), last = 0, queue = Promise.resolve(), busy = 0;
addEventListener("hashchange", () => location.reload());

const ACTIONS = {again: "Again", hard: "Hard", good: "Good", easy: "Easy",
  undo: "Undo", replay: "Audio", none: "Nothing"};
const DIRS = {up: ["↑", "Up"], down: ["↓", "Down"], left: ["←", "Left"], right: ["→", "Right"]};
const DEFAULTS = {up: "easy", down: "hard", left: "again", right: "good"};
const SWIPE = 45, TAP = 12;
let map = Object.assign({}, DEFAULTS), current = "", start = null, flashTimer;
try {
  const saved = JSON.parse(localStorage.getItem("swipes") || "{}");
  for (const d in DIRS) if (Object.hasOwn(ACTIONS, saved[d])) map[d] = saved[d];
} catch (e) {}

function save() {
  try { localStorage.setItem("swipes", JSON.stringify(map)); } catch (e) {}
}
function render() {
  for (const d in DIRS) {
    const label = $("l-" + d);
    label.textContent = DIRS[d][0] + " " + ACTIONS[map[d]];
    label.className = "label " + map[d];
    $("s-" + d).value = map[d];
  }
}
for (const d in DIRS) {
  const row = document.createElement("label"), select = document.createElement("select");
  row.textContent = DIRS[d][0] + " " + DIRS[d][1];
  select.id = "s-" + d;
  for (const a in ACTIONS) select.add(new Option(ACTIONS[a], a));
  select.addEventListener("change", () => { map[d] = select.value; save(); render(); });
  row.append(select);
  $("choices").append(row);
}
$("gear").addEventListener("click", () => { $("settings").hidden = false; });
$("done").addEventListener("click", () => { $("settings").hidden = true; });
$("reset").addEventListener("click", () => { map = Object.assign({}, DEFAULTS); save(); render(); });
render();

function mark(dir) {
  for (const d in DIRS) $("l-" + d).classList.toggle("on", d === dir);
}
function flash(text) {
  clearTimeout(flashTimer);
  $("flash").textContent = text;
  flashTimer = setTimeout(() => { $("flash").textContent = ""; }, 500);
}
function direction(e) {
  const dx = e.clientX - start.x, dy = e.clientY - start.y;
  if (Math.hypot(dx, dy) < SWIPE) return null;
  if (Math.abs(dx) > Math.abs(dy)) return dx > 0 ? "right" : "left";
  return dy > 0 ? "down" : "up";
}
// on a question, a swipe (except Undo and Audio) only reveals the answer and never rates
function swipe(dir) {
  const action = map[dir];
  if (action === "none") return;
  const always = action === "undo" || action === "replay";
  if (!always && current !== "question" && current !== "answer") return;
  const cmd = !always && current === "question" ? "show" : action;
  flash(cmd === "show" ? "Answer" : ACTIONS[cmd]);
  send(cmd);
}
const pad = $("pad");
pad.addEventListener("pointerdown", e => {
  if (!e.isPrimary) return;
  start = {x: e.clientX, y: e.clientY, id: e.pointerId, far: 0};
  pad.setPointerCapture(e.pointerId);
});
pad.addEventListener("pointermove", e => {
  if (!start || e.pointerId !== start.id) return;
  start.far = Math.max(start.far, Math.hypot(e.clientX - start.x, e.clientY - start.y));
  mark(direction(e));
});
pad.addEventListener("pointerup", e => {
  if (!start || e.pointerId !== start.id) return;
  const dir = direction(e);
  if (dir) swipe(dir);
  else if (start.far < TAP && current === "question") send("show");
  start = null;
  mark(null);
});
pad.addEventListener("pointercancel", () => { start = null; mark(null); });

function show(state, text) {
  if (state === "wait") return;  // Anki is moving to the next card
  current = state;
  $("hint").textContent = state === "question" ? "Tap to show the answer" :
    state === "answer" ? "Swipe to answer" : "";
  pad.classList.toggle("question", state === "question");
  $("question").hidden = state !== "question";
  $("answer").hidden = state !== "answer";
  $("status").textContent = text || ({question: "Question", answer: "Answer",
    idle: "Open a deck in Anki and start reviewing"})[state] || "";
}
async function request(cmd) {
  if (!key) return show("", "Scan the QR code from Anki.");
  const n = String(last = Math.max(Date.now(), last + 1));
  const ctl = new AbortController(), timer = setTimeout(() => ctl.abort(), 5000);
  try {
    const r = await fetch("/c", {method: "POST", body: cmd, signal: ctl.signal,
      headers: {"X-N": n, "X-Sig": hmacHex(key, n + ":" + cmd)}});
    if (r.status === 403) return show("", "Pairing expired. Scan the new QR code.");
    if (!r.ok) throw new Error();
    show((await r.json()).state);
  } catch (e) {
    show("", "Lost connection to the computer.");
  } finally {
    clearTimeout(timer);
  }
}
// commands are sent one at a time so they arrive in order
function send(cmd) {
  busy++;
  queue = queue.then(() => request(cmd)).finally(() => { busy--; });
}
document.querySelectorAll("button[data-c]").forEach(
  b => b.addEventListener("click", () => send(b.dataset.c)));
setInterval(() => { if (!busy && !document.hidden) send("state"); }, 700);
function setMode(mode) {
  document.body.classList.toggle("buttons", mode === "buttons");
  for (const m of ["swipe", "buttons"]) $("m-" + m).setAttribute("aria-pressed", m === mode);
  try { localStorage.setItem("mode", mode); } catch (e) {}
}
for (const m of ["swipe", "buttons"]) $("m-" + m).addEventListener("click", () => setMode(m));
let savedMode = "swipe";
try { if (localStorage.getItem("mode") === "buttons") savedMode = "buttons"; } catch (e) {}
setMode(savedMode);
send("state");
"""

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, viewport-fit=cover">
<title>Couch Review</title>
<style>
* { box-sizing: border-box; margin: 0; }
[hidden] { display: none !important; }
html, body { height: 100%; overflow: hidden; overscroll-behavior: none;
  background: #111; color: #eee; font-family: -apple-system, sans-serif; }
body { height: 100dvh; display: flex; flex-direction: column; gap: 10px; touch-action: manipulation;
  -webkit-user-select: none; user-select: none; -webkit-touch-callout: none;
  padding: max(12px, env(safe-area-inset-top)) 12px max(12px, env(safe-area-inset-bottom)); }
header { display: grid; grid-template-columns: 44px 1fr 44px; align-items: center; gap: 8px; }
#modes { display: flex; background: #222; border-radius: 14px; padding: 3px; gap: 3px; }
#modes button { flex: 1; min-height: 38px; border-radius: 11px; font-size: 15px; background: none; color: #aaa; }
#modes button[aria-pressed="true"] { background: #444; color: #fff; }
#status { text-align: center; color: #aaa; font-size: 15px; min-height: 18px; }
#gear { width: 44px; min-height: 44px; }
#pad { flex: 1; min-height: 0; position: relative; border-radius: 20px; background: #222;
  touch-action: none; }
#pad div { position: absolute; pointer-events: none; }
.label { font-size: 18px; font-weight: 600; padding: 8px 12px; border-radius: 12px;
  background: #333; white-space: nowrap; }
.label.on { outline: 3px solid #fff; }
#pad.question .label:not(.undo):not(.replay) { opacity: .35; }
#l-up { top: 12px; left: 50%; transform: translateX(-50%); }
#l-down { bottom: 12px; left: 50%; transform: translateX(-50%); }
#l-left { left: 10px; top: 50%; transform: translateY(-50%); }
#l-right { right: 10px; top: 50%; transform: translateY(-50%); }
#flash { top: 36%; left: 0; right: 0; text-align: center; font-size: 28px; font-weight: 700; }
#hint { top: 58%; left: 0; right: 0; text-align: center; color: #888; font-size: 15px; }
button { border: 0; border-radius: 16px; font: 600 17px -apple-system, sans-serif; color: #fff;
  background: #333; min-height: 56px; -webkit-tap-highlight-color: transparent; }
button:active { filter: brightness(1.5); }
#main { min-height: 72px; display: flex; flex-direction: column; }
.row { display: flex; gap: 8px; }
.row button { flex: 1; }
#main button { min-height: 72px; }
#question button { font-size: 24px; }
.again { background: #b3261e; }
.hard { background: #a15c00; }
.good { background: #2e7d32; }
.easy { background: #1565c0; }
.label.again { background: #b3261e; }
.label.hard { background: #a15c00; }
.label.good { background: #2e7d32; }
.label.easy { background: #1565c0; }
#settings { position: fixed; inset: 0; background: #111; display: flex; flex-direction: column;
  gap: 12px; overflow: auto;
  padding: max(20px, env(safe-area-inset-top)) 16px max(16px, env(safe-area-inset-bottom)); }
#settings h1 { font-size: 22px; text-align: center; }
#choices { display: flex; flex-direction: column; gap: 12px; flex: 1; }
#choices label { display: flex; justify-content: space-between; align-items: center; font-size: 19px; }
select { font-size: 18px; min-height: 48px; width: 55%; border-radius: 12px; background: #333;
  color: #fff; border: 0; padding: 0 12px; }
#settings button { flex: none; }
body.buttons #pad, body.buttons #gear { display: none; }
body.buttons #main { flex: 1; min-height: 0; }
body.buttons #question, body.buttons #answer { flex: 1; min-height: 0; }
body.buttons #question button { font-size: 30px; }
body.buttons #answer { display: grid; grid-template-columns: repeat(3, 1fr);
  grid-template-rows: minmax(0, 1fr) 80px; }
body.buttons #answer button { min-height: 0; grid-row: 2; }
body.buttons #answer .good { grid-row: 1; grid-column: 1 / -1; font-size: 30px; }
</style>
</head>
<body>
<header>
  <span></span>
  <div id="modes">
    <button id="m-swipe">Swipe</button>
    <button id="m-buttons">Buttons</button>
  </div>
  <button id="gear" aria-label="Swipe settings">⚙</button>
</header>
<div id="status">Connecting…</div>
<div id="pad">
  <div id="l-up"></div><div id="l-down"></div><div id="l-left"></div><div id="l-right"></div>
  <div id="flash"></div><div id="hint"></div>
</div>
<div id="main">
  <div id="question" class="row" hidden><button data-c="show">Show answer</button></div>
  <div id="answer" class="row" hidden>
    <button class="again" data-c="again">Again</button>
    <button class="hard" data-c="hard">Hard</button>
    <button class="good" data-c="good">Good</button>
    <button class="easy" data-c="easy">Easy</button>
  </div>
</div>
<div class="row">
  <button data-c="undo">Undo</button>
  <button data-c="replay">Audio</button>
  <button data-c="up">▲</button>
  <button data-c="down">▼</button>
</div>
<div id="settings" hidden>
  <h1>Swipe directions</h1>
  <div id="choices"></div>
  <button id="reset">Restore defaults</button>
  <button id="done" class="good">Done</button>
</div>
<script>__SCRIPT__</script>
</body>
</html>
""".replace("__SCRIPT__", SCRIPT)

SCRIPT_HASH = base64.b64encode(hashlib.sha256(SCRIPT.encode("utf-8")).digest()).decode()
