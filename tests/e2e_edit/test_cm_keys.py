"""ChroMapper モードのキー（js/input/cm-keys.js・cm-input.js）を、本物のキー入力で 1 つずつ確かめる。モードの切り替え・設定は tests/e2e_misc/test_op_mode.py、
マウス・ホイール・カメラは test_cm_mouse.py。

素材 basic: ノーツは全部↓（赤: 拍1・3 / 青: 拍2・3）…拍5より後は空き。向き: 0↑ 1↓ 2← 3→ 4↖ 5↗ 6↙ 7↘ 8ドット。"""
import time

from cm_helpers import cell_xy, kd, ku, m_click, m_wheel, op, open_cm, press, set_mode
from e2e_helpers import counts, notes_at, state, wait_until
from edit_helpers import frames, light_at, lights, mv, note_keys, notes, objs, off_grid, open_ed, to_light_mode

B0 = 6   # 置く拍（素材のノーツより後）


def _brush(ed):
    b = state(ed)["brush"]
    return b["type"], b["c"], b["d"]


def _on3d(ed):
    """マウスを 3D のマスの上へ（キーの効き先）"""
    mv(ed, *cell_xy(ed, 0, 2))


def _goto(ed, beat):
    """G で拍の数字を入れて移動する"""
    press(ed, "G")
    wait_until(ed, "!!document.querySelector('#dirtyDlg[data-dlg=goBeat]')", label="拍の入力")
    ed.call("Input.insertText", text=str(beat))   # 開いた時は全部選ばれている＝打てば置き換わる
    press(ed, "Enter")
    wait_until(ed, f"Math.abs(window._dbgApp.state().cur-({beat}))<1e-9&&!window._dbgApp.cam().anim", label=f"拍 {beat} へ")
    frames(ed, 3)


def _place(ed, x, y, keys=""):
    for k in keys.split():
        press(ed, k)
    m_click(ed, *cell_xy(ed, x, y))
    frames(ed, 2)


def _select(ed, *cells):
    for x, y in cells:
        m_click(ed, *cell_xy(ed, x, y), mods=["Shift"])
    frames(ed, 2)


def _hide_toast(ed):
    """素材を読んだ時の知らせ（3D ビューの下の真ん中に 4 秒出る）を消す＝ライトのレーンの上に重なっている"""
    ed.js("document.getElementById('errToast').style.display='none'; true")


def _stat(ed):
    return ed.js("document.getElementById('stat').textContent")


# ---------------------------------------------------------------- 向き・ブラシ
def test_cm_direction_keys(t):
    '''W/A/S/D＝向き・F＝ドット・テンキー 8/4/2/6 と 7/9/1/3・5。テンキーの数字はブラシ・難易度と混ざらない（NumLock を切っていても同じ）'''
    ed = open_cm(t)
    _on3d(ed)
    for k, d in (("W", 0), ("A", 2), ("S", 1), ("D", 3), ("F", 8), ("Num8", 0), ("Num4", 2), ("Num2", 1), ("Num6", 3), ("Num7", 4), ("Num9", 5), ("Num1", 6), ("Num3", 7), ("Num5", 8)):
        press(ed, k)
        t.eq(_brush(ed), ("note", 0, d), f"{k} の向き")
    press(ed, "Num0")
    t.eq((_brush(ed)[1:], state(ed)["diff"]), ((0, 8), "HardStandard.dat"), "割り当ての無いテンキーは何もしない")
    # NumLock を切った時＝e.key が Home 等になる。曲の頭へ飛ばずに向きになる
    ed.call("Input.dispatchKeyEvent", type="rawKeyDown", key="Home", code="Numpad7", windowsVirtualKeyCode=36, modifiers=0, isKeypad=True)
    ed.call("Input.dispatchKeyEvent", type="keyUp", key="Home", code="Numpad7", windowsVirtualKeyCode=36, modifiers=0, isKeypad=True)
    t.eq(_brush(ed)[2], 4, "NumLock を切ったテンキーの 7")
    t.no_errors()


def test_cm_direction_diagonal(t):
    '''2 つ同時＝斜め。離す時は 0.3 秒の猶予（その間に両方離せば斜めのまま）・1 つを押し続ければその向き。3D の外（NLE）では向きのキーは動かない'''
    ed = open_cm(t)
    _on3d(ed)
    for a, b, d in (("W", "A", 4), ("W", "D", 5), ("S", "A", 6), ("D", "S", 7)):
        kd(ed, a)
        kd(ed, b)
        t.eq(_brush(ed)[2], d, f"{a}+{b}")
        ku(ed, a)
        ku(ed, b)
        time.sleep(0.45)
        frames(ed, 2)
        t.eq(_brush(ed)[2], d, f"{a}+{b} をほぼ同時に離す＝斜めのまま")
    kd(ed, "W")
    kd(ed, "D")
    ku(ed, "W")
    t.eq(_brush(ed)[2], 5, "1 つ離した直後はまだ斜め")
    wait_until(ed, "window._dbgApp.state().brush.d===3", timeout=3, label="押し続けた方の向き")
    ku(ed, "D")
    # 押しっぱなしのまま窓から離れた（blur）＝忘れる
    kd(ed, "W")
    ed.js("dispatchEvent(new Event('blur')); true")
    t.eq(op(ed)["input"]["held"], [], "窓を離れたら押しっぱなしを忘れる")
    ku(ed, "W")
    # NLE の上では NLE のキー（S＝ソロ など）
    d0 = _brush(ed)
    p = ed.js("(r=>({x:r.left+r.width*0.6,y:r.top+r.height*0.4}))(document.getElementById('ndcv').getBoundingClientRect())")
    mv(ed, p["x"], p["y"])
    press(ed, "D")
    press(ed, "W")
    t.eq(_brush(ed), d0, "NLE の上では向きを変えない")
    t.no_errors()


def test_cm_brush_keys_and_difficulty(t):
    '''3D の上: 1 赤・2 青・3 ボム・4 壁・5 消す道具（もう一度・ほかのブラシ・Esc でやめる）。難易度は 3D の上では Ctrl+1〜5、NLE の上では 1〜5'''
    ed = open_cm(t, "rich")
    _on3d(ed)
    for k, want in (("2", ("note", 1)), ("1", ("note", 0)), ("3", ("bomb", 0)), ("4", ("wall", 0)), ("1", ("note", 0))):
        press(ed, k)
        t.eq(_brush(ed)[:2], want, f"{k} のブラシ")
    t.eq(state(ed)["diff"], "HardStandard.dat", "素の数字では難易度は変わらない")
    press(ed, "Alt + Q")
    t.eq(_brush(ed)[:2], ("note", 1), "Alt+Q＝赤青の切り替え")
    for off in ("5", "2", "W", "Escape"):
        press(ed, "5")
        t.eq((op(ed)["delTool"], ed.js("getComputedStyle(document.getElementById('delToolInd')).display")), (True, "block"), "5＝消す道具（印が出る）")
        t.ok("5" in ed.js("document.getElementById('delToolInd').textContent"), "印に今のキー")
        press(ed, off)
        t.eq(op(ed)["delTool"], False, f"{off} でやめる")
    t.eq(state(ed)["placeMode"], True, "Esc でブラシは手放さない")
    press(ed, "Ctrl + 4")
    wait_until(ed, "window._dbgApp.state().diff==='ExpertStandard.dat'", label="Ctrl+4＝Expert")
    p = ed.js("(r=>({x:r.left+r.width*0.6,y:r.top+r.height*0.4}))(document.getElementById('ndcv').getBoundingClientRect())")
    mv(ed, p["x"], p["y"])
    press(ed, "3")
    wait_until(ed, "window._dbgApp.state().diff==='HardStandard.dat'", label="NLE の上では素の 3＝Hard")
    t.eq(_brush(ed)[:2], ("note", 1), "ブラシはそのまま")
    t.no_errors()


def test_cm_moved_keys(t):
    '''NLM の操作の移し先: E＝配置パイ・R＝壁のサイズ・Shift+Q／E＝90°・Shift+G＝置いたら反転・H＝直前ノーツ・Q＝配置／カメラ固定・Shift+J＝定位置・Tab＝NOTES⇄LIGHTING'''
    ed = open_cm(t)
    _on3d(ed)
    kd(ed, "E")
    t.eq(ed.js("document.getElementById('pie').style.display"), "block", "E を押している間は配置パイ")
    ku(ed, "E")
    t.eq(ed.js("document.getElementById('pie').style.display"), "none", "離すと閉じる")
    press(ed, "R")
    t.eq(_stat(ed), "R: 壁を選択してから", "R＝壁のサイズ（案内のキーも今の割り当て）")
    press(ed, "W")
    press(ed, "Shift + E")
    t.eq(_brush(ed)[2], 3, "Shift+E＝時計回りに 90°")
    press(ed, "Shift + Q")
    t.eq(_brush(ed)[2], 0, "Shift+Q＝反時計回りに 90°")
    t.eq(ed.js("window._dbgApp.autoFlip().on"), False, "置いたら反転は初めオフ")
    press(ed, "Shift + G")
    t.eq(ed.js("window._dbgApp.autoFlip().on"), True, "Shift+G＝入")
    press(ed, "Shift + G")
    press(ed, "H")
    t.eq(ed.js("window._dbgApp.aux().show"), False, "H＝直前ノーツ表示")
    press(ed, "H")
    pos = lambda: [round(v, 5) for v in ed.js("window._dbgApp.cam()")["pos"]]
    cam0 = pos()
    press(ed, "Q")
    t.eq(state(ed)["camMode"], "edit", "Q＝カメラ固定モード")
    press(ed, "Q")
    press(ed, "Shift + J")
    t.eq(pos(), cam0, "Shift+J＝定位置")
    _on3d(ed)
    press(ed, "Tab")
    t.eq(state(ed)["lightMode"], True, "Tab＝LIGHTING")
    press(ed, "Escape")
    t.eq(state(ed)["lightMode"], True, "Esc では画面を切り替えない")
    t.no_errors()


# ---------------------------------------------------------------- 分割・時間・再生
def test_cm_snap_keys(t):
    '''分割は 1/1 から。X を短く押す＝A/B の入れ替え（それぞれ覚える）・押し続ける＝パイ。押しっぱなしの repeat では入れ替わり続けない'''
    ed = open_cm(t)
    _on3d(ed)
    t.eq(op(ed)["snap"], 1, "初めは 1/1")
    press(ed, "X")
    t.eq(op(ed)["snap"], 4, "B＝1/4")
    xy = cell_xy(ed, 0, 2)
    m_wheel(ed, *xy, True, ["Ctrl"])
    t.eq(op(ed)["snap"], 8, "Ctrl+ホイール＝2 倍")
    press(ed, "X")
    press(ed, "X")
    t.eq((op(ed)["snap"], op(ed)["cmSnap"]), (8, {"a": 1, "b": 8, "i": 1}), "入れ替えて戻すと 1/8 のまま")
    kd(ed, "X")
    kd(ed, "X", repeat=True)
    wait_until(ed, "document.getElementById('pie').style.display==='block'", timeout=3, label="押し続けるとパイ")
    kd(ed, "X", repeat=True)
    c = ed.js("(r=>({x:r.left,y:r.top}))(document.getElementById('pie').getBoundingClientRect())")
    mv(ed, c["x"], c["y"] - 70)   # 真上＝1/1
    ku(ed, "X")
    t.eq(op(ed)["snap"], 1, "パイで選んだ分割")
    t.eq(ed.js("document.getElementById('tbSnapLabel').textContent"), "1/1", "道具の表示")
    t.no_errors()


def test_cm_time_keys(t):
    '''. , と → ←＝1 刻み・; と Home＝先頭・End＝曲末・G＝拍の数字で移動（Esc でやめる・入力の間はショートカットが動かない）・J＝ヘッドへ'''
    ed = open_cm(t)
    _on3d(ed)
    cur = lambda: round(state(ed)["cur"], 6)
    for k, want in ((".", 1), ("→", 2), (",", 1), ("←", 0), (",", 0)):
        press(ed, k)
        t.eq(cur(), want, f"{k} の後の拍")
    press(ed, "End")
    wait_until(ed, "window._dbgApp.state().cur>20&&!window._dbgApp.cam().anim", label="End＝曲末")
    press(ed, ";")
    wait_until(ed, "window._dbgApp.state().cur===0&&!window._dbgApp.cam().anim", label=";＝先頭")
    press(ed, "End")
    wait_until(ed, "window._dbgApp.state().cur>20&&!window._dbgApp.cam().anim", label="End")
    press(ed, "Home")
    wait_until(ed, "window._dbgApp.state().cur===0&&!window._dbgApp.cam().anim", label="Home＝先頭")
    _goto(ed, 6.5)
    t.eq(cur(), 6.5, "G＝拍 6.5")
    br, n = _brush(ed), counts(ed)["notes"]
    press(ed, "G")
    wait_until(ed, "document.activeElement&&document.activeElement.id==='goBeatInp'", label="入力の欄")
    for k in ("W", "M", "5", "X", "Space", "Delete"):
        press(ed, k)
    press(ed, "Escape")
    wait_until(ed, "!document.querySelector('#dirtyDlg')", label="Esc でやめる")
    t.eq((cur(), _brush(ed), counts(ed)["notes"], op(ed)["delTool"], state(ed)["playing"], op(ed)["snap"]), (6.5, br, n, False, False, 1), "入力の間は何も動かない")
    press(ed, "J")
    t.eq(cur(), 6.5, "J は再生位置を動かさない")
    t.no_errors()


def test_cm_markers(t):
    '''B＝ブックマーク（NLM のマーカー）・[ ]＝前・次（3D の上でも NLE の上でも）'''
    ed = open_cm(t)
    _on3d(ed)
    for b in (2, 8):
        _goto(ed, b)
        _on3d(ed)
        press(ed, "B")
    t.eq(ed.js("window._dbgApp.nle().markers.map(m=>m.beat)"), [2, 8], "マーカー")
    press(ed, "[")
    wait_until(ed, "window._dbgApp.state().cur===2", label="[＝前へ")
    press(ed, "]")
    wait_until(ed, "window._dbgApp.state().cur===8", label="]＝次へ")
    t.no_errors()


def test_cm_play_stop(t):
    '''Space＝再生・停止（止めた位置は今の分割へそろう）・0.3 秒以上押して離すと始めた位置へ戻る・曲の終わりで止まる（頭から繰り返さない）・終わりからは始めない'''
    ed = open_cm(t)
    _on3d(ed)
    _goto(ed, 3)
    press(ed, "Space")
    wait_until(ed, "window._dbgApp.state().playing&&window._dbgApp.state().cur>3.6", label="再生が進む")
    press(ed, "Space")
    t.eq((state(ed)["playing"], state(ed)["cur"] % 1), (False, 0), "止めた位置は 1/1 の上")
    _goto(ed, 3)
    kd(ed, "Space")
    for _ in range(3):
        kd(ed, "Space", repeat=True)   # 押しっぱなしの repeat では止まらない
    wait_until(ed, "window._dbgApp.state().playing&&window._dbgApp.state().cur>3.7", label="押している間は再生")
    ku(ed, "Space")
    t.eq((state(ed)["playing"], state(ed)["cur"]), (False, 3), "長く押して離す＝始めた位置へ")
    press(ed, "Space")
    t.eq(state(ed)["playing"], True, "短く押しただけなら続く")
    press(ed, "Space")
    # 曲の終わり
    press(ed, "End")
    wait_until(ed, "window._dbgApp.state().cur>20&&!window._dbgApp.cam().anim", label="End＝曲末")
    end = state(ed)["cur"]
    _goto(ed, int(end) - 1)
    press(ed, "Space")
    wait_until(ed, "!window._dbgApp.state().playing", timeout=10, label="曲の終わりで止まる")
    t.ok(state(ed)["cur"] > end - 0.2, f"頭へ戻らない: {state(ed)['cur']}（終わり {end}）")
    press(ed, "Space")
    t.eq(state(ed)["playing"], False, "終わりからは始めない")
    t.ok("曲の終わり" in _stat(ed) and ";" in _stat(ed), f"知らせ: {_stat(ed)}")
    t.no_errors()


# ---------------------------------------------------------------- 選んだ物の操作
def test_cm_move_keys(t):
    '''Ctrl+矢印＝マス・Shift+↑↓＝時間（今の分割）。盤の端・拍 0 で止まる・Undo 1 回で戻る・Ctrl+Y と Ctrl+Shift+Z＝やり直し・Ctrl+A＝選択解除'''
    ed = open_cm(t)
    _goto(ed, B0)
    _place(ed, 1, 1, "1 W")
    _select(ed, (1, 1))
    t.eq(state(ed)["sel"], 1, "Shift+クリックで選ぶ")
    base = note_keys(ed)
    at = lambda: sorted((n["beat"], n["x"], n["y"]) for n in notes(ed) if n["beat"] >= 5)
    for k, want in (("Ctrl + →", (6, 2, 1)), ("Ctrl + ↑", (6, 2, 2)), ("Ctrl + ↑", (6, 2, 2)), ("Ctrl + ←", (6, 1, 2)), ("Ctrl + ↓", (6, 1, 1)), ("Shift + ↑", (7, 1, 1)), ("Shift + ↓", (6, 1, 1))):
        press(ed, k)
        t.eq(at(), [want], k)
    u = state(ed)["undo"]
    press(ed, "Ctrl + ←")
    press(ed, "Ctrl + ←")   # 端＝動かない＝履歴も積まない
    t.eq((at(), state(ed)["undo"] - u), ([(6, 0, 1)], 1), "端で止まる")
    press(ed, "Ctrl + Z")
    t.eq(note_keys(ed), base, "Undo 1 回")
    press(ed, "Ctrl + Y")
    t.eq(at(), [(6, 0, 1)], "Ctrl+Y")
    press(ed, "Ctrl + Z")
    press(ed, "Ctrl + Shift + Z")
    t.eq(at(), [(6, 0, 1)], "Ctrl+Shift+Z")
    press(ed, "Ctrl + A")
    t.eq(state(ed)["sel"], 0, "Ctrl+A＝選択解除")
    press(ed, "Ctrl + →")
    t.eq((at(), "選択してから" in _stat(ed)), ([(6, 0, 1)], True), "選んでいなければ動かない")
    t.no_errors()


def test_cm_mirror_keys(t):
    '''M＝左右反転（位置・色・向き）・Shift+M＝色だけ・Alt+M＝時間の反転。どれも Undo 1 回。つながったアークも合う（同じ向き・同じ色のまま）'''
    ed = open_cm(t)
    _goto(ed, B0)
    _place(ed, 0, 0, "1 S A")
    _goto(ed, 7)
    _place(ed, 1, 2, "W")
    _goto(ed, B0)
    _select(ed, (0, 0))
    press(ed, "Ctrl + Shift + Z")   # やり直す物は無い＝何も起きない
    far = ed.js("window._dbgApp.objScreen().find(o=>o.kind==='note'&&o.beat===7)")
    m_click(ed, far["sx"], far["sy"], mods=["Shift"])
    t.eq(state(ed)["sel"], 2, "2 つ選ぶ")
    press(ed, "V")
    t.eq(counts(ed)["arcs"], 1, "V＝アーク")
    press(ed, "Ctrl + A")
    _select(ed, (0, 0))
    m_click(ed, far["sx"], far["sy"], mods=["Shift"])
    t.eq(state(ed)["sel"], 2, "ノーツ 2 つ")
    get = lambda: (sorted((n["beat"], n["x"], n["y"], n["c"], n["d"]) for n in notes(ed) if n["beat"] >= 6),
                   [(a["b"], a["x"], a["y"], a["d"], a["tb"], a["tx"], a["ty"], a["tc"], a["c"]) for a in objs(ed)["arcs"]])
    base = get()
    t.eq(base, ([(6, 0, 0, 0, 2), (7, 1, 2, 0, 0)], [(6, 0, 0, 2, 7, 1, 2, 0, 0)]), "準備")
    u = state(ed)["undo"]
    press(ed, "M")
    t.eq(get(), ([(6, 3, 0, 1, 3), (7, 2, 2, 1, 0)], [(6, 3, 0, 3, 7, 2, 2, 0, 1)]), "M")
    press(ed, "Ctrl + Z")
    t.eq((get(), state(ed)["undo"]), (base, u), "Undo 1 回")
    press(ed, "Shift + M")
    t.eq(get(), ([(6, 0, 0, 1, 2), (7, 1, 2, 1, 0)], [(6, 0, 0, 2, 7, 1, 2, 0, 1)]), "Shift+M")
    press(ed, "Ctrl + Z")
    press(ed, "Alt + M")
    t.eq(get(), ([(6, 1, 2, 0, 0), (7, 0, 0, 0, 2)], [(6, 1, 2, 0, 7, 0, 0, 2, 0)]), "Alt+M（アークの頭と尾も入れ替わる）")
    press(ed, "Ctrl + Z")
    t.eq((get(), state(ed)["undo"]), (base, u), "Undo 1 回")
    press(ed, "C")
    t.eq(counts(ed)["chains"], 1, "C＝チェーン")
    t.no_errors()


def test_cm_delete_and_clipboard(t):
    '''Delete・Backspace＝消す。Ctrl+C→Ctrl+V＝再生ヘッドの拍へ貼ってその場で決まる。Ctrl+Shift+V＝貼る範囲に前からある物を消して貼る（Undo 1 回）。Ctrl+X＝カット'''
    ed = open_cm(t)
    _goto(ed, B0)
    _place(ed, 0, 0, "1 W")
    _place(ed, 2, 1, "2 S")
    _select(ed, (0, 0), (2, 1))
    press(ed, "Ctrl + C")
    _goto(ed, 8)
    _place(ed, 3, 2, "1 F")
    _on3d(ed)
    base = note_keys(ed)
    press(ed, "Ctrl + V")
    t.eq((notes_at(ed, 8), state(ed)["sel"]), ([{"x": 3, "y": 2, "c": 0, "d": 8}, {"x": 0, "y": 0, "c": 0, "d": 0}, {"x": 2, "y": 1, "c": 1, "d": 1}], 2), "貼り付け（前の物は残る・貼った物は選択中）")
    mv(ed, *cell_xy(ed, 1, 1))
    frames(ed, 3)
    t.eq(len(notes_at(ed, 8)), 3, "マウスに付いてこない")
    press(ed, "Ctrl + Z")
    t.eq(note_keys(ed), base, "Undo")
    u = state(ed)["undo"]
    press(ed, "Ctrl + Shift + V")
    t.eq((notes_at(ed, 8), state(ed)["undo"] - u), ([{"x": 0, "y": 0, "c": 0, "d": 0}, {"x": 2, "y": 1, "c": 1, "d": 1}], 1), "上書き貼り付け")
    press(ed, "Ctrl + Z")
    t.eq(note_keys(ed), base, "Undo 1 回で消した物も戻る")
    for k in ("Delete", "Backspace", "Ctrl + X"):
        _goto(ed, B0)
        press(ed, "Ctrl + A")
        _select(ed, (0, 0), (2, 1))
        press(ed, k)
        t.eq(notes_at(ed, B0), [], f"{k}＝消す")
        press(ed, "Ctrl + Z")
        t.eq(len(notes_at(ed, B0)), 2, "Undo")
    t.no_errors()


# ---------------------------------------------------------------- LIGHTING
def test_cm_light_keys(t):
    '''LIGHTING: W オン・A フラッシュ・S オフ・D フェード・C トランジション・1/2/3 色。Z＝押している間は値 0・X＝半分（分割は入れ替わらない）・4 と 5 で難易度は変わらない'''
    ed = open_cm(t, "rich")
    to_light_mode(ed)
    _on = lambda: mv(ed, *(lambda p: (p["x"], p["y"]))(ed.js("window._dbgApp.lightLaneScreen(4,0)")))
    _on()
    for k, b in (("A", 2), ("S", 0), ("D", 3), ("C", 4), ("W", 1)):
        press(ed, k)
        t.eq(op(ed)["light"]["behav"], b, f"{k} の動作")
    for k, b in (("2", 0), ("3", 8), ("1", 4)):
        press(ed, k)
        t.eq(op(ed)["light"]["base"], b, f"{k} の色")
    press(ed, "Alt + Q")
    t.eq(op(ed)["light"]["base"], 0, "Alt+Q＝赤⇄青")
    press(ed, "Alt + Q")
    press(ed, "4")
    t.eq((op(ed)["light"]["base"], state(ed)["diff"], state(ed)["brush"]["type"]), (4, "HardStandard.dat", "note"), "4 は何もしない")
    _goto(ed, 5)
    _hide_toast(ed)
    snap = op(ed)["snap"]
    got = []
    for li, hold in ((4, None), (6, "X"), (7, "Z")):
        q = ed.js(f"window._dbgApp.lightLaneScreen({li},5)")
        mv(ed, q["x"], q["y"])
        if hold:
            kd(ed, hold)
        m_click(ed, q["x"], q["y"])
        if hold:
            t.eq(op(ed)["lightMul"], {"X": 0.5, "Z": 0}[hold], f"{hold} を押している間")
            ku(ed, hold)
        got.append(light_at(ed, li, 5)["f"])
    t.eq(got, [1, 0.5, 0], "値")
    t.eq((op(ed)["lightMul"], op(ed)["snap"]), (1, snap), "離せば戻る・分割は変わらない")
    i0 = light_at(ed, 4, 5)["i"]
    q = ed.js("window._dbgApp.lightLaneScreen(4,5)")
    mv(ed, q["x"], q["y"])
    press(ed, "2")
    t.eq((op(ed)["light"]["base"], light_at(ed, 4, 5)["i"]), (0, i0), "マウスの下のライトの色は変えない（ブラシだけ）")
    t.no_errors()


def test_cm_light_flip_and_move(t):
    '''LIGHTING: Shift+クリックで選び、M＝左右（L⇄R レーザー）と色・Shift+M＝色だけ・Ctrl+→＝同じ種類の隣のレーンへ・Shift+↑＝時間・Ctrl+A。どれも Undo 1 回'''
    ed = open_cm(t, "rich")
    to_light_mode(ed)
    _goto(ed, 5)
    _hide_toast(ed)
    q = ed.js("window._dbgApp.lightLaneScreen(4,5)")   # R LASER
    mv(ed, q["x"], q["y"])
    press(ed, "W")
    press(ed, "1")
    m_click(ed, q["x"], q["y"])
    m_click(ed, q["x"], q["y"], mods=["Shift"])
    t.eq(len(ed.js("window._dbgApp.edit().lightSel")), 1, "選ぶ")
    at = lambda: sorted((e["beat"], e["et"], e["i"]) for e in lights(ed) if 4.9 < e["beat"] < 7)
    t.eq(at(), [(5, 3, 5)], "置いたライト（R LASER・赤のオン）")
    for k, want in (("M", (5, 2, 1)), ("Shift + M", (5, 3, 1)), ("Ctrl + →", (5, 2, 5)), ("Ctrl + ←", (5, 4, 5)), ("Shift + ↑", (6, 3, 5))):
        press(ed, k)
        t.eq(at(), [want], k)
        press(ed, "Ctrl + Z")
        t.eq(at(), [(5, 3, 5)], f"{k} の Undo")
    t.no_errors()


# ---------------------------------------------------------------- そのほか
def test_cm_mutes_and_fkeys(t):
    '''Alt+F1＝ノーツの音・Alt+F2＝メトロノームの入/切。F5〜F8 はブラウザの読み直し等をさせず、Ctrl+F5 で覚えた視点を F5 で呼ぶ（入力の欄・画面を開いている間も F5 は止める）'''
    ed = open_cm(t)
    _on3d(ed)
    press(ed, "Alt + F1")
    t.eq((op(ed)["hitMuted"], ed.js("window._dbgApp.vol().notes")), (True, 0), "ノーツの音を消す")
    press(ed, "Alt + F1")
    t.ok(ed.js("window._dbgApp.vol().notes") > 0, "戻す（音量の設定はそのまま）")
    m0 = ed.js("document.getElementById('vmMetroBtn').classList.contains('on')")
    press(ed, "Alt + F2")
    t.eq(ed.js("document.getElementById('vmMetroBtn').classList.contains('on')"), not m0, "メトロノーム")
    ed.js("window.__pd=[]; addEventListener('keydown',e=>{ if(/^F\\d/.test(e.key)) __pd.push([e.key,e.defaultPrevented]); },true); true")
    ed.js("window.__kept=1; true")
    cam0 = ed.js("window._dbgApp.cam()")
    press(ed, "F6")
    t.eq((op(ed)["camFree"], "まだ覚えていません" in _stat(ed)), (False, True), "覚えていない視点（動かない）")
    press(ed, "Ctrl + F5")
    press(ed, "Q")
    press(ed, "Q")
    m_wheel(ed, *off_xy(ed), True, held="right")   # 視点を変える（右ボタン＋ホイール＝ズーム）
    t.ok(ed.js("window._dbgApp.cam()")["pos"] != cam0["pos"], "視点が変わった")
    press(ed, "F5")
    got = ed.js("window._dbgApp.cam()")
    t.ok(all(abs(a - b) < 1e-3 for a, b in zip(got["pos"] + got["tgt"], cam0["pos"] + cam0["tgt"])), "F5＝覚えた視点")
    press(ed, "Ctrl + Shift + F8")
    t.eq(op(ed)["camMem"], [True, False, False, False, False, False, False, True], "Shift＝別の 4 つ")
    press(ed, "G")
    wait_until(ed, "document.activeElement&&document.activeElement.id==='goBeatInp'", label="入力の欄")
    press(ed, "F5")
    press(ed, "Escape")
    t.eq((ed.js("window.__kept"), ed.js("__pd.every(x=>x[1])")), (1, True), "F5〜F8 の既定の動作は全部止めた（ページは読み直していない）")
    set_mode(ed, "nlm")
    ed.js("__pd.length=0; true")
    press(ed, "F7")
    t.eq(ed.js("__pd"), [["F7", False]], "NLM オリジナルモードでは触らない")
    t.no_errors()


def off_xy(ed):
    p = off_grid(ed)
    return p["x"], p["y"]


def test_cm_alt_focus(t):
    '''Alt だけを押して離しても既定の動作（窓のメニューへの移動）を止め、その後のキーが効く。入力の欄では ChroMapper モードのキーも動かない'''
    ed = open_cm(t)
    _on3d(ed)
    ed.js("window.__alt=[]; for(const k of ['keydown','keyup']) addEventListener(k,e=>{ if(e.key==='Alt') setTimeout(()=>__alt.push([k,e.defaultPrevented])); }); true")
    press(ed, "Alt")
    press(ed, "A")
    wait_until(ed, "__alt.length>=2", label="Alt の記録（setTimeout の後に入る）")
    t.eq((ed.js("__alt"), _brush(ed)[2]), ([["keydown", True], ["keyup", True]], 2), "Alt の既定の動作を止め、次の A が効く")
    ed.js("(i=>{ i.id='tInp'; document.body.appendChild(i); i.focus(); })(document.createElement('input')); true")
    for k in ("W", "5", "2", "M", "X"):
        press(ed, k)
    t.eq((_brush(ed), op(ed)["delTool"], ed.js("document.getElementById('tInp').value")), (("note", 0, 2), False, "w52mx"), "入力の欄では文字になるだけ")
    ed.js("document.getElementById('tInp').remove(); true")
    t.no_errors()


def test_nlm_mode_untouched(t):
    '''NLM オリジナルモードでは、ChroMapper モードのキー・マウスは何もしない（W＝配置パイ・右クリック＝消す・クリック＝選ぶ・Ctrl+ホイール＝ズーム・曲の終わりは頭から）'''
    ed = open_ed(t)
    x, y = cell_xy(ed, 0, 2)
    mv(ed, x, y)
    ed.wait(0.3)
    c0 = state(ed)["cur"]
    ed.key("ArrowRight")
    t.eq(state(ed)["cur"], c0 + 0.5, "→＝1/2 拍")
    while state(ed)["cur"] < 6:
        ed.key("ArrowRight")
    b0 = _brush(ed)
    kd(ed, "W")
    t.eq((ed.js("document.getElementById('pie').style.display"), _brush(ed)), ("block", b0), "W＝配置パイ")
    ku(ed, "W")
    for k in ("M", "5", "Alt + M", "Ctrl + ↑", "Shift + ↑", "Z"):
        press(ed, k)
    t.eq((_brush(ed), op(ed)["delTool"], op(ed)["snap"]), (b0, False, 2), "割り当ての無いキー")
    mv(ed, x, y)
    m_click(ed, x, y)
    t.eq(len(notes_at(ed, 6)), 1, "クリック＝置く")
    m_click(ed, x, y)
    t.eq((len(notes_at(ed, 6)), state(ed)["sel"]), (1, 1), "置いた物のクリック＝選ぶ")
    m_click(ed, x, y, "middle")
    t.eq(notes_at(ed, 6)[0]["c"], 0, "中クリックでは色は変わらない")
    cam = ed.js("window._dbgApp.cam()")["pos"]
    m_wheel(ed, x, y, True, ["Ctrl"])
    t.ok(ed.js("window._dbgApp.cam()")["pos"] != cam and op(ed)["snap"] == 2, "Ctrl+ホイール＝ズーム")
    m_click(ed, *cell_xy(ed, 0, 2), button="right")
    t.eq(notes_at(ed, 6), [], "右クリック＝消す")
    t.no_errors()
