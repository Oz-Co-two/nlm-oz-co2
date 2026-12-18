---
paths:
  - "media_library.py"
  - "map_hash.py"
  - "song_details.py"
  - "beatsaver_api.py"
  - "js/media/lib-*.js"
  - "js/media/media-panel.js"
  - "js/media/asset-view.js"
  - "js/media/cover-parse.js"
  - "css/media.css"
  - "tools/fixtures/media_lib/**"
  - "tools/fixtures/make_media_lib.py"
  - "asset/**"
  - "tests/e2e_nle/test_media_library*.py"
  - "tests/e2e_nle/test_media_assets.py"
  - "tests/e2e_nle/lib_helpers.py"
  - "tests/unit_py/test_media_library.py"
  - "tests/unit_py/test_map_hash.py"
  - "tests/unit_py/test_song_details.py"
  - "tests/unit_py/test_beatsaver_api.py"
---
# MEDIA ライブラリに触る時

直す前に `docs/開発メモ/MEDIAライブラリ.md` を読む（まだ読んでいなければ今読む）。フォルダの記録の約束・BeatSaver と全曲データの扱い・ハッシュ・
画面の配置・詳細表示の列の幅・NLM推定の★について、仕組み・経緯・はまりどころが書いてある。守る決まりの一覧は CLAUDE.md の「構成」。
見出し「MEDIA ライブラリ（記録・詳細表示・絞り込み・2026-10-12）」の中の項目を読む（アセットだけ別の見出し）:

- `media_library.py`・`map_hash.py`・`song_details.py`・`beatsaver_api.py` → 「構成」・フォルダの記録・BeatSaver と全曲データ・ハッシュ・NPS とダウンロード日・「NLM推定の★」の項目
- `js/media/lib-*.js`・`css/media.css` → 「画面の配置」・詳細表示の列の幅・v4 の曲の項目（v4 の読み方は `docs/開発メモ/曲データの読み込み.md`）
- `js/media/media-panel.js`・`js/media/cover-parse.js`（一覧の絵＝音源に埋め込まれた絵）→ 「構成」の項目（media-panel.js は委譲層・`methodNames` は CLAUDE.md の「全体構成」）
- `asset/**`・`js/media/asset-view.js`・`test_media_assets.py`・`tests/_lib/asset_helpers.py`・editor-app.js のアセット（`…Asset…`・`placeClipLine`）・serve.py の `/__asset/*` → 見出し「アセット（クリップを .nlmclip で残して使い回す・2026-12-17 に見直した）」
- テスト・`tools/fixtures/media_lib/**` → 「テスト」の項目。素材の作り直しと使い方は `tests/README.md`「テスト素材（tools/fixtures/）」・
  `tools/README.md`「エディタを自動で動かして検証する（cdp.py / fixtures/）」

直した後: 守る決まりが増えたら CLAUDE.md に 1 行、経緯・数値・詳しい説明は開発メモに足す。
