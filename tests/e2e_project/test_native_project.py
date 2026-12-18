"""exe 版のプロジェクトの「開く…」「名前を付けて保存…」「コピーを保存…」（2026-12-18）: ネイティブのファイル選び（app.py の pick_project_open／pick_project_save）で
選んだ場所をサーバーの表（serve.py の PROJECTS）に入れ、画面は id で読む・書く（/__project/*）＝落ちた後にバックアップから戻した時も、元のファイルへ上書きできる。
ファイル選びはページ内の偽物にし、選んだ事にする場所はテストが本物の表へ入れて id と名前を積む（app.py と同じ形。app.py そのものは unit_py/test_project_files.py）。"""
import json
import tempfile
import time
from pathlib import Path

from e2e_helpers import counts, hover_3d, open_fixture, place_at, project_text, wait_until
from project_helpers import _click_el, backups, backups_clear, clock_forward, file_menu, forget_errors, install_fake_fs, toast, wait_for

_FAKE = r"""(()=>{ const P=window.__pp={open:[],save:[],calls:[]};
  window.pywebview=window.pywebview||{api:{}}; const A=window.pywebview.api;
  A.pick_project_open=async t=>{ P.calls.push(['open',t]); return P.open.shift()||null; };
  A.pick_project_save=async(n,t)=>{ P.calls.push(['save',n,t]); return P.save.shift()||null; };
  return true; })()"""
LAMP = "window._dbgApp.dirty().lamp"


def _page(t):
    ed = open_fixture(t, "basic")
    backups_clear(ed)
    ed.js(_FAKE)
    install_fake_fs(ed)   # ブラウザのファイル選びが呼ばれないことを見る
    return ed


def _dir():
    return Path(tempfile.mkdtemp(prefix="nlm_native_proj_"))


def _file(ed, d, name="歌.nlmf", bpm=111):
    p = d / name
    pj = json.loads(project_text(ed)); pj["bpm"] = bpm
    p.write_text(json.dumps(pj, ensure_ascii=False), encoding="utf-8")
    return p


def _pick_open(ed, p):
    """次の「開く…」で p を選んだ事にする（app.py の pick_project_open と同じ: 表に入れて id と名前）"""
    tid = ed._serve.PROJECTS.add(str(p))
    ed.js(f"__pp.open.push({json.dumps({'id': tid, 'name': p.name})})")
    return tid


def _pick_save(ed, p, exists=False):
    """次の保存のファイル選びで p を選んだ事にする（app.py の pick_project_save と同じ形）"""
    P = ed._serve.PROJECTS
    tid = P.add(str(p))
    ed.js(f"__pp.save.push({json.dumps({'id': tid, **P.info(tid), 'exists': exists})})")
    return tid


def _calls(ed):
    return ed.js("__pp.calls")


def _notes(p):
    return len(json.loads(p.read_text(encoding="utf-8"))["difficulties"]["hardstandard.dat"]["notes"])


def _ctrl_s(ed):
    hover_3d(ed)
    ed.key("s", ctrl=True)


def _edit(ed, x=1, y=1):
    place_at(ed, x, y)
    wait_until(ed, f"{LAMP}===true", label="編集")


def test_native_open_and_save(t):
    '''exe の「開く…」: ネイティブのファイル選びで選んだファイルを開き（サーバーが読む）、Ctrl+S はそこへ場所を聞かずに上書きする（ブラウザのファイル選びは使わない）。
    次の「開く…」は今の保存先の id を渡す（そのフォルダから開く）。編集中の自動のバックアップの「落ちた時の印」には、そのファイルの場所と、開いた時の大きさ・更新時刻が入る'''
    ed = _page(t)
    d = _dir()
    p = _file(ed, d)
    try:
        tid = _pick_open(ed, p)
        file_menu(ed, "open")
        wait_until(ed, "window._dbgApp.state().BPM===111&&document.getElementById('errToast').textContent.includes('開きました')", label="開く")
        b = ed.js("window._dbgApp.backup()")
        t.eq((b["native"], b["handle"], b["name"], b["target"]["id"], b["target"]["folder"], ed.js(LAMP)), (True, False, "歌.nlmf", tid, d.name, False), "保存先は選んだファイル")
        t.eq(_calls(ed), [["open", ""]], "今の保存先が無い時は、ふつうの場所から")
        n = _notes(p)
        _edit(ed)
        _ctrl_s(ed)
        wait_until(ed, f"{LAMP}===false&&document.getElementById('errToast').textContent.includes('プロジェクト保存: 歌.nlmf')", label="保存")
        t.eq((_notes(p), ed.js("__fake.saveCalls.length+__fake.openCalls.length"), len(_calls(ed))), (n + 1, 0, 1), "場所を聞かずに上書き")
        t.eq(sorted(x.name for x in d.iterdir()), ["歌.nlmf"], "隣に何も作らない")
        st = p.stat()
        B = backups(ed)
        B.track_runs()
        _edit(ed, 2, 1)
        clock_forward(ed, 125)
        wait_for(ed, lambda: B._run and Path(B._run).exists(), "自動のバックアップと落ちた時の印")
        t.eq(json.loads(Path(B._run).read_text(encoding="utf-8")).get("file"), {"path": str(p), "size": st.st_size, "mtime": st.st_mtime_ns}, "印に元のファイル")
        ed.js("__pp.open.push(null)")
        file_menu(ed, "open")
        ed.js("document.querySelectorAll('#dirtyDlg .ddBtns button')[1]&&document.querySelectorAll('#dirtyDlg .ddBtns button')[1].click()")   # 保存せずに続行
        wait_until(ed, "__pp.calls.length===2", label="もう一度開く")
        t.eq(_calls(ed)[1], ["open", tid], "今の保存先の id を渡す（場所ではない）")
        t.eq(ed.js("window._dbgApp.backup().native"), True, "取り消し＝今のまま")
    finally:
        backups_clear(ed)
    t.no_errors()


def test_native_save_as_and_copy(t):
    '''保存先の無いプロジェクトの Ctrl+S・「名前を付けて保存…」はネイティブのファイル選び（勧める名前・今の保存先の id を渡す）→ 選んだファイルが以後の保存先。
    「コピーを保存…」は選んだファイルへ書くだけ（保存先・未保存のランプは変えない）。新規にすると保存先は外れる'''
    ed = _page(t)
    d = _dir()
    try:
        _edit(ed)
        a, b, c = d / "一.nlmf", d / "二.nlmf", d / "写し.nlmf"
        ta = _pick_save(ed, a)
        _ctrl_s(ed)
        wait_until(ed, f"{LAMP}===false&&window._dbgApp.backup().native===true", label="保存先を選んで保存")
        t.eq((_calls(ed), _notes(a), ed.js("window._dbgApp.backup().name")), ([["save", "project.nlmf", ""]], counts(ed)["notes"], "一.nlmf"), "選んだファイルへ")
        _edit(ed, 2, 1)
        _ctrl_s(ed)
        wait_until(ed, f"{LAMP}===false", label="上書き")
        t.eq((len(_calls(ed)), _notes(a)), (1, counts(ed)["notes"]), "次からは聞かない")
        tb = _pick_save(ed, b)
        file_menu(ed, "saveas")
        wait_until(ed, "window._dbgApp.backup().name==='二.nlmf'&&document.getElementById('errToast').textContent.includes('プロジェクト保存: 二.nlmf')", label="名前を付けて保存")
        t.eq((_calls(ed)[-1], ed.js("window._dbgApp.backup().target.id")), (["save", "一.nlmf", ta], tb), "勧める名前・今の保存先の id")
        _edit(ed, 3, 1)
        _pick_save(ed, c)
        file_menu(ed, "savecopy")
        wait_until(ed, "document.getElementById('errToast').textContent.includes('コピーを保存: 写し.nlmf')", label="コピー")
        t.eq((_calls(ed)[-1], _notes(c), ed.js("window._dbgApp.backup().name"), ed.js(LAMP)), (["save", "project_copy.nlmf", tb], counts(ed)["notes"], "二.nlmf", True), "コピーは保存先・ランプを変えない")
        t.eq(ed.js("__fake.saveCalls.length+__fake.openCalls.length"), 0, "ブラウザのファイル選びは使わない")
        file_menu(ed, "new")
        ed.js("document.querySelectorAll('#dirtyDlg .ddBtns button')[1]&&document.querySelectorAll('#dirtyDlg .ddBtns button')[1].click()")
        wait_until(ed, "window._dbgApp.backup().native===false&&window._dbgApp.backup().target===null", label="新規で保存先は外れる")
        t.eq(sorted(x.name for x in d.iterdir()), ["一.nlmf", "二.nlmf", "写し.nlmf"], "作ったファイル")
    finally:
        backups_clear(ed)
    t.no_errors()


def test_native_save_pick_checks(t):
    '''保存のファイル選びの後: 足した .nlmf の名前のファイルが前からあれば聞き直す（［キャンセル］でもう一度選ぶ）。選んだ所が書き出した譜面のフォルダの中なら知らせる
    （［別の場所に保存］でもう一度選ぶ・「今のファイルはそのまま」の注は出さない）。ファイル選びを取り消せば何も書かない'''
    ed = _page(t)
    d = _dir()
    m = d / "My Map"
    m.mkdir()
    (m / "Info.dat").write_text("{}")
    try:
        _edit(ed)
        (d / "a.b.nlmf").write_text("{}", encoding="utf-8")
        _pick_save(ed, d / "a.b.nlmf", exists=True)
        _pick_save(ed, m / "譜面の中.nlmf")
        _pick_save(ed, d / "外.nlmf")
        _ctrl_s(ed)
        wait_until(ed, "!!document.querySelector('#dirtyDlg .ddBtns button')", label="もうある")
        t.ok("「a.b.nlmf」はもうあります。上書きしますか？" in ed.js("document.querySelector('#dirtyDlg .ddMsg').textContent"), "足した名前が前からある")
        _click_el(ed, "#dirtyDlg .ddBtns button:nth-child(2)")
        wait_until(ed, "!!document.querySelector('#dirtyDlg[data-dlg=savePlace]')", label="置き場所の注意")
        dl = ed.js("({head:document.querySelector('#dirtyDlg .plHead').textContent, note:!!document.querySelector('#dirtyDlg .plNote')})")
        t.eq((dl["head"], dl["note"]), ("保存先が、書き出した譜面のフォルダ（My Map）の中です", False), "譜面のフォルダの中")
        _click_el(ed, "#placeOther")
        wait_until(ed, f"{LAMP}===false&&window._dbgApp.backup().name==='外.nlmf'", label="選び直して保存")
        t.eq((len(_calls(ed)), (d / "a.b.nlmf").read_text(encoding="utf-8"), (m / "譜面の中.nlmf").exists(), (d / "外.nlmf").exists()), (3, "{}", False, True), "選び直した所だけに書く")
        _edit(ed, 2, 1)
        file_menu(ed, "saveas")
        wait_until(ed, "__pp.calls.length===4", label="取り消し")
        ed.wait(0.5)
        t.eq((ed.js("window._dbgApp.backup().name"), ed.js(LAMP), toast(ed).startswith("保存失敗")), ("外.nlmf", True, False), "取り消し＝今のまま")
    finally:
        backups_clear(ed)
    t.no_errors()


def test_native_open_errors(t):
    '''「開く…」で選んだ物が開けない時: 別の種類（bad-ext）・空／壊れている・読めない＝知らせるだけで、今のプロジェクトと保存先はそのまま'''
    ed = _page(t)
    d = _dir()
    try:
        keep = ed.js("window._dbgApp.state().counts.notes")
        ed.js("__pp.open.push({error:'bad-ext',name:'a.txt'})")
        file_menu(ed, "open")
        wait_until(ed, "document.getElementById('errToast').textContent.includes('nlmf形式ではありません')", label="別の種類")
        p = d / "空.nlmf"
        p.write_text("", encoding="utf-8")
        _pick_open(ed, p)
        file_menu(ed, "open")
        wait_until(ed, "document.getElementById('errToast').textContent.includes('「空.nlmf」は空か、壊れています')", label="空")
        p.write_bytes(b"\xff\xfe\x00{")
        _pick_open(ed, p)
        file_menu(ed, "open")
        ed.wait(0.3)
        wait_until(ed, "document.getElementById('errToast').textContent.includes('「空.nlmf」は空か、壊れています')", label="文字として読めない")
        q = d / "消えた.nlmf"
        q.write_text("{}", encoding="utf-8")
        _pick_open(ed, q)
        q.unlink()
        file_menu(ed, "open")
        wait_until(ed, "document.getElementById('errToast').textContent.includes('ファイルを読めません')", label="読めない")
        t.eq((ed.js("window._dbgApp.state().counts.notes"), ed.js("window._dbgApp.backup().native")), (keep, False), "今のプロジェクトのまま")
        for x in ("nlmf形式ではありません", "は空か、壊れています", "ファイルを読めません"):
            forget_errors(ed, x)   # わざと出した知らせ
    finally:
        backups_clear(ed)
    t.no_errors()
