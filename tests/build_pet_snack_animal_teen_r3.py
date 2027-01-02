#!/usr/bin/env python3
"""Generator for standalone animal:teen Snack R3 prototype HTML.
R3: 1 open->close mouth cycle per bite (no continuous chewing loop),
synchronized atomically with food reduction, keeping R2's mobile-first layout.
"""

import base64
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "qa" / "pet-snack-animal-teen-r3.html"
OUT.parent.mkdir(parents=True, exist_ok=True)

ASSETS = {
    "assets/hq-growth/animal-teen.webp": "image/webp",
    "assets/hq-teen/animal-front-ears.webp": "image/webp",
    "assets/hq-teen/animal-left-ears.webp": "image/webp",
    "assets/hq-teen/animal-left-tail.webp": "image/webp",
    "assets/hq-teen/animal-back-ears.webp": "image/webp",
    "assets/hq-teen/animal-back-tail.webp": "image/webp",
    "assets/hq-teen/animal-right-ears.webp": "image/webp",
    "assets/hq-teen/animal-right-tail.webp": "image/webp",
    "assets/hq-teen/animal-half.webp": "image/webp",
    "assets/hq-teen/animal-closed.webp": "image/webp",
    "assets/hq-teen/animal-mouthClosed.webp": "image/webp",
    "assets/hq-teen/animal-mouthChew.webp": "image/webp",
    "assets/hq-teen/animal-sleep.webp": "image/webp",
    "assets/hq-teen/animal-food.svg": "image/svg+xml",
    "assets/pet-care-brush-down.svg": "image/svg+xml",
    "assets/pet-ball.svg": "image/svg+xml",
    "assets/bond30/teen/animal-front.png": "image/png",
    "assets/bond30/teen/animal-left.png": "image/png",
    "assets/bond30/teen/animal-back.png": "image/png",
    "assets/bond30/teen/animal-right.png": "image/png",
    "assets/bond30/teen/animal-sleep.png": "image/png",
}


def build():
    data_uris = {}
    for rel, mime in ASSETS.items():
        raw = (ROOT / rel).read_bytes()
        b64 = base64.b64encode(raw).decode("ascii")
        data_uris[rel] = f"data:{mime};base64,{b64}"

    teen_data_animal = {
        "base": "assets/hq-growth/animal-teen.webp",
        "dirs": {
            "front": {"ears": {"rect": [0, 0, 640, 226], "src": "assets/hq-teen/animal-front-ears.webp"}},
            "left": {
                "ears": {"rect": [0, 0, 640, 211], "src": "assets/hq-teen/animal-left-ears.webp"},
                "tail": {"rect": [380, 320, 640, 660], "src": "assets/hq-teen/animal-left-tail.webp"},
            },
            "back": {
                "ears": {"rect": [0, 0, 640, 191], "src": "assets/hq-teen/animal-back-ears.webp"},
                "tail": {"rect": [380, 320, 640, 660], "src": "assets/hq-teen/animal-back-tail.webp"},
            },
            "right": {
                "ears": {"rect": [0, 0, 640, 211], "src": "assets/hq-teen/animal-right-ears.webp"},
                "tail": {"rect": [0, 320, 260, 660], "src": "assets/hq-teen/animal-right-tail.webp"},
            },
        },
        "half": "assets/hq-teen/animal-half.webp",
        "closed": "assets/hq-teen/animal-closed.webp",
        "mouthClosed": "assets/hq-teen/animal-mouthClosed.webp",
        "mouthChew": "assets/hq-teen/animal-mouthChew.webp",
        "pose": "assets/hq-teen/animal-sleep.webp",
        "food": "assets/hq-teen/animal-food.svg",
    }

    bond30_animal = {
        "front": "assets/bond30/teen/animal-front.png",
        "left": "assets/bond30/teen/animal-left.png",
        "back": "assets/bond30/teen/animal-back.png",
        "right": "assets/bond30/teen/animal-right.png",
        "sleep": "assets/bond30/teen/animal-sleep.png",
    }

    pet_teen_css = (ROOT / "pet-teen.css").read_text(encoding="utf-8")
    for rel, uri in data_uris.items():
        pet_teen_css = pet_teen_css.replace(f"{rel}?v=0280", uri).replace(rel, uri)

    html = f"""<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>動物風中間体「おやつR3」独立試作 (animal:teen)</title>
<style>
:root {{
  --bg: #f6f4ef;
  --card: #ffffff;
  --ink: #2a312c;
  --muted: #5d6961;
  --accent: #3d7a5a;
  --border: #dfe4dd;
  --stage-bg: linear-gradient(180deg, #f3efe4 0%, #e7ece2 76%, #d5decb 76%, #ccd6c1 100%);
}}
* {{ box-sizing: border-box; }}
body {{
  margin: 0;
  padding: 12px;
  font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
  background: var(--bg);
  color: var(--ink);
  line-height: 1.45;
}}
.wrap {{ max-width: 960px; margin: 0 auto; display: flex; flex-direction: column; gap: 10px; }}
header {{
  display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline;
  gap: 6px; padding-bottom: 6px; border-bottom: 1px solid var(--border);
}}
h1 {{ font-size: 1rem; margin: 0; }}
.meta {{ font-size: 0.76rem; color: var(--muted); }}

.card {{
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 14px;
  padding: 10px 12px;
  box-shadow: 0 2px 8px rgba(0,0,0,.04);
}}
.card-head {{
  display: flex; justify-content: space-between; align-items: center;
  margin-bottom: 8px;
}}
.card-head h2 {{ font-size: 0.92rem; margin: 0; }}
.badge {{ font-size: 0.72rem; padding: 2px 8px; border-radius: 999px; background: #e8f1eb; color: #2b5c42; font-weight: 700; }}
.badge.muted {{ background: #eceee9; color: #5b635e; }}

.stage-box {{
  position: relative;
  height: 210px;
  border-radius: 12px;
  background: var(--stage-bg);
  border: 1px solid #d7ded2;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
}}
@media (max-width: 600px) {{
  body {{ padding: 8px; }}
  .stage-box {{ height: 192px; }}
}}
.pet-stage {{
  position: relative;
  width: 160px;
  height: 180px;
  display: flex;
  align-items: center;
  justify-content: center;
}}
.pet-character {{
  position: relative;
  width: 160px;
  height: 180px;
  display: inline-block;
}}
.pet-illustration {{
  position: relative;
  width: 160px;
  height: 180px;
  display: block;
}}
.pet-stage .pet-character.pet-mood-play .pet-illustration {{
  animation: pet24-play .65s ease-in-out 2 !important;
}}
@keyframes pet24-play {{
  0%,100%{{transform:translateY(0)}}
  45%{{transform:translateY(-7px)}}
}}
@media(prefers-reduced-motion:reduce){{
  .pet-stage .pet-character.pet-mood-play .pet-illustration{{
    animation:none!important;
    transform:none!important;
  }}
}}

/* Adopted pet-teen.css */
{pet_teen_css}

/* R3 Teen Meal Host (reusable for snack / fruit / feast) */
.pet-character .teen-live .teen-meal-prop {{
  display: none;
  position: absolute;
  left: 39.5%;
  top: 50.5%;
  width: 21%;
  aspect-ratio: 1;
  pointer-events: none;
  z-index: 6;
  transform-origin: 50% 60%;
}}
.pet-character .teen-live .teen-meal-prop svg {{
  width: 100%;
  height: 100%;
  display: block;
  overflow: visible;
  filter: drop-shadow(0 1px 2px rgba(40,30,20,.22));
}}
.pet-character .teen-live[data-species="animal"][data-action="snack"][data-meal-phase="offer"] .teen-meal-prop,
.pet-character .teen-live[data-species="animal"][data-action="snack"][data-meal-phase^="bite-"] .teen-meal-prop {{
  display: block;
}}
.pet-character .teen-live[data-species="animal"][data-action="snack"][data-meal-phase="offer"] .teen-meal-prop {{
  animation: teen-snack-offer var(--meal-offer-dur, 480ms) ease-out both;
}}
.pet-character .teen-live[data-species="animal"][data-action="snack"][data-meal-phase^="bite-"] .teen-meal-prop {{
  animation: teen-snack-bite-once var(--meal-bite-dur, 560ms) ease-in-out both;
}}
.pet-character .teen-live[data-species="animal"][data-action="snack"][data-meal-phase^="bite-"] canvas {{
  animation: teen-snack-head-chomp var(--meal-bite-dur, 560ms) ease-in-out both;
}}
.pet-character .teen-live[data-species="animal"][data-action="snack"][data-meal-phase="happy"] canvas {{
  animation: teen-snack-happy var(--meal-happy-dur, 1050ms) ease-in-out both;
}}
.teen-meal-heart {{
  display: none;
  position: absolute;
  left: 74%;
  top: 23%;
  color: #c85d76;
  text-shadow: 0 1px 2px #fff;
  font-size: 16px;
  font-weight: 700;
  z-index: 9;
  pointer-events: none;
}}
.pet-character .teen-live[data-species="animal"][data-action="snack"][data-meal-phase="happy"] .teen-meal-heart {{
  display: block;
  animation: teen-meal-heart-float var(--meal-happy-dur, 1050ms) ease-out both;
}}
@keyframes teen-snack-offer {{
  0% {{ transform: translateY(34px) scale(.86); opacity: 0; }}
  40% {{ transform: translateY(10px) scale(1.04); opacity: 1; }}
  100% {{ transform: translateY(0) scale(1); opacity: 1; }}
}}
@keyframes teen-snack-bite-once {{
  0%, 100% {{ transform: translateY(0) scale(1); }}
  42% {{ transform: translateY(-3px) scale(.96); }}
}}
@keyframes teen-snack-head-chomp {{
  0%, 100% {{ transform: translateY(0); }}
  43% {{ transform: translateY(2px); }}
}}
@keyframes teen-snack-happy {{
  0%, 100% {{ transform: translateY(0) scale(1); }}
  28% {{ transform: translateY(-4px) scale(1.015, 1.02); }}
  58% {{ transform: translateY(1px) scale(1.01, .992); }}
}}
@keyframes teen-meal-heart-float {{
  0% {{ opacity: 0; transform: translateY(8px) scale(.8); }}
  20% {{ opacity: 1; transform: translateY(0) scale(1.08); }}
  80% {{ opacity: 1; transform: translateY(-10px) scale(1); }}
  100% {{ opacity: 0; transform: translateY(-15px) scale(.92); }}
}}
html.sim-reduced .pet-character .teen-live,
html.sim-reduced .pet-character .teen-live *,
html.sim-reduced .pet-character[data-growth=teen] .pet-sleep-zzz {{
  animation: none !important;
  transform: none !important;
  translate: none !important;
  rotate: none !important;
}}
@media (prefers-reduced-motion: reduce) {{
  .pet-character .teen-live[data-species="animal"][data-action="snack"] *,
  .pet-character .teen-live[data-species="animal"][data-action="snack"] canvas {{
    animation: none !important;
    transform: none !important;
  }}
}}

/* Primary Controls directly below stage (preserved R2 layout) */
.primary-controls {{
  margin-top: 8px;
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
}}
.primary-controls .btn-main {{
  flex: 1 1 140px;
  min-height: 40px;
  font-size: 0.92rem;
}}
button {{
  border: 1px solid #c9d2c9;
  background: #f8faf7;
  color: var(--ink);
  padding: 6px 10px;
  border-radius: 8px;
  font-size: 0.8rem;
  cursor: pointer;
  min-height: 34px;
}}
button:hover {{ background: #eef3ed; }}
button.primary {{ background: var(--accent); color: #fff; border-color: var(--accent); font-weight: 700; }}
button.primary:hover {{ background: #316449; }}
button.active {{ background: #dfeede; border-color: #4c8c69; font-weight: 700; }}

details.panel {{
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 8px 12px;
}}
details.panel summary {{
  cursor: pointer;
  font-size: 0.85rem;
  font-weight: 700;
  color: var(--ink);
  list-style: none;
  display: flex;
  justify-content: space-between;
  align-items: center;
}}
details.panel summary::after {{
  content: "＋";
  color: var(--muted);
  font-weight: 700;
}}
details.panel[open] summary::after {{
  content: "－";
}}
.panel-body {{ margin-top: 10px; }}
.row {{ display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin-bottom: 8px; }}
.row:last-child {{ margin-bottom: 0; }}
.label {{ font-size: 0.78rem; font-weight: 700; min-width: 84px; color: var(--muted); }}

.status-bar {{
  margin-top: 8px;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 0.75rem;
  background: #f2f5f1;
  padding: 6px 8px;
  border-radius: 8px;
  border: 1px solid var(--border);
  display: flex; flex-wrap: wrap; gap: 10px;
}}
.spec-note {{
  margin-top: 8px;
  font-size: 0.76rem;
  color: var(--muted);
}}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1>動物風中間体「おやつR3」独立試作 (<code>animal:teen</code>)</h1>
    <div class="meta">基準: v0.2.99 (<code>5388f82</code>) / R2起点 (<code>3a2c76f</code>) / Lv3 / +2</div>
  </header>

  <section class="card" id="mainProtoCard">
    <div class="card-head">
      <h2>試作 R3: おやつ (<code>snack</code>)</h2>
      <span class="badge" id="protoPhaseBadge">idle</span>
    </div>
    <div class="stage-box">
      <div class="pet-stage" id="protoStage">
        <div id="petAvatar">
          <span class="pet-character pet-mood-idle" data-type="animal" data-growth="teen" data-bond="friendly" data-trait="gentle" data-bond30="off" data-facing="front" role="img" aria-label="animal teen prototype">
            <span class="pet-illustration"></span>
            <span class="pet-sleep-zzz" aria-hidden="true">Zzz</span>
          </span>
        </div>
      </div>
    </div>

    <div class="primary-controls" id="primaryControls">
      <button class="primary btn-main" id="btnPlaySnack">おやつを再生</button>
      <button id="btnStopReset">停止</button>
      <button id="btnSpeedNormal" class="active">通常 1.0x</button>
      <button id="btnSpeedFast">短縮 0.4x</button>
      <button id="btnBond30">30日装飾: OFF</button>
    </div>
  </section>

  <details class="panel" id="auxControlsDetails">
    <summary>補助操作（4方向・省モーション・既存演出・睡眠）</summary>
    <div class="panel-body">
      <div class="row">
        <span class="label">開始向き</span>
        <button data-dir="front" class="active">front</button>
        <button data-dir="left">left</button>
        <button data-dir="back">back</button>
        <button data-dir="right">right</button>
        <button id="btnReduced">reduced: OFF</button>
      </div>
      <div class="row">
        <span class="label">既存演出</span>
        <button data-existing="feed">ごはん</button>
        <button data-existing="pet">なでる</button>
        <button data-existing="rest">見守る</button>
        <button data-existing="brush">お手入れ</button>
        <button data-existing="ball">ボール</button>
        <button id="btnSleep">睡眠 / 起床</button>
      </div>
      <div class="status-bar" id="protoStatus">
        <span>action: <strong id="stAction">idle</strong></span>
        <span>phase: <strong id="stPhase">-</strong></span>
        <span>facing: <strong id="stFacing">front</strong></span>
        <span>mouth: <strong id="stMouth">-</strong></span>
        <span>face: <strong id="stFace">-</strong></span>
        <span>bond30: <strong id="stBond30">off</strong></span>
      </div>
    </div>
  </details>

  <details class="panel" id="compareDetails">
    <summary>現行比較 (v0.2.99 <code>teenAction=''</code>) ＆ 試作注記</summary>
    <div class="panel-body">
      <div class="card-head">
        <h2>現行比較: v0.2.99 (<code>idle fallback</code>)</h2>
        <span class="badge muted" id="legacyPhaseBadge">idle fallback</span>
      </div>
      <div class="stage-box">
        <div class="pet-stage" id="legacyStage">
          <div id="legacyAvatar">
            <span class="pet-character pet-mood-idle" data-type="animal" data-growth="teen" data-bond="friendly" data-trait="gentle" data-bond30="off" data-facing="front" role="img" aria-label="animal teen legacy">
              <span class="pet-illustration"></span>
              <span class="pet-sleep-zzz" aria-hidden="true">Zzz</span>
            </span>
          </div>
        </div>
      </div>
      <div class="spec-note">
        ※ R3仕様: 1口につき1回のみ開口→閉口し、食べ物が減る瞬間と閉口を完全同期させています（連続咀嚼ループ廃止）。<br>
        ※ 2口目も同様に開口→閉口＋完食後、自然な間を経て満足表情から待機状態へ復帰します。<br>
        ※ 試作UIの短縮速度・比較表示・手動向変更は検証用であり、本体統合時には持ち込みません。
      </div>
    </div>
  </details>
</div>

<script>
(function(global) {{
'use strict';

const DATA_URIS = {json.dumps(data_uris, ensure_ascii=False)};
const TEEN_DATA_ANIMAL = {json.dumps(teen_data_animal, ensure_ascii=False)};
const BOND30_ANIMAL = {json.dumps(bond30_animal, ensure_ascii=False)};

// Reusable Meal R3 prop definition (only 'snack' implemented in this prototype)
const TEEN_MEAL_R3_PROPS = {{
  snack: {{
    svg: "<g stroke='#9b5c34' stroke-width='1.2' stroke-linejoin='round'><path fill='#f5c678' d='M12 3.2c1.6 0 2.7 1.3 3.3 2.5 1.3-.3 2.9.2 3.5 1.6.6 1.3-.1 2.8-1 3.7.9.9 1.6 2.4 1 3.7-.6 1.4-2.2 1.9-3.5 1.6-.6 1.2-1.7 2.5-3.3 2.5s-2.7-1.3-3.3-2.5c-1.3.3-2.9-.2-3.5-1.6-.6-1.3.1-2.8 1-3.7-.9-.9-1.6-2.4-1-3.7.6-1.4 2.2-1.9 3.5-1.6.6-1.2 1.7-2.5 3.3-2.5z'/><circle cx='12' cy='12' r='3.4' fill='#eb88a4' stroke='#a64c6a' stroke-width='1'/><circle cx='10.9' cy='10.9' r='1' fill='#ffd4e2' stroke='none'/></g>",
    view: '0 0 24 24',
    bites: 2,
    offerMs: 480,
    biteOpenMs: 240,
    biteCloseMs: 320,
    happyMs: 1050
  }}
}};

const dirs = ['front', 'left', 'back', 'right'];
const media = global.matchMedia('(prefers-reduced-motion: reduce)');
let simReduced = false;
function isReduced() {{ return media.matches || simReduced; }}

function loadImg(url) {{
  return new Promise((resolve, reject) => {{
    const im = new Image();
    im.onload = () => resolve(im);
    im.onerror = () => reject(new Error(url));
    im.src = DATA_URIS[url] || url;
  }});
}}

function collectSources(d) {{
  const res = new Set();
  (function walk(v) {{
    if (typeof v === 'string' && v.startsWith('assets/')) res.add(v);
    else if (v && typeof v === 'object') Object.values(v).forEach(walk);
  }})(d);
  return [...res];
}}

function renderTeenMealProp(layer, id) {{
  const spec = TEEN_MEAL_R3_PROPS[id];
  const host = layer?.querySelector('.teen-meal-prop');
  if (!spec || !host) return;
  const maskId = 'teenMealBiteMask_' + (layer.dataset.hostId || 'proto');
  host.innerHTML = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="' + spec.view + '" aria-hidden="true"><defs><mask id="' + maskId + '" maskUnits="userSpaceOnUse" x="0" y="0" width="32" height="32"><rect width="32" height="32" fill="white"/><g class="pet-meal-holes" fill="black"></g></mask></defs><g class="pet-meal-shape" mask="url(#' + maskId + ')">' + spec.svg + '</g></svg>';
}}

function applyTeenMealBite(layer, id, biteIndex) {{
  const spec = TEEN_MEAL_R3_PROPS[id];
  const host = layer?.querySelector('.teen-meal-prop');
  if (!spec || !host) return;
  const holes = host.querySelector('.pet-meal-holes');
  const shape = host.querySelector('.pet-meal-shape');
  if (!holes || !shape) return;
  holes.innerHTML = Array.from({{length: biteIndex}}, (_, j) =>
    '<circle cx="' + (7 + j * 5) + '" cy="' + (8 + j * 3) + '" r="' + (7 + j * 3) + '"/>'
  ).join('');
  if (biteIndex >= spec.bites) {{
    shape.style.visibility = 'hidden';
  }}
}}

function clearTeenMealHost(layer) {{
  const host = layer?.querySelector('.teen-meal-prop');
  if (host) host.innerHTML = '';
}}

function createRenderer(rootEl, hostId, onTelemetry) {{
  let target = null, layer = null, read = null, timer = 0, generation = 0;
  let last = '', phaseStart = 0, nextBlink = 0, blinkAt = -1, actionKey = '';
  let loaded = null, loadedOv = null;

  const assetPromise = Promise.all(collectSources(TEEN_DATA_ANIMAL).map(async p => [p, await loadImg(p)])).then(Object.fromEntries);
  const ovPromise = Promise.all(Object.entries(BOND30_ANIMAL).map(async ([k, u]) => [k, await loadImg(u)])).then(Object.fromEntries);

  function halt() {{ clearTimeout(timer); timer = 0; }}
  function available() {{ return target?.isConnected && layer?.isConnected && !document.hidden && !!read?.(); }}

  function mount(ch, getState) {{
    const art = ch?.querySelector('.pet-illustration');
    if (!art) return;
    target = ch;
    read = getState;
    const token = ++generation;
    layer = document.createElement('span');
    layer.className = 'teen-live';
    layer.dataset.hostId = hostId;
    layer.dataset.species = 'animal';
    layer.dataset.action = 'idle';
    layer.innerHTML = '<canvas width="640" height="720" aria-hidden="true"></canvas>'
      + '<span class="teen-ball-shadow"></span><span class="teen-ball"></span><span class="teen-ball-heart">♥</span>'
      + '<span class="teen-brush-prop"></span><span class="teen-brush-heart">♥</span>'
      + '<span class="teen-animal-food"></span>'
      + '<span class="teen-meal-prop" aria-hidden="true"></span>'
      + '<span class="teen-meal-heart" aria-hidden="true">♥</span>';
    layer.hidden = true;
    art.append(layer);
    phaseStart = performance.now();
    nextBlink = phaseStart + 3000 + Math.random() * 2000;
    blinkAt = -1;
    Promise.all([assetPromise, ovPromise]).then(([img, ov]) => {{
      if (token !== generation || !layer?.isConnected) return;
      loaded = img;
      loadedOv = ov;
      layer.hidden = false;
      art.dataset.teenLive = 'true';
      refresh();
    }});
  }}

  function refresh() {{ halt(); if (!available() || !loaded) return; draw(); }}

  function draw() {{
    if (!available() || !loaded) {{ halt(); return; }}
    const s = read(), d = TEEN_DATA_ANIMAL, c = layer.querySelector('canvas'), ctx = c.getContext('2d');
    const now = performance.now(), reduced = isReduced();
    const action = s.action || '', mealPhase = s.mealPhase || '', biteSub = s.biteSub || '', sleep = s.sleep?.state || '';
    const elapsed = sleep === 'drowsy' ? 3600 - s.sleep.remaining : sleep === 'wake' ? 750 - s.sleep.remaining : 0;
    const t = Math.max(0, now - s.started);
    const aKey = [action, s.sequence, sleep].join(':');

    if (aKey !== actionKey) {{
      actionKey = aKey;
      last = '';
      layer.dataset.action = 'none';
      delete layer.dataset.sleep;
      void layer.offsetWidth;
      layer.dataset.action = action || (!sleep ? 'idle' : 'none');
      if (sleep) layer.dataset.sleep = sleep; else delete layer.dataset.sleep;
      target.toggleAttribute('data-teen-action', !!action);
      layer.style.setProperty('--teen-delay', '-' + Math.max(0, action ? t : sleep === 'drowsy' ? elapsed : 0) + 'ms');
      phaseStart = now;
      nextBlink = now + 3000 + Math.random() * 2000;
      blinkAt = -1;
    }}
    if (mealPhase) layer.dataset.mealPhase = mealPhase;
    else delete layer.dataset.mealPhase;

    layer.dataset.paused = String(!!s.sleep?.paused);
    let direction = action || sleep ? 'front' : target.dataset.facing || 'front';
    let f = -1, m = -1, ear = 0, tail = 0, mouth = '', offer = false, heart = false, pose = false;
    const img = n => loaded[n];
    const base = () => {{
      ctx.clearRect(0, 0, 640, 720);
      ctx.drawImage(img(d.base), Math.max(0, dirs.indexOf(direction)) * 640, 0, 640, 720, 0, 0, 640, 720);
    }};
    const patch = (p, i) => {{
      if (!p || i < 0) return;
      const [x, y, x1, y1] = p.rect, w = x1 - x, h = y1 - y;
      ctx.clearRect(x, y, w, h);
      ctx.drawImage(img(p.src), w * i, 0, w, h, x, y, w, h);
    }};

    if (sleep) {{
      f = sleep === 'sleep' ? 2 : sleep === 'drowsy' ? (reduced ? 2 : elapsed < 650 ? -1 : elapsed < 1260 ? 0 : elapsed < 1690 ? 2 : elapsed < 2200 ? 1 : 2) : (reduced ? -1 : elapsed < 260 ? 2 : elapsed < 560 ? 0 : -1);
      pose = !!d.pose && (sleep === 'sleep' || (sleep === 'wake' && elapsed < 230 && !reduced));
      mouth = sleep === 'wake' && f < 0 ? '' : 'closed';
    }} else if (action === 'ball') {{
      const p = t / 40, [r, l] = [56.275, 59.775];
      direction = dirs[reduced ? 3 : p < 6.125 ? 0 : p < r ? 3 : p < l ? 0 : p < 87.5 ? 1 : 0];
    }} else if (action === 'snack') {{
      // R3: 1 open -> close cycle per bite, synchronized with food reduction (no chewing loop).
      if (mealPhase === 'offer') {{
        f = -1;
        mouth = 'closed';
      }} else if (mealPhase.startsWith('bite-')) {{
        f = 0; // soft enjoying half-closed eyes
        mouth = reduced ? 'closed' : (biteSub === 'open' ? 'open' : 'closed');
      }} else if (mealPhase === 'happy') {{
        f = 2; // closed happy eyes
        mouth = 'closed';
      }} else {{
        f = -1;
        mouth = 'closed';
      }}
    }} else if (action) {{
      if (action === 'feed') {{
        offer = !reduced && t < 480;
        mouth = offer ? '' : !reduced && t >= 650 && Math.floor((t - 650) / 160) % 2 === 0 && t < 1450 ? 'chew' : 'closed';
      }} else if (action === 'brush') {{
        f = reduced ? 2 : t < 468 ? 0 : t < 1976 ? 2 : t < 2340 ? 0 : -1;
        mouth = 'closed';
      }} else {{
        f = reduced ? 2 : action === 'pet' ? (t < 300 ? 0 : t < 1280 ? 2 : t < 1450 ? 0 : -1) : (t < 610 ? 0 : t < 2530 ? 2 : t < 2800 ? 0 : -1);
        mouth = 'closed';
      }}
      heart = action === 'pet' && !reduced && t > 190 && t < 1550;
    }} else if (!reduced) {{
      const p = (now - phaseStart) / 1000, parts = d.dirs[direction];
      const ph = p % 4.8;
      ear = ph < .85 ? Math.round(4 * Math.sin(Math.PI * ph / .85)) : 0;
      if (parts.tail) tail = direction === 'back' ? Math.round(4 * Math.sin(p * 2 * Math.PI / 2.8)) : Math.round(4 * (1 - Math.cos(p * 2 * Math.PI / 2.6)) / 2);
      if (direction === 'front') {{
        if (blinkAt < 0 && now >= nextBlink) blinkAt = now;
        const e = blinkAt < 0 ? -1 : now - blinkAt;
        f = e < 0 ? -1 : (e < 70 ? 0 : e < 185 ? 2 : e < 255 ? 0 : -1);
        if (e >= 255) {{ blinkAt = -1; nextBlink = now + 3000 + Math.random() * 2000; }}
      }}
    }}

    const eq = !!s.bond30Equipped, ovKey = pose ? 'sleep' : direction;
    const ovImg = eq && loadedOv ? (loadedOv[ovKey] || (pose ? loadedOv.front : null)) : null;
    const key = [direction, f, m, ear, tail, mouth, pose, action, mealPhase, biteSub, eq, !!ovImg, ovKey, offer ? Math.floor(t / 25) : '', heart ? Math.floor(t / 25) : ''].join(':');

    if (key !== last) {{
      last = key;
      if (pose) {{
        ctx.clearRect(0, 0, 640, 720);
        ctx.drawImage(img(d.pose), 0, 0, 640, 720);
      }} else {{
        base();
        const parts = d.dirs[direction];
        patch(parts.ears, ear - 1);
        if (tail !== 0) patch(parts.tail, direction === 'back' ? (tail < 0 ? tail + 4 : tail + 3) : tail - 1);
        if (direction === 'front' && f >= 0) ctx.drawImage(img(f === 2 ? d.closed : d.half), 0, 0);
        if (mouth === 'chew' || mouth === 'closed') {{
          ctx.drawImage(img(mouth === 'chew' ? d.mouthChew : d.mouthClosed), 0, 0);
        }}
        if (heart) {{
          const p = (t - 190) / 1360;
          ctx.save();
          ctx.globalAlpha = Math.min(1, p * 6, (1 - p) * 3);
          ctx.font = '60px sans-serif';
          ctx.fillStyle = '#c85d76';
          ctx.fillText('♥', 500, 200 - 50 * p);
          ctx.restore();
        }}
      }}
      if (ovImg) ctx.drawImage(ovImg, 0, 0, 640, 720);
    }}

    layer.dataset.offer = String(offer);
    layer.dataset.bond30 = ovImg ? 'on' : 'off';
    c.dataset.direction = direction;
    c.dataset.face = String(f);
    c.dataset.mouth = mouth;
    c.dataset.sleepPose = String(pose);

    if (onTelemetry) {{
      onTelemetry({{ action: action || 'idle', mealPhase: mealPhase || '-', direction, mouth: mouth || '-', face: String(f), bond30: ovImg ? 'on' : 'off' }});
    }}

    if (!s.sleep?.paused && sleep !== 'sleep' && (!reduced || !!action || !!sleep)) {{
      timer = setTimeout(draw, action || sleep ? 25 : 70);
    }}
  }}

  return {{
    mount,
    refresh,
    getLayer: () => layer,
    getTarget: () => target,
    isRunning: () => !!timer
  }};
}}

let speedFactor = 1.0;
let baseFacing = 'front';
let bond30 = false;
let sleepMode = false;
let sleepState = '';
let sleepRemaining = 0;
let mouthTransitionLog = [];

let protoState = {{
  action: '',
  mealPhase: '',
  biteSub: '',
  started: 0,
  phaseStarted: 0,
  sequence: 0,
  timers: []
}};
let legacyState = {{
  action: '',
  started: 0,
  sequence: 0,
  timer: 0
}};

const protoChar = document.querySelector('#petAvatar .pet-character');
const legacyChar = document.querySelector('#legacyAvatar .pet-character');

let lastLoggedMouth = '';
const protoRenderer = createRenderer(protoChar, 'proto', info => {{
  document.getElementById('stAction').textContent = info.action;
  document.getElementById('stPhase').textContent = info.mealPhase;
  document.getElementById('stFacing').textContent = info.direction;
  document.getElementById('stMouth').textContent = info.mouth;
  document.getElementById('stFace').textContent = info.face;
  document.getElementById('stBond30').textContent = info.bond30;
  if (protoState.action === 'snack' && info.mouth !== lastLoggedMouth) {{
    lastLoggedMouth = info.mouth;
    mouthTransitionLog.push({{
      mealPhase: protoState.mealPhase,
      biteSub: protoState.biteSub,
      mouth: info.mouth,
      holeCount: protoRenderer.getLayer()?.querySelectorAll('.pet-meal-holes circle').length || 0,
      shapeVisibility: protoRenderer.getLayer()?.querySelector('.pet-meal-shape')?.style.visibility || ''
    }});
  }}
}});
const legacyRenderer = createRenderer(legacyChar, 'legacy', null);

function getProtoState() {{
  return {{
    action: protoState.action,
    mealPhase: protoState.mealPhase,
    biteSub: protoState.biteSub,
    started: protoState.started,
    phaseStarted: protoState.phaseStarted,
    speedFactor,
    sequence: protoState.sequence,
    sleep: sleepMode ? {{ state: sleepState, remaining: sleepRemaining, paused: false }} : null,
    bond30Equipped: bond30
  }};
}}
function getLegacyState() {{
  return {{
    action: legacyState.action,
    mealPhase: '',
    biteSub: '',
    started: legacyState.started,
    phaseStarted: 0,
    speedFactor,
    sequence: legacyState.sequence,
    sleep: sleepMode ? {{ state: sleepState, remaining: sleepRemaining, paused: false }} : null,
    bond30Equipped: bond30
  }};
}}

protoRenderer.mount(protoChar, getProtoState);
legacyRenderer.mount(legacyChar, getLegacyState);

function clearProtoTimers() {{
  protoState.timers.forEach(clearTimeout);
  protoState.timers = [];
}}

function resetToIdle() {{
  clearProtoTimers();
  clearTimeout(legacyState.timer);
  protoState.action = '';
  protoState.mealPhase = '';
  protoState.biteSub = '';
  protoState.sequence++;
  clearTeenMealHost(protoRenderer.getLayer());
  protoChar.dataset.facing = baseFacing;
  protoChar.className = 'pet-character pet-mood-idle';
  document.getElementById('protoPhaseBadge').textContent = 'idle';

  legacyState.action = '';
  legacyState.sequence++;
  legacyChar.dataset.facing = baseFacing;
  legacyChar.className = 'pet-character pet-mood-idle';
  document.getElementById('legacyPhaseBadge').textContent = 'idle fallback';

  protoRenderer.refresh();
  legacyRenderer.refresh();
}}

function playSnackR3() {{
  if (sleepMode) toggleSleep(false);
  clearProtoTimers();
  clearTimeout(legacyState.timer);
  mouthTransitionLog = [];
  lastLoggedMouth = '';

  const spec = TEEN_MEAL_R3_PROPS.snack;
  const offerMs = Math.round(spec.offerMs * speedFactor);
  const biteOpenMs = Math.round(spec.biteOpenMs * speedFactor);
  const biteCloseMs = Math.round(spec.biteCloseMs * speedFactor);
  const biteMs = biteOpenMs + biteCloseMs;
  const happyMs = Math.round(spec.happyMs * speedFactor);

  const layer = protoRenderer.getLayer();
  if (layer) {{
    layer.style.setProperty('--meal-offer-dur', offerMs + 'ms');
    layer.style.setProperty('--meal-bite-dur', biteMs + 'ms');
    layer.style.setProperty('--meal-happy-dur', happyMs + 'ms');
  }}

  protoState.action = 'snack';
  protoState.mealPhase = 'offer';
  protoState.biteSub = '';
  protoState.started = performance.now();
  protoState.phaseStarted = protoState.started;
  protoState.sequence++;
  protoChar.className = 'pet-character pet-mood-food';
  protoChar.dataset.facing = 'front';
  renderTeenMealProp(layer, 'snack');
  document.getElementById('protoPhaseBadge').textContent = 'offer';
  protoRenderer.refresh();

  legacyState.action = '';
  legacyState.started = performance.now();
  legacyState.sequence++;
  legacyChar.className = 'pet-character pet-mood-food';
  legacyChar.dataset.facing = 'front';
  document.getElementById('legacyPhaseBadge').textContent = 'idle fallback (1700ms)';
  legacyRenderer.refresh();
  legacyState.timer = setTimeout(() => {{
    legacyChar.className = 'pet-character pet-mood-idle';
    legacyChar.dataset.facing = baseFacing;
    document.getElementById('legacyPhaseBadge').textContent = 'idle fallback';
    legacyRenderer.refresh();
  }}, Math.round(1700 * speedFactor));

  let elapsed = offerMs;
  for (let b = 1; b <= spec.bites; b++) {{
    // Open mouth for bite b (food has not reduced yet)
    const openAt = elapsed;
    protoState.timers.push(setTimeout(() => {{
      protoState.mealPhase = 'bite-' + b;
      protoState.biteSub = 'open';
      protoState.phaseStarted = performance.now();
      document.getElementById('protoPhaseBadge').textContent = 'bite-' + b + ' (open)';
      protoRenderer.refresh();
    }}, openAt));

    // Close mouth AND reduce food atomically at the exact same instant
    const closeAt = openAt + biteOpenMs;
    protoState.timers.push(setTimeout(() => {{
      protoState.mealPhase = 'bite-' + b;
      protoState.biteSub = 'close';
      protoState.phaseStarted = performance.now();
      applyTeenMealBite(protoRenderer.getLayer(), 'snack', b);
      document.getElementById('protoPhaseBadge').textContent = 'bite-' + b + ' (close)';
      protoRenderer.refresh();
    }}, closeAt));

    elapsed += biteMs;
  }}

  // Natural pause complete -> happy satisfied expression
  protoState.timers.push(setTimeout(() => {{
    protoState.mealPhase = 'happy';
    protoState.biteSub = '';
    protoState.phaseStarted = performance.now();
    clearTeenMealHost(protoRenderer.getLayer());
    document.getElementById('protoPhaseBadge').textContent = 'happy';
    protoRenderer.refresh();
  }}, elapsed));

  elapsed += happyMs;
  protoState.timers.push(setTimeout(() => {{
    resetToIdle();
  }}, elapsed));
}}

function playExisting(id) {{
  if (sleepMode) toggleSleep(false);
  clearProtoTimers();
  clearTeenMealHost(protoRenderer.getLayer());
  const dur = id === 'ball' ? 4100 : id === 'brush' ? 2700 : id === 'rest' ? 3200 : 1700;
  protoState.action = id;
  protoState.mealPhase = '';
  protoState.biteSub = '';
  protoState.started = performance.now();
  protoState.phaseStarted = protoState.started;
  protoState.sequence++;
  protoChar.dataset.facing = 'front';
  document.getElementById('protoPhaseBadge').textContent = id;
  protoRenderer.refresh();
  protoState.timers.push(setTimeout(resetToIdle, Math.round(dur * speedFactor)));
}}

function toggleSleep(next) {{
  sleepMode = typeof next === 'boolean' ? next : !sleepMode;
  if (sleepMode) {{
    clearProtoTimers();
    clearTeenMealHost(protoRenderer.getLayer());
    protoState.action = '';
    protoState.mealPhase = '';
    protoState.biteSub = '';
    sleepState = 'sleep';
    sleepRemaining = 0;
    protoChar.dataset.sleepState = 'sleep';
    legacyChar.dataset.sleepState = 'sleep';
    document.getElementById('protoPhaseBadge').textContent = 'sleep';
  }} else {{
    sleepState = '';
    delete protoChar.dataset.sleepState;
    delete legacyChar.dataset.sleepState;
    document.getElementById('protoPhaseBadge').textContent = 'idle';
  }}
  protoRenderer.refresh();
  legacyRenderer.refresh();
}}

document.getElementById('btnPlaySnack').addEventListener('click', playSnackR3);
document.getElementById('btnStopReset').addEventListener('click', resetToIdle);
document.getElementById('btnSpeedNormal').addEventListener('click', () => {{
  speedFactor = 1.0;
  document.getElementById('btnSpeedNormal').classList.add('active');
  document.getElementById('btnSpeedFast').classList.remove('active');
}});
document.getElementById('btnSpeedFast').addEventListener('click', () => {{
  speedFactor = 0.4;
  document.getElementById('btnSpeedFast').classList.add('active');
  document.getElementById('btnSpeedNormal').classList.remove('active');
}});
document.querySelectorAll('[data-dir]').forEach(btn => {{
  btn.addEventListener('click', () => {{
    baseFacing = btn.dataset.dir;
    document.querySelectorAll('[data-dir]').forEach(b => b.classList.toggle('active', b === btn));
    if (!protoState.action && !sleepMode) {{
      protoChar.dataset.facing = baseFacing;
      legacyChar.dataset.facing = baseFacing;
      protoRenderer.refresh();
      legacyRenderer.refresh();
    }}
  }});
}});
document.getElementById('btnBond30').addEventListener('click', () => {{
  bond30 = !bond30;
  document.getElementById('btnBond30').textContent = '30日装飾: ' + (bond30 ? 'ON' : 'OFF');
  document.getElementById('btnBond30').classList.toggle('active', bond30);
  protoChar.dataset.bond30 = bond30 ? 'on' : 'off';
  legacyChar.dataset.bond30 = bond30 ? 'on' : 'off';
  protoRenderer.refresh();
  legacyRenderer.refresh();
}});
document.getElementById('btnReduced').addEventListener('click', () => {{
  simReduced = !simReduced;
  document.documentElement.classList.toggle('sim-reduced', simReduced);
  document.getElementById('btnReduced').textContent = 'reduced: ' + (simReduced ? 'ON' : 'OFF');
  document.getElementById('btnReduced').classList.toggle('active', simReduced);
  protoRenderer.refresh();
  legacyRenderer.refresh();
}});
document.querySelectorAll('[data-existing]').forEach(btn => {{
  btn.addEventListener('click', () => playExisting(btn.dataset.existing));
}});
document.getElementById('btnSleep').addEventListener('click', () => toggleSleep());
document.addEventListener('visibilitychange', () => {{
  if (document.hidden) {{
    resetToIdle();
  }} else {{
    protoRenderer.refresh();
    legacyRenderer.refresh();
  }}
}});

global.__TEEN_SNACK_QA__ = {{
  playSnack: playSnackR3,
  playExisting,
  resetToIdle,
  toggleSleep,
  setDirection: d => document.querySelector('[data-dir="' + d + '"]')?.click(),
  setBond30: on => {{ if (bond30 !== !!on) document.getElementById('btnBond30').click(); }},
  setSpeedFactor: f => {{ speedFactor = f; }},
  setSimReduced: on => {{ if (simReduced !== !!on) document.getElementById('btnReduced').click(); }},
  getMouthCycleLog: () => mouthTransitionLog.slice(),
  getMouthCanvasStats: () => {{
    const c = protoRenderer.getLayer()?.querySelector('canvas');
    if (!c) return null;
    const ctx = c.getContext('2d');
    const imgData = ctx.getImageData(270, 310, 100, 75).data;
    let sumR = 0, sumG = 0, sumB = 0, pinkCount = 0;
    for (let i = 0; i < imgData.length; i += 4) {{
      const r = imgData[i], g = imgData[i+1], b = imgData[i+2], a = imgData[i+3];
      sumR += r; sumG += g; sumB += b;
      if (a > 200 && r > 180 && g < 155 && b < 155 && r - g > 35) pinkCount++;
    }}
    return {{ sumR, sumG, sumB, pinkCount }};
  }},
  getProtoState: () => ({{
    action: protoState.action,
    mealPhase: protoState.mealPhase,
    biteSub: protoState.biteSub,
    layerAction: protoRenderer.getLayer()?.dataset.action || '',
    layerMealPhase: protoRenderer.getLayer()?.dataset.mealPhase || '',
    face: protoRenderer.getLayer()?.querySelector('canvas')?.dataset.face || '',
    mouth: protoRenderer.getLayer()?.querySelector('canvas')?.dataset.mouth || '',
    direction: protoRenderer.getLayer()?.querySelector('canvas')?.dataset.direction || '',
    bond30: protoRenderer.getLayer()?.dataset.bond30 || '',
    hasMealSvg: !!protoRenderer.getLayer()?.querySelector('.teen-meal-prop svg'),
    holeCount: protoRenderer.getLayer()?.querySelectorAll('.pet-meal-holes circle').length || 0,
    shapeVisibility: protoRenderer.getLayer()?.querySelector('.pet-meal-shape')?.style.visibility || ''
  }})
}};
}})(window);
</script>
</body>
</html>
"""

    OUT.write_text(html, encoding="utf-8")
    print(f"Wrote {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    build()
