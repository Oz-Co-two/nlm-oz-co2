---
paths:
  - "native_paths.py"
  - "js/settings-mirror.js"
  - "tests/e2e_misc/test_native.py"
  - "tests/unit_py/test_serve_access.py"
  - "tests/unit_py/test_native_access.py"
  - "tests/unit_py/test_file_permission.py"
---
# exe版とサーバーの守りに触る時

直す前に `docs/開発メモ/exe版とサーバーの守り.md` を読む（まだ読んでいなければ今読む）。WebView2 と File System Access API の制約・開発用窓口・
ローカルサーバーのアクセス制御・セキュリティの約束事について、仕組み・経緯・はまりどころが書いてある。守る決まりの一覧は CLAUDE.md の「構成」。

- `tests/e2e_misc/test_native.py` → 見出し「WebView2 / File System Access API の重大な制約（はまりどころ）」
- `js/settings-mirror.js`・`tests/unit_py/test_serve_access.py` → 「開発用窓口とローカルサーバーのアクセス制御（2026-09-28）」
  （settings-mirror.js の設定の流し込みは `docs/開発メモ/メニューと表示言語.md` の「翻訳の互換（前の節「ビルド・実行」から）」）
- `native_paths.py`・`tests/unit_py/test_native_access.py`・`tests/unit_py/test_file_permission.py` → 「セキュリティの約束事（2026-09-28の点検で導入）」
- app.py の `Api`・`_NativeAccess`・`_auto_allow_file_rw`、serve.py の Host の確かめ・合言葉・`translate_path`、editor.html の CSP、`escHtml()` を直す時も同じメモを読む。
- 検証の道具（`tools/cdp.py`）の使い方は `tools/README.md` の「エディタを自動で動かして検証する（cdp.py / fixtures/）」

直した後: 守る決まりが増えたら CLAUDE.md に 1 行、経緯・数値・詳しい説明は開発メモに足す。
