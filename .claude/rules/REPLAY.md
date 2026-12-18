---
paths:
  - "replays.py"
  - "bsor.py"
  - "js/replay/**"
  - "css/replay.css"
  - "replay-viewer/**"
  - "tools/blreplay_fetch.py"
  - "tests/unit_py/test_replays.py"
  - "tests/unit_py/test_blreplay.py"
  - "tests/e2e_misc/test_replay*.py"
  - "tests/unit_js/test_replay_marks.py"
  - "tests/_lib/replay_*.py"
---
# REPLAY の窓に触る時

直す前に `docs/開発メモ/REPLAY.md` を読む（まだ読んでいなければ今読む）。利用者と決めた形・BL のリプレイアプリの写し・裏側・別のオリジンの viewer・
伝言・同期・点数を重ねる・テストについて、仕組み・経緯・はまりどころが書いてある。守る決まりの一覧は CLAUDE.md の「構成」。
見出しは1つ（「REPLAY の窓（BeatLeader のリプレイを見る・2026-11-22）」）なので、その中の項目を読む:

- `js/replay/replay-pane.js`・`css/replay.css` → 「利用者と決めた形」「伝言」「同期」の項目
- `js/replay/replay-marks.js`・`tests/*/test_replay_marks.py` → 「点数を重ねる」の項目
- `js/replay/replay-keep.js`・`replays.py`・`bsor.py` → 「裏側」（リプレイのフォルダ・「この曲」・書き出しの控え）・「viewer＝BL のリプレイアプリを別のオリジンで出す」・テンポパートの直し（「BL のリプレイアプリは、最初の BPM の変化が拍 0 に無いと…」）の項目
- `replay-viewer/**`・`tools/blreplay_fetch.py` → 「見せる物は」で始まる項目（BL のリプレイアプリの写し）・「A-Frame の点検の道具（inspector）は付けない」「伝言」「ホイールのズーム」「WebView2 で確かめたこと」の項目
- `tests/**/test_replay*.py`・`tests/unit_py/test_blreplay.py`・`tests/_lib/replay_*.py` → 「テスト」の項目

直した後: 守る決まりが増えたら CLAUDE.md に 1 行、経緯・数値・詳しい説明は開発メモに足す。
