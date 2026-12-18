// タイムラインの目盛りの計算（DOM を使わない・2026-12-17）。
// 数字と縦の線の間引きをここ 1 か所で決める（NLE の数字の目盛り・拍の線・Music の拍の線・メトロノームの拍の線）。
// 自前の目盛りを持つ画面も、自分で段を決めずにこれを使う。

/** 拍の数字の左右に空ける間（px）と、数字と数字の間隔の下限（px・2 桁までの数字は今までどおりの詰まり方） */
export const NUM_GAP = 6, NUM_MIN_PX = 22;
/** 縦の線の間隔の下限（px）。これより詰まると線が縞に見える */
export const LINE_MIN_PX = 4;
const STEP_MAX = 4096;   // 段の上限（拍）。画面の幅が 0 に近い時も必ず終わる

/** 拍の数字を何拍ごとに描くか（1, 2, 4, 8, 16, 32…）。ppb＝1 拍の画面の幅（px）・labelW＝見えている一番大きい数字の幅（px）。
 *  数字と数字の間が必ず NUM_GAP 以上空く、一番細かい段を返す */
export function beatNumStep(ppb, labelW) {
  const need = Math.max(NUM_MIN_PX, (+labelW || 0) + NUM_GAP);
  let s = 1;
  while (s < STEP_MAX && !(s * ppb >= need)) s *= 2;
  return s;
}

/** 拍の縦の線を何拍ごとに描くか（1, 4, 8, 16…）。間隔が LINE_MIN_PX 以上になる一番細かい段。min＝その画面の元の細かさ（Music は 4 拍ごと） */
export function beatLineStep(ppb, min = 1) {
  let s = Math.max(1, min);
  while (s < STEP_MAX && !(s * ppb >= LINE_MIN_PX)) s = s < 4 ? 4 : s * 2;
  return s;
}

/** つかんだ再生位置が、窓の端からこの幅（px）に入ったら窓を送る */
export const EDGE_PX = 24;
/** 窓を送る速さ（1 秒に窓の幅の何倍か。右へ＝正・左へ＝負・端から離れていれば 0）。x＝マウス・lo／hi＝目盛りの左端と右端（同じ座標の px）。
 *  端へ入った所はゆっくり（0.25）、外へ出るほど速い（端から 40px 外で 1.25＝これ以上は速くならない） */
export function edgeScrollRate(x, lo, hi) {
  const d = x > hi - EDGE_PX ? x - (hi - EDGE_PX) : x < lo + EDGE_PX ? x - (lo + EDGE_PX) : 0;
  return d ? Math.sign(d) * (0.25 + Math.min(1, Math.abs(d) / 64)) : 0;
}
