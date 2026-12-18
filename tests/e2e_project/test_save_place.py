"""プロジェクト（.nlmf）の置き場所の注意（2026-12-17・js/project/save-place.js）: 保存先が書き出した譜面のフォルダ（Info.dat のあるフォルダ）の中だと分かった時に知らせる。
ブラウザ版はブラウザの中のファイル（OPFS＝本物の FileSystemHandle。選んだだけで空のファイルができるのも本物のファイル選びと同じ）・exe 版は偽の pywebview（misc_helpers）と、
ダブルクリックで開いたファイル（serve.py の OPEN_FILE を一時フォルダのファイルにする）で確かめる。"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "e2e_misc"))
from misc_helpers import OUT, OUT_BASE, export_click, install_fake_pywebview, native_queue, stub_convert   # noqa: E402  e2e_info も読み込み先に足す
from info_helpers import click_sel, to_info, wait_until   # noqa: E402
from e2e_helpers import hover_3d, open_fixture, place_at, project_text   # noqa: E402
from project_helpers import _click_el, backups_clear, dialog_click, file_menu, wait_dialog   # noqa: E402

DLG = "!!document.querySelector('#dirtyDlg[data-dlg=savePlace]')"
_OPFS_JS = r"""(async()=>{
  const root=await navigator.storage.getDirectory();
  for await(const n of root.keys()) await root.removeEntry(n,{recursive:true});
  const cl=await root.getDirectoryHandle('CustomLevels',{create:true}), docs=await root.getDirectoryHandle('Documents',{create:true});
  const O=window.__op={root,cl,docs,next:[],calls:[]};   // next＝次に選ぶ場所 [フォルダ, 名前]
  const at=async d=>d==='docs'?docs:d==='cl'?cl:await cl.getDirectoryHandle(d,{create:true});
  O.files=async d=>{ const out={}; for await(const [n,h] of (await at(d)).entries()) if(h.kind==='file') out[n]=(await h.getFile()).size; return out; };
  O.text=async(d,n)=>(await (await (await at(d)).getFileHandle(n)).getFile()).text();
  O.put=async(d,n,t)=>{ const h=await (await at(d)).getFileHandle(n,{create:true}), w=await h.createWritable(); await w.write(t); await w.close(); return h; };
  window.showDirectoryPicker=async()=>cl;
  window.showSaveFilePicker=async o=>{ O.calls.push(o.suggestedName); const p=O.next.shift(); if(!p) throw new DOMException('cancel','AbortError');
    return (await at(p[0])).getFileHandle(p[1],{create:true}); };
  window.showOpenFilePicker=async()=>{ const p=O.next.shift(); if(!p) throw new DOMException('cancel','AbortError'); return [await (await at(p[0])).getFileHandle(p[1])]; };
  return true; })()"""


def _setup(t, folder="my map", export=True):
    """書き出し先をつないで、譜面のフォルダ（folder）へ書き出した状態にする"""
    ed = open_fixture(t, "rich")
    backups_clear(ed)
    ed.js(_OPFS_JS)
    stub_convert(ed)
    if export:
        to_info(ed)
        click_sel(ed, f"{OUT} .oPick", "出力フォルダを選択")
        wait_until(ed, "window._dbgApp.infoGraph().outs.o1.outDirName==='CustomLevels'", label="書き出し先")
        _export(ed, folder)
    return ed


def _export(ed, folder):
    ed.js("document.getElementById('errToast').textContent=''")
    export_click(ed, folder)
    wait_until(ed, "document.getElementById('errToast').textContent.includes('書き出しました')", label="書き出し")


def _next(ed, *places):
    ed.js(f"__op.next={json.dumps([list(p) for p in places])}; __op.calls.length=0")


def _files(ed, d):
    return ed.js(f"__op.files({json.dumps(d)})")


def _dlg(ed):
    wait_until(ed, DLG, label="置き場所の注意")
    return ed.js("""(()=>{ const d=document.getElementById('dirtyDlg'); return {head:d.querySelector('.plHead').textContent, body:d.querySelector('.plBody').textContent,
      note:(d.querySelector('.plNote')||{}).textContent||'', btns:[...d.querySelectorAll('.ddBtns button')].map(b=>b.textContent)}; })()""")


def _saved(ed, name):
    wait_until(ed, f"document.getElementById('errToast').textContent.includes({json.dumps('プロジェクト保存: ' + name)})", label=f"{name} に保存")
    wait_until(ed, "window._dbgApp.dirty().lamp===false", label="未保存が消える")


def _edit(ed, x=1, y=1):
    ed.js("document.getElementById('errToast').textContent=''")
    place_at(ed, x, y)
    wait_until(ed, "window._dbgApp.dirty().lamp===true", label="編集")


def _ctrl_s(ed):
    hover_3d(ed)
    ed.key("s", ctrl=True)


def test_place_warn_on_pick(t):
    '''保存先に譜面のフォルダの中を選んだ時: 理由を知らせ、［別の場所に保存］で選び直せて、譜面のフォルダに空のファイルを残さない。Esc は保存をやめる（同じく残さない）'''
    ed = _setup(t)
    _edit(ed)
    before = _files(ed, "my map")
    _next(ed, ("my map", "song.nlmf"), ("docs", "song.nlmf"))
    _ctrl_s(ed)
    d = _dlg(ed)
    t.eq(d["head"], "保存先が、書き出した譜面のフォルダ（my map）の中です", "題")
    t.ok("公式エディタ" in d["body"] and "消えることがあるようです" in d["body"] and d["note"] == "", f"理由: {d}")
    t.eq(d["btns"], ["別の場所に保存", "このまま保存"], "ボタン")
    _click_el(ed, "#placeOther")
    _saved(ed, "song.nlmf")
    t.eq((_files(ed, "my map"), list(_files(ed, "docs"))), (before, ["song.nlmf"]), "譜面のフォルダに空のファイルが残らず、選び直した所に保存される")
    t.eq(json.loads(ed.js("__op.text('docs','song.nlmf')"))["format"], "nlmf", "中身")
    _edit(ed, 2, 1)
    _next(ed)
    _ctrl_s(ed)
    _saved(ed, "song.nlmf")
    t.eq((ed.js(DLG), ed.js("__op.calls.length")), (False, 0), "選び直した後は、聞かずに同じ所へ")
    # Esc＝保存をやめる
    _edit(ed, 3, 1)
    _next(ed, ("my map", "other.nlmf"))
    file_menu(ed, "saveas")
    _dlg(ed)
    ed.key("Escape")
    wait_until(ed, f"!({DLG})", label="閉じる")
    ed.wait(0.4)
    t.eq((_files(ed, "my map"), ed.js("window._dbgApp.dirty().lamp"), ed.js("window._dbgApp.backup().name")), (before, True, "song.nlmf"), "空のファイルが残らない・未保存のまま・前の保存先のまま")
    t.no_errors()


def test_place_keep_is_remembered(t):
    '''［このまま保存］なら、そこへ保存し、同じファイルの事は二度と聞かない（開き直して上書きしても）。譜面のフォルダの外・同じ名前の別のファイルでは聞かない'''
    ed = _setup(t)
    _edit(ed)
    _next(ed, ("my map", "song.nlmf"))
    _ctrl_s(ed)
    _dlg(ed)
    _click_el(ed, "#placeKeep")
    _saved(ed, "song.nlmf")
    t.ok(_files(ed, "my map")["song.nlmf"] > 100, "そのまま保存される")
    _edit(ed, 2, 1)
    _ctrl_s(ed)
    _saved(ed, "song.nlmf")
    _next(ed, ("my map", "song.nlmf"))
    file_menu(ed, "open")
    wait_until(ed, "document.getElementById('errToast').textContent.includes('開きました')", label="開き直す")
    _edit(ed, 3, 1)
    _ctrl_s(ed)
    _saved(ed, "song.nlmf")
    t.eq(ed.js(DLG), False, "二度と聞かない")
    _edit(ed, 1, 2)
    _next(ed, ("docs", "song.nlmf"))
    file_menu(ed, "saveas")
    _saved(ed, "song.nlmf")
    t.eq((ed.js(DLG), list(_files(ed, "docs"))), (False, ["song.nlmf"]), "同じ名前の別のファイル（譜面のフォルダの外）では聞かない")
    t.no_errors()


def test_place_existing_file(t):
    '''譜面のフォルダにある .nlmf を開いて上書きする時: 書く前に知らせ、［別の場所に保存］なら元のファイルには書かず、新しい所が保存先になる。つないでいない書き出し先・まだ書き出していないフォルダでは分からない＝聞かない'''
    ed = _setup(t)
    text = project_text(ed)
    ed.js(f"__op.put('my map','old.nlmf',{json.dumps(text)})")
    _next(ed, ("my map", "old.nlmf"))
    file_menu(ed, "open")
    wait_dialog(ed)   # 書き出しの設定を変えた分が未保存
    dialog_click(ed, 1)
    wait_until(ed, "window._dbgApp.backup().name==='old.nlmf'&&document.getElementById('errToast').textContent.includes('開きました')", label="開く")
    to_info(ed)   # 開き直すと書き出し先はつなぎ直しになる（ブラウザ版）＝つなぐまでは分からない
    _edit(ed)
    _ctrl_s(ed)
    _saved(ed, "old.nlmf")
    t.eq(ed.js(DLG), False, "書き出し先をつないでいない時は分からない")
    click_sel(ed, f"{OUT} .oPick", "出力フォルダを選択")
    wait_until(ed, "window._dbgApp.infoGraph().outs.o1.outDirName==='CustomLevels'", label="書き出し先")
    _edit(ed, 2, 1)
    keep = ed.js("__op.text('my map','old.nlmf')")
    _next(ed, ("docs", "new.nlmf"))
    _ctrl_s(ed)
    d = _dlg(ed)
    t.eq(d["note"], "別の場所に保存しても、今のファイルはそのまま残ります。", "今のファイルの事")
    _click_el(ed, "#placeOther")
    _saved(ed, "new.nlmf")
    t.eq((ed.js("__op.text('my map','old.nlmf')"), ed.js("__op.calls"), ed.js("window._dbgApp.backup().name")), (keep, ["old.nlmf"], "new.nlmf"), "元のファイルには書かない・元の名前を勧める・新しい所が保存先")
    t.no_errors()


def test_place_after_export(t):
    '''書き出した直後、今のプロジェクトがその譜面のフォルダの中にあれば知らせる（急に出るので Enter では押さない）。［別の場所に保存］で名前を付けて保存へ。［このままにする］なら次から聞かない'''
    ed = _setup(t, export=False)
    _edit(ed)
    _next(ed, ("second", "p.nlmf"))
    _ctrl_s(ed)
    _saved(ed, "p.nlmf")   # まだ書き出していないフォルダ＝分からない
    to_info(ed)
    click_sel(ed, f"{OUT} .oPick", "出力フォルダを選択")
    wait_until(ed, "window._dbgApp.infoGraph().outs.o1.outDirName==='CustomLevels'", label="書き出し先")
    _export(ed, "second")
    d = _dlg(ed)
    t.eq((d["head"], d["btns"]), ("プロジェクト「p.nlmf」が、書き出した譜面のフォルダ（second）の中にあります", ["別の場所に保存", "このままにする"]), "書き出しの後の知らせ")
    ed.key("Enter"); ed.key(" ")
    t.eq(ed.js(DLG), True, "Enter・Space では押さない")
    _next(ed, ("docs", "p2.nlmf"))
    _click_el(ed, "#placeOther")
    _saved(ed, "p2.nlmf")
    t.eq(list(_files(ed, "docs")), ["p2.nlmf"], "別の場所に保存")
    _export(ed, "second")
    ed.wait(0.8)
    t.eq(ed.js(DLG), False, "譜面のフォルダの外なら出ない")
    t.no_errors()


def test_place_native_handles(t):
    '''exe 版: 書き出し先が実パスの時も、選んだファイルと大きさ・更新時刻が同じファイルが譜面のフォルダにあれば分かる（同じ名前でも中身の違うファイルとは区別する）'''
    ed = open_fixture(t, "rich")
    backups_clear(ed)
    install_fake_pywebview(ed)
    stub_convert(ed)
    to_info(ed)
    native_queue(ed, "folder", OUT_BASE)
    click_sel(ed, f"{OUT} .oPick", "出力フォルダを選択")
    wait_until(ed, f"window._dbgApp.infoGraph().outs.o1.outDirPath==={json.dumps(OUT_BASE)}", label="書き出し先")
    _export(ed, "natmap")
    # 選んだファイル: size バイト・更新時刻 mt（秒）。譜面のフォルダの同じ名前のファイルは 0 バイト・1700000100.25 秒
    ed.js(f"""(()=>{{ window.__nat.addFile({json.dumps(OUT_BASE + chr(92) + 'natmap' + chr(92) + 's.nlmf')},'',1700000100.25); window.__w=[];
      const mk=(n,mt)=>({{kind:'file',name:n,text:'',removed:false,async getFile(){{ return new File([this.text],n,{{lastModified:mt}}); }},async queryPermission(){{ return 'granted'; }},
        async remove(){{ this.removed=true; }},async createWritable(){{ const h=this; let b=''; return {{async write(s){{ b+=s; }},async close(){{ h.text=b; __w.push(n+':'+mt); }}}}; }}}});
      window.__hs=[mk('s.nlmf',1700000100250),mk('s.nlmf',1600000000000)]; window.__i=0; window.showSaveFilePicker=async()=>window.__hs[window.__i++]; return true; }})()""")
    _edit(ed)
    _ctrl_s(ed)
    t.ok("（natmap）" in _dlg(ed)["head"], "大きさと更新時刻が同じ＝譜面のフォルダの中")
    _click_el(ed, "#placeOther")
    _saved(ed, "s.nlmf")
    t.eq((ed.js("__hs[0].removed"), ed.js("__w")), (True, ["s.nlmf:1600000000000"]), "空のファイルを消し、同じ名前でも別のファイルには聞かずに保存する")
    t.no_errors()


def test_place_double_clicked_file(t):
    '''exe 版・ダブルクリックで開いたファイルの隣に Info.dat がある時: 最初の保存で知らせる。［このまま保存］なら書き戻し、次から聞かない。［別の場所に保存］なら元のファイルには書かない'''
    ed = open_fixture(t, "basic")
    backups_clear(ed)
    text = project_text(ed)
    d = Path(tempfile.mkdtemp(prefix="nlm_place_")) / "Some Map"
    d.mkdir()
    (d / "歌.nlmf").write_text(text, encoding="utf-8")
    (d / "Info.dat").write_text("{}")
    ed._serve.OPEN_FILE = str(d / "歌.nlmf")
    try:
        ed.reload(clear_storage=False)
        wait_until(ed, "window._dbgApp.backup().native===true&&document.getElementById('errToast').textContent.includes('開きました')", label="ダブルクリックのファイルを開き終わる")
        ed.js(_OPFS_JS)
        _edit(ed)
        _next(ed, ("docs", "外.nlmf"))
        _ctrl_s(ed)
        t.eq(_dlg(ed)["head"], "保存先が、書き出した譜面のフォルダ（Some Map）の中です", "フォルダの名前")
        ed.key("Escape")
        wait_until(ed, f"!({DLG})", label="やめる")
        t.eq((d / "歌.nlmf").read_text(encoding="utf-8"), text, "まだ書かない")
        _ctrl_s(ed)
        _dlg(ed)
        _click_el(ed, "#placeKeep")
        _saved(ed, "歌.nlmf")
        t.eq(len(json.loads((d / "歌.nlmf").read_text(encoding="utf-8"))["difficulties"]["hardstandard.dat"]["notes"]), 9, "このまま保存")
        t.eq(sorted(p.name for p in d.iterdir()), ["Info.dat", "歌.nlmf"], "隣に控えを作らない")
        _edit(ed, 2, 1)
        _ctrl_s(ed)
        _saved(ed, "歌.nlmf")
        t.eq(ed.js(DLG), False, "次から聞かない")
        ed.js("localStorage.removeItem('bsnm_placeOk')")
        kept = (d / "歌.nlmf").read_text(encoding="utf-8")
        _edit(ed, 3, 1)
        _ctrl_s(ed)
        _dlg(ed)
        _click_el(ed, "#placeOther")
        _saved(ed, "外.nlmf")
        t.eq(((d / "歌.nlmf").read_text(encoding="utf-8"), list(_files(ed, "docs"))), (kept, ["外.nlmf"]), "別の場所に保存")
        t.eq(ed.js("window._dbgApp.backup().native"), False, "以後は新しい所へ")
    finally:
        ed._serve.OPEN_FILE = ""
    t.no_errors()
