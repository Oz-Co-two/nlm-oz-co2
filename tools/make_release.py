"""GitHub リリースに添付する 2 つのファイルを作る: 配布 zip と update.json（アプリ内の自動更新が読む）。

使い方:  python tools/make_release.py        （先に tools/build_and_deploy.py でビルドしておく）
出力:    dist/release/NonLinearMapper-<版>.zip と dist/release/update.json

- 版は js/constants.js の APP_VERSION。ビルド結果（dist/NonLinearMapper）の版・CHANGELOG の先頭の版と一致しないと止まる。
- 自動更新で差し替える物（app_update.REPLACE_ITEMS＝exe・_internal・案内文・LICENSE・THIRD_PARTY_NOTICES.txt）が
  ビルド結果に揃っていないと止まる（zip は dist/NonLinearMapper の中身を全部入れる）。
- update.json の更新内容は CHANGELOG.md / CHANGELOG.en.md の「## v〇.〇.〇-oz」ごとの、行頭の太字（- **〜**）。
  日英で版の並びと見出しの数が違うと止まる（英語表示で抜けが出ないように）。
- ビルド結果の lang/history/released.json（公開した版の訳のうち今と違う文の表・tools/lang_history.py）が、公開した全部の版の文を
  含んでいないと止まる（足りないと、exe の隣の古い訳が、同じキーのまま直した文を今の利用者の画面で上書きする）。
- できた zip を app_update.py と同じ検査（照合・展開・版の確認）に通してから終わる。
- 公開のコミットとタグは tools/make_public.py。公開はこの後に手で行う（gh release create <タグ> <zip> <update.json> ...）。update.json を添付し忘れると、
  旧版のアプリは「最新リリースに update.json が無い」ので更新を知らせられない。
- LGPL の部品のソース（release-assets/lgpl-src/・git の管理外）も同じリリースに添付する（THIRD_PARTY_NOTICES.txt の付録Cで
  約束している）。フォルダか SOURCES.txt が無いと止まる。中のファイルは1つの zip（dist/release/LGPL-library-sources-<版>.zip）に
  まとめて添付する（2026-10-22・利用者の要望: 9ファイルが並ぶとリリースのページでどれが本体か分からない）。
  `python tools/make_release.py --lgpl-only` はこの zip だけを作る（公開済みの版に後から添付し直す時用）。
- 公開の検査（tools/public_check.py・tools/README.md「公開の検査」）: 始めにコミット済みの HEAD（GitHub へ出す中身）、zip を作る前に
  ビルド結果（dist/NonLinearMapper）、最後に作った物（zip・update.json・LGPL の zip）を調べ、PC の中の場所・ユーザー名・サーバーの
  場所などの止める当たりがあれば止まる（作った物は消す）。--lgpl-only は作った LGPL の zip だけを調べる。
"""
import hashlib, json, re, sys, tempfile, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import app_update  # noqa: E402

DIST = ROOT / "dist" / "NonLinearMapper"
OUT = ROOT / "dist" / "release"
LGPL_SRC = ROOT / "release-assets" / "lgpl-src"


def fail(msg):
    print(f"エラー: {msg}", file=sys.stderr)
    sys.exit(1)


def check_public(title, cleanup=(), **kw):
    """公開の検査（tools/public_check.py の run。kw は mode・dirs 等）。止める当たりがあれば全部を出し、cleanup の物を消して止まる"""
    import public_check as pc
    try:
        res = pc.run(repo=ROOT, **kw)
    except pc.UsageError as ex:
        res = None
        msg = f"公開の検査（{title}）ができません: {ex}"
    if res is not None and res.rc == 0:
        unread = f"・中を見ていない物 {len(res.unread)}（{res.unread[0][1]} 等）" if res.unread else ""
        print(f"公開の検査（{title}）: 見たファイル {res.files}・止める当たり 0・許した {len(res.allowed)}{unread}（{res.secs:.1f} 秒）")
        return
    if res is not None:
        print(pc.report(res), end="")
        msg = (f"公開の検査（{title}）で止める当たりが {len(res.stops)} 件あります（上の一覧）" if res.rc == 1
               else f"公開の検査（{title}）を止めました: {res.guard}")
    for p in cleanup:
        Path(p).unlink(missing_ok=True)
    if cleanup:
        msg += "。作った物は消しました"
    fail(msg)


def headline(line):
    """'- **見出し**（補足）' → '見出し'。リンク・コードの記号は外す"""
    m = re.match(r"- \*\*(.+?)\*\*", line)
    if not m:
        return None
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", m.group(1))
    return s.replace("`", "").strip()


def parse_changelog(path):
    """[(版, [見出し…]), …]（書かれた順＝新しい順）"""
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.fullmatch(r"## (v\d+\.\d+\.\d+-oz)\s*", line)
        if m:
            out.append((m.group(1), []))
        elif out and (h := headline(line)):
            out[-1][1].append(h)
    if not out:
        fail(f"{path.name} に「## v〇.〇.〇-oz」の見出しがありません")
    return out


def build_notes(ver):
    ja, en = parse_changelog(ROOT / "CHANGELOG.md"), parse_changelog(ROOT / "CHANGELOG.en.md")
    if [v for v, _ in ja] != [v for v, _ in en]:
        fail(f"CHANGELOG.md と CHANGELOG.en.md の版の並びが違います\n  ja: {[v for v, _ in ja]}\n  en: {[v for v, _ in en]}")
    if ja[0][0] != ver:
        fail(f"CHANGELOG の先頭の版（{ja[0][0]}）が APP_VERSION（{ver}）と違います")
    notes = []
    for (v, hj), (_, he) in zip(ja, en):
        if len(hj) != len(he) or not hj:
            fail(f"{v}: 太字の見出しの数が日英で違うか、ありません（ja {len(hj)} / en {len(he)}）")
        notes.append({"version": v, "ja": hj, "en": he})
    return notes


def lgpl_sources():
    srcs = sorted(p for p in LGPL_SRC.glob("*") if p.is_file()) if LGPL_SRC.is_dir() else []
    if not any(p.name == "SOURCES.txt" for p in srcs):
        fail(f"{LGPL_SRC.relative_to(ROOT)} に LGPL の部品のソースと SOURCES.txt がありません（CLAUDE.md の「ビルドと配布」と docs/開発メモ/ビルドと配布.md の「ビルド・実行」）")
    return srcs


def make_lgpl_bundle(ver):
    """LGPL の部品のソース（tar・署名・SOURCES.txt）を1つの zip に。tar は圧縮済みなのでそのまま入れる"""
    srcs = lgpl_sources()
    OUT.mkdir(parents=True, exist_ok=True)
    bpath = OUT / f"LGPL-library-sources-{ver}.zip"
    top = bpath.stem
    with zipfile.ZipFile(bpath, "w") as zf:
        for p in srcs:
            packed = p.suffix in (".gz", ".xz", ".bz2", ".zip")
            zf.write(p, f"{top}/{p.name}", compress_type=zipfile.ZIP_STORED if packed else zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(bpath) as zf:   # 壊れていないか
        bad = zf.testzip()
        if bad:
            fail(f"{bpath.name} の {bad} が読めません")
    return bpath, srcs


def make_zip(ver):
    zpath = OUT / f"{app_update.ZIP_TOP}-{ver}.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for p in sorted(DIST.rglob("*")):
            if p.is_file():
                zf.write(p, f"{app_update.ZIP_TOP}/" + p.relative_to(DIST).as_posix())
    return zpath


def main():
    ver = app_update.read_app_version(str(ROOT))
    if not app_update.vtuple(ver):
        fail(f"APP_VERSION（{ver!r}）が v〇.〇.〇-oz の形ではありません")
    if "--lgpl-only" in sys.argv[1:]:
        bpath, srcs = make_lgpl_bundle(ver)
        check_public("LGPL の部品のソースの zip", cleanup=[bpath], mode="dir", dirs=[bpath])
        print(f"作成しました: {bpath.relative_to(ROOT)}  {bpath.stat().st_size / 1048576:.1f}MB（{len(srcs)} ファイル）")
        return
    # 公開する中身（GitHub へ出す master の tree）に PC の中の場所などが無いか。作業中で未コミットの物は見ない（公開されない）
    check_public("コミット済みの HEAD", mode="head", rev="HEAD")
    if not (DIST / app_update.EXE_NAME).is_file():
        fail(f"{DIST} にビルド結果がありません（先に python tools/build_and_deploy.py）")
    built = app_update.read_app_version(str(DIST / "_internal"))
    if built != ver:
        fail(f"ビルド結果の版（{built}）が APP_VERSION（{ver}）と違います。ビルドし直してください")
    missing = [n for n in app_update.REPLACE_ITEMS if not (DIST / n).exists()]
    if missing:   # 案内文・ライセンス（LICENSE・THIRD_PARTY_NOTICES.txt）は nlm.spec がビルドの最後に写す
        fail(f"{DIST} に {', '.join(missing)} がありません。nlm.spec でビルドし直してください")
    # 公開した版の訳の表（exe の隣の古い訳が、直した文を上書きしないように。tools/lang_history.py）
    import lang_history
    miss = lang_history.missing(ROOT, DIST / "_internal" / "lang")
    if miss:
        fail(f"ビルド結果の lang/history/released.json に、公開した版の訳が {len(miss)} 件足りません（例: {miss[0]}）。"
             "python tools/lang_history.py で作り直してからビルドし直してください")
    lgpl_sources()
    notes = build_notes(ver)
    check_public("ビルド結果 dist/NonLinearMapper", mode="dir", dirs=[DIST])
    OUT.mkdir(parents=True, exist_ok=True)
    for p in [*OUT.glob("*.zip"), OUT / "update.json"]:   # 前回の分だけ消す（同じフォルダに置いたリリースノートは残す）
        p.unlink(missing_ok=True)
    zpath = make_zip(ver)
    data = zpath.read_bytes()
    manifest = {"name": "NonLinearMapper", "format": app_update.FORMAT, "version": ver,
                "zip": {"name": zpath.name, "sha256": hashlib.sha256(data).hexdigest(), "size": len(data)},
                "notes": notes}
    upath = OUT / "update.json"
    upath.write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    # アプリと同じ検査に通す
    m = app_update.check_manifest(upath.read_bytes())
    assert not m["manual"] and m["zip"]["size"] == len(data)
    with tempfile.TemporaryDirectory() as td:
        app_update.extract_release(str(zpath), str(Path(td) / "new"), ver)
    print(f"作成しました（{ver}）:")
    print(f"  {zpath.relative_to(ROOT)}  {len(data) / 1048576:.1f}MB  sha256={manifest['zip']['sha256']}")
    print(f"  {upath.relative_to(ROOT)}  更新内容 {len(notes)} 版分")
    bpath, srcs = make_lgpl_bundle(ver)
    print(f"  {bpath.relative_to(ROOT)}  LGPL の部品のソース {len(srcs)} ファイル {bpath.stat().st_size / 1048576:.1f}MB")
    made = [zpath, upath, bpath]
    check_public("作った物（zip・update.json・LGPL の zip）", cleanup=made, mode="dir", dirs=made)
    print("（公開の検査で見つからない物＝画像の中の字・他人の文章など は tools/README.md「公開の検査」。添付の前に人の目で見る）")
    print("公開のコミットとタグは tools/make_public.py で作る（GitHub で訳の PR をマージした後は、先に git fetch github と取り込み＝tools/README.md「訳の PR を取り込む手順」）")
    print("公開する時は、zip・update.json・LGPL の部品のソースの zip の3つをリリースに添付する:")
    files = " ".join(f"\"{p.relative_to(ROOT).as_posix()}\"" for p in [zpath, upath, bpath])
    print(f"  gh release create {ver} {files} --verify-tag --latest --notes-file <ノート>")


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):   # 公開の検査の一覧はファイルの中の字を含む（日本語を表せない出力先でも落ちない）
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    main()
