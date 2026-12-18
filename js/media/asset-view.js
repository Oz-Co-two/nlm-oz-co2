// アセット（.nlmclip）の一覧での見せ方（2026-12-17）: 中身の数え方（assetStat）・小さな絵（drawAssetThumb）・見えている物から順に描く仕組み（installAssetThumbs）。
// 種類・個数・長さの文は editor-app.js の assetInfo（訳がそこにあるため）。詳しくは docs/開発メモ/MEDIAライブラリ.md の「アセット」。
// 中身は人から受け取るファイル由来: 受け取るのは確かめた後の content（editor-app.js の assetContentOf）だけで、canvas に形だけを描く（文字は描かない・HTML は作らない）。
//
// 絵の決まり:
//  - ノーツ: 3Dビューと同じ向き（下が先・上が後・左右4列）。頭から ROWS 段（＝違う拍 8 つ）だけを描く。全部を詰めると点になって向きが読めないため。続きがある時は上を暗くする
//  - ライト: 横が時間・縦がレーン（NLE のライトと同じ並び・使っているレーンだけ）。クリップの全部の長さ
//  - 色は初期値の赤と青（プロジェクトの色は使わない）: どのプロジェクトでも同じ絵に見える・暗い色のプロジェクトでも読める
//  - 長さの外（トリムで隠れた物）は描かない・数えない（置いても出ないため）

const RED = '#ff274d', BLUE = '#3092ff';
const ROWS = 8, MAX_OBJ = 160, BINS = 96;
const LIGHT_ORDER = [9, 8, 4, 13, 3, 12, 2, 1, 0, 5];   // 上から（editor-app.js の LIGHT_LANES と同じ順）。ほかの種別は一番下にまとめる
const TICK_TYPES = new Set([9, 8, 13, 12, 5]);          // 光らない種別（リング・速度・ブースト）＝灰色の印
const FADE_BEATS = 1.5;                                 // フェード（i＝3・7・11）が消えるまでの拍（絵の上の目安）
const DIR_DEG = [0, 180, 270, 90, 315, 45, 225, 135];   // 切る向き d（0〜7）→ 上から時計回りの角度。8＝ドット
const num = (v, d = 0) => (Number.isFinite(v) ? v : d);
const clampI = (v, a, b) => Math.max(a, Math.min(b, Math.round(num(v))));
const beatOf = o => num(o.beat ?? o.b);

/** 置いた時に見える物の数（長さの外＝トリムで隠れた物は入れない）。main＝一覧に出す個数: NLE のクリップの見出しと同じ数え方（ノーツ＋チェーン＋アーク／ライト）。
 * それが 0 の物（壁・ボムだけ）は壁とボムの数で、other＝true */
export function assetStat(content, type, len) {
  const n = k => { let c = 0; for (const o of content[k] || []) { const b = beatOf(o); if (b >= 0 && b < len) c++; } return c; };
  if (type === 'light') { const l = n('lights'); return { main: l, other: false, lights: l }; }
  const s = { notes: n('notes'), chains: n('chains'), arcs: n('arcs'), bombs: n('bombs'), walls: n('walls') };
  const m = s.notes + s.chains + s.arcs;
  return { main: m || s.bombs + s.walls, other: !m, ...s };
}

// ---------------------------------------------------------------- 絵の元（1回だけ作る。5万ノーツでも、絵に要る分だけの小さな形にする）

function notesModel(c, len) {
  const KINDS = ['notes', 'chains', 'arcs', 'bombs', 'walls'], Q = 64, rows = [];   // rows＝早い方から違う拍を ROWS+1 個（1/64 拍より近い物は同じ段）
  for (const k of KINDS) for (const o of c[k] || []) {
    const b = beatOf(o); if (!(b >= 0 && b < len)) continue;
    const q = Math.round(b * Q);
    if (rows.length > ROWS && q >= rows[ROWS]) continue;
    let i = rows.length; while (i > 0 && rows[i - 1] > q) i--;
    if (i > 0 && rows[i - 1] === q) continue;
    rows.splice(i, 0, q); if (rows.length > ROWS + 1) rows.pop();
  }
  if (!rows.length) return null;
  const more = rows.length > ROWS, b0 = rows[0] / Q, b1 = rows[Math.min(ROWS, rows.length) - 1] / Q, cut = more ? (rows[ROWS] - 0.5) / Q : len;
  const m = { type: 'notes', b0, b1, more };
  for (const k of KINDS) { const a = m[k] = []; for (const o of c[k] || []) { const b = beatOf(o); if (b >= 0 && b < cut && a.length < MAX_OBJ) a.push(o); } }
  for (const k of ['notes', 'chains', 'bombs']) m[k].sort((a, b) => beatOf(b) - beatOf(a));   // 後の物から描く＝先の物が手前
  return m;
}

function lightColor(ev) {
  const i = num(ev.i), cd = ev.raw && ev.raw.customData, ch = cd && cd.color;
  const a = 0.3 + 0.7 * Math.max(0, Math.min(1, num(ev.f, 1)));
  if (Array.isArray(ch) && ch.length >= 3 && ch.slice(0, 3).every(Number.isFinite)) return [...ch.slice(0, 3).map(v => clampI(v * 255, 0, 255)), a];   // Chroma の色
  return [...(i >= 9 ? [232, 240, 255] : i >= 5 ? [255, 39, 77] : [48, 146, 255]), a];
}
function lightsModel(c, len) {
  const by = new Map();
  for (const ev of c.lights || []) { const b = beatOf(ev); if (!(b >= 0 && b < len)) continue;
    const k = LIGHT_ORDER.includes(ev.et) ? ev.et : 99;
    if (!by.has(k)) by.set(k, []); by.get(k).push(ev); }
  if (!by.size) return null;
  const lanes = [], per = BINS / len;   // 横を BINS に区切り、区切りごとの色だけを持つ
  for (const k of [...LIGHT_ORDER, 99]) { const evs = by.get(k); if (!evs) continue;
    evs.sort((a, b) => beatOf(a) - beatOf(b));
    const cells = new Array(BINS).fill(null), bin = b => Math.max(0, Math.min(BINS - 1, Math.floor(b * per)));
    evs.forEach((ev, j) => { const b = beatOf(ev), q0 = bin(b);
      if (TICK_TYPES.has(k)) { cells[q0] = [150, 150, 162, 0.9]; return; }
      const i = num(ev.i); if (i <= 0) return;   // 消灯
      const end = j + 1 < evs.length ? beatOf(evs[j + 1]) : len, q1 = Math.max(q0, Math.ceil(end * per) - 1), fade = (i - 1) % 4 === 2, rgba = lightColor(ev);
      for (let q = q0; q <= q1 && q < BINS; q++) { const a = fade ? rgba[3] * (1 - (q - q0) / Math.max(1, FADE_BEATS * per)) : rgba[3];
        if (a <= 0.04) break; cells[q] = [rgba[0], rgba[1], rgba[2], a]; } });
    lanes.push(cells); }
  return { type: 'light', lanes };
}
/** content → 絵の元（何も見えない物は null） */
export function assetThumbModel(content, type, len) { return type === 'light' ? lightsModel(content, len) : notesModel(content, len); }

// ---------------------------------------------------------------- 描く

const noteCol = o => (num(o.c) === 0 ? RED : BLUE);
function drawNotes(g, w, h, m) {
  const px = w * 0.05, cw = (w - 2 * px) / 4, s = Math.min(cw * 0.94, h * 0.3), lift = s * 0.16;   // lift＝段（高さ）が上の物を少し上へずらす＝同じ拍・同じ列に重なった物も見える
  const yb = h - s * 0.5 - h * 0.05, yt = s * 0.5 + lift * 2 + h * 0.03, span = m.b1 - m.b0;
  const perBeat = span > 0 ? (yb - yt) / span : h * 0.25, base = span > 0 ? yb : (yb + yt) / 2;
  const X = x => px + (clampI(x, 0, 3) + 0.5) * cw, Y = (b, y) => base - (b - m.b0) * perBeat - clampI(y, 0, 2) * lift;
  for (let i = 0; i < 4; i++) { g.fillStyle = i % 2 ? 'rgba(255,255,255,.03)' : 'rgba(255,255,255,.065)'; g.fillRect(px + i * cw, 0, cw, h); }
  if (perBeat >= 3) { g.fillStyle = 'rgba(255,255,255,.13)';   // 拍の線
    for (let b = Math.ceil(m.b0 - 1e-6), k = 0; k < 64; b++, k++) { const y = Y(b, 0); if (y < 0) break; g.fillRect(px, y - 0.5, w - 2 * px, 1); } }
  for (const o of m.walls) { const y0 = Y(beatOf(o), 0), y1 = Math.min(y0 - 2, Y(beatOf(o) + Math.max(0, num(o.dur)), 0)), c0 = clampI(o.x, 0, 3), n = Math.max(1, Math.min(4 - c0, num(o.w, 1)));
    const t = Math.max(-2, y1); g.fillStyle = 'rgba(255,70,120,.3)'; g.fillRect(px + c0 * cw, t, n * cw, y0 - t);
    g.strokeStyle = 'rgba(255,120,155,.8)'; g.lineWidth = Math.max(0.75, s * 0.05); g.strokeRect(px + c0 * cw + 0.5, t + 0.5, n * cw - 1, y0 - t - 1); }
  g.lineCap = 'round';
  for (const o of m.arcs) { const x0 = X(o.x), y0 = Y(beatOf(o), o.y), x1 = X(o.tx), y1 = Math.max(-h, Y(num(o.tb), o.ty));
    g.strokeStyle = noteCol(o); g.globalAlpha = 0.75; g.lineWidth = Math.max(1, s * 0.14);
    g.beginPath(); g.moveTo(x0, y0); g.bezierCurveTo(x0, y0 - (y0 - y1) * 0.5, x1, y1 + (y0 - y1) * 0.5, x1, y1); g.stroke(); g.globalAlpha = 1; }
  for (const o of m.bombs) { const x = X(o.x), y = Y(beatOf(o), o.y), r = s * 0.34;
    g.fillStyle = '#2c2c34'; g.strokeStyle = '#b4b4c0'; g.lineWidth = Math.max(0.75, s * 0.1);
    g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2); g.fill(); g.stroke(); }
  const block = (o, k) => { const x = X(o.x), y = Y(beatOf(o), o.y), z = s * k;
    g.fillStyle = noteCol(o); g.beginPath(); g.roundRect(x - z / 2, y - z / 2, z, z, z * 0.2); g.fill();
    g.strokeStyle = 'rgba(0,0,0,.5)'; g.lineWidth = Math.max(0.5, z * 0.06); g.stroke();
    const d = num(o.d, 8), deg = DIR_DEG[d];
    g.fillStyle = '#fff'; g.beginPath();
    if (deg === undefined) g.arc(x, y, z * 0.17, 0, Math.PI * 2);   // ドット
    else { const a = (deg - num(o.raw && o.raw.a)) * Math.PI / 180, rot = (u, v) => [x + (u * Math.cos(a) - v * Math.sin(a)) * z, y + (u * Math.sin(a) + v * Math.cos(a)) * z];
      g.moveTo(...rot(0, -0.36)); g.lineTo(...rot(0.31, 0.12)); g.lineTo(...rot(-0.31, 0.12)); g.closePath(); }   // 切る向きへ向いた三角
    g.fill(); };
  for (const o of m.chains) { const x0 = X(o.x), y0 = Y(beatOf(o), o.y), x1 = X(o.tx), y1 = Math.max(-h, Math.min(y0 - s * 1.05, Y(num(o.tb), o.ty)));   // 短いチェーンも頭の外まで出す
    g.strokeStyle = noteCol(o); g.globalAlpha = 0.8; g.lineWidth = Math.max(1, s * 0.36); g.lineCap = 'butt'; g.setLineDash([Math.max(1, s * 0.16), Math.max(1, s * 0.12)]);
    g.beginPath(); g.moveTo(x0, y0); g.lineTo(x1, y1); g.stroke(); g.setLineDash([]); g.globalAlpha = 1; }
  const all = [...m.notes.map(o => [o, 1]), ...m.chains.map(o => [o, 0.92])].sort((a, b) => beatOf(b[0]) - beatOf(a[0]));
  for (const [o, k] of all) block(o, k);
  if (m.more) { const gr = g.createLinearGradient(0, 0, 0, h * 0.24); gr.addColorStop(0, 'rgba(22,22,26,.95)'); gr.addColorStop(1, 'rgba(22,22,26,0)'); g.fillStyle = gr; g.fillRect(0, 0, w, h * 0.24); }
}
function drawLights(g, w, h, m) {
  const n = m.lanes.length, lh = Math.min(h * 0.24, h * 0.9 / n), top = (h - lh * n) / 2, gap = n > 1 ? Math.max(0.5, lh * 0.16) : 0;
  m.lanes.forEach((cells, i) => { const y = top + i * lh + gap / 2, bh = Math.max(1, lh - gap);
    g.fillStyle = 'rgba(255,255,255,.06)'; g.fillRect(0, y, w, bh);
    for (let q = 0; q < BINS; q++) { const c = cells[q]; if (!c) continue;
      const x0 = Math.round(q * w / BINS), x1 = Math.max(x0 + 1, Math.round((q + 1) * w / BINS));
      g.fillStyle = `rgba(${c[0]},${c[1]},${c[2]},${c[3].toFixed(3)})`; g.fillRect(x0, y, x1 - x0, bh); } });
}
/** 絵の元を w×h（px）に描く */
export function drawAssetThumb(g, w, h, m) { g.fillStyle = '#16161a'; g.fillRect(0, 0, w, h); if (m) (m.type === 'light' ? drawLights : drawNotes)(g, w, h, m); }

// ---------------------------------------------------------------- 一覧のカード: 見えている物から順に、1 回の描画に数 ms ずつ描く

/** item＝一覧の項目（content・clipType・_len・_view）。_view は読み直しても同じ中身（大きさと更新時刻が同じファイル）なら使い回す入れ物＝絵を作り直さない */
export function installAssetThumbs() {
  const vis = new Set(), queue = new Set();
  let raf = 0, drawn = 0;
  const model = it => { const v = it._view; if (v.model === undefined) v.model = assetThumbModel(it.content, it.clipType, it._len); return v.model; };
  const paint = (cv, px, it) => { cv.width = cv.height = px; drawAssetThumb(cv.getContext('2d'), px, px, model(it)); };
  function draw(el) {
    const it = el._item, th = el.querySelector('.libThumb'), v = it && it._view;
    if (!v || !th || !th.clientWidth) return;
    const px = Math.max(16, Math.min(512, Math.round(th.clientWidth * (th.getBoundingClientRect().width / (th.offsetWidth || 1)) * (window.devicePixelRatio || 1))));   // UI文字サイズの zoom 込みの実際の大きさ
    if (!v.cv) { v.cv = document.createElement('canvas'); v.cv.className = 'libClipCv'; }
    if (v.px !== px) { paint(v.cv, px, it); v.px = px; drawn++; }
    if (v.cv.parentNode !== th) th.prepend(v.cv);
  }
  function pump() { raf = 0; const t0 = performance.now();
    for (const el of queue) { queue.delete(el); if (vis.has(el)) draw(el); if (performance.now() - t0 > 6) break; }
    if (queue.size) kick(); }
  function kick() { if (!raf) raf = requestAnimationFrame(pump); }
  const push = el => { queue.add(el); kick(); };
  const io = new IntersectionObserver(es => { for (const e of es) if (e.isIntersecting) { vis.add(e.target); push(e.target); } else vis.delete(e.target); });
  const ro = new ResizeObserver(es => { for (const e of es) if (vis.has(e.target)) push(e.target); });   // 大きさのスライダー・左の列の幅で大きさが変わった
  return {
    observe(el) { io.observe(el); ro.observe(el); },
    unobserve(el) { io.unobserve(el); ro.unobserve(el); vis.delete(el); queue.delete(el); },
    /** 詳細表示の左の小さな絵・ドラッグの時の絵（その場で描く。css px の大きさ） */
    icon(it, size) { const cv = document.createElement('canvas'); cv.className = 'libClipCv';
      paint(cv, Math.max(16, Math.round(size * (window.devicePixelRatio || 1))), it); return cv; },
    dbg: () => ({ drawn, waiting: queue.size, visible: vis.size }),
  };
}
