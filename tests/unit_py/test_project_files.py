"""サーバーが書くプロジェクトの保存先（serve.py の PROJECTS・/__project/*・2026-12-18）と、落ちた後にバックアップから戻した時の元のファイル
（落ちた回の印の file・PROJECTS.recover）、exe のプロジェクトのファイル選び（app.py の pick_project_open／pick_project_save）。
場所はサーバーだけが持つ＝画面へ返す物に場所が入らないことも確かめる。上書きの書き方（途中で落ちても元の中身を残す）は test_open_file_save.py"""
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import unitpy_helpers as H

OLD, NEW = '{"format":"nlmf","version":2,"n":1}', '{"format":"nlmf","version":2,"n":2}'


def _dir(prefix="nlm_unitpy_proj_"):
    return Path(tempfile.mkdtemp(prefix=prefix))


def _file(name="歌.nlmf", text=OLD, folder=None):
    p = (folder or _dir()) / name
    p.write_text(text, encoding="utf-8")
    return p


def _has_path(obj, p):
    """画面へ返した物に場所（フォルダの場所）が入っていないか"""
    return str(p.parent).lower() in json.dumps(obj, ensure_ascii=False).lower().replace("\\\\", "\\")


def _old_stat(p, ago=600):
    """ファイルの更新時刻を少し前にする（書き直した時に時刻が必ず変わるように）"""
    t0 = time.time() - ago
    os.utime(p, (t0, t0))
    st = p.stat()
    return [st.st_size, st.st_mtime_ns]


def test_table_ids_and_info(t):
    '''表: 同じ場所はいつも同じ id（大文字小文字・相対の書き方が違っても）・別の場所は別の id。画面へ渡すのは名前・フォルダの名前・譜面のフォルダの中かだけ。
    読むと中身（BOM は飛ばす）と、その時の大きさ・更新時刻（落ちた回の印に入れる物）'''
    S = H.server().serve
    P = S.ProjectFiles()
    d = _dir()
    p = _file(folder=d)
    a = P.add(str(p))
    t.ok(S._PROJ_ID_RE.fullmatch(a), f"id の形: {a}")
    t.eq((P.add(str(p).upper()), P.add(str(d / "x" / ".." / p.name)), P.add(str(d / "別.nlmf")) == a), (a, a, False), "同じ場所は同じ id")
    t.eq(P.info(a), {"name": "歌.nlmf", "folder": d.name, "mapDir": False}, "名前・フォルダの名前")
    t.eq(P.mark_file(a), None, "まだ読んでいない＝大きさ・時刻が分からない")
    p.write_bytes(b"\xef\xbb\xbf" + OLD.encode())
    t.eq(P.read(a), OLD, "BOM を飛ばして読む")
    st = p.stat()
    t.eq(P.mark_file(a), {"path": str(p), "size": st.st_size, "mtime": st.st_mtime_ns}, "印に入れる物")
    (d / "Info.dat").write_text("{}")
    t.eq(P.info(a)["mapDir"], True, "隣に Info.dat")
    for bad, code in ((None, "bad-request"), ("", "bad-request"), ("x" * 24, "bad-request"), ("A" * 24, "bad-request"), ("0" * 24, "not-found"), (["0" * 24], "bad-request")):
        try:
            P.info(bad)
            t.ok(False, f"断らない: {bad!r}")
        except S.SaveError as e:
            t.eq(e.code, code, f"id {bad!r}")
    t.eq((P.mark_file("0" * 24), P.mark_file(None), P.folder_of("0" * 24), P.folder_of(a)), (None, None, "", str(d)), "分からない id は何も返さない")


def test_api_read_save_place(t):
    '''/__project/read・save・place: id で読む・書く（書く前に古い中身をバックアップの before に）・置き場所を見る。場所は返さない。
    本文の形が違う・id の形が違う＝400、表に無い id＝not-found、読めない＝read-failed・文字として読めない＝broken、知らない操作＝404'''
    S = H.server().serve
    p = _file("曲.nlmf")
    a = S.PROJECTS.add(str(p))
    r = H.post_json("/__project/read", {"target": a})
    t.eq(r, (200, {"ok": True, "text": OLD, "name": "曲.nlmf", "folder": p.parent.name, "mapDir": False}), "読む")
    t.eq(H.post_json("/__project/place", {"target": a}), (200, {"ok": True, "name": "曲.nlmf", "folder": p.parent.name, "mapDir": False, "changed": False}), "置き場所")
    t.eq(H.post_json("/__project/save", {"target": a, "text": NEW, "song": "夏"}), (200, {"ok": True, "name": "曲.nlmf", "mapDir": False}), "書く")
    t.eq(p.read_text(encoding="utf-8"), NEW, "中身")
    items = [i for x in S.BACKUPS.list()["projects"] if x["name"] == "曲.nlmf" for i in x["items"]]
    t.ok(any(i["kind"] == "before" and i["song"] == "夏" and S.BACKUPS.read(i["id"]) == OLD.encode() for i in items), f"古い中身のバックアップ: {items}")
    t.ok(not any(_has_path(o, p) for o in (r[1], H.post_json("/__project/place", {"target": a})[1])), "場所は返さない")
    p.write_bytes(b"\xff\xfe\x00{")
    t.eq(H.post_json("/__project/read", {"target": a}), (200, {"ok": False, "error": "broken", "name": "曲.nlmf"}), "文字として読めない")
    p.unlink()
    t.eq(H.post_json("/__project/read", {"target": a}), (200, {"ok": False, "error": "read-failed", "name": "曲.nlmf"}), "無い")
    t.eq((H.post_json("/__project/save", {"target": a, "text": NEW})[0], p.read_text(encoding="utf-8")), (200, NEW), "開いた後に消されたファイルは作り直す")
    for act in ("read", "save", "place"):
        t.eq(H.post_json(f"/__project/{act}", {"target": "0" * 24, "text": NEW}), (200, {"ok": False, "error": "not-found"}), f"{act}: 表に無い id")
        for bad in ({"target": "../x", "text": NEW}, {"target": 5, "text": NEW}, {"text": NEW}, [], "x"):
            t.eq(H.post_json(f"/__project/{act}", bad), (400, {"ok": False, "error": "bad-request"}), f"{act}: {bad!r}")
    for path in ({"path": str(p), "text": NEW}, {"target": str(p), "text": NEW}):   # 場所を渡しても使わない
        t.eq(H.post_json("/__project/save", path)[0], 400, f"場所は受けない: {list(path)}")
    t.eq(H.post_json("/__project/nothing", {})[0], 404, "知らない操作")
    st, _, _ = H.req("POST", "/__project/save", body=json.dumps({"target": a, "text": NEW}).encode())
    t.eq(st, 403, "X-NLM-Request が無い")


def test_recover_states(t):
    '''落ちた回の印の file（前の回にサーバーが書いた物でも、ファイル由来として確かめる）: その時のまま＝ok（表に入れて id を返す）・
    大きさか更新時刻が違う＝changed・無い＝missing・形が違う／種類が違う／触ってはいけない場所＝None（何も言わない）。画面へ返す物に場所は入らない'''
    S = H.server().serve
    P = S.ProjectFiles()
    p = _file()
    sig = _old_stat(p)
    raw = {"path": str(p), "size": sig[0], "mtime": sig[1]}
    r = P.recover(raw)
    t.eq((r["state"], r["name"], r["folder"], r["mapDir"], P._by_id[r["target"]]["check"]), ("ok", "歌.nlmf", p.parent.name, False, True), "その時のまま")
    t.ok(not _has_path(r, p), "場所は返さない")
    t.eq(P.recover({**raw, "mtime": sig[1] + 1}), {"state": "changed", "name": "歌.nlmf"}, "更新時刻が違う")
    t.eq(P.recover({**raw, "size": sig[0] + 1}), {"state": "changed", "name": "歌.nlmf"}, "大きさが違う")
    t.eq(P.recover({**raw, "path": str(p.parent / "無い.nlmf")}), {"state": "missing", "name": "無い.nlmf"}, "無い")
    t.eq(P.recover({**raw, "path": str(p.parent)}), None, "フォルダ（種類が違う）")
    bads = [None, "x", [], {}, {**raw, "path": 5}, {**raw, "path": "歌.nlmf"}, {**raw, "path": "..\\歌.nlmf"}, {**raw, "path": "C:歌.nlmf"},
            {**raw, "path": str(p)[:-5] + ".exe"}, {**raw, "path": "C:\\" + "a" * 5000 + ".nlmf"}, {**raw, "path": "\\\\?\\" + str(p)},
            {**raw, "size": True}, {**raw, "size": -1}, {**raw, "size": "1"}, {**raw, "mtime": 1.5}, {**raw, "mtime": None}, {k: v for k, v in raw.items() if k != "mtime"}]
    for b in bads:
        t.eq(P.recover(b), None, f"形が違う: {json.dumps(b, ensure_ascii=False)[:80]}")
    seen = []
    P.may_touch = lambda q: seen.append(q) or False
    t.eq((P.recover(raw), seen), (None, [str(p)]), "触ってはいけない場所は確かめもしない（UNC で選んでいない物）")
    unc = {**raw, "path": "\\\\nlm-unc-test.invalid\\share\\歌.nlmf"}
    P2 = S.ProjectFiles()
    called = []
    orig = S.os.path.isfile
    S.os.path.isfile = lambda q: called.append(q) or orig(q)
    try:
        t.eq(P2.recover(unc), None, "既定（python serve.py）では UNC に触らない")
    finally:
        S.os.path.isfile = orig
    t.eq(called, [], "存在も確かめない")


def test_recovered_target_checks_before_write(t):
    '''戻した保存先（check）: 戻した後にほかで書き換えられていたら、書かずに changed（place も changed を返す）。［上書きする］（overwrite）なら書く。
    一度書いたら、その後は確かめない（いつもの上書き保存）。ファイル選びで選び直した（add）・開き直した（read）時も確かめを外す'''
    S = H.server().serve
    p = _file()
    sig = _old_stat(p)
    r = S.PROJECTS.recover({"path": str(p), "size": sig[0], "mtime": sig[1]})
    a = r["target"]
    t.eq(H.post_json("/__project/place", {"target": a})[1]["changed"], False, "その時のまま")
    p.write_text(OLD + " ", encoding="utf-8")
    t.eq(H.post_json("/__project/place", {"target": a})[1]["changed"], True, "戻した後に書き換えられた")
    t.eq((H.post_json("/__project/save", {"target": a, "text": NEW}), p.read_text(encoding="utf-8")), ((200, {"ok": False, "error": "changed"}), OLD + " "), "黙って上書きしない")
    t.eq(H.post_json("/__project/save", {"target": a, "text": NEW, "overwrite": "yes"})[1]["error"], "changed", "overwrite は true の時だけ")
    t.eq((H.post_json("/__project/save", {"target": a, "text": NEW, "overwrite": True})[1]["ok"], p.read_text(encoding="utf-8")), (True, NEW), "［上書きする］")
    p.write_text(OLD, encoding="utf-8")
    t.eq((H.post_json("/__project/place", {"target": a})[1]["changed"], H.post_json("/__project/save", {"target": a, "text": NEW})[1]["ok"]), (False, True), "書いた後はいつもの上書き保存")
    for how in ("add", "read"):
        q = _file()
        sq = _old_stat(q)
        b = S.PROJECTS.recover({"path": str(q), "size": sq[0], "mtime": sq[1]})["target"]
        q.write_text(OLD + "  ", encoding="utf-8")
        S.PROJECTS.add(str(q)) if how == "add" else S.PROJECTS.read(b)
        t.eq((H.post_json("/__project/place", {"target": b})[1]["changed"], H.post_json("/__project/save", {"target": b, "text": NEW})[1]["ok"]), (False, True), f"{how} で確かめを外す")
        sq = _old_stat(q)
        t.eq(S.PROJECTS.recover({"path": str(q), "size": sq[0], "mtime": sq[1]})["target"], b, f"{how}: 同じ場所は同じ id（戻すとまた確かめる）")
        t.eq(S.PROJECTS._by_id[b]["check"], True, f"{how}: 確かめに戻る")


def _put(kind, name, text, target=""):
    m = quote(json.dumps({"kind": kind, "name": name, "song": "曲", "target": target}))
    st, _, body = H.req("POST", f"/__backup/put?m={m}", headers={"X-NLM-Request": "1", "Content-Type": "application/octet-stream"}, body=text.encode())
    return json.loads(body)


def test_crash_mark_keeps_original_file(t):
    '''落ちた回の印（/__backup/put の自動の控え・/__backup/mark）に、今の保存先の場所と、最後に開いた／書いた時の大きさ・更新時刻を入れる（画面が送るのは id だけ）。
    次の起動の問い合わせ（/__backup/pending）は、元のファイルの様子（ok なら保存先の id）を返す。場所は画面へ返さない。保存先の無い時・保存の控えでは入れない'''
    import shutil
    s = H.server()
    B = s.serve.BACKUPS
    shutil.rmtree(Path(s.data_dir) / "backup", ignore_errors=True)
    runs = Path(B.root) / ".runs"
    p = _file("元.nlmf")
    _old_stat(p)
    a = s.serve.PROJECTS.add(str(p))
    s.serve.PROJECTS.read(a)
    st = p.stat()
    dead = runs / "4294967294-1.json"
    try:
        B._run = str(dead)
        _put("save", "元.nlmf", OLD, a)
        t.ok(not dead.exists(), "保存の控えでは印を付けない")
        r = _put("auto", "元.nlmf", NEW, a)
        mk = json.loads(dead.read_text(encoding="utf-8"))
        t.eq(mk["file"], {"path": str(p), "size": st.st_size, "mtime": st.st_mtime_ns}, "印に元のファイル")
        B._run = None
        B.track_runs()
        q = H.post_json("/__backup/pending", {})[1]
        f = q["ask"]["file"]
        t.eq((q["ask"]["id"], f["state"], f["name"], f["folder"], f["mapDir"]), (r["id"], "ok", "元.nlmf", p.parent.name, False), "問い合わせ")
        t.eq(f["target"], a, "同じ場所は同じ id")
        t.ok(not _has_path(q, p), "場所は返さない")
        mine = Path(B._run)
        t.eq(H.post_json("/__backup/mark", {"id": r["id"], "target": f["target"]})[1], {"ok": True}, "戻した")
        t.eq(json.loads(mine.read_text(encoding="utf-8"))["file"], mk["file"], "この回の印にも元のファイル（続けて落ちても、また戻せる）")
        H.post_json("/__backup/mark", {"id": r["id"], "target": ""})
        t.ok("file" not in json.loads(mine.read_text(encoding="utf-8")), "保存先の無い時は入れない")
        B.clear()   # この回の印は消す（同じ控えを指す印が 2 つあると、どちらを聞くかが決まらない）
        p.write_text(OLD + " ", encoding="utf-8")
        t.eq(H.post_json("/__backup/pending", {})[1]["ask"]["file"], {"state": "changed", "name": "元.nlmf"}, "その後に書き換えられた")
        p.unlink()
        t.eq(H.post_json("/__backup/pending", {})[1]["ask"]["file"], {"state": "missing", "name": "元.nlmf"}, "消された")
        mk["file"]["path"] = "\\\\nlm-unc-test.invalid\\share\\元.nlmf"
        dead.write_text(json.dumps(mk), encoding="utf-8")
        t.ok("file" not in H.post_json("/__backup/pending", {})[1]["ask"], "触ってはいけない場所は言わない（保存する時に場所を選ぶ）")
        mk["file"] = "C:\\x.nlmf"
        dead.write_text(json.dumps(mk), encoding="utf-8")
        t.ok("file" not in H.post_json("/__backup/pending", {})[1]["ask"], "形が違う")
    finally:
        B.clear()
        B._run = None
        shutil.rmtree(Path(s.data_dir) / "backup", ignore_errors=True)


# pywebview（6.2.1）の util.parse_file_type と同じ決まり: 種類の名前は字・数字・空白だけ（「-」があると ValueError でファイル選びが開かない＝exe で見つかった）
_FILTER_RE = re.compile(r'^([\w ]+)\((\*(?:\.(?:\w+|\*))*(?:;\*(?:\.(?:\w+|\*))*)*)\)$')


class _Webview:
    """_make_api に渡す偽の webview。ファイル選びは開かず、引数を記録して queue の先頭を返す（None＝取り消し）。種類の書き方は本物と同じに確かめる"""
    class FileDialog:
        OPEN, FOLDER, SAVE = "open", "folder", "save"

    def __init__(self):
        self.queue, self.calls, self.windows = [], [], [self]

    def create_file_dialog(self, kind, **kw):
        for ft in kw.get("file_types", ()):
            if not _FILTER_RE.search(ft):
                raise ValueError(f"{ft} is not a valid file filter")
        self.calls.append((kind, kw))
        p = self.queue.pop(0) if self.queue else None
        return (p,) if p else None


def _api():
    S = H.server().serve
    sys.path.insert(0, str(H.ROOT))
    import app
    base = _dir("nlm_unitpy_pick_")
    acc = app._NativeAccess(str(base / "config" / "native_out_dirs.json"))
    wv = _Webview()
    P = S.ProjectFiles()
    P.may_touch = acc.may_touch
    return app, app._make_api(acc, str(base), {"dirty": False, "force": False, "lost": False}, wv, projects=P), wv, acc, P, base


def test_dialog_file_types_accepted_by_pywebview(t):
    '''ファイル選びの種類の名前（日英・全部）が pywebview の決まり（字・数字・空白だけ）に合う。入っている pywebview の本物でも確かめる'''
    sys.path.insert(0, str(H.ROOT))
    import app
    for lang, d in app._DLG_TEXT.items():
        for k, v in d.items():
            t.ok(_FILTER_RE.search(v + " (*.nlmf;*.bslm)"), f"{lang} {k}: {v}")
    try:
        from webview.util import parse_file_type
    except Exception:   # webview を偽物にしたテストの後（同じプロセス）
        return
    for lang, d in app._DLG_TEXT.items():
        t.eq(parse_file_type(d["project"] + " (*.nlmf;*.bslm;*.bsnm)")[0], d["project"], f"本物の pywebview: {lang}")
    t.eq(_FILTER_RE.pattern, __import__("inspect").getsource(parse_file_type).split("valid_file_filter = r'")[1].split("'")[0], "決まりが本物と同じ")


def test_pick_project_open(t):
    '''exe の「開く…」（pick_project_open）: ネイティブのファイル選びで選んだ .nlmf・.bslm・.bsnm を表に入れ、id と名前だけを返す。取り消し＝None・
    別の種類＝bad-ext（表に入れない）。今の保存先の id を渡すと、そのフォルダから開く（場所は表から）。UNC は字面を残す（次の起動で落ちた回の印を確かめられる）'''
    app, api, wv, acc, P, base = _api()
    p = _file("古い.bslm", folder=base)
    t.eq(api.pick_project_open(), None, "取り消し")
    kind, kw = wv.calls[-1]
    t.eq((kind, "directory" in kw, kw["file_types"][0].endswith("(*.nlmf;*.bslm;*.bsnm)")), ("open", False, True), "ファイル選びの種類")
    wv.queue.append(str(p))
    r = api.pick_project_open()
    t.eq((sorted(r), r["name"], P._by_id[r["id"]]["path"]), (["id", "name"], "古い.bslm", str(p)), "id と名前だけ")
    wv.queue.append(str(base / "a.txt"))
    n = len(P._by_id)
    t.eq((api.pick_project_open(r["id"]), len(P._by_id)), ({"error": "bad-ext", "name": "a.txt"}, n), "別の種類は表に入れない")
    t.eq(wv.calls[-1][1].get("directory"), str(base), "今の保存先のフォルダから")
    api.pick_project_open("0" * 24)
    t.ok("directory" not in wv.calls[-1][1], "分からない id はふつうの場所から")
    unc = "\\\\nlm-unc-test.invalid\\share\\歌.nlmf"
    t.ok(not acc.may_touch(unc), "選ぶ前は触れない")
    wv.queue.append(unc)
    import ntpath
    real = ntpath.realpath
    ntpath.realpath = lambda q, *a, **k: str(q) if str(q).startswith("\\\\") else real(q, *a, **k)   # 選んだ UNC は実体を解決する（テストでは接続しない）
    try:
        t.eq(api.pick_project_open()["name"], "歌.nlmf", "UNC")
    finally:
        ntpath.realpath = real
    t.ok(acc.may_touch(unc) and app._NativeAccess(acc.store_file).may_touch(unc), "選んだ UNC は次の起動でも触れる")
    n = len(wv.calls)
    t.eq((app._make_api(acc, str(base), {}, wv).pick_project_open(), len(wv.calls)), (None, n), "表の無い時は何もしない")


def test_pick_project_save(t):
    '''exe の「名前を付けて保存…」「コピーを保存…」（pick_project_save）: 勧める名前（名前だけ・.nlmf）で保存のファイル選びを開き、選んだ場所を表に入れて
    id・名前・フォルダの名前・譜面のフォルダの中かを返す（ファイルは作らない）。.nlmf で終わらない名前には足し、足した名前のファイルが前からあれば exists（画面が聞き直す）'''
    app, api, wv, acc, P, base = _api()
    t.eq(api.pick_project_save("x\\..\\歌.bslm"), None, "取り消し")
    kind, kw = wv.calls[-1]
    t.eq((kind, kw["save_filename"], kw["file_types"][0].endswith("(*.nlmf)"), "directory" in kw), ("save", "歌.nlmf", True, False), "勧める名前は名前だけ・.nlmf")
    d = base / "Some Map"
    d.mkdir()
    (d / "Info.dat").write_text("{}")
    wv.queue.append(str(d / "新しい.nlmf"))
    r = api.pick_project_save("a.nlmf")
    t.eq({k: r[k] for k in ("name", "folder", "mapDir", "exists")}, {"name": "新しい.nlmf", "folder": "Some Map", "mapDir": True, "exists": False}, "選んだ所")
    t.eq((P._by_id[r["id"]]["path"], (d / "新しい.nlmf").exists()), (str(d / "新しい.nlmf"), False), "表に入れるだけ（作らない）")
    wv.queue.append(str(d / "a.b"))
    r2 = api.pick_project_save("", r["id"])
    t.eq((r2["name"], r2["exists"], wv.calls[-1][1].get("directory")), ("a.b.nlmf", False, str(d)), "足す・今の保存先のフォルダから")
    (d / "a.b.nlmf").write_text(OLD, encoding="utf-8")
    wv.queue.append(str(d / "a.b"))
    t.eq(api.pick_project_save("")["exists"], True, "足した名前のファイルが前からある")
    wv.queue.append(str(d / "既にある.nlmf"))
    (d / "既にある.nlmf").write_text(OLD, encoding="utf-8")
    t.eq(api.pick_project_save("")["exists"], False, "選んだ名前そのものなら、ファイル選びが上書きを確かめた")
    for name, want in (("", "project.nlmf"), ("project_copy.nlmf", "project_copy.nlmf"), ("C:\\a\\b.NLMF", "b.NLMF"), ("a<b>.bsnm", "a_b_.nlmf"), ("..", "project.nlmf")):
        t.eq(app._save_name(name), want, f"勧める名前 {name!r}")
