"""スクロールの滑り（2026-12-21・環境設定 bsnm_slide・stepTo／viewSlide）: ホイール・←→ で時間を動かすと、再生位置・置く拍はすぐ新しい拍になり、3D の絵だけが前の位置から
0.13 秒で滑る。計算は js/three/view-slide.js（tests/unit_js/test_view_slide.py）・環境設定の行は tests/e2e_misc/test_view_prefs.py・NLE の上の大きい移動は
tests/e2e_nle/test_wheel_step.py。テストの既定ではオフなので slide_on で入れ、ページの時計を止めて（stop_clock・go_clock）狙った時刻の絵を確かめる。
素材 basic: 拍 1〜3 にノーツ（拍 1＝赤 (1,0)・拍 2＝青 (2,0)）。"""
import json

from cm_helpers import cell_xy, m_click, m_down, m_move, m_up, m_wheel, open_cm, press
from e2e_helpers import counts, go_clock, notes_at, slide_on, state, stop_clock, wait_until
from edit_helpers import (canvas_rect, click_obj, drag_box, find_obj, frames, hover_off_grid, light_at, mv, objs, objs_on_screen, off_grid, open_ed, pie_pick, to_edit_cam,
                          to_light_mode, undo)

CUR = "window._dbgApp.state().cur"
SL = "window._dbgApp.slide()"


def _seek(ed, beat):
    """滑らない移動（seekEase）でその拍へ"""
    ed.js(f"window._dbg.rt.seekEase({beat},0)")
    for _ in range(12):
        if ed.js("window.__T!=null"):
            go_clock(ed, 40)
        if ed.js(f"{CUR}==={beat}&&!window._dbgApp.cam().anim"):
            break
        ed.wait(0.05)
    assert ed.js(CUR) == beat
    frames(ed)


def _pic(ed):
    """3D の絵（物・線の画面の位置と、カメラ・枠・帯の場所）。カメラは毎フレーム作り直すので小数 6 桁まで"""
    return ed.js("""(()=>{ const A=window._dbgApp, r=v=>JSON.parse(JSON.stringify(v,(k,x)=>typeof x==='number'?Math.round(x*1e6)/1e6+0:x)), {left,bakes,on,...s}=A.slide(), {anim,...c}=A.cam();
      return r({objs:A.objScreen(),lines:A.beatLines(),floor:A.floorLines(),cam:c,slide:s,marks:A.onsetSnap().floor}); })()""")


def _wheel(ed, xy, d):
    """1 目盛り回す（d>0＝奥へ＝進む）。時計は止まったまま＝動かした直後の絵"""
    ed.wheel(xy[0], xy[1], -100 * d)
    frames(ed)
    return ed.js(SL)


def _start(t, fx="basic", beat=6, on=True):
    ed = open_ed(t, fx)
    p = hover_off_grid(ed)
    _seek(ed, beat)
    slide_on(ed, on)
    stop_clock(ed)
    return ed, (p["x"], p["y"])


def test_slide_wheel_and_keys(t):
    '''ホイール・Shift＋ホイール・←→: 再生位置はすぐ新しい拍・絵は前の位置から動き始めて 0.13 秒で着く。進む＝物が手前へ・戻る＝奥へ。赤い枠・置く枠・カメラは画面の同じ所。
    着いた後の絵は、滑りなしで動かした絵とまったく同じ'''
    ed, xy = _start(t, "rich")
    ref = {}
    slide_on(ed, False)
    for b in (6, 6.5):
        _seek(ed, b)
        ref[b] = _pic(ed)
    _seek(ed, 6)
    slide_on(ed)

    def note(b):   # 拍 8 の物の画面の高さ（手前へ来るほど下＝大きい）
        return next(o["sy"] for o in objs_on_screen(ed) if o["beat"] == 8)
    act = {"ホイール": lambda d: _wheel(ed, xy, d), "Shift＋ホイール": lambda d: (ed.wheel(*xy, -100 * d, shift=True), frames(ed)),
           "←→": lambda d: (ed.key("ArrowRight" if d > 0 else "ArrowLeft"), frames(ed))}
    for name, go in act.items():
        for d, a, b in ((1, 6, 6.5), (-1, 6.5, 6)):
            y0 = note(a)
            go(d)
            s = ed.js(SL)
            t.eq((ed.js(CUR), s["left"], s["world"], s["head"], s["grid"]), (b, a - b, a, 0, 0), f"{name}・{d:+d}: 直後＝再生位置は新しい拍・絵は前の位置・枠は同じ所")
            t.eq((_pic(ed)["objs"], note(b)), (ref[a]["objs"], y0), f"{name}・{d:+d}: 物の見えている所も前のまま")
            t.eq(_pic(ed)["cam"], ref[a]["cam"], "カメラは動かさない")
            ys, ls = [y0], []
            for _ in range(6):
                s = go_clock(ed, 20)
                ls.append(abs(s["left"]))
                ys.append(note(b))
                t.eq((s["head"], s["grid"]), (0, 0), "途中も枠は同じ所")
            t.ok(all(x > y for x, y in zip([0.5] + ls, ls)) and ls[0] < 0.35, f"{name}・{d:+d}: だんだん近づく: {ls}")
            t.ok(all((y - x) * d > 0 for x, y in zip(ys, ys[1:])), f"{name}・{d:+d}: 進む＝手前（下）へ・戻る＝奥（上）へ: {ys}")
            go_clock(ed, 15)
            t.eq(_pic(ed), ref[b], f"{name}・{d:+d}: 着いた後は、滑りなしと同じ絵")
    t.eq((state(ed)["undo"], ed.js("window._dbgApp.dirty().same")), (0, True), "履歴は積まない・未保存にもならない")
    t.no_errors()


def test_slide_real_time(t):
    '''時計を止めずに（本物の時間で）: 0.25 秒後には着いている。途中で描くのは前の位置と新しい位置の間だけ'''
    ed = open_ed(t)
    p = hover_off_grid(ed)
    _seek(ed, 6)
    slide_on(ed)
    ed.js("""(()=>{ const log=window.__sl=[]; const f=()=>{ log.push([performance.now(),window._dbgApp.state().cur,window._dbgApp.slide().left]); requestAnimationFrame(f); }; requestAnimationFrame(f); })()""")
    ed.wheel(p["x"], p["y"], -100)
    ed.wait(0.35)
    log = [x for x in ed.js("window.__sl") if x[1] == 6.5]
    t0 = log[0][0]
    t.ok(log[0][2] < -0.1 and all(-0.5 <= x[2] <= 0 for x in log), f"新しい拍になった最初の絵は、まだ手前: {log[:3]}")
    t.ok(all(x[2] == 0 for x in log if x[0] - t0 > 170), "動かしてから 0.17 秒より後は、着いている")
    t.no_errors()


def test_slide_continuous(t):
    '''続けて回すと、途中の所から続けて流れる（止まって始め直さない）。逆に回すと、その場から逆へ。滑りの間に ←→ を混ぜても同じ'''
    ed, xy = _start(t)
    world = [6]
    for i in range(6):
        left = ed.js(SL)["left"]
        s = _wheel(ed, xy, 1)
        t.ok(abs(s["left"] - (left - 0.5)) < 1e-9, f"{i + 1} 回目: 絵はその場から（{left} → {s['left']}）")
        for _ in range(2):
            s = go_clock(ed, 20)
            world.append(s["world"])
    d = [b - a for a, b in zip(world, world[1:])]
    t.ok(all(x > 0.05 for x in d), f"40ms ごとに回す間、絵は止まらずに進み続ける: {d}")
    t.eq(ed.js(CUR), 9, "再生位置は 6 回ぶん先")
    w = ed.js(SL)["world"]
    ed.key("ArrowLeft")
    frames(ed)
    t.ok(abs(ed.js(SL)["world"] - w) < 1e-9, "逆へ: その場から")
    _wheel(ed, xy, -1)
    back = [w] + [go_clock(ed, 20)["world"] for _ in range(6)]
    t.ok(all(a > b for a, b in zip(back, back[1:])) and back[-1] < 8.1, f"逆へ流れる: {back}")
    go_clock(ed, 20)
    t.eq((ed.js(SL)["left"], ed.js(CUR)), (0, 8), "着く")
    _seek(ed, 0)
    _wheel(ed, xy, -1)
    t.eq((ed.js(SL)["left"], ed.js(CUR)), (0, 0), "曲の頭で戻しても、動かない物は滑らない")
    t.no_errors()


def test_slide_range_and_band(t):
    '''滑っている間も、描く範囲は絵のヘッドの ±24 拍（前後の端が欠けない）。スペクトログラムの帯は絵のヘッドから先 20 拍まで足りていて、描き直しは 1 回の移動で 1 回だけ'''
    ed, xy = _start(t, "basic", 28)
    for step, d in ((0.5, 1), (0.5, -1), (1, 1), (1, -1), (1, -1), (1, -1)):
        ed.js(f"window._dbg.rt.setSnap({step})")
        b0, c0 = ed.js(SL)["bakes"], ed.js(CUR)
        _wheel(ed, xy, d)
        seen = [(ed.js(SL), ed.js("window._dbgApp.beatLines().beats.map(b=>b.beat)"))]
        for _ in range(7):
            s = go_clock(ed, 20)
            seen.append((s, ed.js("window._dbgApp.beatLines().beats.map(b=>b.beat)")))
        for s, bs in seen:
            t.ok(bs[0] - (s["world"] - 24) < 1 and s["world"] + 24 - bs[-1] < 1 and len(bs) >= 48, f"拍の線は ±24 拍: {s['world']} の時 {bs[0]}〜{bs[-1]}")
            t.ok(-0.13 <= s["band"] - s["world"] <= 2.13, f"帯の中心は絵のヘッド〜その先 2 拍: {s}")
        t.eq((seen[-1][0]["bakes"] - b0, seen[-1][0]["left"], seen[-1][0]["band"]), (1, 0, c0 + step * d), "帯の描き直しは 1 回・着いた後の中心は再生位置")
    t.no_errors()


def test_slide_place_while_sliding(t):
    '''滑っている途中の左クリック: 空きのマス＝新しい拍に置く。マウスを動かさずに「置く→ホイール→置く」と続けても、枠の近くにまだ見えている前の拍のノーツを選ばない（進む・戻る）。
    右クリックも前の拍の物を消さない'''
    ed, _ = _start(t)
    c = ed.js("window._dbgApp.cellScreen(1,1)")
    x, y = c["x"], c["y"]
    mv(ed, x, y)
    n0 = counts(ed)["notes"]
    ed.click(x, y)
    frames(ed)
    for ms, d, b in ((0, 1, 6.5), (15, 1, 7), (40, 1, 7.5), (90, 1, 8), (0, -1, 7.5), (0, -1, 7), (0, 1, 7.5), (0, 1, 8), (0, 1, 8.5)):
        _wheel(ed, (x, y), d)
        s = go_clock(ed, ms)
        t.ok(s["left"] != 0, "滑っている途中")
        had = len(notes_at(ed, b))
        p = ed.js("window._dbgApp.place()")
        t.eq((p["beat"], p["act"], p["obj"] and p["obj"]["beat"]), (b, "select", b) if had else (b, "place", None), f"拍 {b}（{ms}ms）の予告: 置く拍の物だけが相手")
        ed.click(x, y)
        frames(ed)
        t.eq((len(notes_at(ed, b)), ed.js("window._dbgApp.objScreen().filter(o=>o.sel).map(o=>o.beat)")), (1, [b] if had else []), f"拍 {b} に 1 つ")
    t.eq(counts(ed)["notes"] - n0, 6, "6〜8.5 拍に 6 つ")
    go_clock(ed, 200)
    _wheel(ed, (x, y), 1)
    n = counts(ed)["notes"]
    ed.click(x, y, button="right")
    frames(ed)
    t.eq(counts(ed)["notes"], n, "右クリック: 通り過ぎていく前の拍のノーツは消さない")
    t.no_errors()


def test_place_right_after_wheel(t):
    '''ホイールとクリックが同じフレームの内に届いても（描画が重い時）、新しい拍に置く。滑りの入/切どちらでも'''
    for on in (True, False):
        ed, _ = _start(t, "basic", 6, on)
        c = ed.js("window._dbgApp.cellScreen(1,1)")
        mv(ed, c["x"], c["y"])
        ed.js("""(p=>{ const cv=document.getElementById('cv'), o={clientX:p.x,clientY:p.y,bubbles:true,cancelable:true};
          cv.dispatchEvent(new WheelEvent('wheel',{...o,deltaY:-100})); cv.dispatchEvent(new PointerEvent('pointerdown',{...o,button:0,buttons:1,pointerId:1}));
          dispatchEvent(new PointerEvent('pointerup',{...o,button:0,pointerId:1})); return 1; })(%s)""" % json.dumps(c))
        frames(ed)
        t.eq((ed.js(CUR), len(notes_at(ed, 6)), len(notes_at(ed, 6.5))), (6.5, 0, 1), f"新しい拍へ（滑り {on}）")
        t.no_errors()


def _over_cell(ed, beat, d, cell, note):
    """d（±1 目盛り）動かして、枠へ来る途中のノーツ note が空きのマス cell の真ん中に重なって見える時刻まで進める → マスの画面の位置"""
    c = ed.js(f"window._dbgApp.cellScreen({cell[0]},{cell[1]})")
    xy = (c["x"], c["y"])
    mv(ed, *xy)
    _wheel(ed, xy, d)
    for _ in range(12):
        u = ed.js(f"window._dbgApp.under({xy[0]},{xy[1]})")
        if u and u["beat"] == beat and (u["x"], u["y"]) == note:
            return xy
        go_clock(ed, 5)
    raise AssertionError(f"前提: 拍 {beat} の {note} が、マス {cell} に重なって見える時がある（{ed.js(SL)}）")


def test_slide_cell_behind_moving_note(t):
    '''枠へ来る途中のノーツが、別の空きのマスの真ん中に重なって見えている時に、そのマスの真ん中を押す＝そのマスに置く（ノーツを選ばない・ChroMapper モードでも置き換えない）'''
    ed, _ = _start(t, "basic", 1)
    ed.js("window._dbg.rt.setSnap(1)")
    xy = _over_cell(ed, 2, 1, (3, 1), (2, 0))   # 拍 2＝青 (2,0)
    ed.click(*xy)
    frames(ed)
    t.eq((sorted((n["x"], n["y"], n["c"]) for n in notes_at(ed, 2)), state(ed)["sel"]), ([(2, 0, 1), (3, 1, 0)], 0), "空きのマスに置く")
    t.no_errors()
    ed = open_cm(t)
    slide_on(ed)
    hover_off_grid(ed)
    _seek(ed, 1)
    stop_clock(ed)
    xy = _over_cell(ed, 2, 1, (3, 1), (2, 0))
    press(ed, "W")
    m_click(ed, *xy)
    t.eq(sorted((n["x"], n["y"], n["c"], n["d"]) for n in notes_at(ed, 2)), [(2, 0, 1, 1), (3, 1, 0, 0)], "ChroMapper モード: 指しているマスに置く（来る途中のノーツは書き換えない）")
    t.no_errors()


def test_slide_click_visible_note(t):
    '''滑っている途中に、見えているノーツ（奥の拍）を押す＝それを選ぶ（描いた所と当たり判定が同じ）。着いた後の所を押しても選ばない。その場で右クリックすれば消える'''
    ed, _ = _start(t, "basic", 0)
    p = off_grid(ed)
    _wheel(ed, (p["x"], p["y"]), 1)
    ends = {o["beat"]: o for o in objs_on_screen(ed) if o["beat"] in (1, 2)}
    s = go_clock(ed, 20)
    o = find_obj(ed, "note", beat=2)
    t.ok(s["left"] < -0.2 and abs(o["sy"] - ends[2]["sy"]) > 3, f"途中: {s}")
    t.eq(ed.js(f"window._dbgApp.under({o['sx']},{o['sy']})"), {"kind": "note", "beat": 2, "x": 2, "y": 0}, "見えている所に当たる")
    ed.click(o["sx"], o["sy"])
    frames(ed)
    t.eq((ed.js("window._dbgApp.objScreen().filter(o=>o.sel).map(o=>o.beat)"), counts(ed)["notes"]), ([2], 8), "押したノーツを選ぶ（置かない）")
    g = ed.js("window._dbgApp.gizmoScreen()")
    o = find_obj(ed, "note", beat=2)
    t.ok(g["visible"] and abs(g["center"]["x"] - o["sx"]) < 1 and abs(g["center"]["y"] - o["sy"]) < 1, f"移動の矢印も、見えているノーツの所: {g['center']} / {o['sx']},{o['sy']}")
    r = ed.js("new Promise(r=>{ window.__T+=20; requestAnimationFrame(()=>r({g:window._dbgApp.gizmoScreen().center,o:window._dbgApp.objScreen().find(o=>o.sel)})); })")   # ちょうど 1 フレーム
    t.ok(abs(r["g"]["x"] - r["o"]["sx"]) < 1 and abs(r["g"]["y"] - r["o"]["sy"]) < 1, f"動いている 1 フレームごとに、矢印は遅れずに付いてくる: {r}")
    o = find_obj(ed, "note", beat=2)
    ed.click(o["sx"], o["sy"], button="right")
    frames(ed)
    t.eq((counts(ed)["notes"], notes_at(ed, 2)), (7, []), "右クリックで消える")
    t.no_errors()


def test_slide_gizmo_does_not_steal_click(t):
    '''選んだノーツの移動の矢印の上でホイールを回し、すぐ押す＝新しい拍のマスに置く（通り過ぎていく矢印をつかまない）'''
    ed, _ = _start(t)
    c = ed.js("window._dbgApp.cellScreen(1,1)")
    mv(ed, c["x"], c["y"])
    ed.click(c["x"], c["y"])
    frames(ed)
    ed.click(c["x"], c["y"])   # 置いた物をもう一度押す＝選ぶ（矢印が出る）
    frames(ed)
    up = [h for h in ed.js("window._dbgApp.gizmoScreen()")["handles"] if h["axis"] == "y" and h["sign"] > 0]
    t.ok(up and up[0]["onScreen"], "前提: 上向きの矢印が出ている")
    x, y = up[0]["x"], up[0]["y"]
    mv(ed, x, y)
    n = counts(ed)["notes"]
    _wheel(ed, (x, y), 1)
    ed.click(x, y)
    frames(ed)
    t.eq((counts(ed)["notes"] - n, len(notes_at(ed, 6.5)), len(notes_at(ed, 6))), (1, 1, 1), "矢印をつかまずに、新しい拍へ置く")
    t.eq(notes_at(ed, 6)[0]["y"], 1, "選んでいたノーツは動かない")
    t.no_errors()


def test_slide_not_for_other_moves(t):
    '''ほかの移動は今のまま: 先頭へ・4 拍・数字の目盛りのクリック・Undo・難易度の切り替えでは滑らない。滑っている途中にほかの移動をしたら、滑りはそこで終わる'''
    ed, xy = _start(t, "rich")

    def still(name):
        for ms in (0, 20, 40):
            s = go_clock(ed, ms)
            t.eq((s["left"], s["world"]), (0, ed.js(CUR)), f"{name}（{ms}ms）: 絵は再生位置と同じ")
    r = ed.js("window._dbgApp.nleScreen(20)")
    moves = {"先頭へ": lambda: ed.key("ArrowLeft", ctrl=True), "4 拍": lambda: ed.key("ArrowRight", ctrl=True, shift=True),
             "数字の目盛り": lambda: ed.click(r["x"], r["ruler"] + 8), "難易度の切り替え": lambda: ed.key("4"), "Undo": lambda: undo(ed)}
    for name, go in moves.items():
        go_clock(ed, 400)
        go()
        still(name)
        go_clock(ed, 400)
        mv(ed, *xy)
    _seek(ed, 6)
    mv(ed, *xy)
    _wheel(ed, xy, 1)
    go_clock(ed, 20)
    ed.key("ArrowRight", ctrl=True, shift=True)
    still("滑っている途中の 4 拍")
    go_clock(ed, 400)
    t.eq((ed.js(CUR), ed.js(SL)["left"]), (10.5, 0), "新しい拍から 4 拍先へ")
    t.no_errors()


def test_slide_playing(t):
    '''再生中のホイールは滑らせない（曲の位置と赤い枠がずれない）・再生は続く。滑っている途中に再生を始めたら、絵はすぐ再生位置に合う'''
    ed = open_ed(t)
    p = hover_off_grid(ed)
    slide_on(ed)
    ed.key(" ")
    wait_until(ed, "window._dbgApp.state().playing&&window._dbgApp.state().cur>0.2", label="再生")
    for d in (-100, 100, -100):
        ed.wheel(p["x"], p["y"], d)
        s = ed.js("({p:window._dbgApp.state().playing,...window._dbgApp.slide()})")
        t.eq((s["p"], s["left"], s["head"]), (True, 0, 0), "再生は続き、滑らない")
    ed.key(" ")
    wait_until(ed, "!window._dbgApp.state().playing", label="停止")
    _seek(ed, 6)
    ed.wheel(p["x"], p["y"], -100)
    ed.key(" ")
    frames(ed)
    t.eq((state(ed)["playing"], ed.js(SL)["left"]), (True, 0), "滑っている途中の再生＝すぐ合う")
    ed.key(" ")
    t.no_errors()


def test_slide_replay_link(t):
    '''REPLAY とつないでいる間は滑らせない（時計はリプレイの側）'''
    ed, xy = _start(t)
    ed.js("window._dbg.rt.rpSetLink({play(){},pause(){},seek(){},state:()=>({t:null,playing:false,hold:true})})")
    s = _wheel(ed, xy, 1)
    t.eq((ed.js(CUR), s["left"]), (6.5, 0), "つないでいる間")
    ed.js("window._dbg.rt.rpSetLink(null)")
    t.eq(_wheel(ed, xy, 1)["left"], -0.5, "外した後は滑る")
    t.no_errors()


def test_slide_edit_camera(t):
    '''カメラ固定モード: 世界は止まったまま、赤い枠の方が前の位置から滑る。押す所・範囲選択は今までどおり。Q で切り替えても絵のずれは残らない'''
    ed = open_ed(t)
    _seek(ed, 6)
    to_edit_cam(ed)
    slide_on(ed)
    p = hover_off_grid(ed)
    frames(ed)
    stop_clock(ed)
    base, h0 = _pic(ed), ed.js(SL)["head"]
    _wheel(ed, (p["x"], p["y"]), 1)
    heads = []
    for ms in (0, 20, 20, 20, 20, 20, 20, 20):
        s = go_clock(ed, ms)
        heads.append(s["head"] - h0)
        now = _pic(ed)
        t.eq((s["world"], now["cam"], [(o["beat"], o["sx"], o["sy"]) for o in now["objs"]]), (base["slide"]["world"], base["cam"], [(o["beat"], o["sx"], o["sy"]) for o in base["objs"]]), "世界もカメラも動かない")
    t.ok(abs(heads[0]) < 1e-9 and abs(heads[-1] - 0.5) < 1e-9 and all(a < b for a, b in zip(heads, heads[1:-1])), f"枠が前の位置から新しい位置へ: {heads}")
    _wheel(ed, (p["x"], p["y"]), -1)
    go_clock(ed, 20)
    o = find_obj(ed, "note", beat=2)
    t.eq(ed.js(f"window._dbgApp.under({o['sx']},{o['sy']}).beat"), 2, "滑っている途中も、見えている物に当たる")
    ed.key("q")
    go_clock(ed, 200)
    t.eq((state(ed)["camMode"], ed.js(SL)["left"], ed.js(SL)["head"]), ("place", 0, 0), "配置モードへ")
    t.no_errors()


def test_slide_lighting(t):
    '''LIGHTING（配置モード）: 絵が滑り、赤いパネルと置く予告は同じ所。滑っている途中のクリックは新しい拍へ置く（通り過ぎていく前の拍のライトを選ばない）。
    見えている奥のライトを押すとそれを選ぶ'''
    ed = open_ed(t)
    _seek(ed, 6)
    to_light_mode(ed)
    slide_on(ed)
    stop_clock(ed)
    li = 3
    p = ed.js(f"window._dbgApp.lightLaneScreen({li},6)")
    x, y = p["x"], p["y"]
    mv(ed, x, y)
    ed.click(x, y)
    frames(ed)
    t.ok(light_at(ed, li, 6), "拍 6 に置く")
    for ms, d, b in ((0, 1, 6.5), (20, 1, 7), (0, 1, 7.5), (0, -1, 7), (0, 1, 7.5), (30, 1, 8)):
        _wheel(ed, (x, y), d)
        s = go_clock(ed, ms)
        t.ok(s["left"] != 0 and s["head"] == 0, f"滑っている途中・パネルは同じ所: {s}")
        had = light_at(ed, li, b)
        ed.click(x, y)
        frames(ed)
        t.ok(light_at(ed, li, b), f"拍 {b} のライト")
        if had:
            t.eq(ed.js("window._dbgApp.selObjs().lights"), 1, "もうあれば、その拍の物を選ぶ")
    t.eq(sorted(e["beat"] for e in ed.js("window._dbgApp.lights().events")), [6, 6.5, 7, 7.5, 8], "1 つずつ")
    go_clock(ed, 200)
    # 前の拍のライトの上に浮いている数字の所: ホイールの後にすぐ押しても、離れていく数字に止められずに置ける
    _seek(ed, 6)
    nm = ed.js("""(()=>{ const c=window._dbg.rt.chipPool.find(c=>c.visible&&c.userData.ev.beat===6&&c.userData.num.visible); if(!c) return null;
      const v=c.userData.num.getWorldPosition(c.position.clone()).project(window._cam), r=document.getElementById('cv').getBoundingClientRect(); return {x:r.left+(v.x+1)/2*r.width,y:r.top+(1-v.y)/2*r.height}; })()""")
    t.ok(nm, "前提: 拍 6 のライトに数字が出ている")
    mv(ed, nm["x"], nm["y"])
    ed.click(nm["x"], nm["y"])
    frames(ed)
    t.eq((ed.js("window._dbgApp.selObjs().lights"), len(ed.js("window._dbgApp.lights().events"))), (1, 5), "前提: 止まっている時は、数字だけの上を押しても何も起きない（前の選択のまま）")
    _wheel(ed, (nm["x"], nm["y"]), -1)
    ed.click(nm["x"], nm["y"])
    frames(ed)
    t.eq([e["beat"] for e in ed.js("window._dbgApp.lights().events") if e["beat"] < 6], [5.5], "滑っている途中は、新しい拍に置く")
    undo(ed)
    frames(ed)
    t.eq(len(ed.js("window._dbgApp.lights().events")), 5, "戻す")
    go_clock(ed, 200)
    _seek(ed, 4)
    q = off_grid(ed)
    _wheel(ed, (q["x"], q["y"]), 1)
    go_clock(ed, 20)
    c = ed.js(f"window._dbgApp.lightLaneScreen({li},7)")   # 見えている所（絵の基準）
    mv(ed, c["x"], c["y"])
    ed.click(c["x"], c["y"])
    frames(ed)
    t.eq((ed.js("window._dbgApp.selObjs().lights"), len(ed.js("window._dbgApp.lights().events"))), (1, 5), "見えている奥のライトを選ぶ（置かない）")
    g, c = ed.js("window._dbgApp.gizmoScreen()"), ed.js(f"window._dbgApp.lightLaneScreen({li},7)")
    t.ok(g["visible"] and abs(g["center"]["x"] - c["x"]) < 2 and abs(g["center"]["y"] - c["y"]) < 2, f"移動の矢印も、見えているライトの所: {g['center']} / {c}")
    t.no_errors()


def test_slide_cm_mode(t):
    '''ChroMapper モード: ホイール・`.`／`,` で滑る。左クリックは滑っている途中でも新しい拍のマスへ置く（通り過ぎるノーツ・枠へ来る途中のノーツを書き換えない）。
    Alt＋ドラッグ中のホイールは今までどおり物の時間を動かし、画面は動かない'''
    ed = open_cm(t)
    slide_on(ed)
    p = off_grid(ed)
    mv(ed, p["x"], p["y"])
    _seek(ed, 6)
    stop_clock(ed)
    x, y = cell_xy(ed, 1, 1)
    m_move(ed, x, y)
    m_click(ed, x, y)
    for d, b in ((1, 7), (1, 8), (-1, 7), (-1, 6), (1, 7)):   # 分割の初めは 1/1
        m_wheel(ed, x, y, up=d > 0)
        s = go_clock(ed, 15)
        t.ok(s["left"] != 0 and s["head"] == 0, f"滑っている途中: {s}")
        press(ed, "W" if d > 0 else "S")
        m_click(ed, x, y)
        t.eq(notes_at(ed, b), [{"x": 1, "y": 1, "c": 0, "d": 0 if d > 0 else 1}], f"拍 {b} のマスに置く・置き換える")
    t.eq([(b, notes_at(ed, b)[0]["d"]) for b in (6, 7, 8)], [(6, 1), (7, 0), (8, 0)], "ほかの拍の物は書き換わらない")
    go_clock(ed, 200)
    press(ed, ".")
    frames(ed)
    t.eq((ed.js(CUR), ed.js(SL)["left"]), (8, -1), "`.`＝1 つ進む")
    press(ed, ",")
    frames(ed)
    t.eq((ed.js(CUR), abs(ed.js(SL)["left"]) < 1e-9), (7, True), "`,`＝戻る（まだ動いていなければ、その場のまま）")
    go_clock(ed, 200)
    m_down(ed, x, y, mods=("Alt",))
    m_wheel(ed, x, y, up=True, mods=("Alt",), held="left")
    t.eq((ed.js(CUR), ed.js(SL)["left"], len(notes_at(ed, 7)), len(notes_at(ed, 8))), (7, 0, 0, 2), "つかんだ物だけが 1 拍先へ")
    m_up(ed, x, y, mods=("Alt",))
    t.no_errors()


def _drag_run(t, ed, xy, on):
    """つかんだままホイールで時間を動かす一続き → その時の様子の並び（滑りの入/切で同じになるはず）"""
    slide_on(ed, on)
    log = []

    def note(tag):
        s = ed.js(SL)
        log.append((tag, ed.js(CUR), s["left"], sorted((n["beat"], n["x"], n["y"]) for n in ed.js("window._dbgApp.notes().notes")), objs(ed)["walls"], objs(ed)["arcs"]))
    # ギズモの矢印（選んだノーツを奥へ引く）
    _seek(ed, 0)
    click_obj(ed, beat=1)
    g = [h for h in ed.js("window._dbgApp.gizmoScreen()")["handles"] if h["axis"] == "z" and h["sign"] > 0][0]
    m_down(ed, g["x"], g["y"])
    m_move(ed, g["x"] + 30, g["y"] - 20, "left")
    note("矢印を引く")
    m_wheel(ed, g["x"] + 30, g["y"] - 20, up=True, held="left")
    note("引いたままホイール")
    m_move(ed, g["x"] + 34, g["y"] - 22, "left")
    m_up(ed, g["x"] + 34, g["y"] - 22)
    note("離す")
    undo(ed)
    go_clock(ed, 300)
    # 範囲選択（Shift+ドラッグ）
    _seek(ed, 0)
    hover_off_grid(ed)
    a = off_grid(ed)
    r = canvas_rect(ed)
    m_down(ed, a["x"], a["y"], mods=("Shift",))
    m_move(ed, a["x"] + 40, a["y"] - 40, "left", mods=("Shift",))
    ed.wheel(a["x"] + 40, a["y"] - 40, -100)
    frames(ed)
    note("範囲選択のままホイール")
    m_move(ed, r["x"] + r["w"] * 0.95, r["y"] + 60, "left", mods=("Shift",))
    m_up(ed, r["x"] + r["w"] * 0.95, r["y"] + 60, mods=("Shift",))
    log.append(("範囲選択", sorted((o["beat"], o["x"]) for o in objs_on_screen(ed) if o["sel"])))
    ed.key("Escape")
    # 壁の段階式（横幅を決めている途中でホイール）
    _seek(ed, 8)
    c = ed.js("window._dbgApp.cellScreen(0,0)")
    mv(ed, c["x"], c["y"])
    pie_pick(ed, "w", 240)
    mv(ed, c["x"], c["y"])
    ed.click(c["x"], c["y"])
    _wheel(ed, xy, 1)
    note("壁の途中でホイール")
    ed.click(xy[0], xy[1], button="right")
    frames(ed)
    note("壁を中止")
    pie_pick(ed, "w", 0)
    # 貼り付けの追従
    _seek(ed, 0)
    click_obj(ed, beat=1)
    ed.key("c", ctrl=True)
    ed.key("v", ctrl=True)
    frames(ed)
    _wheel(ed, xy, 1)
    note("貼り付けの追従のままホイール")
    ed.key("Escape")
    frames(ed)
    note("貼り付けをやめる")
    return log


def test_slide_not_while_dragging(t):
    '''つかんでいる間（ギズモの矢印・範囲選択）・段階式の壁の途中・貼り付けの追従の間のホイールは滑らせない＝動き・結果は、滑りを切った時とまったく同じ'''
    runs = []
    for on in (False, True):
        ed, xy = _start(t, "basic", 0, on)
        runs.append(_drag_run(t, ed, xy, on))
        t.no_errors()
    for a, b in zip(*runs):
        t.eq(b, a, f"{a[0]}: 滑りの入/切で同じ")
    t.ok(all(x[2] == 0 for x in runs[1] if len(x) > 3), "つかんでいる間は絵がずれない")
    t.ok(runs[0][0][3] != runs[0][2][3] or runs[0][1][1] == 0.5, "前提: つかんだまま時間が動いている")


def test_slide_drag_starts_while_sliding(t):
    '''滑っている途中につかんだら、滑りはその場で終わる（つかんだ物が離れていかない）。動かさずに離せば、物は動かない'''
    ed, xy = _start(t, "basic", 0)
    click_obj(ed, beat=2)
    frames(ed)
    before = sorted((n["beat"], n["x"], n["y"]) for n in ed.js("window._dbgApp.notes().notes"))
    _wheel(ed, xy, 1)
    go_clock(ed, 100)   # 終わり際＝着いた後の所でもつかめる
    t.ok(ed.js(SL)["left"] != 0, "滑っている途中")
    g = [h for h in ed.js("window._dbgApp.gizmoScreen()")["handles"] if h["axis"] == "y" and h["sign"] > 0][0]
    m_down(ed, g["x"], g["y"])
    frames(ed)
    t.eq(ed.js(SL)["left"], 0, "つかんだら終わり")
    m_move(ed, g["x"], g["y"] - 2, "left")
    m_up(ed, g["x"], g["y"] - 2)
    frames(ed)
    t.eq(sorted((n["beat"], n["x"], n["y"]) for n in ed.js("window._dbgApp.notes().notes")), before, "動かさなければそのまま")
    t.no_errors()
