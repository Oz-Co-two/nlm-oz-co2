"""保存の書き込みが終わる前の編集（2026-12-17）。
以前は、書き終わった時に「その時の中身」を保存済みの基準にしていた＝書いている間の編集が、ファイルに無いのに保存済みと見なされた（NAS・大きなプロジェクト・
開いたファイルの最初の保存の前に古い中身を控える間で起きやすい）。続けて保存した時に、前の遅い書き込みが後から終わって新しい中身を古い中身で上書きし得た。
書き込みはページ内の偽の保存先（project_helpers の __fake）の close を 1 件ずつ止め、テストが進める（__wr）。"""
import json
import sys
import tempfile
from pathlib import Path

for _g in ("e2e_misc", "e2e_edit"):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / _g))
from misc_helpers import install_fake_pywebview   # noqa: E402  e2e_info も読み込み先に足す
from e2e_helpers import counts, dirty, hover_3d, open_fixture, place_at, project_text, wait_until   # noqa: E402
from project_helpers import (backup_items, backups, backups_clear, clock_forward, dialog_buttons, dialog_click, fake, file_menu, forget_errors,   # noqa: E402
                             install_fake_fs, queue_open, toast, wait_dialog, wait_for)

LAMP = "window._dbgApp.dirty().lamp"
_GATE_JS = r"""(()=>{ const W=window.__wr={hold:false,pend:[],fail:0,bak:null,bakN:0};
  const wrap=h=>{ const c=h.createWritable; h.createWritable=async()=>{ const w=await c(); return {write:s=>w.write(s),close:async()=>{
      if(W.hold) await new Promise(r=>W.pend.push(r)); if(W.fail>0){ W.fail--; throw new Error('書けません'); } return w.close(); }}; }; return h; };
  const s=window.showSaveFilePicker, o=window.showOpenFilePicker;
  window.showSaveFilePicker=async a=>wrap(await s(a)); window.showOpenFilePicker=async a=>(await o(a)).map(wrap);
  W.go=()=>{ const r=W.pend.shift(); if(r) r(); return !!r; };
  // サーバーへの保存（ダブルクリックで開いたファイル＝/__project/save）と、上書きする前の控えを止める
  const of=window.fetch; window.fetch=async(u,p)=>{ u=String(u);
    if(u.includes('__project/save')&&W.hold) await new Promise(r=>W.pend.push(r));
    if(u.includes('__backup/put')&&u.includes('before')&&W.holdBefore){ W.bakN++; await new Promise(r=>W.bak=r); }
    return of.call(window,u,p); };
  return true; })()"""


def _page(t, saved=True):
    """偽の保存先を差したページ。saved＝一度保存して、上書きできる状態にしておく（書き込みはまだ止めない）"""
    ed = open_fixture(t, "basic")
    backups_clear(ed)
    install_fake_fs(ed)
    ed.js(_GATE_JS)
    if saved:
        _edit(ed, 1, 1)
        _save(ed)
        wait_until(ed, f"__fake.writes.length===1&&{LAMP}===false", label="最初の保存")
    return ed


def _edit(ed, x, y):
    n = place_at(ed, x, y)
    wait_until(ed, f"{LAMP}===true", label="編集で未保存")
    return n + 1


def _save(ed):
    hover_3d(ed)
    ed.key("s", ctrl=True)


def _hold(ed, on=True):
    ed.js(f"window.__wr.hold={json.dumps(on)}")


def _wait_pend(ed, n=1):
    wait_until(ed, f"window.__wr.pend.length>={n}", label="書き込みが始まって止まる")


def _go(ed):
    assert ed.js("window.__wr.go()"), "止まっている書き込みがありません"


def _notes(text):
    pj = json.loads(text)
    return len(next(d for d in pj["difficulties"].values() if d["name"] == pj["current"])["notes"])


def _writes(ed):
    """書かれた中身のノーツの数（書いた順）"""
    return [_notes(w["text"]) for w in fake(ed)["writes"]]


def _state(ed):
    d = dirty(ed)
    return d["lamp"], d["same"]


def _undo(ed):
    hover_3d(ed)
    ed.key("z", ctrl=True)


def _edited_while_writing(t, ed, n, label, writes):
    """書き込みの間に 1 つ置いてから書き終わらせる: 置いた物はファイルに無く、未保存のまま"""
    _edit(ed, 2, 1)
    _go(ed)
    wait_until(ed, f"__fake.writes.length==={writes}", label=f"{label}: 書き終わる")
    ed.wait(0.8)   # 操作の 0.5 秒後の見直しの後も
    t.eq((_writes(ed)[-1], counts(ed)["notes"], _state(ed)), (n, n + 1, (True, False)), f"{label}: 書いたのは編集の前の中身・未保存のまま")


def test_edit_while_overwriting(t):
    '''上書き保存の書き込みの間の編集: 未保存のまま（ランプ・新規の確認）。元に戻すと保存済み。次の保存で入る。書いている間に何もしなければ保存済み'''
    ed = _page(t)
    n = _edit(ed, 0, 1)
    _hold(ed)
    _save(ed)
    _wait_pend(ed)
    _edited_while_writing(t, ed, n, "上書き", 2)
    file_menu(ed, "new")
    wait_dialog(ed)
    t.eq(dialog_buttons(ed), ["保存して続行", "保存せずに続行", "キャンセル"], "未保存の確認が出る")
    dialog_click(ed, 2)
    _undo(ed)
    wait_until(ed, f"window._dbgApp.state().counts.notes==={n}&&{LAMP}===false", label="書いた中身に戻すと保存済み")
    ed.key("z", ctrl=True, shift=True)
    wait_until(ed, f"{LAMP}===true", label="やり直すと未保存")
    _save(ed)
    _wait_pend(ed)
    _go(ed)
    wait_until(ed, f"__fake.writes.length===3&&{LAMP}===false", label="次の保存")
    ed.wait(0.8)
    t.eq((_writes(ed), _state(ed)), ([n - 1, n, n + 1], (False, True)), "次の保存で入り、保存済み")
    t.no_errors()


def test_edit_while_first_save(t):
    '''名前を付けて保存（最初の保存・保存先を選ぶ）の書き込みの間の編集も未保存のまま'''
    ed = _page(t, saved=False)
    n = _edit(ed, 1, 1)
    _hold(ed)
    _save(ed)
    _wait_pend(ed)
    _edited_while_writing(t, ed, n, "最初の保存", 1)
    file_menu(ed, "saveas")
    _wait_pend(ed)
    _edit(ed, 3, 1)
    _go(ed)
    wait_until(ed, "__fake.writes.length===2", label="名前を付けて保存")
    ed.wait(0.8)
    t.eq((_writes(ed), [w["name"] for w in fake(ed)["writes"]], _state(ed)), ([n, n + 1], ["a.nlmf", "b.nlmf"], (True, False)), "名前を付けて保存")
    t.no_errors()


def test_edit_while_backing_up_old(t):
    '''開いたファイルの最初の保存の前に、古い中身を控えるのを待つ間の編集も未保存のまま（書くのは保存を頼んだ時の中身）'''
    ed = _page(t, saved=False)
    old = project_text(ed)
    queue_open(ed, "old.nlmf", old)
    file_menu(ed, "open")
    wait_until(ed, "window._dbgApp.backup().name==='old.nlmf'", label="開く")
    n = _edit(ed, 1, 1)
    ed.js("window.__wr.holdBefore=true")
    _save(ed)
    wait_until(ed, "window.__wr.bakN===1", label="古い中身の控えで止まる")
    _edit(ed, 2, 1)
    ed.js("window.__wr.bak()")
    wait_until(ed, "__fake.writes.length===1", label="書き終わる")
    ed.wait(0.8)
    t.eq((_writes(ed), counts(ed)["notes"], _state(ed)), ([n], n + 1, (True, False)), "控えを待つ間の編集は未保存のまま")
    t.no_errors()


def test_edit_while_saving_double_clicked(t):
    '''ダブルクリックで開いたファイルへの保存（サーバーが書く）の間の編集も未保存のまま。次の保存で入る'''
    p = Path(tempfile.mkdtemp(prefix="nlm_race_")) / "歌.nlmf"
    ed = open_fixture(t, "basic")
    p.write_text(project_text(ed), encoding="utf-8")
    ed._serve.OPEN_FILE = str(p)
    try:
        ed.reload(clear_storage=False)
        wait_until(ed, "window._dbgApp.backup().native&&window._dbgApp.state().camMode==='place'&&window._dbgApp.state().counts.notes>0", label="ファイルを開く")
        wait_until(ed, "document.getElementById('errToast').textContent.includes('開きました')", label="開き終わる")
        install_fake_fs(ed)
        ed.js(_GATE_JS)
        n = _edit(ed, 1, 1)
        _hold(ed)
        _save(ed)
        _wait_pend(ed)
        _edit(ed, 2, 1)
        _go(ed)
        wait_until(ed, "document.getElementById('errToast').textContent.includes('プロジェクト保存')", label="書き終わる")
        ed.wait(0.8)
        t.eq((_notes(p.read_text(encoding="utf-8")), counts(ed)["notes"], _state(ed)), (n, n + 1, (True, False)), "未保存のまま")
        _save(ed)
        _wait_pend(ed)
        _go(ed)
        wait_until(ed, f"{LAMP}===false", label="次の保存")
        t.eq(_notes(p.read_text(encoding="utf-8")), n + 1, "次の保存で入る")
    finally:
        ed._serve.OPEN_FILE = ""
        backups_clear(ed)
    t.no_errors()


def test_edit_while_saving_backup(t):
    '''控えから開いた物を保存する間の編集も未保存のまま（開いた後の「保存するまで未保存」は、書き終わったら終わる）'''
    ed = _page(t, saved=False)
    backups(ed).put("save", "歌.nlmf", "夏の歌", project_text(ed).encode("utf-8"))
    file_menu(ed, "openbackup")
    wait_until(ed, "!!document.querySelector('.bkList tr.on')", label="控えの一覧")
    ed.key("Enter")
    wait_until(ed, f"{LAMP}===true&&document.getElementById('errToast').textContent.includes('のバックアップ')", label="控えを開く")
    n = counts(ed)["notes"]
    _hold(ed)
    _save(ed)
    _wait_pend(ed)
    _edited_while_writing(t, ed, n, "控えから", 1)
    _undo(ed)
    wait_until(ed, f"{LAMP}===false", label="書いた中身に戻すと保存済み")
    backups_clear(ed)
    t.no_errors()


def test_save_and_quit_with_edit(t):
    '''「保存して終了」の書き込みの間に編集が入ったら、黙って閉じずに聞き直す。もう一度「保存して終了」を選ぶと、その編集も書いてから閉じる。「保存して続行」（新規）も同じ'''
    ed = _page(t)
    n = _edit(ed, 0, 1)
    _hold(ed)
    file_menu(ed, "new")
    wait_dialog(ed)
    dialog_click(ed, 0)
    _wait_pend(ed)
    place_at(ed, 2, 1)
    _go(ed)
    wait_until(ed, "__fake.writes.length===2&&(b=>!!b&&b.style.display!=='none')(document.getElementById('dirtyDlgBg'))", label="続行せずに聞き直す")
    t.eq((dialog_buttons(ed)[0], counts(ed)["notes"]), ("保存して続行", n + 1), "新規にせず、編集も残っている")
    dialog_click(ed, 0)
    _wait_pend(ed)
    _go(ed)
    wait_until(ed, "window._dbgApp.state().counts.notes===0", label="新規")
    t.eq(_writes(ed)[-1], n + 1, "編集も書いてから新規にする")
    ed = _page(t)
    install_fake_pywebview(ed)
    n = _edit(ed, 0, 1)
    _hold(ed)
    ed.js("window.__nlmAskQuit()")
    wait_dialog(ed)
    dialog_click(ed, 0)
    _wait_pend(ed)
    place_at(ed, 2, 1)
    _go(ed)
    wait_until(ed, "__fake.writes.length===2&&(b=>!!b&&b.style.display!=='none')(document.getElementById('dirtyDlgBg'))", label="聞き直す")
    ed.wait(0.5)
    t.eq((ed.js("window.__nat.quit"), _writes(ed)[-1], dialog_buttons(ed)[0]), (0, n, "保存して終了"), "閉じない・書いたのは編集の前の中身")
    dialog_click(ed, 0)
    _wait_pend(ed)
    _go(ed)
    wait_until(ed, "window.__nat.quit===1", label="終了")
    t.eq(_writes(ed)[-1], n + 1, "編集も書いてから閉じる")
    t.no_errors()


def test_save_twice_keeps_order(t):
    '''書き込みが終わらないうちにもう一度保存: 前の書き込みが終わってから、新しい中身を書く（古い中身が後から上書きしない）。待っている間に何度押しても 1 回にまとめる'''
    ed = _page(t)
    n = _edit(ed, 0, 1)
    _hold(ed)
    _save(ed)
    _wait_pend(ed)
    _edit(ed, 2, 1)
    for _ in range(3):
        _save(ed)
    ed.wait(0.5)
    t.eq(ed.js("window.__wr.pend.length"), 1, "前の書き込みが終わるまで、次は始めない")
    _edit(ed, 3, 1)   # 待っている間の編集も、次の書き込みに入る（中身は書く直前に作る）
    _go(ed)
    wait_until(ed, "__fake.writes.length===2&&window.__wr.pend.length===1", label="次の書き込み")
    t.eq(dirty(ed)["lamp"], True, "次を書き終わるまでは未保存")
    _go(ed)
    wait_until(ed, f"__fake.writes.length===3&&{LAMP}===false", label="書き終わる")
    ed.wait(0.8)
    t.eq((_writes(ed)[1:], fake(ed)["writes"][-1]["name"], ed.js("window.__wr.pend.length"), _state(ed)), ([n, n + 2], "a.nlmf", 0, (False, True)), "最後に残るのは新しい中身・余分に書かない")
    t.no_errors()


def test_save_elsewhere_while_stuck(t):
    '''書き込みが固まっている時: 別の場所へは待たずに保存できる（それが今の保存先・保存済みになる）。固まっていた書き込みが後から終わっても、基準は戻らない。
    選び直したのが同じファイルなら、前の書き込みが終わるまで待つ'''
    ed = _page(t)
    n = _edit(ed, 0, 1)
    _hold(ed)
    _save(ed)
    _wait_pend(ed)
    _edit(ed, 2, 1)
    _hold(ed, False)
    file_menu(ed, "saveas")
    wait_until(ed, f"__fake.writes.length===2&&{LAMP}===false", label="別の場所へ保存")
    t.eq((fake(ed)["writes"][-1]["name"], _writes(ed)[-1], ed.js("window.__wr.pend.length")), ("b.nlmf", n + 1, 1), "前の書き込みを待たない")
    _go(ed)
    wait_until(ed, "__fake.writes.length===3", label="固まっていた書き込みが終わる")
    ed.wait(0.8)
    t.eq((fake(ed)["writes"][-1]["name"], _writes(ed)[-1], _state(ed), ed.js("window._dbgApp.backup().name")), ("a.nlmf", n, (False, True), "b.nlmf"), "基準は後の保存のまま")
    # 同じファイルを選び直した（ハンドルは別の物）
    ed.js("__fake.handles.forEach(h=>h.isSameEntry=async o=>o.name===h.name); __fake.saveNames[__fake.saveCalls.length]='b.nlmf'; 0")
    _edit(ed, 3, 1)
    _hold(ed)
    _save(ed)
    _wait_pend(ed)
    _edit(ed, 3, 2)
    file_menu(ed, "saveas")
    wait_until(ed, "__fake.saveCalls.length===3", label="同じファイルを選ぶ")
    ed.wait(0.5)
    t.eq(ed.js("window.__wr.pend.length"), 1, "同じファイルは前の書き込みを待つ")
    _go(ed)
    _wait_pend(ed)
    _go(ed)
    wait_until(ed, f"__fake.writes.length===5&&{LAMP}===false", label="続けて書く")
    t.eq(([w["name"] for w in fake(ed)["writes"][-2:]], _writes(ed)[-2:]), (["b.nlmf", "b.nlmf"], [n + 2, n + 3]), "新しい中身が後")
    t.no_errors()


def test_save_failure_keeps_dirty(t):
    '''書き込みに失敗: 未保存のまま・知らせる。待っていた次の保存は、そのまま書く'''
    ed = _page(t)
    n = _edit(ed, 0, 1)
    _hold(ed)
    ed.js("window.__wr.fail=1")
    _save(ed)
    _wait_pend(ed)
    _go(ed)
    wait_until(ed, "document.getElementById('errToast').textContent.includes('保存失敗')", label="失敗の知らせ")
    ed.wait(0.8)
    t.eq((len(fake(ed)["writes"]), _state(ed)), (1, (True, False)), "書かれず、未保存のまま")
    ed.js("window.__wr.fail=1")
    _save(ed)
    _wait_pend(ed)
    _save(ed)
    _go(ed)
    _wait_pend(ed)
    _go(ed)
    wait_until(ed, f"__fake.writes.length===2&&{LAMP}===false", label="待っていた保存")
    t.eq(_writes(ed)[-1], n, "次の保存は書ける")
    forget_errors(ed, "保存失敗")
    t.no_errors()


def test_save_then_switch(t):
    '''書き込みの間に別のプロジェクトへ替えた（保存せずに続行）: 前のプロジェクトの中身は前のファイルへ書かれ、開いたファイルへは書かない。開いたプロジェクトの編集は未保存のまま'''
    ed = _page(t, saved=False)
    old = project_text(ed)
    for where in ("before", "write"):   # 古い中身の控えを待つ間・書き込みの間
        queue_open(ed, "A.nlmf", old)
        file_menu(ed, "open")
        wait_until(ed, "document.getElementById('errToast').textContent.includes('開きました: A.nlmf')", label="A を開く")
        ed.js("window.__fake.writes.length=0")
        n = _edit(ed, 1, 1)
        _hold(ed, where == "write")
        ed.js(f"window.__wr.holdBefore={json.dumps(where == 'before')}; window.__wr.bak=null")
        _save(ed)
        wait_until(ed, "!!window.__wr.bak" if where == "before" else "window.__wr.pend.length===1", label="止まる")
        pj = json.loads(old); pj["bpm"] = 133
        queue_open(ed, "B.nlmf", json.dumps(pj))
        file_menu(ed, "open")
        wait_dialog(ed)
        dialog_click(ed, 1)
        wait_until(ed, "window._dbgApp.state().BPM===133&&window._dbgApp.backup().name==='B.nlmf'", label="B を開く")
        _edit(ed, 3, 1)
        ed.js("window.__wr.holdBefore=false; window.__wr.hold=false; window.__wr.bak&&window.__wr.bak(); window.__wr.go()")
        wait_until(ed, "__fake.writes.length===1", label="A の書き込みが終わる")
        ed.wait(0.8)
        w = fake(ed)["writes"][0]
        t.eq((w["name"], json.loads(w["text"])["bpm"], _notes(w["text"])), ("A.nlmf", 120, n), f"{where}: A の中身は A へ")
        t.eq((_state(ed), ed.js("window._dbgApp.backup().name")), ((True, False), "B.nlmf"), f"{where}: B の編集は未保存のまま")
        ed.js("window.__fake.writes.length=0")
        _save(ed)
        wait_until(ed, f"__fake.writes.length===1&&{LAMP}===false", label="B の保存")
        t.eq(fake(ed)["writes"][0]["name"], "B.nlmf", f"{where}: B は B へ")
    t.no_errors()


def test_save_race_backups(t):
    '''書き込みの間に編集した時の控え: 保存の控えは書いた中身と同じ。保存より古い自動の控えの印（落ちた時に聞く）は消える。残った編集は、次の自動の控えに入って印が付く'''
    ed = _page(t)
    wait_for(ed, lambda: len(backup_items(ed)) == 1, "最初の保存の控えが届く")
    backups(ed).track_runs()
    runs = lambda: [p.name for p in (Path(backups(ed).root) / ".runs").glob("*")]   # noqa: E731
    kinds = lambda: [(k, len(next(d for d in pj["difficulties"].values() if d["name"] == pj["current"])["notes"])) for _, k, pj in backup_items(ed)]   # noqa: E731
    try:
        n = _edit(ed, 0, 1)
        clock_forward(ed, 125)
        wait_for(ed, lambda: kinds() == [("auto", n), ("save", n - 1)] and len(runs()) == 1, "自動の控えと印")
        _edit(ed, 3, 1)
        _hold(ed)
        _save(ed)
        _wait_pend(ed)
        _edited_while_writing(t, ed, n + 1, "印のある時", 2)
        wait_for(ed, lambda: kinds() == [("save", n + 1), ("auto", n), ("save", n - 1)], "保存の控え（書いた中身）")
        t.eq(backup_items(ed)[0][2], json.loads(fake(ed)["writes"][-1]["text"]), "保存の控え＝書いた中身そのもの")
        wait_for(ed, lambda: runs() == [], "保存より古い控えの印は消える")
        ed.wait(2.6)
        t.eq(len(kinds()), 3, "保存してすぐは、自動の控えを作らない")
        clock_forward(ed, 125)
        wait_for(ed, lambda: kinds()[0] == ("auto", n + 2) and len(runs()) == 1, "残った編集の自動の控えと印")
    finally:
        backups_clear(ed)
    t.no_errors()


def test_save_copy_keeps_base(t):
    '''「コピーを保存」: 書いている間も後も、未保存かどうか・保存先は変わらない（今の決まりのまま）'''
    ed = _page(t)
    n = _edit(ed, 0, 1)
    _hold(ed)
    file_menu(ed, "savecopy")
    _wait_pend(ed)
    _edit(ed, 2, 1)
    _go(ed)
    wait_until(ed, "__fake.writes.length===2", label="コピー")
    ed.wait(0.8)
    t.eq((fake(ed)["writes"][-1]["name"], _writes(ed)[-1], _state(ed), ed.js("window._dbgApp.backup().name")), ("b.nlmf", n, (True, False), "a.nlmf"), "コピーの中身・未保存のまま・保存先は元のまま")
    t.ok("コピーを保存" in toast(ed), toast(ed))
    t.no_errors()
