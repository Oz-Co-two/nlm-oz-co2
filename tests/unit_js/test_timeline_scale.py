"""js/nle/timeline-scale.js: タイムラインの拍の数字・縦の線の間引き（何拍ごとに描くか）・端で窓を送る速さ"""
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
