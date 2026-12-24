---
paths:
  - "js/nle/**"
  - "js/three/view-slide.js"
  - "js/notes/notes-editor.js"
  - "js/notes/place-over.js"
  - "css/nle.css"
  - "tests/e2e_nle/test_clip_link*.py"
  - "tests/e2e_nle/test_diff_copy_kinds.py"
  - "tests/e2e_nle/test_edit_only.py"
  - "tests/e2e_nle/test_lane*.py"
  - "tests/e2e_nle/test_clip_edit.py"
  - "tests/e2e_nle/test_split_merge.py"
  - "tests/e2e_nle/test_nle_details.py"
  - "tests/e2e_nle/test_timeline.py"
  - "tests/e2e_nle/test_wheel_step.py"
  - "tests/unit_js/test_timeline_scale.py"
  - "tests/unit_js/test_view_slide.py"
  - "tests/e2e_edit/test_view_slide.py"
  - "tests/e2e_nle/nle_helpers.py"
  - "tests/e2e_edit/test_arc_chain.py"
  - "tests/e2e_edit/test_place_over.py"
  - "tests/e2e_edit/test_floor.py"
  - "tests/e2e_edit/test_zoom.py"
  - "tests/e2e_nle/test_place_over_lanes.py"
  - "tests/unit_js/test_place_over.py"
---
# NLEと編集に触る時

直す前に `docs/開発メモ/NLEと編集.md` を読む（まだ読んでいなければ今読む）。アークと端のノーツのつながり・単独編集・NLE のレーンの数と高さ・
レーンの縦のスクロールバー・リンクしたクリップと難易度間コピーについて、仕組み・経緯・はまりどころが書いてある。守る決まりの一覧は CLAUDE.md の「構成」。

- `js/nle/clip-link.js`・`test_clip_link*.py`・`test_diff_copy_kinds.py`・`test_split_merge.py` → 見出し「リンクしたクリップ（2026-10-19）」
- `js/nle/timeline-scale.js`・`test_timeline.py`・`test_timeline_scale.py` → 「タイムラインの目盛り（数字と縦の線の間引き・2026-12-17）」
- `test_wheel_step.py`・editor-app.js の `tlWheel`・`tlScrub`・`wheel2d` → 「NLE の上のホイールの量（2026-12-21）」
- `js/three/view-slide.js`・`test_view_slide.py`・editor-app.js の `stepTo`・`worldBeat`・`slide…` → 「スクロールの滑り（2026-12-21）」
- editor-app.js の再生位置を動かす所（`headJump`・`headGrab`・`seekEase`・`tlSettle`）→ 「再生位置の動かし方（再生中も続ける・つかむ・2026-12-17）」
- `test_edit_only.py` → 「単独編集（英語 Edit only・2026-10-19）」
- `js/nle/nle-panel.js`・`css/nle.css`・`test_lane*.py`・`nle_helpers.py` → 「NLE のレーンの数（既定・新規作成・開く時・2026-10-20）」と「レーンの縦のスクロールバー（左右・2026-10-20）」
- `test_clip_edit.py`・`test_nle_details.py` → 「NLE のレーンの数（既定・新規作成・開く時・2026-10-20）」（空きが無い時の貼り付け・上限）と「リンクしたクリップ（2026-10-19）」（クリップのコピーと貼り付け）
- `tests/e2e_edit/test_arc_chain.py` → 「アークと端のノーツのつながり（2026-10-06）」
- `js/notes/place-over.js`（上書きか選択かの決まり）→ 「同じ拍の同じマスの上書き（2026-12-17）」
- `js/notes/notes-editor.js`（物を置く・作るの委譲層）→ 「アークと端のノーツのつながり（2026-10-06）」・「単独編集（英語 Edit only・2026-10-19）」・「リンクしたクリップ（2026-10-19）」（置く経路の決まり。`methodNames` は CLAUDE.md の「全体構成」）
- editor-app.js の単独編集（`editOnly…`）・レーン（`lane…`）・リンク（`link…`）・アークの連動（`arcLinkPlan` ほか）を直す時 → それぞれ上の見出し

直した後: 守る決まりが増えたら CLAUDE.md に 1 行、経緯・数値・詳しい説明は開発メモに足す。
