// 音が始まるまでの無音（曲の頭の無音）の計算（DOM を使わない・2026-12-17）。テンポの確認の画面の「② さらに無音を足す」で使う。
// 解析（song_analysis/tempo.py）が出す無音追加は、拍の線に合わせるだけの値（いつも 1 拍未満）。ここでそれに拍の整数倍を足す＝拍の位置は合ったまま、
// 最初の音までの時間だけが延びる。計算の側（song_analysis/）は変えない（別のリポジトリが写して使う）。

/** 自分で決める秒数の上限。これより長い無音は打ち間違いとみなす */
export const LEAD_OWN_MAX = 30;
const HOP = 0.01;          // 音の有る無しを見る細かさ（秒）
const QUIET = 0.01;        // 曲で一番大きい所の −40 dB 以下は無音とみなす（録音の小さな雑音・圧縮のにじみで「もう鳴っている」と数えない）

/** 音源を 10ms ごとに見て、音が有る所を 1 にした表。全部無音なら null。chs＝チャンネルごとの Float32Array・sr＝1 秒の数 */
export function soundBlocks(chs, sr) {
  const w = Math.max(1, Math.round(sr * HOP)), len = Math.max(0, ...chs.map(c => c.length)), n = Math.ceil(len / w), pk = new Float32Array(n);
  let top = 0;
  for (const c of chs) for (let i = 0, k = 0; i < c.length; k++) {
    let m = pk[k];
    for (const e = Math.min(c.length, i + w); i < e; i++) { const v = c[i] < 0 ? -c[i] : c[i]; if (v > m) m = v; }
    pk[k] = m; if (m > top) top = m;
  }
  if (!(top > 0)) return null;
  const on = new Uint8Array(n);
  for (let k = 0; k < n; k++) on[k] = pk[k] > top * QUIET ? 1 : 0;
  return { on, hop: w / sr };
}

/** 元の音源の sec 秒から後で、最初に音が鳴る秒（今鳴っていれば sec）。無ければ null。10ms ごとの区切りの頭で答える＝本当の鳴り始めより最大 10ms 早い（足りない方へは間違えない） */
export function nextSoundSec(blocks, sec) {
  if (!blocks) return null;
  const { on, hop } = blocks;
  for (let k = Math.max(0, Math.floor(sec / hop + 1e-9)); k < on.length; k++) if (on[k]) return Math.max(sec, k * hop);
  return null;
}

/** 無音追加 baseMs に、最初の音までが needSec 秒以上になる一番少ない拍数を足す。perMs＝1 拍の長さ・soundAt(ms)＝無音追加を ms にした時の、最初の音までの秒（分からなければ null）。
 *  needSec が 0 以下＝足さない（baseMs を整数にするだけ）。→ {n: 足した拍数, ms: 無音追加, sec: 最初の音までの秒} */
export function padLead(baseMs, perMs, needSec, soundAt) {
  const at = k => { const ms = Math.round(baseMs + k * perMs); return { n: k, ms, sec: soundAt(ms) }; };
  const r0 = at(0);
  if (r0.sec == null || !(needSec > 0) || !(perMs > 0)) return r0;
  let k = Math.max(0, Math.ceil((needSec - r0.sec) * 1000 / perMs) - 1), r = at(k);   // 1 つ手前から数え上げる（無音追加は整数の ms に丸めるので、計算だけでは 1 拍ずれることがある）
  for (let i = 0; i < 4 && r.sec != null && r.sec < needSec - 1e-9; i++) r = at(++k);
  return r;
}

/** 秒数の欄の字 → 秒。0 より大きく LEAD_OWN_MAX 以下の数だけ（全角の数字・読点の小数点も受ける）。ほかは null */
export function parseLeadSec(s) {
  const v = String(s ?? '').normalize('NFKC').trim().replace(/^(\d*)[,、。](\d+)$/, '$1.$2');
  if (!/^(\d+(\.\d*)?|\.\d+)$/.test(v)) return null;
  const n = parseFloat(v);
  return n > 0 && n <= LEAD_OWN_MAX ? n : null;
}
