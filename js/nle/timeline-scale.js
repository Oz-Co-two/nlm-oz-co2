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

// ---- NLE・Music・スペクトログラムの上の素のホイール（2026-12-21・利用者と決めた形。docs/開発メモ/NLEと編集.md「NLE の上のホイールの量」） ----
/** 1 回の量の上限（拍） */
export const WHEEL_BEATS_MAX = 16;
/** 1 回の量 U（拍）: 見えている幅の約 20 分の 1 になる 2 のべき（1, 2, 4, 8, 16）＝いつも拍の線に止まれる。0＝分割どおり（editor-app.js の stepBeat）に動く
 *  （拡大していて U が 1 拍より小さい・数字の分割の方が大きい）。span＝見えている拍の数・snap＝数字の分割（拍） */
export function wheelBeats(span, snap) {
  const u = Math.min(WHEEL_BEATS_MAX, 2 ** Math.floor(Math.log2(span / 16) + 1e-9));   // 1e-9＝拡大・縮小の掛け算で 31.999… になった 32 拍も 32 拍として扱う
  return u >= 1 && !(snap > u) ? u : 0;
}
/** 行き先: from から向きの先（dir＝±1）にある u の倍数の拍（ちょうど倍数の上なら隣）。0 より前へは行かない。
 *  back（拍）＝再生中に戻る時、通ってからこの内（u の半分まで）の線は飛ばす。飛ばさないと、戻った線をすぐ通り過ぎるので、続けて回しても同じ線へ戻るだけになる */
export function wheelTo(from, dir, u, back = 0) {
  let n = dir > 0 ? Math.floor(from / u + 1e-6) + 1 : Math.ceil(from / u - 1e-6) - 1;
  if (dir < 0 && from - n * u < Math.min(back, u / 2)) n--;
  return Math.max(0, n * u);
}
/** wheel イベントの量（普通のマウスの 1 目盛り＝1・手前へ＝正）。wheelDeltaY は Windows の「1 度にスクロールする行数」に関わらず 1 目盛り 120
 *  ＝行数を減らしている人の 1 目盛りも 1（deltaY だけで見ると 1/3 になり、1 回で動かない）。無ければ deltaY（100px・3 行＝1 目盛り） */
export function wheelAmount(e) {
  const n = e.wheelDeltaY ? e.wheelDeltaY / 120 : e.deltaMode === 1 ? e.deltaY / 3 : e.deltaMode === 2 ? e.deltaY : e.deltaY / 100;
  return Math.sign(e.deltaY) * Math.abs(n);
}
/** これだけ間（ミリ秒）が空いたら、ためた分を捨てる */
export const WHEEL_GAP_MS = 300;
/** 細かく刻むホイール・タッチパッドの小さい量をためて 1 段ずつにする。st＝ためている所（{acc, t}・呼ぶ側が持つ）・d＝wheelAmount の量・now＝ミリ秒。
 *  戻り値＝今 1 段動くか。普通のマウスの 1 目盛りは必ず 1 回で動く。向きを変えた時・間が空いた時は、ためた分を捨てる */
export function wheelNotch(st, d, now) {
  if (now - st.t > WHEEL_GAP_MS || st.acc * d < 0) st.acc = 0;
  st.t = now; st.acc += d;
  if (Math.abs(st.acc) < 0.9) return false;   // 0.9＝小数の足し算の誤差の分だけ低く（1/8 目盛りずつなら 8 回で 1 段のまま）
  st.acc = 0; return true;
}
