"""同じ拍の同じマスの上書きと、レーン・ロック・単独編集・リンクの決まり（2026-12-17。上書きそのものは tests/e2e_edit/test_place_over.py）。
上書きの相手は見えていて触れる物だけ。上書きした物は前の物のレーン（クリップ）に残る。
素材 rich（Hard）: Notes 3（段0）の拍0〜16に1つのクリップ（拍4に赤←(0,1)・拍7にボム(3,0) ほか）。"""
from e2e_helpers import cell, counts, hover_3d, state, wait_until
from nle_helpers import clear_assets, clips, hover, lane_y, nle, open_nle, scr
from test_clip_link import _band, _by_id, _dup, _link_two, _notes, _seek
from test_edit_only import _copy_clip_to_notes2, _set
from test_media_assets import _drop, _save

PLACE = "window._dbgApp.place()"


def _frames(ed):
    ed.js("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(0))))")


def _at(ed, beat, x, y):
    """拍 beat・マス (x,y) のノーツとボム [(種類, 色, 向き, 段)]"""
    return sorted(ed.js(f"""(()=>{{const f=n=>Math.abs(n.beat-{beat})<1e-6&&n.x==={x}&&n.y==={y};
      return [...window._dbgApp.notes().notes.filter(f).map(n=>['note',n.c,n.d,n._tr||0]),
        ...window._dbgApp.objs().bombs.filter(f).map(n=>['bomb',null,null,n._tr||0])]}})()"""), key=lambda r: (r[0], r[3]))


def _brush(ed, *keys):
    """3Dの空き地でキーを押してブラシを変える（B＝90°・F＝色）"""
    hover_3d(ed)
    c = ed.js("(r=>({x:r.left+r.width*0.12,y:r.top+r.height*0.85}))(document.getElementById('cv').getBoundingClientRect())")
    ed.move(c["x"], c["y"]); ed.wait(0.05)
    for k in keys:
        ed.key(k)
    _frames(ed)


def _aim(ed, x, y):
    p = cell(ed, x, y)
    ed.move(p["x"], p["y"]); ed.wait(0.1)
    _frames(ed)
    return ed.js(PLACE), p


def _click(ed, x, y):
    """マスを押す。押す直前の予告を返す"""
    pl, p = _aim(ed, x, y)
    ed.click(p["x"], p["y"])
    _frames(ed)
    return pl


def test_place_over_keeps_lane(t):
    '''2つのレーンのクリップが重なる拍: 上書きしたノーツは元のレーンに残る（配置の行き先の決まり＝一番下のレーンへは移らない）。ボムへの入れ替えも同じ'''
    ed = open_nle(t, "rich")
    _set(ed, 1)
    _seek(ed, 4)
    _click(ed, 3, 0)   # Notes 2（段1）に拍4〜8のクリップができる
    wait_until(ed, "window._dbgApp.nle().clips.filter(c=>c.lk==='n').length===2", label="Notes 2 にクリップ")
    _set(ed, 1)   # 単独編集をオフ
    t.eq(_at(ed, 4, 0, 1), [["note", 0, 2, 0]], "前提: 拍4 (0,1) の赤←は Notes 3（段0）")
    _brush(ed, "b", "b")
    b = state(ed)["brush"]
    n0 = counts(ed)["notes"]
    t.eq(_click(ed, 0, 1)["act"], "over", "上書きの予告")
    t.eq(_at(ed, 4, 0, 1), [["note", b["c"], b["d"], 0]], "上書きしても Notes 3 のまま")
    _click(ed, 2, 2)   # 空きのマスは今までどおり一番下のレーンへ
    t.eq(_at(ed, 4, 2, 2), [["note", b["c"], b["d"], 1]], "空きに置く時は今までどおり（一番下＝段1）")
    ed.js("window._dbg.rt.setBrushType('bomb')")
    _click(ed, 0, 1)
    t.eq((_at(ed, 4, 0, 1), counts(ed)["notes"]), ([["bomb", None, None, 0]], n0), "ボムへ入れ替えても Notes 3")
    c = {c["track"]: c["n"] for c in clips(ed, "n")}
    t.eq((c[0]["notes"], c[0]["bombs"]), (6, 2), "Notes 3 のクリップの中身も入れ替わる（ノーツ7→6・ボム1→2）")
    t.no_errors()


def test_place_over_locked_and_hidden(t):
    '''ロック中のレーンの物は手で変えたブラシでも上書きせず、置く予告も出さない。ミュートで見えないレーンの物は相手にせず、見えているレーンへ置く'''
    ed = open_nle(t, "rich")
    _seek(ed, 4)
    _brush(ed, "b", "b")
    t.eq(_aim(ed, 0, 1)[0]["act"], "over", "前提: ロックしていなければ上書きの予告")
    hover(ed, 8, "n", 0); ed.key("l")
    wait_until(ed, "window._dbgApp.nle().lock.length===1", label="Notes 3 をロック")
    u0, before = state(ed)["undo"], ed.js("window._dbgApp.notes().notes")
    p = _click(ed, 0, 1)
    t.eq((p["act"], p["ghost"], p["hidden"]), ("block", None, None), "置く予告を出さない")
    t.eq((ed.js("window._dbgApp.notes().notes"), state(ed)["undo"], state(ed)["sel"]), (before, u0, 0), "押しても何も変わらない（選ばれない・履歴も増えない）")
    hover(ed, 8, "n", 0); ed.key("l")
    wait_until(ed, "window._dbgApp.nle().lock.length===0", label="ロックを外す")
    # 拍4から Notes 2 にもクリップを作ってから Notes 3 をミュート
    _set(ed, 1)
    _click(ed, 3, 0)
    _set(ed, 1)
    hover(ed, 8, "n", 0); ed.key("m")
    wait_until(ed, "window._dbgApp.nle().mute.length===1", label="Notes 3 をミュート")
    _brush(ed, "b")
    b = state(ed)["brush"]
    t.eq(_click(ed, 0, 1)["act"], "place", "見えない物の上は空きのマスと同じ")
    t.eq(_at(ed, 4, 0, 1), [["note", 0, 2, 0], ["note", b["c"], b["d"], 1]], "見えないレーンの物はそのまま（移らない）・見えている Notes 2 に置く")
    t.no_errors()


def test_place_over_edit_only(t):
    '''単独編集中: 重なったマスでは単独編集のレーンの物だけを上書きし、他のレーンの物はそのまま。他のレーンの物だけのマスは上書きせず帯'''
    ed = open_nle(t, "rich")
    _copy_clip_to_notes2(ed)
    _set(ed, 1)
    _seek(ed, 4)
    _brush(ed, "b", "b")
    b = state(ed)["brush"]
    n0 = counts(ed)["notes"]
    t.eq(_click(ed, 0, 1)["act"], "over", "上書きの予告")
    t.eq(_at(ed, 4, 0, 1), [["note", 0, 2, 0], ["note", b["c"], b["d"], 1]], "Notes 2 の物だけが変わる")
    # 他のレーンの物だけのマス: Notes 2 の物を消してから
    p = cell(ed, 0, 1)
    ed.click(p["x"], p["y"], button="right")
    wait_until(ed, f"window._dbgApp.state().counts.notes==={n0 - 1}", label="Notes 2 の物を右クリックで消す")
    _brush(ed, "b")
    p = _click(ed, 0, 1)
    t.eq((p["act"], p["ghost"]), ("block", None), "他のレーンの物だけのマスには置く予告を出さない")
    wait_until(ed, "document.getElementById('eoBand').classList.contains('on')", label="他のレーンの帯")
    t.eq(_at(ed, 4, 0, 1), [["note", 0, 2, 0]], "他のレーンの物は変わらない")
    t.no_errors()


def test_place_over_linked(t):
    '''リンクの親のノーツを上書きすると子も変わる（親のクリップから出ない）。子のノーツは手で変えたブラシでも上書きせず帯'''
    ed = open_nle(t, "rich")
    a = clips(ed, "n")[0]
    b = _dup(ed, a, 20)
    _link_two(ed, a, b)   # a が親・b（拍20〜36）が子
    _seek(ed, 4)
    _brush(ed, "b", "f")
    br = state(ed)["brush"]
    t.eq(_click(ed, 0, 1)["act"], "over", "親のノーツ: 上書きの予告")
    t.eq(_at(ed, 4, 0, 1), [["note", br["c"], br["d"], 0]], "親のノーツを上書き")
    wait_until(ed, f"(()=>{{const n=window._dbgApp.notes().notes.find(n=>n.beat===24&&n.x===0&&n.y===1); return !!n&&n.d==={br['d']}&&n.c==={br['c']};}})()", label="子のノーツもついてくる")
    t.eq(_notes(_by_id(ed, b["id"])), _notes(_by_id(ed, a["id"])), "子の中身＝親の中身")
    _seek(ed, 24)
    _brush(ed, "b")
    before = ed.js("window._dbgApp.notes().notes")
    p = _click(ed, 0, 1)
    t.eq((p["act"], p["ghost"]), ("block", None), "子のノーツ: 置く予告を出さない")
    wait_until(ed, "!!(window._dbgApp.links().band||{}).kind", label="子を触った帯")
    t.eq((_band(ed)["kind"], ed.js("window._dbgApp.notes().notes")), ("kid", before), "帯だけ・何も変わらない")
    t.no_errors()


def test_place_over_dropped_asset_and_reopen(t):
    '''アセットから置いたクリップのノーツも、手で変えたブラシで上書きできる（アセットと元のクリップは変わらない）。上書きの予告が出ている時に別の中身を開いても、
    予告で隠していた物が見えないまま残らない'''
    ed = t.ed
    clear_assets(ed)
    ed = open_nle(t, "rich")
    src = clips(ed, "n")[0]
    _save(ed, src)
    a = _drop(ed, src["label"], 16)
    t.eq((a["beat"], a["len"]), (16, src["len"]), "置いたクリップ")
    _seek(ed, 20)
    t.eq(_at(ed, 20, 0, 1), [["note", 0, 2, a["track"]]], "元の拍4の赤←が拍20にある")
    _brush(ed, "f")
    b = state(ed)["brush"]
    pl = _click(ed, 0, 1)
    t.eq((pl["act"], pl["hidden"]), ("over", {"kind": "note", "beat": 20, "x": 0, "y": 1}), "上書きの予告")
    t.eq(_at(ed, 20, 0, 1), [["note", b["c"], b["d"], a["track"]]], "上書き（置いたクリップのまま）")
    t.eq(_at(ed, 4, 0, 1), [["note", 0, 2, src["track"]]], "元のクリップは変わらない")
    g = scr(ed, 16)
    for _ in range(4):
        ed.wheel(g["left"] + g["gut"] + 2, lane_y(ed, "n", 0), 100, ctrl=True)   # 拍 36 まで見えるまで縮小する
    c = _drop(ed, src["label"], 32)
    _seek(ed, 36)
    t.eq(_at(ed, 36, 0, 1), [["note", 0, 2, c["track"]]], "もう一度置くと元の中身（アセットは変わらない）")
    _brush(ed, "d")
    pl, _ = _aim(ed, 0, 1)
    t.eq(pl["act"], "over", "もう一度、上書きの予告を出す")
    ed.js("(async()=>{ const rt=window._dbg.rt; await rt.applyProject(JSON.parse(rt.buildProjectText())); return true; })()")
    _frames(ed)
    ed.js("document.getElementById('cv').dispatchEvent(new PointerEvent('pointerleave'))")
    hover_3d(ed)
    _brush(ed)
    t.eq(ed.js(f"(p=>[p.hidden,p.shown])({PLACE})"), [None, 0], "開き直した後、描かれていない物は無い")
    t.no_errors()
