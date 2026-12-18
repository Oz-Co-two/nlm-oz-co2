// 右ボタンを押している間だけ飛ぶカメラの計算（2026-12-17・ChroMapper モード）。DOM・THREE を使わない（確かめは tests/unit_js/test_fly_cam.py）。
// 向きは yaw（横・0＝奥の +z）・pitch（縦・+＝上）のラジアン。座標は 3D ビューと同じ（x=横・y=高さ・z=奥）。
export const FLY_SPEED = 9;          // 1 秒に進む量（マス約 15 個ぶん＝ChroMapper の初めの速さと同じくらい）。環境設定のカメラ速度「パン」を掛ける
export const FLY_ROT = 0.0035;       // 1px で回る角度（ラジアン）。環境設定の「回転」を掛ける
export const FLY_PITCH = 1.48;       // 真上・真下の手前（約 85°）で止める
const FWD = 10;                      // 見ている先に床が無い時の、注視点までの距離

/** 見ている向き（長さ 1 の [x,y,z]）→ {yaw,pitch} */
export function flyAngles([x, y, z]) { return { yaw: Math.atan2(x, z), pitch: Math.atan2(y, Math.hypot(x, z)) }; }
/** {yaw,pitch} → 見ている向き */
export function flyDir({ yaw, pitch }) { const c = Math.cos(pitch); return [Math.sin(yaw) * c, Math.sin(pitch), Math.cos(yaw) * c]; }
/** マウスを (dx,dy)px 動かした後の向き。画面の右＝−x（3D ビューはレーンの並びが画面と逆）なので、右へ動かすと yaw は減る */
export function flyTurn(a, dx, dy, k = 1) {
  return { yaw: a.yaw - dx * FLY_ROT * k, pitch: Math.max(-FLY_PITCH, Math.min(FLY_PITCH, a.pitch - dy * FLY_ROT * k)) }; }
/** 押しているキー（'w','a','s','d','up','down' の Set）→ dt 秒に動く量 [x,y,z]。W/S＝見ている向きへ前後・A/D＝左右・Space/Ctrl＝真上・真下 */
export function flyMove(a, keys, dt, k = 1) {
  const on = (p, m) => (keys.has(p) ? 1 : 0) - (keys.has(m) ? 1 : 0);
  const f = on('w', 's'), r = on('d', 'a'), u = on('up', 'down');
  if (!f && !r && !u) return null;
  const d = flyDir(a), rx = -Math.cos(a.yaw), rz = Math.sin(a.yaw);   // 画面の右
  const v = [d[0] * f + rx * r, d[1] * f + u, d[2] * f + rz * r], n = Math.hypot(...v) || 1, s = FLY_SPEED * k * dt / Math.max(1, n);
  return v.map(x => x * s); }
/** 注視点までの距離: 見ている床の点まで（近すぎ・遠すぎ・床が見えない時は既定）。回転（中ドラッグ）・「再生ヘッドにジャンプ」の基準になる */
export function flyDist([, py], [, dy]) { const t = dy < -0.03 ? py / -dy : Infinity; return t >= 1 && t <= 30 ? t : FWD; }
/** 覚えた視点（保存の文字）→ 長さ 8 の並び。読めない・数でない物は null */
export function parseCamMem(s) {
  let j = null; try { j = JSON.parse(s); } catch (_) {}
  const v3 = a => Array.isArray(a) && a.length === 3 && a.every(n => typeof n === 'number' && isFinite(n) && Math.abs(n) < 1e4);
  const src = j && Array.isArray(j.s) ? j.s : [];
  return Array.from({ length: 8 }, (_, i) => src[i] && v3(src[i].pos) && v3(src[i].tgt) ? { pos: src[i].pos.slice(), tgt: src[i].tgt.slice() } : null); }
