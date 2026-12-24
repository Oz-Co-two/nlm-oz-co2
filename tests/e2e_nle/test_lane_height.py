"""NLEのレーンの高さ（2026-12-21・利用者の決定）: 高さは固定（ノーツ 60px・ライト 50px に、溝の上の端のスライダーの倍率を掛けた物）で、欄の高さ・レーンの本数では変わらない。
欄に余りがあればライトのレーンの下が「空き」（レーンの無い所）になり、足りなければスクロールする。空きの上の操作は、今までライトの窓だった所と同じ感覚で動き、
レーンの無い所に物は入らない（ドロップ・右クリックの空のクリップ・クリップの移動は一番下のライトのレーンへ）。
スライダー（#laneHSl）の見た目の位置・操作・ショートカットはこのファイルの後ろ、保存と初期化は tests/e2e_misc/test_prefs.py。初めの本数は test_lane_default.py"""
import json

from e2e_helpers import dirty, hover_3d, node_col_to, place_at, project_text, wait_until
from nle_helpers import (clear_assets, clip_xy, clips, delete_asset, drag_media, drag_split, hover, lane_y, lib_items, menu, menu_items, nle, nle_mouse, open_nle, scr, select,
                         show_lane, take_errors, undo)


def _void_y(ed, frac=0.6):
    """レーンの下の空きの中の y"""
    a, b = scr(ed)["free"]
    assert b - a > 30, f"空きがありません: {a}〜{b}"
    return a + (b - a) * frac


def _pct(ed, v):
    """レーンの高さのスライダーを v% にする（スライダーの出来事だけを起こす。本物のマウスでの操作は下の test_lane_slider_…）"""
    ed.js(f"(e=>{{ e.value={v}; e.dispatchEvent(new Event('input',{{bubbles:true}})); return 1; }})(document.getElementById('laneHSl'))")
    ed.wait(0.15)


def test_lane_height_fixed(t):
    '''欄を広げても・縮めても、レーンを足しても、高さはノーツ 60px・ライト 50px のまま。広げた分はライトの下の空きになり（スクロールは出ない）、
    縮めると・増やすと空きが無くなってスクロールが出る。窓はいつも欄の中に収まり、全部のレーンがスクロールすれば見える'''
    ed = open_nle(t)
    s0 = scr(ed)
    t.eq((s0["laneH"], s0["laneHL"]), (60, 50), "新規（2:1）の高さ")
    s = drag_split(ed, 200)
    t.eq((s["laneH"], s["laneHL"]), (60, 50), "欄を 200px 広げても同じ高さ")
    t.eq([round(y - s["lanes"]) for y in s["notes"] + s["lights"]], [0, 60, 123], "並びも同じ（ノーツ2本・継ぎ目・ライト1本）")
    g = nle(ed)
    t.eq((g["scroll"]["maxN"], g["scroll"]["maxL"]), (0, 0), "スクロールは出ない")
    t.eq(s["free"][0], s["lights"][0] + 50, "空きはライトのレーンのすぐ下から")
    t.ok(abs((s["free"][1] - s["free"][0]) - (s0["free"][1] - s0["free"][0]) - 200) < 1.5, f"広げた分が全部空きになる: {s0['free']} → {s['free']}")
    for i, (lk, want) in enumerate((("n", (60, 50)), ("l", (60, 50)))):   # 溝の右クリックで足す
        menu(ed, s["left"] + 20, lane_y(ed, lk, 0), "レーンを追加")
        wait_until(ed, f"window._dbgApp.nle().lanes.{lk}==={(3, 2)[i]}", label=f"{lk} のレーンを足す")
        s1 = scr(ed)
        t.eq((s1["laneH"], s1["laneHL"]), want, f"{lk} のレーンを足しても同じ高さ")
    s1 = scr(ed)
    t.ok(abs((s["free"][1] - s["free"][0]) - 110 - (s1["free"][1] - s1["free"][0])) < 0.6, "足した分だけ空きが減る")
    s = drag_split(ed, -250)
    g = nle(ed)
    t.eq((s["laneH"], s["laneHL"]), (60, 50), "欄を縮めても同じ高さ")
    t.eq(s["free"][0], s["free"][1], "空きは無い")
    t.ok(g["scroll"]["maxN"] > 0 and g["scroll"]["maxL"] > 0, f"スクロールが出る {g['scroll']}")
    bottom = s["top"] + s["h"]
    t.ok(g["vp"]["l"][1] <= bottom and g["vp"]["n"][1] < g["vp"]["l"][0], f"窓は欄の中（{g['vp']}・下端 {bottom}）")
    t.no_errors()


def test_lane_height_small_pane(t):
    '''両方のレーンが1本ずつも入らない低い欄（倍率 200%・ふつうの欄）でも、窓が欄の下へはみ出さず、スクロールすれば全部のレーンの下の端まで見える。
    欄を戻すと送りも範囲の中へ戻る（一番下のレーンの下が空かない）'''
    ed = open_nle(t)
    _pct(ed, 200)
    s, g = scr(ed), nle(ed)
    t.eq((s["laneH"], s["laneHL"]), (120, 100), "200% の高さ")
    bottom = s["top"] + s["h"]
    t.ok(g["vp"]["l"][1] <= bottom - 2, f"ライトの窓は欄の中で終わる（{g['vp']['l']} / 欄の下端 {bottom}）")
    t.ok(g["vp"]["n"][1] - g["vp"]["n"][0] >= 45, f"ノーツの窓に溝の部品（45px）が入る {g['vp']['n']}")
    for lk, n in (("n", 2), ("l", 1)):   # 中ボタンで下まで送る
        v0, v1 = g["vp"][lk]
        ed.drag(scr(ed, 20)["x"], (v0 + v1) / 2, scr(ed, 20)["x"], (v0 + v1) / 2 - 400, steps=6, button="middle"); ed.wait(0.2)
        s = scr(ed)
        top = (s["notes"] if lk == "n" else s["lights"])[n - 1]
        t.ok(abs(top + (120 if lk == "n" else 100) - v1) <= 1, f"{lk}: 一番下のレーンの下の端が窓の下の端（{top} / {v1}）")
    drag_split(ed, 200)
    wait_until(ed, "(g=>g.scroll.n<=g.scroll.maxN&&g.scroll.l<=g.scroll.maxL)(window._dbgApp.nle())", label="送りは範囲の中")
    s, g = scr(ed), nle(ed)
    t.eq((g["scroll"]["n"], g["scroll"]["l"]), (0, 0), "全部入ったので送りも 0")
    t.eq(s["notes"][0], g["vp"]["n"][0], "一番上のレーンが窓の上の端")
    t.no_errors()


def test_lane_height_scale_keeps_place(t):
    '''倍率を変えても、スクロールして見ていたレーンが同じ所に残る。戻せば元の送りに戻る'''
    ed = open_nle(t, "rich")   # 3:3＝ふつうの欄ではスクロール
    ed.js("window._dbg.rt.setScr('n',60);true"); ed.wait(0.1)
    s, g = scr(ed), nle(ed)
    t.eq((s["notes"][1], g["scroll"]["n"]), (g["vp"]["n"][0], 60), "準備: Notes 2 が窓の一番上")
    for p, h in ((150, 90), (125, 75), (100, 60)):
        _pct(ed, p)
        s, g = scr(ed), nle(ed)
        t.eq((s["laneH"], s["notes"][1]), (h, g["vp"]["n"][0]), f"{p}%: Notes 2 が窓の一番上のまま")
    t.no_errors()


def test_void_click_band_pan_and_keys(t):
    '''空きの上の操作: クリック＝選択を外す・ドラッグ＝範囲選択（空きから始めても・空きで終わっても囲める・空きだけなら何も選ばない）・ホイール＝時間の移動・
    中ドラッグ＝表示の移動・マウスの拍の黄色い線・分割モードのクリックは何もしない。L/S/M のキーは、レーンの無い所では何もしない（遠くのレーンの状態を変えない）'''
    ed = open_nle(t, "rich")
    drag_split(ed, 190)
    s = scr(ed)
    t.eq((s["laneH"], s["laneHL"]), (60, 50), "準備: 3:3 が全部見える")
    y = _void_y(ed)
    nc, lc = clips(ed, "n")[0], clips(ed, "l")[0]
    select(ed, nc)
    ed.click(scr(ed, 4)["x"], y)
    wait_until(ed, "window._dbgApp.nle().sel.length===0", label="空きのクリック＝選択を外す")
    x0, x1 = scr(ed, 2)["x"], scr(ed, 6)["x"]
    ly = lane_y(ed, "l", lc["track"])
    ed.drag(x0, y, x1, ly, steps=8)
    wait_until(ed, f"JSON.stringify(window._dbgApp.nle().sel)==='{json.dumps([lc['id']])}'", label="空きから上へ囲む＝ライトのクリップだけ")
    ed.drag(x0, y - 8, x1, y + 8, steps=6); ed.wait(0.15)
    t.eq(nle(ed)["sel"], [], "空きだけを囲んだら何も選ばない（前の選択は外れる）")
    ed.drag(scr(ed, 20)["x"], lane_y(ed, "n", nc["track"]), x1, y, steps=8)   # クリップ（拍0〜16）の右の空いている所から
    wait_until(ed, "window._dbgApp.nle().sel.length===2", label="ノーツのレーンから空きまで囲む＝両方")
    ed.click(scr(ed, 4)["x"], y); ed.wait(0.1)
    # L/S/M・単独編集のキー: 空きの上では何もしない
    ed.move(scr(ed, 4)["x"], y); ed.wait(0.1)
    t.eq(nle(ed)["hover"], 4, "マウスの拍（黄色い線）は空きの上でも出る")
    for k in "lsme":
        ed.key(k)
    ed.wait(0.2)
    g = nle(ed)
    t.eq((g["lock"], g["solo"], g["mute"], g["editOnly"]), ([], [], [], None), "L/S/M・E は何もしない")
    ed.move(scr(ed, 4)["x"], lane_y(ed, "l", 2)); ed.key("m")
    wait_until(ed, "window._dbgApp.nle().mute.includes('l2')", label="一番下のレーンの上なら効く")
    ed.key("m")
    # 分割モード
    ed.move(scr(ed, 4)["x"], y); ed.key("r")
    wait_until(ed, "window._dbgApp.nle().razor", label="分割モード")
    n0 = len(clips(ed))
    ed.click(scr(ed, 4)["x"], y); ed.wait(0.15)
    t.eq(len(clips(ed)), n0, "空きのクリックで分割しない")
    ed.key("r")
    # ホイール・中ドラッグ
    c0 = ed.js("window._dbgApp.state().cur")
    ed.wheel(scr(ed, 4)["x"], y, -100)   # 上へ回す＝先へ
    wait_until(ed, f"window._dbgApp.state().cur!=={c0}", label="ホイール＝時間の移動")
    ed.wait(0.5)
    ed.wheel(scr(ed, 4)["x"], y, -300, ctrl=True); ed.wait(0.3)   # 拡大してから（全長のままだと動かせない）
    x = s["left"] + s["w"] * 0.7
    b0 = scr(ed)["x"]
    ed.drag(x, y, x - 120, y - 60, steps=6, button="middle"); ed.wait(0.2)
    t.ok(scr(ed)["x"] < b0 - 60, f"中ドラッグ＝表示の移動（拍0のx {b0} → {scr(ed)['x']}）")
    g = nle(ed)
    t.eq((g["scroll"]["n"], g["scroll"]["l"]), (0, 0), "縦には動かない（全部見えている）")
    t.no_errors()


def test_void_context_menu(t):
    '''空きの右クリック: レーン側＝「空のクリップを作成（Light 1・拍 N）」（入るレーンの名前を出す）→ 一番下のライトのレーンにできる。溝側＝ライトのレーンの追加・削除'''
    ed = open_nle(t)
    s = drag_split(ed, 200)
    y = _void_y(ed)
    x = scr(ed, 8)["x"]
    ed.click(x, y, button="right")
    wait_until(ed, "getComputedStyle(document.getElementById('ctxmenu')).display!=='none'", label="メニュー")
    t.ok("＋ 空のクリップを作成（Light 1・拍 8）" in menu_items(ed), f"入るレーンの名前: {menu_items(ed)}")
    ed.key("Escape"); ed.wait(0.1)
    menu(ed, x, y, "空のクリップを作成")
    wait_until(ed, "window._dbgApp.nle().clips.length===1", label="空のクリップ")
    c = clips(ed)[0]
    t.eq((c["lk"], c["track"], c["beat"], c["len"]), ("l", 0, 8, 16), "Light 1 にできる")
    ed.click(*clip_xy(ed, c))
    wait_until(ed, "window._dbgApp.nle().sel.length===1", label="できたクリップは見えていて押せる")
    menu(ed, s["left"] + 20, y, "ライトレーンを追加")
    wait_until(ed, "window._dbgApp.nle().lanes.l===2", label="溝の空きの右クリック＝ライトのレーンを足す")
    t.eq(clips(ed)[0]["track"], 1, "クリップは Light 1 のまま")
    menu(ed, s["left"] + 20, _void_y(ed), "ライトレーンを削除")
    wait_until(ed, "window._dbgApp.nle().lanes.l===1", label="一番上の空のレーンを消す")
    t.no_errors()


def test_void_clip_move_and_paste(t):
    '''クリップを空きまで下へ引きずる: ライトのクリップは一番下のライトのレーンで止まる・ノーツのクリップは一番下のノーツのレーンで止まる（ライトのグループへは入らない）。
    貼り付けの追従中に空きの上で押しても、コピー元と同じレーンへ入る'''
    ed = open_nle(t, "rich")
    drag_split(ed, 190)
    y = _void_y(ed)
    lc = clips(ed, "l")[0]
    t.eq(lc["track"], 0, "準備: ライトのクリップは Light 3")
    x, y0 = clip_xy(ed, lc, 4)
    ed.drag(x, y0, x, y, steps=12)
    wait_until(ed, "window._dbgApp.nle().clips.find(c=>c.lk==='l').track===2", label="一番下の Light 1 で止まる")
    t.eq(clips(ed, "l")[0]["beat"], lc["beat"], "拍は変わらない")
    nc = clips(ed, "n")[0]
    x, y0 = clip_xy(ed, nc, 4)
    ed.drag(x, y0, scr(ed, 12)["x"], y, steps=12)
    wait_until(ed, f"window._dbgApp.nle().clips.find(c=>c.lk==='n').beat==={nc['beat'] + 8}", label="ノーツのクリップの拍")
    t.eq(clips(ed, "n")[0]["track"], 2, "一番下の Notes 1 で止まる（ライトのグループへは入らない）")
    c = clips(ed, "n")[0]
    select(ed, c)
    ed.key("c", ctrl=True)
    wait_until(ed, "window._dbgApp.nle().clipboard===1", label="コピー")
    ed.key("v", ctrl=True)
    wait_until(ed, "!!window._dbgApp.nle().paste", label="貼り付けの追従")
    ed.move(scr(ed, 28)["x"], y); ed.wait(0.15)
    ed.click(scr(ed, 28)["x"], y)
    wait_until(ed, "window._dbgApp.nle().clips.length===3", label="空きの上で確定")
    p = next(q for q in clips(ed, "n") if q["id"] != c["id"])
    t.eq((p["track"], p["beat"]), (c["track"], 28), "コピー元と同じレーン・マウスの拍へ")
    t.no_errors()


def test_void_drop_assets(t):
    '''アセットを空きへドラッグ: 置く前の絵は入るレーン（一番下のライトのレーン）に出て、落とすとそこへ入る。ノーツのアセットは置けない（知らせるだけで何も変わらない）'''
    ed = t.ed
    clear_assets(ed)
    ed = open_nle(t, "rich")
    names = {}
    for i, (lk, k) in enumerate((("n", "notes"), ("l", "light"))):
        before = lib_items(ed)
        menu(ed, *clip_xy(ed, clips(ed, lk)[0]), "アセットへ保存")
        wait_until(ed, f"document.querySelectorAll('#libGrid .libItem').length==={i + 1}", label="アセットへ保存")
        names[k] = next(n for n in lib_items(ed) if n not in before)
    drag_split(ed, 190)
    y, x = _void_y(ed), scr(ed, 4)["x"]   # Light 3 の拍 0〜16 は埋まっている・Light 1 は空き
    got = {}
    n0, u0 = len(clips(ed)), ed.js("window._dbgApp.state().undo")
    drag_media(ed, names["light"], x, y, before_drop=lambda: (ed.wait(0.15), got.update(ed.js("window._dbgApp.assets().ghost") or {})))
    wait_until(ed, f"window._dbgApp.nle().clips.length==={n0 + 1}", label="ライトのアセットを置く")
    c = max(clips(ed, "l"), key=lambda q: q["track"])
    t.eq((c["track"], c["beat"]), (2, 4), "一番下の Light 1 へ")
    t.eq((got.get("lk"), got.get("track")), ("l", 2), f"置く前の絵も Light 1: {got}")
    drag_media(ed, names["notes"], x, y); ed.wait(0.3)
    t.eq((len(clips(ed)), ed.js("window._dbgApp.state().undo") - u0), (n0 + 1, 1), "ノーツのアセットは入らない・履歴も積まない")
    t.eq(take_errors(ed, "レーンへドラッグしてください"), 1, "知らせ")
    for n in list(names.values()):
        delete_asset(ed, n)
    t.no_errors()


def test_hidden_gutter_buttons_not_clickable(t):
    '''スクロールで表示窓の外に隠れたレーンの L/S/M ボタン・クリップの色の四角は押せない（高さを固定してスクロールする場面が増えた）:
    隠れたノーツのレーンのボタン・四角がライトのレーンの上に重なっていても、押すとライトの方（またはそこにある物）だけが変わる'''
    ed = open_nle(t, "rich")
    s, g = scr(ed), nle(ed)
    v1 = g["vp"]["n"][1]
    t.ok(s["notes"][2] > v1, f"準備: Notes 1 は窓の外（{s['notes']} / {v1}）")
    # Notes 1 の L ボタンの高さがライトのレーンのボタンの無い所に来る所を押す
    x = s["left"] + s["gut"] - 62 + 8
    ed.click(x, s["notes"][2] + 10); ed.wait(0.15)
    t.eq(nle(ed)["lock"], [], "隠れた Notes 1 はロックされない（そこにはライトのレーンの、ボタンの無い所がある）")
    # 隠れたクリップの色の四角（Notes 1 に置いたクリップの頭）
    show_lane(ed, "n", 2)
    menu(ed, scr(ed, 20)["x"], lane_y(ed, "n", 2), "空のクリップを作成")
    wait_until(ed, "window._dbgApp.nle().clips.some(c=>c.lk==='n'&&c.track===2)", label="Notes 1 に空のクリップ")
    ed.js("window._dbg.rt.setScr('n',0);true"); ed.wait(0.15)
    s = scr(ed, 20)
    ed.click(s["x"] + 13, s["notes"][2] + 4 + 8); ed.wait(0.2)
    t.ok(ed.js("!document.getElementById('cpanel')"), "色の選択画面は開かない")
    t.eq(nle(ed)["sel"], [], "クリップも選ばれない")
    t.no_errors()


def test_lane_height_not_in_project(t):
    '''倍率はプロジェクト・未保存の判定・履歴に入らない（PC ごとの見え方の設定）'''
    ed = open_nle(t, "rich")
    text, u0 = project_text(ed), ed.js("window._dbgApp.state().undo")
    _pct(ed, 150)
    t.eq(scr(ed)["laneH"], 90, "150%")
    t.eq(project_text(ed), text, "保存の中身は同じ")
    ed.wait(1.2)   # 未保存の判定は間を置いて走る
    t.eq((dirty(ed)["lamp"], ed.js("window._dbgApp.state().undo")), (False, u0), "未保存にならない・履歴も増えない")
    t.no_errors()


def test_new_project_place_then_reveal(t):
    '''新規（2:1）で 3D に置くと一番下の Notes 1 に入り、スクロールしなくても見えている'''
    ed = open_nle(t)
    hover_3d(ed)
    place_at(ed, 1, 0)
    c = clips(ed, "n")[0]
    s, g = scr(ed), nle(ed)
    t.eq(c["track"], 1, "Notes 1")
    t.ok(s["notes"][1] + s["laneH"] <= g["vp"]["n"][1] + 0.5, f"全部見えている {s['notes']} / {g['vp']['n']}")
    nle_mouse(ed); undo(ed)
    wait_until(ed, "window._dbgApp.nle().clips.length===0", label="Undo")
    hover(ed, 4, "l", 0)
    t.no_errors()


# ---------------------------------------------------------------- 溝の上の端のスライダー（2026-12-21・環境設定から移した）
def _r(ed, sel):
    """要素の画面の矩形 {l,t,r,b}（出ていなければ None）"""
    return ed.js(f"(e=>{{ if(!e||!e.getClientRects().length) return null; const r=e.getBoundingClientRect(); return {{l:r.left,t:r.top,r:r.right,b:r.bottom}}; }})(document.querySelector({json.dumps(sel)}))")


def _sl(ed, v):
    """スライダーのつまみが v% にある時の真ん中（つまみの幅は 16px）"""
    r = _r(ed, "#laneHSl")
    return r["l"] + 8 + (v - 75) / 125 * (r["r"] - r["l"] - 16), (r["t"] + r["b"]) / 2


def _pct_now(ed):
    """(今の倍率, スライダーの値, 保存した値, ツールチップ)"""
    return tuple(ed.js("[window._dbgApp.nleScreen(0).lanePct,+document.getElementById('laneHSl').value,localStorage.getItem('bsnm_laneH'),document.getElementById('laneHGrp').title]"))


def _tip(n):
    return f"レーンの高さ {n}%（ダブルクリックで 100% に戻す）"


def test_lane_slider_drag_and_reset(t):
    '''スライダーのドラッグ: 離す前からすぐレーンの高さが変わり（NLE を見ながら調整できる）、保存されてツールチップに今の値が出る。ダブルクリックで 100% に戻る（スライダーでも左の印でも）。
    未保存・履歴に関係しない'''
    ed = open_nle(t, "rich")
    u0 = ed.js("window._dbgApp.state().undo")
    t.eq(_pct_now(ed), (100, 100, None, _tip(100)), "初めは 100%（保存のキーは無い）")
    (x0, y), (x1, _) = _sl(ed, 100), _sl(ed, 160)
    m = dict(button="left", buttons=1, clickCount=1)
    ed.move(x0, y); ed.wait(0.1)
    ed.call("Input.dispatchMouseEvent", type="mousePressed", x=x0, y=y, **m)
    ed.call("Input.dispatchMouseEvent", type="mouseMoved", x=(x0 + x1) / 2, y=y, **m)
    wait_until(ed, "window._dbgApp.nleScreen(0).lanePct===130", label="押したまま動かしている間も変わる")
    s = scr(ed)
    t.eq((s["laneH"], s["laneHL"]), (78, 65), "130% の高さ")
    ed.call("Input.dispatchMouseEvent", type="mouseMoved", x=x1, y=y, **m)
    ed.call("Input.dispatchMouseEvent", type="mouseReleased", x=x1, y=y, button="left", buttons=0, clickCount=1)
    wait_until(ed, "window._dbgApp.nleScreen(0).lanePct===160", label="離した所の値")
    s = scr(ed)
    t.eq((s["laneH"], s["laneHL"]), (96, 80), "160% の高さ")
    t.eq(_pct_now(ed), (160, 160, "160", _tip(160)), "保存・ツールチップ")
    ed.click(x1, y); ed.click(x1, y, count=2)
    wait_until(ed, "window._dbgApp.nleScreen(0).lanePct===100", label="スライダーのダブルクリックで 100%")
    t.eq(_pct_now(ed), (100, 100, "100", _tip(100)), "表示・保存も 100%")
    ed.click(*_sl(ed, 75))
    wait_until(ed, "window._dbgApp.nleScreen(0).lanePct===75", label="溝のクリック＝その値へ")
    i = _r(ed, "#laneHIco")
    ix, iy = (i["l"] + i["r"]) / 2, (i["t"] + i["b"]) / 2
    ed.click(ix, iy); ed.click(ix, iy, count=2)
    wait_until(ed, "window._dbgApp.nleScreen(0).lanePct===100", label="左の印のダブルクリックでも 100%")
    ed.wait(1.2)   # 未保存の判定は間を置いて走る
    t.eq((dirty(ed)["lamp"], ed.js("window._dbgApp.state().undo")), (False, u0), "未保存にならない・履歴も増えない")
    t.no_errors()


def test_lane_slider_keeps_shortcuts(t):
    '''スライダーを触った直後（マウスはスライダーの上のまま）も、ショートカットがスライダーに取られない: → は 1 目盛り進む（スライダーの値は変わらない）・Space は再生と停止・数字は難易度・
    Tab は打点モードへ。スライダーを右ボタンで押した後も同じ'''
    ed = open_nle(t, "rich")
    t.eq(ed.js("window._dbgApp.state().diff"), "HardStandard.dat", "準備: Hard")
    ed.drag(*_sl(ed, 100), *_sl(ed, 125), steps=5)
    wait_until(ed, "window._dbgApp.nleScreen(0).lanePct===125", label="125%")
    t.eq(ed.js("document.activeElement===document.body"), True, "離したらフォーカスが残らない")
    c0 = ed.js("window._dbgApp.state().cur")
    ed.key("ArrowRight")
    wait_until(ed, f"window._dbgApp.state().cur>{c0}", label="→ で進む")
    t.eq(_pct_now(ed)[:2], (125, 125), "→ でスライダーは動かない")
    ed.key(" ")
    wait_until(ed, "window._dbgApp.state().playing", label="Space で再生")
    ed.key(" ")
    wait_until(ed, "!window._dbgApp.state().playing", label="Space で停止")
    ed.click(*_sl(ed, 150), button="right"); ed.wait(0.15)
    t.eq((_pct_now(ed)[0], ed.js("getComputedStyle(document.getElementById('ctxmenu')).display")), (125, "none"), "右クリックでは値は変わらず、メニューも出ない")
    ed.key("4")
    wait_until(ed, "window._dbgApp.state().diff==='ExpertStandard.dat'", label="4 で Expert へ")
    ed.key("Tab")
    wait_until(ed, "window._dbgApp.view()==='onset'", label="Tab で打点モードへ")
    t.no_errors()


def test_lane_slider_gutter_operations(t):
    '''スライダーの上でも溝のほかの所と同じ操作: ホイール＝時間の移動・Ctrl＋ホイール＝拡大縮小・中ドラッグ＝表示の移動（どれもスライダーの値は変わらない）・貼り付けの追従中の右クリック＝取消。
    数字の目盛りのドラッグがスライダーの上まで来ても、再生位置だけが動く'''
    ed = open_nle(t, "rich")
    x, y = _sl(ed, 150)
    ed.wheel(x, y, -100)   # 上へ回す＝先へ
    wait_until(ed, "window._dbgApp.state().cur>0", label="ホイール＝時間の移動")
    ed.wait(0.4)
    w0 = scr(ed, 8)["x"] - scr(ed, 0)["x"]
    ed.wheel(x, y, -300, ctrl=True)
    wait_until(ed, f"(f=>f(8).x-f(0).x>{w0}+20)(window._dbgApp.nleScreen)", label="Ctrl＋ホイール＝拡大")
    b0 = scr(ed)["x"]
    ed.drag(x, y, x - 120, y, steps=6, button="middle")
    wait_until(ed, f"window._dbgApp.nleScreen(0).x<{b0}-60", label="中ドラッグ＝表示の移動")
    t.eq(_pct_now(ed)[:3], (100, 100, None), "スライダーの値は変わらない")
    s = scr(ed)
    c0 = ed.js("window._dbgApp.state().cur")
    ed.drag(s["left"] + s["gut"] + 400, s["ruler"] + 8, x, y, steps=10); ed.wait(0.2)
    t.ok(ed.js("window._dbgApp.state().cur") != c0, "目盛りのドラッグ＝再生位置が動く")
    t.eq((_pct_now(ed)[:3], ed.js("window._dbgApp.grab()")), ((100, 100, None), None), "スライダーの上で離しても値は変わらず、つかんだままにもならない")
    select(ed, clips(ed, "n")[0])
    ed.key("c", ctrl=True)
    wait_until(ed, "window._dbgApp.nle().clipboard===1", label="コピー")
    ed.key("v", ctrl=True)
    wait_until(ed, "!!window._dbgApp.nle().paste", label="貼り付けの追従")
    ed.click(x, y, button="right")
    wait_until(ed, "!window._dbgApp.nle().paste", label="右クリックで取消")
    t.no_errors()


def test_lane_slider_only_in_nle(t):
    '''スライダーが出るのは NLE の画面だけ。打点モード（同じ所に［♪ 打点を鳴らす］が来る）・INFO では出ない。戻ると、変えた値のまま出る'''
    ed = open_nle(t, "basic")
    _pct(ed, 140)
    for view, want in (("nle", True), ("onset", False), ("info", False), ("nle", True)):
        node_col_to(ed, view); ed.wait(0.2)
        t.eq(_r(ed, "#laneHGrp") is not None, want, f"{view}: スライダー")
    t.eq(_pct_now(ed)[:2], (140, 140), "値はそのまま")
    t.no_errors()


def test_lane_slider_fits_gutter(t):
    '''スライダーは溝の中（幅 128px の内側）の、一番上のレーンのすぐ上に収まり、レーン名・単独編集の帯・左右のスクロールバー・上の帯・早見表と重ならない:
    UI文字サイズ 80%・100%・150%、広い窓・表示倍率 125%・150%（1536×864・1280×720）、NLE の欄を低くした時。レーンが 1 本も見えないほど低い欄では欄に隠れ、下の Music の溝を押す邪魔をしない'''
    ed = open_nle(t, "rich")   # 3:3＝左右のスクロールバーも出る

    def check(label):
        s, g = scr(ed), _r(ed, "#laneHGrp")
        t.ok(g["l"] >= s["left"] and g["r"] <= s["left"] + s["gut"] - 4, f"{label}: 溝の中 {g}")
        t.ok(g["t"] >= s["ruler"] and abs(g["b"] - s["lanes"]) < 0.6, f"{label}: 一番上のレーンのすぐ上（{g['t']}〜{g['b']} / 帯 {s['ruler']}〜{s['lanes']}）")
        for sel in ("#sbN", "#sbNL", "#musicBar", "#diffTools", "#nodeColModeLabel", "#nodeKeys", "#overview"):
            r = _r(ed, sel)
            t.ok(r is None or r["r"] <= g["l"] or r["l"] >= g["r"] or r["b"] <= g["t"] + 0.6 or r["t"] >= g["b"] - 0.6, f"{label}: {sel} と重ならない {r} / {g}")
        i, sl = _r(ed, "#laneHIco"), _r(ed, "#laneHSl")
        t.ok(g["l"] <= i["l"] and i["r"] <= sl["l"] and sl["r"] <= g["r"] + 0.5 and sl["r"] - sl["l"] > 60, f"{label}: 印とスライダーが並ぶ {i} {sl}")
        t.eq(ed.js(f"document.elementFromPoint({(sl['l'] + sl['r']) / 2},{(sl['t'] + sl['b']) / 2}).id"), "laneHSl", f"{label}: 押せる")

    try:
        for z in ("0.8", "1", "1.5"):
            ed.js(f"localStorage.setItem('bsnm_uiscale','{z}');true"); ed.wait(0.6)
            ed.reload(fixture="rich", clear_storage=False)
            for w, h, dpr in ((1600, 980, 1), (1536, 864, 1.25), (1280, 720, 1.5)):
                ed.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=dpr, mobile=False); ed.wait(0.3)
                check(f"文字 {z}・{w}×{h}")
            ed.call("Emulation.setDeviceMetricsOverride", width=1600, height=980, deviceScaleFactor=1, mobile=False); ed.wait(0.3)
            drag_split(ed, -130)
            check(f"文字 {z}・低い欄")
            drag_split(ed, 130)
        p = ed.js("(r=>[r.left+r.width*0.3,r.top+r.height/2])(document.getElementById('splitH').getBoundingClientRect())")
        ed.drag(p[0], p[1], p[0], p[1] - 300, steps=6); ed.wait(0.3)   # レーンが見えないほど低い
        sl = _r(ed, "#laneHSl")
        t.ok(ed.js(f"(e=>!e||!e.closest('#laneHGrp'))(document.elementFromPoint({(sl['l'] + sl['r']) / 2},{(sl['t'] + sl['b']) / 2}))"), "隠れたスライダーは押せない")
    finally:
        ed.call("Emulation.setDeviceMetricsOverride", width=1600, height=980, deviceScaleFactor=1, mobile=False)
    t.no_errors()
