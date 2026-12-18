// 選んだ物の左右反転・色の反転・時間の反転と、壁のホイールの計算（2026-12-17・ChroMapper モード）。DOM・THREE を使わない。物は書き換えず、変える所だけを返す
// （確かめは tests/unit_js/test_obj_flip.py）。クリップ丸ごとの左右反転（NLE の右クリック）は editor-app.js の mirrorClip（向き・巻き方向の表はここの物を使う）。
export const MIR_D = { 0: 0, 1: 1, 2: 3, 3: 2, 4: 5, 5: 4, 6: 7, 7: 6, 8: 8 };   // 左右ミラーの向き
export const MIR_M = { 1: 2, 2: 1 };   // アークの巻き方向（0=まっすぐ・1=時計回り・2=反時計回り）。鏡に映すと逆回り
export const MIR_ET = { 2: 3, 3: 2, 12: 13, 13: 12 };   // ライトの左右の組（L/R LASER・L/R SPEED）。ほかは対が無い

/** 角度の微調整（raw.a）を逆回りにした raw（無ければ今の raw）。raw はほかの物と共有していることがあるので作り直す */
export function mirrorRaw(raw) { const a = raw && raw.a; return typeof a === 'number' && a ? { ...raw, a: -a } : raw; }

/** 物 o を左右反転した時に変わる所。color=false なら位置と向きだけ・pos=false なら色だけ */
export function mirrorPatch(o, { pos = true, color = true } = {}) {
  const p = {}, hasC = o.kind === 'note' || o.kind === 'arc' || o.kind === 'chain';
  if (color && hasC) p.c = o.c === 0 ? 1 : 0;
  if (!pos) return p;
  if (o.kind === 'wall') { p.x = 4 - o.x - (o.w || 1); return p; }   // 壁は幅のぶん左端を戻す
  p.x = 3 - o.x;
  if (o.kind === 'arc' || o.kind === 'chain') p.tx = 3 - o.tx;
  if (hasC) p.d = MIR_D[o.d] ?? o.d;
  if (o.kind === 'arc') { p.tc = MIR_D[o.tc] ?? o.tc; p.m = MIR_M[o.m] ?? o.m; }
  if (o.kind === 'note' && mirrorRaw(o.raw) !== o.raw) p.raw = mirrorRaw(o.raw);
  return p; }

/** 物の始まり・終わりの拍 */
export function spanOf(o) {
  if (o.kind === 'arc' || o.kind === 'chain') return [o.b, o.tb];
  return [o.beat, o.beat + (o.kind === 'wall' ? o.dur || 0 : 0)]; }
/** 物の集まりの拍の範囲 [始まり, 終わり] */
export function rangeOf(objs) {
  let a = Infinity, b = -Infinity;
  for (const o of objs) { const [x, y] = spanOf(o); a = Math.min(a, x); b = Math.max(b, y); }
  return [a, b]; }

/** 時間の反転: 範囲 [a,b] の中で前後を入れ替えた時に変わる所。tidy＝拍の最後の桁をそろえる関数（beatTidy）。
 *  - ノーツ・ボム: 拍だけ（向き・マスはそのまま＝ChroMapper と同じ）
 *  - 壁: 終わりが始まりになる（長さはそのまま）
 *  - アーク: 頭と尾が入れ替わる（マス・向き・曲がりも）＝両端のノーツとつながったまま
 *  - チェーン: ひとまとまりのまま時間だけ（頭は先に切る所なので入れ替えない） */
export function timeFlipPatch(o, [a, b], tidy = v => v) {
  const f = t => tidy(a + (b - t));
  if (o.kind === 'arc') return { b: f(o.tb), tb: f(o.b), x: o.tx, y: o.ty, tx: o.x, ty: o.y, d: o.tc ?? o.d, tc: o.d, mu: o.tmu, tmu: o.mu };
  if (o.kind === 'chain') return { b: f(o.tb), tb: f(o.b) };
  return { beat: f(spanOf(o)[1]) }; }

/** 壁の上の端・下の端を 1 段ずつ（dir=+1 上へ・-1 下へ）。変わらない（盤の端・厚さ 1 段より薄くなる・全高の壁）時は null */
export function wallEdgePatch(o, edge, dir) {
  const h = o.h || 1, top = o.y + h - 1;
  if (h > 3) return null;
  if (edge === 'top') { const t = top + dir; return t < o.y || t > 2 ? null : { h: t - o.y + 1 }; }
  const y = o.y + dir; return y < 0 || y > top ? null : { y, h: top - y + 1 }; }

/** ライトの値 i の赤⇄青（消灯・白は null＝変えない） */
export function lightFlipI(i) { return i >= 1 && i <= 4 ? i + 4 : i >= 5 && i <= 8 ? i - 4 : null; }
