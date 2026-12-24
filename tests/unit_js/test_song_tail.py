"""js/audio/song-tail.js: 曲の終わりを詰める（2026-12-21）の計算。docs/開発メモ/音と書き出し.md「曲の終わりを詰める」。

①音が小さくなった所（終わりが無音・だんだん小さく・途中に静かな所・最後まで大きい・全部無音・短い曲・1 つだけの大きな音・片方のチャンネル）・
切る所を Music の区間の表に当てる（1 本・分割・切る所が区間の間・無音追加・テンポパート＝区間の頭の秒）・詰める前の形（fullSegs）・最後の物から 2 秒の下限・
一番後ろの物・フェードの範囲と大きさ・秒の欄の読み方・長い曲（10 分）の重さ。解析の帯の「目盛りが変わったか」（sameGrid）もここで。"""

HEAD = """
const m = await import('/js/audio/song-tail.js');
const sr = 22050;
// [秒, 始めの振幅, 終わりの振幅] の並びから音を作る（振幅は dB でまっすぐ変わる・0 は無音）
const mk = (parts, f = 220) => { const x = new Float32Array(parts.reduce((a, p) => a + Math.round(p[0] * sr), 0)); let i = 0;
  for (const [sec, a0, a1 = a0] of parts) { const n = Math.round(sec * sr); for (let k = 0; k < n; k++, i++) x[i] = a0 ? a0 * Math.pow(a1 / a0, k / n) * Math.sin(2 * Math.PI * f * i / sr) : 0; } return x; };
const whole = x => [[0, x.length / sr, 0]];
const quiet = (x, db) => m.quietFrom(m.tailLevels([x], sr), whole(x), db);
const r2 = v => (v == null ? v : Math.round(v * 100) / 100);
"""


def _js(t, body):
    t.fresh()
    return t.ed.js("(async () => {" + HEAD + body + "})()")


def _near(t, got, want, msg, tol=0.04):
    t.ok(got is not None and abs(got - want) <= tol, f"{msg}: {got} / {want}")


def test_quiet_from(t):
    '''①音が小さくなった所: その大きさを超える音が、そこから後ろにもう無い所。終わりの無音・だんだん小さく（値を下げるほど後ろ）・途中の静かな所は飛ばす・
    最後まで大きければ曲の終わり・全部無音なら無し'''
    r = _js(t, """const fade = mk([[10, 0.5], [6, 0.5, 0.0005], [4, 0]]), gap = mk([[5, 0.5], [5, 0.001], [5, 0.5], [3, 0.001]]);
return { cut: r2(quiet(mk([[8, 0.5], [5, 0]]), -30)), noise: r2(quiet(mk([[8, 0.5], [5, 0.002]]), -30)), fade: [-20, -30, -40, -50].map(d => r2(quiet(fade, d))), gap: r2(quiet(gap, -30)), gapLow: r2(quiet(gap, -20)),
  loud: r2(quiet(mk([[9, 0.5]]), -30)), none: quiet(mk([[5, 0]]), -30), empty: m.quietFrom(m.tailLevels([], sr), [], -30), short: r2(quiet(mk([[0.3, 0.5], [0.3, 0]]), -30)) };""")
    _near(t, r["cut"], 8, "終わりの無音")
    _near(t, r["noise"], 8, "−48dB の雑音は鳴っていない")
    for got, want, db in zip(r["fade"], (12, 13, 14, 15), (-20, -30, -40, -50)):   # 6 秒で 60dB 下がる＝1 秒に 10dB
        _near(t, got, want, f"だんだん小さく {db}dB", 0.06)
    _near(t, r["gap"], 15, "途中の静かな所では切らない（後ろにまだ大きい音がある）")
    t.eq(r["gapLow"], r["gap"], "途中に静かな所がある曲は、値を変えても同じ")
    t.eq((r["loud"], r["none"], r["empty"]), (9, None, None), "最後まで大きい＝曲の終わり・全部無音・音が無い")
    _near(t, r["short"], 0.3, "とても短い曲")


def test_quiet_reference(t):
    '''「曲の大きい所」は、一番大きい一瞬では決めない（1 回だけの大きな音に引きずられない）・長い無音にも引きずられない。短い雑音 1 つでは「まだ鳴っている」と数えない・片方のチャンネルだけでも同じ'''
    r = _js(t, """const base = [[10, 0.1], [4, 0.0005]], a = mk(base), b = mk(base), c = mk([[10, 0.1], [200, 0]]), click = mk(base), sil = new Float32Array(a.length);
for (let i = 0; i < sr * 0.05; i++) b[sr * 3 + i] = 0.9;                       // 50ms だけの大きな音
click[sr * 13] = 0.01;                                                          // 1 標本だけのノイズ（−20dB）
const L = x => m.tailLevels(x, sr), q = (L, x) => r2(m.quietFrom(L, whole(x), -30));
return { a: q(L([a]), a), b: q(L([b]), b), c: q(L([c]), c), click: q(L([click]), click), one: q(L([a, sil]), a), refs: [L([a]).ref, L([b]).ref, L([c]).ref], amp: Math.sqrt(L([a]).ref * 2), n: L([a]).pk.length, top: L([b]).top };""")
    for k in ("a", "b", "c", "click", "one"):
        _near(t, r[k], 10, k)
    t.ok(max(r["refs"]) / min(r["refs"]) < 1.05, f"大きい所はどれも同じ: {r['refs']}")
    _near(t, r["amp"], 0.1, "大きい所の振幅", 0.002)
    t.ok(abs(r["n"] - 1400) <= 5 and round(r["top"], 2) == 0.9, f"ほぼ 10ms ごとの表・頂点: {r['n']}・{r['top']}")


def test_cut_segments(t):
    '''切る所を Music の区間に当てる: 後ろの区間は消し、またぐ区間は縮める（元の音源の中の位置 off・拍はそのまま・ほかの項目も残す）。区間の間で切ると、曲の終わりは前の区間の終わり'''
    r = _js(t, """const one = [{ beat: 0, off: 0, dur: 30, at: 0 }], two = [{ beat: 0, off: 0, dur: 10, at: 0, x: 1 }, { beat: 24, off: 14, dur: 8, at: 12 }, { beat: 40, off: 22, dur: 8, at: 20 }];
const end = s => s.reduce((a, o) => Math.max(a, o.beat / 2 + o.dur), 0);
return { one: m.cutSegs(one, 20), same: m.cutSegs(one, 30), over: m.cutSegs(one, 40), two: m.cutSegs(two, 15), gap: m.cutSegs(two, 11), edge: m.cutSegs(two, 20), all: m.cutSegs(two, 99),
  fit: [15.03, 11, 9.95, 20.02, 40, 1].map(x => m.fitCut(two, x, 2)), gapLo: [m.fitCut(two, 11, 10.5), m.fitCut(two, 10.2, 11)], end: m.endOf(two), noRoom: m.fitCut(one, 5, 31),
  ends: [15.1, 10, 10, 20.1].map(x => end(m.cutSegs(two, x))) };""")
    t.eq(r["one"], [{"beat": 0, "off": 0, "dur": 20}], "1 本を縮める")
    t.eq((r["same"], r["over"]), ([{"beat": 0, "off": 0, "dur": 30}],) * 2, "曲の終わりより後ろは変わらない")
    a = {"beat": 0, "off": 0, "dur": 10, "x": 1}
    t.eq(r["two"], [a, {"beat": 24, "off": 14, "dur": 3}], "またぐ区間を縮め、後ろを消す")
    t.eq(r["gap"], [a], "区間の間＝後ろを消すだけ")
    t.eq(r["edge"], [a, {"beat": 24, "off": 14, "dur": 8}], "区間の境目")
    t.eq(len(r["all"]), 3, "後ろまで残す")
    t.eq([round(x, 3) for x in r["fit"]], [15.1, 10, 10, 20.1, 28, 2], "0.1 秒の目盛りへ切り上げ・区間の間は前の区間の終わり・曲の終わりより後ろは曲の終わり・下限")
    t.eq([round(x, 3) for x in r["gapLo"]], [12.1, 12.1], "前の区間の終わりが下限より前なら、次の区間の頭のすぐ後ろ")
    t.eq((r["end"], r["noRoom"]), (28, 30), "曲の終わり・下限が曲の終わりより後ろ＝詰められない")
    t.eq([round(x, 3) for x in r["ends"]], [15.1, 10, 10, 20.1], "直した値で切った曲の終わりは、いつもその値と同じ")


def test_full_segments(t):
    '''詰める前の形: 一番後ろで鳴り終わる区間を元の音源の終わりまで（無音追加 off0 も数える）。続きの音を別の区間が使っていればその手前まで・音源の終わりより後ろの無音は外す。
    詰めた物は、同じ区間の表に戻る'''
    r = _js(t, """const S = (...a) => a.map(([at, off, dur]) => ({ beat: at * 2, off, dur, at })), D = 30, F = (s, o = 0) => m.fullSegs(s, o, D).map(x => x.dur), T = (s, o = 0) => m.isTrimmed(s, o, D);
return { whole: [F(S([0, 0, 30])), T(S([0, 0, 30]))], cut: [F(S([0, 0, 18])), T(S([0, 0, 18]))], lead: [F(S([0, 0, 20]), -0.5), T(S([0, 0, 30.5]), -0.5)], moved: [F(S([4, 0, 25])), F(S([0, 0, 10], [12, 14, 8]))],
  order: [F(S([0, 20, 10], [10, 0, 20])), T(S([0, 20, 10], [10, 0, 20]))], orderCut: F(S([0, 20, 10], [10, 0, 12])), over: [F(S([0, 0, 34])), T(S([0, 0, 34]))], none: [F([]), T([])],
  back: F(m.cutSegs(m.fullSegs(S([0, 0, 10], [12, 14, 16]), 0, D), 20).map((s, i) => ({ ...s, at: [0, 12][i] }))) };""")
    t.eq(r["whole"], [[30], False], "切っていない")
    t.eq(r["cut"], [[30], True], "右端を縮めた")
    t.eq(r["lead"], [[30.5], False], "無音追加 0.5 秒＝曲は 30.5 秒")
    t.eq(r["moved"], [[30], [10, 16]], "Music を動かした・分割した（前の区間はそのまま）")
    t.eq(r["order"], [[10, 20], False], "並べ替え: 続きの音は前で使っている＝詰めていない")
    t.eq(r["orderCut"], [10, 20], "並べ替えた物を詰めた時は、使っている音の手前まで")
    t.eq((r["over"], r["none"]), ([[30], False], [[], False]), "音源の終わりより後ろの無音・区間が無い")
    t.eq(r["back"], [10, 16], "詰めた区間を戻すと元の長さ")


def test_floor_and_last_object(t):
    '''最後の物（全部の難易度のノーツ・ボム・壁の終わり・アークとチェーンの終わり。ライトは数えない）から必ず 2 秒残す。物が無い時も 2 秒より短くしない'''
    r = _js(t, """const L = m.lastObjectBeat, st = { notes: [{ beat: 4 }], lightEvents: [{ beat: 99 }] };
return { last: [L([st]), L([st, { bombs: [{ beat: 6 }] }]), L([st, { walls: [{ beat: 3, dur: 5 }] }]), L([st, { arcs: [{ b: 2, tb: 9 }] }]), L([st, { chains: [{ b: 10, tb: 10.5 }, { b: 1, tb: 2 }] }]), L([{ lightEvents: [{ beat: 5 }] }]), L([])],
  low: [14, 14.004, 0, null].map(m.lowest), bad: Array.from({ length: 3000 }, (_, i) => i * 0.0377).filter(x => { const v = m.lowest(x) - x; return v < 2 || v > 2.021; }),
  cut: m.fitCut([{ beat: 0, off: 0, dur: 30, at: 0 }], 3, m.lowest(14)) };""")
    t.eq(r["last"], [4, 6, 8, 9, 10.5, None, None], "一番後ろの物の終わりの拍")
    t.eq([round(x, 4) for x in r["low"]], [16.01, 16.02, 2.01, 2], "下限（1ms の丸めで割らないよう 1/100 秒だけ足す）")
    t.eq((r["bad"], round(r["cut"], 3)), ([], 16.01), "どの位置でも 2 秒以上・切る所は下限より前へ行かない")


def test_pieces_with_lead_in_and_tempo(t):
    '''①を、無音追加・分割・テンポパート（区間の頭の秒 at がずれる）のある並びで: 曲頭からの秒で返す。切り取った所の音は数えない'''
    r = _js(t, """const x = mk([[10, 0.5], [10, 0.0005]]), L = m.tailLevels([x], sr), P = (segs, off0) => m.piecesOf(segs, off0, 20), q = (segs, off0 = 0) => r2(m.quietFrom(L, P(segs, off0), -30));
return { lead: [P([{ off: 0, dur: 20.5, at: 0 }], -0.5), q([{ off: 0, dur: 20.5, at: 0 }], -0.5)], late: q([{ off: 0, dur: 20, at: 3.75 }]), split: q([{ off: 0, dur: 4, at: 0 }, { off: 12, dur: 8, at: 4 }]),
  swap: q([{ off: 12, dur: 8, at: 0 }, { off: 0, dur: 6, at: 8 }]), tail: q([{ off: 12, dur: 8, at: 0 }]) };""")
    t.eq(r["lead"][0], [[0, 20, 0.5]], "無音追加＝後ろへずれる")
    _near(t, r["lead"][1], 10.5, "無音追加 0.5 秒")
    _near(t, r["late"], 13.75, "Music を 3.75 秒の所から")
    _near(t, r["split"], 4, "分割: 後ろの区間は静かな所だけ＝前の区間の終わり")
    _near(t, r["swap"], 14, "並べ替え: 後ろに大きい所")
    t.eq(r["tail"], None, "鳴る所が全部静か")


def test_fade(t):
    '''フェードアウト: 曲の終わりの手前に掛かり、まっすぐ 1→0。曲より長ければ曲の頭から・0 秒なら無し'''
    r = _js(t, """const f = m.fadeSpan(30, 2); return { f, none: [m.fadeSpan(30, 0), m.fadeSpan(0, 2)], long: m.fadeSpan(3, 5), gain: [0, 28, 28.5, 29, 30, 31].map(s => m.fadeGain(f, s)), off: m.fadeGain(null, 5) };""")
    t.eq((r["f"], r["none"], r["long"]), ({"a": 28, "b": 30}, [None, None], {"a": 0, "b": 3}), "範囲")
    t.eq((r["gain"], r["off"]), ([1, 1, 0.75, 0.5, 0, 0], 1), "大きさ")


def test_seconds_text(t):
    '''秒の欄: 「3:05.2」「185.2」（全角・コンマの小数点も）を受ける。ほかは受けない。出す時は 0.1 秒まで'''
    r = _js(t, """return { ok: ['3:05.2', '185.2', '0:07', ' 7 ', '３：０５．２', '1,5', '.5', '12:00', '90'].map(m.parseSec),
  ng: ['', 'abc', '-1', '3:60', '3:5:1', '1e3', '3:', '5秒', null, undefined, 'NaN', 'Infinity'].map(m.parseSec), out: [185.2, 0, 59.96, 60, 7.04, 754.99].map(m.fmtSec) };""")
    t.eq(r["ok"], [185.2, 185.2, 7, 7, 185.2, 1.5, 0.5, 720, 90], "受ける")
    t.eq(set(r["ng"]), {None}, f"受けない: {r['ng']}")
    t.eq(r["out"], ["3:05.2", "0:00.0", "1:00.0", "1:00.0", "0:07.0", "12:35.0"], "出す字")


def test_long_song_is_quick(t):
    '''10 分の曲（48kHz・ステレオ）でも、音の大きさの表と①の計算は待たせない（目安 0.3 秒・テストは混んだ PC を見込んで 1.5 秒）'''
    r = _js(t, """const n = 48000 * 600, L = new Float32Array(n), R = new Float32Array(n); for (let i = 0; i < n - 48000 * 12; i++) { L[i] = ((i * 7919) % 2003) / 4000 - 0.25; R[i] = L[i] * 0.8; }
const t0 = performance.now(), v = m.tailLevels([L, R], 48000), q = m.quietFrom(v, [[0, 600, 0]], -30), ms = performance.now() - t0; return { ms, q, n: v.pk.length };""")
    _near(t, r["q"], 588, "終わりの無音 12 秒")
    t.ok(r["ms"] < 1500 and r["n"] == 60000, f"掛かった時間（ミリ秒）: {r['ms']:.0f}")


def test_same_grid(t):
    '''解析の帯の「目盛りが変わったか」（song-analysis.js の sameGrid）: 曲の終わりを縮めただけ（右端・後ろの区間を消した）なら同じ。伸ばした・動かした・途中を切った・BPM 等が変わったら違う'''
    r = _js(t, """const { sameGrid: s } = await import('/js/analysis/song-analysis.js');
const g = (ms, o = {}) => ({ bpm: 120, leadMs: 0, tp: [], mb: 0, ms, song: 'a', ...o }), two = [[0, 0, 10], [20, 10, 20]];
return { same: [s(g(null), g(null)), s(g(null), g([[0, 0, 12]])), s(g(two), g([[0, 0, 10], [20, 10, 5]])), s(g(two), g([[0, 0, 7]])), s(g(null, { mb: 4 }), g([[4, 0, 9]])), s(g([[0, 0, 12]]), g([[0, 0, 12]]))],
  diff: [s(g([[0, 0, 12]]), g(null)), s(g([[0, 0, 12]]), g([[0, 0, 13]])), s(g(two), g([[0, 0, 9], [20, 10, 20]])), s(g(null), g([[2, 0, 12]])), s(g(null), g([[0, 1, 12]])), s(g(null), g(null, { bpm: 121 })), s(g(null), g(null, { leadMs: 5 })),
    s(g(null), g(null, { tp: [[4, 99]] })), s(g(null), g(null, { song: 'b' })), s(g(null), g(null, { mb: 1 })), s(g([[0, 0, 7]]), g(two)), s(g(two), g([]))] };""")
    t.eq(r["same"], [True] * 6, "同じとみなす")
    t.eq(r["diff"], [False] * 12, "違う")
