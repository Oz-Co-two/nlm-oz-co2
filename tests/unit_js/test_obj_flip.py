"""js/input/obj-flip.js（選んだ物の左右反転・時間の反転・壁の端・ライトの色の反転の計算）。物は書き換えず、変える所だけを返す。"""
import json

HEAD = "const m = await import('/js/input/obj-flip.js');\n"


def _js(t, body):
    return t.ed.js("(async () => {" + HEAD + body + "})()")


def test_mirror_patch(t):
    '''左右反転: 位置・向き・色（ノーツ・チェーン・アークの巻き方向・角度の微調整）・壁は幅のぶん・ボムは位置だけ・色だけ（Shift+M）'''
    t.fresh()
    rows = [
        ("ノーツ ↖ 赤", dict(kind="note", beat=1, x=0, y=1, c=0, d=4, raw={"a": 15, "z": 1}), {"c": 1, "x": 3, "d": 5, "raw": {"a": -15, "z": 1}}),
        ("角度の無いノーツ", dict(kind="note", beat=1, x=1, y=1, c=1, d=8, raw=None), {"c": 0, "x": 2, "d": 8}),
        ("ボム", dict(kind="bomb", beat=1, x=0, y=1), {"x": 3}),
        ("幅 2 の壁", dict(kind="wall", beat=1, x=0, y=0, w=2, h=3, dur=1), {"x": 2}),
        ("アーク", dict(kind="arc", b=1, tb=2, x=0, y=0, tx=1, ty=2, c=0, d=2, tc=7, m=1), {"c": 1, "x": 3, "tx": 2, "d": 3, "tc": 6, "m": 2}),
        ("チェーン", dict(kind="chain", b=1, tb=2, x=1, y=0, tx=3, ty=2, c=1, d=1), {"c": 0, "x": 2, "tx": 0, "d": 1}),
    ]
    got = _js(t, f"return {json.dumps([r[1] for r in rows])}.map(o=>m.mirrorPatch(o))")
    for (label, _, want), g in zip(rows, got):
        t.eq(g, want, label)
    got = _js(t, f"return {json.dumps([r[1] for r in rows])}.map(o=>m.mirrorPatch(o,{{pos:false}}))")
    t.eq(got, [{"c": 1}, {"c": 0}, {}, {}, {"c": 1}, {"c": 0}], "色だけ")
    t.eq(_js(t, f"const o={json.dumps(rows[0][1])}, s=JSON.stringify(o); m.mirrorPatch(o); return JSON.stringify(o)===s"), True, "元の物は書き換えない")
    t.no_errors()


def test_time_flip(t):
    '''時間の反転: 範囲の中で前後を入れ替える。壁は終わりが始まりに・アークは頭と尾が入れ替わる（向き・曲がりも）・チェーンはまとまりのまま。2 回で元どおり'''
    t.fresh()
    objs = [dict(kind="note", beat=4, x=0, y=0, c=0, d=1), dict(kind="bomb", beat=5, x=1, y=0), dict(kind="wall", beat=6, x=0, y=0, w=1, h=1, dur=2),
            dict(kind="arc", b=4, tb=5.5, x=0, y=0, tx=3, ty=2, c=0, d=1, tc=0, mu=1.5, tmu=0.5, m=0), dict(kind="chain", b=4.5, tb=5, x=0, y=0, tx=1, ty=0, c=0, d=3)]
    r = _js(t, f"const a={json.dumps(objs)}, r=m.rangeOf(a); return {{r,p:a.map(o=>m.timeFlipPatch(o,r))}}")
    t.eq(r["r"], [4, 8], "範囲（壁の終わりまで）")
    t.eq(r["p"], [{"beat": 8}, {"beat": 7}, {"beat": 4}, {"b": 6.5, "tb": 8, "x": 3, "y": 2, "tx": 0, "ty": 0, "d": 0, "tc": 1, "mu": 0.5, "tmu": 1.5}, {"b": 7, "tb": 7.5}], "変わる所")
    t.eq(_js(t, f"const a={json.dumps(objs)}, r=m.rangeOf(a), f=o=>({{...o,...m.timeFlipPatch(o,r)}}); return a.map(o=>f(f(o)))"), objs, "2 回で元どおり")
    t.no_errors()


def test_wall_edges_and_light(t):
    '''壁の上端・下端を 1 段ずつ（盤の外へ出ない・1 段より薄くならない・全高の壁は変えない）／ライトの値の赤⇄青（消灯・白は変えない）'''
    t.fresh()
    W = lambda y, h: dict(kind="wall", y=y, h=h)
    rows = [(W(0, 1), "top", 1, {"h": 2}), (W(0, 3), "top", 1, None), (W(0, 1), "top", -1, None), (W(1, 2), "top", -1, {"h": 1}),
            (W(0, 2), "bottom", 1, {"y": 1, "h": 1}), (W(1, 1), "bottom", -1, {"y": 0, "h": 2}), (W(1, 1), "bottom", 1, None), (W(0, 1), "bottom", -1, None), (W(0, 5), "top", -1, None)]
    t.eq(_js(t, f"return {json.dumps([r[:3] for r in rows])}.map(([o,e,d])=>m.wallEdgePatch(o,e,d))"), [r[3] for r in rows], "壁")
    t.eq(_js(t, "return [0,1,4,5,8,9,12].map(m.lightFlipI)"), [None, 5, 8, 1, 4, None, None], "ライト")
    t.no_errors()
