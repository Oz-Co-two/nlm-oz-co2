"""js/input/dir-keys.js（W/A/S/D の同時押し → ノーツの向き）。0↑ 1↓ 2← 3→ 4↖ 5↗ 6↙ 7↘。"""
import json


def _run(t, steps):
    """steps: [('p'|'r'|'t', キー, 時刻)] を順に → 返った向きの並び"""
    return t.ed.js("(async () => { const m = await import('/js/input/dir-keys.js'), d = new m.DirKeys();\n"
                   f"return {json.dumps(steps)}.map(([a,k,at])=>a==='p'?d.press(k):a==='r'?d.release(k,at):d.tick(at)); }})()")


def test_dir_keys(t):
    '''1 つ＝その向き・2 つ同時＝斜め・反対どうしは打ち消し。斜めから離す時は 0.3 秒の間は斜めのまま＝その間に全部離せば斜め・1 つを押し続ければその向き'''
    t.fresh()
    t.eq(_run(t, [("p", k, 0) for k in "U"] + [("r", "U", 10)] + [("p", "D", 20)] + [("r", "D", 30), ("p", "L", 40), ("r", "L", 50), ("p", "R", 60)]),
         [0, None, 1, None, 2, None, 3], "1 つずつ")
    t.eq([_run(t, [("p", a, 0), ("p", b, 5)])[1] for a, b in ("UL", "UR", "DL", "DR", "LU", "RD")], [4, 5, 6, 7, 4, 7], "2 つ同時")
    t.eq(_run(t, [("p", "U", 0), ("p", "L", 5), ("r", "U", 100), ("t", None, 200), ("r", "L", 300), ("t", None, 1000)]), [0, 4, None, None, None, None], "0.3 秒の間に全部離す＝斜めのまま")
    t.eq(_run(t, [("p", "U", 0), ("p", "L", 5), ("r", "U", 100), ("t", None, 399), ("t", None, 401)]), [0, 4, None, None, 2], "1 つを押し続ける＝その向き")
    t.eq(_run(t, [("p", "U", 0), ("p", "L", 5), ("r", "U", 100), ("p", "D", 200), ("t", None, 900)]), [0, 4, None, 6, None], "猶予の間に別のキー＝新しい斜め")
    t.eq(_run(t, [("p", "U", 0), ("p", "D", 5), ("r", "U", 10)]), [0, None, 1], "反対どうしは打ち消し・1 つ離せば残った方")
    t.eq(_run(t, [("r", "U", 0)]), [None], "押していないキーを離す")
    t.no_errors()
