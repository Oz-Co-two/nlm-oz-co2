"""js/notes/place-over.js（置く拍にもうある物のクリックを、上書きにするか選択にするかの決まり）。
向き（cutDirection）: 0↑ 1↓ 2← 3→ 4↖ 5↗ 6↙ 7↘ 8ドット。色: 0赤 1青。"""
import json

HEAD = "const m = await import('/js/notes/place-over.js');\n"


def _js(t, body):
    return t.ed.js("(async () => {" + HEAD + body + "})()")


def _decide(t, rows):
    """rows: [(物, ブラシ, 控え, 置く拍, always)]。物・ブラシは (種類, 色, 向き) の短い形・物は拍つき (種類, 色, 向き, 拍)"""
    obj = lambda o: None if o is None else dict(kind=o[0], beat=o[3], **({} if o[0] != 'note' else {'c': o[1], 'd': o[2]}))
    br = lambda b: dict(type=b[0], c=b[1], d=b[2])
    data = [dict(o=obj(o), brush=br(b), base=br(a), beat=beat, always=al) for o, b, a, beat, al in rows]
    return _js(t, f"return {json.dumps(data)}.map(r=>m.placeDecide(r.o,r));")


def test_place_decide_hand(t):
    '''手で変えたブラシ（色・向き・種類のどれか）で、置く拍の違う中身の物＝上書き。変えていない・中身が同じ・拍が違う・壁のブラシ＝選択'''
    t.fresh()
    N, B = 'note', 'bomb'
    red = (N, 0, 1, 4)
    rows = [
        ('変えていない（違う色の物でも）', ((N, 1, 5, 4), (N, 0, 1), (N, 0, 1), 4, False), 'select'),
        ('向きを変えた', (red, (N, 0, 5), (N, 0, 1), 4, False), 'over'),
        ('色を変えた', (red, (N, 1, 1), (N, 0, 1), 4, False), 'over'),
        ('種類をボムに変えた', (red, (B, 0, 1), (N, 0, 1), 4, False), 'over'),
        ('ボムの上にノーツ（種類を変えた）', ((B, None, None, 4), (N, 0, 1), (B, 0, 1), 4, False), 'over'),
        ('向きを変えて、ボムの上', ((B, None, None, 4), (N, 0, 5), (N, 0, 1), 4, False), 'over'),
        ('変えたが中身が同じ', ((N, 0, 5, 4), (N, 0, 5), (N, 0, 1), 4, False), 'select'),
        ('ボム同士（色・向きは見ない）', ((B, None, None, 4), (B, 1, 5), (N, 0, 1), 4, False), 'select'),
        ('向きを変えて、違う色で同じ向きの物', ((N, 1, 5, 4), (N, 0, 5), (N, 0, 1), 4, False), 'over'),
        ('拍が違う', ((N, 0, 1, 4.5), (N, 0, 5), (N, 0, 1), 4, False), 'select'),
        ('拍の最後の桁だけの違い', ((N, 0, 1, 4 + 1e-9), (N, 0, 5), (N, 0, 1), 4, False), 'over'),
        ('壁のブラシ', (red, ('wall', 0, 5), (N, 0, 1), 4, False), 'select'),
        ('物が無い', (None, (N, 0, 5), (N, 0, 1), 4, False), 'select'),
    ]
    got = _decide(t, [r for _, r, _ in rows])
    for (label, _, want), g in zip(rows, got):
        t.eq(g, want, label)
    t.no_errors()


def test_place_decide_auto_direction(t):
    '''違うのが向きだけで、その向きを手で決めていない時（F で色を戻しただけ・自動の反転）は選択。色も違えば上書き'''
    N = 'note'
    rows = [
        # 控え＝青の↓（青を置いた後）。F で赤へ戻す＝向きは自動（控えの向きも同じ）
        ('F で戻した赤で、向きだけ違う赤', ((N, 0, 5, 4), (N, 0, 1), (N, 1, 1), 4, False), 'select'),
        ('F で戻した赤で、青', ((N, 1, 1, 4), (N, 0, 1), (N, 1, 1), 4, False), 'over'),
        ('F で戻して向きも手で決めた赤で、向きだけ違う赤', ((N, 0, 5, 4), (N, 0, 2), (N, 1, 1), 4, False), 'over'),
    ]
    for (label, _, want), g in zip(rows, _decide(t, [r for _, r, _ in rows])):
        t.eq(g, want, label)
    t.no_errors()


def test_place_decide_always(t):
    '''always＝いつも上書き（手で変えていなくても）。拍が違う物・壁とアークは選択のまま（後で足すモード用の切り替え）'''
    N, B = 'note', 'bomb'
    rows = [
        ('変えていない', ((N, 1, 5, 4), (N, 0, 1), (N, 0, 1), 4, True), 'over'),
        ('ボム', ((B, None, None, 4), (N, 0, 1), (N, 0, 1), 4, True), 'over'),
        ('拍が違う', ((N, 1, 5, 5), (N, 0, 1), (N, 0, 1), 4, True), 'select'),
        ('壁', (('wall', None, None, 4), (N, 0, 1), (N, 0, 1), 4, True), 'select'),
        ('壁のブラシ', ((N, 1, 5, 4), ('wall', 0, 1), (N, 0, 1), 4, True), 'select'),
    ]
    for (label, _, want), g in zip(rows, _decide(t, [r for _, r, _ in rows])):
        t.eq(g, want, label)
    t.no_errors()


def test_brush_diff_and_hand(t):
    '''brushDiff＝物とブラシの違い（種類が違えば色・向きは見ない）・brushHand＝控えと違う所'''
    r = _js(t, """const N={type:'note',c:0,d:1}, B={type:'bomb',c:0,d:1};
return {same:m.brushDiff({kind:'note',c:0,d:1},N), cd:m.brushDiff({kind:'note',c:1,d:2},N), type:m.brushDiff({kind:'bomb'},N), bomb:m.brushDiff({kind:'bomb'},B),
  h0:m.brushHand(N,{...N}), h1:m.brushHand(N,{type:'bomb',c:0,d:2})};""")
    t.eq(r['same'], {'type': False, 'c': False, 'd': False, 'any': False}, '同じ')
    t.eq(r['cd'], {'type': False, 'c': True, 'd': True, 'any': True}, '色と向き')
    t.eq(r['type'], {'type': True, 'c': False, 'd': False, 'any': True}, '種類')
    t.eq(r['bomb'], {'type': False, 'c': False, 'd': False, 'any': False}, 'ボム同士')
    t.eq(r['h0']['any'], False, '手で変えていない')
    t.eq(r['h1'], {'type': True, 'c': False, 'd': True, 'any': True}, '種類と向きを手で変えた')
    t.no_errors()
