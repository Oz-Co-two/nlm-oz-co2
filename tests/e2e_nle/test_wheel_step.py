"""NLE・Music・スペクトログラムの上の素のホイール（2026-12-21）: 1 回の量＝見えている幅の約 20 分の 1（1・2・4・8・16 拍）で、拍の線に止まる。
拡大している時・3D の上・←→・Shift＋ホイール・打点モードは、今までどおり分割で 1 つずつ。量の計算は tests/unit_js/test_timeline_scale.py、
環境設定（bsnm_wheel2d）は tests/e2e_misc/test_view_prefs.py、分割「打点」の時は test_onset_place.py。"""
import json

from analysis_helpers import band_point, run_analysis
from e2e_helpers import canvas_center, go_clock, hover_3d, node_col_to, show_lane, slide_on, stop_clock, wait_until
from nle_helpers import clip_xy, clips, lane_y, nle_mouse, open_nle, scr, set_field

CUR = "window._dbgApp.state().cur"


def _cur(ed):
    return ed.js(CUR)


def _spots(ed, beat=8, nle=True):
    """ホイールを回す所（名前 → ページ座標）: NLE のレーン・数字の目盛り（nle=False＝打点モードで隠れている時は無し）・Music・スペクトログラム"""
    m = ed.js(f"window._dbgApp.musicScreen({beat})")   # 横の位置は NLE と同じ
    sp = ed.js("(r=>r.top+r.height*0.6)(document.getElementById('speccv').getBoundingClientRect())")
    out = {"Music": (m["x"], m["top"] + m["h"] * 0.6), "スペクトログラム": (m["x"], sp)}
    return {"NLE": (m["x"], lane_y(ed, "n", 0)), "数字の目盛り": (m["x"], scr(ed)["ruler"] + 8), **out} if nle else out


def _turn(ed, xy, n=1, **mods):
    """|n| 目盛り回す（正＝奥へ＝進む）。処理は入力を送った時点で終わっている"""
    for _ in range(abs(n)):
        ed.wheel(*xy, -100 if n > 0 else 100, **mods)
    return _cur(ed)


def _want(span):
    """見えている拍の数 → 1 回の量（利用者に見せた表を拍の範囲で書いた物。None＝分割どおり）"""
    for lo, u in ((256, 16), (128, 8), (64, 4), (32, 2), (16, 1)):
        if span >= lo - 1e-6:
            return u
    return None


def test_wheel_follows_view(t):
    '''既定の窓（32 拍）では、NLE・数字の目盛り・Music・スペクトログラムの上のホイール 1 回＝2 拍。3D の上・←→・Shift＋ホイールは分割（1/2 拍）で 1 つずつ。
    拍の途中からは、向きの先の 2 の倍数の拍に止まる。0 より前へは行かない。履歴は積まない・未保存にもならない'''
    ed = open_nle(t, "basic")
    t.eq(ed.js("window._dbgApp.tl().span"), 32, "既定の窓は 32 拍")
    sp = _spots(ed)
    for name, xy in sp.items():
        t.eq((_turn(ed, xy), _turn(ed, xy), _turn(ed, xy, -1), _turn(ed, xy, -1), _turn(ed, xy, -1)), (2, 4, 2, 0, 0), f"{name}: 2 拍ずつ・先頭で止まる")
    c = canvas_center(ed)
    t.eq((_turn(ed, (c["x"], c["y"])), _turn(ed, (c["x"], c["y"]), 2)), (0.5, 1.5), "3D の上は分割で 1 つずつ")
    t.eq(_turn(ed, sp["NLE"]), 2, "1.5 拍から進む＝2 拍")
    t.eq(_turn(ed, sp["NLE"], 1, shift=True), 2.5, "Shift＋ホイールは 1 つずつ")
    t.eq((_turn(ed, sp["Music"], -1), _turn(ed, sp["スペクトログラム"], 1, shift=True), _turn(ed, sp["スペクトログラム"])), (2, 2.5, 4), "2.5 拍から戻る＝2 拍・進む＝4 拍")
    hover_3d(ed)
    ed.key("ArrowRight")
    wait_until(ed, f"{CUR}===4.5", label="→ は 1 つずつ")
    ed.key("ArrowLeft"); ed.key("ArrowLeft")
    wait_until(ed, f"{CUR}===3.5", label="← も 1 つずつ")
    t.eq((ed.js("window._dbgApp.state().undo"), ed.js("window._dbgApp.dirty().same")), (0, True), "履歴は積まない・未保存にもならない")
    t.no_errors()


def test_wheel_amount_by_zoom(t):
    '''量は拡大率で変わる: 16 拍より狭い窓では分割どおり（1/2 拍）、広げるほど 1・2・4・8・16 拍。どの広さでも、止まる所はその量の倍数の拍で、
    赤い線（再生位置）は窓の中に見えている。進む間は窓が左へ・戻る間は右へ動かない（行き来しない）'''
    ed = open_nle(t, "basic")
    set_field(ed, "bpmField", 999)   # 曲が 271 拍になる＝全体を見せられる広さが 16 拍の段まで届く
    wait_until(ed, "window._dbgApp.state().BPM===999", label="BPM 999")
    s = scr(ed)
    x, y = s["left"] + s["gut"] + 2, lane_y(ed, "n", 0)
    for _ in range(5):
        ed.wheel(x, y, -100, ctrl=True)   # 32 → 10.5 拍
    seen = {}
    for _ in range(16):
        span = ed.js("window._dbgApp.tl().span")
        u = _want(span)
        seen.setdefault(u, span)
        ed.js("window._dbg.rt.seekEase(0,0)")
        wait_until(ed, f"{CUR}===0&&!window._dbgApp.cam().anim", label="先頭へ")
        step, log = u or 0.5, []
        for i in range(1, 13):
            t.eq(_turn(ed, (x, y)), i * step, f"{span:.1f} 拍の窓・進む {i} 回目")
            log.append((_cur(ed), ed.js("window._dbgApp.tl().b0")))
        for i in range(11, 3, -1):
            t.eq(_turn(ed, (x, y), -1), i * step, f"{span:.1f} 拍の窓・戻る {i}")
            log.append((_cur(ed), ed.js("window._dbgApp.tl().b0")))
        t.ok(all(b0 - 1e-6 <= c <= b0 + span + 1e-6 for c, b0 in log), f"{span:.1f} 拍の窓: 再生位置は窓の中 {log}")
        t.ok(all(b[1] >= a[1] - 1e-9 for a, b in zip(log[:12], log[1:12])) and all(b[1] <= a[1] + 1e-9 for a, b in zip(log[12:], log[13:])),
             f"{span:.1f} 拍の窓: 窓は行き来しない {log}")
        ed.js("window._dbg.rt.seekEase(0,0)")
        wait_until(ed, f"{CUR}===0&&!window._dbgApp.cam().anim", label="先頭へ")
        ed.wheel(x, y, 100, ctrl=True)
    t.eq(set(seen), {None, 1, 2, 4, 8, 16}, f"全部の段を通った: {seen}")
    t.no_errors()


def test_wheel_slide_cap(t):
    '''スクロールの滑り（既定はオン・テストでは slide_on）: NLE・Music の上のホイールでも 3D の絵が滑る。2 拍までは前の位置から、それより大きい移動（全体表示の 16 拍）は、
    新しい位置の 2 拍手前（戻る時は 2 拍先）から。再生位置と NLE の窓はすぐ動く。続けて回しても、拍の線の並びは途切れない'''
    ed = open_nle(t, "basic")
    set_field(ed, "bpmField", 999)
    wait_until(ed, "window._dbgApp.state().BPM===999", label="BPM 999")
    slide_on(ed)
    s = scr(ed)
    x, y = s["left"] + s["gut"] + 2, lane_y(ed, "n", 0)
    ed.move(x, y)
    stop_clock(ed)
    _turn(ed, (x, y))
    t.eq((_cur(ed), go_clock(ed, 0)["left"]), (2, -2), "既定の窓（32 拍）＝2 拍: 前の位置から")
    go_clock(ed, 200)
    for _ in range(10):
        ed.wheel(x, y, 100, ctrl=True)   # 全体が見えるまで縮小
    t.ok(ed.js("window._dbgApp.tl().span") >= 256, "16 拍の段")
    m = _spots(ed)["Music"]
    for xy, d in (((x, y), 1), ((x, y), 1), (m, 1), (m, -1), ((x, y), -1)):
        c0 = _cur(ed)
        _turn(ed, xy, d)
        r = go_clock(ed, 0)
        c = _cur(ed)
        t.ok(abs(c - c0) >= 14 and r["left"] == -2 * d and r["world"] == c - 2 * d, f"{c0} → {c}: 絵は 2 拍手前から: {r}")
        ls = [abs(go_clock(ed, 20)["left"]) for _ in range(7)]
        t.ok(ls[0] < 1.3 and all(a > b for a, b in zip(ls, ls[1:])) and ls[-1] == 0, f"近づいて、0.14 秒で着く: {ls}")
    _turn(ed, (x, y))
    w = go_clock(ed, 40)["world"]
    _turn(ed, (x, y))
    r = go_clock(ed, 0)
    t.ok(-2 <= r["left"] < -1 and abs((r["world"] - w) - round(r["world"] - w)) < 1e-9, f"続けて回す: 上限の内で、線の並びは続いている: {w} → {r}")
    t.no_errors()


def test_wheel_playing(t):
    '''再生中のホイール: 止まらずに新しい位置から続く（進む＝次の偶数の拍）。続けて戻すと、通ったばかりの線に引っ掛からずに前へ戻っていく
    （戻った線をすぐ通り過ぎるので、線を飛ばさないと同じ線へ戻るだけになる）。少し経った線へは戻る'''
    ed = open_nle(t, "basic")
    nle_mouse(ed)
    xy = _spots(ed)["NLE"]
    ed.click(scr(ed, 9)["x"], scr(ed)["ruler"] + 8)
    wait_until(ed, f"{CUR}===9", label="9 拍へ")
    ed.move(*xy)
    ed.key(" ")
    wait_until(ed, f"window._dbgApp.state().playing&&{CUR}>9.1", label="再生")
    # 回した直後の拍（ページの中で続けて読む＝入力の行き来の時間を含めない）
    ed.js("""window.__log=[]; document.getElementById('ndcv').addEventListener('wheel',()=>{ const s=window._dbgApp.state(); window.__log.push([s.cur,s.playing]); }); 1""")
    ed.wheel(*xy, -100)
    a = ed.js("window.__log[0]")
    t.eq((a[0] % 2, a[1]), (0, True), f"進む＝次の偶数の拍から続く: {a}")
    ed.js("window.__log.length=0")
    for _ in range(3):
        ed.wheel(*xy, 100)
    back = [r[0] for r in ed.js("window.__log")]
    t.ok(all(b == a_ - 2 for a_, b in zip(back, back[1:])) and back[0] in (a[0], a[0] - 2), f"続けて戻すと 2 拍ずつ前へ: {a[0]} → {back}")
    t.ok(ed.js("window._dbgApp.state().playing"), "再生は続いている")
    p = back[-1]
    wait_until(ed, f"{CUR}>{p + 1.4}", label="1.4 拍（0.7 秒）進む")
    ed.js("window.__log.length=0")
    c0 = _cur(ed)
    ed.wheel(*xy, 100)
    b = ed.js("window.__log[0][0]")
    t.ok(b % 2 == 0 and c0 - 2.5 < b <= c0, f"少し経った線へは戻る（飛ばさない）: {c0} → {b}")
    ed.key(" ")
    wait_until(ed, "!window._dbgApp.state().playing", label="止める")
    t.no_errors()


_FIRE = """(evs=>new Promise(async res=>{ const cv=document.getElementById(evs.id), r=cv.getBoundingClientRect(), out=[];
  for(const [dy,wd,wait] of evs.list){ if(wait) await new Promise(q=>setTimeout(q,wait));
    cv.dispatchEvent(new WheelEvent('wheel',{deltaY:dy,wheelDeltaY:wd,clientX:r.left+300,clientY:r.top+r.height*0.6,bubbles:true,cancelable:true}));
    out.push(window._dbgApp.state().cur); }
  res(out); }))"""


def _fire(ed, items, cv="ndcv"):
    """細かい量の wheel（deltaY・wheelDeltaY・前に空ける間 ms）を続けて送り、1 つごとの再生位置を返す（CDP の入力は量に関わらず 1 目盛りの wheelDelta が付く）"""
    return ed.js(f"{_FIRE}({json.dumps({'id': cv, 'list': [list(i) + [0] * (3 - len(i)) for i in items]})})")


def test_wheel_small_deltas(t):
    '''タッチパッド・細かく刻むホイール: 小さい量はためて、1 目盛り分で 1 段。普通のマウスの 1 目盛りは、Windows の行数の設定（deltaY が 33 や 333）に関わらず 1 回で動く。
    向きを変えた時・間が空いた時は、ためた分を捨てる。分割どおりの道（拡大している時・3D）は今までどおり 1 つのイベントで 1 つ'''
    ed = open_nle(t, "basic")
    t.eq(_fire(ed, [(-15, 15)] * 16), [0] * 7 + [2] * 8 + [4], "1/8 目盛りずつ＝8 回で 1 段")
    t.eq(_fire(ed, [(-33.3, 120), (-333, 120), (33.3, -120), (100, -120), (240, -240)]), [6, 8, 6, 4, 2], "1 目盛りは必ず 1 回で 1 段（まとめて届いても 1 段）")
    t.eq(_fire(ed, [(-60, 60), (60, -60), (60, -60)]), [2, 2, 0], "向きを変えたら、ためた分を捨てる（0.5 進む→0.5＋0.5 戻る）")
    t.eq(_fire(ed, [(-60, 60, 400), (-60, 60, 400), (-60, 60)]), [0, 0, 2], "間が空いたら、ためた分を捨てる")
    t.eq(_fire(ed, [(0, 0), (0, 0)]), [2, 2], "縦の量が 0 のイベント（横だけの動き）では動かない")
    s = scr(ed)
    for _ in range(4):
        ed.wheel(s["left"] + s["gut"] + 2, lane_y(ed, "n", 0), -100, ctrl=True)   # 32 → 13.1 拍
    t.eq(_fire(ed, [(-15, 15)] * 3), [2.5, 3, 3.5], "拡大した窓は分割どおり＝前と同じ（1 つのイベントで 1 つ）")
    t.eq(_fire(ed, [(-15, 15)] * 2, cv="cv"), [4, 4.5], "3D の上も前と同じ")
    t.no_errors()


def test_wheel_while_dragging(t):
    '''クリップをつかんでいる間のホイール: 再生位置だけが動き、窓は動かない。クリップはマウスの所へ置かれる。数字の目盛りをつかんでいる間は、次に動かした時にマウスの拍へ。
    貼り付けの追従中も、置く所はマウスの拍'''
    ed = open_nle(t, "basic")
    c = clips(ed, "n")[0]
    show_lane(ed, "n", c["track"])
    dx = scr(ed, 4)["x"] - scr(ed, 0)["x"]
    x, y = clip_xy(ed, c, c["beat"] + 1)
    b0 = ed.js("window._dbgApp.tl().b0")

    def mouse(kind, mx, my):
        ed.call("Input.dispatchMouseEvent", type=kind, x=mx, y=my, button="left", buttons=0 if kind == "mouseReleased" else 1, clickCount=0 if kind == "mouseMoved" else 1)
        ed._frame()
    ed.move(x, y)
    mouse("mousePressed", x, y)
    mouse("mouseMoved", x + dx / 2, y)
    t.eq((_turn(ed, (x + dx / 2, y), 2), ed.js("window._dbgApp.tl().b0")), (4, b0), "つかんでいる間: 再生位置は 2 拍ずつ・窓は動かない")
    mouse("mouseMoved", x + dx, y)
    mouse("mouseReleased", x + dx, y)
    wait_until(ed, f"window._dbgApp.nle().clips.find(q=>q.id==={c['id']!r}).beat==={c['beat'] + 4}", label="4 拍右へ置いた")
    # 数字の目盛り
    rx, ry = scr(ed, 10)["x"], scr(ed)["ruler"] + 8
    ed.move(rx, ry)
    mouse("mousePressed", rx, ry)
    t.eq((_cur(ed), _turn(ed, (rx, ry)), ed.js("window._dbgApp.tl().b0")), (10, 12, b0), "目盛りをつかんだままのホイール＝2 拍・窓は動かない")
    x12 = scr(ed, 6)["x"]
    mouse("mouseMoved", x12, ry)
    t.eq(_cur(ed), 6, "動かすとマウスの拍へ")
    mouse("mouseReleased", x12, ry)
    # 貼り付けの追従
    c = clips(ed, "n")[0]
    show_lane(ed, "n", c["track"])
    ed.click(*clip_xy(ed, c, c["beat"] + 1))
    ed.key("c", ctrl=True)
    px, py = scr(ed, c["beat"] + c["len"] + 4)["x"], lane_y(ed, "n", c["track"])
    ed.move(px, py)
    ed.key("v", ctrl=True)
    wait_until(ed, "!!window._dbgApp.nle().paste", label="貼り付けの追従")
    _turn(ed, (px, py), 2)
    px = scr(ed, c["beat"] + c["len"] + 6)["x"]
    ed.move(px, py)
    wait_until(ed, f"window._dbgApp.nle().paste.at==={c['beat'] + c['len'] + 6}", label="置く所はマウスの拍")
    ed.key("Escape")
    wait_until(ed, "!window._dbgApp.nle().paste", label="取り消し")
    t.no_errors()


def test_wheel_analysis_band(t):
    '''曲の解析の帯の上のホイールは、NLE の時は NLE と同じ量（32 拍の窓で 2 拍）。打点モードの間は、帯・Music・スペクトログラムの上も今までどおり分割で 1 つずつ'''
    ed = open_nle(t, "basic")
    run_analysis(ed, choice="none")
    t.eq((_turn(ed, band_point(ed, 8)), _turn(ed, band_point(ed, 8, "seg"))), (2, 4), "NLE の時の帯＝2 拍ずつ")
    node_col_to(ed, "onset")
    t.eq(_turn(ed, band_point(ed, 8)), 4.5, "打点モードの時の帯＝1 つずつ")
    sp = _spots(ed, nle=False)
    t.eq((_turn(ed, sp["Music"]), _turn(ed, sp["スペクトログラム"])), (5, 5.5), "打点モードの時の Music・スペクトログラム＝1 つずつ")
    node_col_to(ed, "nle")
    t.eq(_turn(ed, _spots(ed)["Music"]), 6, "NLE へ戻ると元の量")
    t.no_errors()
