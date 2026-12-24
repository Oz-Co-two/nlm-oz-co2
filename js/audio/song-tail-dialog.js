// 曲の終わりを詰める（2026-12-21）の画面。計算は song-tail.js、状態（Music の区間・フェード・履歴・試聴の音）は editor-app.js の「曲の終わりを詰める」が持ち、
// ここは DOM を作って選んだ値を返すだけ。見た目はほかの確認の画面と同じ #dirtyDlg（css/song-tail.css）。
// 切る所は 3 つから選ぶ: ①音が小さくなった所 ②最後のノーツの後 ③手で（線を動かす・秒を打ち込む）。初めは①と②の短くなる方・もう詰めてある時は今の値（③）。
// キー: Esc＝やめる・Enter＝詰める（秒の欄では打った値の確定・ボタンの上ではそのボタン）・Space＝試聴（再生と同じ感覚で押して［詰める］が押されないように）。
// 裏のショートカットへは渡さない。

import { TAIL_KEEP, DB_MIN, DB_MAX, DB_DEF, AFTER_MIN, AFTER_MAX, AFTER_DEF, AFTER_STEP, FADE_MAX, FADE_STEP, FADE_DEF,
  endOf, lowest, fitCut, piecesOf, quietFrom, fadeSpan, fadeGain, fmtSec, parseSec } from './song-tail.js';

const mk = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const W = 640, H = 132, AXIS = 15;   // 波形の絵の大きさ（CSS px）と、下の時刻の段の高さ

/**
 * D: {t, tf, FONT, levels（song-tail.js の tailLevels）, segs（詰める前の区間＝fullSegs・at つき）, off0, dur（元の音源の長さ）, cur: {end, fade, on（もう詰めてあるか）},
 *     last（最後の物の終わりの秒・無ければ null）, lightsAfter(秒)→その秒より後ろのライトの数, prevEnd（書き出しに繋がった試聴ノードの区間の終わりの秒・無ければ null）,
 *     audition(cut, fade, onEnd)→{pos()→今鳴っている秒, stop()}, expose(ctl)＝開発用の読み取り}
 * 戻り値 Promise<null | {cut, fade} | {restore: true}>
 */
export function songTailDialog(D) {
  const { t, tf, levels: L, segs, off0, dur, cur, last } = D;
  const E = endOf(segs), lo = lowest(last), now = Math.min(cur.end, E), P = piecesOf(segs, off0, dur), quiet = new Map();
  const quietAt = db => { if (!quiet.has(db)) quiet.set(db, quietFrom(L, P, db)); return quiet.get(db); };
  const S = { mode: 'hand', db: DB_DEF, after: AFTER_DEF, hand: now, fade: cur.on ? cur.fade : FADE_DEF, bad: false };
  const can = { quiet: quietAt(DB_DEF) != null, after: last != null, hand: true };
  const cutOf = m => (m === 'quiet' ? fitCut(segs, quietAt(S.db) ?? E, lo) : m === 'after' ? fitCut(segs, (last ?? E) + S.after, lo)
    : S.hand === now && now >= lo ? now : fitCut(segs, S.hand, lo));   // 今の値のまま（0.1 秒の目盛りに乗っていなくても動かさない）
  if (!cur.on && (can.quiet || can.after)) S.mode = !can.after || (can.quiet && cutOf('quiet') < cutOf('after')) ? 'quiet' : 'after';

  return new Promise(res => {
    const bg = mk('div'); bg.id = 'dirtyDlgBg'; bg.className = 'songTailBg';
    const dlg = mk('div', 'songTail'); dlg.id = 'dirtyDlg'; dlg.dataset.dlg = 'songTail'; bg.appendChild(dlg);
    dlg.appendChild(mk('div', 'stHead', t('tail.title', '曲の終わりを詰める')));
    dlg.appendChild(mk('div', 'stNote', t('tail.note', 'ここでの再生と、書き出す曲（song.egg）が短くなります。元の音源のファイルは変えません。')));
    const cv = mk('canvas', 'stWave'), g = cv.getContext('2d'); cv.title = t('tail.waveTip', '黄色の線＝切る所（ドラッグで動かす）'); dlg.appendChild(cv);

    // ---- 切る所の選び方 ----
    const opts = mk('div', 'stOpts'); dlg.appendChild(opts);
    const row = {};
    const addRow = (m, label, tip) => {
      const el = mk('div', 'stOpt' + (can[m] ? '' : ' dis')), lab = mk('label', 'stPick'), r = mk('input'); r.type = 'radio'; r.name = 'stMode'; r.value = m; r.disabled = !can[m];
      lab.append(r, mk('span', '', label)); lab.title = tip; const body = mk('span', 'stBody'), at = mk('span', 'stAt'); el.append(lab, body, at); opts.appendChild(el);
      r.addEventListener('change', () => { if (r.checked) pick(m); });
      return row[m] = { el, r, body, at };
    };
    const slider = (to, id, min, max, step, val, fn) => {
      const s = mk('input'); s.type = 'range'; s.id = id; s.min = min; s.max = max; s.step = step; s.value = val; const v = mk('span', 'stVal'); to.append(s, v);
      s.addEventListener('input', () => fn(+s.value)); return { s, v };
    };
    addRow('quiet', t('tail.quiet', '音が小さくなった所'), t('tail.quietTip', '曲の大きい所と比べて、この大きさより小さい音しか残っていない所で切ります'));
    const db = slider(row.quiet.body, 'stDb', DB_MIN, DB_MAX, 1, S.db, v => { S.db = v; pick('quiet'); });
    addRow('after', t('tail.after', '最後のノーツの後'), t('tail.afterTip', '全部の難易度のノーツ・ボム・壁・アーク・チェーンのうち、一番後ろの物が終わってから、残す長さ'));
    const af = slider(row.after.body, 'stAfter', AFTER_MIN, AFTER_MAX, AFTER_STEP, S.after, v => { S.after = v; pick('after'); });
    addRow('hand', t('tail.hand', '手で決める'), t('tail.handTip', '波形の黄色の線を動かすか、曲の長さを打ち込みます（例 3:05.2 か 185.2）'));
    const inp = mk('input', 'stSec'); inp.type = 'text'; inp.id = 'stSec'; inp.spellcheck = false; inp.title = row.hand.el.querySelector('.stPick').title;
    row.hand.body.append(inp, mk('span', 'stHint', t('tail.handHint', '線をドラッグしても動かせます')));
    for (const m of ['quiet', 'after']) { const s = m === 'quiet' ? db.s : af.s; s.disabled = !can[m]; }
    if (!can.quiet) row.quiet.at.textContent = t('tail.noSound', '音がありません');
    if (!can.after) row.after.at.textContent = t('tail.noNotes', 'ノーツがありません');

    // ---- フェードアウト・試聴 ----
    const fr = mk('div', 'stFade'), fl = mk('span', 'stPick', t('tail.fade', 'フェードアウト')), fb = mk('span', 'stBody'); dlg.appendChild(fr);
    fl.title = t('tail.fadeTip', '切る所の手前から、だんだん小さくします');
    const fd = slider(fb, 'stFadeSl', 0, FADE_MAX, FADE_STEP, S.fade, v => { S.fade = v; change(); });
    const aud = mk('button', 'stAud'); aud.type = 'button'; aud.id = 'stAud'; aud.title = t('tail.audTip', '切る所の数秒前から終わりまでを、今の値で鳴らします（Space）');
    fr.append(fl, fb, aud);

    const len = mk('div', 'stLen'), warn = mk('div', 'stWarns'); dlg.append(len, warn);
    const btns = mk('div', 'ddBtns'); dlg.appendChild(btns);
    const btn = (label, cls, v, fn) => { const b = mk('button', cls, label); b.type = 'button'; b.dataset.v = v; b.addEventListener('click', fn); btns.appendChild(b); return b; };
    if (cur.on) btn(t('tail.restore', '元の長さに戻す'), 'stRestore', 'restore', () => done({ restore: true }))
      .title = t('tail.restoreTip', '最後の Music の区間を、元の音源の終わりまで伸ばし、フェードアウトを 0 にします（詰めた時に消した区間は戻りません。戻す時は Ctrl+Z）');
    const ok = btn(t('tail.ok', '詰める'), 'pri', 'ok', () => { commitSec(); if (!ok.disabled) done({ cut: cutOf(S.mode), fade: S.fade }); });
    btn(t('tail.cancel', 'やめる'), '', 'cancel', () => done(null));

    // ---- 選ぶ・変える ----
    function pick(m) { if (m === 'hand' && S.mode !== 'hand') S.hand = cutOf(S.mode); S.mode = m; change(); }
    function change(dragging) { stopAud(); if (!dragging) fitView(); sync(); }
    function sync(keepText) {
      const cut = cutOf(S.mode), f = fadeSpan(cut, S.fade);
      for (const m in row) { row[m].r.checked = S.mode === m; row[m].el.classList.toggle('on', S.mode === m); if (can[m] && m !== 'hand') row[m].at.textContent = '→ ' + fmtSec(cutOf(m)); }
      db.v.textContent = `${S.db} dB`.replace('-', '−'); af.v.textContent = tf('tail.sec', '{n} 秒', { n: S.after.toFixed(1) }); fd.v.textContent = tf('tail.sec', '{n} 秒', { n: S.fade.toFixed(1) });
      if (!keepText) { inp.value = fmtSec(cut); S.bad = false; }
      inp.classList.toggle('bad', S.bad);
      const d = Math.round(cut * 10) / 10 - Math.round(now * 10) / 10, v = { a: fmtSec(now), b: fmtSec(cut), n: Math.abs(d).toFixed(1) };
      len.textContent = Math.abs(d) < 0.05 ? tf('tail.lenSame', '曲の長さ: {a}（変わりません）', v)
        : d < 0 ? tf('tail.lenCut', '曲の長さ: {a} → {b}（{n} 秒短く）', v) : tf('tail.lenLong', '曲の長さ: {a} → {b}（{n} 秒長く）', v);
      len.classList.toggle('cut', d <= -0.05);
      const list = [], nL = D.lightsAfter(cut);
      if (S.bad) list.push(['warn', t('tail.badSec', '3:05.2 か 185.2 のように、曲の長さを入れてください')]);
      if (last != null && cut < E && cut <= lo + 0.02) list.push(['info', tf('tail.floor', '最後のノーツの {n} 秒後より前では切れません（譜面の最後の後に、{n} 秒は必ず残します）', { n: TAIL_KEEP })]);
      else if (last != null && cut >= E && lo >= E) list.push(['info', tf('tail.noRoom', '最後のノーツの後に {n} 秒より長い余りが無いので、これより短くできません', { n: TAIL_KEEP })]);
      if (last != null && f && f.a < last - 0.005) list.push(['warn', t('tail.fadeNotes', 'フェードアウトが、最後のノーツに掛かります（ノーツのある所の音も小さくなります）')]);
      if (nL) list.push(['warn', tf('tail.lights', '切る所より後ろにライトが {n} 個あります（全難易度の合計）。消しませんが、書き出す譜面には入りません', { n: nL })]);
      if (D.prevEnd != null && D.prevEnd > cut + 0.05) list.push(['warn', t('tail.preview', '試聴ノード（選曲画面で流れる区間）の終わりが、切る所を越えています。INFO の試聴ノードで直せます')]);
      warn.replaceChildren(...list.map(([k, s]) => mk('div', 'stWarn ' + k, (k === 'warn' ? '⚠ ' : '') + s)));
      ok.disabled = S.bad || (Math.abs(cut - now) < 0.005 && Math.abs(S.fade - cur.fade) < 1e-9);
      draw();
    }
    inp.addEventListener('input', () => { const v = parseSec(inp.value); S.bad = v == null; if (v != null) { S.mode = 'hand'; S.hand = v; } stopAud(); fitView(); sync(true); });
    const commitSec = () => { if (document.activeElement === inp || S.bad) sync(); };
    inp.addEventListener('blur', () => sync());

    // ---- 波形 ----
    const view = { a: 0, b: E };
    function fitView() {   // 最後のノーツの少し前から曲の終わりまで（ノーツが無ければ、切る所の手前から）
      const cut = cutOf(S.mode), from = last != null ? Math.min(last, E) : Math.min(E - 20, cut - FADE_MAX);
      view.a = Math.max(0, Math.min(from - Math.max(4, (E - from) * 0.15), cut - FADE_MAX - 1));
    }
    const xOf = s => (s - view.a) / (view.b - view.a) * W, sOf = x => view.a + x / W * (view.b - view.a);
    let peaks = null, peaksFor = '';
    function wave() {   // 1 px ごとの頂点（0〜1）
      const key = view.a + ':' + view.b; if (peaksFor === key) return peaks;
      peaksFor = key; peaks = new Float32Array(W);
      for (const [s, e, at] of P) for (let x = Math.max(0, Math.floor(xOf(at))); x < W; x++) {
        const s0 = s + Math.max(0, sOf(x) - at), s1 = Math.min(e, s + sOf(x + 1) - at); if (s0 >= e) break;
        for (let k = Math.floor(s0 / L.hop), z = Math.max(k + 1, Math.ceil(s1 / L.hop)); k < z && k < L.pk.length; k++) if (L.pk[k] > peaks[x]) peaks[x] = L.pk[k];
      }
      if (L.top > 0) for (let x = 0; x < W; x++) peaks[x] = (peaks[x] / L.top) ** 0.8;
      return peaks;
    }
    function draw() {
      const dpr = devicePixelRatio || 1; if (cv.width !== Math.round(W * dpr)) { cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); }
      g.setTransform(cv.width / W, 0, 0, cv.height / H, 0, 0);
      const cut = cutOf(S.mode), f = fadeSpan(cut, S.fade), pk = wave(), h = H - AXIS, mid = h / 2, amp = h / 2 - 8, xc = xOf(cut);
      g.fillStyle = '#141b1c'; g.fillRect(0, 0, W, h); g.fillStyle = '#16161a'; g.fillRect(0, h, W, AXIS);
      const bars = (x0, x1, col, k) => { g.fillStyle = col; for (let x = x0; x < x1; x++) { const v = Math.max(0.5, pk[x] * amp * k(x)); g.fillRect(x, mid - v, 1, v * 2); } };
      const xe = Math.max(0, Math.min(W, Math.round(xc)));
      bars(0, xe, 'rgba(150,170,185,.28)', () => 1);                          // フェードで小さくなる前の形
      bars(0, xe, '#8fb9bd', x => fadeGain(f, sOf(x + 0.5)));                 // 鳴る音
      bars(xe, W, 'rgba(150,160,175,.45)', () => 1);
      g.fillStyle = 'rgba(8,8,11,.68)'; g.fillRect(xe, 0, W - xe, h);         // 切った後ろは暗く
      if (f) { const xa = xOf(f.a); g.beginPath(); g.moveTo(xa, mid - amp - 2); g.lineTo(xc, mid); g.lineTo(xa, mid + amp + 2); g.strokeStyle = 'rgba(255,214,90,.85)'; g.lineWidth = 1.5; g.stroke(); }
      g.font = '10px ' + D.FONT; g.textBaseline = 'middle';
      const span = view.b - view.a, step = [0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600].find(v => v / span * W >= 58) || 1200;   // 下の時刻
      g.fillStyle = '#8d919c'; g.textAlign = 'center';
      for (let s = Math.ceil(view.a / step) * step; s <= view.b; s += step) { const x = xOf(s); g.fillRect(Math.round(x), h, 1, 3); if (x > 16 && x < W - 16) g.fillText(step < 1 ? fmtSec(s) : fmtSec(s).slice(0, -2), x, h + 9); }
      if (last != null && last <= view.b) {   // 最後のノーツの終わり
        const x = Math.round(xOf(last)), s = t('tail.lastMark', '最後のノーツ'); g.fillStyle = '#ff7d92'; g.fillRect(x - 1, 0, 2, h);
        const w = g.measureText(s).width; g.textAlign = 'left'; g.fillStyle = 'rgba(20,20,24,.8)'; g.fillRect(Math.max(0, x - w - 9), 3, w + 6, 14); g.fillStyle = '#ffa9b7'; g.fillText(s, Math.max(3, x - w - 6), 10.5);
      }
      g.fillStyle = '#ffd65a'; g.fillRect(xc - 1, 0, 2, h);                    // 切る所
      g.beginPath(); g.moveTo(xc - 7, 0); g.lineTo(xc + 7, 0); g.lineTo(xc, 9); g.fill();
      if (S.aud) { const x = xOf(S.aud.pos()); if (x >= 0 && x <= W) { g.fillStyle = '#ff3344'; g.fillRect(Math.round(x) - 1, 0, 2, h); } }
    }
    let drag = false;
    const at = e => { const r = cv.getBoundingClientRect(); return sOf(Math.max(0, Math.min(W, (e.clientX - r.left) / r.width * W))); };
    const toHand = e => { S.mode = 'hand'; S.hand = at(e); change(true); };
    cv.addEventListener('pointerdown', e => { if (e.button !== 0) return; e.preventDefault(); if (document.activeElement === inp) inp.blur(); drag = true; try { cv.setPointerCapture(e.pointerId); } catch (_) {} toHand(e); });
    cv.addEventListener('pointermove', e => { if (drag) toHand(e); });
    for (const ev of ['pointerup', 'pointercancel']) cv.addEventListener(ev, () => { if (drag) { drag = false; fitView(); draw(); } });

    // ---- 試聴 ----
    function audText() { aud.textContent = S.aud ? t('tail.audStop', '■ 止める') : t('tail.aud', '▶ 終わりを試聴'); aud.classList.toggle('on', !!S.aud); }
    function stopAud() { if (S.aud) { const a = S.aud; S.aud = null; a.stop(); audText(); draw(); } }
    function toggleAud() {
      if (S.aud) { stopAud(); return; }
      if (S.bad) return;
      S.aud = D.audition(cutOf(S.mode), S.fade, () => { if (S.aud) { S.aud = null; audText(); draw(); } }); audText();
      const tick = () => { if (!S.aud) return; draw(); requestAnimationFrame(tick); }; tick();
    }
    aud.addEventListener('click', toggleAud); audText();

    function done(v) { stopAud(); removeEventListener('keydown', onKey, true); bg.remove(); D.expose(null); res(v); }
    const onKey = e => {
      const text = e.target === inp;
      e.stopPropagation();   // 裏のショートカットを発火させない
      if (e.key === 'Escape') { e.preventDefault(); done(null); }
      else if (e.key === ' ' && !text) { e.preventDefault(); if (!e.repeat) toggleAud(); }
      else if (e.key === 'Enter') { if (text) { e.preventDefault(); inp.blur(); } else if (e.target.tagName !== 'BUTTON') { e.preventDefault(); ok.click(); } }
    };
    addEventListener('keydown', onKey, true);
    D.expose({ state: () => ({ mode: S.mode, db: S.db, after: S.after, fade: S.fade, bad: S.bad, cut: cutOf(S.mode), cuts: { quiet: can.quiet ? cutOf('quiet') : null, after: can.after ? cutOf('after') : null },
      now, end: E, lo, last, view: { ...view }, aud: S.aud ? S.aud.pos() : null }), x: s => { const r = cv.getBoundingClientRect(); return { x: r.left + xOf(s) / W * r.width, y: r.top + r.height * 0.5 }; } });
    document.body.appendChild(bg);
    fitView(); sync(); ok.focus();
  });
}
