"""js/audio/play-speed.js: 再生速度（音の高さを変えずに時間だけを伸ばす・2026-12-21）の計算。docs/開発メモ/音と書き出し.md「再生速度」。

伸ばした音の位置（クリックの列・急な立ち上がりとして拾われない弱いクリック・長い曲でも積み重ならない）・高さと大きさ（正弦波）・途中で音が跳ねない・
左右の関係・無音と短い区間・区間の表どおりの足し合わせ（createMix）・急な立ち上がりの拾い方（createAttacks）・
作った音を切って予約した時のつなぎ目（OfflineAudioContext で鳴らした物と、切らずに作った物が同じ）・止めた後に残らない。"""

HEAD = """
const m = await import('/js/audio/play-speed.js');
let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const buf = (L, R) => ({ length: L.length, numberOfChannels: R ? 2 : 1, getChannelData: c => (c ? R : L) });
const mixOf = (L, R, sr) => m.createMix([{ buf: buf(L, R), at: 0, bo: 0, du: L.length / sr }], sr);
// 曲の全体（start 秒から）を伸ばす。attacks＝false なら急な立ち上がりを固定しない
const run = (L, R, sr, rate, o = {}) => { const read = mixOf(L, R, sr), start = Math.round((o.start || 0) * sr), st = m.createStretch({ read, sr, rate, start, attacks: o.attacks === false ? null : m.createAttacks(read, sr) });
  const n = Math.floor((L.length - start) / rate / st.hop), a = new Float32Array(n * st.hop), b = new Float32Array(n * st.hop); for (let i = 0; i < n; i++) st.next(a, b, i * st.hop); return [a, b]; };
// クリックの列: 1ms で消える雑音の粒を times（秒）に置く
const clicks = (sec, sr, times, amp = 0.5) => { const x = new Float32Array(Math.round(sec * sr)); for (const t of times) { const i = Math.round(t * sr); for (let k = 0; k < sr * 0.004; k++) x[i + k] += amp * (k ? 2 * rnd() - 1 : 1) * Math.exp(-k / (sr * 0.001)); } return x; };
const peak = a => a.reduce((m, v) => Math.max(m, Math.abs(v)), 0);
const train = (sec, lo, hi) => { const t = []; for (let p = 0.3; p < sec - 0.3; p += lo + (hi - lo) * rnd()) t.push(p); return t; };
// あるべき時刻 t（出力の秒）の ±band 秒で、強さの重心のずれと、一番強い所のずれ（ミリ秒）
const near = (y, sr, t, band) => { const a = Math.max(0, Math.round((t - band) * sr)), z = Math.min(y.length, Math.round((t + band) * sr)); let s = 0, c = 0, best = -1, at = 0;
  for (let i = a; i < z; i++) { const v = y[i] * y[i]; s += v; c += v * i; if (v > best) { best = v; at = i; } } return { mean: (c / s / sr - t) * 1000, peak: (at / sr - t) * 1000, sum: s }; };
"""


def _js(t, body):
    t.fresh()
    return t.ed.js("(async () => {" + HEAD + body + "})()")


def test_speed_of(t):
    '''速さは 25〜100 の 5 刻みに丸める・数でなければ 100'''
    t.eq(_js(t, "return [100, 50, 47, 48, 0, 25, 22, 300, '75', 'x', null, undefined, NaN].map(m.speedOf);"),
         [100, 50, 45, 50, 25, 25, 25, 100, 75, 100, 25, 100, 100], "丸め")


def test_click_positions(t):
    '''クリックの列（0.12〜0.5 秒おき・伴奏つきも）: 25・50・75・95% のどれでも、伸ばした後のクリックがあるべき時刻（曲の秒÷速さ）から 15ms 以内に 1 回だけ鳴る'''
    r = _js(t, """
const sr = 44100, times = train(12, 0.12, 0.5), out = [];
for (const back of [0, 0.08]) { const x = clicks(12, sr, times); for (let i = 0; i < x.length; i++) for (const f of [110, 165, 277]) x[i] += back * Math.sin(2 * Math.PI * f * i / sr);
  for (const rate of [0.25, 0.5, 0.75, 0.95]) { const [y] = run(x, null, sr, rate);
    // 伴奏を引くために、隣との差で見る。二度打ち＝±60ms の中で、主な山の ±5ms の外に残る強さの割合
    const d = y.map((v, i) => (i ? v - y[i - 1] : 0)); let mx = 0, echo = 0;
    for (const p of times.slice(0, -1)) { const e = near(d, sr, p / rate, 0.06); mx = Math.max(mx, Math.abs(e.peak)); const q = near(d, sr, p / rate + e.peak / 1000, 0.005); echo = Math.max(echo, 1 - q.sum / e.sum); }
    out.push({ back, rate, n: times.length, mx: +mx.toFixed(2), echo: +echo.toFixed(3) }); } }
return out;""")
    t.info("クリックのずれの最大（ms）: " + " / ".join(f"{'伴奏つき ' if x['back'] else ''}{x['rate']:.0%} {x['mx']}" for x in r))
    for x in r:
        t.ok(x["n"] > 25 and x["mx"] <= 15, f"{x}: 15ms 以内")
        t.ok(x["echo"] < 0.2, f"{x}: 1 回だけ鳴る（ほかの所に残る強さ）")


def test_positions_without_attacks(t):
    '''急な立ち上がりとして拾われない音でも位置は合う: 固定をしない道で伸ばしたクリックの強さの重心が、25% でも 15ms 以内'''
    r = _js(t, """
const sr = 44100, times = train(12, 0.4, 0.7), x = clicks(12, sr, times);
return [0.25, 0.5, 0.75].map(rate => { const [y] = run(x, null, sr, rate, { attacks: false }); return Math.max(...times.slice(0, -1).map(p => Math.abs(near(y, sr, p / rate, 0.15).mean))); });""")
    t.info(f"強さの重心のずれの最大（ms・25/50/75%）: {[round(x, 1) for x in r]}")
    t.ok(max(r) <= 15, f"15ms 以内 {r}")


def test_no_drift(t):
    '''ずれは積み重ならない: 4 分の曲を 50% に伸ばした終わりの 20 秒でも、初めの 20 秒と同じ小ささ。途中（曲の 100 秒）から始めても同じ'''
    r = _js(t, """
const sr = 8000, times = train(240, 0.3, 0.8), x = clicks(240, sr, times), rate = 0.5;
const worst = (y, t0, a, z) => Math.max(...times.filter(p => p >= a && p < z).map(p => Math.abs(near(y, sr, (p - t0) / rate, 0.06).peak)));
const [y] = run(x, null, sr, rate), [w] = run(x, null, sr, rate, { start: 100 });
return { head: worst(y, 0, 1, 20), tail: worst(y, 0, 219, 239), mid: worst(w, 100, 101, 130), len: y.length / sr };""")
    t.info(f"ずれの最大（ms）: 初め {r['head']:.2f}・終わり {r['tail']:.2f}・途中から {r['mid']:.2f}")
    t.ok(abs(r["len"] - 480) < 0.1, f"長さ＝元÷速さ {r['len']}")
    t.ok(max(r["head"], r["tail"], r["mid"]) <= 5, f"{r}")


def test_pitch_and_smooth(t):
    '''正弦波（440Hz）: 高さが変わらない（±0.1%）・大きさが揺れない（±3%）・途中で音が跳ねない（隣の標本との差が正弦波の動きを超えない）。25・50・75・100%'''
    r = _js(t, """
const sr = 44100, f = 440, amp = 0.4, x = new Float32Array(sr * 6).map((_, i) => amp * Math.sin(2 * Math.PI * f * i / sr));
return [0.25, 0.5, 0.75, 1].map(rate => { const [y] = run(x, null, sr, rate), a = sr, z = y.length - sr; let up = [], mx = 0, jump = 0, lo = 9;
  for (let i = a; i < z; i++) { if (y[i - 1] < 0 && y[i] >= 0) up.push(i - y[i] / (y[i] - y[i - 1])); jump = Math.max(jump, Math.abs(y[i] - y[i - 1])); }
  const per = Math.round(sr / f * 4); for (let i = a; i + per < z; i += per) { let p = 0; for (let k = 0; k < per; k++) p = Math.max(p, Math.abs(y[i + k])); mx = Math.max(mx, p); lo = Math.min(lo, p); }
  return { rate, hz: (up.length - 1) / (up[up.length - 1] - up[0]) * sr, mx, lo, jump: jump / (2 * amp * Math.sin(Math.PI * f / sr)) }; });""")
    for x in r:
        t.ok(abs(x["hz"] / 440 - 1) < 0.001, f"{x['rate']:.0%}: 高さ {x['hz']:.2f}Hz")
        t.ok(x["lo"] > 0.4 * 0.97 and x["mx"] < 0.4 * 1.03, f"{x['rate']:.0%}: 大きさ {x['lo']:.3f}〜{x['mx']:.3f}")
        t.ok(x["jump"] < 1.05, f"{x['rate']:.0%}: 跳ねない {x['jump']:.3f}")


def test_same_at_full_rate(t):
    '''速さ 1 で通すと、元の音とほぼ同じ（窓の重ね方・逆変換に抜けが無い。本番の 100% はこの計算を通らない）'''
    r = _js(t, """
const sr = 44100, L = new Float32Array(sr * 2).map((_, i) => 0.3 * Math.sin(i * 0.05) + 0.1 * (rnd() - 0.5)), R = L.map((v, i) => 0.5 * v + 0.2 * Math.sin(i * 0.013));
const [a, b] = run(L, R, sr, 1, { attacks: false }); let e = 0; for (let i = 0; i < a.length - 4000; i++) e = Math.max(e, Math.abs(a[i] - L[i]), Math.abs(b[i] - R[i])); return e;""")
    t.ok(r < 1e-4, f"差の最大 {r}")


def test_stereo_kept(t):
    '''左右の関係が変わらない: 左だけの音は右に漏れない・左右で 1/4 周期ずれた音は、伸ばしてもずれたまま・モノラルは左右に同じ音'''
    r = _js(t, """
const sr = 44100, n = sr * 4, s = new Float32Array(n).map((_, i) => 0.4 * Math.sin(2 * Math.PI * 330 * i / sr)), c = new Float32Array(n).map((_, i) => 0.4 * Math.cos(2 * Math.PI * 330 * i / sr));
const [a, b] = run(s, new Float32Array(n), sr, 0.5), leak = peak(b);
const [p, q] = run(s, c, sr, 0.5); let dot = 0, k = 0; for (let i = sr; i < sr * 6; i++) { dot += p[i] * q[i]; k += p[i] * p[i]; }
const [u, v] = run(s, null, sr, 0.5); return { leak, dot: dot / k, same: peak(u.map((x, i) => x - v[i])) < 1e-6, pow: Math.sqrt(k / (sr * 5)) };""")
    t.ok(r["leak"] < 1e-6, f"漏れない {r['leak']}")
    t.ok(abs(r["dot"]) < 0.02 and abs(r["pow"] - 0.2828) < 0.01, f"1/4 周期のずれのまま（内積 0）{r}")
    t.ok(r["same"], "モノラルは左右が同じ")


def test_silence_and_short(t):
    '''無音は無音のまま（数でない値が出ない）・10ms だけの短い区間もその場所だけに鳴る・曲の外（終わりの後）は無音'''
    r = _js(t, """
const sr = 44100, z = new Float32Array(sr * 2), [a] = run(z, null, sr, 0.25), out = { quiet: a.every(v => v === 0) };
const x = clicks(2, sr, [0.3]), read = m.createMix([{ buf: buf(x), at: 1, bo: 0.3, du: 0.01 }], sr), st = m.createStretch({ read, sr, rate: 0.5, start: 0, attacks: m.createAttacks(read, sr) });
const n = Math.floor(sr * 6 / st.hop), y = new Float32Array(n * st.hop), w = new Float32Array(n * st.hop); for (let i = 0; i < n; i++) st.next(y, w, i * st.hop);
const at = []; for (let i = 0; i < y.length; i++) if (Math.abs(y[i]) > 0.02) at.push(i / sr); out.from = at[0]; out.to = at[at.length - 1]; out.nan = y.some(v => !Number.isFinite(v)); return out;""")
    t.ok(r["quiet"] and not r["nan"], "無音のまま・数でない値が無い")
    t.ok(1.95 < r["from"] <= 2.002 and r["to"] < 2.1, f"曲の 1 秒＝2 秒の所だけ {r}")


def test_mix_pieces(t):
    '''区間の表どおりに読む: 時刻・音の中の位置・長さ・重なる源は足す・音の終わりで切れる・表の外は 0・曲の頭より前から読んでも 0'''
    r = _js(t, """
const A = Float32Array.from({ length: 10 }, (_, i) => i + 1), B = Float32Array.from({ length: 10 }, () => 100);
const read = m.createMix([{ buf: buf(A), at: 0.2, bo: 0.3, du: 0.4 }, { buf: buf(B, A), at: 0.4, bo: 0, du: 0.2 }, { buf: buf(A), at: 1, bo: 0.8, du: 5 }], 10), L = new Float32Array(16), R = new Float32Array(16);
read(-2, 16, L, R); return [[...L], [...R]];""")
    #      曲の標本 -2 -1 0 1  2    3      4        5     6 7 8 9 10 11 12 13
    t.eq(r[0], [0, 0, 0, 0, 4, 5, 106, 107, 0, 0, 0, 0, 9, 10, 0, 0], "左")
    t.eq(r[1], [0, 0, 0, 0, 4, 5, 7, 9, 0, 0, 0, 0, 9, 10, 0, 0], "右（モノラルは左と同じ・ステレオは右）")


def test_attacks(t):
    '''急な立ち上がり: 置いた所を 1ms 以内で拾う・50ms より近い 2 つは強い方だけ・なだらかな音の変化と小さなざわめきは拾わない・どの範囲で聞いても同じ答え'''
    r = _js(t, """
const sr = 48000, times = [0.4, 0.95, 1.49, 2.013, 2.6], x = clicks(4, sr, times); const extra = clicks(4, sr, [2.63], 0.1); for (let i = 0; i < x.length; i++) x[i] += extra[i] + 0.05 * Math.sin(i * 0.02) * (1 + Math.sin(i / sr * 6));
const read = mixOf(x, null, sr), at = m.createAttacks(read, sr), all = at(100, x.length), again = m.createAttacks(read, sr), parts = []; for (let i = 3; i >= 0; i--) parts.unshift(...again(i ? i * sr : 100, (i + 1) * sr - 1));   // 100＝曲の頭の鳴り始めは除く
return { d: times.map((p, i) => (all[i] / sr - p) * 1000), n: all.length, same: JSON.stringify(all) === JSON.stringify(parts) };""")
    t.eq(r["n"], 5, "拾った数（近い弱い方・ゆっくりした揺れは入らない）")
    t.ok(all(abs(x) < 1 for x in r["d"]), f"ずれ（ms）{r['d']}")
    t.ok(r["same"], "聞き方によらず同じ")


SLOW = """
const sr = 44100, x = new Float32Array(sr * 20).map((_, i) => 0.3 * Math.sin(2 * Math.PI * 220 * i / sr) + 0.05 * (rnd() - 0.5)); for (let p = 0.5; p < 19; p += 0.5) x[Math.round(p * sr)] += 0.5;
const read = mixOf(x, null, sr), open = (ctx, o) => m.createSlowSong({ actx: ctx, out: ctx.destination, rate: 0.5, read, attacks: m.createAttacks(read, sr), song: 1, end: 20, ...o });
const fill = s => { for (let i = 0; i < 400 && s.dbg().ahead < m.AHEAD; i++) s.tick(1000); };
"""


def test_scheduled_seamless(t):
    '''約 0.1 秒ずつに切って予約した音: 3 秒先まで予約して鳴らした音（OfflineAudioContext）が、切らずに作った音とぴったり同じ（つなぎ目の隙間・重なり・跳ねが無い）'''
    r = _js(t, SLOW + """
const ctx = new OfflineAudioContext(2, sr * 3, sr), s = open(ctx, {}); s.begin(0.02); fill(s); const d = s.dbg(), y = (await ctx.startRendering()).getChannelData(0); s.stop();
const st = m.createStretch({ read, sr, rate: 0.5, start: sr, attacks: m.createAttacks(read, sr) }), n = Math.floor(sr * 3 / st.hop), a = new Float32Array(n * st.hop), b = new Float32Array(n * st.hop); for (let i = 0; i < n; i++) st.next(a, b, i * st.hop);
const t0 = Math.ceil(0.02 * sr); let e = 0; for (let i = 0; i < sr * 2.9; i++) e = Math.max(e, Math.abs(y[t0 + i] - a[i])); return { e, n: d.log.length, ahead: d.ahead, before: peak(y.subarray(0, t0)) };""")
    t.ok(r["n"] >= 25 and r["ahead"] >= 3, f"予約 {r}")
    t.ok(r["e"] < 1e-5, f"切らずに作った音との差の最大 {r['e']}")
    t.eq(r["before"], 0, "鳴らし始める時刻より前は無音")


def test_slow_song_stop(t):
    '''止めたら予約が残らず、もう作らない・曲の終わりまで作ったら増えない・差し替え（stop(時刻)）はその時刻より後の予約だけをすぐ消す'''
    r = _js(t, SLOW + """
const ctx = new OfflineAudioContext(2, sr * 3, sr), s = open(ctx, {}); s.begin(0); fill(s); const a = s.dbg(); s.stop(); s.tick(1000); const b = s.dbg();
const e = open(ctx, { song: 19.8 }); e.begin(0); for (let i = 0; i < 300; i++) e.tick(1000); const c = e.dbg(); e.stop();
const f = open(ctx, {}); f.begin(0); fill(f); f.stop(0.25); const g = f.dbg(); f.stop();
return { a: a.nodes, b: [b.nodes, b.dead, b.madeSec === a.madeSec], end: c.ahead, g: g.nodes, len: a.log[0].du };""")
    t.ok(r["a"] >= 25, f"止める前の予約 {r['a']}")
    t.eq(r["b"], [0, True, True], "止めた後: 予約 0・もう作らない")
    t.ok(0.4 <= r["end"] <= 1.2, f"曲の終わり（あと 0.2 秒＝0.4 秒ぶん）の少し先で止まる {r['end']}")
    t.eq(r["g"], -(-0.25 // r["len"]), "その時刻までに鳴り始める物だけ残る")
