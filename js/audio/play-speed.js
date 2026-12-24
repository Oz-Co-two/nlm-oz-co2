// 再生速度（2026-12-21・利用者の要望「歌を聴き直す時に、速すぎて打点がどこか目で追えない」）。仕様・選んだ訳・測った数字は docs/開発メモ/音と書き出し.md「再生速度」。
//
// 本編の再生を 25〜100% に遅くする。音の高さは変えない（時間だけを伸ばす）。ここは計算と音の予約だけ＝時計（曲の秒 ⇔ AudioContext の時刻）は
// editor-app.js の songAt・ctxAt の 1 か所。100% の時はこのファイルの音を通らない（editor-app.js の schedSongSrcs が今までどおり予約する）。
//
// 伸ばし方（位相ボコーダ＋急な立ち上がりの固定）:
// - 出力を WIN 秒の窓（Hann・4 枚重ね）で作る。どの窓も「始めた所＋出力の位置×速さ」の曲を当てる＝ずれが積み重ならない。
// - 窓ごとに、曲のその所と、その 1 刻み前の所を FFT し、「曲の中で 1 刻みに進む位相」だけ前の窓の位相を進める＝伸ばしている音が途切れず、濁らない。
//   位相は周波数の山ごとにまとめて同じだけ回す（ばらばらに回すと、もやっと響く）。左右も同じだけ回す（音の場所が揺れない）。
// - 太鼓・はっきりした歌い出しのような急な立ち上がり（createAttacks）は、あるべき時刻ちょうどに、元の速さのまま 1 回だけ置く。まわりの窓には入れない
//   ＝二度打ちや前ぶれにならず、打点のクリック・赤い線と合う。
// - 曲全体を先に伸ばさない: 先の AHEAD 秒ぶんだけを毎フレーム少しずつ作り、AudioBuffer に切って start(when) で隙間なくつなぐ（createSlowSong）。

export const SPEED_MIN = 25, SPEED_MAX = 100, SPEED_STEP = 5;
/** 速さ（%）を 25〜100 の 5 刻みへ。数でなければ 100 */
export function speedOf(v) {
  const n = Math.round(+v / SPEED_STEP) * SPEED_STEP;
  return Number.isFinite(n) ? Math.max(SPEED_MIN, Math.min(SPEED_MAX, n)) : SPEED_MAX;
}

export const WIN = 0.0533;   // 窓の長さ（秒）。長いとビブラートの歌がふやけ、短いとベース・和音が濁る
const OV = 4;                // 重ねる枚数（1 刻み＝WIN/4）
const EDGE = 1 / 8;          // 窓の両端のこの割合は重みが小さい＝立ち上がりが掛かっていても入っていない物とみなす
const GROW = 2;              // 立ち上がりを置く窓で、強さがこの倍を超えて増えた高さは、位相を曲のままにする（ほかの高さ＝鳴り続けている歌・ベースは前の窓に続ける）
const FLOOR = 1e-7;          // これより小さい強さは無音とみなす

const AT_HOP = 0.00133;      // 立ち上がりを調べる刻み（秒）。見つけた所は、その 1/8 の細かさで決め直す
const AT_PRE = 0.02, AT_POST = 0.005;   // 直前 20ms の平均と、直後 5ms の平均を比べ、
const AT_RATIO = 6;          // この倍を超えて跳ねた所
export const AT_GAP = 0.05;  // これより近い 2 つは強い方だけ（秒・窓の真ん中の 3/4＝40ms より長い＝1 つの窓に 2 つ入らない）
const AT_BLOCK = 0.5;        // 1 回にまとめて調べる長さ（秒）

/**
 * 鳴らす源をまとめて、曲の標本（曲頭からの秒×sr）で読む関数を作る。pieces＝[{buf: AudioBuffer（getChannelData・length・numberOfChannels）, at: 曲頭からの秒,
 * bo: 音の中の位置（秒）, du: 長さ（秒）}]。同じ所に重なる物は足し合わせる＝伸ばすのは 1 回だけ（別々に伸ばすとつなぎ目がずれて濁る）。モノラルは左右に同じ音
 */
export function createMix(pieces, sr) {
  const ps = pieces.map(p => { const L = p.buf.getChannelData(0), bo = Math.round(p.bo * sr);
    return { L, R: p.buf.numberOfChannels > 1 ? p.buf.getChannelData(1) : L, at: Math.round(p.at * sr), bo, n: Math.min(Math.round(p.du * sr), L.length - bo) }; }).filter(p => p.n > 0);
  return (from, len, L, R) => {
    L.fill(0, 0, len); R.fill(0, 0, len);
    for (const p of ps) {
      const a = Math.max(0, p.at - from), z = Math.min(len, p.at + p.n - from), d = p.bo + from - p.at;
      for (let i = a; i < z; i++) { L[i] += p.L[i + d]; R[i] += p.R[i + d]; }
    }
  };
}

/**
 * 曲の急な立ち上がりを返す関数 (from, to)→曲の標本の昇順 を作る。区切りごとに 1 回だけ調べて覚える。
 * 決め方は前後 0.1 秒ほどの音だけで決まる＝どこから再生しても、途中で速さを変えても、同じ所を拾う
 */
export function createAttacks(read, sr) {
  const hop = Math.max(8, Math.round(sr * AT_HOP)), step = Math.max(1, hop >> 3), pre = Math.round(sr * AT_PRE / hop), post = Math.max(1, Math.round(sr * AT_POST / hop));
  const gap = Math.round(sr * AT_GAP / hop), pad = gap + pre + post + 2, blk = Math.round(sr * AT_BLOCK / hop), n = blk + pad * 2;
  const L = new Float32Array(n * hop + 1), R = new Float32Array(n * hop + 1), e = new Float64Array(n + 1), sc = new Float64Array(n), memo = new Map();
  const d2 = i => { const d = L[i + 1] - L[i] + R[i + 1] - R[i]; return d * d; };   // 隣との差の 2 乗（高い音ほど大きい＝立ち上がりが見える）
  /** 粗い所 i のまわりで、前が小さく後ろが大きい境目 */
  function fine(i) {
    const w = hop * 2; let best = 0, at = i * hop;
    for (let c = (i - 1) * hop; c <= (i + 2) * hop; c += step) {
      let a = 0, b = 0;
      for (let k = c - w; k < c; k++) a += d2(k);
      for (let k = c; k < c + w; k++) b += d2(k);
      const q = b / (a + b * 0.02 + FLOOR);
      if (q >= best * 0.9) { best = Math.max(best, q); at = c; }   // 同じくらいなら後ろ（短い音は、その前のどこで切ってもほぼ同じ値になる）
    }
    return at;
  }
  function block(b) {
    const from = (b * blk - pad) * hop, out = [];
    read(from, n * hop + 1, L, R);
    for (let i = 0; i < n; i++) { let s = 0; for (let k = i * hop, z = k + hop; k < z; k++) s += d2(k); e[i + 1] = e[i] + s / hop; }   // 足し込み（区間の平均を引き算で出す）
    for (let i = 0; i < n; i++) { const v = i < pre || i + post > n ? 0 : (e[i + post] - e[i]) / post; sc[i] = v > FLOOR ? v / ((e[i] - e[i - pre]) / pre + FLOOR) : 0; }
    for (let i = pad; i < pad + blk; i++) {
      const v = sc[i]; if (!(v > AT_RATIO)) continue;
      let top = true;
      for (let k = i - gap; top && k <= i + gap; k++) if (sc[k] > v || (sc[k] === v && k < i)) top = false;
      if (top) out.push(from + fine(i));
    }
    return out;
  }
  return (from, to) => {
    const out = [], a = Math.floor(from / hop / blk) - 1, z = Math.floor(to / hop / blk) + 1;   // 細かく決め直すと区切りの外へ出ることがある＝隣も見る
    for (let b = a; b <= z; b++) { if (!memo.has(b)) memo.set(b, block(b)); for (const p of memo.get(b)) if (p >= from && p <= to) out.push(p); }
    return out;
  };
}

/** 長さ n（2 の累乗・8 以上）の複素数の FFT（その場で書き換える）。重さのほとんどがここ＝2 段ずつまとめて回す（1 段ずつより約 3 割速い） */
function createFft(n) {
  const c = new Float64Array(n), s = new Float64Array(n), rev = new Uint32Array(n), lg = Math.log2(n);
  for (let i = 0; i < n; i++) { c[i] = Math.cos(2 * Math.PI * i / n); s[i] = -Math.sin(2 * Math.PI * i / n); }
  for (let i = 0; i < n; i++) { let x = i, y = 0; for (let k = 0; k < lg; k++) { y = (y << 1) | (x & 1); x >>= 1; } rev[i] = y; }
  return (re, im) => {
    for (let i = 0; i < n; i++) { const j = rev[i]; if (j > i) { let t = re[i]; re[i] = re[j]; re[j] = t; t = im[i]; im[i] = im[j]; im[j] = t; } }
    for (let i = 0; i < n; i += 4) {   // 初めの 2 段（掛け算の要らない所）
      const a = re[i], b = im[i], p = re[i + 1], q = im[i + 1], u = re[i + 2], v = im[i + 2], x = re[i + 3], y = im[i + 3];
      const a0 = a + p, b0 = b + q, a1 = a - p, b1 = b - q, u0 = u + x, v0 = v + y, u1 = u - x, v1 = v - y;
      re[i] = a0 + u0; im[i] = b0 + v0; re[i + 2] = a0 - u0; im[i + 2] = b0 - v0;
      re[i + 1] = a1 + v1; im[i + 1] = b1 - u1; re[i + 3] = a1 - v1; im[i + 3] = b1 + u1;
    }
    let h = 4;   // できている長さ
    if (lg % 2) {   // 残りの段が奇数なら、1 段だけ先に
      const st = n / 8;
      for (let i = 0; i < n; i += 8) for (let j = i, k = 0; j < i + 4; j++, k += st) {
        const l = j + 4, tr = re[l] * c[k] - im[l] * s[k], ti = re[l] * s[k] + im[l] * c[k], ar = re[j], ai = im[j];
        re[l] = ar - tr; im[l] = ai - ti; re[j] = ar + tr; im[j] = ai + ti;
      }
      h = 8;
    }
    for (; h < n; h <<= 2) {
      const st = n / (4 * h);
      for (let i = 0; i < n; i += 4 * h) {
        for (let j = i, w = 0; j < i + h; j++, w += st) {
          const c1 = c[2 * w], s1 = s[2 * w], c2 = c[w], s2 = s[w], c3 = c[3 * w], s3 = s[3 * w];
          const p = j + h, q = p + h, r = q + h, ar = re[j], ai = im[j];
          const br = re[p] * c1 - im[p] * s1, bi = re[p] * s1 + im[p] * c1, cr = re[q] * c2 - im[q] * s2, ci = re[q] * s2 + im[q] * c2, dr = re[r] * c3 - im[r] * s3, di = re[r] * s3 + im[r] * c3;
          const e0 = ar + br, f0 = ai + bi, e1 = ar - br, f1 = ai - bi, e2 = cr + dr, f2 = ci + di, e3 = cr - dr, f3 = ci - di;
          re[j] = e0 + e2; im[j] = f0 + f2; re[q] = e0 - e2; im[q] = f0 - f2;
          re[p] = e1 + f3; im[p] = f1 - e3; re[r] = e1 - f3; im[r] = f1 + e3;
        }
      }
    }
  };
}

/**
 * 時間だけを伸ばす流れ。D: {read(from, len, L, R)＝曲の標本を読む（無い所は 0）, sr, rate（0〜1）, start＝始める曲の標本, attacks(from, to)（無ければ固定しない）}。
 * 出力の n 番の音＝曲の start＋n×rate の所の音。next(L, R, at)＝続きの hop 個を L・R の at 番から書く
 */
export function createStretch(D) {
  const { read, sr, rate, start } = D, attacks = D.attacks || (() => []);
  const H = Math.round(sr * WIN / OV), W = H * OV, N = 2 ** Math.ceil(Math.log2(W * 1.25)), M = N / 2 + 1, E = Math.round(W * EDGE);
  const fft = createFft(N), win = new Float64Array(W), gain = 1 / (N * OV * 0.375);   // Hann の 2 乗を 4 枚重ねると、どこでも 1.5
  for (let i = 0; i < W; i++) win[i] = 0.5 - 0.5 * Math.cos(2 * Math.PI * i / W);
  const inL = new Float32Array(W + H), inR = new Float32Array(W + H), re = new Float32Array(N), im = new Float32Array(N), outL = new Float64Array(W), outR = new Float64Array(W);
  const bank = () => ({ lr: new Float64Array(M), li: new Float64Array(M), rr: new Float64Array(M), ri: new Float64Array(M) });   // 左・右の実部と虚部
  const X = bank(), P = bank(), mag = new Float64Array(M), pk = new Int32Array(M);   // X＝今の窓の曲・P＝その 1 刻み前の曲・Y＝前の窓の出力
  let Y = bank(), Z = bank(), k = 1 - OV;   // k＝次の窓の番号（出力の 0 番には、その前から始まる 3 枚も掛かる）

  /** 窓（出力の s 番から W 個）に当てる曲の位置 a と、急な立ち上がりを置く窓か hit */
  function place(s) {
    const mid = start + rate * (s + W / 2), list = attacks(Math.floor(mid - W), Math.ceil(mid + W)), off = q => (q - start) / rate - s;   // off＝立ち上がりのあるべき所（窓の中）
    let hit = null; for (const q of list) if (off(q) >= E && off(q) < W - E && (hit == null || Math.abs(off(q) - W / 2) < Math.abs(off(hit) - W / 2))) hit = q;
    if (hit != null) return { a: hit - Math.round(off(hit)), hit: true };   // その時刻ちょうどに鳴るように、元の速さのまま当てる
    let a = Math.round(mid) - W / 2;
    const next = list.find(q => off(q) >= W - E), last = list.findLast(q => off(q) < E);   // まわりの窓には入れない
    if (next != null) a = Math.min(a, next + E - W);
    if (last != null) a = Math.max(a, last - E);
    return { a, hit: false };
  }
  /** 読んだ音の at 番からの W 個を FFT して左右に分ける（左＋i×右 を 1 回で） */
  function analyse(at, S) {
    for (let i = 0; i < W; i++) { re[i] = win[i] * inL[at + i]; im[i] = win[i] * inR[at + i]; }
    re.fill(0, W); im.fill(0, W);
    fft(re, im);
    S.lr[0] = re[0]; S.rr[0] = im[0]; S.li[0] = S.ri[0] = 0;
    for (let b = 1; b < M; b++) { const j = N - b, x = re[b], y = im[b], u = re[j], v = im[j];
      S.lr[b] = 0.5 * (x + u); S.li[b] = 0.5 * (y - v); S.rr[b] = 0.5 * (y + v); S.ri[b] = 0.5 * (u - x); }
  }
  /** 前の窓 Y に続く位相になるように今の窓 X を回して、新しい Y にする */
  function turn(hit) {
    for (let b = 0; b < M; b++) mag[b] = X.lr[b] * X.lr[b] + X.li[b] * X.li[b] + X.rr[b] * X.rr[b] + X.ri[b] * X.ri[b];
    let n = 0;
    for (let b = 1; b < M - 2; b++) { const m = mag[b]; if (m > mag[b - 1] && (b < 2 || m > mag[b - 2]) && m >= mag[b + 1] && m >= mag[b + 2]) pk[n++] = b; }
    if (!n) pk[n++] = 1;
    for (let i = 0, from = 0; i < n; i++) {
      const q = pk[i]; let to = M;
      if (i + 1 < n) { let lo = Infinity; for (let b = q; b <= pk[i + 1]; b++) if (mag[b] < lo) { lo = mag[b]; to = b; } }   // 山の受け持ち＝となりの山との間の谷まで
      let c = Y.lr[q] * P.lr[q] + Y.li[q] * P.li[q] + Y.rr[q] * P.rr[q] + Y.ri[q] * P.ri[q], s = Y.li[q] * P.lr[q] - Y.lr[q] * P.li[q] + Y.ri[q] * P.rr[q] - Y.rr[q] * P.ri[q];
      const g = Math.sqrt(c * c + s * s);
      if (g > 1e-20) { c /= g; s /= g; } else { c = 1; s = 0; }
      if (hit) { let x = 0, y = 0; for (let b = from; b < to; b++) { x += mag[b]; y += P.lr[b] * P.lr[b] + P.li[b] * P.li[b] + P.rr[b] * P.rr[b] + P.ri[b] * P.ri[b]; } if (x > y * GROW) { c = 1; s = 0; } }
      for (let b = from; b < to; b++) {
        Z.lr[b] = X.lr[b] * c - X.li[b] * s; Z.li[b] = X.li[b] * c + X.lr[b] * s;
        Z.rr[b] = X.rr[b] * c - X.ri[b] * s; Z.ri[b] = X.ri[b] * c + X.rr[b] * s;
      }
      from = to;
    }
    const t = Y; Y = Z; Z = t;
  }
  /** 新しい Y を音に戻して重ねる */
  function synth() {
    re[0] = Y.lr[0]; im[0] = -Y.rr[0]; re[N / 2] = Y.lr[M - 1]; im[N / 2] = -Y.rr[M - 1];
    for (let b = 1; b < M - 1; b++) { const j = N - b, x = Y.lr[b], y = Y.li[b], u = Y.rr[b], v = Y.ri[b];   // 逆変換＝共役にして前向きの FFT
      re[b] = x - v; im[b] = -(y + u); re[j] = x + v; im[j] = y - u; }
    fft(re, im);
    for (let i = 0; i < W; i++) { const w = win[i] * gain; outL[i] += w * re[i]; outR[i] -= w * im[i]; }
  }
  function frame() {
    const { a, hit } = place(k * H);
    read(a - H, W + H, inL, inR);
    analyse(H, X);
    if (k === 1 - OV) for (const c of ['lr', 'li', 'rr', 'ri']) Y[c].set(X[c]);   // 始め＝曲の位相のまま
    else { analyse(0, P); turn(hit); }
    synth(); k++;
  }
  const shift = () => { for (const o of [outL, outR]) { o.copyWithin(0, H); o.fill(0, W - H); } };
  return {
    hop: H,
    next(L, R, at) {
      while (k < 0) { frame(); shift(); }
      frame();
      for (let i = 0; i < H; i++) { L[at + i] = outL[i]; R[at + i] = outR[i]; }
      shift();
    },
  };
}

// ---- 作って予約する ----
export const AHEAD = 3;      // 秒（実時間）。ここまで先に作って予約しておく＝画面が一時重くなっても途切れない
const LOW = 0.6;             // 先の分がこれより少なければ急ぐ
const CHUNK = 8;             // 1 つの AudioBuffer に入れる刻みの数（約 0.1 秒）
const LATE = 0.005;          // 間に合わない時に、今からこれだけ後に鳴らす（秒）
const TICK_GAP = 200;        // 毎フレームの tick がこれだけ来なければ（窓を隠している・重い）タイマーが代わりに作る（ミリ秒）

/**
 * 遅くした曲を鳴らし続ける。D: {actx, out（つなぐ先の AudioNode）, rate, read・attacks（createMix・createAttacks）, song＝鳴らし始める曲頭からの秒, end＝曲の終わりの秒}
 * 作った時に初めの約 0.1 秒を伸ばしておく（数ミリ秒）→ begin(t0)＝AudioContext の時刻 t0 に song が鳴るように予約する → tick(前の tick からのミリ秒)＝毎フレーム先を作る → stop()
 */
export function createSlowSong(D) {
  const { actx, out, rate, read, attacks, end } = D, sr = actx.sampleRate;
  const S = { song: D.song, t0: null, sent: 0, n: 0, buf: null, wait: [], nodes: new Set(), dead: false, last: performance.now(), timer: 0, ms: 0, made: 0, maxTick: 0, gaps: 0, log: [] };
  // song・t0＝対応の基準（t0 に song が鳴る）/ sent＝予約した標本の数 / buf・n＝作りかけの AudioBuffer と入れた数 / wait＝begin の前にできた物
  let st = null;
  function open(song) { S.song = song; S.sent = 0; S.buf = null; S.n = 0; S.wait = []; st = createStretch({ read, sr, rate, start: Math.round(song * sr), attacks }); }
  const size = () => st.hop * CHUNK, till = () => S.t0 + S.sent / sr;                                  // till＝予約が済んだ時刻
  const over = () => S.song + (S.sent + S.wait.length * size()) / sr * rate > end + 0.2;               // 曲の終わりまで作った
  /** 1 刻みを作る。AudioBuffer が埋まったら予約する */
  function hop() {
    const a = performance.now();
    if (!S.buf) S.buf = actx.createBuffer(2, size(), sr);
    st.next(S.buf.getChannelData(0), S.buf.getChannelData(1), S.n); S.n += st.hop;
    if (S.n >= size()) { const b = S.buf; S.buf = null; S.n = 0; if (S.t0 == null) S.wait.push(b); else send(b); }
    const d = performance.now() - a; S.ms += d; S.made += st.hop / sr;
  }
  function send(b) {
    const when = till(), now = actx.currentTime, skip = when < now + 0.001 ? now + LATE - when : 0;   // 間に合わなかった分は飛ばす（時計はずらさない）
    S.sent += b.length;
    if (skip < b.duration) play(b, when + skip, skip);
  }
  function play(b, when, skip) {
    const s = actx.createBufferSource(); s.buffer = b; s.connect(out);
    s.onended = () => { S.nodes.delete(s); try { s.disconnect(); } catch (_) {} };
    s.start(when, skip); s._at = when; S.nodes.add(s);
    S.log.push({ when, song: S.song + (when - S.t0) * rate, du: b.duration - skip }); if (S.log.length > 100) S.log.shift();
  }
  function tick(dt) {
    if (S.dead || S.t0 == null) return;
    S.last = performance.now();
    if (till() < actx.currentTime && !over()) {   // 途切れた（画面が AHEAD 秒より長く止まった）: 今の時刻に合わせて作り直す
      S.gaps++; const t = actx.currentTime + 0.03; open(S.song + (t - S.t0) * rate); S.t0 = Math.ceil(t * sr) / sr;
    }
    const low = till() - actx.currentTime < LOW;
    const budget = document.hidden ? 60 : dt > 50 ? Math.min(12, dt * 0.15) : low ? 3.3 : Math.max(1, Math.min(3.3, dt * 0.15));   // ミリ秒。60 回/秒の画面で 1 フレームに 2.5（多くても 4 に届かない）
    while (till() - actx.currentTime < AHEAD && !over()) { hop(); if (performance.now() - S.last > budget) break; }
    S.maxTick = Math.max(S.maxTick, performance.now() - S.last);
  }
  open(D.song);
  while (!S.wait.length) hop();   // 初めの分
  return {
    begin(t0) {
      S.t0 = Math.ceil(t0 * sr) / sr;   // 標本の境目に合わせる（つなぎ目を隙間なく）
      const w = S.wait; S.wait = []; for (const b of w) send(b);
      S.timer = setInterval(() => { const d = performance.now() - S.last; if (d > TICK_GAP) tick(d); }, 100);
    },
    tick,
    /** 止める: 作るのをやめ、予約を消す。at＝その時刻まで鳴っている物は残す（差し替えの時に少しずつ下げる間） */
    stop(at) {
      S.dead = true; clearInterval(S.timer); S.buf = null; S.wait = [];
      for (const s of [...S.nodes]) {
        try { s.stop(at || 0); } catch (_) {}
        if (at && s._at < at) continue;
        s.onended = null; S.nodes.delete(s); try { s.disconnect(); } catch (_) {}
      }
    },
    /** 開発用の読み取り（tests）: 予約の数・先の秒・最近の予約（時刻・曲の秒・長さ）・作った秒と掛かったミリ秒・1 回の tick の一番長いミリ秒・途切れた数 */
    dbg: () => ({ rate, nodes: S.nodes.size, ahead: S.t0 == null ? 0 : till() - actx.currentTime, log: S.log.map(x => ({ ...x })), madeSec: S.made, ms: S.ms, maxTick: S.maxTick, gaps: S.gaps, dead: S.dead }),
  };
}
