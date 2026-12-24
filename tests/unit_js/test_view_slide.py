"""js/three/view-slide.js: 時間を動かした時に 3D の絵を短く滑らせる計算（2026-12-21）。left＝絵のヘッドの拍 − 再生位置の拍（進んだ直後は負）。
画面での確かめは tests/e2e_edit/test_view_slide.py"""
HEAD = "const m = await import('/js/three/view-slide.js');\n"


def _js(t, body):
    return t.ed.js("(async () => {" + HEAD + body + "})()")


def test_slide_curve(t):
    '''減り方: 動かした直後は全部（1）・130ms でちょうど 0・初めが速く、だんだん遅くなる（行き過ぎない・戻らない）。半分は 25ms ほど・9 割は 0.1 秒までに終わる'''
    t.fresh()
    r = _js(t, """const v = Array.from({length: 14}, (_, i) => m.slideLeft(i * 10));
return {ms: m.SLIDE_MS, v, d: v.slice(1).map((x, i) => v[i] - x), odd: [m.slideLeft(-5), m.slideLeft(131), m.slideLeft(1e9)], half: m.slideLeft(25), late: m.slideLeft(100), frame: 1 - m.slideLeft(1000 / 60)};""")
    t.ok(100 <= r["ms"] <= 150, f"長さは 0.1〜0.15 秒: {r['ms']}")
    t.eq((r["v"][0], abs(r["v"][13]) < 1e-12, r["odd"]), (1, True, [1, 0, 0]), "始まりは 1・終わりは 0・範囲の外")
    t.ok(all(a > b > 0 for a, b in zip(r["d"], r["d"][1:])), f"減る量は、だんだん小さくなる: {r['d']}")
    t.ok(0.45 < r["half"] < 0.55 and r["late"] < 0.1, f"25ms で約半分・100ms で 9 割を過ぎる: {r['half']} {r['late']}")
    t.ok(r["frame"] < 0.4, f"60Hz の 1 フレームで動くのは 4 割より少ない（半分に近いと、同じ間隔の線がどちらへ動いたか読めない）: {r['frame']}")


def test_slide_frame_rate(t):
    '''フレームの速さによらない: 60Hz・144Hz・30Hz・ばらばらの間隔のどれで描いても、同じ時刻には同じ所。終わりは必ず 0（-0 でもない）'''
    t.fresh()
    r = _js(t, """const run = gaps => { const s = m.createSlide(); s.push(4, 5, 1000); let now = 1000, i = 0, at60 = null, last = -1, mono = true;
  while (now < 1200) { now = Math.min(now + gaps[i++ % gaps.length], now < 1060 ? 1060 : 1200); const v = s.step(5, now); if (now === 1060) at60 = v; if (v < last) mono = false; last = v; }
  return {at60, end: last, neg: Object.is(last, -0), mono}; };
return [run([1000 / 60]), run([1000 / 144]), run([1000 / 30]), run([3, 41, 9, 0.5])];""")
    t.eq(len({x["at60"] for x in r}), 1, f"60ms の所はどれも同じ: {r}")
    t.ok(-0.3 < r[0]["at60"] < -0.1, "途中")
    t.eq([(x["end"], x["neg"], x["mono"]) for x in r], [(0, False, True)] * 4, "終わりは 0・行き過ぎない")


def test_slide_clamp(t):
    '''上限: 2 拍まではそのまま。それより大きければ、1 拍単位で切って上限の内へ（拍の線の並びはずれない）。向きは変えない'''
    t.fresh()
    r = _js(t, """return {max: m.SLIDE_MAX, v: [0, 0.5, -0.5, 2, -2, 2.25, -2.25, 4, 16, -16, 16.6, -3.0000000001].map(m.slideClamp)};""")
    t.eq(r["max"], 2, "上限")
    t.eq([round(x, 6) for x in r["v"]], [0, 0.5, -0.5, 2, -2, 1.25, -1.25, 2, 2, -2, 1.6, -2], "切った後")


def test_slide_push(t):
    '''続けて動かした時: 次に描くまで絵は今の所のまま・途中の所から続ける（0 へ戻らない・始めからやり直さない）。逆へ動かしたら、その場から逆へ流れる。
    動かない時（曲の頭で戻る）は、滑っている途中の時間を延ばさない。ほかの操作が再生位置を動かしたら、すぐやめる'''
    t.fresh()
    r = _js(t, """const s = m.createSlide(), o = {};
s.push(4, 5, 1000); o.first = s.at(5); o.a = s.step(5, 1030);
s.push(5, 6, 1030); o.join = [s.at(6), o.a - 1, s.start()]; o.b = s.step(6, 1031); o.c = s.step(6, 1160);
s.push(6, 7, 2000); o.d = s.step(7, 2030); s.push(7, 6, 2030); o.back = [s.at(6), o.d + 1]; o.e = s.step(6, 2060);
const q = m.createSlide(); q.push(1, 0, 0); const e1 = q.step(0, 60); q.push(0, 0, 60); o.stay = [e1, q.step(0, 60), q.step(0, 130)];
const w = m.createSlide(); w.push(4, 5, 0); o.other = [w.at(5), w.at(5.5), w.step(9, 10), w.at(9), w.step(5, 11)];
const x = m.createSlide(); x.push(0, 16, 0); o.big = [x.at(16), x.step(16, 0), x.start()]; const a1 = x.step(16, 40); x.push(16, 32, 40); const b1 = x.step(32, 40); o.phase = [b1, (b1 - a1) % 1];
const n = m.createSlide(); o.idle = [n.at(0), n.step(0, 5), n.stop()];
return o;""")
    t.eq(r["first"], -1, "動かした直後の絵は、前の位置のまま")
    t.ok(-0.5 < r["a"] < -0.4, f"30ms: {r['a']}")
    t.ok(abs(r["join"][0] - r["join"][1]) < 1e-9 and abs(r["join"][0] - (r["join"][2] - 6)) < 1e-9, f"途中の所から、次の 1 拍を足して続ける: {r['join']}")
    t.ok(r["join"][0] < r["b"] < r["join"][0] + 0.06, f"すぐ動き続ける: {r['b']}")
    t.eq(r["c"], 0, "最後に動かしてから 130ms で終わる")
    t.ok(abs(r["back"][0] - r["back"][1]) < 1e-9, "逆へ: その場から")
    t.ok(r["back"][0] > r["e"] > 0, f"逆へ流れる: {r['back']} → {r['e']}")
    t.eq((r["stay"][0] == r["stay"][1], r["stay"][2]), (True, 0), "動かなかった時は、今の滑りのまま終わる")
    t.eq(r["other"], [-1, 0, 0, 0, 0], "ほかの操作が動かした＝やめる（元の拍へ戻っても続きは無い）")
    t.eq(r["big"], [-16, -2, 14], "16 拍: 次に描く絵は 2 拍手前から")
    t.ok(-2 <= r["phase"][0] < -1 and abs(r["phase"][1] - round(r["phase"][1])) < 1e-9, f"続けて 16 拍ずつ: 上限の内で、線の並びは続いている: {r['phase']}")
    t.eq(r["idle"], [0, 0, 0], "動かしていない時は 0")
