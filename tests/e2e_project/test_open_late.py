"""プロジェクトを開いた後、音源・書き出し先・カバー画像が遅れて入るのを待っている間の編集（2026-12-17）。
以前は、全部が入り終わった時に「その時の中身」を保存済みの基準にしていた＝待っている間の編集が保存済みと見なされ、未保存のランプ・閉じる時の確認・自動の控えのどれにも
掛からずに失われ得た（NAS の音源・長い曲で待ち時間が長いほど起きやすい）。逆に、遅れて入った物だけで未保存にしてはいけない。
音源の読み込みは、ページ内の偽の pywebview（e2e_misc の misc_helpers）の read_song_file を門（__late）で止め、テストが開けるまで待たせる。"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "e2e_misc"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "e2e_edit"))
from misc_helpers import install_fake_pywebview, native_add_file_from_url, native_add_png   # noqa: E402  e2e_info も読み込み先に足す
from info_helpers import click_sel, to_info, type_text   # noqa: E402
from edit_helpers import hover_off_grid   # noqa: E402
from e2e_helpers import counts, dirty, hover_3d, open_fixture, place_at, wait_until   # noqa: E402
from old_format_helpers import variant   # noqa: E402
from project_helpers import (backup_items, backups_clear, clock_forward, dialog_buttons, dialog_click, file_menu, forget_errors, install_fake_fs,   # noqa: E402
                             queue_open, toast, wait_dialog, wait_for)

FIX = Path(__file__).resolve().parents[2] / "tools" / "fixtures"
SONG = "C:\\NLMTest\\Music\\clicks.wav"
SONG_B = "C:\\NLMTest\\Music\\b.wav"
COVER = "C:\\NLMTest\\Art\\cover.png"
OUT = "D:\\NLMTest\\CustomLevels"
LAMP = "window._dbgApp.dirty().lamp"


def _pj(fx="rich", song=SONG, cover=COVER, out=OUT, **top):
    """素材に、実際のパス（音源・カバー・書き出し先）を入れたプロジェクト。書き出し先は INFO の側だけに入れる＝開いた後の自動の接続が graph.out へ写す（遅れて変わる値）"""
    pj = json.loads((FIX / f"{fx}.nlmf").read_text(encoding="utf-8"))
    pj["graph"]["song"] = dict(pj["graph"].get("song") or {}, name="clicks.wav", nativePath=song)
    if not song:
        pj["graph"]["song"].pop("nativePath")
    if fx == "rich":
        if cover:
            pj["infoGraph"]["nodes"]["c1"]["data"].update(name="cover.png", nativePath=cover)
        if out:
            pj["infoGraph"]["outs"]["o1"].update(outDirName="CustomLevels", outDirPath=out)
    pj.update(top)
    return json.dumps(pj, ensure_ascii=False)


def _page(t):
    """偽の exe 版のページ。音源の読み込みは門が開くまで終わらない"""
    ed = open_fixture(t, "basic")
    backups_clear(ed)
    install_fake_fs(ed)
    _fake_pc(ed)
    return ed


def _fake_pc(ed):
    """音源・カバー・書き出し先がある PC（偽の pywebview）。音源（SONG）の読み込みは __late.open() まで終わらない（SONG_B はすぐ終わる）"""
    install_fake_pywebview(ed, approved=(OUT,))
    for p in (SONG, SONG_B):
        native_add_file_from_url(ed, p, "tools/fixtures/basic.wav")
    native_add_png(ed, COVER, 300, 300)
    ed.js(f"""(()=>{{ const api=window.pywebview.api, of=api.read_song_file, L=window.__late={{start:0,done:0}};
      (L.close=()=>{{ L.gate=new Promise(r=>L.open=r); }})();
      api.read_song_file=async p=>{{ if(p!=={json.dumps(SONG)}) return of(p); L.start++; await L.gate; const j=await of(p); L.done++; return j; }}; return true; }})()""")


def _open(ed, text, name="歌.nlmf", late=True):
    """「開く…」で開き、譜面が出て音源の読み込みを待っている所まで進む（late=False: 遅れる物が無い）"""
    ed.js("document.getElementById('errToast').textContent=''")
    n = ed.js("window.__late.start")
    queue_open(ed, name, text)
    file_menu(ed, "open")
    if late:
        wait_until(ed, f"window.__late.start>{n}", label="音源の読み込みが始まる")


def _finish(ed, name="歌.nlmf"):
    """音源の読み込みを終わらせ、開き終わる（「開きました」）まで待つ"""
    ed.js("window.__late.open()")
    _opened(ed, name)


def _opened(ed, name="歌.nlmf"):
    wait_until(ed, f"document.getElementById('errToast').textContent.includes('開きました: {name}')", label="開き終わる")
    ed.wait(0.6)   # 操作の 0.5 秒後の見直しの後も変わらない事


def _state(ed):
    d = dirty(ed)
    return d["lamp"], d["same"]


def _undo(ed):
    hover_3d(ed)
    ed.key("z", ctrl=True)


def _asks(t, ed, label):
    """新規を選ぶと未保存の確認が出る（閉じる時も同じ判定）→ キャンセル"""
    file_menu(ed, "new")
    wait_dialog(ed)
    t.eq(dialog_buttons(ed), ["保存して続行", "保存せずに続行", "キャンセル"], f"{label}: 未保存の確認")
    dialog_click(ed, 2)
    wait_until(ed, "!document.querySelector('#dirtyDlgBg')", label="キャンセル")


def test_late_edit_place(t):
    '''音源の読み込みを待っている間にノーツを置く: 待っている間も、読み終わった後も未保存（ランプ・新規の確認）。Undo で元に戻すと保存済みに戻る'''
    ed = _page(t)
    _open(ed, _pj())
    t.eq(_state(ed), (False, True), "開いた直後は未保存でない")
    n = place_at(ed, 1, 1)
    wait_until(ed, f"{LAMP}===true", label="待っている間の編集でランプが点く")
    _finish(ed)
    t.ok(ed.js("window._dbgApp.nle().music.audio"), "音源も入った")
    t.eq((counts(ed)["notes"], _state(ed)), (n + 1, (True, False)), "読み終わっても未保存のまま")
    t.eq(json.loads(ed.js("window._dbg.rt.buildProjectText()"))["graph"]["out"]["outDirPath"], OUT, "前提: 開いた後に遅れて変わった値（書き出し先）がある")
    _asks(t, ed, "読み終わった後")
    _undo(ed)
    wait_until(ed, f"{LAMP}===false", label="元に戻すとランプが消える")
    t.eq((counts(ed)["notes"], _state(ed)), (n, (False, True)), "元に戻した中身は保存済み（遅れて入った物は未保存に数えない）")
    ed.key("z", ctrl=True, shift=True)
    wait_until(ed, f"{LAMP}===true", label="やり直すとまた未保存")
    t.no_errors()


def test_late_edit_delete(t):
    '''待っている間にノーツを消す: 同じく未保存のまま。待っている間に Undo で戻した時は、読み終わっても保存済み'''
    ed = _page(t)
    _open(ed, _pj())
    n = counts(ed)["notes"]
    hover_off_grid(ed)
    o = next(o for o in ed.js("window._dbgApp.objScreen()") if o["kind"] == "note" and o["inView"])
    ed.click(o["sx"], o["sy"], button="right")
    wait_until(ed, f"window._dbgApp.state().counts.notes<{n}&&{LAMP}===true", label="待っている間に消す")
    _undo(ed)
    wait_until(ed, f"window._dbgApp.state().counts.notes==={n}&&{LAMP}===false", label="待っている間に戻す")
    ed.key("z", ctrl=True, shift=True)
    wait_until(ed, f"window._dbgApp.state().counts.notes<{n}&&{LAMP}===true", label="やり直す")
    _finish(ed)
    t.eq(_state(ed), (True, False), "読み終わっても未保存のまま")
    _undo(ed)
    wait_until(ed, f"window._dbgApp.state().counts.notes==={n}&&{LAMP}===false", label="元に戻すと保存済み")
    t.no_errors()


def test_late_edit_info(t):
    '''待っている間に INFO の曲名を変える: 未保存のまま・変えた曲名が残る。元の曲名に書き戻すと保存済み（遅れて入った書き出し先は残る）'''
    ed = _page(t)
    _open(ed, _pj())
    to_info(ed)
    name0 = ed.js("window._dbgApp.infoGraph().nodes.m1.data.name")

    def title(s):
        click_sel(ed, "#infoWorld .iGrp[data-node=m1] input[data-f=name]", "曲名")
        ed.key("a", ctrl=True)
        type_text(ed, s)
        ed.key("Enter")
        wait_until(ed, f"window._dbgApp.infoGraph().nodes.m1.data.name==={json.dumps(s)}", label=f"曲名 {s}")
    title("待ち時間の曲名")
    wait_until(ed, f"{LAMP}===true", label="ランプ")
    _finish(ed)
    t.eq((ed.js("window._dbgApp.infoGraph().nodes.m1.data.name"), _state(ed)), ("待ち時間の曲名", (True, False)), "曲名が残り、未保存のまま")
    title(name0)
    wait_until(ed, f"{LAMP}===false", label="元の曲名に戻すと保存済み")
    t.eq(ed.js("window._dbgApp.infoGraph().outs.o1.outDirPath"), OUT, "書き出し先はそのまま")
    t.no_errors()


def test_late_touch_without_edit(t):
    '''待っている間に編集でない操作（クリック・選択・再生位置・キー・画面の切り替え）をしても、遅れて入った物だけで未保存にしない。触らなかった時・音源の無い時・見つからない時・
    書き出し先が許可されていない時・カバーが無い時も同じ'''
    ed = _page(t)
    _open(ed, _pj())
    hover_3d(ed)
    ed.key("a"); ed.key("ArrowRight"); ed.key("ArrowRight"); ed.key("ArrowLeft")
    to_info(ed)
    ed.wait(0.7)
    t.eq((dirty(ed)["inputSinceBase"], _state(ed)), (True, (False, True)), "待っている間: 操作しただけ")
    _finish(ed)
    t.eq(_state(ed), (False, True), "読み終わった後")
    t.eq(json.loads(ed.js("window._dbg.rt.buildProjectText()"))["graph"]["out"]["outDirPath"], OUT, "前提: 遅れて変わった値がある")
    for label, text in (("触らない", _pj()), ("音源が見つからない", _pj(song="C:\\NLMTest\\Music\\無い.wav")), ("音源なし", _pj(song="")),
                        ("カバーが見つからない", _pj(cover="C:\\NLMTest\\Art\\無い.png")), ("書き出し先が許可されていない", _pj(out="D:\\よそ\\Levels")), ("basic", _pj("basic"))):
        _open(ed, text, late=False)
        if label != "触らない":
            wait_until(ed, "window._dbgApp.state().counts.notes>0", label="譜面")
            hover_3d(ed); ed.key("a")
        _opened(ed)
        t.eq(_state(ed), (False, True), f"{label}: 未保存でない")
    t.no_errors()


def test_late_old_formats(t):
    '''古い形式（クリップの外の物をクリップへ入れ直す等）も同じ: 音源を待っている間に触っただけでは未保存にしない・編集は未保存のまま・元に戻すと保存済み'''
    ed = _page(t)
    for v in ("bslm", "v1_full", "v1_flat", "v1_node2", "v2_orphans"):   # 開く時の直し方の違う物だけ（old_format_helpers.VARIANTS のうち）
        fname, text, _want = variant(v)
        pj = json.loads(text)
        pj.setdefault("graph", {})["song"] = dict((pj["graph"].get("song") or {}), name="clicks.wav", nativePath=SONG)
        ed.js("window.__late.close()")
        _open(ed, json.dumps(pj, ensure_ascii=False), name=fname)
        hover_3d(ed); ed.key("a"); ed.key("ArrowRight"); ed.key("ArrowLeft")
        ed.wait(0.6)
        t.eq(_state(ed), (False, True), f"{v}: 触っただけ")
        n = place_at(ed, 1, 1)
        wait_until(ed, f"{LAMP}===true", label=f"{v}: 編集")
        _finish(ed, fname)
        t.eq(_state(ed), (True, False), f"{v}: 読み終わっても未保存のまま")
        _undo(ed)
        wait_until(ed, f"window._dbgApp.state().counts.notes==={n}&&{LAMP}===false", label=f"{v}: 元に戻すと保存済み")
    t.no_errors()


def test_late_auto_backup(t):
    '''待っている間の編集も自動の控えに残る（読み終わるのを待たない）'''
    ed = _page(t)
    _open(ed, _pj())
    n = place_at(ed, 1, 1)
    wait_until(ed, f"{LAMP}===true", label="ランプ")
    clock_forward(ed, 125)
    wait_for(ed, lambda: len(backup_items(ed)) == 1, "待っている間の自動の控え")
    nm, kind, pj = backup_items(ed)[0]
    cur = next(d for d in pj["difficulties"].values() if d["name"] == pj["current"])
    t.eq((nm, kind, len(cur["notes"])), ("歌.nlmf", "auto", n + 1), "置いたノーツが入った控え")
    t.eq(ed.js("window.__late.done"), 0, "前提: 音源はまだ読み終わっていない")
    _finish(ed)
    t.eq(_state(ed), (True, False), "読み終わっても未保存")
    backups_clear(ed)
    t.no_errors()


def test_late_save_while_loading(t):
    '''待っている間に編集して保存する: 保存済みになり、読み終わっても保存済み。その後の編集は未保存'''
    ed = _page(t)
    _open(ed, _pj())
    place_at(ed, 1, 1)
    wait_until(ed, f"{LAMP}===true", label="ランプ")
    ed.key("s", ctrl=True)
    wait_until(ed, f"__fake.writes.length===1&&{LAMP}===false", label="保存")
    ed.key("a")
    _finish(ed)
    t.eq(_state(ed), (False, True), "読み終わっても保存済み")
    place_at(ed, 2, 1)
    wait_until(ed, f"{LAMP}===true", label="次の編集")
    t.no_errors()


def test_late_arrives_while_writing(t):
    '''待っている間に保存し、その書き込みの間に音源・書き出し先が入った: 遅れて入った物だけでは未保存にしない'''
    ed = _page(t)
    _open(ed, _pj())
    place_at(ed, 1, 1)
    wait_until(ed, f"{LAMP}===true", label="ランプ")
    ed.js("""(h=>{ const c=h.createWritable; h.createWritable=async()=>{ const w=await c(); return {write:s=>w.write(s),
      close:async()=>{ await new Promise(r=>window.__go=r); return w.close(); }}; }; return 0; })(__fake.handles.at(-1))""")
    ed.key("s", ctrl=True)
    wait_until(ed, "!!window.__go", label="書き込みの途中")
    _finish(ed)
    t.eq(_state(ed)[0], True, "書き終わるまでは未保存")
    ed.js("window.__go()")
    wait_until(ed, f"__fake.writes.length===1&&{LAMP}===false", label="書き終わる")
    ed.wait(0.6)
    t.eq(_state(ed), (False, True), "保存済み")
    t.no_errors()


def test_late_other_project(t):
    '''音源を待っている間に別のプロジェクトを開く・新規にする: 確認は出ない（編集していない）。後から読み終わった前の音源は入らず、今のプロジェクトの編集は未保存のまま'''
    for how in ("open", "new"):
        ed = _page(t)
        _open(ed, _pj())
        if how == "open":
            _open(ed, _pj("basic", song=SONG_B, bpm=133), name="次.nlmf", late=False)
            _opened(ed, "次.nlmf")
            want = (133, "次.nlmf")
        else:
            file_menu(ed, "new")
            wait_until(ed, "document.getElementById('errToast').textContent.includes('新規プロジェクト')", label="新規")
            want = (120, "")
        place_at(ed, 1, 1)
        wait_until(ed, f"{LAMP}===true", label="編集")
        n = counts(ed)["notes"]
        ed.js("window.__late.open()")
        wait_until(ed, "window.__late.done===1", label="前のプロジェクトの音源を読み終わる")
        ed.wait(1.0)
        t.eq((ed.js("[window._dbgApp.state().BPM,window._dbgApp.backup().name]"), counts(ed)["notes"], _state(ed)), (list(want), n, (True, False)), f"{how}: 今のプロジェクトのまま・未保存のまま")
        t.eq(ed.js("window._dbgApp.nle().music.audio"), how == "open", f"{how}: 前の音源は入らない")
        t.ok("歌.nlmf" not in toast(ed), f"{how}: 前のプロジェクトの知らせを出さない（{toast(ed)}）")
    t.no_errors()


def test_late_music_changed(t):
    '''待っている間に Music を消す: 読み終わっても戻さない（消した編集が残る・未保存のまま）'''
    ed = _page(t)
    _open(ed, _pj())
    hover_3d(ed)
    ed.key("a")
    ed.js("window._dbg.rt.deleteMusic()")
    ed.key("a")
    wait_until(ed, f"{LAMP}===true", label="Music を消す")
    _finish(ed)
    pj = json.loads(ed.js("window._dbg.rt.buildProjectText()"))
    t.eq((bool(pj.get("songDeleted")), ed.js("window._dbgApp.nle().music.audio"), _state(ed)), (True, False, (True, False)), "消したまま・未保存のまま")
    t.no_errors()


def test_late_backup_open(t):
    '''控えを開いた時（保存先が無い）: 待っている間も後も未保存のまま（Undo しても）。待っている間の編集は、次の自動の控えに残る'''
    from project_helpers import backups
    ed = _page(t)
    backups(ed).put("save", "歌.nlmf", "夏の歌", _pj().encode("utf-8"))
    file_menu(ed, "openbackup")
    wait_until(ed, "!!document.querySelector('.bkList tr.on')", label="控えの一覧")
    ed.key("Enter")
    wait_until(ed, "window.__late.start===1", label="音源の読み込みが始まる")
    wait_until(ed, f"{LAMP}===true", label="待っている間も未保存")
    n = place_at(ed, 1, 1)
    ed.wait(0.7)
    ed.js("window.__late.open()")
    wait_until(ed, "document.getElementById('errToast').textContent.includes('のバックアップ')&&window.__late.done===1", label="開き終わる")
    t.eq((counts(ed)["notes"], dirty(ed)["lamp"]), (n + 1, True), "未保存のまま")
    clock_forward(ed, 125)
    wait_for(ed, lambda: [k for _, k, _ in backup_items(ed)] == ["auto", "save"], "待っている間の編集が自動の控えに残る")
    pj = backup_items(ed)[0][2]
    t.eq(len(next(d for d in pj["difficulties"].values() if d["name"] == pj["current"])["notes"]), n + 1, "置いたノーツが入った控え")
    _undo(ed)
    ed.wait(0.8)
    t.eq((counts(ed)["notes"], dirty(ed)["lamp"]), (n, True), "元に戻しても未保存（保存するまで）")
    backups_clear(ed)
    t.no_errors()


def test_sig_rebase(t):
    '''遅れて入った物の差（p→a）だけを基準に足す計算: 利用者が変えた所（基準と p の違い）は基準のまま残り、元に戻すと一致する。同じ所を両方が変えた時は触らない（未保存の側）。
    譜面（d）は見ない・中身でない文字はそのまま・項目の名前が __proto__ でも壊れない'''
    ed = t.fresh()
    s = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))   # noqa: E731  JSON.stringify と同じ書き方
    reb = lambda b, p, a: ed.js(f"window._dbg.rt.sigRebase({json.dumps(b if isinstance(b, str) else s(b))},{json.dumps(s(p))},{json.dumps(s(a))})")   # noqa: E731
    d = {"hard": {"n": [[1, 2]]}}
    base = {"bpm": 120, "ig": {"m": {"name": "元", "sub": ""}}, "graph": {"out": {"dir": ""}, "song": {"name": "x"}}}
    late = {"bpm": 120, "ig": {"m": {"name": "元", "sub": ""}}, "graph": {"out": {"dir": "L", "path": "P"}, "song": {"name": "x"}}}
    t.eq(reb(dict(base, d=d), base, late), s(dict(late, d=d)), "頭をまだ変えていない")
    user = json.loads(s(base)); user["ig"]["m"]["name"] = "変えた"
    ulate = json.loads(s(late)); ulate["ig"]["m"]["name"] = "変えた"
    t.eq(reb(dict(base, d=d), user, ulate), s(dict(late, d=d)), "曲名を変えた後に入った: 元の曲名に戻した中身と同じ基準になる")
    gone = json.loads(s(base)); gone["graph"]["song"] = None
    glate = json.loads(s(late)); glate["graph"]["song"] = None
    t.eq(json.loads(reb(dict(base, d=d), gone, glate)), dict(late, d=d), "Music を消した後に入った")
    both = json.loads(s(base)); both["graph"]["out"]["dir"] = "U"
    t.eq(json.loads(reb(dict(base, d=d), both, late))["graph"]["out"], {"dir": "", "path": "P"}, "同じ所を両方が変えた: 基準のまま（未保存の側）・ほかの所は足す")
    t.eq(reb("(控え)", base, late), "(控え)", "中身でない基準はそのまま")
    pb, pp, pa = ('{"i":{"__proto__":{"x":1},"k":%d},"o":%d}' % v for v in ((1, 0), (2, 0), (2, 5)))
    t.eq(ed.js(f"window._dbg.rt.sigRebase({json.dumps(pb[:-1] + ',' + chr(34) + 'd' + chr(34) + ':{}}')},{json.dumps(pp)},{json.dumps(pa)})"),
         '{"i":{"__proto__":{"x":1},"k":1},"o":5,"d":{}}', "名前が __proto__ の項目")
    t.no_errors()


def test_late_double_clicked(t):
    '''ダブルクリックで開いた時も同じ: 待っている間の編集は未保存のまま・Undo で保存済みに戻る。触るだけなら未保存にしない'''
    p = Path(tempfile.mkdtemp(prefix="nlm_late_")) / "歌.nlmf"
    p.write_text(_pj(), encoding="utf-8")
    for edit in (True, False):
        ed = open_fixture(t, "basic")
        ed._serve.OPEN_FILE = str(p)
        try:
            ed.reload(clear_storage=False)   # 起動の時に開く。開いた後、exe 版の口（pywebview）ができるのを待つ所で止まっている間に、偽の PC を差す
            _fake_pc(ed)
            ed.js("window.dispatchEvent(new Event('pywebviewready')); 0")
            wait_until(ed, "window.__late.start===1", label="音源の読み込みが始まる")
            wait_until(ed, "window._dbgApp.state().camMode==='place'&&window._dbgApp.backup().name==='歌.nlmf'", label="ファイルの譜面")
            n = counts(ed)["notes"]
            place_at(ed, 1, 1) if edit else (hover_3d(ed), ed.key("a"))
            ed.wait(0.7)
            t.eq(_state(ed), (edit, not edit), "待っている間")
            _finish(ed)
            t.eq(_state(ed), (edit, not edit), "読み終わった後")
            if edit:
                _undo(ed)
                wait_until(ed, f"window._dbgApp.state().counts.notes==={n}&&{LAMP}===false", label="元に戻すと保存済み")
        finally:
            ed._serve.OPEN_FILE = ""
    t.no_errors()
