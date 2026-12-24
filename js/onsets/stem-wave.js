// 分けた音（歌・ドラム・ベース・その他）の波形（2026-12-20）: 打点モードのラインの後ろに薄く描く材料を取ってきて、描く。仕様は docs/開発メモ/打点.md「分けた音の波形」。
//
// 打点モード（onset-pane.js）からは 2 つだけ呼ぶ（どちらも毎フレーム呼んでよい）:
//   want(音源の id)        … この曲の波形が要る（打点モードを開いていて、打点のデータがある時だけ呼ぶ＝呼ばなければ取りに行かない）。持っていなければ取りに行く
//   draw(g, ライン, 四角, 窓, 見た目) … そのラインのパートを、その四角に、その拍の窓で描く。読み込み中・無い時は何も描かない
// - 材料は serve.py の /__analysis/stemWave（song_analysis/stem_wave.py）: 元の音源の秒に固定した一定の間隔（約 5.8ms）ごとの大きさ 0〜255。
// - 拍の位置は、実際に鳴る音の並び（無音追加・テンポパート・Music の切り取りと移動）で決める＝Music の波形・スペクトログラムと同じ表と式（specMusicSpans）。
// - 縮小した時は、2 つずつ最大でまとめた段（waveLevels）のうち 1 つの値が WAVE_MIN_PX 画素以上になる段で描く。値の境目は音源の秒に固定＝スクロールしてもちらつかない。
import { specMusicSpans, specLevelFor, waveLevels, WAVE_MIN_PX } from '../audio/spectro-levels.js';

const VER = 1;                // 材料の形の版（song_analysis/stem_wave.py の VER と同じ値）
const MAX_BINS = 131072;      // 1 パートの値の数の上限（stem_wave.py の MAX_BINS と同じ値）
const MAX_HOP = 60;           // 間隔の秒の上限（おかしな値を捨てる）
const STEM_OF = { vocal: 'vocals', drums: 'drums', bass: 'bass', other: 'other' };   // ライン（onset-data.js の LINES）→ 分けた音の名前
const ID = /^[0-9a-f]{64}$/;
const KEEP = 4;               // 覚えておく曲の数（3 分の曲で 1 曲 約 1MB）
const RETRY_MS = 60000;       // 無かった・失敗した曲を、もう一度取りに行くまでの時間
const ALPHA = 0.28, PAD = 3;  // 見た目の既定: 濃さ（利用者が選んだ見本の見え方＝細い棒の重なりで約 0.28）・四角の上下の空き（px）

/** 届いた材料を確かめる（形・長さ・範囲が違えば null＝捨てる）→ {hop: 秒, n, parts: {ライン: Float32Array（0〜1）}}。パートが無ければ parts は {} */
export function checkWave(j) {
  if (!j || typeof j !== 'object' || !j.parts || typeof j.parts !== 'object' || Array.isArray(j.parts)) return null;
  const names = Object.keys(j.parts);
  if (!names.length) return { hop: 0, n: 0, parts: {} };
  const { hop, n } = j;
  if (j.ver !== VER || !Array.isArray(hop) || hop.length !== 2 || !hop.every(v => Number.isInteger(v) && v > 0) || hop[0] / hop[1] > MAX_HOP) return null;
  if (!Number.isInteger(n) || n < 1 || n > MAX_BINS) return null;
  const parts = {};
  for (const line in STEM_OF) {   // 知らない名前は見ない
    const s = j.parts[STEM_OF[line]];
    if (s === undefined) continue;
    if (typeof s !== 'string' || s.length !== Math.ceil(n / 3) * 4) return null;
    let b; try { b = atob(s); } catch (_) { return null; }
    if (b.length !== n) return null;
    const a = parts[line] = new Float32Array(n);
    for (let i = 0; i < n; i++) a[i] = b.charCodeAt(i) / 255;
  }
  return { hop: hop[0] / hop[1], n, parts };
}

/** 1 つの区間（specMusicSpans の 1 つ）を、どの段の何番目から何番目までで描くか → {L, s: 2^L, j0, j1, k: 段の 1 つの画面の幅（CSS px）} */
export function waveRun(span, nLevels, len, dpr) {
  const k0 = (span.dx1 - span.dx0) / (span.u1 - span.u0), L = specLevelFor(k0 * dpr, nLevels, WAVE_MIN_PX, WAVE_MIN_PX), s = 2 ** L;
  return { L, s, j0: Math.max(0, Math.floor(span.u0 / s)), j1: Math.min(Math.ceil(len / s), Math.ceil(span.u1 / s)), k: k0 * s };
}

/** D: {pieces()→[[元の音源の開始秒, 終了秒, 鳴り始める時刻], …]（editor-app.js の musicPieces＝再生と同じ表）, bt(拍)→時刻, tb(時刻)→拍, cuts()→テンポの境目の拍} */
export function installStemWave(D) {
  // store＝音源の id → {st: 'loading'|'ok'|'none'|'err', at: 最後に答えが来た時刻, w: 材料か null, lv: {ライン: 段}}
  const S = { aid: null, store: new Map(), gets: 0, last: {} };

  async function get(aid, e) {
    e.st = 'loading'; S.gets++;
    let st = 'err', w = null;
    try {
      // 合言葉は settings-mirror.js が自動で付ける。送るのは音源の id だけ（場所は serve.py が控えから決める）
      const r = await fetch('__analysis/stemWave', { method: 'POST', headers: { 'X-NLM-Request': '1', 'Content-Type': 'application/json' }, body: JSON.stringify({ audioId: aid }) });
      const j = await r.json();
      w = j && j.ok ? checkWave(j) : null;
      if (w) st = Object.keys(w.parts).length ? 'ok' : 'none';
    } catch (_) {}
    e.st = st; e.at = performance.now();
    if (st === 'ok') { e.w = w; e.lv = {}; for (const line in w.parts) e.lv[line] = waveLevels(w.parts[line]); }
    else if (st === 'err') console.warn('分けた音の波形を読めませんでした');
  }

  /** この音源の波形が要る（id の形でなければ＝どの曲も描かない）。持っていなければ取りに行く */
  function want(aid) {
    if (typeof aid !== 'string' || !ID.test(aid)) { S.aid = null; return; }
    S.aid = aid;
    let e = S.store.get(aid);
    if (!e) {
      S.store.set(aid, e = { st: '', at: 0, w: null, lv: null });
      for (const k of S.store.keys()) { if (S.store.size <= KEEP) break; if (k !== aid) S.store.delete(k); }   // 古い順に手放す
    } else if (e.st === 'ok' || e.st === 'loading' || (e.st && performance.now() - e.at < RETRY_MS)) return;
    get(aid, e);
  }
  const cur = () => { const e = S.aid && S.store.get(S.aid); return e && e.w ? e : null; };

  /**
   * ライン（vocal・drums・bass・other）の波形を描く（真ん中から上下に同じ高さ）。
   * @param box {x, y, w, h} 描く四角（CSS px。x〜x+w が拍の窓）
   * @param win {b0, span} 拍の窓（四角の左端の拍・幅の拍＝tlWindow の値）
   * @param opt {color, alpha, pad, dpr}（dpr＝キャンバスの画素 ÷ CSS px）
   * @returns {{L, n}|null} 使った段と描いた値の数（描かなかった時は null）
   */
  function draw(g, line, box, win, opt = {}) {
    const e = cur(), lv = e && e.lv[line], amp = box.h / 2 - (opt.pad ?? PAD);
    S.last[line] = null;
    if (!lv || !(amp > 0)) return null;
    const dpr = opt.dpr || window.devicePixelRatio || 1, mid = box.y + box.h / 2;
    const spans = specMusicSpans(win.b0, win.b0 + win.span, box.x, box.x + box.w, D.pieces(), D.bt, D.tb, D.cuts(), e.w.hop, e.w.n, dpr);
    let n = 0, L = 0;
    g.beginPath();   // 全部の区間を 1 つの図形で塗る（重なった所が濃くならない）
    for (const sp of spans) {
      const r = waveRun(sp, lv.length, e.w.n, dpr), v = lv[r.L];
      if (!(r.j1 > r.j0)) continue;
      L = r.L; n += r.j1 - r.j0; sp.L = r.L;
      const x = j => Math.max(sp.dx0, Math.min(sp.dx1, sp.dx0 + (j * r.s - sp.u0) * r.k / r.s));   // 段の境目（音源の秒に固定）。区間の端で切る
      g.moveTo(x(r.j0), mid);
      for (let j = r.j0, xa = x(j); j < r.j1; j++) { const xb = x(j + 1), y = mid - v[j] * amp; g.lineTo(xa, y); g.lineTo(xb, y); xa = xb; }
      for (let j = r.j1 - 1, xb = x(j + 1); j >= r.j0; j--) { const xa = x(j), y = mid + v[j] * amp; g.lineTo(xb, y); g.lineTo(xa, y); xb = xa; }
      g.closePath();
    }
    if (!n) return null;
    const a0 = g.globalAlpha;
    g.globalAlpha = a0 * (opt.alpha ?? ALPHA); g.fillStyle = opt.color || '#fff'; g.fill(); g.globalAlpha = a0;
    S.last[line] = { L, n, spans };
    return { L, n };
  }

  return {
    want, draw,
    /** そのラインの波形を描けるか（読み込み中・無い時は false） */
    has(line) { const e = cur(); return !!(e && e.lv[line]); },
    /** 分けた音を作った・作り直した後に呼ぶ: 次の want で取り直す（届くまでは今の波形のまま） */
    refresh() { for (const e of S.store.values()) if (e.st !== 'loading') e.st = ''; },
    /** 新規・開く: 全部手放す（取りに行っている途中の答えは、入れる先が無くなる） */
    reset() { S.store.clear(); S.aid = null; S.last = {}; },
    /** 開発用の読み取り（tests）。値の複製だけ */
    dbg() {
      const e = S.aid ? S.store.get(S.aid) : null;
      return JSON.parse(JSON.stringify({ aid: S.aid, st: e ? e.st : '', hop: e && e.w ? e.w.hop : 0, n: e && e.w ? e.w.n : 0, parts: e && e.lv ? Object.keys(e.lv) : [],
        gets: S.gets, kept: S.store.size, last: S.last }));
    },
  };
}
