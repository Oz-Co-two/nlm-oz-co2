"""プロジェクトの控えの裏側（project_backup.py・serve.py の /__backup/* と /__project/save の上書きする前の控え・app.py の閉じる時の処理・2026-12-17）。
時刻は now= で渡す（待たない）。落ちた回は、本物の子プロセスを止めて作る。exe での強制終了は手で確かめる（docs/開発メモ/プロジェクトと保存.md「プロジェクトの控え」）。"""
import gzip
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import types
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import unitpy_helpers as H

NOW = time.mktime((2026, 12, 17, 12, 0, 0, 0, 0, -1))   # 昼の 12 時（日の境目から離す）
MIN, HOUR, DAY = 60, 3600, 86400


def _mod():
    sys.path.insert(0, str(H.ROOT))
    import project_backup
    return project_backup


def _store(keep=None):
    M = _mod()
    d = Path(tempfile.mkdtemp(prefix="nlm_unitpy_bak_"))
    b = M.BackupStore(str(d), keep=(lambda: keep))
    b._clean_later = lambda *a: None   # 片付けは、テストの中で clean を呼ぶ時だけ
    return b, d / "backup"


def _text(i=0, at="2026-12-17T00:00:00.000Z", beat=0, **kw):
    return json.dumps({"format": "nlmf", "version": 2, "savedAt": at, "bpm": 120, "n": i, "view": {"beat": beat, "span": 16, "b0": 0}, **kw},
                      ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def _files(root):
    return sorted(str(p.relative_to(root)).replace("\\", "/") for p in root.rglob("*") if p.is_file())


def _junction(link, target):
    if os.name == "nt":
        return subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], capture_output=True).returncode == 0
    os.symlink(target, link, target_is_directory=True)
    return True


def _err(M, fn):
    try:
        fn()
    except M.BackupError as e:
        return e.code
    return None


def test_backup_folder_names(t):
    '''控えのフォルダの名前: ふつうの名前はそのまま・拡張子を除く。使えない字・装置の名前・「..」・見えない字・長すぎる名前は使える名前に変えて印を付け、別の名前と混ざらない'''
    M = _mod()
    f = M._folder_of
    t.eq([f(n) for n in ("my song.nlmf", "夏の歌.NLMF", "a.b.nlmf", "old.bslm", "", None, ".nlmf")],
         ["my song", "夏の歌", "a.b", "old", "_unsaved", "_unsaved", "_unsaved"], "そのまま・名前の無い物")
    bad = ["..", "../../x.nlmf", "..\\x", "C:\\Windows\\x.nlmf", "CON.nlmf", "nul.txt.nlmf", "com1", "LPT¹.nlmf", "a?b*.nlmf", "a/b", "x\u202egnp.nlmf", "a\x00b", "   .  ", "trail. .nlmf",
           ".runs", ".hidden.nlmf", "_unsaved.nlmf", "長" * 300 + ".nlmf", "\ud800x"]
    out = [f(n) for n in bad]
    for n, o in zip(bad, out):
        t.ok(o and len(o) <= M.FOLDER_MAX + 10 and not set(o) & set('<>:"/\\|?*') and o not in (".", "..") and not o.startswith(".") and o == o.strip() and not o.endswith(".")
             and all(ord(c) >= 32 for c in o) and "\u202e" not in o and not M._RESERVED.fullmatch(o) and o != M.UNSAVED, f"{n!r} → {o!r}")
    t.eq(len(set(x.casefold() for x in out)), len(out), "変えた名前どうしも混ざらない")
    t.ok(f("長" * 300) != f("長" * 299) and f("a?b") != f("a*b") != f("a_b"), "切った・置き換えた名前は元の名前で分かれる")


def test_backup_put_list_read(t):
    '''控えを書く→一覧（プロジェクトごと・新しい順・種類・曲名・元の大きさ）→読むと同じ中身。ファイルは日時と種類の分かる名前のふつうの gzip'''
    b, root = _store()
    a, c = _text(1), _text(2)
    r1 = b.put("save", "my song.nlmf", "夏の歌", a, now=NOW - 3 * HOUR)
    r2 = b.put("auto", "my song.nlmf", "夏の歌\u202e\n", c, now=NOW - HOUR)
    b.put("auto", "", "新しい曲", a, now=NOW - 2 * HOUR)
    ps = b.list()["projects"]
    t.eq([(p["name"], [(i["kind"], i["song"], i["size"]) for i in p["items"]]) for p in ps],
         [("my song.nlmf", [("auto", "夏の歌", len(c)), ("save", "夏の歌", len(a))]), ("", [("auto", "新しい曲", len(a))])], "一覧（どちらも新しい順・見えない字は除く）")
    t.eq([i["at"] for i in ps[0]["items"]], [int((NOW - HOUR) * 1000), int((NOW - 3 * HOUR) * 1000)], "日時")
    t.eq([i["id"] for i in ps[0]["items"]], [r2["id"], r1["id"]], "id")
    t.eq(b.read(r1["id"]), a, "中身がそのまま戻る")
    names = _files(root)
    stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(NOW - HOUR))
    t.ok(any(n.startswith(f"my song/{stamp}") and "_auto_" in n and n.endswith(".nlmf.gz") for n in names) and len(names) == 3, f"名前で日時と種類が分かる: {names}")
    p = next(root.glob("my song/*_save_*"))
    t.eq(gzip.decompress(p.read_bytes()), a, "ふつうの gzip として開ける")
    st = b.status()
    t.eq((st["count"], st["bytes"]), (3, sum((root / n).stat().st_size for n in names)), "数と合計の大きさ")
    M = _mod()
    t.eq([_err(M, lambda x=x: b.read(x)) for x in (None, "", "../x", "my song/x", 5, "0" * 24)], ["bad-request"] * 5 + ["not-found"], "知らない id・id でない物")
    t.eq([_err(M, lambda k=k, d=d: b.put(k, "x", "", d)) for k, d in (("other", a), ("save", b""), ("save", b"PK\x03"), ("save", "text"))], ["bad-request"] * 4, "種類・中身の形")


def test_backup_same_content_once(t):
    '''一番新しい控えと同じ中身は重ねて残さない（savedAt と再生位置だけ違う物も同じ）。自動の控えの後に同じ中身を保存したら種類だけ保存に変わる。
    上書きする前の古い中身は、どれかの控えと同じなら残さない'''
    b, root = _store()
    r = b.put("auto", "a.nlmf", "", _text(1), now=NOW)
    r2 = b.put("auto", "a.nlmf", "", _text(1, at="2027-01-01T00:00:00.000Z", beat=33.5), now=NOW + 300)
    t.eq((r2["skipped"], r2["id"], len(_files(root))), (True, r["id"], 1), "保存の時刻と再生位置だけ違う物は同じ")
    r3 = b.put("save", "a.nlmf", "", _text(1), now=NOW + 400)
    t.eq((r3["skipped"], [i["kind"] for i in b.list()["projects"][0]["items"]]), (True, ["save"]), "保存に変わる（1 つのまま）")
    t.eq(b.read(r3["id"]), _text(1), "変わった後も読める")
    b.put("auto", "a.nlmf", "", _text(2), now=NOW + 600)
    t.eq(b.put("before", "a.nlmf", "", _text(1), now=NOW + 700)["skipped"], True, "上書きする前の中身は、前の保存の控えと同じ")
    t.eq(b.put("before", "a.nlmf", "", _text(9), now=NOW + 700)["skipped"], False, "ほかで変わった古い中身は残す")
    t.eq(b.put("auto", "a.nlmf", "", _text(1), now=NOW + 800)["skipped"], False, "元に戻した中身は、今の状態として残す")
    t.eq([i["kind"] for i in b.list()["projects"][0]["items"]], ["auto", "before", "auto", "save"], "新しい順")


def test_backup_broken_write(t):
    '''書いている途中で落ちても壊れた控えは残らない（一時ファイルに書き終えてから名前を付ける）。書けない時は種類で失敗を返し、壊れた控えを読んでも止まらない'''
    M = _mod()
    b, root = _store()
    b.put("save", "a.nlmf", "", _text(1), now=NOW)
    old = os.replace
    os.replace = lambda *a: (_ for _ in ()).throw(OSError("disk full"))
    try:
        t.eq(_err(M, lambda: b.put("save", "a.nlmf", "", _text(2), now=NOW + 1)), "write-failed", "書けない")
    finally:
        os.replace = old
    t.eq(len(_files(root)), 1, f"書きかけが残らない: {_files(root)}")
    r = b.put("save", "a.nlmf", "", _text(3), now=NOW + 2)
    p = next(p for p in root.glob("a/*") if b._id("a/" + p.name) == r["id"])
    p.write_bytes(p.read_bytes()[:-20])   # 途中で切れた
    t.eq(_err(M, lambda: b.read(r["id"])), "broken", "切れた控え")
    p.write_bytes(b"")
    t.eq(_err(M, lambda: b.read(r["id"])), "broken", "空の控え")
    t.eq(len(b.list()["projects"][0]["items"]), 2, "一覧は出る")
    big = M.MAX_BODY
    M.MAX_BODY = 50
    try:
        t.eq(_err(M, lambda: b.put("save", "a.nlmf", "", _text(4))), "too-large", "大きすぎる")
        t.eq(_err(M, lambda: b.read(b.list()["projects"][0]["items"][1]["id"])), "broken", "広げると大きすぎる物は読まない")
    finally:
        M.MAX_BODY = big


def _seed(b, plan):
    """plan＝[(種類, 何秒前)]（古い順に書く）"""
    for i, (k, ago) in enumerate(sorted(plan, key=lambda x: -x[1])):
        b.put(k, "a.nlmf", "", _text(1000 + i), now=NOW - ago)


def _ages(b):
    return [(i["kind"], round((NOW * 1000 - i["at"]) / 1000)) for p in b.list()["projects"] for i in p["items"]]


def test_backup_clean_rules(t):
    '''片付け: 自動の控えは 1 時間はすべて・1 日前までは 15 分に 1 つ・それより前は 1 日に 1 つ。保存の控えは 1 週間はすべて・それより前は 1 日の最後の 1 つ。どれも新しい方を残す。
    1 つのプロジェクトで大きくなりすぎたら、古い方は日が浅くても 1 日に 1 つ'''
    b, root = _store()
    _seed(b, [("auto", m * 3 * MIN) for m in range(1, 60)]              # 3 分ごと・ほぼ 3 時間
          + [("auto", 3 * DAY + h * HOUR) for h in (0, 1, 2)] + [("auto", 4 * DAY)]
          + [("save", 5 * DAY + h * HOUR) for h in (0, 1)] + [("save", 10 * DAY + h * HOUR) for h in (0, 1, 2)] + [("before", 11 * DAY), ("save", 11 * DAY + HOUR)])
    b.clean(now=NOW)
    got = _ages(b)
    auto = [a for k, a in got if k == "auto"]
    t.eq([a for a in auto if a <= HOUR], [m * 3 * MIN for m in range(1, 21)], "1 時間はすべて")
    mid = [a for a in auto if HOUR < a <= DAY]
    t.eq(mid, [63 * MIN + i * 15 * MIN for i in range(8)], "そこから 1 日は 15 分の枠ごとに最後の 1 つ")
    t.eq([a for a in auto if a > DAY], [3 * DAY, 4 * DAY], "1 日より前は 1 日に 1 つ")
    t.eq([(k, a) for k, a in got if k != "auto"], [("save", 5 * DAY), ("save", 5 * DAY + HOUR), ("save", 10 * DAY), ("before", 11 * DAY)], "保存の控え")
    n = len(got)
    t.eq((b.clean(now=NOW), len(_ages(b))), (0, n), "もう一度片付けても減らない")
    M = _mod()
    e = lambda kind, ago, mb: {"rel": "a/" + M._stamp(NOW - ago) + "_x", "at": NOW - ago, "kind": kind, "bytes": mb * 1024 * 1024}   # noqa: E731
    es = [e("save", h * HOUR, 100) for h in range(0, 100, 5)]   # 5 時間ごと・100MB ずつ（1 週間以内）
    left = [x for x in es if x not in b.stale(es, NOW, 183)]
    days = {x["rel"][2:10] for x in es}
    t.eq(([round((NOW - x["at"]) / HOUR) for x in left[:4]], {x["rel"][2:10] for x in left}, len(left)), ([0, 5, 10, 15], days, 4 + len(days) - 2),
         "合計が 300MB を超えた後は、1 日の最後の 1 つだけ")


def test_backup_clean_period(t):
    '''残す期間: 1・3・6 か月・1 年・削除しない。設定が無い・知らない値は 6 か月。期間を過ぎた控えが全部消えたプロジェクトのフォルダも消える'''
    plan = [("save", d * DAY) for d in (1, 20, 60, 150, 300, 500)]
    for keep, left in (("1", 2), ("3", 3), ("6", 4), (None, 4), ("abc", 4), (6, 4), ("12", 5), ("0", 6)):
        b, root = _store(keep)
        _seed(b, plan)
        b.clean(now=NOW)
        t.eq(len(_ages(b)), left, f"残す期間 {keep!r}")
    b, root = _store("1")
    b.put("save", "old.nlmf", "", _text(1), now=NOW - 40 * DAY)
    b.put("save", "new.nlmf", "", _text(1), now=NOW)
    b.clean(now=NOW)
    t.eq(sorted(p.name for p in root.iterdir()), ["new"], "空になったフォルダは消える")
    b._keep = lambda: 1 / 0
    b.put("save", "new.nlmf", "", _text(2), now=NOW)
    t.eq(b.clean(now=NOW), 0, "設定が読めなくても片付けは動く（6 か月）")


def test_backup_clean_only_ours(t):
    '''片付けで消すのは NLM が作った形の名前のふつうのファイルだけ。ほかのファイル・リンク（ジャンクション）の先には触らない。1 日より前の書きかけは消す'''
    b, root = _store("1")
    old = NOW - 400 * DAY
    b.put("save", "a.nlmf", "", _text(1), now=old)
    ours = next(root.glob("a/*"))
    outside = Path(tempfile.mkdtemp(prefix="nlm_unitpy_out_"))
    for d in (root, root / "a", outside):
        for n in ("memo.txt", "20200101-000000.nlmf.gz", ours.name + ".bak", "x_" + ours.name):
            (d / n).write_text("keep", encoding="utf-8")
    (outside / ours.name).write_bytes(ours.read_bytes())
    (root / ours.name).write_bytes(ours.read_bytes())   # backup/ の直下（プロジェクトのフォルダの外）
    linked = _junction(root / "link", outside)
    tmp, fresh = root / "a" / "~0123456789abcdef.tmp", root / "a" / "~fedcba9876543210.tmp"
    tmp.write_text("x"); os.utime(tmp, (NOW - 2 * DAY, NOW - 2 * DAY))
    fresh.write_text("x"); os.utime(fresh, (NOW, NOW))
    t.eq([p["name"] for p in b.list()["projects"]], ["a.nlmf"], "一覧にもリンクの先を出さない")
    t.eq(b.clean(now=NOW), 1, "消したのは 1 つ")
    t.eq((ours.exists(), tmp.exists(), fresh.exists()), (False, False, True), "古い控えと古い書きかけだけ")
    t.eq(sorted(p.name for p in (root / "a").iterdir()), sorted(["memo.txt", "20200101-000000.nlmf.gz", ours.name + ".bak", "x_" + ours.name, fresh.name]), "ほかのファイルは残る")
    t.ok((root / ours.name).exists(), "プロジェクトのフォルダの外の物は残る")
    t.eq(len(list(outside.iterdir())), 5, "リンクの先は残る")
    if linked:
        M = _mod()
        (root / "b").mkdir(); (root / "b").rmdir()
        _junction(root / "b", outside)
        t.eq(_err(M, lambda: b.put("save", "b.nlmf", "", _text(1), now=NOW)), "write-failed", "リンクの先には書かない")
        t.eq(len(list(outside.iterdir())), 5, "リンクの先に増えない")
    else:
        t.skip("ジャンクションを作れない環境")


# ---- API ----
def _put(kind, name, text, song="", **kw):
    m = quote(json.dumps({"kind": kind, "name": name, "song": song}))
    st, _, body = H.req("POST", f"/__backup/put?m={m}", headers={"X-NLM-Request": "1", "Content-Type": "application/octet-stream"}, body=text, **kw)
    return st, json.loads(body) if st == 200 else None


def _clear():
    s = H.server()
    import shutil
    shutil.rmtree(Path(s.data_dir) / "backup", ignore_errors=True)
    return s


def test_backup_api(t):
    '''/__backup/*: 書く・一覧・合計・読む（中身のバイト列）・フォルダを開く（テストでは開かない）。エラーは種類で返し、知らない操作は 404'''
    s = _clear()
    text = _text(1, name="夏")
    st, r = _put("save", "夏の歌.nlmf", text, "曲")
    t.eq((st, r["ok"], r["skipped"]), (200, True, False), "書く")
    _, ls = H.post_json("/__backup/list", {})
    t.eq([(p["name"], p["items"][0]["id"], p["items"][0]["song"]) for p in ls["projects"]], [("夏の歌.nlmf", r["id"], "曲")], "一覧")
    t.eq(H.post_json("/__backup/status", {})[1]["count"], 1, "合計")
    st, hd, body = H.req("POST", "/__backup/read", headers={"X-NLM-Request": "1"}, body=json.dumps({"id": r["id"]}).encode())
    t.eq((st, hd.get("X-NLM-File"), body), (200, "1", text), "読む")
    _, o = H.post_json("/__backup/open", {})
    t.eq((o["ok"], Path(o["opened"])), (True, Path(s.data_dir) / "backup"), "フォルダ")
    t.eq([H.post_json("/__backup/read", b)[1]["error"] for b in ({}, {"id": "../../serve.py"}, {"id": ["x"]}, {"id": "0" * 24}, [1])],
         ["bad-request", "bad-request", "bad-request", "not-found", "bad-request"], "id でない物・無い id")
    for m in ("", "{", "[]", quote('{"kind":"x"}')):
        st, _, body = H.req("POST", f"/__backup/put?m={m}", headers={"X-NLM-Request": "1"}, body=text)
        t.eq((st, json.loads(body)["error"]), (200, "bad-request"), f"書く時の m={m}")
    t.eq(H.post_json("/__backup/nothing", {})[0], 404, "知らない操作")
    big = s.serve.BACKUP_MAX_BODY
    s.serve.BACKUP_MAX_BODY = 1000
    try:
        st, r = _put("save", "big.nlmf", b"{" + b" " * 300000)
        t.eq((st, r), (200, {"ok": False, "error": "too-large"}), "大きすぎる本体も応答が届く")
    finally:
        s.serve.BACKUP_MAX_BODY = big
    st, _, body = H.req("POST", "/__backup/list", headers={"X-NLM-Request": "1"}, body=b" " * 100000)
    t.eq(json.loads(body)["error"], "too-large", "ほかの操作の本体の上限")


def test_backup_api_guarded(t):
    '''/__backup/* はヘッダーと合言葉が要り、backup/ の中身は静的な配信に出さない。場所・知らない項目を送っても使わない'''
    s = _clear()
    _, r = _put("save", "a.nlmf", _text(1))
    for act in ("put", "list", "read", "open", "status", "pending", "answer", "mark", "clear"):
        t.eq(H.req("POST", f"/__backup/{act}", body=b"{}")[0], 403, f"{act}: ヘッダー無し")
        t.eq(H.req("POST", f"/__backup/{act}", headers={"X-NLM-Request": "1"}, body=b"{}", token=False)[0], 403, f"{act}: 合言葉無し")
        t.eq(H.req("POST", f"/__backup/{act}", headers={"X-NLM-Request": "1"}, body=b"{}", origin="https://example.com")[0], 403, f"{act}: 他のサイト")
    p = next((Path(s.data_dir) / "backup").rglob("*.gz"))
    for path in (f"/backup/a/{p.name}", "/backup/", "/backup"):
        t.eq(H.req("GET", path, token=False)[0], 403, f"合言葉無しの GET {path}")
        t.eq(H.req("GET", path)[0], 404, f"データの場所の物は配信しない {path}")
    outside = Path(s.data_dir) / "evil.nlmf"
    H.req("POST", "/__backup/put?m=" + quote(json.dumps({"kind": "save", "name": "..\\..\\evil.nlmf", "path": str(outside), "dir": ".."})), headers={"X-NLM-Request": "1"}, body=_text(2))
    root = Path(s.data_dir) / "backup"
    t.ok(not outside.exists() and not (Path(s.data_dir).parent / "evil").exists() and len(list(root.iterdir())) == 2, f"名前で外へ出ない: {[x.name for x in root.iterdir()]}")


def test_backup_keep_setting(t):
    '''残す期間は環境設定（config/settings.json の bsnm_bakKeep）から読む。無い・壊れていれば 6 か月'''
    s = _clear()
    f = Path(s.serve.SETTINGS_FILE)
    old = f.read_bytes() if f.exists() else None
    B = s.serve.BACKUPS
    try:
        f.parent.mkdir(exist_ok=True)
        for text, days in (('{"bsnm_bakKeep":"1"}', 31), ('{"bsnm_bakKeep":"0"}', 0), ('{"bsnm_lang":"ja"}', 183), ("[]", 183), ("{", 183), (None, 183)):
            f.unlink(missing_ok=True) if text is None else f.write_text(text, encoding="utf-8")
            t.eq(B._keep_days(), days, f"設定 {text}")
    finally:
        f.unlink(missing_ok=True) if old is None else f.write_bytes(old)


def test_openarg_backup_and_map_dir(t):
    '''ダブルクリックで開いたファイルへの保存: 上書きする前の古い中身を控えに残す（隣に .bak を作らない）。隣に Info.dat があれば譜面のフォルダの中だと返す'''
    s = _clear()
    d = Path(tempfile.mkdtemp(prefix="nlm_unitpy_open_"))
    p = d / "歌.nlmf"
    p.write_bytes(b"\xef\xbb\xbf" + _text(1))
    old = s.serve.OPEN_FILE
    s.serve.OPEN_FILE = str(p)
    try:
        o = json.loads(H.req("GET", "/__openarg")[2])
        t.eq(o["mapDir"], False, "ふつうのフォルダ")
        save = lambda b: H.post_json("/__project/save", {"target": o["target"], **b})[1]   # noqa: E731
        t.eq(save({"text": _text(2).decode(), "song": "曲"}), {"ok": True, "name": "歌.nlmf", "mapDir": False}, "保存")
        t.eq(sorted(x.name for x in d.iterdir()), ["歌.nlmf"], "隣に .bak を作らない")
        ps = H.post_json("/__backup/list", {})[1]["projects"]
        t.eq([(x["name"], [(i["kind"], i["song"]) for i in x["items"]]) for x in ps], [("歌.nlmf", [("before", "曲")])], "古い中身の控え")
        t.eq(s.serve.BACKUPS.read(ps[0]["items"][0]["id"]), _text(1), "中身（BOM は除く）")
        (d / "Info.dat").write_text("{}")
        t.eq((json.loads(H.req("GET", "/__openarg")[2])["mapDir"], H.post_json("/__project/place", {"target": o["target"]})[1]["mapDir"],
              save({"text": _text(3).decode()})["mapDir"]), (True, True, True), "隣に Info.dat がある")
    finally:
        s.serve.OPEN_FILE = old
    t.eq(H.post_json("/__project/place", {"target": "0" * 24}), (200, {"ok": False, "error": "not-found"}), "表に無い保存先")


def test_backup_api_runs(t):
    '''落ちた回の問い合わせの窓口（/__backup/pending・mark・answer・clear）: 印を付けない起動では何も聞かない。exe（track_runs）では聞く→戻した控えをこの回の印に→答えたら聞かない→保存で消える'''
    s = _clear()
    B = s.serve.BACKUPS
    runs = Path(B.root) / ".runs"
    try:
        B._run = str(runs / "4294967294-1.json")
        _, r = _put("auto", "a.nlmf", _text(1), "曲")
        B._run = None
        t.eq(H.post_json("/__backup/pending", {})[1], {"ok": True, "ask": None, "more": 0}, "python serve.py")
        B.track_runs()
        q = H.post_json("/__backup/pending", {})[1]
        t.eq((q["ask"]["id"], q["ask"]["name"], q["ask"]["song"], q["more"]), (r["id"], "a.nlmf", "曲", 0), "exe")
        t.eq(H.post_json("/__backup/mark", {"id": r["id"]})[1], {"ok": True}, "戻した")
        t.eq(H.post_json("/__backup/mark", {"id": "x"})[1]["error"], "bad-request", "id でない物")
        t.eq(H.post_json("/__backup/answer", {})[1], {"ok": True}, "答えた")
        t.eq([p.name for p in runs.iterdir()], [Path(B._run).name], "この回の印だけ")
        t.eq(H.post_json("/__backup/clear", {})[1], {"ok": True}, "保存した")
        t.eq(list(runs.iterdir()), [], "印が消える")
        t.eq(H.post_json("/__backup/pending", {})[1]["ask"], None, "もう聞かない")
    finally:
        B._run = None


# ---- 落ちた回の見分け ----
def _child():
    """少しの間動く子プロセス（止めるのは呼んだ側）"""
    return subprocess.Popen([sys.executable, "-c", "import time;time.sleep(120)"])


def _run_store(data, pid, M):
    """プロセス pid が動かしている NLM の BackupStore（同じデータの場所を使う別の回）"""
    b = M.BackupStore(str(data))
    b._clean_later = lambda *a: None
    b._run = str(Path(b.root) / M.RUNS / ("%d-%s.json" % (pid, M.proc_start(pid))))
    return b


def test_crash_is_asked_once(t):
    '''未保存の自動の控えを残したまま強制終了した回は、次に起動した時に聞く（名前・日時・曲名）。動いている間は聞かない。一度答えたら二度と聞かず、控えは残る'''
    M = _mod()
    data = Path(tempfile.mkdtemp(prefix="nlm_unitpy_run_"))
    p = _child()
    try:
        a = _run_store(data, p.pid, M)
        a.put("save", "歌.nlmf", "曲", _text(1), now=NOW - 600)
        r = a.put("auto", "歌.nlmf", "曲", _text(2), now=NOW - 300)
        me = M.BackupStore(str(data)); me._clean_later = lambda *x: None
        t.eq(me.pending()["ask"], None, "印を付けない起動（python serve.py）では聞かない")
        me.track_runs()
        t.eq(me.pending()["ask"], None, "まだ動いている回は聞かない（2 つ同時に開いている）")
        t.eq((me.clean(now=NOW + 400 * DAY), len(me.list()["projects"][0]["items"])), (1, 1), "動いている回の控えは片付けない")
    finally:
        p.kill(); p.wait()
    ask = me.pending()
    t.eq(ask, {"ok": True, "ask": {"id": r["id"], "at": int((NOW - 300) * 1000), "kind": "auto", "song": "曲", "size": len(_text(2)), "name": "歌.nlmf"}, "more": 0}, "落ちた後の起動で聞く")
    t.eq(me.pending()["ask"]["id"], r["id"], "答える前に閉じたら、次の起動でもう一度聞く")
    me.answer()
    t.eq(me.pending()["ask"], None, "答えたら二度と聞かない")
    t.eq(me.read(r["id"]), _text(2), "控えは残っている")


def test_clean_exit_is_not_asked(t):
    '''聞かない時: 保存した・捨てた（clear）・正しく閉じた（end_run）・自動の控えが無い・控えがもう無い・印が壊れている。閉じた後に届いた控えは印を付けない'''
    M = _mod()

    def after(fn, label, left=0):
        data = Path(tempfile.mkdtemp(prefix="nlm_unitpy_run_"))
        p = _child()
        try:
            a = _run_store(data, p.pid, M)
            fn(a)
        finally:
            p.kill(); p.wait()
        me = M.BackupStore(str(data)); me._clean_later = lambda *x: None; me.track_runs()
        t.eq(me.pending(), {"ok": True, "ask": None, "more": 0}, label)
        runs = Path(me.root) / M.RUNS
        t.eq(len(list(runs.iterdir())) if runs.exists() else 0, left, f"{label}: 印が残らない")

    auto = lambda a: a.put("auto", "x.nlmf", "", _text(5), now=NOW)   # noqa: E731
    after(lambda a: None, "何も編集していない")
    after(lambda a: a.put("save", "x.nlmf", "", _text(5), now=NOW), "保存だけ")
    after(lambda a: (auto(a), a.clear()), "保存した・捨てた")
    after(lambda a: (auto(a), a.end_run()), "「保存せずに終了」で閉じた")
    after(lambda a: (a.end_run(), auto(a)), "閉じた後に届いた控え")
    after(lambda a: (auto(a), [x.unlink() for x in Path(a.root).glob("x/*")]), "控えのファイルが無くなっている")
    after(lambda a: (auto(a), [x.write_bytes(b"\x1f\x8b") for x in Path(a.root).glob("x/*")]), "控えが壊れている")
    for bad in (b"", b"{", b"[]", b'{"backup":5}', b'{"backup":"../../x"}', b"\xff\xfe"):
        after(lambda a: (auto(a), Path(a._run).write_bytes(bad)), f"壊れた印 {bad!r}")
    after(lambda a: (auto(a), Path(a._run).rename(Path(a._run).with_name("memo.txt"))), "印の形でない名前には触らない", left=1)


def test_crash_pid_reuse_and_many(t):
    '''プロセスの番号が使い回されていても（番号は同じ・始まった時刻が違う）落ちた回と分かる。落ちた回がいくつもあれば一番新しい控えを聞き、残りの数を伝える。開いた控えは新しい回の印になる'''
    M = _mod()
    data = Path(tempfile.mkdtemp(prefix="nlm_unitpy_run_"))
    b = M.BackupStore(str(data)); b._clean_later = lambda *x: None
    b._run = str(Path(b.root) / M.RUNS / ("%d-1234abcd.json" % os.getpid()))   # 今のこのプロセスと同じ番号・別の時刻
    r1 = b.put("auto", "a.nlmf", "", _text(1), now=NOW - 500)
    b._run = str(Path(b.root) / M.RUNS / "4294967294-1.json")                  # 無い番号
    r2 = b.put("auto", "b.nlmf", "", _text(2), now=NOW - 100)
    me = M.BackupStore(str(data)); me._clean_later = lambda *x: None; me.track_runs()
    q = me.pending()
    t.eq((q["ask"]["id"], q["more"]), (r2["id"], 1), "一番新しい控えと、ほかの数")
    me.mark(r2["id"])
    me.answer()
    t.eq(sorted(x.name for x in (Path(me.root) / M.RUNS).iterdir()), [Path(me._run).name], "戻した控えだけが、この回の印として残る")
    t.eq(json.loads(Path(me._run).read_text(encoding="utf-8"))["name"], "b.nlmf", "印の中身")
    t.ok(r1["id"] in [i["id"] for p in me.list()["projects"] for i in p["items"]], "聞かなかった方の控えも残る")
    # 画面だけが読み直された（同じプロセス・印が残っている）時も、未保存だった物を聞く
    t.eq(me.pending()["ask"]["id"], r2["id"], "画面の読み直し")
    me.mark(r2["id"]); me.answer()
    t.ok(Path(me._run).exists(), "読み直した後に戻した物の印も消さない")


def test_closing_handler(t):
    '''exe の×: いつも画面に聞く（ランプが付く前の 0.5 秒の編集を黙って捨てない）。未保存が無い・3 択で終了を選んだ時は印を消して閉じる。3 択のキャンセルでは消さない。
    画面が応答せず聞けなかった時は、閉じる。未保存だと聞いていたら印を残し（次の起動で聞く）、未保存が無いと聞いていたら印を消す'''
    sys.path.insert(0, str(H.ROOT))
    import app

    def run(dirty, answer):
        ended, destroyed = [], threading.Event()
        st = {"dirty": dirty, "force": False, "lost": False}
        win = types.SimpleNamespace(native=None, evaluate_js=lambda js: answer(), destroy=lambda: destroyed.set())
        h = app._closing_handler(win, st, tempfile.mkdtemp(prefix="nlm_unitpy_win_"), types.SimpleNamespace(end_run=lambda: ended.append(1)))
        return h, st, ended, destroyed

    asked = []
    h, st, ended, destroyed = run(False, lambda: asked.append(1) or "ok")
    t.eq((h(), len(ended)), (False, 0), "未保存のランプが消えていても、止めて画面に聞く（画面が調べ直す）")
    time.sleep(0.2)
    t.eq((len(asked), destroyed.is_set()), (1, False), "画面に聞いた・画面が答えるまで閉じない")
    st["force"] = True   # 画面が調べ直して何も無かった（quit_app）
    t.eq((h(), len(ended)), (True, 1), "未保存が無い＝印を消して閉じる")
    h, st, ended, destroyed = run(False, lambda: None)
    h()
    t.ok(destroyed.wait(8), "未保存が無いと聞いていて画面が応答しない＝閉じる")
    t.eq((h(), len(ended), st["lost"]), (True, 1, False), "未保存が無いと聞いていた＝印を消す（前と同じ）")
    h, st, ended, destroyed = run(True, lambda: "ok")
    t.eq((h(), len(ended)), (False, 0), "未保存がある＝止めて聞く")
    time.sleep(0.2)
    t.eq((destroyed.is_set(), st["force"], len(ended)), (False, False, 0), "聞いている間・キャンセルでは消さない")
    st["force"] = True   # 3 択で終了が決まった（quit_app）
    t.eq((h(), len(ended)), (True, 1), "「保存せずに終了」「保存して終了」")
    h, st, ended, destroyed = run(True, lambda: None)
    h()
    t.ok(destroyed.wait(8), "応答しない画面は閉じる")
    t.eq((h(), len(ended), st["lost"]), (True, 0, True), "聞けなかった＝印を残す")


def test_backup_kept_on_update(t):
    '''自動更新とビルドの反映は、入れ替える物の一覧だけを触る＝backup/ を消さない・上書きしない'''
    sys.path.insert(0, str(H.ROOT)); sys.path.insert(0, str(H.ROOT / "tools"))
    import app_update
    import build_and_deploy
    M = _mod()
    for items in (app_update.REPLACE_ITEMS, build_and_deploy.TARGETS):
        t.ok(M.ROOT_NAME not in items and not any(str(x).startswith(M.ROOT_NAME) for x in items), f"入れ替える物に入っていない: {items}")
    t.ok(not M.ROOT_NAME.startswith((app_update.PREV_PREFIX, app_update.UPDATE_DIR, build_and_deploy.BACKUP_PREFIX)), "片付ける退避の名前とも重ならない")
