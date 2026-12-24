// 曲の終わりを詰める（2026-12-21・利用者の要望「曲の終わりの無音・小さな音・もうノーツの無い範囲が延々と流れるのが無駄。任意で切りたい」）の計算。
// DOM を使わない。画面は song-tail-dialog.js、本体（履歴・再生・書き出し）との橋渡しは editor-app.js の「曲の終わりを詰める」。
// 仕様・決めた事は docs/開発メモ/音と書き出し.md「曲の終わりを詰める」。
//
// 元の音源のファイルは変えない。切る所は今ある Music の区間（editor-app.js の msegs()＝{beat, off, dur}）の終わりを縮める形で持つ（右端のドラッグと同じ形）。
// ここで使う区間 segs は、それに at（区間の頭の、曲頭からの秒）を足した物。元の音源の秒＝off0（無音追加。0 以下）＋ off ＋ 区間の頭からの秒。

export const TAIL_KEEP = 2;                              // 最後の物の終わりから必ず残す秒（AutoModder の Cold End は 2 秒以上を求める）
export const DB_MIN = -50, DB_MAX = -20, DB_DEF = -30;   // ①「音が小さくなった所」: 曲の大きい所より何 dB 小さければ切るか
export const AFTER_MIN = 2, AFTER_MAX = 15, AFTER_DEF = 3, AFTER_STEP = 0.5;   // ②「最後のノーツの後」に残す秒
export const FADE_MAX = 5, FADE_STEP = 0.5, FADE_DEF = 2;                      // フェードアウトの秒
const HOP = 0.01;          // 音の大きさを見る細かさ（秒）
const SPREAD = 2;          // 大きさは前後この数のコマと合わせた平均（50ms＝短い雑音 1 つで「まだ鳴っている」と数えない）
const LOUD = 0.95;         // 曲の大きい所＝鳴っているコマを小さい順に並べた 95% の所（一番大きい一瞬では決めない）
const SILENT = 1e-7;       // これ以下の強さ（−70dB）は鳴っていない
const PIECE = 0.1;         // 区間の頭のすぐ後ろで切る時に、残す一番短い長さ（秒）
const EPS = 1e-6;

/** 音の大きさの表。chs＝チャンネルごとの Float32Array・sr＝1 秒の数。→ {hop, pw: 50ms の平均の強さ, pk: 10ms の頂点（波形の絵）, ref: 曲の大きい所の強さ（全部無音なら 0）, top: 頂点の最大} */
export function tailLevels(chs, sr) {
  const w = Math.max(1, Math.round(sr * HOP)), len = Math.max(0, ...chs.map(c => c.length)), n = Math.ceil(len / w);
  const raw = new Float32Array(n), pk = new Float32Array(n), pw = new Float32Array(n);
  let top = 0;
  for (const c of chs) for (let i = 0, k = 0; i < c.length; k++) {
    let s = 0, m = pk[k]; const e = Math.min(c.length, i + w), d = e - i;
    for (; i < e; i++) { const v = c[i]; s += v * v; if (v > m) m = v; else if (-v > m) m = -v; }
    raw[k] += s / d / chs.length; pk[k] = m; if (m > top) top = m;
  }
  let sum = 0, cnt = 0;   // 前後 SPREAD コマずつの平均を、足し引きで
  for (let k = 0; k < Math.min(n, SPREAD); k++) { sum += raw[k]; cnt++; }
  for (let k = 0; k < n; k++) {
    if (k + SPREAD < n) { sum += raw[k + SPREAD]; cnt++; }
    if (k - SPREAD - 1 >= 0) { sum -= raw[k - SPREAD - 1]; cnt--; }
    pw[k] = Math.max(0, sum / cnt);
  }
  const on = pw.filter(v => v > SILENT).sort();
  return { hop: w / sr, pw, pk, top, ref: on.length ? on[Math.min(on.length - 1, Math.floor(on.length * LOUD))] : 0 };
}

/** 区間の終わりの秒の一番後ろ（曲の終わり）。区間が無ければ 0 */
export const endOf = segs => segs.reduce((m, s) => Math.max(m, s.at + s.dur), 0);

/** 詰める前の形: 一番後ろで鳴り終わる区間を、元の音源の終わりまで延ばした区間の並び（その続きの音を別の区間が使っていれば、その手前まで＝同じ音を 2 回鳴らさない）。
 *  音源の終わりより後ろまで延ばしてあれば（無音）、音源の終わりまでに直す。D＝元の音源の長さ */
export function fullSegs(segs, off0, D) {
  if (!segs.length) return [];
  const i = segs.reduce((b, s, j) => (s.at + s.dur > segs[b].at + segs[b].dur + EPS ? j : b), 0), s = segs[i], src = off0 + s.off, end = src + s.dur;
  let lim = D;
  for (const o of segs) { const os = Math.max(0, off0 + o.off); if (o !== s && os >= end - 1e-3) lim = Math.min(lim, os); }
  const dur = lim - src;
  return segs.map((o, j) => (j === i && dur > 0 ? { ...o, dur } : { ...o }));
}
/** 今、曲の終わりが詰めてあるか（右端を手で縮めた・後ろの区間を消した時も） */
export const isTrimmed = (segs, off0, D) => segs.length > 0 && endOf(fullSegs(segs, off0, D)) - endOf(segs) > 0.02;

/** x 秒で切った区間の並び: 後ろの区間は消し、またぐ区間は縮める（at は外す＝musicSegs にそのまま入る形） */
export function cutSegs(segs, x) {
  const out = [];
  for (const { at, ...s } of segs) { const len = x - at; if (len > EPS) out.push(len < s.dur ? { ...s, dur: len } : s); }
  return out;
}

/** 0.1 秒の目盛りへ切り上げる（画面に出す値＝本当の値。切り上げ＝残す秒が足りなくならない） */
const up = x => Math.ceil(x * 10 - 1e-4) / 10;
/** これより前では切れない秒: 最後の物の終わり（last・無ければ null）から TAIL_KEEP 秒。計算の端数・書き出しの 1ms の丸めで 2 秒を割らないよう、1/100 秒だけ足す */
export const lowest = last => (last == null ? TAIL_KEEP : Math.ceil((last + TAIL_KEEP) * 100 - 1e-4) / 100 + 0.01);
/** 切る所 x を、切れる範囲（lo〜曲の終わり）と 0.1 秒の目盛りへ。区間の間（音の無い所）なら前の区間の終わりへ＝切った後の曲の終わりと同じ値になる
 *  （それが lo より前なら、次の区間の頭のすぐ後ろへ） */
export function fitCut(segs, x, lo) {
  const E = endOf(segs), c = Math.max(lo, up(x));
  if (!(c < E)) return E;
  if (segs.some(s => c >= s.at + PIECE - EPS && c <= s.at + s.dur + EPS)) return c;
  const prev = Math.max(0, ...segs.map(s => s.at + s.dur).filter(e => e <= c + EPS));
  if (prev >= lo - EPS) return prev;
  return Math.min(E, ...segs.filter(s => s.at + PIECE > c).map(s => s.at + PIECE));
}

/** 鳴る音の表 [[元の音源の開始秒, 終了秒, 曲頭からの秒], …]（editor-app.js の musicPieces と同じ計算・時刻の順） */
export function piecesOf(segs, off0, D) {
  const out = [];
  for (const g of segs) { let s = off0 + g.off, d = g.dur, at = g.at; if (s < 0) { at -= s; d += s; s = 0; }
    const e = Math.min(D, s + d); if (e - s > 0.001) out.push([s, e, at]); }
  return out.sort((a, b) => a[2] - b[2]);
}

/** ①: 曲の大きい所より db（負の dB）を超えて鳴る音が、そこから後ろにもう無い所（曲頭からの秒）。1 つも無い（全部無音）なら null */
export function quietFrom(L, pieces, db) {
  if (!(L.ref > 0)) return null;
  const th = L.ref * 10 ** (db / 10);
  for (let i = pieces.length - 1; i >= 0; i--) {
    const [s, e, at] = pieces[i];
    for (let k = Math.min(L.pw.length, Math.ceil(e / L.hop - EPS)) - 1; k >= 0 && (k + 1) * L.hop > s; k--) if (L.pw[k] > th) return at + Math.min(e, (k + 1) * L.hop) - s;
  }
  return null;
}

/** 物の並び（難易度ごとの {notes, bombs, walls, arcs, chains}）の、一番後ろの終わりの拍。無ければ null */
export function lastObjectBeat(bodies) {
  let m = -Infinity;
  const put = b => { if (b > m) m = b; };
  for (const st of bodies) {
    for (const o of st.notes || []) put(+o.beat);
    for (const o of st.bombs || []) put(+o.beat);
    for (const o of st.walls || []) put(+o.beat + Math.max(0, +o.dur || 0));
    for (const o of st.arcs || []) put(Math.max(+o.b, +o.tb || 0));
    for (const o of st.chains || []) put(Math.max(+o.b, +o.tb || 0));
  }
  return Number.isFinite(m) ? m : null;
}

/** 曲の終わり end の手前 sec 秒のフェードの範囲 {a, b}（曲頭からの秒）。0 なら null。曲より長ければ曲の頭から */
export function fadeSpan(end, sec) { return sec > 0 && end > 0 ? { a: Math.max(0, end - sec), b: end } : null; }
/** フェードの大きさ（0〜1・まっすぐ下がる＝書き出しの ffmpeg の afade curve=tri と同じ形）。f＝fadeSpan */
export function fadeGain(f, s) { return !f || s <= f.a ? 1 : s >= f.b ? 0 : (f.b - s) / (f.b - f.a); }

/** 秒 → 「3:05.2」 */
export function fmtSec(sec) { const n = Math.round(Math.max(0, sec) * 10), m = Math.floor(n / 600); return `${m}:${String(Math.floor(n % 600 / 10)).padStart(2, '0')}.${n % 10}`; }
/** 欄の字 → 秒。「3:05.2」「185.2」（全角・コンマの小数点も）。ほかは null */
export function parseSec(s) {
  const v = String(s ?? '').normalize('NFKC').trim().replace(/^([\d:]*)[,、。](\d+)$/, '$1.$2'), m = v.match(/^(?:(\d{1,3}):)?(\d{1,5}(?:\.\d*)?|\.\d+)$/);
  if (!m || (m[1] != null && +m[2] >= 60)) return null;
  return (+m[1] || 0) * 60 + parseFloat(m[2]);
}
