# SPDX-License-Identifier: MIT
# 音を分ける部品（PyTorch＋Demucs）を入れる道具 sep_install.py と、分ける台本 separate.py の置き場（どちらも MIT・ファイルの頭に本文）。
# PyTorch（NVIDIA・Intel の部品を含む）を読み込むのは、このフォルダの台本を動かす別のプロセス（パック専用の Python）だけ。
# NLM の本体（GPLv3）は sep_install.py を読み込んで入れる仕事をし（sep_install.py は torch を読み込まない）、separate.py は別のプロセスで動かす
# （song_analysis/sep_pack.py・THIRD_PARTY_NOTICES.txt の第4部・docs/開発メモ/打点.md「分ける部品の入れ口」）。
# このフォルダのファイルは NLM の本体のコードを読み込まない＝本体のコードを足さないこと。
