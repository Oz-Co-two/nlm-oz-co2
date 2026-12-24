"""修飾キーを付けた割り当て（2026-12-17 に直した不具合）。以前は「修飾キー付きは無効」の行より後で判定していた操作（選択解除・再生ヘッドにジャンプ・分割のパイ・
カメラのモード・ライトのパイ・壁のサイズ・配置パイ・削除、NLE のロック/ソロ/ミュート/単独編集/カット/削除/分割のパイ/ヘッドへ）に、Shift 等を付けたキーを
割り当てても効かなかった。NLM オリジナルモードで確かめる（ChroMapper モードも同じ判定を通る）。"""
import json

from cm_helpers import kd, ku, press
from e2e_helpers import counts, state, wait_until
from edit_helpers import click_obj, frames, hover_off_grid, mv, off_grid, open_ed, to_light_mode, wheel

KEYS = {"deselect": "D", "jumpHead": "J", "snapPie": "K", "camMode": "Y", "noteWall": "L", "notePie": "U", "del": "T", "lightPie": "I", "lightColorPie": "O",
        "nleLock": "L", "nleSolo": "S", "nleMute": "M", "nleEditOnly": "E", "nleCut": "C"}


def _open(t, fx="basic", mods="s"):
    """KEYS の操作に Shift＋その文字を割り当てて開き直す"""
    ed = open_ed(t, fx)
    km = {k: {"k": v.lower(), "c": "c" in mods, "a": "a" in mods, "s": "s" in mods} for k, v in KEYS.items()}
    ed.js("localStorage.setItem('bsnm_keymap'," + json.dumps(json.dumps(km)) + "); true")
    ed.wait(0.6)   # 設定の写し（0.4 秒後に保存）
    ed.js("window._dbg.rt.markSaved&&window._dbg.rt.markSaved(); true")
    ed.reload(clear_storage=False)
    ed.load_fixture(fx, settle=0.3)
    wait_until(ed, "window._dbgApp.state().camMode==='place'&&!!document.getElementById('pvVisStruct')?.innerHTML", timeout=10.0, label="起動処理の完了")
    return ed


def _pie(ed):
    return ed.js("document.getElementById('pie').style.display") == "block"


def test_mod_keys_3d(t):
    '''3D（NOTES）: Shift を付けた割り当てで、選択解除・ヘッドにジャンプ・分割のパイ・配置パイ・壁のサイズ・カメラのモード・削除が効く（パイはその文字を離すと閉じる）。付けない元の文字・修飾キー付きの Delete/Esc/C は何もしない'''
    ed = _open(t)
    click_obj(ed, beat=1)
    t.eq(state(ed)["sel"], 1, "準備: 選ぶ")
    hover_off_grid(ed)
    press(ed, "D")
    t.eq(state(ed)["sel"], 1, "素の D では解除しない")
    press(ed, "Shift + D")
    t.eq(state(ed)["sel"], 0, "Shift+D＝選択解除")
    z0 = ed.js("window._dbgApp.cam().tgt[2]")
    p = off_grid(ed)
    for _ in range(3):
        wheel(ed, p["x"], p["y"], -120, ctrl=True)   # 床へ寄ると注視点が前後に動く
    t.ok(abs(ed.js("window._dbgApp.cam().tgt[2]") - z0) > 0.05, "準備: 注視点がずれた")
    press(ed, "Shift + J")
    t.ok(abs(ed.js("window._dbgApp.cam().tgt[2]") - z0) < 1e-6, "Shift+J＝再生ヘッドにジャンプ")
    for k, name in (("K", "分割のパイ"), ("U", "配置パイ")):
        kd(ed, "Shift")
        kd(ed, k, ["Shift"])
        t.eq(_pie(ed), True, name)
        ku(ed, k, ["Shift"])
        t.eq(_pie(ed), False, f"{name}: 離すと閉じる")
        ku(ed, "Shift")
    press(ed, "Shift + L")
    t.eq(ed.js("document.getElementById('stat').textContent"), "Shift+L: 壁を選択してから", "壁のサイズ（案内のキーも今の割り当て）")
    press(ed, "Shift + Y")
    t.eq(state(ed)["camMode"], "edit", "カメラのモード")
    press(ed, "Shift + Y")
    frames(ed, 3)   # 視点が定位置へ戻ってから、物の画面の位置を測る
    n = counts(ed)["notes"]
    click_obj(ed, beat=1)
    hover_off_grid(ed)
    for k in ("Shift + Delete", "Ctrl + Delete", "Alt + C", "Shift + Escape"):
        press(ed, k)
    t.eq((counts(ed)["notes"], state(ed)["sel"], state(ed)["placeMode"]), (n, 1, True), "決め打ちのキー（Delete・C・Esc）は、修飾キー付きでは何もしない（前と同じ）")
    press(ed, "Shift + T")
    t.eq(counts(ed)["notes"], n - 1, "Shift+T＝削除")
    t.no_errors()


def test_mod_keys_light(t):
    '''LIGHTING: 動作のパイ・色のパイ・選択解除・削除が、修飾キーを付けた割り当てで効く。ノーツ用の操作（壁のサイズ・配置パイ）は、どのキーに割り当てても LIGHTING では動かない'''
    ed = _open(t, "rich")
    to_light_mode(ed)
    for k, name in (("I", "動作のパイ"), ("O", "色のパイ"), ("K", "分割のパイ")):
        kd(ed, "Shift")
        kd(ed, k, ["Shift"])
        t.eq(_pie(ed), True, name)
        ku(ed, k, ["Shift"])
        ku(ed, "Shift")
        t.eq(_pie(ed), False, f"{name}: 閉じる")
    s0 = ed.js("document.getElementById('stat').textContent")
    press(ed, "Shift + L")
    kd(ed, "Shift")
    kd(ed, "U", ["Shift"])
    t.eq((_pie(ed), ed.js("document.getElementById('stat').textContent")), (False, s0), "壁のサイズ・配置パイは動かない")
    ku(ed, "U", ["Shift"])
    ku(ed, "Shift")
    ed.js("document.getElementById('errToast').style.display='none'; true")   # 素材を読んだ時の知らせがレーンに重なっている
    q = ed.js("window._dbgApp.lightLaneScreen(4,0)")   # R LASER の空き
    mv(ed, q["x"], q["y"])
    n = counts(ed)["lights"]
    sel = lambda: len(ed.js("window._dbgApp.edit().lightSel"))
    ed.click(q["x"], q["y"])   # 置く
    frames(ed, 2)
    ed.click(q["x"], q["y"])   # 選ぶ
    t.eq((counts(ed)["lights"] - n, sel()), (1, 1), "準備: 置いて選ぶ")
    press(ed, "Shift + D")
    t.eq(sel(), 0, "選択解除")
    ed.click(q["x"], q["y"])
    press(ed, "Shift + T")
    t.eq(counts(ed)["lights"], n, "削除")
    t.no_errors()


def test_mod_keys_nle(t):
    '''NLE の上: ロック・ソロ・ミュート・単独編集・カット・選択解除・削除・分割のパイが、修飾キーを付けた割り当てで効く。Shift+Tab・Shift+R は何もしない（前と同じ）'''
    ed = _open(t, "rich")
    s = ed.js("window._dbgApp.nleScreen(8)")
    x, y = s["x"], s["notes"][0] + s["laneH"] * 0.7
    mv(ed, x, y)
    st = lambda: ed.js("(n=>({lock:n.lock.length,solo:n.solo.length,mute:n.mute.length,clips:n.clips.length}))(window._dbgApp.nle())")
    base = st()
    for k, key in (("L", "lock"), ("S", "solo"), ("M", "mute")):
        press(ed, k)
        t.eq(st(), base, f"素の {k} では何もしない")
        press(ed, f"Shift + {k}")
        t.eq(st()[key], 1, f"Shift+{k}")
        press(ed, f"Shift + {k}")
        t.eq(st(), base, "もう一度で戻る")
    press(ed, "Shift + E")
    t.eq(ed.js("window._dbg.rt.buildProjectText().includes('\"editOnly\"')"), True, "単独編集")
    press(ed, "Shift + E")
    kd(ed, "Shift")
    kd(ed, "K", ["Shift"])
    t.eq(_pie(ed), True, "分割のパイ")
    ku(ed, "K", ["Shift"])
    ku(ed, "Shift")
    press(ed, "Shift + Tab")
    press(ed, "Shift + R")
    t.ok(ed.js("window._dbgApp.view()") == "nle" and not ed.js("window._dbgApp.nle().razor"), "Shift+Tab・Shift+R は何もしない")   # 見出しは NLE・打点・INFO を並べた形（打点の作業）＝画面は view() で見る
    ed.click(x, y)
    press(ed, "Shift + C")
    t.eq(st()["clips"], base["clips"] + 1, "Shift+C＝カット（拍 8 で 2 つに）")
    press(ed, "Ctrl + Z")
    ed.wait(0.1)
    mv(ed, x, y)
    ed.click(x, y)
    press(ed, "Shift + T")
    t.eq(st()["clips"], base["clips"] - 1, "Shift+T＝削除")
    t.no_errors()


def test_mod_key_aux_prev(t):
    '''「直前ノーツ表示」と同じキーを、ほかの操作に自分で割り当てた時は、そちらが優先（前からの決まり）'''
    ed = open_ed(t)
    ed.js("localStorage.setItem('bsnm_keymap',JSON.stringify({markerAdd:{k:'h',c:false,a:false,s:false}})); true")
    ed.wait(0.6)
    ed.reload(clear_storage=False)
    wait_until(ed, "window._dbgApp.state().camMode==='place'", label="起動")
    hover_off_grid(ed)
    press(ed, "H")
    t.eq((ed.js("window._dbgApp.aux().show"), len(ed.js("window._dbgApp.nle().markers"))), (True, 1), "H＝マーカー（直前ノーツ表示は変わらない）")
    t.no_errors()
