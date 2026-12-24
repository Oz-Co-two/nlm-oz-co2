"""js/nle/timeline-scale.js: タイムラインの拍の数字・縦の線の間引き（何拍ごとに描くか）・端で窓を送る速さ・
NLE の上のホイール 1 回の量（2026-12-21）"""
HEAD = "const m = await import('/js/nle/timeline-scale.js');\n"


def _js(t, body):
    return t.ed.js("(async () => {" + HEAD + body + "})()")


def test_num_step_never_overlaps(t):
    '''拍の数字: どの拡大率・桁数でも、数字と数字の間が 6px 以上空く一番細かい段（1, 2, 4, 8, 16, 32…）になる。2桁までは今までと同じ間引き（22px・11px が境）'''
    t.fresh()
    r = _js(t, """
const bad = [], steps = new Set();
for (let w = 400; w <= 2200; w += 50) for (let span = 4; span <= 2400; span *= 1.07) {
  const ppb = w / span, label = String(Math.ceil(span)).length * 6.2, s = m.beatNumStep(ppb, label);
  steps.add(s);
  if (!Number.isInteger(Math.log2(s))) bad.push(['2のべきでない', w, span, s]);
  if (s * ppb - label < 6 - 1e-9) bad.push(['重なる', w, span, s]);
  if (s > 1 && (s / 2) * ppb >= Math.max(22, label + 6)) bad.push(['間引きすぎ', w, span, s]);
}
return {bad: bad.slice(0, 5), steps: [...steps].sort((a, b) => a - b),
  two: [30, 22, 21.9, 11, 10.9, 5.6].map(p => m.beatNumStep(p, 12.4)), odd: [m.beatNumStep(0, 12), m.beatNumStep(NaN, 12)]};""")
    t.eq(r["bad"], [], "重ならず、間引きすぎない")
    t.ok({1, 2, 4, 8, 16, 32} <= set(r["steps"]), f"段: {r['steps']}")
    t.eq(r["two"], [1, 1, 2, 2, 4, 4], "2桁まで: 22px 以上＝1拍ごと・11px 以上＝2拍ごと・それより詰まれば4拍ごと")
    t.eq(r["odd"], [4096, 4096], "幅が 0・数でない時も終わる")


def test_line_step(t):
    '''拍の縦の線: 間隔が 4px 未満になる拡大率では 4拍ごと・16px 未満の全体表示ではさらに間引く。Music の帯（元が 4拍ごと）も同じ'''
    t.fresh()
    r = _js(t, """return {a: [40, 4, 3.9, 1, 0.9, 0.5, 0.4].map(p => m.beatLineStep(p)), mus: [40, 1, 0.9, 0.4].map(p => m.beatLineStep(p, 4))};""")
    t.eq(r["a"], [1, 1, 4, 4, 8, 8, 16], "1拍ごと→4→8→16…")
    t.eq(r["mus"], [4, 4, 8, 16], "Music の帯は 4拍ごとから")


def test_edge_scroll_rate(t):
    '''端で窓を送る速さ: 端から 24px より内側では 0・入った所はゆっくり・外へ行くほど速い・40px より外では同じ速さ。左は負で、左右で同じ大きさ'''
    t.fresh()
    r = _js(t, """const f = x => m.edgeScrollRate(x, 128, 1000), o = {mid: f(500), in_: [f(976), f(152)], edge: [f(976.1), f(1000), f(1040), f(3000)]};
o.sym = [f(1000) + f(128), f(1020) + f(108)]; o.mono = [...Array(80).keys()].every(i => f(977 + i) >= f(976 + i)); return o;""")
    t.eq((r["mid"], r["in_"]), (0, [0, 0]), "端から離れていれば送らない")
    t.ok(0.25 <= r["edge"][0] < 0.26 and r["edge"][1] == 0.625 and r["edge"][2] == r["edge"][3] == 1.25, f"速さ: {r['edge']}")
    t.eq((r["sym"], r["mono"]), ([0, 0], True), "左右で同じ・外へ行くほど速い")


def test_wheel_beats(t):
    '''NLE の上のホイール 1 回の量: 見えている幅の 1/32〜1/16 の 2 のべき（上限 16 拍）。16 拍より狭い・分割の方が大きい時は 0＝分割どおり。
    利用者に見せた表（10 拍＝分割どおり・20＝1・40＝2・80＝4・540＝16）と合う'''
    t.fresh()
    r = _js(t, """const f = (s, sn = 0.5) => m.wheelBeats(s, sn);
return {table: [10, 20, 40, 80, 540].map(s => f(s)), edge: [4, 15.999, 16, 31.99, 32, 63.99, 64, 127.99, 128, 255.99, 256, 511, 512, 5000].map(s => f(s)),
  mul: [32 * 0.8 * 1.25, 32 * 0.8 * 0.8 * 1.25 * 1.25, 31.999999999999996].map(s => f(s)),
  snap: [f(20, 1), f(20, 2), f(40, 2), f(40, 4), f(600, 32), f(20, 1 / 16)], odd: [f(0), f(-1), f(NaN), f(undefined)]};""")
    t.eq(r["table"], [0, 1, 2, 4, 16], "利用者に見せた表")
    t.eq(r["edge"], [0, 0, 1, 1, 2, 2, 4, 4, 8, 8, 16, 16, 16, 16], "境目と上限")
    t.eq(r["mul"], [2, 2, 2], "拡大・縮小の掛け算で 32 拍がわずかに欠けても 2 拍")
    t.eq(r["snap"], [1, 0, 2, 0, 0, 1], "分割が量より大きい時は分割どおり（同じなら量のまま）")
    t.eq(r["odd"], [0, 0, 0, 0], "幅が 0・数でない時は分割どおり")


def test_wheel_to(t):
    '''行き先: 向きの先の、量の倍数の拍。ちょうど倍数の上なら隣（計算の誤差で同じ所に止まらない）。0 より前へは行かない。
    再生中に戻る時（back）は、通ったばかりの線（back と量の半分の小さい方の内）を飛ばす'''
    t.fresh()
    r = _js(t, """const w = m.wheelTo;
return {mid: [w(13.63, 1, 2), w(13.63, -1, 2)], on: [w(14, 1, 2), w(14, -1, 2)], eps: [w(13.9999999999, 1, 2), w(14.0000000001, -1, 2)],
  zero: [w(0, -1, 2), w(0.5, -1, 2), w(1, -1, 16), w(0, 1, 16)], tri: [w(25 / 3, 1, 1), w(25 / 3, -1, 1), w(25 / 3, 1, 8), w(25 / 3, -1, 8)],
  back: [w(14.2, -1, 2, 1), w(14.9, -1, 2, 1), w(15.1, -1, 2, 1), w(15.5, -1, 2, 5), w(14.9, -1, 2, 0.5), w(14, -1, 2, 1), w(14.2, 1, 2, 1), w(1, -1, 16, 1), w(0.2, -1, 2, 1)]};""")
    t.eq(r["mid"], [14, 12], "13.63 拍から: 進む＝14・戻る＝12")
    t.eq(r["on"], [16, 12], "14 拍ちょうどから: 16 と 12")
    t.eq(r["eps"], [16, 12], "最後の桁のずれは同じ拍として扱う")
    t.eq(r["zero"], [0, 0, 0, 16], "0 より前へは行かない")
    t.eq(r["tri"], [9, 8, 16, 8], "3 連符の打点の上からも拍の線へ")
    t.eq(r["back"], [12, 12, 14, 14, 14, 12, 16, 0, 0], "再生中に戻る時は、通ったばかりの線を飛ばす（進む時は変わらない）")


def test_wheel_notch(t):
    '''細かい量をためる: 1 目盛り（wheelDeltaY 120）は行数の設定（deltaY）に関わらず 1 回で動く。小さい量は 1 目盛り分で 1 段。向きが変わる・300ms より空くと捨てる'''
    t.fresh()
    r = _js(t, """const amt = (deltaY, wheelDeltaY, deltaMode = 0) => m.wheelAmount({deltaY, wheelDeltaY, deltaMode});
const run = list => { const st = {acc: 0, t: 0}; let now = 1000; return list.map(([d, dt = 10]) => m.wheelNotch(st, d, now += dt)); };
return {amt: [amt(100, -120), amt(-33.3, 120), amt(333, -120), amt(15, -15), amt(0, 0), amt(-3, undefined, 1), amt(1, undefined, 2), amt(100), amt(-50, 0)],
  one: run([[1], [1], [-1], [-1, 5000], [-2.5]]), eighth: run(Array(16).fill([0.125])).map((v, i) => v ? i + 1 : 0).filter(Boolean),
  tenth: run(Array(20).fill([-0.1])).filter(Boolean).length, turn: run([[0.6], [-0.6], [-0.6]]), gap: run([[0.6], [0.6, 301], [0.6, 299]]), zero: run([[0.8], [0], [0.2]])};""")
    t.eq([round(v, 4) for v in r["amt"]], [1, -1, 1, 0.125, 0, -1, 1, 1, -0.5], "量（1 目盛り＝1・手前へ＝正）")
    t.eq(r["one"], [True] * 5, "1 目盛りは必ず 1 回で動く（向きを変えた直後・間が空いた後・まとめて届いた時も）")
    t.eq((r["eighth"], r["tenth"]), ([8, 16], 2), "1/8 目盛りは 8 回ごと・1/10 目盛り 20 回で 2 段")
    t.eq((r["turn"], r["gap"]), ([False, False, True], [False, False, True]), "向きが変わる・間が空くと、ためた分を捨てる")
    t.eq(r["zero"], [False, False, True], "0 の量ではためた分が残る")
