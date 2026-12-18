"""環境設定を開いている間のキー（2026-12-17・editor-app.js の settingsKey）。
以前は、開いたまま押したキーが裏の譜面に効き（Delete で選んだノーツが消える・Space で再生が始まる・Tab で裏の画面が切り替わる）、Esc では閉じなかった。
今は裏のショートカットを動かさず、Esc で閉じる（上に重なる画面・入力の取り消しが先）。再生のキーは、止めるだけ。キーはどれも本物の入力で押す。"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "e2e_edit"))
from cm_helpers import kd, ku, set_mode   # noqa: E402
from e2e_helpers import counts, state, wait_until   # noqa: E402
from edit_details_helpers import hover_nle, hover_pv   # noqa: E402
from edit_helpers import click_obj, hover_off_grid, open_ed, sel_keys   # noqa: E402
from misc_helpers import clean_prefs, click_in_view, click_sel, close_prefs, install_fake_fs, ls, open_prefs, prefs_tab   # noqa: E402
from project_helpers import fake   # noqa: E402
from test_prefs import _row_btn, _row_kbd   # noqa: E402

BG = "document.getElementById('settingsBg').style.display"
# 裏の様子（環境設定の中の操作では変わらない物）
BACK = """(()=>{ const A=window._dbgApp, s=A.state(); return JSON.stringify([s.cur,s.diff,s.counts,s.sel,s.undo,s.redo,s.lightMode,s.camMode,s.placeMode,s.brush,s.playing,
  A.view(),A.replay().pvMode,A.autoFlip().on,A.aux().show,A.dirty().lamp,document.getElementById('pie').style.display]); })()"""
KEYS = [("Delete",), ("Backspace",), (" ",), ("ArrowRight",), ("ArrowLeft",), ("2",), ("f",), ("g",), ("d",), ("a",), ("q",), ("h",), ("s",), ("w",), ("c",), ("r",), (".",), (",",),
        ("z", "ctrl"), ("x", "ctrl"), ("v", "ctrl"), ("e", "ctrl"), ("s", "ctrl"), ("o", "ctrl")]


def _closed(ed, label="環境設定が閉じる"):
    wait_until(ed, f"{BG}==='none'", timeout=5.0, label=label)


def _open_still(t, ed, label):
    ed.wait(0.1)
    t.eq(ed.js(BG), "flex", label)


def _press_all(t, ed, label):
    before = ed.js(BACK)
    for k in KEYS:
        ed.key(k[0], ctrl="ctrl" in k)
        now = ed.js(BACK)
        if not t.eq(now, before, f"{label}: {'+'.join(reversed(k))} で裏が変わらない"):
            before = now
    ed.wait(0.4)   # 少し待ってから動く物（イージング・クリックの続き）も無い
    t.eq(ed.js(BACK), before, f"{label}: 押し終わった後も裏は同じ")


def test_prefs_keys_stay_off_the_map(t):
    '''ノーツを選んで環境設定を開いたままキーを押しても、裏（3D・NLE・左上の窓）は何も変わらない。Esc で閉じ、閉じた後はいつもどおり Delete で消える'''
    ed = open_ed(t)
    install_fake_fs(ed)
    try:
        ed.key("a")
        n = counts(ed)["notes"]
        o = ed.js("window._dbgApp.objScreen().find(o=>o.kind==='note'&&o.inView)")
        click_obj(ed, beat=o["beat"], x=o["x"], y=o["y"])
        t.eq(len(sel_keys(ed)), 1, "準備: ノーツを 1 つ選んだ")
        for name, hover in (("3D", lambda: hover_off_grid(ed)), ("NLE", lambda: hover_nle(ed, 2)), ("左上の窓", lambda: hover_pv(ed))):
            hover()
            open_prefs(ed)
            _press_all(t, ed, name)
            _open_still(t, ed, f"{name}: ほかのキーでは閉じない")
            ed.key("Escape")
            _closed(ed, f"{name}: Esc で閉じる")
            t.eq((counts(ed)["notes"], len(sel_keys(ed))), (n, 1), f"{name}: 閉じた Esc は裏の選択も変えない")
        f = fake(ed)
        t.eq((len(f["saveCalls"]), len(f["openCalls"])), (0, 0), "Ctrl+S・Ctrl+O も動かない")
        hover_off_grid(ed)
        ed.key("Delete")
        wait_until(ed, f"window._dbgApp.state().counts.notes==={n - 1}", label="閉じた後は Delete が効く")
    finally:
        clean_prefs(ed)
    t.no_errors()


def test_prefs_play_key_only_stops(t):
    '''再生中に環境設定を開いた時: 再生のキー（Space）で止められる（始めはしない）。チェックの上の Space はチェックの切り替え。音量のスライダー・ボタンの上では止まる。ChroMapper モードも同じ'''
    playing = "window._dbgApp.state().playing"
    ed = open_ed(t)
    try:
        for mode in ("nlm", "cm"):
            set_mode(ed, mode)
            for where, sel in (("何も選んでいない", None), ("音量のスライダー", "#volM"), ("タブのボタン", "#settingsBox .setTab[data-tab=vol]")):
                hover_off_grid(ed)
                ed.key(" ")
                wait_until(ed, playing, label="再生が始まる")
                open_prefs(ed)
                prefs_tab(ed, "vol")
                ed.js("document.activeElement.blur()" if sel is None else f"document.querySelector({json.dumps(sel)}).focus()")
                t.eq(ed.js(playing), True, f"{mode}/{where}: 開いても鳴ったまま")
                ed.key(" ")
                wait_until(ed, f"!{playing}", timeout=5.0, label=f"{mode}/{where}: Space で止まる")
                ed.key(" ")
                ed.wait(0.3)
                t.eq(ed.js(playing), False, f"{mode}/{where}: もう一度押しても始まらない")
                ed.key("Escape")
                _closed(ed)
            hover_off_grid(ed)
            ed.key(" ")
            wait_until(ed, playing, label="再生が始まる")
            open_prefs(ed)
            prefs_tab(ed, "app")
            ed.js("(e=>{ e.scrollIntoView({block:'center'}); e.focus(); })(document.getElementById('keysCommon'))")
            was = ed.js("document.getElementById('keysCommon').checked")
            ed.key(" ")
            wait_until(ed, f"document.getElementById('keysCommon').checked!=={json.dumps(was)}", timeout=5.0, label=f"{mode}: チェックの上の Space はチェックの切り替え")
            t.eq(ed.js(playing), True, f"{mode}: その時は止めない")
            ed.js("document.activeElement.blur()")
            ed.key(" ")
            wait_until(ed, f"!{playing}", timeout=5.0, label="止まる")
            close_prefs(ed)
    finally:
        clean_prefs(ed)
    t.no_errors()


def test_prefs_esc_order(t):
    '''Esc は一番上の物から: 数値の手入力の取り消し・ショートカットのキー待ちの取り消し・上に重なる言語パックの画面 → 環境設定。押しっぱなしの Esc では続けて閉じない。キー待ちのまま閉じたら、次のキーは割り当てない'''
    L = "直前ノーツ表示 切替"
    ed = open_ed(t)
    try:
        hover_off_grid(ed)
        open_prefs(ed)
        prefs_tab(ed, "cam")
        p = ed.still("document.getElementById('rotVal')")
        ed.click(p["x"], p["y"]); ed.click(p["x"], p["y"], count=2)
        wait_until(ed, "!!document.querySelector('#rotVal input')", label="数値の手入力")
        ed.key("a", ctrl=True)
        ed.key("7")
        ed.key("Escape")
        wait_until(ed, "!document.querySelector('#rotVal input')", label="手入力の取り消し")
        _open_still(t, ed, "手入力の Esc では閉じない")
        t.eq(ed.js("[document.getElementById('rotVal').textContent,document.getElementById('rotSpd').value]"), ["100", "100"], "値は元のまま")
        ed.js("document.getElementById('zoomAtSel').focus()")
        ed.key(" ")
        wait_until(ed, "document.getElementById('zoomAtSel').matches(':open')", label="選択欄を開く")
        ed.key("Escape")
        wait_until(ed, "!document.getElementById('zoomAtSel').matches(':open')", label="選択欄の一覧が閉じる")
        _open_still(t, ed, "選択欄の一覧を閉じる Esc では閉じない")
        prefs_tab(ed, "keys")
        b = _row_btn(ed, L)
        ed.click(b["x"], b["y"])
        wait_until(ed, "[...document.querySelectorAll('#keyEditBody kbd')].some(k=>k.textContent==='キーを押す…')", label="キー待ち")
        ed.key("Escape")
        wait_until(ed, "![...document.querySelectorAll('#keyEditBody kbd')].some(k=>k.textContent==='キーを押す…')", label="キー待ちの取り消し")
        _open_still(t, ed, "キー待ちの Esc では閉じない")
        prefs_tab(ed, "app")
        click_in_view(ed, "#langPackBtn", "言語パック…")
        wait_until(ed, "!!document.querySelector('#dirtyDlg[data-dlg=langpack]')", label="言語パックの画面")
        kd(ed, "Escape")
        wait_until(ed, "!document.querySelector('#dirtyDlg[data-dlg=langpack]')", label="言語パックの画面が先に閉じる")
        kd(ed, "Escape", repeat=True)
        _open_still(t, ed, "押しっぱなしの Esc では、続けて環境設定まで閉じない")
        ku(ed, "Escape")
        prefs_tab(ed, "keys")
        b = _row_btn(ed, L)
        ed.click(b["x"], b["y"])
        wait_until(ed, "[...document.querySelectorAll('#keyEditBody kbd')].some(k=>k.textContent==='キーを押す…')", label="もう一度キー待ち")
        close_prefs(ed)
        hover_off_grid(ed)
        ed.key("j")
        ed.wait(0.2)
        t.eq(ls(ed, "bsnm_keymap"), None, "キー待ちのまま閉じたら、次のキーを割り当てない")
        open_prefs(ed)
        prefs_tab(ed, "keys")
        t.eq(_row_kbd(ed, L)["text"], "H", "割り当ては元のまま")
        ed.key("Escape")
        _closed(ed)
    finally:
        clean_prefs(ed)
    t.no_errors()


def test_prefs_keys_inside(t):
    '''環境設定の中のキーは今までどおり: スライダー・選択欄は矢印キーで動く・Enter でボタンを押せる。Tab は中だけを回る（端で折り返す）・裏の画面は切り替わらない。裏の物は ChroMapper モードのキーでも変わらない'''
    here = "(e=>e&&e.closest('#settingsBox')?(e.id||e.dataset.tab||e.name||e.tagName):null)(document.activeElement)"
    ed = open_ed(t)
    try:
        hover_off_grid(ed)
        open_prefs(ed)
        prefs_tab(ed, "cam")
        before = ed.js(BACK)
        ed.js("document.activeElement.blur()")
        ed.key("Tab")
        t.eq(ed.js(here), "app", "Tab: 最初のタブのボタンへ")
        seen = []
        for _ in range(40):
            ed.key("Tab")
            seen.append(ed.js(here))
            if seen[-1] == "app":
                break
        t.ok(None not in seen and seen[-1] == "app" and {"rotSpd", "zoomAtSel", "invert3DScroll", "settingsReset", "settingsClose"} <= set(seen), f"Tab: 中だけを一回りする: {seen}")
        ed.key("Tab", shift=True)
        t.eq(ed.js(here), "settingsClose", "Shift+Tab: 先頭から最後へ")
        t.eq(ed.js(BACK), before, "裏の画面は切り替わらない")
        ed.js("document.getElementById('rotSpd').focus()")
        ed.key("ArrowRight")
        wait_until(ed, "document.getElementById('rotSpd').value==='101'", timeout=5.0, label="スライダーの矢印キー")
        ed.js("document.getElementById('zoomAtSel').focus()")
        ed.key("ArrowDown")
        wait_until(ed, "document.getElementById('zoomAtSel').value==='head'", timeout=5.0, label="選択欄の矢印キー")
        t.eq(ed.js(BACK), before, "再生位置は動かない")
        ed.js("document.querySelector('#settingsBox .setTab[data-tab=vol]').focus()")
        kd(ed, "Enter"); ed.call("Input.dispatchKeyEvent", type="char", text="\r"); ku(ed, "Enter")
        wait_until(ed, "document.querySelector('#settingsBox .setPanel.on').dataset.panel==='vol'", timeout=5.0, label="Enter でボタンを押せる")
        close_prefs(ed)
        set_mode(ed, "cm")
        hover_off_grid(ed)
        open_prefs(ed)
        before = ed.js(BACK)
        cam = ed.js("window._dbgApp.op().camMem")
        for k in ("W", "A", "S", "D", "1", "2", "3", "5", "X", "Delete", "F5", "F6"):
            kd(ed, k); ku(ed, k)
        kd(ed, "F7", ("Ctrl",)); ku(ed, "F7", ("Ctrl",))
        ed.wait(0.4)
        t.eq((ed.js(BACK), ed.js("window._dbgApp.op().camMem"), ed.js("window._dbgApp.op().delTool")), (before, cam, False), "ChroMapper モードのキーも裏に効かない")
        ed.key("Escape")
        _closed(ed)
    finally:
        clean_prefs(ed)
    t.no_errors()


def test_error_toast_is_red(t):
    '''失敗の知らせは、成功の知らせ（緑）を出した直後でも赤で出る・次の成功はまた緑'''
    ed = t.fresh()
    col = lambda: ed.js("getComputedStyle(document.getElementById('errToast')).borderTopColor")
    ed.js("window._dbg.rt.showOk('できた'); true")
    green = col()
    ed.js("window._dbg.rt.showErr('しっぱい'); true")
    red = col()
    ed.js("window._dbg.rt.showOk('できた'); true")
    t.eq((green, red, col()), ("rgb(86, 255, 193)", "rgb(255, 77, 94)", "rgb(86, 255, 193)"), "枠の色")
