"""serve.py のAPI（設定保存・翻訳の合成・アセット操作・開くファイル・プラグイン/更新の入口）"""
import json
import os
import sys
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import unitpy_helpers as H


def test_settings_save_goes_to_data_dir(t):
    '''__settings/save はデータフォルダの config/settings.json に書く（本体フォルダには書かない）'''
    s = H.server()
    st, obj = H.post_json("/__settings/save", {"data": {"bsnm_x": "日本語", "n": 3}})
    t.eq((st, obj), (200, {"ok": True}), "応答")
    p = Path(s.data_dir) / "config" / "settings.json"
    t.ok(p.is_file(), "データフォルダに作られる")
    t.eq(json.loads(p.read_text(encoding="utf-8")), {"bsnm_x": "日本語", "n": 3}, "中身")
    t.eq(os.path.normcase(s.serve.SETTINGS_FILE), os.path.normcase(str(p)), "SETTINGS_FILE")
    t.ok(os.path.normcase(s.serve.DATA_DIR) != os.path.normcase(str(H.ROOT)), "DATA_DIRは本体と別")


def test_settings_save_never_half_written(t):
    '''保存の最中に読んでも、書きかけ（空・途中まで）の settings.json は返らない。保存は書き終えてから置き換える（一時ファイルは残らない）。
    以前は空にしてから書いていたため、保存と同時の読み込みが空のファイルを受け取ることがあった（全テストで1回・2026-10-09）'''
    import threading
    s = H.server()
    data = {f"bsnm_k{i}": "値" * 40 for i in range(400)}   # 数十KB＝書いている途中を読みやすくする
    bad, stop = [], threading.Event()

    def reader():
        while not stop.is_set():
            st, _, body = H.req("GET", "/config/settings.json")
            try:
                json.loads(body)
            except Exception:
                bad.append((st, body[:30]))

    th = [threading.Thread(target=reader) for _ in range(3)]
    for x in th:
        x.start()
    try:
        for i in range(60):
            data["n"] = i
            st, obj = H.post_json("/__settings/save", {"data": data})
            if st != 200:
                bad.append(("save", st, obj))
    finally:
        stop.set()
        for x in th:
            x.join()
    t.eq(bad[:3], [], f"書きかけを読んだ・保存に失敗した回数 {len(bad)}")
    p = Path(s.data_dir) / "config" / "settings.json"
    t.eq(json.loads(p.read_text(encoding="utf-8"))["n"], 59, "最後に保存した中身")
    t.eq(sorted(x.name for x in p.parent.iterdir()), ["settings.json"], "一時ファイルは残らない")


def test_settings_save_bad_json(t):
    '''壊れたJSON本体は500のエラー応答（サーバーは落ちない）'''
    st, _, _ = H.req("POST", "/__settings/save", headers={"X-NLM-Request": "1"}, body=b"{not json")
    t.eq(st, 500, "status")
    st, _, _ = H.req("GET", "/editor.html")
    t.eq(st, 200, "その後も動く")


def _lang_seed(name="ja.json"):
    """同梱の訳（空の値＝訳していない・予約のキー lang.name 等 は除く＝langpack.parse と同じ）"""
    return {k: v for k, v in json.loads((H.ROOT / "lang" / name).read_text(encoding="utf-8")).items()
            if v != "" and k not in ("lang.name", "lang.author", "lang.for")}


def test_lang_merge_overrides_by_key(t):
    '''/lang/*.json は同梱版を土台に、データフォルダ側の版（利用者の言語パック）をキー単位で上書きして返す'''
    s = H.server()
    seed = _lang_seed()
    keys = list(seed)
    k1, k2 = keys[0], keys[1]
    d = Path(s.data_dir) / "lang"
    d.mkdir(exist_ok=True)
    (d / "ja.json").write_text(json.dumps({k1: "上書き訳", "user.only": "利用者の独自キー"}, ensure_ascii=False), encoding="utf-8")
    st, _, body = H.req("GET", "/lang/ja.json")
    t.eq(st, 200, "status")
    got = json.loads(body)
    t.eq(got[k1], "上書き訳", "上書きされる")
    t.eq(got[k2], seed[k2], "上書きしていないキーは同梱版のまま（旧版の翻訳でも欠けない）")
    t.eq(got["user.only"], "利用者の独自キー", "利用者のキーも残る")
    t.eq(len(got), len(seed) + 1, "キー数")


def test_lang_stale_seed_text_replaced(t):
    '''exe の隣の訳が「公開した版の同梱の文そのまま」（lang/history/released.json の表）なら使わず、今の同梱の文を返す（2026-10-28）。
    以前は、同じキーのまま直した文が、初回の起動で写した古い訳に上書きされて今の利用者に届かなかった。利用者が書き換えた文・他のキーの古い文・
    同梱に無いキーは今までどおり exe の隣の文'''
    s = H.server()
    seed, old = _lang_seed(), s.serve.LANGS.released()["ja.json"]
    k_old = "rt.foot"   # v2.1.1-oz で直した注記（リウェイト）。v2.1.0-oz までの文は表にある
    stale = next(iter(old[k_old]))
    k2, k3 = [k for k in seed if k not in old][:2]
    d = Path(s.data_dir) / "lang"
    d.mkdir(exist_ok=True)
    (d / "ja.json").write_text(json.dumps({k_old: stale, k2: "利用者が書き換えた訳", k3: stale, "user.only": "独自のキー"}, ensure_ascii=False), encoding="utf-8")
    try:
        st, _, body = H.req("GET", "/lang/ja.json")
        got = json.loads(body)
        t.eq(st, 200, "status")
        t.eq(got[k_old], seed[k_old], "昔の同梱の文そのまま＝今の同梱の文")
        t.eq((got[k2], got[k3], got["user.only"]), ("利用者が書き換えた訳", stale, "独自のキー"), "書き換えた文・他のキーの古い文・独自のキーは exe の隣の文")
    finally:
        (d / "ja.json").unlink(missing_ok=True)


def test_lang_only_seed_and_only_user(t):
    '''データフォルダ側に無い言語は同梱版のみ、同梱に無い言語はデータフォルダ側のみ、どちらも無ければ404'''
    s = H.server()
    d = Path(s.data_dir) / "lang"
    d.mkdir(exist_ok=True)
    (d / "en.json").unlink(missing_ok=True)
    st, _, body = H.req("GET", "/lang/en.json")
    t.eq(json.loads(body), _lang_seed("en.json"), "同梱のみ")
    (d / "xx-user.json").write_text('{"a":"b"}', encoding="utf-8")
    st, _, body = H.req("GET", "/lang/xx-user.json")
    t.eq((st, json.loads(body)), (200, {"a": "b"}), "利用者のみ")
    st, _, _ = H.req("GET", "/lang/nonexistent-zz.json")
    t.eq(st, 404, "どちらも無い")


def test_lang_broken_user_file_ignored(t):
    '''データフォルダ側の翻訳が壊れていても同梱版を返す'''
    s = H.server()
    d = Path(s.data_dir) / "lang"
    d.mkdir(exist_ok=True)
    (d / "ja.json").write_text("{壊れた", encoding="utf-8")
    st, _, body = H.req("GET", "/lang/ja.json")
    t.eq(st, 200, "status")
    t.eq(json.loads(body), _lang_seed(), "同梱版")


def test_lang_name_restricted(t):
    '''/lang/ の合成は英数字・_-の名前の .json だけ。..で抜けた先はルート内の実ファイルをそのまま返す（合成されない）'''
    st, _, body = H.req("GET", "/lang/..%2fconfig%2fsettings.default.json")
    t.eq(st, 200, "ルート内に正規化される")
    t.eq(body, (H.ROOT / "config" / "settings.default.json").read_bytes(), "合成されず実ファイルそのまま")
    st, _, _ = H.req("GET", "/lang/..%5Cconfig%5Csettings.default.json")
    t.eq(st, 404, "バックスラッシュ")


def test_asset_save_rename_delete(t):
    '''アセットの保存・同名の連番付与・改名・削除。ファイルはデータフォルダのasset/に出来る'''
    s = H.server()
    ad = Path(s.data_dir) / "asset"
    st, obj = H.post_json("/__asset/save", {"name": "テスト", "data": {"name": "テスト", "v": 1}})
    t.eq((st, obj), (200, {"ok": True, "name": "テスト.nlmclip", "label": "テスト"}), "保存")
    t.ok((ad / "テスト.nlmclip").is_file(), "ファイルが出来る")
    st, obj = H.post_json("/__asset/save", {"name": "テスト", "data": {"v": 2}})
    t.eq((obj["name"], obj["label"]), ("テスト (2).nlmclip", "テスト (2)"), "同名は連番（黙って上書きしない）")
    t.eq(json.loads((ad / "テスト (2).nlmclip").read_text(encoding="utf-8")), {"v": 2, "name": "テスト (2)"}, "中の名前（MEDIA に出る名前）にも同じ番号が付き、中身はそのまま")
    t.eq(json.loads((ad / "テスト.nlmclip").read_text(encoding="utf-8"))["v"], 1, "元は無事")
    st, obj = H.post_json("/__asset/rename", {"from": "テスト (2).nlmclip", "to": "改名後"})
    t.eq(obj, {"ok": True, "name": "改名後.nlmclip"}, "改名")
    t.ok((ad / "改名後.nlmclip").is_file() and not (ad / "テスト (2).nlmclip").exists(), "改名の結果")
    t.eq(json.loads((ad / "改名後.nlmclip").read_text(encoding="utf-8"))["name"], "改名後", "nameも更新")
    st, obj = H.post_json("/__asset/rename", {"from": "改名後.nlmclip", "to": "テスト"})
    t.eq((obj.get("ok"), obj.get("error")), (False, "exists"), "別クリップと同名への改名は拒否（文言ではなく種類を返し、JSが表示言語で訳す）")
    st, obj = H.post_json("/__asset/delete", {"name": "改名後.nlmclip"})
    t.eq(obj, {"ok": True}, "削除")
    t.ok(not (ad / "改名後.nlmclip").exists(), "消えた")
    st, _, body = H.req("GET", "/asset/" + quote("テスト.nlmclip"))
    t.eq((st, json.loads(body)["v"]), (200, 1), "GETで取れる")
    H.post_json("/__asset/delete", {"name": "テスト.nlmclip"})


def test_asset_name_sanitized(t):
    '''アセット名の ..・区切り・ドライブ名はファイル名だけに潰され、asset/の外へ出ない'''
    s = H.server()
    ad = Path(s.data_dir) / "asset"
    outside = Path(s.data_dir)
    before = set(os.listdir(outside))
    made = []
    for nm in ("..\\..\\evil", "../../evil", "C:\\evil", "..", "a/b/c"):
        st, obj = H.post_json("/__asset/save", {"name": nm, "data": {}})
        t.eq(st, 200, nm)
        got = obj["name"]
        t.ok(("/" not in got) and ("\\" not in got) and ":" not in got, f"名前に区切り: {got}")
        t.ok((ad / got).is_file(), f"asset/内に作られる: {nm} -> {got}")
        made.append(ad / got)
    t.eq(set(os.listdir(outside)) - before, set(), "データフォルダ直下に何も増えていない")
    victim = Path(s.data_dir) / "victim.txt"
    victim.write_text("x")
    H.post_json("/__asset/delete", {"name": "..\\victim.txt"})
    H.post_json("/__asset/delete", {"name": "../victim.txt"})
    t.ok(victim.exists(), "asset/の外のファイルは消せない")
    for p in made:   # 同じサーバーを使うほかのテスト（一覧）の数に入らないように片付ける
        p.unlink()


def test_asset_long_name_and_parallel(t):
    '''長い名前（300文字）でも保存・改名できる（ファイル名だけ切り、中の名前はそのまま）。同じ名前を同時に保存しても上書きせず、全部が別の番号のファイルになる'''
    from concurrent.futures import ThreadPoolExecutor
    s = H.server()
    ad = Path(s.data_dir) / "asset"
    try:
        long = "長い" * 150
        st, obj = H.post_json("/__asset/save", {"name": long, "data": {"name": long}})
        t.eq((st, obj["ok"], obj["label"]), (200, True, long), "長い名前の保存")
        t.ok(len(obj["name"]) <= 110, f"ファイル名は切る: {len(obj['name'])}文字")
        t.eq(json.loads((ad / obj["name"]).read_text(encoding="utf-8")), {"name": long}, "中の名前は切らない")
        long2 = "別の" * 150
        st, obj = H.post_json("/__asset/rename", {"from": obj["name"], "to": long2 + ".nlmclip"})
        t.eq((st, obj["ok"], json.loads((ad / obj["name"]).read_text(encoding="utf-8"))), (200, True, {"name": long2}), "長い名前への改名")
        H.post_json("/__asset/delete", {"name": obj["name"]})
        with ThreadPoolExecutor(8) as ex:
            names = [o["name"] for _, o in ex.map(lambda i: H.post_json("/__asset/save", {"name": "同時", "data": {"name": "同時", "v": i}}), range(16))]
        t.eq(len(set(names)), 16, "別々の名前になる")
        t.eq(sorted(json.loads((ad / n).read_text(encoding="utf-8"))["v"] for n in names), list(range(16)), "16個とも中身が残る")
        t.eq([p.name for p in ad.glob("*.tmp")], [], "書きかけのファイルを残さない")
    finally:
        for p in list(ad.glob("*")):
            p.unlink()


def test_asset_subfolder_rename_delete(t):
    '''サブフォルダの中のアセットの改名・削除は、その1つだけを変える（以前はファイル名だけを見て、直下の同じ名前の別のアセットを消した）。
    大文字・小文字だけの改名もできる。無い物・asset/ の外・.nlmclip でない物は notFound で、何も変えない'''
    import shutil
    s = H.server()
    ad = Path(s.data_dir) / "asset"
    sub = ad / "部品" / "サビ"
    sub.mkdir(parents=True)
    tree = lambda: {p.relative_to(ad).as_posix(): p.read_text(encoding="utf-8") for p in ad.rglob("*") if p.is_file()}
    try:
        for d, v in ((ad, "直下"), (sub, "中")):
            for nm in ("同じ.nlmclip", "abc.nlmclip"):
                (d / nm).write_text(json.dumps({"name": nm[:-8], "v": v}, ensure_ascii=False), encoding="utf-8")
        (ad / "メモ.txt").write_text("x", encoding="utf-8")
        before = tree()
        st, obj = H.post_json("/__asset/rename", {"from": "部品/サビ/同じ.nlmclip", "to": "変えた"})
        t.eq((st, obj), (200, {"ok": True, "name": "変えた.nlmclip"}), "サブフォルダの中の改名")
        now = tree()
        t.eq(json.loads(now.pop("部品/サビ/変えた.nlmclip")), {"name": "変えた", "v": "中"}, "同じフォルダの中で名前が変わり、中身は残る")
        t.eq(now, {k: v for k, v in before.items() if k != "部品/サビ/同じ.nlmclip"}, "ほかのファイルはそのまま")
        t.eq(H.post_json("/__asset/rename", {"from": "部品/サビ/変えた.nlmclip", "to": "ABC"})[1], {"ok": False, "error": "exists"},
             "同じフォルダに同じ名前（大文字・小文字の違いだけ）の別のクリップがあれば断る")
        t.eq(H.post_json("/__asset/rename", {"from": "部品/サビ/abc.nlmclip", "to": "ABC"})[1], {"ok": True, "name": "ABC.nlmclip"}, "自分の名前の大文字・小文字だけを変える")
        t.eq(sorted(os.listdir(sub)), ["ABC.nlmclip", "変えた.nlmclip"], "ファイルの名前も変わる")
        t.eq(json.loads((sub / "ABC.nlmclip").read_text(encoding="utf-8")), {"name": "ABC", "v": "中"}, "中の名前も変わる")
        t.eq(H.post_json("/__asset/delete", {"name": "部品/サビ/変えた.nlmclip"})[1], {"ok": True}, "サブフォルダの中の削除")
        t.eq(sorted(tree()), sorted(["同じ.nlmclip", "abc.nlmclip", "メモ.txt", "部品/サビ/ABC.nlmclip"]), "その1つだけが消える")
        now = tree()
        for bad in ("無い.nlmclip", "部品/サビ/無い.nlmclip", "メモ.txt", "../config/settings.json", "部品/../../victim.nlmclip", "部品\\..\\..\\x.nlmclip",
                    "C:/x.nlmclip", "/x.nlmclip", "", "部品//ABC.nlmclip", None):
            t.eq(H.post_json("/__asset/rename", {"from": bad, "to": "新しい名前"})[1], {"ok": False, "error": "notFound"}, f"改名できない: {bad}")
            if bad not in ("無い.nlmclip", "部品/サビ/無い.nlmclip"):   # もう無い物の削除は成功のまま
                t.eq(H.post_json("/__asset/delete", {"name": bad})[1], {"ok": False, "error": "notFound"}, f"消せない: {bad}")
        t.eq(tree(), now, "何も変わらない")
    finally:
        shutil.rmtree(ad / "部品")
        for p in list(ad.glob("*")):
            p.unlink()


def test_asset_list_and_open(t):
    '''/__asset/list は asset/ の中のファイルを相対パスと「大きさと更新時刻」で返す（サブフォルダの中も・中身が変わると印が変わる・輪のリンクで止まらない）。
    /__asset/open は asset/ か、名前を送った物のあるフォルダだけを開く。asset/ の外・無い物・.nlmclip でない物の名前は断る'''
    import shutil
    import subprocess
    s = H.server()
    ad = Path(s.data_dir) / "asset"
    sub = ad / "部品 #1" / "サビ"
    sub.mkdir(parents=True)
    ls = lambda: H.post_json("/__asset/list", {})[1]
    loop = ad / "輪"
    try:
        for p in (ad / "b.nlmclip", ad / "A.nlmclip", sub / "中.nlmclip", ad / "メモ.txt"):
            p.write_text("{}", encoding="utf-8")
        a = ls()
        t.eq((a["ok"], [f["rel"] for f in a["files"]]), (True, ["A.nlmclip", "b.nlmclip", "メモ.txt", "部品 #1/サビ/中.nlmclip"]), "名前の順（大文字・小文字は同じ）・サブフォルダの中も")
        t.eq(ls(), a, "何も変えなければ同じ印")
        (ad / "b.nlmclip").write_text('{"x":1}', encoding="utf-8")
        b = ls()
        t.eq([x["rel"] for x, y in zip(a["files"], b["files"]) if x["sig"] != y["sig"]], ["b.nlmclip"], "変えた物だけ印が変わる")
        if subprocess.run(["cmd", "/c", "mklink", "/J", str(loop), str(ad)], capture_output=True).returncode == 0:   # asset/ の中に asset/ 自身へのリンク
            t.eq([f["rel"] for f in ls()["files"]], [f["rel"] for f in b["files"]], "輪になったリンクの中を何度も並べない")
            os.rmdir(str(loop))
        op = lambda body: H.post_json("/__asset/open", body)
        same = lambda got, want: os.path.normcase(os.path.realpath(got)) == os.path.normcase(os.path.realpath(want))
        st, o = op({})
        t.ok(st == 200 and o["ok"] and same(o["opened"], ad), f"名前が無ければ asset/: {o}")
        st, o = op({"name": "部品 #1/サビ/中.nlmclip"})
        t.ok(o["ok"] and same(o["opened"], sub), f"その物のあるフォルダ: {o}")
        for bad in ("..", "../config/settings.json", "../x.nlmclip", "部品 #1", "部品 #1/../../x.nlmclip", "C:/x.nlmclip", "C:\\x.nlmclip", "//host/x.nlmclip", "メモ.txt",
                    "無い.nlmclip", "", ["A.nlmclip"], 5):
            t.eq(op({"name": bad}), (200, {"ok": False, "error": "notFound"}), f"断る: {bad}")
        t.eq(H.req("POST", "/__asset/open", body=b"{}")[0], 403, "ヘッダー無しは断る")
    finally:
        if loop.exists():
            os.rmdir(str(loop))
        shutil.rmtree(ad / "部品 #1")
        for p in list(ad.glob("*")):
            p.unlink()


def test_openarg(t):
    '''__openarg: NLM_OPEN_FILE が無ければ ok:false、あれば中身と保存先の id（場所は返さない）を返す。保存は /__project/save へ id で＝同じファイルへ書き戻す
    （上書きする前の控えは test_project_backup.py・保存先の表は test_project_files.py）'''
    s = H.server()
    st, _, body = H.req("GET", "/__openarg")
    t.eq(json.loads(body), {"ok": False}, "未指定")
    st, obj = H.post_json("/__project/save", {"text": "x"})
    t.eq(st, 400, "保存先の無い保存は400")
    p = Path(s.data_dir) / "open.nlmf"
    p.write_text('{"v":1}', encoding="utf-8")
    old = s.serve.OPEN_FILE
    s.serve.OPEN_FILE = str(p)
    try:
        st, _, body = H.req("GET", "/__openarg")
        o = json.loads(body)
        t.eq((o["ok"], o["text"], o["name"], o["folder"], o["mapDir"], sorted(o)), (True, '{"v":1}', "open.nlmf", p.parent.name, False,
              ["folder", "mapDir", "name", "ok", "target", "text"]), "読み込み（場所は返さない）")
        st, obj = H.post_json("/__project/save", {"target": o["target"], "text": '{"v":2}'})
        t.eq(obj, {"ok": True, "name": "open.nlmf", "mapDir": False}, "保存")
        t.eq(p.read_text(encoding="utf-8"), '{"v":2}', "書き戻し")
    finally:
        s.serve.OPEN_FILE = old


def test_rating_and_update_endpoints_guarded(t):
    '''__rating/__update のPOSTもヘッダー必須。知らない操作は404。status は200で形が合う'''
    st, _, _ = H.req("POST", "/__rating/status", body=b"{}")
    t.eq(st, 403, "rating ヘッダー無し")
    st, _, _ = H.req("POST", "/__update/status", body=b"{}")
    t.eq(st, 403, "update ヘッダー無し")
    for path in ("/__rating/openNotes", "/__automodder/openNotes"):   # ブラウザを開く窓口（2026-10-28）も守られている
        st, _, _ = H.req("POST", path, body=b'{"version":"0.1.0"}')
        t.eq(st, 403, f"{path} ヘッダー無し")
    st, obj = H.post_json("/__rating/status", {})
    t.eq(st, 200, "rating status")
    t.eq(obj["current"], None, "未導入")
    t.eq(obj["installed"], [], "未導入の一覧")
    st, obj = H.post_json("/__rating/bogus", {})
    t.eq(st, 404, "rating 不明")
    st, obj = H.post_json("/__update/bogus", {})
    t.eq(st, 404, "update 不明")
    st, obj = H.post_json("/__update/status", {})
    t.eq(st, 200, "update status")
    t.ok(isinstance(obj, dict), "辞書")


def test_first_run(t):
    '''初めて起動した人かの見分け（操作のモードを聞く画面の文）: config/ が無い・空・同梱の初期値だけ＝初めて。設定や記録のファイルが 1 つでもあれば前からの人。/__update/status の firstRun'''
    import tempfile
    s = H.server().serve
    old = s.CONFIG_DIR
    try:
        with tempfile.TemporaryDirectory() as d:
            s.CONFIG_DIR = os.path.join(d, "config")
            t.eq(s._first_run(), True, "config/ が無い")
            os.makedirs(s.CONFIG_DIR)
            t.eq(s._first_run(), True, "空")
            open(os.path.join(s.CONFIG_DIR, "settings.default.json"), "w").close()
            t.eq(s._first_run(), True, "同梱の初期値だけ（python serve.py）")
            open(os.path.join(s.CONFIG_DIR, "window.json"), "w").close()
            t.eq(s._first_run(), False, "記録がある")
    finally:
        s.CONFIG_DIR = old
    st, obj = H.post_json("/__update/status", {})
    t.eq((st, obj.get("firstRun")), (200, s.FIRST_RUN), "起動した時に決めた値を返す")


def test_update_cancel_and_open_releases(t):
    '''__update/cancel はダウンロードしていない時も壊れずに今の状態を返す（途中で取り消す働きは tools/update_test.py）。
    __update/openReleases は決まったリリースのページを開く（テストでは NLM_NO_OPEN で開かずに opened で返る）'''
    import app_update
    st, obj = H.post_json("/__update/cancel", {})
    t.eq((st, obj.get("ok"), obj.get("state")), (200, True, "idle"), "ダウンロードしていない時の取り消し")
    st, obj = H.post_json("/__update/openReleases", {"url": "https://example.com/evil"})   # JS から URL を受け取らない
    t.eq((st, obj), (200, {"ok": True, "opened": app_update.RELEASES_URL}), "リリースのページ（URL は app_update.py に固定）")
    st, obj = H.post_json("/__update/openNotes", {"lang": "en", "version": "v2.1.1-oz"})
    t.eq(obj.get("opened"), app_update.NOTES_URL["en"] + "#v211-oz", "変更履歴（英語・その版の見出し）")


def test_rating_use_unknown_version(t):
    '''__rating/use は取り込み済みでない版を拒否する（パスのような値も）'''
    for v in ("9.9.9", "../../x", "", None):
        st, obj = H.post_json("/__rating/use", {"version": v})
        t.eq((st, obj.get("ok"), obj.get("error")), (200, False, "notInstalled"), f"version={v!r}")


def test_rating_measure_validation(t):
    '''__rating/measure は不正な入力（ファイル数・名前・型）を badInput で拒否し、未導入なら notInstalled'''
    ok2 = [{"name": "Info.dat", "text": "{}"}, {"name": "ExpertStandard.dat", "text": "{}"}]
    cases = [
        ({"files": []}, "badInput"),
        ({"files": "x"}, "badInput"),
        ({"files": ok2[:1]}, "badInput"),
        ({"files": [{"name": "../x.dat", "text": "{}"}, ok2[1]]}, "badInput"),
        ({"files": [{"name": "x.exe", "text": "{}"}, ok2[1]]}, "badInput"),
        ({"files": [{"name": "a.dat", "text": 5}, ok2[1]]}, "badInput"),
        ({"files": ok2}, "notInstalled"),
    ]
    for body, code in cases:
        st, obj = H.post_json("/__rating/measure", body)
        t.eq(obj.get("error"), code, json.dumps(body, ensure_ascii=False)[:80])


def test_convert_ogg_endpoint(t):
    '''__convert/toOgg: ffmpegが無ければ ffmpeg-not-found のJSON。あれば壊れた入力で ok:false（変換失敗）'''
    import shutil
    st, hd, body = H.req("POST", "/__convert/toOgg?ext=mp3", headers={"X-NLM-Request": "1"}, body=b"not audio")
    if shutil.which("ffmpeg"):
        t.eq(st, 200, "status")
        t.eq(json.loads(body).get("ok"), False, "壊れた音声は失敗")
    else:
        t.eq(json.loads(body), {"ok": False, "error": "ffmpeg-not-found"}, "ffmpeg無し")


def test_convert_ogg_error_with_large_body(t):
    '''__convert/toOgg: 数MBの音源を送っても、変換しない時のエラー（ffmpeg無し・切り貼り表がおかしい）の応答が届く'''
    # 以前は音源を読まずに応答して閉じていたため、Windows では残ったデータのせいで接続がリセットされ、
    # 応答が届かずに通信エラーになっていた（小さい音源だとタイミング次第で通る）。ffmpeg の有無は serve 側の which を差し替えて作る
    import types
    s = H.server()
    big = b"\0" * (8 * 1024 * 1024)
    real = s.serve.shutil
    try:
        for which, query, want in ((None, "ext=mp3", "ffmpeg-not-found"),
                                   ("ffmpeg", "ext=wav&segs=" + quote(json.dumps([[3, 2, 0]])), "bad-segs")):
            s.serve.shutil = types.SimpleNamespace(which=lambda name, w=which: w)
            st, hd, body = H.req("POST", "/__convert/toOgg?" + query, headers={"X-NLM-Request": "1"}, body=big)
            t.eq((st, json.loads(body)), (200, {"ok": False, "error": want}), want)
    finally:
        s.serve.shutil = real


def test_post_reply_with_unread_body(t):
    '''本体を使わない応答（拒否・不明な操作・本体の要らない操作）でも、数MBの本体を送った時に応答が届く'''
    # 本体を読まずに応答して閉じると、Windows では残ったデータのせいで接続がリセットされ応答が届かないことがある
    # （小さい本体だとタイミング次第で、全テストでたまに __update/status が ConnectionAbortedError になっていた）
    big = b"\0" * (8 * 1024 * 1024)
    for path, hdr, want in (("/__update/status", {"X-NLM-Request": "1"}, 200),
                            ("/__update/bogus", {"X-NLM-Request": "1"}, 404),
                            ("/__rating/status", {"X-NLM-Request": "1"}, 200),
                            ("/__rating/bogus", {"X-NLM-Request": "1"}, 404),
                            ("/__nothing", {"X-NLM-Request": "1"}, 404),
                            ("/__update/status", {}, 403)):
        st, _, _ = H.req("POST", path, headers=hdr, body=big)
        t.eq(st, want, path + (" ヘッダー無し" if not hdr else ""))


def test_post_broken_content_length(t):
    '''Content-Length が数値でない・本体より長い・とても大きい要求にも応答が返る（拒否する要求の本体は上限を超えたら読まない）'''
    import time
    ok = {"X-NLM-Request": "1"}
    for hdr, want, label in (({**ok, "Content-Length": "abc"}, 200, "数値でない"),
                             ({"Content-Length": "abc"}, 403, "数値でない・ヘッダー無し"),
                             ({**ok, "Content-Length": "100"}, 200, "本体より長い（届かない分は待ち切りで諦める）"),
                             ({"Content-Length": str(512 * 1024 * 1024)}, 403, "とても大きい・ヘッダー無し（読まずに拒否）")):
        t0 = time.time()
        st, _, _ = H.req("POST", "/__update/status", headers=hdr, body=None)
        t.eq(st, want, label)
        t.ok(time.time() - t0 < 5, label + ": すぐ返る")


def test_help_open_fixed_names_only(t):
    '''/__help/*（ヘルプのメニュー・「NLM について」・2026-10-28）: 決まった名前だけを受け、URL・ファイルの場所はサーバーに固定
    （JS から URL・パスを渡せない）。言語は ja（と無し）は日本語・ほかは英語のページ。文書は データフォルダ（exe の隣）→本体のフォルダの順に探す。ヘッダー無しは 403'''
    s = H.server()
    sv = s.serve
    opened = []
    saved = (sv._help_open_url, sv._help_open_file, sv._NO_OPEN)
    sv._help_open_url, sv._help_open_file, sv._NO_OPEN = (lambda u: opened.append(("url", u))), (lambda p: opened.append(("file", p))), False
    try:
        st, obj = H.post_json("/__help/open", {"doc": "tutorial", "lang": "en"})
        t.eq((st, obj, opened[-1]), (200, {"ok": True, "opened": sv.HELP_DOCS["tutorial"]["en"]}, ("url", sv.HELP_DOCS["tutorial"]["en"])), "英語のチュートリアル")
        st, obj = H.post_json("/__help/open", {"doc": "advanced", "lang": "ko"})
        t.eq(obj["opened"], "https://github.com/Oz-Co-two/nlm-oz-co2/blob/master/docs/tutorial-advanced.en.md", "言語パックの言語（ページの無い言語）は英語のページ（2026-12-09）")
        st, obj = H.post_json("/__help/open", {"doc": "advanced"})
        t.eq(obj["opened"], "https://github.com/Oz-Co-two/nlm-oz-co2/blob/master/docs/tutorial-advanced.md", "言語が無ければ日本語")
        n = len(opened)
        for body in ({"doc": "https://example.com/"}, {"doc": ["tutorial"]}, {"doc": "__proto__"}, {}, {"url": "https://example.com/"}):
            st, obj = H.post_json("/__help/open", body)
            t.eq((st, obj), (200, {"ok": False, "error": "bad-request"}), f"受けない: {body}")
        t.eq(len(opened), n, "受けない名前では何も開かない")
        # 文書: データフォルダに無ければ本体のフォルダ（LICENSE は本体にある）
        st, obj = H.post_json("/__help/openFile", {"name": "license"})
        t.eq((st, obj), (200, {"ok": True, "opened": "LICENSE"}), "ライセンス")
        t.eq(os.path.normcase(opened[-1][1]), os.path.normcase(os.path.join(sv.BASE_DIR, "LICENSE")), "本体のフォルダの LICENSE")
        p = Path(s.data_dir) / "THIRD_PARTY_NOTICES.txt"
        p.write_text("x", encoding="utf-8")
        try:
            H.post_json("/__help/openFile", {"name": "notices"})
            t.eq(os.path.normcase(opened[-1][1]), os.path.normcase(str(p)), "データフォルダ（exe の隣）を先に探す")
        finally:
            p.unlink()
        n = len(opened)
        for body in ({"name": "../LICENSE"}, {"name": "LICENSE"}, {"name": r"C:\Windows\win.ini"}, {"name": 1}):
            st, obj = H.post_json("/__help/openFile", body)
            t.eq(obj, {"ok": False, "error": "bad-request"}, f"受けない: {body}")
        files = dict(sv.HELP_FILES)
        sv.HELP_FILES["license"] = "NO_SUCH_FILE_FOR_TEST"
        try:
            st, obj = H.post_json("/__help/openFile", {"name": "license"})
            t.eq(obj, {"ok": False, "error": "missing"}, "見つからない")
        finally:
            sv.HELP_FILES.clear(); sv.HELP_FILES.update(files)
        t.eq(len(opened), n, "受けない・見つからない時は何も開かない")
        st, obj = H.post_json("/__help/bogus", {})
        t.eq(st, 404, "知らない動作")
        for path in ("/__help/open", "/__help/openFile"):
            st, _, _ = H.req("POST", path, body=b'{"doc":"tutorial","name":"license"}')
            t.eq(st, 403, f"{path} ヘッダー無し")
        t.eq(len(opened), n, "ヘッダー無しでは開かない")
    finally:
        sv._help_open_url, sv._help_open_file, sv._NO_OPEN = saved
