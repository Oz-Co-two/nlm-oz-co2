// 打点（「打点で置く補助」）の、DOM を使わない部品（2026-12-13）。画面は onset-pane.js、打点を拾う・寄せる計算は Python（song_analysis/・serve.py の
// /__analysis/onsets・onsetSnap）。形の仕様は docs/開発メモ/打点.md（「打点の形」「寄せた結果」「画面（打点モード）」）。
//  - checkOnsets: 打点の形（.nlmf の onsets＝ファイル由来・ANP が送り込む物）を、Python の onset_snap.check_onsets と同じ決まりで確かめる
//  - cleanSnap: サーバーが返した寄せた結果を、打点の形と合わせて確かめ、描く・選ぶのに使う形（種類ごとの型付き配列・q の順）にする
//  - gridOf / gridKey: 目盛り（editor-app.js の anaGrid）の 5 つの値と、比べるための文字（鍵の順を bpm・leadMs・tp・mb・ms にそろえる）
//  - defaultRegions / splitRegion / joinRegions / regionAt / sameKey: 区間（頭の拍の並び・最後の区間は曲の終わりまで）
//  - autoLines / autoPick: 区間の初めの選択（区間ごとに 歌 → ドラム → ベース → その他 の順で、ある・鳴っている最初の 1 つだけをオン。寄せた結果で測る）
//  - checkPick / packPick: 区間と選択（保存の形 pick）の確かめと書き出し
//  - prepLine / pickOf / T / G: 量（つまみ 0〜1）から選ぶ打点（連続・単調＝上げれば足されるだけ・下げれば減るだけ）。歌の弱い打点（前の音符にまとめた物＝
//    寄せた結果の m が 1・2）は量が 0.5 を超えた所からだけ、立ち上がりの強い順（weakP）に出る。ほかの所（区間の初めの選択・曲の終わり）は弱い打点を数えない
//  - computeUse: 区間ごとに、オンにしたパートの選んだ打点を合わせた「使う打点」（拍×12 の昇順・同じ拍は 1 つ）
//  - lowerBound: 並んだ配列の二分探索（描く・飛ぶ先を探すのに使う＝毎回全部をなめない）
//  - paneSizes: 打点モードの欄の高さ → 各行の高さ・文字と溝の部品の倍率（小さい形 ⇔ 大きい形）/ vocalBoxes・pitchRange: 歌の箱（始まり・終わり・高さの範囲）
//  - regionUses / gridStep / navStep / navSnap: 分割「打点」の飛び方と置く拍（使う打点・打点を使わない区間は数字の分割の目盛り。docs/開発メモ/打点.md「分割『打点』」）

export const VER = 1;            // 打点の形の版（Python の onset_snap.VER と同じ）
export const SNAP_VER = 2;       // 寄せた結果の形の版（onset_snap.SNAP_VER）
export const PICK_VER = 1;       // 区間と選択（pick）の形の版
export const Q = 12;             // 寄せた先の拍の整数＝拍 × 12（1/4 拍と 1/3 拍が両方とも整数）
export const KINDS = Object.freeze(['kick', 'snare', 'hihat', 'other', 'bass', 'vocal']);
export const DRUM_KINDS = Object.freeze(['kick', 'snare', 'hihat']);
export const LINES = Object.freeze(['vocal', 'drums', 'bass', 'other']);   // 画面のライン（上から）
export const LINE_KINDS = Object.freeze({ vocal: ['vocal'], drums: DRUM_KINDS, bass: ['bass'], other: ['other'] });
// 確かめの上限（Python の onset_snap と同じ値）
export const LIMITS = Object.freeze({ sMax: 1000, midiMax: 1270, riseMax: 2000, dipMax: 200, perKind: 100000, total: 300000, dur: 4 * 3600, endSlack: 64,
  regions: 4000, key: 8, beat: 1e6, snapPerKind: 1000000, qMax: 12 * 1e6, eAbs: 1e7, lnMax: 1e9 });
export const DEF_BARS = 8;       // 構成の解析が無い時の区間の既定＝8 小節（4 拍 × 8）
export const BAR_BEATS = 4;
export const DEF_AMT = 0.5;      // 量の初め（パートをオンにした時の真ん中）
// 寄せた結果がまだ無い時（開いた直後・寄せ直し中）の仮の選択: ドラム（キック・スネア）だけオン。寄せた結果が届いたら autoPick の選択にする（onset-pane.js）
export const DEF_ON = Object.freeze({ vocal: false, drums: true, bass: false, other: false });
export const DEF_DRUM = Object.freeze({ kick: true, snare: true, hihat: false });   // ドラムの中身の初め（autoPick でも同じ）
// 区間の初めの選択（利用者の決定・2026-12-13）: 区間ごとに AUTO_ORDER の順で、ある・鳴っている最初の 1 つのラインだけをオン（量 DEF_AMT）。どれも無い区間は全部オフ
// （自分で取る区間）。測るのは区間の中の拍のマス（整数の拍 k の [k, k+1)）。値と理由は docs/開発メモ/打点.md「区間の初めの選択」（本物の曲の打点で測って決めた）:
//  歌   ＝強さ s 以上の歌の音符が、頭の拍（寄せる前の位置）から長さの分まで覆う拍のマスの割合が fill 以上（ANP の music.sing と form._fill と同じ測り方。
//         弱い打点は数えない＝長さはまとめた先の音符に入っている）
//  ドラム（キック・スネア）・ベース＝強さ s 以上の打点が、その拍のマスから ring 拍のマスを覆う割合が fill 以上
//  その他＝強さ s 以上の打点が区間に 1 つでもある（最後の頼み＝無ければ全部オフ）
export const AUTO_ORDER = Object.freeze(['vocal', 'drums', 'bass', 'other']);
export const AUTO = Object.freeze({
  vocal: Object.freeze({ s: 300, fill: 0.5 }),            // ANP の VOCAL_S（0.3）と form._fill（0.5）
  drums: Object.freeze({ s: 400, ring: 1, fill: 0.5 }),   // 0.4＝寄せ方の「強いキック・スネア」と同じ値。打点のある拍が半分以上
  bass: Object.freeze({ s: 300, ring: 2, fill: 0.5 }),    // 伸ばす音を 2 拍分とみる（1 小節に 1 つの打点でも 4 マスの半分）
  other: Object.freeze({ s: 100 }),                       // 0.1 未満は鳴っている間の揺れのことが多い（「打点の形」）
});
// 選び方の重み（後で遊んで決める）: 拍の中の位置（拍の頭・半拍・1/4 拍・1/3 拍）・種類・つまみ a から下限 T(a)・最短の間 G(a)（拍）の端の値
export const PICK = Object.freeze({
  posW: Object.freeze([1.0, 0.8, 0.6, 0.55]),
  kindW: Object.freeze({ vocal: 1 / 0.75, kick: 1, snare: 1, hihat: 0.7, bass: 1, other: 1 }),
  tMax: 1.0, tMin: 0.0,          // a=0 で p≥1（その区間で一番強い拍の頭だけ）→ a=1 で全部
  gMax: 1.0, gMin: 1 / 12,       // a=0 で 1 拍あける → a=1 で 1/12 拍（＝別の拍なら全部）
  // 歌の弱い打点（寄せた結果の m が 1・2＝前の音符にまとめた物）の優先度の上限。T(DEF_AMT)＝0.5 より小さく保つ（量 0.5 までは出ない＝使う打点が弱い打点の無い時と同じ）
  weakMax: 0.49,
  // 弱い打点の優先度（weakP・立ち上がり rise と谷 dip（dB）から）。人の譜面 150 曲で測って決めた（docs/開発メモ/打点.md「弱い打点の順」）:
  //  確からしい物（rise が sure 以上、または、maybe 以上で谷が dip 以上）＝ rise が maybe → full で topMin → weakMax（量 0.51〜0.59 で出る）
  //  残り＝ restMax × ロジスティック曲線（中央 mid・幅 width＝残りの立ち上がりの分布に合わせた＝量 0.61〜1.0 で、立ち上がりの強い順に同じくらいずつ出る）
  weak: Object.freeze({ sure: 0.9, maybe: 0.7, dip: 1, full: 1.1, topMin: 0.41, restMax: 0.39, mid: 0.54, width: 0.08 }),
  // 立ち上がりと谷の列の無い打点（拾い方の版 1 の物・ANP が作った物）の優先度＝weakMax × 強さの比 × 位置の重み × weakW[m]＝高さの変わった物（m=2）から先に出る
  weakW: Object.freeze([1, 0.6, 1]),
});

const isInt = (v, lo, hi) => typeof v === 'number' && Number.isInteger(v) && v >= lo && v <= hi;
const isNum = (v, lo, hi) => typeof v === 'number' && Number.isFinite(v) && v >= lo && v <= hi;
const isObj = v => !!v && typeof v === 'object' && !Array.isArray(v);
const fieldsOf = k => (k === 'vocal' ? ['t', 's', 'len', 'midi', 'weak'] : ['t', 's']);
const OPT_VOCAL = ['rise', 'dip'];   // 歌の、無くてもよい列（立ち上がり × 1000・谷 dB × 10）。2 つそろった時だけ使う（Python の OPT_VOCAL と同じ）
const clamp01 = a => (typeof a === 'number' && Number.isFinite(a) ? Math.max(0, Math.min(1, a)) : 0);
const CTRL_RE = /[\u0000-\u001F\u007F-\u009F​-‏‪-‮⁠-⁩﻿]/g;

/** 打点の形（ファイル由来）を確かめる。Python の check_onsets と同じ決まり（知らない種類・項目は捨てる・知っている項目の形が違えば全体を断る。
 *  歌の無くてもよい列は、ある物だけを同じ決まりで確かめ、2 つそろった時だけ写しに入れる）。
 *  戻り値 {ok:true, onsets:知っている項目だけの写し} / {ok:false, why}。JSON を読んだ後なので 1.0 と 1 は見分けられない（どちらも整数）＝送り直す時は整数になる */
export function checkOnsets(obj) {
  const bad = why => ({ ok: false, why });
  if (!isObj(obj) || obj.ver !== VER) return bad('ver');
  const calc = obj.calc === undefined ? 0 : obj.calc, unit = obj.unit, dur = obj.dur;
  if (!isInt(calc, 0, 1e6)) return bad('calc');
  if (!(Array.isArray(unit) && unit.length === 2 && isInt(unit[0], 1, 1e6) && isInt(unit[1], 1, 1e7) && unit[0] / unit[1] <= 0.05)) return bad('unit');
  if (!isNum(dur, 0, LIMITS.dur) || dur <= 0) return bad('dur');
  const audio = obj.audio === undefined ? '' : obj.audio, sep = obj.sep === undefined ? '' : obj.sep;
  if (typeof audio !== 'string' || audio.length > 64 || typeof sep !== 'string' || sep.length > 40) return bad('audio');
  const parts = obj.parts;
  if (!isObj(parts)) return bad('parts');
  const end = Math.floor(dur * unit[1] / unit[0]) + LIMITS.endSlack;   // 元の音源の終わり（時刻の整数）
  const out = {};
  let total = 0;
  for (const k of KINDS) {
    let p = Object.prototype.hasOwnProperty.call(parts, k) ? parts[k] : null;
    const fs = fieldsOf(k);
    if (p == null) { p = {}; for (const f of fs) p[f] = []; }
    if (!isObj(p)) return bad(k);
    const cols = {};
    for (const f of fs) { const v = p[f]; if (!Array.isArray(v)) return bad(k + '.' + f); cols[f] = v; }
    const opt = k === 'vocal' ? OPT_VOCAL.filter(f => p[f] != null) : [];
    for (const f of opt) { if (!Array.isArray(p[f])) return bad(k + '.' + f); cols[f] = p[f]; }
    const n = cols.t.length;
    if (n > LIMITS.perKind || Object.keys(cols).some(f => cols[f].length !== n)) return bad(k + ' n');
    total += n;
    if (total > LIMITS.total) return bad('total');
    let acc = 0;
    for (const d of cols.t) { if (!isInt(d, 0, end)) return bad(k + '.t'); acc += d; }
    if (acc > end) return bad(k + '.t end');
    const lim = { s: [0, LIMITS.sMax], len: [0, end], midi: [0, LIMITS.midiMax], weak: [0, 1], rise: [0, LIMITS.riseMax], dip: [-LIMITS.dipMax, LIMITS.dipMax] };
    for (const f of Object.keys(lim)) if (f in cols && !cols[f].every(x => isInt(x, lim[f][0], lim[f][1]))) return bad(k + '.' + f);
    out[k] = {};
    for (const f of opt.length === OPT_VOCAL.length ? fs.concat(opt) : fs) out[k][f] = cols[f].slice();
  }
  return { ok: true, onsets: { ver: VER, calc, unit: [unit[0], unit[1]], dur, audio, sep, parts: out } };
}

/** 打点の形の小さな印（未保存の判定 projSig 用。中身の全部は直列化しない）: 音源の id・拾い方の版・長さ・種類ごとの数 */
export function onsetsSig(ons) {
  if (!ons) return null;
  const n = {};
  for (const k of KINDS) n[k] = ons.parts[k].t.length;
  return { a: ons.audio, c: ons.calc, d: ons.dur, n };
}

/** 種類ごとの打点の数（知らせ・診断用） */
export function kindCounts(ons) { const n = {}; for (const k of KINDS) n[k] = ons ? ons.parts[k].t.length : 0; return n; }

/** サーバーが返した寄せた結果（SNAP_VER）を確かめ、描く・選ぶ形にする: parts[種類]={i,q,e,s（打点の形の強さ）: 型付き配列・q の昇順}
 *  （歌は ln＝長さ（拍×1000）・m＝弱い打点の印（0＝ふつう・1／2＝前の音符にまとめた物）も。無ければ 0。打点の形に立ち上がりと谷の列があれば
 *  wp＝弱い打点の優先度（weakP）も・無ければ null）・info。打点の番号が打点の形の数を超える・数でない等なら null（その時は寄せ直す） */
export function cleanSnap(raw, ons) {
  if (!isObj(raw) || raw.ver !== SNAP_VER || !isObj(raw.parts) || !ons) return null;
  const parts = {};
  for (const k of KINDS) {
    const p = raw.parts[k], n = ons.parts[k].t.length, S = ons.parts[k].s, voc = k === 'vocal';
    if (p == null) { parts[k] = { i: new Int32Array(0), q: new Int32Array(0), e: new Int32Array(0), s: new Int16Array(0) }; if (voc) { parts[k].ln = new Int32Array(0); parts[k].m = new Uint8Array(0); } continue; }
    if (!isObj(p) || !Array.isArray(p.i) || !Array.isArray(p.q) || !Array.isArray(p.e)) return null;
    const m = p.i.length;
    if (m > LIMITS.snapPerKind || p.q.length !== m || p.e.length !== m) return null;
    if (voc && ['ln', 'm'].some(f => p[f] !== undefined && !(Array.isArray(p[f]) && p[f].length === m))) return null;
    let I = new Int32Array(m), Qa = new Int32Array(m), E = new Int32Array(m), Sa = new Int16Array(m), Ln = voc ? new Int32Array(m) : null, Mg = voc ? new Uint8Array(m) : null, sorted = true;
    for (let j = 0; j < m; j++) {
      const i = p.i[j], q = p.q[j], e = p.e[j];
      if (!isInt(i, 0, n - 1) || !isInt(q, 0, LIMITS.qMax) || !isInt(e, -LIMITS.eAbs, LIMITS.eAbs)) return null;
      I[j] = i; Qa[j] = q; E[j] = e; Sa[j] = S[i];
      if (Ln && p.ln) { const l = p.ln[j]; if (!isInt(l, 0, LIMITS.lnMax)) return null; Ln[j] = l; }
      if (Mg && p.m) { const w = p.m[j]; if (!isInt(w, 0, 2)) return null; Mg[j] = w; }
      if (j && (q < Qa[j - 1] || (q === Qa[j - 1] && i < I[j - 1]))) sorted = false;
    }
    if (!sorted) {   // (q, i) の順に並べ直す（Python は並べて返す＝ふつうは通らない）
      const o = Array.from({ length: m }, (_, j) => j).sort((a, b) => Qa[a] - Qa[b] || I[a] - I[b]);
      const re = (A, C) => { const B = new C(m); for (let j = 0; j < m; j++) B[j] = A[o[j]]; return B; };
      I = re(I, Int32Array); Qa = re(Qa, Int32Array); E = re(E, Int32Array); Sa = re(Sa, Int16Array); if (Ln) { Ln = re(Ln, Int32Array); Mg = re(Mg, Uint8Array); }
    }
    parts[k] = { i: I, q: Qa, e: E, s: Sa };
    if (Ln) {
      const { rise, dip } = ons.parts[k];
      Object.assign(parts[k], { ln: Ln, m: Mg, wp: rise && dip ? Float64Array.from(I, i => weakP(rise[i], dip[i])) : null });
    }
  }
  const info = {};
  if (isObj(raw.info)) for (const f of ['drumBiasMs', 'vocalLagMs', 'bassLagMs']) if (isNum(raw.info[f], -1e4, 1e4)) info[f] = raw.info[f];
  return { parts, info };
}

/** 寄せた結果の種類 P の j 番目が弱い打点（歌の、前の音符にまとめた物）か: 0＝ふつう・1／2＝弱い（2＝高さが変わった） */
export const weakOf = (P, j) => (P.m ? P.m[j] : 0);
/** 弱い打点の優先度 p（0〜PICK.weakMax・量 1 − p の所で出る）: 立ち上がり rise（× 1000 の整数）と谷 dip（dB × 10 の整数）から。式と定数は PICK.weak */
export function weakP(rise, dip) {
  const W = PICK.weak, r = rise / 1000;
  if (r >= W.sure || (r >= W.maybe && dip / 10 >= W.dip)) return W.topMin + (PICK.weakMax - W.topMin) * clamp01((r - W.maybe) / (W.full - W.maybe));
  return W.restMax / (1 + Math.exp((W.mid - r) / W.width));
}
/** 寄せた結果の種類 P の、一番後ろの打点の拍×12（弱い打点は数えない・無ければ null）。曲の終わりを決めるのに使う */
export function lastQ(P) {
  for (let j = P.q.length - 1; j >= 0; j--) if (!weakOf(P, j)) return P.q[j];
  return null;
}

/** 目盛り（anaGrid の値）→ 寄せるのに使う 5 つの値（鍵の順をそろえる・song 等は外す） */
export function gridOf(g) {
  g = g || {};
  return { bpm: g.bpm, leadMs: g.leadMs || 0, tp: (Array.isArray(g.tp) ? g.tp : []).map(p => [p[0], p[1]]), mb: g.mb || 0,
    ms: Array.isArray(g.ms) ? g.ms.map(s => [s[0], s[1], s[2]]) : null };
}
/** 目盛りを比べる文字（同じなら寄せ直さない） */
export const gridKey = g => JSON.stringify(gridOf(g));

/** 拍の中の位置（q＝拍×12）: 0＝拍の頭・1＝半拍・2＝1/4 拍・3＝1/3 拍（3 連符）。Python の grid_level と同じ */
export const level = q => (q % 12 === 0 ? 0 : q % 6 === 0 ? 1 : q % 3 === 0 ? 2 : 3);

/** 並んだ配列（数・型付き配列）で x 以上の最初の位置 */
export function lowerBound(arr, x) {
  let lo = 0, hi = arr.length;
  while (lo < hi) { const m = (lo + hi) >> 1; if (arr[m] < x) lo = m + 1; else hi = m; }
  return lo;
}

// ---------------------------------------------------------------- 区間

/** 区間の初めの選択（use＝ラインごとの {on, amt}・drum＝ドラムの中身） */
export function defaultUse() {
  const use = {};
  for (const l of LINES) use[l] = { on: DEF_ON[l], amt: DEF_AMT };
  return { use, drum: { ...DEF_DRUM } };
}
/** 区間を 1 つ作る（from の選択を写す。無ければ初めの選択） */
export function newRegion(beat, key, from) {
  const d = from ? { use: Object.fromEntries(LINES.map(l => [l, { ...from.use[l] }])), drum: { ...from.drum } } : defaultUse();
  return { b: beat, key: key || '', use: d.use, drum: d.drum };
}
export const cloneRegions = rs => rs.map(r => newRegion(r.b, r.key, r));

/** 区間の既定: 構成の解析の細かい区切り segs（[{start,end,key}]・NLM の拍・並んでいて重ならない）の頭と終わりで切る（最後の区切りの終わりは切らない＝
 *  最後の区間は曲の終わりまで）。区切りの外（隙間・頭の前）は記号なし。segs が無ければ 8 小節ごと（end＝曲の終わりの拍まで） */
export function defaultRegions(segs, end) {
  const list = (Array.isArray(segs) ? segs : []).filter(s => s && isNum(s.start, -1e9, 1e9) && isNum(s.end, -1e9, 1e9) && s.end > s.start)
    .sort((a, b) => a.start - b.start);
  if (list.length) {
    const lastEnd = Math.max(...list.map(s => s.end));
    const pts = new Set([0]);
    for (const s of list) { if (s.start > 0) pts.add(s.start); if (s.end > 0 && s.end < lastEnd) pts.add(s.end); }
    const bs = [...pts].sort((a, b) => a - b), out = [];
    for (let i = 0; i < bs.length; i++) {
      const b = bs[i], nb = i + 1 < bs.length ? bs[i + 1] : Infinity;
      if (out.length && nb - b < 1 / Q - 1e-9) continue;   // 細かすぎる区間（1/12 拍未満）は前へまとめる
      const mid = Number.isFinite(nb) ? (b + nb) / 2 : b + 1e-6;
      const seg = list.find(s => mid >= s.start && mid < s.end) || (!Number.isFinite(nb) ? list.find(s => b >= s.start - 1e-9 && b < s.end) : null);
      out.push(newRegion(b, seg ? cleanKey(seg.key) : ''));
    }
    return out;
  }
  const step = DEF_BARS * BAR_BEATS, out = [newRegion(0, '')];
  for (let b = step; b < (Number.isFinite(end) ? end : 0) - 1e-6 && out.length < LIMITS.regions; b += step) out.push(newRegion(b, ''));
  return out;
}
const cleanKey = k => (typeof k === 'string' ? k.replace(CTRL_RE, '').slice(0, LIMITS.key) : '');

/** 拍 beat を含む区間の番号（頭より前は 0） */
export function regionAt(rs, beat) {
  let lo = 0, hi = rs.length - 1;
  while (lo < hi) { const m = (lo + hi + 1) >> 1; if (rs[m].b <= beat + 1e-9) lo = m; else hi = m - 1; }
  return lo;
}
/** 区間 i の拍の範囲 [b0, b1)（最後は Infinity） */
export const regionSpan = (rs, i) => [rs[i].b, i + 1 < rs.length ? rs[i + 1].b : Infinity];
/** 区間 i の打点の範囲 [q0, q1)（拍×12 の整数） */
export function regionQ(rs, i) {
  const [b0, b1] = regionSpan(rs, i);
  return [i === 0 ? -Infinity : Math.ceil(b0 * Q - 1e-6), Number.isFinite(b1) ? Math.ceil(b1 * Q - 1e-6) : Infinity];
}
/** 拍 beat で区間を分ける（新しい配列を返す・分けられなければ null）。後ろの半分は同じ記号・同じ選択 */
export function splitRegion(rs, beat) {
  if (!isNum(beat, 0, LIMITS.beat) || rs.length >= LIMITS.regions) return null;
  const i = regionAt(rs, beat), [b0, b1] = regionSpan(rs, i);
  if (beat - b0 < 1 / Q - 1e-9 || b1 - beat < 1 / Q - 1e-9) return null;
  const out = cloneRegions(rs);
  out.splice(i + 1, 0, newRegion(beat, rs[i].key, rs[i]));
  return { regions: out, at: i };
}
/** 選んだ区間のうち、隣り合って続く物（2 つ以上）を 1 つにつなぐ（選択・記号は先頭の物。記号が全部同じでなければ先頭の記号）。
 *  戻り値 {regions, sel:つないだ後の番号} / null（つなぐ物が無い） */
export function joinRegions(rs, sel) {
  const ids = [...sel].filter(i => Number.isInteger(i) && i >= 0 && i < rs.length).sort((a, b) => a - b);
  const out = [], newSel = new Set();
  let joined = false;
  for (let i = 0; i < rs.length; i++) {
    if (ids.includes(i) && ids.includes(i - 1) && out.length) { joined = true; newSel.add(out.length - 1); continue; }   // 前の選んだ区間へまとめる
    out.push(newRegion(rs[i].b, rs[i].key, rs[i]));
    if (ids.includes(i)) newSel.add(out.length - 1);
  }
  if (!joined) return null;
  out[0].b = 0;
  return { regions: out, sel: newSel };
}
/** 区間 i と同じ記号の区間の番号（記号が無ければ i だけ） */
export function sameKey(rs, i) {
  const k = rs[i] && rs[i].key;
  if (!k) return [i];
  return rs.map((r, j) => (r.key === k ? j : -1)).filter(j => j >= 0);
}

/** 区間 i の拍のマスの範囲 [c0, c1)（整数の拍 k＝マス [k, k+1)。区間の頭以上で始まるマス。1 つも無い短い区間は頭の拍を含むマス 1 つ）。
 *  最後の区間の終わりは end（曲の終わりの拍） */
function regionCells(rs, i, end) {
  const b0 = rs[i].b, b1 = i + 1 < rs.length ? rs[i + 1].b : end;
  let c0 = Math.ceil(b0 - 1e-9), c1 = Number.isFinite(b1) ? Math.ceil(b1 - 1e-9) : c0;
  if (c1 <= c0) { c0 = Math.floor(b0); c1 = c0 + 1; }
  return [c0, c1];
}
/** 区間ごとの、初めにオンにするライン（AUTO_ORDER の順で最初に当てはまる物・どれも無ければ null）。snap＝寄せた結果（cleanSnap の形・NLM の拍）・
 *  end＝曲の終わりの拍（最後の区間の終わり）。拍のマスごとの「覆う」の印を 1 回作り、累積の和で区間ごとに数える＝打点の数＋マスの数＋区間の数に比例（決定的） */
export function autoLines(snap, rs, end) {
  if (!snap || !rs || !rs.length) return (rs || []).map(() => null);
  let top = Math.max(Number.isFinite(end) ? end : 0, rs[rs.length - 1].b + 1);
  for (const k of KINDS) { const P = snap.parts[k], q = P ? lastQ(P) : null; if (q != null) top = Math.max(top, q / Q + 1); }
  const n = Math.min(Math.ceil(top) + 1, LIMITS.beat + 2);   // マス 0〜n-1（区間・打点の拍は LIMITS.beat までに確かめてある）
  const sums = line => {   // ラインの「覆う」の印の累積の和（Int32Array n+1）
    // マス a〜z を覆う（差分で持つ＝長い音符が多くても打点の数＋マスの数に比例）
    const A = AUTO[line], d = new Int32Array(n + 1), set = (a, z) => { a = Math.max(0, a); z = Math.min(n - 1, z); if (a <= z) { d[a]++; d[z + 1]--; } };
    if (line === 'vocal') {   // ANP の music.sing: on_b[int(raw) : int(raw + length) + 1] = 1（raw＝寄せる前の位置・length＝まとめた音符の分も含む長さ）
      const P = snap.parts.vocal;
      if (P) for (let j = 0; j < P.q.length; j++) {
        if (P.s[j] < A.s || weakOf(P, j)) continue;   // 弱い打点の長さは、まとめた先の音符の ln に入っている
        const st = P.q[j] / Q + P.e[j] / 1000, ln = P.ln ? P.ln[j] / 1000 : 0;
        set(Math.trunc(st), Math.trunc(st + ln));
      }
    } else {
      const kinds = line === 'drums' ? DRUM_KINDS.filter(k => DEF_DRUM[k]) : LINE_KINDS[line];
      const ring = line === 'other' ? 1 : A.ring;
      for (const k of kinds) {
        const P = snap.parts[k]; if (!P) continue;
        for (let j = 0; j < P.q.length; j++) if (P.s[j] >= A.s) { const c = Math.floor(P.q[j] / Q); set(c, c + ring - 1); }
      }
    }
    const cs = new Int32Array(n + 1);
    for (let c = 0, run = 0; c < n; c++) { run += d[c]; cs[c + 1] = cs[c] + (run > 0 ? 1 : 0); }
    return cs;
  };
  const S = {}; for (const l of AUTO_ORDER) S[l] = sums(l);
  return rs.map((_, i) => {
    let [c0, c1] = regionCells(rs, i, end);
    c0 = Math.max(0, Math.min(n, c0)); c1 = Math.max(c0, Math.min(n, c1));
    const m = c1 - c0, frac = l => (m ? (S[l][c1] - S[l][c0]) / m : 0);
    for (const l of AUTO_ORDER) {
      if (l === 'other' ? S[l][c1] - S[l][c0] > 0 : frac(l) >= AUTO[l].fill - 1e-12) return l;
    }
    return null;
  });
}
/** 区間の初めの選択を入れる（rs を書き換えて返す）: 区間ごとに autoLines のラインだけをオン（量 DEF_AMT・ほかのラインはオフで量 DEF_AMT・
 *  ドラムの中身は DEF_DRUM）。どれも無い区間は全部オフ（打点を使わない＝自分で取る区間） */
export function autoPick(rs, snap, end) {
  const ls = autoLines(snap, rs, end);
  rs.forEach((r, i) => {
    for (const l of LINES) r.use[l] = { on: l === ls[i], amt: DEF_AMT };
    r.drum = { ...DEF_DRUM };
  });
  return rs;
}

/** 保存の形（pick）: {v, regions:[{beat, key, on:[ライン], amt:{ライン:0〜1}, drum:[種類]}]} */
export function packPick(rs) {
  return { v: PICK_VER, regions: rs.map(r => ({ beat: r.b, key: r.key,
    on: LINES.filter(l => r.use[l].on), amt: Object.fromEntries(LINES.map(l => [l, Math.round(clamp01(r.use[l].amt) * 1000) / 1000])),
    drum: DRUM_KINDS.filter(k => r.drum[k]) })) };
}
/** 保存した pick（ファイル由来）を確かめて区間の配列にする（知らない項目は捨てる・おかしな区間は飛ばす・拍は増える順だけ・最初は 0）。使える区間が無ければ null */
export function checkPick(raw) {
  if (!isObj(raw) || raw.v !== PICK_VER || !Array.isArray(raw.regions)) return null;
  const out = [];
  for (const r of raw.regions) {
    if (out.length >= LIMITS.regions) break;
    if (!isObj(r) || !isNum(r.beat, 0, LIMITS.beat)) continue;
    if (out.length && r.beat <= out[out.length - 1].b + 1e-9) continue;
    const on = Array.isArray(r.on) ? r.on : [], drum = Array.isArray(r.drum) ? r.drum : [], amt = isObj(r.amt) ? r.amt : {};
    const reg = newRegion(r.beat, cleanKey(r.key));
    for (const l of LINES) reg.use[l] = { on: on.includes(l), amt: isNum(amt[l], 0, 1) ? amt[l] : DEF_AMT };
    for (const k of DRUM_KINDS) reg.drum[k] = drum.includes(k);
    out.push(reg);
  }
  if (!out.length) return null;
  out[0].b = 0;
  return out;
}

// ---------------------------------------------------------------- 選び方（NLM の案・連続・単調）

/** つまみ a（0〜1）→ 優先度の下限（a が上がると下がる） */
export const T = a => PICK.tMax + (PICK.tMin - PICK.tMax) * clamp01(a);
/** つまみ a（0〜1）→ 最短の間（拍・a が上がると狭くなる＝a=0 で 1 拍 → a=1 で 1/12 拍） */
export const G = a => PICK.gMax * Math.pow(PICK.gMin / PICK.gMax, clamp01(a));

/** 1 本のラインの、区間 [q0,q1) の候補: kinds の寄せた打点ごとに 優先度 p＝(強さ ÷ 区間の中のその種類の一番強い強さ) × 位置の重み × 種類の重み。
 *  同じ q は p の大きい 1 つ。p の大きい順（同じなら q の順）に並べ、各候補に「自分より前（p が大きい）の候補までの一番近い距離」dq（拍×12）を付ける。
 *  歌の弱い打点（m が 1・2）は、ふつうの物の p・dq・同じ q の 1 つに影響しない＝一番強い強さはふつうの物だけで測り、同じ q ならふつうの物を残し、
 *  ふつうの物の後ろに並べる（弱い物の dq はふつうの物の全部と、前の弱い物まで）。弱い物の p は立ち上がりと谷から（cleanSnap の wp＝区間・強さ・位置によらない）・
 *  列の無い打点は高さの変わった物から（強さの比 × 位置の重み × weakW）。どちらも PICK.weakMax まで＝量 0.5 までは出ない。
 *  つまみに関係しない＝区間・ドラムの中身・寄せた結果が変わった時だけ作り直す */
export function prepLine(snap, kinds, q0, q1) {
  const byQ = new Map();
  for (const k of kinds) {
    const P = snap && snap.parts[k]; if (!P) continue;
    const lo = Number.isFinite(q0) ? lowerBound(P.q, q0) : 0, hi = Number.isFinite(q1) ? lowerBound(P.q, q1) : P.q.length;
    let mx = 0, wx = 0;   // 一番強い強さ（ふつうの物・弱い物）
    for (let j = lo; j < hi; j++) { if (weakOf(P, j)) { if (P.s[j] > wx) wx = P.s[j]; } else if (P.s[j] > mx) mx = P.s[j]; }
    const kw = PICK.kindW[k] ?? 1, wd = mx || wx;   // 弱い物の強さの比もふつうの物に対して（ふつうの物が無い区間は弱い物の中で）
    for (let j = lo; j < hi; j++) {
      const q = P.q[j], m = weakOf(P, j), weak = m > 0;
      const p = weak ? (P.wp ? P.wp[j] : wd > 0 ? PICK.weakMax * Math.min(1, P.s[j] / wd) * PICK.posW[level(q)] * PICK.weakW[m] : 0)
        : mx > 0 ? (P.s[j] / mx) * PICK.posW[level(q)] * kw : 0;
      const o = byQ.get(q);
      if (!o || (o.weak && !weak) || (o.weak === weak && p > o.p)) byQ.set(q, { q, p, k, j, weak });
    }
  }
  const c = [...byQ.values()].sort((a, b) => a.weak - b.weak || b.p - a.p || a.q - b.q);
  const qs = [];   // 前の候補の q（並べて持つ）
  for (const o of c) {
    const at = lowerBound(qs, o.q);
    let d = Infinity;
    if (at < qs.length) d = Math.min(d, qs[at] - o.q);
    if (at > 0) d = Math.min(d, o.q - qs[at - 1]);
    o.dq = d;
    qs.splice(at, 0, o.q);
  }
  return c;
}
/** 候補からつまみ a で選ぶ: p ≥ T(a) かつ dq ≥ G(a)。T・G が a について下がるだけ＝a を上げると足されるだけ（単調） */
export function pickOf(cands, a) {
  const t = T(a) - 1e-12, g = G(a) * Q - 1e-9, out = [];
  for (const o of cands) if (o.p >= t && o.dq >= g) out.push(o);
  return out;
}

/** 全部の区間の選んだ打点と「使う打点」。prep(i, line, kinds, q0, q1)＝候補（呼ぶ側が控えから返す）。
 *  戻り値 {flags:{種類: Uint8Array（寄せた結果の並びの位置ごと 1＝選んだ）}, used:Int32Array（拍×12 の昇順・同じ拍は 1 つ）, counts:[区間ごとの使う打点の数]} */
export function computeUse(snap, rs, prep) {
  const flags = {};
  for (const k of KINDS) flags[k] = new Uint8Array(snap ? snap.parts[k].q.length : 0);
  const usedSet = new Set(), counts = [];
  if (!snap) return { flags, used: new Int32Array(0), counts: rs.map(() => 0) };
  for (let i = 0; i < rs.length; i++) {
    const r = rs[i], [q0, q1] = regionQ(rs, i), mine = new Set();
    for (const line of LINES) {
      if (!r.use[line].on) continue;
      const kinds = line === 'drums' ? DRUM_KINDS.filter(k => r.drum[k]) : LINE_KINDS[line];
      if (!kinds.length) continue;
      for (const o of pickOf(prep(i, line, kinds, q0, q1), r.use[line].amt)) {
        mine.add(o.q);
        for (const k of kinds) {   // 同じ q の、オンの種類の打点は全部「選んだ」として描く
          const P = snap.parts[k];
          for (let j = lowerBound(P.q, o.q); j < P.q.length && P.q[j] === o.q; j++) flags[k][j] = 1;
        }
      }
    }
    counts.push(mine.size);
    for (const q of mine) usedSet.add(q);
  }
  const used = Int32Array.from(usedSet).sort();
  return { flags, used, counts };
}

// ---------------------------------------------------------------- 画面の大きさ（2026-12-20・docs/開発メモ/打点.md「画面」の「行の高さ」）

/** 行の高さ（px）・u＝文字と溝の部品の倍率・bar＝棒の幅（px）。SMALL＝小さい形・BIG＝大きい形（利用者が選んだ案 2） */
export const SMALL = Object.freeze({ ruler: 22, struct: 14, reg: 20, vocal: 34, drums: 34, bass: 34, other: 34, used: 18, click: 18, u: 1, bar: 2 });
export const BIG = Object.freeze({ ruler: 28, struct: 20, reg: 28, vocal: 150, drums: 72, bass: 48, other: 48, used: 34, click: 28, u: 1.25, bar: 3 });
export const VOCAL_MAX = 240;    // 大きい形よりさらに余った時に歌のラインだけを伸ばす上限（その先は下が空く）
export const PANE_GAP = 2;       // 区間の行の下・ラインの下の空き
const ROWS = ['ruler', 'struct', 'reg', 'vocal', 'drums', 'bass', 'other', 'used', 'click'];
const rowsH = z => ROWS.reduce((a, r) => a + z[r], 2 * PANE_GAP);
/** 欄の高さ h → {k（0＝小さい形〜1＝大きい形）, 行ごとの高さ, u, bar}。**h だけで決める**（区間の選択・パートの入切・再生・構成の帯のあるなしで変わらない＝
 *  構成の帯の分はいつも空けておく）。小さい形が丸ごと入る高さ（232px）から大きくなり始め、歌のラインは残りの全部（VOCAL_MAX まで）＝下に空きを作らない。
 *  k が 0 の時（小さい窓）の縮め方は画面の側（onset-pane.js の layout） */
export function paneSizes(h) {
  h = Math.floor(h);
  const h0 = rowsH(SMALL), k = clamp01((h - h0) / (rowsH(BIG) - h0)), at = f => SMALL[f] + (BIG[f] - SMALL[f]) * k, z = { k, u: at('u'), bar: at('bar') };
  for (const r of ROWS) z[r] = at(r);
  if (k > 0) z.vocal = Math.min(VOCAL_MAX, h - (rowsH(z) - z.vocal));
  let y = 0;   // 行の境目ごとに整数にする（行ごとに丸めると、分割の線を動かす間に合計のずれが歌のラインに集まって数 px 揺れる）
  for (const r of ROWS) { const y1 = y + z[r]; z[r] = Math.round(y1) - Math.round(y); y = y1; }
  return z;
}

const BOX_MIN = 1 / 8;           // 箱の一番短い長さ（拍。音符の終わりが寄せた始まりより前になった物）
/** 歌の箱（寄せた結果の歌 P）: 同じ拍の物は 1 つ＝選び方と同じく、ふつうの物・強い物が先。{j: P の並びの位置, q: 始まり（拍×12）, end: 終わりの拍}。
 *  終わり＝音符の終わり。前の音符の ln はまとめた音符（弱い打点）の分まで延びているので、次の物（弱い物も）の始まりで切る */
export function vocalBoxes(P) {
  const js = [], n = P.q.length;
  for (let a = 0; a < n;) {
    let best = a, b = a + 1;
    for (; b < n && P.q[b] === P.q[a]; b++) { const w = !!weakOf(P, b), o = !!weakOf(P, best); if ((o && !w) || (o === w && P.s[b] > P.s[best])) best = b; }
    js.push(best); a = b;
  }
  const end = new Float64Array(js.length);
  for (let i = 0; i < js.length; i++) {
    const j = js[i], b = P.q[j] / Q;
    end[i] = Math.min(Math.max(b + BOX_MIN, b + (P.e[j] + P.ln[j]) / 1000), i + 1 < js.length ? P.q[js[i + 1]] / Q : Infinity);
  }
  return { j: Int32Array.from(js), q: Int32Array.from(js, j => P.q[j]), end };
}
/** 歌の高さの範囲 [下, 上]（MIDI の番号）。曲全体で 1 回決める。音符の長さで重みを付けた 5〜95% ＋上下 1 半音・一番狭くて 1 オクターブ
 *  （1 オクターブの取り違えが多い＝一番上・下の値では決めない。範囲の外の物は端に寄せて描く）。p＝打点の形の parts.vocal */
export function pitchRange(p) {
  const o = p.midi.map((m, i) => [m / 10, Math.max(1, p.len[i])]).filter(x => x[0] > 0).sort((a, b) => a[0] - b[0]);
  if (!o.length) return [54, 74];
  const sum = o.reduce((a, x) => a + x[1], 0), at = f => { let c = 0; for (const x of o) { c += x[1]; if (c >= f * sum) return x[0]; } return o[o.length - 1][0]; };
  const lo = at(0.05) - 1, hi = at(0.95) + 1, add = Math.max(0, 12 - (hi - lo)) / 2;
  return [lo - add, hi + add];
}

// ---------------------------------------------------------------- 分割「打点」（ホイール・←→ で飛ぶ先と、置く拍）
// nav＝{beats: 使う打点の拍（昇順・q/12）, regions: 区間, n: 数字の分割の 1 拍あたりの数（1/snap）}。
// 打点を使う区間（パートが 1 つ以上オン）では使う打点へ、使わない区間（自分で取る）では数字の分割の目盛りへ飛ぶ。区間の境目をまたぐ時も
// 「向きの先で一番近い物」を選ぶ＝次の区間が打点を使うならその最初の打点、使わないなら数字の目盛り。

const NAV_EPS = 1e-6;   // 同じ拍とみなす幅（拍）

/** 区間が打点を使うか（オンのパートが 1 つ以上・ドラムは中身が 1 つ以上オン）。使わない区間は数字の分割で動く */
export function regionUses(r) {
  if (!r || !r.use) return false;
  return LINES.some(l => r.use[l] && r.use[l].on && (l !== 'drums' || DRUM_KINDS.some(k => r.drum && r.drum[k])));
}
/** 数字の分割の目盛り（1 拍を n 等分・拍＝整数 k ÷ n＝editor-app.js の snapV と同じ値）で、b の次（dir=1）・前（dir=-1）。b が目盛りの上なら隣 */
export function gridStep(b, dir, n) {
  return dir > 0 ? (Math.floor(b * n + NAV_EPS) + 1) / n : (Math.ceil(b * n - NAV_EPS) - 1) / n;
}
/** from から dir の向きで、打点を使わない区間にある一番近い数字の目盛り（limit より先は探さない・無ければ null）。打点を使う区間は丸ごと飛ばす */
function gridOutside(from, dir, rs, n, limit) {
  if (!rs || !rs.length) return null;
  let g = gridStep(from, dir, n);
  for (let guard = 0; guard <= rs.length + 1; guard++) {
    if (g < -NAV_EPS) return null;
    if (limit != null && (dir > 0 ? g > limit + NAV_EPS : g < limit - NAV_EPS)) return null;
    const i = regionAt(rs, g);
    if (!regionUses(rs[i])) return g;
    const [b0, b1] = regionSpan(rs, i);
    if (dir > 0) { if (!Number.isFinite(b1)) return null; g = Math.ceil(b1 * n - NAV_EPS) / n; }   // 次の区間の頭以上の最初の目盛り
    else { if (i === 0) return null; g = (Math.ceil(b0 * n - NAV_EPS) - 1) / n; }                  // この区間の頭より前の最後の目盛り
  }
  return null;
}
/** 飛ぶ先: from の次（dir=1）・前（dir=-1）の、使う打点か打点を使わない区間の数字の目盛りのうち一番近い物（0 より前・どちらも無ければ null） */
export function navStep(from, dir, nav) {
  const bs = nav.beats || [];
  let a = null;
  if (dir > 0) { const i = lowerBound(bs, from + NAV_EPS); if (i < bs.length) a = bs[i]; }
  else { const i = lowerBound(bs, from - NAV_EPS) - 1; if (i >= 0) a = bs[i]; }
  const g = gridOutside(from, dir, nav.regions, nav.n, a);
  const c = [a, g].filter(x => x != null && x >= -NAV_EPS);
  if (!c.length) return null;
  return dir > 0 ? Math.min(...c) : Math.max(...c);
}
/** 置く拍: b が使う打点の上ならその拍（丸めない＝3 連符の q/12 もそのまま）・数字の目盛りの上ならその目盛り（Shift＋ホイールで動いた所）・
 *  それ以外（マウスの拍・再生中の位置）は一番近い候補（使う打点・打点を使わない区間の数字の目盛り。同じ近さなら打点）。候補が無ければ目盛りへ丸める */
export function navSnap(b, nav) {
  const bs = nav.beats || [], n = nav.n;
  const i = lowerBound(bs, b - NAV_EPS);
  if (i < bs.length && Math.abs(bs[i] - b) <= NAV_EPS) return bs[i];
  const k = Math.round(b * n);
  if (Math.abs(b - k / n) <= NAV_EPS) return k / n;
  const c = [];
  const j = lowerBound(bs, b);
  if (j < bs.length) c.push(bs[j]);
  if (j > 0) c.push(bs[j - 1]);
  const gp = gridOutside(b, -1, nav.regions, n, null), gn = gridOutside(b, 1, nav.regions, n, null);
  let best = null, bd = Infinity;
  for (const x of c) { const d = Math.abs(x - b); if (d < bd - 1e-12) { bd = d; best = x; } }   // 打点を先に見る＝同じ近さなら打点
  for (const x of [gp, gn]) { if (x == null || x < -NAV_EPS) continue; const d = Math.abs(x - b); if (d < bd - 1e-12) { bd = d; best = x; } }
  return best != null ? best : k / n;
}
