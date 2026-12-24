"""操作のモード（NLM オリジナルモード／ChroMapper モード・js/input/op-mode.js・op-dialogs.js）: 起動の時に聞く画面・環境設定での切り替え・
モードごとに別々に覚える設定・割り当ての表・ショートカット編集。操作そのものは tests/e2e_edit/test_cm_keys.py・test_cm_mouse.py。"""
import json
from pathlib import Path

from misc_helpers import (click_in_view, close_prefs, hover_3d, ls, ls_json, open_prefs, prefs_page, prefs_tab, reload_keep, wait_mirrored, wait_until)
from cm_helpers import op, open_cm, press, set_mode
from e2e_helpers import state

DLG = "#dirtyDlg[data-dlg=opMode]"
# NLM オリジナルモードの割り当て（ChroMapper モードを入れる前と同じ＝1 つも変えない。利用者の決定。後から足した物は snapToggle＝T・2026-12-21）
NLM = {
    "play": "Space", "frameNext": "→", "framePrev": "←", "jumpStart": "Ctrl + ←", "jumpEnd": "Ctrl + →", "snapPie": ",", "snapToggle": "T", "jumpHead": ".",
    "markerAdd": "Ctrl + E", "markerPrev": "Ctrl + [", "markerNext": "Ctrl + ]", "undo": "Ctrl + Z", "redo": "Ctrl + Shift + Z", "copy": "Ctrl + C",
    "paste": "Ctrl + V", "cut": "Ctrl + X", "save": "Ctrl + S", "saveAs": "Ctrl + Shift + S", "open": "Ctrl + O", "del": "X", "deselect": "A",
    "lightMode": "Tab", "camMode": "Q", "noteFlip": "F", "noteDot": "D", "noteArc": "Ctrl + R", "noteChain": "Ctrl + T", "noteWall": "S", "notePie": "W",
    "auxPrev": "H", "noteRot90L": "V", "noteRot90R": "B", "noteAutoFlip": "G", "lightCycle": "F", "lightPie": "W", "lightColorPie": "C",
    "lightCol1": "1", "lightCol2": "2", "lightCol3": "3", "nleCut": "C", "nleMerge": "Ctrl + G", "nleLock": "L", "nleSolo": "S", "nleMute": "M",
    "nleEditOnly": "E", "nleLink": "K", "nleLinkPaste": "Ctrl + Shift + V",
}


def _unasked(ed, first):
    """まだ操作のモードを選んでいない状態で開き直す（first＝設定のファイルが 1 つも無かった＝初めての人）"""
    ed._serve.FIRST_RUN = first
    p = Path(ed.data_dir) / "config" / "settings.json"
    o = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    o.pop("bsnm_opMode", None)
    ed.js("window.fetch=()=>new Promise(()=>{}); Storage.prototype.removeItem.call(localStorage,'bsnm_opMode'); true")
    p.write_text(json.dumps(o), encoding="utf-8")
    reload_keep(ed)
    wait_until(ed, f"!!document.querySelector('{DLG}')", label="「どちらで操作しますか」")
    ed.wait(0.1)


def _text(ed):
    return ed.js(f"document.querySelector('{DLG}').innerText")


# ---------------------------------------------------------------- 起動の時に聞く画面
def test_op_ask_existing(t):
    '''前からの人: 「ChroMapper のキーアサインモードを入れました」の画面が 1 回出る。Enter・Space では選ばない・Esc は NLM のままで、次からは聞かない'''
    with prefs_page(t) as ed:
        t.eq(ed.js(f"!!document.querySelector('{DLG}')"), False, "選んだ後の起動では出ない")
        _unasked(ed, False)
        s = _text(ed)
        t.ok("ChroMapper のキーアサインモードを入れました" in s and "どちらで操作しますか" in s and "今までと同じ操作です" in s, f"文: {s[:80]}")
        t.eq(op(ed)["mode"], "nlm", "選ぶまでは NLM の動き")
        t.eq(ls(ed, "bsnm_opMode"), None, "まだ決めていない")
        hover_3d(ed)
        press(ed, "Enter")
        press(ed, "Space")
        ed.wait(0.2)
        t.ok(ed.js(f"!!document.querySelector('{DLG}')"), "Enter・Space では閉じない")
        t.eq(ls(ed, "bsnm_opMode"), None, "Enter・Space では決めない")
        press(ed, "Escape")
        wait_until(ed, f"!document.querySelector('{DLG}')", label="Esc で閉じる")
        t.eq((ls(ed, "bsnm_opMode"), op(ed)["mode"]), ("nlm", "nlm"), "Esc＝NLM のまま")
        wait_mirrored(ed, "bsnm_opMode")
        reload_keep(ed)
        ed.wait(1.8)   # 起動の順番（STARTUP）は遅くとも 1.5 秒後に始まる
        t.eq(ed.js(f"!!document.querySelector('{DLG}')"), False, "次からは聞かない")
        t.no_errors()


def test_op_ask_first_run(t):
    '''初めての人: 「どちらで操作しますか」だけ（「入れました」「今までと同じ」は出さない）。ChroMapper モードを選ぶとすぐ効き、開き直しても残る'''
    with prefs_page(t) as ed:
        _unasked(ed, True)
        s = _text(ed)
        t.ok("どちらで操作しますか" in s and "入れました" not in s and "今までと同じ" not in s, f"文: {s[:80]}")
        t.ok("環境設定" in s, "後から変えられる事も書いてある")
        click_in_view(ed, "#opAskCm", "ChroMapper モード")
        wait_until(ed, f"!document.querySelector('{DLG}')", label="選ぶと閉じる")
        t.eq((ls(ed, "bsnm_opMode"), op(ed)["mode"]), ("cm", "cm"), "ChroMapper モード")
        wait_mirrored(ed, "bsnm_opMode")
        reload_keep(ed)
        ed.wait(1.8)
        t.eq((op(ed)["mode"], ed.js(f"!!document.querySelector('{DLG}')")), ("cm", False), "開き直しても残り、聞かない")
        t.ok("標準操作" in ed.js("document.getElementById('commonKeys').textContent") and "拍の数字で移動" in ed.js("document.getElementById('commonKeys').textContent"),
             "早見表も ChroMapper モード")
        t.no_errors()


# ---------------------------------------------------------------- 割り当ての表
def test_op_binds(t):
    '''NLM オリジナルモードの割り当ては入れる前と同じ（新しい操作にはキーが無い）・どちらのモードも初めの割り当ての重なりは 0 件'''
    with prefs_page(t) as ed:
        o = op(ed)
        t.eq({k: v for k, v in o["binds"].items() if v}, {k: [v] for k, v in NLM.items()}, "NLM の割り当て")
        t.eq(o["conflicts"], [], "NLM の重なり")
        set_mode(ed, "cm")
        o = op(ed)
        t.eq([k for k, v in o["binds"].items() if not v], [], "ChroMapper モードでは、どの操作にもキーがある")
        t.eq(o["conflicts"], [], "ChroMapper モードの重なり")
        set_mode(ed, "nlm")
        t.eq({k: v for k, v in op(ed)["binds"].items() if v}, {k: [v] for k, v in NLM.items()}, "戻せば元どおり")
        t.no_errors()


# ---------------------------------------------------------------- 切り替えと、モードごとの設定
def _autoflip(ed):
    return ed.js("window._dbgApp.autoFlip().on")


def _zoom(ed):
    return ed.js("document.getElementById('zoomAtSel').value")


def _hint(ed, sel, attr="title"):
    return ed.js(f"document.querySelector({json.dumps(sel)}).{attr}")


def test_op_switch_keeps_each(t):
    '''環境設定の「操作モード」ですぐ切り替わる。割り当て・置いたら反転・ズームの中心・分割はモードごとに別々で、戻すと元どおり（NLM の保存のキーは変わらない）。音量など共通の物は動かない'''
    with prefs_page(t) as ed:
        # NLM で変えておく
        ed.js("localStorage.setItem('bsnm_keymap',JSON.stringify({auxPrev:{k:'j',c:false,a:false,s:false}})); localStorage.setItem('bsnm_autoFlip','1'); true")
        wait_mirrored(ed, "bsnm_keymap", "bsnm_autoFlip")
        reload_keep(ed)
        hover_3d(ed)
        vol = ls(ed, "bsnm_vol")
        ed.js("window._dbg.rt.setSnap(0.25); true")
        t.eq((_autoflip(ed), _zoom(ed), op(ed)["snap"], op(ed)["binds"]["auxPrev"]), (True, "mouse", 4, ["J"]), "準備: NLM の状態")
        open_prefs(ed)
        t.eq(ed.js("document.querySelector('input[name=opModeSel]:checked').value"), "nlm", "行は今のモード")
        click_in_view(ed, "input[name=opModeSel][value=cm]", "ChroMapper モード")
        wait_until(ed, "window._dbgApp.op().mode==='cm'", label="すぐ切り替わる")
        t.eq((_autoflip(ed), _zoom(ed), op(ed)["snap"], op(ed)["binds"]["auxPrev"]), (False, "head", 1, ["H"]), "ChroMapper モードの初めの値（NLM で変えた物を引き継がない）")
        t.ok("Ctrl+Y" not in _hint(ed, "#tbArcBtn") and "で V" in _hint(ed, "#tbArcBtn"), f"道具の説明のキーも変わる: {_hint(ed, '#tbArcBtn')}")
        t.ok("右ボタンを押しながら" in _hint(ed, "[data-i18n='set.zoomAt']", "textContent"), "ズームの中心の行の説明")
        # ChroMapper モードで変える
        prefs_tab(ed, "cam")
        ed.js("(s=>{ s.value='mouse'; s.dispatchEvent(new Event('change')); })(document.getElementById('zoomAtSel')); true")
        prefs_tab(ed, "app")
        click_in_view(ed, "#autoFlipChk", "置いたら向きを反転")
        close_prefs(ed)
        hover_3d(ed)
        press(ed, "X")
        wait_until(ed, "window._dbgApp.op().snap===4", label="分割の入れ替え")
        t.eq({k: ls(ed, "bsnm_" + k) for k in ("autoFlip", "autoFlipCm", "zoomAt", "zoomAtCm", "keymap", "vol")},
             {"autoFlip": "1", "autoFlipCm": "1", "zoomAt": None, "zoomAtCm": "mouse", "keymap": json.dumps({"auxPrev": {"k": "j", "c": False, "a": False, "s": False}}, separators=(",", ":")), "vol": vol},
             "ChroMapper モードの物は末尾 Cm のキーへ（NLM の物・音量は触らない）")
        # NLM へ戻す
        set_mode(ed, "nlm")
        t.eq((_autoflip(ed), _zoom(ed), op(ed)["snap"], op(ed)["binds"]["auxPrev"]), (True, "mouse", 4, ["J"]), "NLM は元どおり")
        t.ok("Ctrl+R" in _hint(ed, "#tbArcBtn"), "道具の説明のキーも戻る")
        # もう一度 ChroMapper モード・開き直し
        set_mode(ed, "cm")
        t.eq((_autoflip(ed), _zoom(ed), op(ed)["cmSnap"]), (True, "mouse", {"a": 1, "b": 4, "i": 1}), "前に使っていた時の状態")
        wait_mirrored(ed, "bsnm_opMode", "bsnm_snapCm", "bsnm_autoFlipCm")
        reload_keep(ed)
        t.eq((op(ed)["mode"], _autoflip(ed), op(ed)["snap"]), ("cm", True, 4), "開き直しても残る（分割も覚える）")
        t.no_errors()


def _rows(ed):
    return ed.js("[...document.querySelectorAll('#keyEditBody kbd')].map(k=>k.dataset.act)")


def _remap(ed, act, combo):
    ed.js(f"document.querySelector('#keyEditBody kbd[data-act={act}]').nextElementSibling.click(); true")
    press(ed, combo)
    ed.wait(0.1)


def test_op_key_editor(t):
    '''ショートカット編集は今のモードの割り当てを出す（NLM には ChroMapper モードだけの操作を出さない）。変更は別々に保存・「でも」の 2 つ目のキーは残る・「全て既定に戻す」は今のモードだけ'''
    with prefs_page(t) as ed:
        open_prefs(ed)
        prefs_tab(ed, "keys")
        t.eq(sorted(_rows(ed)), sorted(NLM), "NLM の行（前と同じ）")
        t.ok("NLM オリジナルモード" in ed.js("document.getElementById('keysModeNow').textContent"), "今のモードの名前")
        _remap(ed, "camMode", "Y")
        t.eq(ls_json(ed, "bsnm_keymap"), {"camMode": {"k": "y", "c": False, "a": False, "s": False}}, "NLM の割り当て")
        set_mode(ed, "cm")
        t.ok("ChroMapper モード" in ed.js("document.getElementById('keysModeNow').textContent") and len(_rows(ed)) > len(NLM) + 30, "ChroMapper モードの行")
        t.eq(op(ed)["binds"]["camMode"], ["Q"], "NLM で変えた物は効かない")
        _remap(ed, "redo", "Ctrl + Alt + Y")
        t.eq(op(ed)["binds"]["redo"], ["Ctrl + Alt + Y", "Ctrl + Shift + Z"], "変えても 2 つ目のキーは残る")
        _remap(ed, "dirUL", "Num0")
        t.eq(op(ed)["binds"]["dirUL"], ["Num0"], "テンキーは上の数字と別の物として覚える")
        _remap(ed, "noteArc", "→")
        t.eq((op(ed)["binds"]["noteArc"], op(ed)["binds"]["frameNext"]), (["→"], ["."]), "ほかの操作に割り当てたら、2 つ目のキーは譲る")
        t.eq(sorted(ls_json(ed, "bsnm_keymapCm")), ["dirUL", "noteArc", "redo"], "ChroMapper モードの割り当て")
        click_in_view(ed, "#keysResetAll", "全て既定に戻す")
        wait_until(ed, "localStorage.getItem('bsnm_keymapCm')==='{}'", label="今のモードだけ既定へ")
        t.eq(op(ed)["binds"]["redo"], ["Ctrl + Y", "Ctrl + Shift + Z"], "既定へ")
        set_mode(ed, "nlm")
        t.eq(op(ed)["binds"]["camMode"], ["Y"], "NLM で変えた物は残っている")
        t.no_errors()


def test_sheets_fit(t):
    '''早見表（標準操作・NOTES・LIGHTING・NLE・ONSET・INFO）は、2 つのモード・日英のどれでも、行が折り返さず、横は画面の中・文字は枠の中に収まる'''
    ed = open_cm(t, "basic")
    got = {}
    for lang in ("ja", "en"):
        ed.js(f"(()=>{{const s=document.getElementById('langSel'); s.value='{lang}'; s.onchange(); return 1}})()")
        for mode in ("cm", "nlm"):
            set_mode(ed, mode)
            for view in ("nle", "onset", "info"):
                ed.js(f"window._dbg.rt.setNodeColMode({json.dumps(view)}); window._dbg.rt.setLightMode({json.dumps(view == 'onset')}); true")
                ed.wait(0.3)
                r = ed.js("['modeKeys','commonKeys','nodeKeys'].map(id=>{ const e=document.getElementById(id), b=e.getBoundingClientRect(), p=e.offsetParent.getBoundingClientRect(),"
                          " w=[...e.querySelectorAll('.mkrow')].map(x=>x.getBoundingClientRect()), h=w.map(x=>x.height);"
                          " return {id,title:e.querySelector('.mktitle').textContent,w:Math.round(b.width),l:Math.round(b.left-p.left),r:Math.round(p.right-b.right),bot:Math.round(p.bottom-b.bottom),"
                          " over:e.scrollWidth-e.clientWidth,wrap:Math.round(Math.max(...h)-Math.min(...h))}; })")
                got[f"{lang} {mode} {view}"] = r
    bad = [(k, x) for k, r in got.items() for x in r if x["l"] < 0 or x["r"] < 0 or x["over"] > 0 or x["wrap"] > 4 or x["bot"] < -4]
    t.eq(bad, [], "はみ出し・折り返しが無い")
    t.info("; ".join(f"{k} {x['title']}: 幅{x['w']} 下{x['bot']}" for k, r in got.items() for x in r))
    t.no_errors()
