---
paths:
  - "js/input/**"
  - "css/opmode.css"
  - "tests/_lib/cm_helpers.py"
  - "tests/e2e_misc/test_op_mode.py"
  - "tests/e2e_edit/test_cm_*.py"
  - "tests/e2e_edit/test_key_mods.py"
  - "tests/e2e_nle/test_cm_lanes.py"
  - "tests/unit_js/test_op_mode.py"
  - "tests/unit_js/test_dir_keys.py"
  - "tests/unit_js/test_obj_flip.py"
  - "tests/unit_js/test_fly_cam.py"
---
# ChroMapper モード（操作のモード）に触る時

直す前に `docs/開発メモ/ChroMapperモード.md` を読む（まだ読んでいなければ今読む）。利用者と決めた事・設定の形・ファイルの分け方・キーの移し先・マウスとホイール・
飛ぶカメラ・起動の時に聞く画面・入れていない操作・exe で手で確かめる事が書いてある。守る決まりの一覧は CLAUDE.md の「ChroMapper モード」。

- 置く・動かす・消す中身は、`docs/開発メモ/NLEと編集.md`（ロック・単独編集・リンク・アークのつながり・上書き・ギズモ）の決まりも通す。
- キーを足す・早見表を直す時は `docs/開発メモ/メニューと表示言語.md`「ショートカットと早見表」も。

直した後: 守る決まりが増えたら CLAUDE.md に 1 行、経緯・数値・詳しい説明は開発メモに足す。
