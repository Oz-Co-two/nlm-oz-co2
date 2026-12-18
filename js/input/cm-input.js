// ChroMapper モードの入力（2026-12-17）: キーの同時押し・押し続け、飛ぶカメラ、中クリック、ホイールの割り振り。
// ここは「どの入力で何を頼むか」だけを決める。譜面・カメラ・再生を変える処理は editor-app.js（下の D）。割り当ては cm-keys.js、計算は dir-keys.js・fly-cam.js。
// NLM オリジナルモードでは何もしない（D.on() が false の間、どの入口も false を返す）。仕組みと理由は docs/開発メモ/ChroMapperモード.md。
import { DirKeys, DIR_OF } from './dir-keys.js';
import { DIR_IDS } from './cm-keys.js';

const HOLD_MS = 260;      // X をこれより長く押す＝分割のパイ（短ければ A/B の入れ替え）
const SPACE_MS = 300;     // Space をこれ以上押して離す＝再生を始めた位置へ戻る
const CLICK_PX = 4;       // 中ボタンを押してから、これより動かさなければクリック
const LIGHT_KEYS = { lightOn: 1, lightFlash: 2, lightOff: 0, lightFade: 3, lightTrans: 4 };   // → setLightBehav の番号
const MOVES = { moveL: [-1, 0, 0], moveR: [1, 0, 0], moveU: [0, 1, 0], moveD: [0, -1, 0], moveFwd: [0, 0, 1], moveBack: [0, 0, -1] };   // [列, 段, 時間]。列は正面から見て右が＋
const low = k => (k && k.length === 1 ? k.toLowerCase() : k);
const inField = e => !!(e.target && /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName || ''));

/**
 * D（editor-app.js）: on() ChroMapper モードか・cv（3D のキャンバス）・hit(e,id)・binds(id)・pane()・light()・playing()・pieOpen()・dialogOpen()・
 *   dirBrush(d)・dirHover(d,続きか)・keyOf(e)（割り当てと比べるキー）・brush(kind)・delTool()・setDelTool(on)・lightBehav(n)・lightColor(0 赤・1 青・2 白・-1 赤⇄青)・lightMul(x)・snapSwap()・snapPie()・
 *   flip(kind)・move(列,段,時間)・pasteOver()・goBeat()・diff(i)・play()→始めた拍（始めなかった時 null）・playCancel(拍)・mute(which)・
 *   camReset()・camRecall(i)・camStore(i)・flyStart()・flyTurn(dx,dy)・flyMove(Set,秒)・midClick(e,shift)
 */
export function installCmInput(D) {
  const dirs = new DirKeys(), dirKeyOf = new Map();   // dirKeyOf: 押しているキー（e.code）→ 向きの名前（離した時に、修飾キーが変わっていても分かるように）
  let alt = false;                // 今の向きのキーは Alt を押しながら（マウスの下の物の向き）か
  let snapT = null, snapCode = null;                  // X を押してからのタイマー
  let space = null;                                   // {code,t,beat}＝再生を始めた Space
  let fly = null;                                     // {id,x,y,keys,at}＝飛ぶカメラ（右ボタンを押している間）
  let mid = null;                                     // {x,y,shift}＝中ボタンを押した所
  const mulKeys = new Map();                          // 押している Z／X（e.code → 倍率）

  /** cont＝押した後の続き（離した時・猶予の終わり）: Alt の時は、押した時と同じ物にだけ効かせる（その間にマウスが別の物の上へ動いていても触らない） */
  const applyDir = (d, cont) => { if (d == null) return; if (alt) D.dirHover(d, cont); else D.dirBrush(d); };
  /** 向きのキーか → {k:'U'・'DL' など, alt:マウスの下の物の向きか}。割り当てのキーそのまま＝ブラシ・修飾キーの無い割り当てに Alt を足した時＝マウスの下の物 */
  function dirOf(e) {
    for (const id in DIR_IDS) if (D.hit(e, id)) return { k: DIR_IDS[id], alt: false };
    if (!e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return null;
    for (const id in DIR_IDS) if (plain(e, id)) return { k: DIR_IDS[id], alt: true };
    return null; }
  /** 修飾キーの無い割り当てのうち、今押したキーの物があるか（修飾キーを足して押した時の見分け用） */
  const plain = (e, id) => D.binds(id).some(b => !b.c && !b.s && !b.a && low(b.k) === D.keyOf(e));
  function cancelSnap() { clearTimeout(snapT); snapT = null; snapCode = null; }
  /** 押しっぱなしの物を全部忘れる（窓を離れた・飛ぶカメラを始めた・モードを切り替えた） */
  function reset() {
    dirs.clear(); dirKeyOf.clear(); cancelSnap(); space = null; mid = null;
    if (mulKeys.size) { mulKeys.clear(); D.lightMul(1); }
    endFly(); }

  // ---- キー（editor-app.js の keydown の頭から。true＝ここで済んだ） ----
  function keydown(e) {
    if (!D.on()) return false;
    const pane = D.pane(), on3d = pane === 'main', light = D.light(), rep = e.repeat;
    const is = id => D.hit(e, id), done = () => { e.preventDefault(); return true; };
    if (is('play')) { if (!rep) { const b = D.play(); space = b == null ? null : { code: e.code, t: performance.now(), beat: b }; } return done(); }
    if (is('goBeat')) { if (!rep) D.goBeat(); return done(); }
    if (is('muteHit')) { if (!rep) D.mute('hit'); return done(); }
    if (is('muteMetro')) { if (!rep) D.mute('metro'); return done(); }
    // 難易度: 3D の上では Ctrl+1〜5（素の 1〜5 はブラシ・色・消す道具）。ほかの上では今までどおり 1〜5（Ctrl 付きも同じ）。テンキーは使わない
    if (/^Digit[1-5]$/.test(e.code) && e.ctrlKey && !e.altKey && !e.shiftKey && !e.metaKey) { if (!rep) D.diff(+e.code.slice(5) - 1); return done(); }
    if (on3d && light) {   // LIGHTING の 3D の上: Z・X は押している間だけ（値 0／半分）。分割の入れ替え（X）より先
      const m = is('lightZero') ? 0 : is('lightHalf') ? 0.5 : null;
      if (m != null) { if (!rep) { mulKeys.set(e.code, m); D.lightMul(m); } return done(); } }
    if (is('snapPie')) {   // 短く押す＝A/B の入れ替え（離した時）・押し続ける＝分割のパイ（離して決める）
      if (!rep && !D.pieOpen()) { cancelSnap(); snapCode = e.code; snapT = setTimeout(() => { cancelSnap(); D.snapPie(); }, HOLD_MS); } return done(); }
    if (pane === 'node') return false;   // ここから下は 3D（と左上の窓）の上だけ。NLE・INFO のキーは両モード同じ
    if (on3d && is('delTool')) { if (!rep) D.setDelTool(!D.delTool()); return done(); }
    if (light) {
      if (on3d) { const c = is('lightCol1') ? 0 : is('lightCol2') ? 1 : is('lightCol3') ? 2 : is('noteFlip') ? -1 : null;   // 色（Alt+Q＝赤⇄青）。ブラシだけを変える（置いてある物は中クリック）
        if (c != null) { if (!rep) { D.setDelTool(false); D.lightColor(c); } return done(); } }
      for (const id in LIGHT_KEYS) if (is(id)) { if (!rep) { D.setDelTool(false); D.lightBehav(LIGHT_KEYS[id]); } return done(); }
    }
    else {
      const d = dirOf(e);
      if (d) { if (!rep) { alt = d.alt; dirKeyOf.set(e.code, d.k); applyDir(d.k.length === 2 ? DIR_OF[d.k] : dirs.press(d.k)); } return done(); }
      if (e.altKey && !e.ctrlKey && !e.metaKey && !e.shiftKey && plain(e, 'noteDot')) { if (!rep) D.dirHover(8); return done(); }
      if (is('noteDot')) { if (!rep) D.dirBrush(8); return done(); }
      if (on3d) for (const [id, kind] of [['brushRed', 'red'], ['brushBlue', 'blue'], ['brushBomb', 'bomb'], ['brushWall', 'wall']]) if (is(id)) { if (!rep) D.brush(kind); return done(); } }
    for (const [id, kind] of [['mirror', 'lr'], ['mirrorColor', 'color'], ['mirrorTime', 'time']]) if (is(id)) { if (!rep) D.flip(kind); return done(); }
    for (const id in MOVES) if (is(id)) { D.move(...MOVES[id]); return done(); }   // 押し続けると続けて動く
    if (is('pasteOver')) { if (!rep) D.pasteOver(); return done(); }
    if (is('camReset')) { if (!rep) D.camReset(); return done(); }
    return on3d && /^Numpad\d$/.test(e.code);   // 割り当ての無いテンキーの数字（0）は、3D の上では何もしない（難易度を変えない）
  }
  addEventListener('keyup', e => {
    if (!D.on()) return;
    const k = dirKeyOf.get(e.code);
    if (k) { dirKeyOf.delete(e.code); if (k.length === 1) applyDir(dirs.release(k, performance.now()), true); }
    if (mulKeys.delete(e.code)) D.lightMul(mulKeys.size ? [...mulKeys.values()].pop() : 1);
    if (snapCode === e.code && snapT) { cancelSnap(); D.snapSwap(); }
    if (space && space.code === e.code) { const s = space; space = null; if (D.playing() && performance.now() - s.t >= SPACE_MS) D.playCancel(s.beat); }
  });
  // F5〜F8＝視点を呼ぶ・Ctrl＝覚える（Shift＝別の 4 つ）。F5 は文字の欄・画面を開いている間も、ページの読み直しをさせない
  addEventListener('keydown', e => {
    if (!D.on() || !/^F[5-8]$/.test(e.key) || e.altKey || e.metaKey) return;
    e.preventDefault();
    if (e.repeat || inField(e) || D.dialogOpen()) return;
    e.stopPropagation();
    const i = +e.key[1] - 5 + (e.shiftKey ? 4 : 0);
    if (e.ctrlKey) D.camStore(i); else D.camRecall(i);
  }, true);
  // Alt を離した時に、窓のメニューへ入力が移らないように（押した時の分は editor-app.js にある）
  addEventListener('keyup', e => { if (e.key === 'Alt' && D.on()) e.preventDefault(); });

  // ---- 飛ぶカメラ（右ボタンを押している間） ----
  const FLY_KEY = e => ({ w: 'w', a: 'a', s: 's', d: 'd', ' ': 'up', Control: 'down' })[low(e.key)] || ({ KeyW: 'w', KeyA: 'a', KeyS: 's', KeyD: 'd' })[e.code] || null;
  function startFly(e) {
    if (fly) return;
    reset();
    fly = { id: e.pointerId, x: e.clientX, y: e.clientY, keys: new Set(), at: performance.now() };
    if (e.ctrlKey) fly.keys.add('down');
    try { D.cv.setPointerCapture(e.pointerId); } catch (_) {}   // 窓の外へ出ても動き・離したのが届く（ポインターロックは使わない）
    D.flyStart(); }
  function endFly() {
    if (!fly) return; const f = fly; fly = null;
    try { D.cv.releasePointerCapture(f.id); } catch (_) {} }
  addEventListener('keydown', e => {   // 飛んでいる間: 動くキー以外も含めて、ほかのショートカットへ渡さない
    if (!fly || inField(e)) return;
    const k = FLY_KEY(e); if (k) fly.keys.add(k);
    e.preventDefault(); e.stopImmediatePropagation();
  }, true);
  addEventListener('keyup', e => { if (fly) { const k = FLY_KEY(e); if (k) fly.keys.delete(k); } }, true);
  addEventListener('pointermove', e => {
    if (!fly) return;
    if (!(e.buttons & 2)) { endFly(); return; }   // 離したのが届かなかった
    const dx = e.clientX - fly.x, dy = e.clientY - fly.y; fly.x = e.clientX; fly.y = e.clientY;
    if (dx || dy) D.flyTurn(dx, dy);
  }, true);
  addEventListener('pointerup', e => { if (fly && e.button === 2) endFly(); }, true);
  // 右ボタンを 3D の上で押したら、離した所（NLE の上など）で右クリックのメニューを出さない
  let rightOn3d = false;
  addEventListener('pointerdown', e => { rightOn3d = D.on() && e.button === 2 && e.target === D.cv; }, true);
  addEventListener('contextmenu', e => { if (rightOn3d) { rightOn3d = false; e.preventDefault(); e.stopPropagation(); } }, true);
  D.cv.addEventListener('lostpointercapture', e => { if (fly && e.pointerId === fly.id) endFly(); });
  addEventListener('pointercancel', reset);
  addEventListener('blur', reset);
  document.addEventListener('visibilitychange', () => { if (document.hidden) reset(); });

  // ---- 中ボタン（動かさずに離した時だけ） ----
  document.getElementById('main').addEventListener('pointerdown', e => {
    if (!D.on() || e.button !== 1 || e.target !== D.cv) return;
    mid = e.ctrlKey || e.altKey || e.metaKey ? null : { x: e.clientX, y: e.clientY, shift: e.shiftKey };
  }, true);
  addEventListener('pointermove', e => { if (mid && Math.hypot(e.clientX - mid.x, e.clientY - mid.y) >= CLICK_PX) mid = null; }, true);
  addEventListener('pointerup', e => { if (e.button !== 1 || !mid) return; const m = mid; mid = null; D.midClick(e, m.shift); });

  return {
    keydown, reset, startFly,
    /** 毎フレーム: 斜めの猶予・飛ぶカメラの移動 */
    tick() {
      if (dirs.due != null) applyDir(dirs.tick(performance.now()), true);
      if (fly) { const now = performance.now(), dt = Math.min(0.1, (now - fly.at) / 1000); fly.at = now; if (fly.keys.size) D.flyMove(fly.keys, dt); } },
    flying: () => !!fly,
    /** 中ボタンを押して、まだ動かしていないか（この間はカメラを回さない） */
    midHeld: () => !!mid,
    dbg: () => ({ held: [...dirs.held], fly: fly ? [...fly.keys] : null, mid: !!mid, snapWait: !!snapT, space: !!space }),
  };
}
