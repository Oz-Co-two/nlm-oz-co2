"""落ちた後の「バックアップから戻しますか」（2026-12-17・js/project/backup.js の askRecover・見分けは project_backup.py）。
exe 版だけの動き＝テストでは BACKUPS.track_runs() を呼んで exe と同じにする。落ちた回は、もう無いプロセスの番号の印で作る（本物の子プロセスを止めるのは unit_py）。
起動の時の順番（editor-app.js の STARTUP）: ダブルクリックのファイル → この問い合わせ → 更新の知らせ。テストの既定は印を付けない＝出ない。
落ちた時の保存先（元のファイル）が分かっていてその時のままなら、そこを保存先にして戻す（2026-12-18・serve.py の PROJECTS.recover・印の file）。"""
import json
import os
import tempfile
import time
from pathlib import Path

from e2e_helpers import dirty, hover_3d, open_fixture, place_at, project_text, wait_until
from plugin_update_helpers import cfg_rating_newer, pu_off, pu_on_load
from project_helpers import (_click_el, backup_items, backups, backups_clear, clock_forward, dialog_click, file_menu, install_fake_fs, toast, wait_dialog, wait_for)

DLG = "!!document.querySelector('#dirtyDlg[data-dlg=bakRecover]')"


def _crashed(ed, name="歌.nlmf", song="夏の歌", bpm=140, ago=600, pid=4294967294, file=None):
    """保存しないまま落ちた回（もう無いプロセス）を 1 つ作り、この後の起動を exe と同じにする。file＝その回の保存先（元のファイル）の場所
    （サーバーの表に入れて読んだ時の大きさ・更新時刻を印に入れる＝その回に開いていた形）"""
    b = backups(ed)
    pj = json.loads(project_text(ed)); pj["bpm"] = bpm
    f = None
    if file:
        P = ed._serve.PROJECTS
        tid = P.add(str(file))
        P.read(tid)
        f = P.mark_file(tid)
    b._run = str(Path(b.root) / ".runs" / f"{pid}-1.json")
    r = b.put("auto", name, song, json.dumps(pj, ensure_ascii=False).encode("utf-8"), now=time.time() - ago, file=f)
    b._run = None
    b.track_runs()
    return r["id"]


def _runs(ed):
    d = Path(backups(ed).root) / ".runs"
    return sorted(p.name for p in d.iterdir()) if d.exists() else []


def _restart(ed):
    """次の起動（画面を開き直す。この回の印は閉じた事にして消す）"""
    backups(ed).clear()
    ed.reload(clear_storage=False)


def _never(t, ed, label):
    wait_until(ed, "window._dbg.rt&&true", label="起動")
    ed.wait(1.2)
    t.eq(ed.js(DLG), False, label)


def _text(ed):
    wait_until(ed, DLG, label="バックアップから戻しますか")
    return ed.js("document.getElementById('dirtyDlg').innerText")


def test_recover_restore(t):
    '''落ちた後の起動で「バックアップから戻しますか」と聞く（日時・プロジェクト・曲名・後で戻せる旨）。Enter・Space では押さない。［バックアップから戻す］で控えの中身になり、未保存・保存先なし。保存したら次は聞かない'''
    ed = open_fixture(t, "basic")
    backups_clear(ed)
    try:
        _crashed(ed)
        _restart(ed)
        s = _text(ed)
        lt = time.localtime(time.time() - 600)
        t.ok("前回、保存しないまま終了しました" in s and "バックアップから戻しますか？" in s and f"{lt.tm_mon}月{lt.tm_mday}日" in s, f"文と日時: {s}")
        t.ok("歌.nlmf" in s and "夏の歌" in s and "「バックアップから開く…」から戻せます" in s and "開いています" not in s, f"プロジェクト・曲名・案内: {s}")
        t.ok("元のファイルの場所が分からないため、保存する時は場所を選びます" in s and "上書き" not in s, f"保存先の無い戻し方: {s}")
        ed.key("Enter"); ed.key(" ")
        t.eq((ed.js(DLG), ed.js("window._dbgApp.state().BPM")), (True, 120), "Enter・Space では押さない")
        _click_el(ed, "#bakRecYes")
        wait_until(ed, f"!({DLG})&&window._dbgApp.state().BPM===140&&window._dbgApp.dirty().lamp===true", label="控えの中身")
        b = ed.js("window._dbgApp.backup()")
        t.eq((b["name"], b["handle"], b["native"]), ("歌.nlmf", False, False), "保存先は付かない（名前は分かる）")
        wait_until(ed, "window._dbgApp.backup().marked===true", label="戻した控えがこの回の印になる")
        wait_for(ed, lambda: [n.split("-")[0] != "4294967294" for n in _runs(ed)] == [True], "落ちた回の印は消え、この回の印だけ")   # 戻した控えの印を付けた後に、落ちた回の印を消す
        install_fake_fs(ed)
        hover_3d(ed); ed.key("s", ctrl=True)
        wait_until(ed, "__fake.writes.length===1&&window._dbgApp.dirty().lamp===false", label="保存")
        t.eq(ed.js("__fake.saveCalls[0].suggestedName"), "歌.nlmf", "場所を選ばせ、元の名前を勧める")
        wait_for(ed, lambda: _runs(ed) == [], "保存したら印が消える")
        _restart(ed)
        _never(t, ed, "次の起動では聞かない")
    finally:
        backups_clear(ed)
    t.no_errors()


def test_recover_decline(t):
    '''［戻さない］・Esc: 新しい状態のまま始まり、同じ回の事は二度と聞かない。控えは残り「バックアップから開く…」から戻せる。答えずに閉じたら次の起動でもう一度聞く'''
    ed = open_fixture(t, "basic")
    try:
        for how in ("#bakRecNo", "Escape"):
            backups_clear(ed)
            _crashed(ed)
            _restart(ed)
            _text(ed)
            _restart(ed)
            _text(ed)   # 答えずに閉じた＝もう一度聞く
            ed.key("Escape") if how == "Escape" else _click_el(ed, how)
            wait_until(ed, f"!({DLG})", label="閉じる")
            ed.wait(0.3)
            t.eq((ed.js("window._dbgApp.state().BPM"), dirty(ed)["lamp"]), (120, False), f"{how}: 新しい状態のまま")
            t.eq((_runs(ed), [(n, k) for n, k, _ in backup_items(ed)]), ([], [("歌.nlmf", "auto")]), f"{how}: 印は消え、控えは残る")
            _restart(ed)
            _never(t, ed, f"{how}: 二度と聞かない")
    finally:
        backups_clear(ed)
    t.no_errors()


def test_recover_marks_only_unsaved(t):
    '''印が付くのは、未保存の編集があって自動の控えがある間だけ。保存・「保存せずに続行」で新規にする・元に戻すと消える＝その後に落ちても聞かない。python serve.py（印を付けない）では何も残さない'''
    ed = open_fixture(t, "basic")
    backups_clear(ed)
    install_fake_fs(ed)
    edit = lambda x: (place_at(ed, x, 1), wait_until(ed, "window._dbgApp.dirty().lamp===true", label="編集"))   # noqa: E731

    def auto():
        n = len(backup_items(ed))
        clock_forward(ed, 125)
        wait_for(ed, lambda: len(backup_items(ed)) > n, "自動の控え")
    try:
        edit(1); auto()
        t.eq(_runs(ed), [], "印を付けない起動")
        backups(ed).track_runs()
        edit(2); auto()
        wait_for(ed, lambda: len(_runs(ed)) == 1, "未保存の間の印")
        wait_until(ed, "window._dbgApp.backup().marked===true", label="控えが届く")
        hover_3d(ed); ed.key("s", ctrl=True)
        wait_for(ed, lambda: _runs(ed) == [], "保存で消える")
        edit(3); auto()
        wait_for(ed, lambda: len(_runs(ed)) == 1, "次の編集の印")
        wait_until(ed, "window._dbgApp.backup().marked===true", label="控えが届く")
        ed.key("z", ctrl=True)
        wait_until(ed, "window._dbgApp.dirty().lamp===false", label="元に戻す")
        wait_for(ed, lambda: _runs(ed) == [], "元に戻すと消える")
        ed.key("z", ctrl=True, shift=True)
        wait_until(ed, "window._dbgApp.dirty().lamp===true", label="やり直す")
        clock_forward(ed, 125)
        wait_for(ed, lambda: len(_runs(ed)) == 1, "やり直した編集は、同じ中身でもまた印が付く")
        wait_until(ed, "window._dbgApp.backup().marked===true", label="控えが届く")
        file_menu(ed, "new")
        wait_dialog(ed)
        dialog_click(ed, 1)
        wait_for(ed, lambda: _runs(ed) == [], "「保存せずに続行」で消える")
    finally:
        backups_clear(ed)
    t.no_errors()


def test_recover_with_double_clicked_file(t):
    '''.nlmf のダブルクリックで起動した時: 先にそのファイルを開き、その後で控えの事を聞く（いま開いているファイルの名前と、代わりに開く旨）。戻せば控えに替わり、開いたファイルへは書かない。ほかにも落ちた回があれば数を伝える'''
    ed = open_fixture(t, "basic")
    backups_clear(ed)
    p = Path(tempfile.mkdtemp(prefix="nlm_recover_")) / "別の歌.nlmf"
    pj = json.loads(project_text(ed)); pj["bpm"] = 111
    p.write_text(json.dumps(pj, ensure_ascii=False), encoding="utf-8")
    ed._serve.OPEN_FILE = str(p)
    try:
        _crashed(ed, name="古い.nlmf", bpm=133, ago=9000, pid=4294967290)
        _crashed(ed)
        _restart(ed)
        s = _text(ed)
        t.eq((ed.js("window._dbgApp.state().BPM"), ed.js("window._dbgApp.backup().name")), (111, "別の歌.nlmf"), "ファイルを先に開く")
        t.ok("いまは「別の歌.nlmf」を開いています" in s and "代わりにバックアップを開きます" in s and "歌.nlmf" in s and "ほかにも" in s and "1 件" in s, f"控えの事も知らせる: {s}")
        before = p.read_bytes()
        _click_el(ed, "#bakRecYes")
        wait_until(ed, f"!({DLG})&&window._dbgApp.state().BPM===140&&window._dbgApp.dirty().lamp===true", label="控えに替わる")
        t.eq((ed.js("window._dbgApp.backup().native"), p.read_bytes()), (False, before), "ダブルクリックのファイルへは書かない")
        wait_for(ed, lambda: len(_runs(ed)) == 1 and not _runs(ed)[0].startswith("42949672"), "ほかの回の印も片付く")
    finally:
        ed._serve.OPEN_FILE = ""
        backups_clear(ed)
    t.no_errors()


def test_recover_before_update_notice(t):
    '''起動の時の順番: 更新の知らせは、控えの問い合わせに答えてから出る（画面を重ねない）'''
    ed = open_fixture(t, "basic")
    backups_clear(ed)
    _crashed(ed)
    backups(ed).clear()
    ident = pu_on_load(ed, cfg_rating_newer())
    try:
        ed.reload(clear_storage=False)
        _text(ed)
        ed.wait(3.6)
        t.eq((ed.js(DLG), ed.js("!!document.getElementById('updDlgBg')"), ed.js("window.__pu.calls.length")), (True, False, 0), "答えるまで、更新は確かめもしない")
        _click_el(ed, "#bakRecNo")
        wait_until(ed, "!!document.getElementById('updDlgBg')", timeout=12, label="答えた後に更新の知らせ")
        t.eq(ed.js(DLG), False, "重ならない")
    finally:
        pu_off(ed, ident)
        backups_clear(ed)
    t.no_errors()


def test_recover_default_is_silent(t):
    '''落ちた回の印があっても、印を付けない起動（python serve.py・テストの既定）では聞かない。更新の確認などの起動の時の処理は続く'''
    ed = open_fixture(t, "basic")
    backups_clear(ed)
    _crashed(ed)
    backups(ed)._run = None
    try:
        ed.reload(clear_storage=False)
        _never(t, ed, "聞かない")
        t.eq(_runs(ed), ["4294967294-1.json"], "印には触らない（次に exe で起動した時に聞く）")
    finally:
        backups_clear(ed)
    t.eq(toast(ed), "", "何も出ない")
    t.no_errors()


def _orig(ed, bpm=111, name="歌.nlmf"):
    """元のファイル（落ちた回に開いていた .nlmf）を一時フォルダに作る。更新時刻は少し前（書き直すと必ず変わる）"""
    p = Path(tempfile.mkdtemp(prefix="nlm_recover_orig_")) / name
    pj = json.loads(project_text(ed)); pj["bpm"] = bpm
    p.write_text(json.dumps(pj, ensure_ascii=False), encoding="utf-8")
    t0 = time.time() - 900
    os.utime(p, (t0, t0))
    return p


def _bpm(p):
    return json.loads(p.read_text(encoding="utf-8"))["bpm"]


def _mine(ed):
    """この回の印（の中身）"""
    b = backups(ed)
    return json.loads(Path(b._run).read_text(encoding="utf-8")) if b._run and Path(b._run).exists() else None


def test_recover_overwrites_original_file(t):
    '''元のファイルが分かっていて、その時のまま: 聞く画面に「保存すると、元のファイルに上書きします」。戻すと保存先が元のファイルになり、
    Ctrl+S は場所を聞かずに（ファイル選びを出さずに）元のファイルへ上書きする。戻した知らせにも書く。この回の印にも元のファイル（続けて落ちても、また戻せる）'''
    ed = open_fixture(t, "basic")
    backups_clear(ed)
    p = _orig(ed)
    try:
        _crashed(ed, file=p)
        _restart(ed)
        s = _text(ed)
        t.ok("保存すると、元のファイル「歌.nlmf」に上書きします（場所は聞きません）" in s and "場所を選びます" not in s, f"上書きする旨: {s}")
        t.ok(str(p.parent) not in s, "場所は出さない")
        _click_el(ed, "#bakRecYes")
        wait_until(ed, f"!({DLG})&&window._dbgApp.state().BPM===140&&window._dbgApp.dirty().lamp===true", label="控えの中身")
        b = ed.js("window._dbgApp.backup()")
        t.eq((b["name"], b["handle"], b["native"], b["target"]["name"], b["target"]["folder"]), ("歌.nlmf", False, True, "歌.nlmf", p.parent.name), "保存先は元のファイル")
        wait_until(ed, "document.getElementById('errToast').textContent.includes('元のファイル「歌.nlmf」に上書きします')", label="戻した知らせ")
        wait_until(ed, "window._dbgApp.backup().marked===true", label="この回の印")
        t.eq((_mine(ed) or {}).get("file", {}).get("path"), str(p), "この回の印にも元のファイル")
        t.eq(_bpm(p), 111, "戻しただけでは書かない")
        install_fake_fs(ed)
        hover_3d(ed); ed.key("s", ctrl=True)
        wait_until(ed, "window._dbgApp.dirty().lamp===false&&document.getElementById('errToast').textContent.includes('プロジェクト保存: 歌.nlmf')", label="保存")
        t.eq((_bpm(p), ed.js("__fake.saveCalls.length"), ed.js("__fake.writes.length")), (140, 0, 0), "場所を聞かずに元のファイルへ")
        wait_for(ed, lambda: _runs(ed) == [], "保存したら印が消える")
        place_at(ed, 2, 1)
        wait_until(ed, "window._dbgApp.dirty().lamp===true", label="次の編集")
        hover_3d(ed); ed.key("s", ctrl=True)
        wait_until(ed, "window._dbgApp.dirty().lamp===false", label="次の保存")
        t.eq((ed.js("__fake.saveCalls.length"), len(json.loads(p.read_text(encoding="utf-8"))["difficulties"]["hardstandard.dat"]["notes"])), (0, 9), "その後もいつもの上書き保存")
        t.eq(sorted(x.name for x in p.parent.iterdir()), ["歌.nlmf"], "隣に何も作らない")
    finally:
        backups_clear(ed)
    t.no_errors()


def test_recover_original_changed_or_missing(t):
    '''元のファイルが、落ちた回の後に書き換えられた・消された時: 聞く画面でそう言い、戻しても保存先は付けない（Ctrl+S は場所を選ぶ）＝元のファイルへ黙って上書きしない'''
    ed = open_fixture(t, "basic")
    try:
        for how in ("changed", "missing"):
            backups_clear(ed)
            p = _orig(ed)
            _crashed(ed, file=p)
            if how == "changed":
                p.write_text(p.read_text(encoding="utf-8") + " ", encoding="utf-8")
            else:
                p.unlink()
            want = p.read_bytes() if p.exists() else None
            _restart(ed)
            s = _text(ed)
            t.ok(("ほかで書き換えられています" if how == "changed" else "見つかりません") in s and "保存する時は場所を選びます" in s and "上書きします" not in s, f"{how}: {s}")
            _click_el(ed, "#bakRecYes")
            wait_until(ed, f"!({DLG})&&window._dbgApp.state().BPM===140", label="控えの中身")
            t.eq(ed.js("window._dbgApp.backup().native"), False, f"{how}: 保存先は付かない")
            wait_until(ed, "document.getElementById('errToast').textContent.includes('保存する時は、場所を選びます')", label="戻した知らせ")
            install_fake_fs(ed)
            hover_3d(ed); ed.key("s", ctrl=True)
            wait_until(ed, "__fake.writes.length===1", label="保存")
            t.eq((ed.js("__fake.saveCalls[0].suggestedName"), p.read_bytes() if p.exists() else None), ("歌.nlmf", want), f"{how}: 場所を選ぶ・元のファイルはそのまま")
    finally:
        backups_clear(ed)
    t.no_errors()


def test_recover_original_changed_before_save(t):
    '''戻した後、最初の保存の前に元のファイルがほかで書き換えられた時: 黙って上書きせず 1 回聞く（既定は［別の場所に保存］）。［別の場所に保存］なら場所を選び、
    ［上書きする］なら元のファイルへ書く。一度書いた後は聞かない'''
    ed = open_fixture(t, "basic")

    def recover_then_touch():
        backups_clear(ed)
        p = _orig(ed)
        _crashed(ed, file=p)
        _restart(ed)
        _text(ed)
        _click_el(ed, "#bakRecYes")
        wait_until(ed, f"!({DLG})&&window._dbgApp.state().BPM===140&&window._dbgApp.backup().native===true", label="元のファイルへ戻す")
        p.write_text(p.read_text(encoding="utf-8").replace('"bpm": 111', '"bpm": 112'), encoding="utf-8")   # ほかで書き換えた
        install_fake_fs(ed)
        hover_3d(ed); ed.key("s", ctrl=True)
        wait_until(ed, "!!document.querySelector('#dirtyDlg .ddBtns button')", label="書き換えられている")
        return p
    try:
        p = recover_then_touch()
        d = ed.js("({text:document.querySelector('#dirtyDlg .ddMsg').textContent, btns:[...document.querySelectorAll('#dirtyDlg .ddBtns button')].map(b=>b.textContent), focus:document.activeElement.textContent})")
        t.eq((d["btns"], d["focus"]), (["上書きする", "別の場所に保存"], "別の場所に保存"), "既定は別の場所")
        t.ok("「歌.nlmf」は、バックアップから戻した後に、ほかで書き換えられています" in d["text"], d["text"])
        _click_el(ed, "#dirtyDlg .ddBtns button:nth-child(2)")
        wait_until(ed, "__fake.writes.length===1&&window._dbgApp.dirty().lamp===false", label="別の場所に保存")
        t.eq((_bpm(p), ed.js("__fake.saveCalls[0].suggestedName"), ed.js("window._dbgApp.backup().native")), (112, "歌.nlmf", False), "元のファイルはそのまま・以後は選んだ所へ")
        p = recover_then_touch()
        _click_el(ed, "#dirtyDlg .ddBtns button:nth-child(1)")
        wait_until(ed, "window._dbgApp.dirty().lamp===false", label="上書き")
        t.eq((_bpm(p), ed.js("__fake.saveCalls.length"), ed.js("window._dbgApp.backup().native")), (140, 0, True), "［上書きする］で元のファイルへ")
        p.write_text(p.read_text(encoding="utf-8") + " ", encoding="utf-8")
        place_at(ed, 2, 1)
        wait_until(ed, "window._dbgApp.dirty().lamp===true", label="次の編集")
        hover_3d(ed); ed.key("s", ctrl=True)
        wait_until(ed, "window._dbgApp.dirty().lamp===false", label="次の保存")
        t.eq((ed.js("!!document.querySelector('#dirtyDlg')"), ed.js("__fake.saveCalls.length")), (False, 0), "一度書いた後は聞かない（いつもの上書き保存）")
    finally:
        backups_clear(ed)
    t.no_errors()


def test_open_backup_manually_has_no_target(t):
    '''「バックアップから開く…」（手で選んで開く方）は、元のファイルが分かっていても今までどおり保存先を付けない（落ちた後の復活だけが対象）'''
    ed = open_fixture(t, "basic")
    backups_clear(ed)
    p = _orig(ed)
    try:
        _crashed(ed, file=p)
        backups(ed)._run = None
        file_menu(ed, "openbackup")
        wait_until(ed, "document.querySelectorAll('.bkList tr[data-id]').length>0", label="一覧")
        _click_el(ed, "#bakOk")
        wait_until(ed, "window._dbgApp.state().BPM===140&&window._dbgApp.dirty().lamp===true", label="開く")
        t.eq(ed.js("window._dbgApp.backup().native"), False, "保存先は付かない")
    finally:
        backups_clear(ed)
    t.no_errors()
