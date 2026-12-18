"""空・壊れた .nlmf を開こうとした時の知らせと、開いたファイルへ書けなかった時の知らせ（2026-12-17）。
以前は、上書き保存の途中でアプリが落ちて 0 バイトになったファイルをダブルクリックすると、何も知らせずに空の画面になった。
今は、空か壊れている事と（その名前の控えがあれば）戻し方を出し、保存先は付けない＝空のファイルへ黙って上書きしない。書く側の仕組みは tests/unit_py/test_open_file_save.py。"""
import errno
import json
import tempfile
from pathlib import Path

from e2e_helpers import counts, dirty, hover_3d, open_fixture, place_at, project, project_text, wait_until
from project_helpers import backup_items, backups, backups_clear, fake, forget_errors, install_fake_fs, queue_open, toast, wait_for

NATIVE = "window._dbgApp.backup()"
HINT = "「ファイル」のメニューの「バックアップから開く…」から戻せます"


def _toast_has(ed, s, label):
    wait_until(ed, f"(e=>e.style.display!=='none'&&e.textContent.includes({json.dumps(s)}))(document.getElementById('errToast'))", label=label)


def _save_asks(t, ed, label):
    """Ctrl+S は保存先を選ばせる（サーバーにも、開こうとしたファイルにも書かない）"""
    install_fake_fs(ed)
    hover_3d(ed)
    ed.key("s", ctrl=True)
    wait_until(ed, "__fake.writes.length>=1", label="保存")
    f = fake(ed)
    t.eq((len(f["saveCalls"]), [w["name"] for w in f["writes"]]), (1, ["a.nlmf"]), f"{label}: 保存先を選ばせる")


def test_double_clicked_broken_file(t):
    '''ダブルクリックで開いたファイルが空・途中で切れている・文字として読めない: 知らせる（その名前の控えがあれば戻し方も）。保存先は付かず、次の保存は場所を選ぶ＝開こうとしたファイルはそのまま'''
    ed = open_fixture(t, "basic")
    text = project_text(ed)
    d = Path(tempfile.mkdtemp(prefix="nlm_broken_"))
    try:
        for label, body, kept in (("空", b"", True), ("途中で切れている", text.encode("utf-8")[:200], False), ("0 で埋まっている", b"\0" * 300, False), ("文字として読めない", b"\xff\xfe\x00{", True)):
            backups_clear(ed)
            if kept:
                backups(ed).put("save", "歌.nlmf", "夏の歌", text.encode("utf-8"))
            backups(ed).put("save", "別の歌.nlmf", "", text.encode("utf-8"))
            p = d / "歌.nlmf"
            p.write_bytes(body)
            ed._serve.OPEN_FILE = str(p)
            ed.reload(clear_storage=False)
            _toast_has(ed, "「歌.nlmf」は空か、壊れています", f"{label}: 知らせる")
            t.eq(HINT in toast(ed), kept, f"{label}: 戻し方は、その名前の控えがある時だけ: {toast(ed)}")
            t.eq((ed.js(f"{NATIVE}.native"), ed.js(f"{NATIVE}.name"), dirty(ed)["lamp"]), (False, "", False), f"{label}: 保存先は付かない")
            wait_until(ed, "!document.getElementById('bootCover')&&window._dbgApp.state().camMode==='place'", label="起動が終わる")
            _save_asks(t, ed, label)
            t.eq((p.read_bytes(), [x.name for x in d.iterdir()]), (body, ["歌.nlmf"]), f"{label}: 開こうとしたファイルはそのまま")
            forget_errors(ed, "壊れています")
        ed._serve.OPEN_FILE = ""
        ed.reload(clear_storage=False)
        ed.wait(0.5)
        t.eq(toast(ed), "", "ファイルを渡されていない、ふつうの起動では何も知らせない")
    finally:
        ed._serve.OPEN_FILE = ""
        backups_clear(ed)
    t.no_errors()


def test_open_picker_broken_file(t):
    '''「開く…」で空・壊れたファイルを選んだ時も同じ知らせ。今開いているプロジェクトと、その保存先は変わらない（選んだ壊れたファイルへは書かない）'''
    ed = open_fixture(t, "basic")
    text = project_text(ed)
    backups_clear(ed)
    try:
        backups(ed).put("save", "控えあり.nlmf", "", text.encode("utf-8"))
        install_fake_fs(ed)
        queue_open(ed, "元.nlmf", text)
        hover_3d(ed)
        ed.key("o", ctrl=True)
        wait_until(ed, f"{NATIVE}.name==='元.nlmf'", label="準備: 1 つ開く")
        _toast_has(ed, "開きました", "準備: 開き終わる")
        before = project(ed)
        for name, body, kept in (("控えあり.nlmf", "", True), ("控えなし.nlmf", text[:300], False)):
            queue_open(ed, name, body)
            ed.key("o", ctrl=True)
            _toast_has(ed, f"「{name}」は空か、壊れています", f"{name}: 知らせる")
            t.eq(HINT in toast(ed), kept, f"{name}: 戻し方: {toast(ed)}")
            t.eq((project(ed), ed.js(f"{NATIVE}.name"), dirty(ed)["lamp"]), (before, "元.nlmf", False), f"{name}: 今のプロジェクト・保存先はそのまま")
        forget_errors(ed, "壊れています")
        n = place_at(ed, 1, 1)
        ed.key("s", ctrl=True)
        wait_until(ed, "__fake.writes.length===1&&window._dbgApp.dirty().lamp===false", label="保存")
        w = fake(ed)["writes"][0]
        t.eq((w["name"], len(json.loads(w["text"])["difficulties"]["hardstandard.dat"]["notes"])), ("元.nlmf", n + 1), "前に開いていたファイルへ書く")
    finally:
        backups_clear(ed)
    t.no_errors()


def test_double_clicked_save_failures(t):
    '''ダブルクリックで開いたファイルへ書けなかった時（空き容量・読み取り専用）: 訳を知らせ、ファイルは元の中身・未保存のまま。書けるようになれば、もう一度の保存で入る'''
    ed = open_fixture(t, "basic")
    d = Path(tempfile.mkdtemp(prefix="nlm_savefail_"))
    p = d / "歌.nlmf"
    p.write_text(project_text(ed), encoding="utf-8")
    old = p.read_bytes()
    backups_clear(ed)
    ed._serve.OPEN_FILE = str(p)
    real = ed._serve.os.fsync

    def full(*a):
        raise OSError(errno.ENOSPC, "No space left on device")
    try:
        ed.reload(clear_storage=False)
        wait_until(ed, f"{NATIVE}.native&&window._dbgApp.state().camMode==='place'&&window._dbgApp.state().counts.notes>0", label="ファイルを開く")
        _toast_has(ed, "開きました", "開き終わる")
        n = place_at(ed, 1, 1) + 1
        wait_until(ed, "window._dbgApp.dirty().lamp===true", label="編集で未保存")
        for label, on, off, want in (("空き容量", lambda: setattr(ed._serve.os, "fsync", full), lambda: setattr(ed._serve.os, "fsync", real), "空き容量が足りません（元のファイルは変えていません）"),
                                     ("読み取り専用", lambda: p.chmod(0o400), lambda: p.chmod(0o600), "読み取り専用か、ほかのソフトが使っています")):
            on()
            try:
                hover_3d(ed)
                ed.key("s", ctrl=True)
                _toast_has(ed, want, f"{label}: 訳を知らせる")
            finally:
                off()
            t.eq((p.read_bytes() == old, [x.name for x in d.iterdir()], dirty(ed)["lamp"], counts(ed)["notes"]), (True, ["歌.nlmf"], True, n), f"{label}: ファイルは元のまま・未保存のまま")
        forget_errors(ed, "保存失敗")
        ed.key("s", ctrl=True)
        wait_until(ed, "window._dbgApp.dirty().lamp===false", label="書けるようになれば保存できる")
        t.eq(len(json.loads(p.read_text(encoding="utf-8"))["difficulties"]["hardstandard.dat"]["notes"]), n, "編集が入る")
        wait_for(ed, lambda: {("歌.nlmf", "before"), ("歌.nlmf", "save")} <= {(a, b) for a, b, _ in backup_items(ed)}, "控えも残る（上書きする前・保存）")
    finally:
        ed._serve.os.fsync = real
        ed._serve.OPEN_FILE = ""
        backups_clear(ed)
    t.no_errors()
