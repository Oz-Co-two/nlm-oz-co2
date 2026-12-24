# テスト

機能を足したり直したりした後に、**基本の機能が壊れていないか**を自動で確かめるためのもの。
追加ライブラリは不要（Python 3.14 の標準ライブラリ＋手元の Microsoft Edge をヘッドレスで使う）。
ただし曲の解析のテスト（`unit_py/test_serve_analysis.py`）は、exe に同梱する librosa・scipy・scikit-learn が `.venv-build` に要る（docs/開発メモ/ビルドと配布.md「ビルド・実行」）。

```
.venv-build/Scripts/python.exe tools/run_tests.py              全部（グループごとに並列）
.venv-build/Scripts/python.exe tools/run_tests.py e2e unit_js  グループを指定
.venv-build/Scripts/python.exe tools/run_tests.py -k export    名前の一部で絞り込み
.venv-build/Scripts/python.exe tools/run_tests.py e2e_nle/test_clip_link*.py e2e/test_export.py::test_export_rich
                                                               ファイル・1つのテストを指定（グループと混ぜてよい）
.venv-build/Scripts/python.exe tools/run_tests.py --changed    変えたファイルから回すテストを選んで回す（下の「回すテストの選び方」）
.venv-build/Scripts/python.exe tools/run_tests.py --changed --dry-run   選んだテストと理由を見せるだけ
```

画面には要約だけを出す。失敗の詳細は `test-out/last.txt`、全部の結果は `test-out/summary.json`。
この2つは毎回上書きされるので、**失敗・エラーがあった回は `test-out/history/<日時>/` にも残す**（`last.txt`・`summary.json`・
実行したコマンド `command.txt`、画面テストの準備・撮影で例外が出た時は `visual_errors/`。新しい順に30回分）。
まれにしか起きない失敗は、ここから原因を追う（下の「たまに出るエラーの記録」）。

`--coverage` を付けると、JSのうちテスト中に実際に動いたコードの割合も測る（外部ライブラリは除く）。
ファイルごとの割合と「一度も動いていない大きい関数」の一覧が `test-out/coverage/report.txt` に出る＝次にテストを足す所の目安。
「動いた」は「確かめた」とは限らない（画面を撮るために開いただけの処理も数える）ので、実際に確かめている範囲はこれより狭い。
終了コードは 0=失敗なし（要確認はあってもよい）/ 1=失敗あり。

## グループ

| フォルダ | 中身 | ブラウザ |
|---|---|---|
| `unit_py/` | Python側（serve.py のアクセス制御・ファイル読み書きの許可範囲・自動更新・曲の解析の API・訳の PR の確かめ・公開のコミットの道具 等。git を使う物は一時のリポジトリで） | 使わない |
| `unit_js/` | JSの計算部分（譜面チェック・自動ライティング・カバー補正 等）をページ内で直接呼ぶ | 使う |
| `e2e/` | エディタを実際に操作して結果を数値で確かめる（配置・Undo・保存→開き直し・書き出しの照合・曲データの読込 等） | 使う |
| `e2e_project/` | 保存・開く・新規・未保存時の3択・プロジェクトの控え（自動・「バックアップから開く…」・落ちた後の問い合わせ）・置き場所の注意、難易度の転送/受信/全消去 | 使う |
| `e2e_edit/` | 3Dビューの編集（選択・コピー/貼り付け・回転・壁・アーク/チェーン・つまみ）とライティングの編集 | 使う |
| `e2e_nle/` | NLEのクリップ操作（分割・結合・移動・長さ・レーン・L/S/M・マーカー・Music）、MEDIAとアセットクリップ | 使う |
| `e2e_info/` | 自動ライティング・カバー補正の適用、INFOのノード操作（追加・削除・複製・配線・書き出しノード・試聴） | 使う |
| `e2e_misc/` | BPMの自動判定、exe版だけの処理（pywebview を偽物にして通す）、環境設定、難易度を測る・譜面チェックの AutoModder のタブ（応答は偽物） | 使う |
| `visual/` | 画面の崩れ検出（画像なし）と、基準画像とのピクセル比較 | 使う |
| `rules/` | 決まりの確かめ（CLAUDE.md の「〜を足したら〜も足す」のうち機械で数えられる物と、2つの表が今のソースと合っているか。下の「対応表」） | 使わない |

`t.fresh()` は localStorage を消し、一時のデータフォルダの `config/settings.json`（環境設定のミラー）を初期値に書き直してから開き直す＝
テストごとに環境設定は初期値から始まる。設定が残ることを確かめる時は `ed.reload(clear_storage=False)` を直接使う。
ここでの初期値は `config/settings.default.json` に `cdp.Editor.TEST_SETTINGS` を重ねた物（`bsnm_anaAsk='0'`＝曲を読み込んでも
「曲を解析しますか？」を出さない。多くのテストが曲を読み込むため）。その画面を確かめるテストは localStorage の `bsnm_anaAsk` を消して出す
（`tests/e2e_nle/test_analysis_ask.py`）。同じく `bsnm_anaGuide='0'`＝解析が終わっても「次にやること」の案内を出さない（確かめるテストは
`bsnm_anaGuide` を消す・`analysis_helpers.guide_on`・`tests/e2e_nle/test_analysis_guide.py`）。`bsnm_autoFlip='0'`＝「置いたら向きを反転」をオフ
（2026-12-13 から既定はオン。ノーツを置いて向きを確かめるテストが前の動きのまま。既定を確かめるのは `tests/e2e_edit/test_auto_flip.py`）。`bsnm_onsetAna='0'`＝「打点も解析する」を自分で選んだオフ
（キーが無い既定は「曲をパートに分ける部品が使えればオン」＝部品の状態を偽物にしても打点の仕事が混ざらない。既定を確かめるテストはキーを消す・`tests/e2e_nle/test_onset_flow.py`）。
`bsnm_opMode='nlm'`＝起動の時の「どちらで操作しますか」を出さない（操作は NLM オリジナルモード。ChroMapper モードで動かす時は `_lib/cm_helpers.py` の `open_cm`・`set_mode`。
全部の設定を消す・「初期設定に戻す」テストは、開き直すとこの画面が出る＝Esc で閉じてから続ける）。
`bsnm_slide='0'`＝「スクロールを滑らかに動かす」をオフ（2026-12-21 から既定はオン。ホイール・←→ の直後の 3D の位置を測るテストが、動いている途中の絵を読まないように。確かめるテストは
`e2e_helpers` の `slide_on` で入れ、`stop_clock`・`go_clock` でページの時計を止めて途中の絵を見る・`tests/e2e_edit/test_view_slide.py`）。
画面の言語: 初期値の `bsnm_lang` は無い＝「自動」（Windows の表示言語）だが、テストのサーバーは自動を日本語に固定する（`tools/cdp.py`・`unit_py` が
`NLM_OS_LANG=ja`・確かめ用の `NLM_LANG` は外す＝PC の言語で答えが変わらない）。英語を確かめる時は今までどおり `bsnm_lang='en'`
（`english_ui_helpers.start_english`）。言語パックのテストは `e2e_misc/test_langpack.py`・`unit_py/test_langpack.py`（docs/開発メモ/メニューと表示言語.md「言語パック」）。

全部で約1分半（同時に10プロセス）。速くするために次の3つをしている（2026-10-11。以前は約8分でCPUが張り付いていた。普段の作業で全部を回さない決まりは 2026-10-04 の取り決め＝当時は約6〜7分・CLAUDE.md「テスト」）:

- **GPUで描画**（`tools/cdp.py` の `_gl_args`）: テストのEdgeは画面を出さずにGPUで描く。以前はソフトウェア描画を指定していて、
  エディタが毎フレーム描き直すため Edge 1つで何もしていない時でも約14コア分のCPUを使っていた。GPUが無いPCでは自動でソフトウェア描画になる。
  GPUのせいか切り分けたい時は、環境変数 `NLM_TEST_SOFTWARE_GL=1` で従来のソフトウェア描画に固定できる（画面の比較は基準画像と描画の方式が違うので「要確認」が出る）。
- **描画を毎秒30回まで**（`tests/_lib/nlmtest.py` の `TEST_FPS`・`tools/cdp.py` の `_fps_cap_js`）: GPUではモニターのリフレッシュレート（このPCでは144回）で
  描き直し、Edge 1つで約1.5コア分を使っていた（30回で約0.35コア分）。上限のせいか切り分けたい時は `NLM_TEST_FPS=0`（上限なし）。
  - 入力の部品（`click`・`drag`・`wheel`・`key`）は、押す前に1回の描画を待つ（`Editor._frame`）。エディタはマウスの下の物・置いたノーツの3Dの形・
    NLEの◆の位置などを描画のたびに作り直すので、描画の間隔より速く次の操作をすると古い状態に当たる。直接 `Input.dispatch…` を送る部品を足す時も同じ。
  - アプリは描画の回数が少ないと重いと判断して自動で解像度を下げ、その時にキャンバスを測り直す＝次の描画まで透明になる（開いた直後の約1秒）。
    キャンバスの画素を読むテストは、不透明になるのを待って同じ呼び出しで読む（`e2e_nle/test_nle_details.py` の `_pixel`）。
- **大きいグループを分けて同時に流す**（`tools/run_tests.py` の `plan`）: 前回の各テストの所要時間（`test-out/test_secs.json`）から、ファイル単位
  （長いファイルはテスト単位）で同じくらいの長さに分け、長いものから先に始める。まとめ役（`test_zz_`）のあるファイル（visual）は分けない。
  `-k` で絞った時と `--no-split` の時は分けない（テスト同士の影響を疑う時の切り分けにも使う）。
  分けると1つのファイル・1つのテストだけのプロセスもできるので、**テストは同じグループの他のファイル・前のテストに頼らずに動くこと**
  （別のグループの部品を使う時は、読み込み先を足す部品を先に import する。例: `e2e_misc/test_music_egg.py`）。

`-j` を増やしすぎると、Edge がCPUを取り合って1件ずつのテストが遅くなり、全体も縮まない（描画を抑えないまま12にするとCPUが張り付いて約2分）。
これより短くしたくなった時は、下の「さらに短くしたい時の候補」を見る。
普段は直した所に関係するグループ・テストだけを回す（例: `run_tests.py e2e_nle`、`-k` で絞り込み）。全部はリリースの直前に1回。
操作テストのグループ内の部品は `tests/<グループ>/*_helpers.py`、グループをまたぐ共通部品は `tests/_lib/e2e_helpers.py`。

各プロセス（グループ、または分けた一部）は別のEdgeで同時に動く。プロセスの中ではEdgeを1つ使い回し、テストごとに
`t.fresh()` でページを開き直して初期状態に戻す。

## 結果の種類

- **OK / 失敗 / エラー**: 失敗＝確認が外れた、エラー＝テスト自体が例外で止まった。
- **要確認**: 失敗ではないが人の目が要るもの（画面に変化があった等）。下の「画面の比較」参照。
- **飛ばし**: `t.skip()`。既知の不具合で、直すまで止めているものは理由に「既知の不具合: …」と書いてある。

## 回すテストの選び方（--changed・tests/select_map.json）

普段は直した所と周辺のテストだけを回す（全部はリリースの直前に1回）。どれを回すかは `--changed` で選ぶ:
まだコミットしていない変更（ブランチ・worktree の作業は `--changed master`＝master から分かれた所から）を、`tests/select_map.json` の表で回すテストに直す。
画面に「変えたファイル」「回すテストと選んだ理由」「表に無いファイル・関数」が出る。`--dry-run` は回さずに見せるだけ。

- `tests/<グループ>/test_*.py` を変えた → そのファイル。tests/ の部品（`*_helpers.py`・`_lib/*.py` 等）→ それを import しているテスト（部品の部品もたどる）。どちらも表に書かなくてよい。
- それ以外のファイル → 表の `files` の `paths`（`**` と `*` が使える）に当たる決まりの `run` を全部。
- 本体の `js/runtime/editor-app.js` は1万行を超えるので、変えた行を含む関数の名前を表の `functions` の `match`（正規表現）と比べて選ぶ。
  どれにも当たらない関数は「表に無い関数」として名前が出る＝担当が中身を読んで回すテストを足す（ファイルや `-k` を run_tests.py に直接渡す）。
  よく変える関数の塊は表に足す。関数の見分けは字下げで見る近似（`tools/test_select.py` の `enclosing_names`）で、どの関数の中でもない所は `(top)`。
- `rules` はいつも回る（ブラウザを使わない・数秒）。
- `run` の書き方: `"e2e_nle"`（グループ全部）・`"e2e_nle/test_clip_link*.py"`（ファイル）・`"e2e/test_export.py::test_export_rich"`（1つ）・
  `"visual -k analysis_ link_"`（名前・題名に語のどれかを含むテスト。画面テストは画面の名前で選べる）・`"*"`（全部）。
- 表は**全部のファイルを覆う**（新しいファイルを足すと `rules` が落ちる＝足した時に「変えたら何を回すか」を決める）。テストの無い文書・道具は `run` を空にして `note` に理由。
- 選ぶのは目安: 表は中身を読んで決めた対応で、コードの依存を解析した物ではない。共通の部品（`js/core/state.js`・`tools/cdp.py` 等。表の note に書いてある）を大きく変えた時は全部を回す。

## 対応表（tests/coverage_map.json・rules）

CLAUDE.md の「〜を足したら〜も足す」のうち機械で数えられる物を、`rules`（`tests/rules/test_rules.py`）が毎回確かめる。対象はソースから拾う（`tests/rules/rules_scan.py`）:

| 確かめ | 拾う物 | 合っていること |
|---|---|---|
| ショートカット | `ACTIONS` の id | キーの処理（`hit(e,'id')`）・早見表の `{id}` かメニューの `data-key`・`lang/*.json` の `act.<id>` |
| ダイアログ・パネル | id が `…Dlg`・`…Panel`・`…Dialog` の要素を作る所（キーは「ファイル::関数::id[data-dlg 等]」）・editor.html の `…Panel`・`…Bg` | 表に、画面テストの一覧（`screens.py` の名前）と英語の点検（`scan(ed, "…")` の名前。文字で書く＝変数で渡すと拾えない）がある |
| serve.py の API | `act == '…'`（窓口の頭＋act）と `self.path == '…'` | テストに名前が書いてあるか、表の `tests` に確かめるテストがある |
| exe の同梱 | app.py から import でたどれるリポジトリの .py | `nlm.spec` の datas と hiddenimports の両方にある |
| メニューバー | editor.html の `data-act` | `runMenuAct` と1対1 |
| 訳のキー | JS の `t('…')`・`tf('…')`・HTML の `data-i18n*`（文字で書いたキー） | `ja.json` と `en.json` の両方にある |
| 同梱の訳 | `lang/ja.json`・`lang/en.json`・英語を確かめた時の日本語の控え `lang/checked/en.json` | `tools/i18n/langcheck.py` の落とす物が無い（アプリが 1 つも捨てない・2つのキーがそろう・穴・英語の見直し・公開した版の表。直し方は docs/開発メモ/メニューと表示言語.md「訳の確かめの道具」） |
| 委譲の一覧 | `editor-runtime.js`・`save-system.js` の `methodNames` | 本体の `rt` にある |
| 選び方の表 | git の全部のファイル | `select_map.json` のどれかの決まりに当たる・決まりが今のファイル・テスト・関数を指している |
| 公開の検査 | 作業中のファイル（管理している物と、まだ足していない .gitignore に無い物） | PC の中の場所・ユーザー名・サーバーの場所・鍵など止める当たりが無い（`tools/public_check.py --worktree` と同じ・直し方は tools/README.md「公開の検査」。git が使えない置き場では「飛ばし」） |

- 表に書いた物が無くなった（関数の名前・id を変えた、API を消した）時も落ちる＝表が古くならない。
- 理由があって確かめない物は、表の行に `todo`（後回し＝テストを足すとよい）・`manual`（自動では確かめられない＝手で確かめる）・`noNeed`（要らない）で理由を書く。
  `todo`・`manual` は結果の補足（`test-out/last.txt` の ※）に名前付きで出る＝残りの不足がいつも見える。作った時（2026-10-30）に足りなかった10件は同じ日に埋めた
  （残りは `manual` の `/__update/apply`＝新しい版の exe を起動して自分は終わる所。exe の更新はリリースのたびに手で確かめる）。
- **限界**: 見るのは「載っているか」だけで、載っているテストが本当にその事を確かめているかは見ない（表を書く時に中身を読んで決める）。
  拾い方は今の書き方の決まり（正規表現）なので、決まりと違う書き方のダイアログ等は拾えない（拾えた数が少なすぎると落ちる＝書き方を変えて黙って通ることは無い）。
  書き方の決まりを変えたら `rules_scan.py` を直す。

## 書き出しの正解ファイル（tests/golden/）

決まったテスト素材を書き出した Info.dat・各難易度.dat を、`tests/golden/` の正解と一字一句比べる。
書き出しの中身を**意図して**変えた時は、差分が意図どおりかを確かめてから正解を更新する:

```
.venv-build/Scripts/python.exe tools/run_tests.py e2e --update-golden
git diff tests/golden/      ← 変わった所が意図どおりか必ず見る
```

正解ファイルは git に入れる（小さい文字ファイル）。

## 画面の比較（visual/）

- 崩れ検出: 表示中のボタン等の位置を調べ、重なり・はみ出し・文字の切れを見つける。画像を使わない。
  見つかったら**失敗**。意図的な重なりは `tests/visual/layout_allow.json` に理由付きで入れる。
- 画像比較: 決まった画面を撮り、基準画像（`tests/visual/baseline/`・git管理外＝PCごと）と比べる。
  変化した画面だけを `test-out/visual/review.png`（1枚のまとめ）と `test-out/visual/report.html`
  （前後を並べて見るページ）にまとめ、**要確認**にする。意図どおりなら基準を更新する:

```
.venv-build/Scripts/python.exe tools/run_tests.py visual --accept
```

基準画像が無いPC（初回）では、今の画面を基準として作るだけで比較はしない。
Edgeの更新で文字の描画が変わると全画面に差が出ることがある。その時は内容を確かめて一度 `--accept` する。
GPUのドライバの更新・描画の方式（GPU／ソフトウェア）の切り替えでも、アイコンや曲線の縁のにじみが数ピクセル変わって多くの画面に差が出る
（2026-10-11にソフトウェア描画からGPU描画へ変えた時は16画面・各80〜480画素。見た目は同じ）。同じ方式なら毎回同じ絵になる。

- 撮る画面の一覧は `tests/visual/screens.py`（足し方は冒頭の説明）。画面ごとに「崩れ」と「見た目」の2件のテストになる。
  新しい画面・ダイアログを足したら、ここに `Screen(...)` を1つ足して `-k <題名>` で一度回し、
  `test-out/visual/current/<名前>.png` を見て目的の画面が写っているか確かめる。
- 崩れの仕分け: 意図的なもの＝`layout_allow.json`（無視）、直すまで保留＝`layout_known.json`（「飛ばし」になる）。
  どちらにも理由（note）を書く。
- 判定の許容値（`tests/visual/vislib.py` の冒頭）: R・G・B のどれかの差が 32/255 を超えた画素を「変化」とし、
  25画素以上で「画面が変化した」とみなす。3Dビュー等の揺れる所は隠すか比較から除く（`screens.py` の hide / mask）。
- 撮影中は隠している3Dビューの描画を止め、画像の比較・合成は別のタブで行う（エディタのページは重いため）。
- 準備の手順や撮影の途中で例外が出たら、`test-out/visual/errors/<名前>.txt` にその時の状況を残す（どの手順で止まったか・
  例外の全文・ページ内のエラー・通信の失敗・ページの入れ替わりやクラッシュ・ページの状態）。`<名前>.png` はその時の画面。
  手順の名前が記録に出るので、`screens.py` に手順を足す時は部品（click/js/until 等）を使うか、名前付きの関数にする。

## テスト素材（tools/fixtures/）

- `basic`: ノーツ8個だけの小さい素材。
- `rich`: 2難易度（Hard・Expert）・赤青ノーツ（ドット含む）・ボム・壁・アーク・チェーン・ライト・BPM変化・曲情報を含む。
  `tools/fixtures/rich_map/`（Beat Saber の譜面フォルダ）をアプリの「曲データを読み込む」で読ませ、アプリ自身に保存させたもの。
  音源は basic.wav を使い回す。作り直しは `tools/fixtures/make_fixtures.py`。
- `media_lib/`: MEDIA の「記録したライブラリ」用の小さなライブラリ（v2・v3 の譜面・v4・キーの無いフォルダ・Noodle が必要な難易度・
  別のモード・カバー・短い WAV・譜面フォルダの外の音楽と画像）。作り直しは `tools/fixtures/make_media_lib.py`（中身の説明もそこ）。
  記録は JS から増やせないので、テストはデータフォルダの `config/library.json` に書いて `loadNativeLibs` を呼ぶ（`_lib/e2e_helpers.py` の `media_lib_load`）。
  `t.fresh()` は `config/library.json` も消す。**`import serve` はエディタ（`t.ed`）を用意した後に**（前に読むと、テストのサーバーが使っていない
  古い serve＝データフォルダが手元のリポジトリの物を触ってしまう。`tools/cdp.py` は起動時に serve を読み直す）。
  - テストのサーバーは**ネットへ出ない**（`tools/cdp.py`・`unit_py` が `NLM_NO_NET=1` を設定＝serve.py の全曲データ・BeatSaver の取得は通信の失敗になる）。
    画面は記録したライブラリを読むと全曲データの取得を頼むので、これが無いとテストのたびに jsDelivr から約10MB を取りに行ってしまう。
    「取得できた」「BeatSaver で見つかった」「混んでいる」「★の計算の結果」等は、ページ内で `/__lib/details`・`beatsaver`・`rate`・`playdata` の応答を
    差し替えて作る（`_lib/e2e_helpers.py` の `media_lib_mock`。要求は `media_lib_calls` で読める。`media_lib_load(details=SAMPLE_DETAILS)` で全曲データは取得済み）。
    起動時に取得を頼む回数のように、画面→serve.py の通り道ごと確かめたい時は `serve.SONG_DETAILS` を差し替える（`e2e_nle/test_media_library_net.py`）。

## テストの書き方

`tests/<グループ>/test_*.py` に `def test_名前(t):` を書く。docstring の1行目が結果の一覧に出る名前。
使える道具は `tests/_lib/nlmtest.py` の冒頭に書いてある。

```python
def test_place_undo(t):
    '''ノーツを置いてUndoすると消える'''
    ed = t.fresh('basic')                       # 開き直してテスト素材を読む
    ...
    t.eq(ed.js("window._dbgApp.state().counts.notes"), 8, 'ノーツ数')
    t.no_errors()                               # ページ内で例外が出ていない
```

- 状態は開発用窓口 `window._dbgApp`（読み取り専用）と `window._dbg.rt`（ランタイム全体）から読む。
  足りなければ `_dbgApp` に**値の複製を返すだけ**の窓口を足す（書き換え機能は持たせない）。
- 期待値は仕様・コードの意図から決める。今の出力をそのまま写して期待値にしない。
- 新しいファイル・ダイアログ・API 等を足して `rules` が落ちたら、メッセージの「直し方」のとおりにテストと表（`select_map.json`・`coverage_map.json`）を足す。
- テスト素材は `tools/fixtures/`（作り直しは `tools/fixtures/make_fixtures.py`）。
- 固定の秒数で待つより、状態が変わるのを待つ方が速くて安定する。
- 止めて確かめる・鍵を持つ子のプロセスは `getattr(sys, '_base_executable', None) or sys.executable` で起こす（`sys.executable` のままにしない）。venv の python.exe は
  本物の Python を子として起こす中継ぎ＝PID が実際に動く物と違い、止めても孫が残って鍵・一時フォルダを持ち続け得る（例 `unit_py/test_sep_pack.py` の `_real_python`）。
- `<input>` の中の幅を測る時は `clientWidth` を使わず、`offsetWidth` から枠と余白を引く。Edge 157（2026-11-13 に更新）から `<input>` の `clientWidth` は
  余白を除いた幅を返す（div は今までどおり余白を含む）。以前の「`clientWidth` − 余白」は二重に引いて、MEDIA の検索欄の案内が「見えない」と誤って落ちた（2026-11-15 に直した）。

## さらに短くしたい時の候補（2026-10-11時点・未着手）

全部で約1分25秒（同時10）になった所で、いったん止めた（利用者の判断。全テストはリリース前に1回だけなので十分）。
その時に調べた「まだ縮められる所」と「縮まない理由」の記録。

**今の状態**（同時10・全389件）
- CPUは平均68%・最大98%。各プロセスの所要時間は `run_tests.py` の要約の各行、テストごとの時間は `test-out/test_secs.json`。
- 1件あたりの固定費: ページの開き直し約0.9秒（ほぼ全テストが `t.fresh()` で開き直す）・Edgeの起動約2〜3秒（プロセスごと）。
- 分けられない一番長い所が **visual（約65秒）**、次が e2e_misc の **英語表示の総点検（1件で30〜40秒）**。
- CPUの量から逆算した下限は50秒台。現実的に縮められるのは **65〜70秒くらいまで**（あと15〜20秒）。分けるほど Edge の起動が増え、CPUのピークも上がる。

**候補1: visual を場面単位に分ける**（一番効く。中くらいの手間）
- 画面は「場面」（`screens.py` の `SCENES`）ごとにまとまり、同じ場面の画面は準備を共有して順に撮る。場面同士は独立している
  （どの場面も `t.fresh()` で開き直して設定を消すところから始まる）ので、場面単位なら分けられる。
- 今分けられないのは、1つのプロセスに頼っている所が3つあるため。直す所:
  1. `vislib.Runner.__init__` が起動時に出力フォルダ（current/before/diff/layout/_tmp/errors と review.png・report.html）を消す
     → 複数のプロセスだと互いの出力を消す。片付けは `run_tests.py` が最初に1回だけ行う。
  2. 各画面の比較結果を `Runner.results` / `changed`（メモリ）に持ち、まとめ役（`test_zz_summary`）がそれでまとめ画像とレポートを作る
     → 各プロセスは結果をファイル（例 `test-out/visual/results_<番号>.json`）に書き、まとめは全部のプロセスが終わった後に
     小さなプロセスを1つ追加で動かして全部の結果ファイルから作る（まとめ画像の合成にも Edge の補助タブを使うのでプロセスが要る）。
  3. 分け方を決める `run_tests.py` の `plan` は、ファイルに書いてある `test_` の関数を数える作りで、読み込んだ時にテストを作る visual の中身が見えない
     → 画面テストは場面ごとに分けるという決まりを `plan` に足す（場面と画面の対応は `screens.py` から取れる）。
- 見込み: 2〜3つに分けて各25〜35秒。全体は visual の次に長い所（下の候補2・CPUの量）で決まる。

**候補2: 英語表示の総点検（`e2e_misc/test_english_ui.py::test_english_ui_no_japanese`）を分ける**
- 1件のテストの中で `english_ui_helpers.tour()` が全部の画面を回るので、テスト単位では分けられない。
  `tour()` を画面のまとまりごと（メニュー・環境設定・パネル類など）に区切って、別々のテストにすれば分けられる。
  各テストは英語で起動し直すところから始めるので、起動の分（数秒×まとまりの数）は増える。

**候補3: 1件あたりの固定費を減らす**（効くが、テスト同士の独立が崩れる危険がある）
- 開き直し約0.9秒×約390件。状態を変えない確認（読むだけのテスト）同士で開き直しを共有すれば減るが、
  前のテストの状態が漏れて「単独だと通る／分けると落ちる」種類の失敗を作りやすい（今回それで1件はまった）。やるなら対象を絞る。

**試して採用しなかったこと**（同じことを繰り返さないため）
- 描画の上限なしで同時の数を増やす: 同時12でCPUが100%に張り付き約2分（遅くなった）。
- 描画の上限を60回にする: 上限を付けると、読み込みで一瞬止まった時にアプリが重いと判断して解像度を下げるのは30回と同じ
  （キャンバスが一瞬透明になる）。CPUの節約が小さいだけで得が無い。
- さらに描画を減らす（20回以下）: 入力の部品が押す前に1回の描画を待つ（`Editor._frame`）ので、操作ごとの待ちが長くなる。未測定。

**測り方**
- 全体の時間とCPU: `run_tests.py -j <数>` を流しながら、PowerShell の `Get-Counter '\Processor(_Total)\% Processor Time' -SampleInterval 2` で
  PC全体のCPU使用率を取る（同時の数・描画の上限を変えて比べた）。
- Edge の待機中のCPU: `cdp.Editor(ready=True, max_fps=…)` で Edge を何個か開いて素材を読み、何もしない間のPC全体のCPU使用率を見る
  （1つだけだと差がばらつきに埋もれる。8つで比べると、上限なし約50%・30回約12%とはっきり出た）。

## たまに出るエラーの記録

まれにしか起きず、その場で原因が分からなかった失敗・エラーと、調べた結果を残す。同じものがまた出たら、
`test-out/history/<日時>/` の記録と見比べて、下の「残っている候補」を絞り込み、結果をここに書き足す。
切り分けの実験は `tools/test_diag.py`（`reload` / `files` / `burst`）でやり直せる。

**2026-12-17 にまとめて調べて直した**（いくつかの枝を 1 本にまとめた時。CPU を別の処理で埋めて同じテストをくり返すと、ほとんどが数分で再現する。直しの中身は下の各節）:

| 形 | 原因 | 直した所 |
|---|---|---|
| 起動の時間切れ・`ERR_CONNECTION_REFUSED` | serve.py の受付待ちの列が 5 本（本体の問題） | `serve.py`（128 本） |
| `ERR_NO_BUFFER_SPACE`・`Failed to fetch` | 1 要求ごとの接続が溜まり、Windows の番号（16384 個）を使い切る | `tools/cdp.py`（テストの間だけ GET の接続をつなぎっぱなし・読めなかった JS は 1 回だけ開き直す） |
| 押したのに何も起きない（「一覧へ」「案内が閉じる」「見えていません」など） | 画面を切り替えた直後に測った位置を押していた（次の描画・画像の読み込みで部品が動く） | `cdp.Editor.still`（続けて 2 回の描画で同じ位置になってから押す） |
| 受けた順・受けた時刻で比べていた物 | 答え・伝言が入れ替わる、まとまって届く | 頼んだ順・送った時刻で比べる |
| 言語を続けて切り替えると前の言語に戻る | 答えの順番の確かめが無い（本体の問題） | `loadLang` |

**テストに要素を押す部品を足す時は `ed.still(要素を返す JS の式)` で位置を測る**（`getBoundingClientRect` を 1 回読んだだけの位置を押さない）。
起動の JS を読めずに開き直した時は、結果の補足（`test-out/last.txt` の ※）に「起動の JS を読み込めず、開き直した」と出る＝混んでいた印で、失敗ではない。

### e2e_nle「50%: 曲の秒・赤い線は、実時間の半分の速さで進む…」で「約 3 秒先まで作ってある」が 1.09 秒（2026-12-21・1 回）

- 起きた所: `--changed`（745 件を同時に）と、別の台本の撮影が重なっていた時に 1 回。`test_play_speed.py::test_half_speed_clock` は、再生して 1.6 秒待った時に先の分が 2.5 秒より多くできているかを見る。
- 遅い曲の先の分は 1 フレームに決まった重さまでしか作らないので、PC が混んでフレームが少ないと、たまるのが遅い（音は途切れていない＝同じテストの「途切れない」は通っていた）。
- 1 本だけ・同じファイルの 14 本で流し直すと通った。くり返すようなら、決まった秒数でなく「先の分が 2.5 秒を超えるまで待つ」に直す。

### e2e_nle「部品を入れる画面が閉じる」の待ちが 15 秒で終わらない（2026-12-21・1 回・原因は調べていない）

- `test_sep_install.py::test_sep_installed_update_change_remove`。テストを 3 組（合わせて 20 ほど）同時に流して PC がとても混んでいた回（547 件・`test-out/history/20261221_134615/`）。
  同じコードで `test_sep_install.py` を 3 回流し直すと、3 回とも通った。また出たら、押した所（閉じるボタン）と画面の状態を記録してから調べる。

### e2e_nle「『曲を解析』で構成の解析が終わって帯が出た時…案内が出る」で「案内が閉じる」が時間切れ（2026-11-22・2026-12-17 に解決）

- **起きたこと**: REPLAY の窓を入れた後の全テスト（937件）で1回、`test_analysis_guide.py::test_guide_after_analysis` の案内を閉じる所（Esc か［OK］の後に
  `#dirtyDlgBg` の案内が消えるのを待つ）で 15 秒の待ちを使い切った（記録は `test-out/history/` の 2026-11-22 15 時台の回）。
  同じ回に e2e_misc の `test_automodder.py` が起動の `ERR_CONNECTION_REFUSED`（下の既知の形）で落ちており、全体が重かった。直後にファイル単独で3回回すと全部通った。
- **分かっていること**: この回で変えたのは左上の窓の見出し・REPLAY の点数の色で、案内（song-analysis.js の `showGuide`）・閉じる処理には触っていない。
- **残っている候補**: 負荷の高い時に Esc・クリックが案内の出る前（他の画面が閉じるのを待っている間）に届いて空振りする。また出たら、押した時に案内が出ていたか
  （`#dirtyDlg[data-dlg]` の値）を記録に足して絞り込む。
- **原因**（2026-12-17）: 案内の中の画像が読めると高さが変わり、［わかった］の位置が動く。画像の前に測った位置を押していた。画像を待ち（`wait_guide`）、止まってから押す（`still`）。

### e2e_misc「一覧: 今の曲…のリプレイを新しい順に」で「一覧へ」が時間切れ（2026-12-17・解決済み）

- **起きたこと**: タイムラインの直しの git worktree で、`test_replay.py::test_replay_list_rows` が、［≡ 一覧］（`#rpBack`）を押した後に一覧へ戻るのを待つ所で 15 秒の待ちを使い切った
  （数回に 1 回）。同じ PC で別の作業フォルダのテストも流れていた（TIME_WAIT 約 6800）。同じ日に、すぐ上の案内の「案内が閉じる」の時間切れも
  `test_guide_waits_for_other_dialog` で出た。
- **分かっていること**: 変える前のコード（cc5ef6a を別のフォルダへ書き出した物）と交互に 4 回ずつ流すと、どちらの時間切れも両方で 1 回ずつ出た＝直しのせいではない。
  最後に `--changed` で全部（566件）を流した時は、どちらも通った。
- **残っている候補**: 押したはずのクリック・Esc が届く前に画面が作り直される、など。また出たら、押した時の要素の位置と `_dbgApp.replay()` の `view`・`state` を記録に足して絞り込む。
- **原因**: 一覧から再生の画面へ替わった次の描画で、見出しの行の先頭の空き（`fitGap`）が入り、［≡ 一覧］が右へ動く。その前に測った位置を押して外していた
  （`test_replay_folder_exe` の「見えていません: #rpPick」も同じ）。CPU を埋めて 8 回回すと、合わせて 4 回出た。止まってから押すようにして（`still`）、同じ条件の 8 回で 0 回。

### e2e_project「2回目のCtrl+Sは…保存した中身がどちらも控えに残る」で控えの順が逆（2026-12-20・原因は分かった・未解決）

- **起きたこと**: 打点の作業フォルダ（保存・控えは変えていない）で `test_save_open.py::test_save_second_overwrites_and_backup` が、`--changed` の回と、
  ファイル単独の 3 回のうち 1 回で落ちた。控えは 2 つとも正しく、並びだけが「1 回目→2 回目」になっていた。
- **原因**: 控えの時刻は秒まで（ファイルの名前の時刻）で、同じ秒の中の 2 回の保存は中身の印（ハッシュ）の順に並ぶ（`project_backup.py` の `(at, rel)`）。
  落ちた 2 回とも `savedAt` が同じ秒だった（差 0.86 秒・0.84 秒）。混んでいるかどうかには関係しない。
- **直し方の候補**: テストの 2 回の保存の間を 1 秒あける、または同じ秒の物は順を問わずに比べる（利用者が 1 秒に 2 回保存した時の一覧の順だけの事）。

### e2e_misc「Musicを拍2（1秒）から始めると…」で「INFOへの切替」が時間切れ（2026-10-28・未解決）

- **起きたこと**: v2.1.1-oz の準備の全テストで1回、`test_music_egg.py::test_music_moved_adds_silence` の準備（exe 版で保存した rich を開き直した後の `to_info`＝
  NLE の上で Tab）で、INFO へ切り替わらないまま 15 秒の待ちを使い切った（所要 33 秒。記録は `test-out/history/20261028_083605/`）。
  直後にファイル単独（4件）・そのテスト単独で回すと通った。
- **分かっていること**: e2e_misc を2つに分けた片方の、そのファイルの最初のテスト（開き直し＝音源の自動読み込みの直後）。同じ回に足したプラグインの更新の知らせの
  テスト（読み込みの前に偽物を差す `pu_on_load`）は名前の順でこのファイルより後に流れ、テストの環境は exe 版でない＝起動時の更新の画面（キーを止める）は出ない。
- **残っている候補**: 音源の自動読み込みの直後で Tab の切り替えが受け付けられない時がある（負荷の高い全テストの中だけ）。同じものがまた出たら、失敗した時の画面
  （どの画面が出ていたか・`#nodeColBar` の表示）を記録に足して絞り込む。
- **2026-11-15 にもう1回**（v2.1.2-oz の準備の全テスト・同じ PC でチュートリアルと X の告知の撮影の Edge も動いていた・`test-out/history/20261115_200251/`）: 同じ「INFOへの切替」の時間切れ（所要 33.6 秒）。
  ファイル単独（4件）で回し直すと通った。今回も失敗した時の画面は記録していない。

### 全テストの開始直後に「エディタの起動が 30.0 秒以内に終わりませんでした」（2026-10-11・2026-12-17 に原因が分かった）

- **起きたこと**: v1.4.3-oz の準備の全テストで1回、`e2e_edit` を2つに分けた片方の最初のテスト（`test_wall_size_height`）がエラー。
  テストの中身に入る前の、そのプロセスで最初に Edge を起動して起動完了を待つ所（`nlmtest.Ctx.ed` → `cdp.Editor.start` → `wait_ready`）で時間切れ。
  同じ組の2件目以降は全部通った。所要 31.6 秒＝起動待ちの 30 秒をそのまま使い切っている。
- **当時の結果から分かること**
  - 全テストの開始直後は、長いグループから先に6つが同時に Edge（GPU 描画）を起動する。普段の最初のテスト（起動込み）は 7〜8 秒なので、
    30 秒は普段の4倍。混んでいて遅かっただけか、起動の途中で止まっていたかは、当時の記録からは分からない。
  - 版番号と変更履歴を書き換えただけの回で、直前の全テスト（同じ日に何度も通っている）からアプリ・テストの中身は変わっていない。
  - 過去の失敗の記録（`test-out/history/`）に同じものは無い。並列に流すようにした同じ日（379c1de・89e5e9f）以降で初めて。
- **再現の試み**: 直後に全テストを3回・画面テストを1回 → 一度も出ない。
- **手がかりを増やした**: `wait_ready` の時間切れのエラー文に、ページの状態（`readyState`・開発用窓口の有無・`booted()`・起動カバー `#bootCover`
  が残っているか）、0.5 秒間の描画フレーム数、Log 領域の警告・エラー、ページのクラッシュ等の出来事、ページ内の例外を付けた（`cdp.Editor._boot_diag`）。
- **次に出たら見る所**: `test-out/history/<日時>/last.txt` のエラー文の「ページの状態」。`ready` が `complete` でない・`dbgApp` が false ＝
  読み込み自体が遅い/止まった、`booted` が false ＝起動処理の非同期の続きが終わらない、`bootCover` が true で描画フレームが 0 ＝描画ループが
  止まってカバーが外れない。Log 領域に出る CSP の `frame-src` の警告は、テスト用の Edge で毎回出るもので関係ない。
  混んでいて遅いだけなら、最初の起動だけ待ち時間を延ばす（`Ctx.ed` で `wait_ready` の `timeout`）のが対処の候補。
- **2回目（2026-10-12）**: `run_tests.py e2e_misc unit_js`（5つに分けて同時に）で `e2e_misc/test_music_egg.py::test_music_moved_adds_silence`
  （そのプロセスで最初に Edge を起動する所＝`test_native._start`）が同じ時間切れ（31.9 秒）。このテストだけを回し直すと通った。
  同じ PC で別の作業フォルダ（git worktree）のテストも同じ頃に流していた可能性がある。
  - ページの状態は `ready: complete`・`dbgApp: false`・`booted: null`・`bootCover: true`・描画フレーム 15（0.5 秒間）。
    Log 領域に **`net::ERR_NO_BUFFER_SPACE`（`js/project/export-system.js` の読み込みに失敗）**。
  - ＝ アプリの JS（ES Modules）の1つが読み込めず、import が失敗して起動処理そのものが始まらなかった（`dbgApp` が作られていない）。
    遅いだけではない。`ERR_NO_BUFFER_SPACE` は Windows の通信用バッファの不足（WSAENOBUFS）で、PC 全体で接続が多い時に出る。
  - 対処の候補: 起動待ちが時間切れになった時、Log 領域に読み込みの失敗（`net::ERR_…`）があれば、ページを読み込み直して1回だけやり直す
    （今は未対応）。1回目（2026-10-11）も同じ原因だったかは、当時は Log 領域を記録していなかったので分からない。
  - 同じ日に別の作業（MEDIA ライブラリ）でも同じ形が何度も出ていて、続きは下の「ページの読み込み・素材の取得が通信の段階で失敗する」で追っている。
- **2026-12-17**: 通信のエラー（`net::ERR_…`）が付いている物は、下の「通信の段階で失敗する」の 2 つの原因（直した）。付いていない物（`booted: false`・`ready: interactive`）は、
  CPU が張り付いていて JS の読み込みが 30 秒で終わらないだけ（ウイルス対策ソフトが 1 つずつ調べる。CPU を埋めると必ず起きる）＝待ちを 60 秒にした。

### ページの読み込み・素材の取得が通信の段階で失敗する（2026-10-12・2026-12-17 に原因が分かって直した）

- **起きたこと**: MEDIA ライブラリのテストを足した日に、e2e_nle を同時10で回した中で3回（どれも別のテスト・1回きり）。
  - 起動待ちの時間切れ（`test-out/history/20261012_115031/`）: ページの状態は `ready:complete`・`dbgApp:false`・`bootCover:true`＝モジュールの読み込みで止まった。
    Log 領域に `Failed to load resource: net::ERR_NO_BUFFER_SPACE`（`js/vendor/three/addons/utils/BufferGeometryUtils.js`）。上の「起動が 30.0 秒以内に終わりませんでした」と同じ形。
  - 素材の読み込みで `TypeError: Failed to fetch`（`20261012_115953/`・`20261012_122157/`）。呼び出し元に Kaspersky がページへ差し込んだスクリプト
    （`me.kis.v2.scr.kaspersky-labs.com/…/main.js` の `fetchCallImpl`）が入っている＝テストの Edge にもウイルス対策ソフトの通信の中継が掛かっている。
- **分かっていること**: どれもアプリの処理の前の、通信そのものの失敗。`ERR_NO_BUFFER_SPACE` は Windows のソケットの資源切れ（WSAENOBUFS）。
  serve.py は HTTP/1.0 で1要求ごとに接続を閉じるので、同時10のテストでは短い時間に大量の接続（TIME_WAIT）ができる。そこに Kaspersky の中継が重なる。
- **次に出たら見る所**: 全テストを回しながら `netstat -an | find /c "TIME_WAIT"` で接続の数を見る。多ければ、serve.py を HTTP/1.1（keep-alive）にする・
  同時の数を減らす、が対処の候補。Kaspersky の中継をテストの Edge だけ外せるかも確かめる。
- **同じ日にもう1回**（`test-out/history/20261012_131630/`・unit_py＋e2e_nle＋e2e_misc を同時に回した時）: e2e_nle を分けた1つの最初のテストで、起動待ちの時間切れ。
  今度は Log 領域に `net::ERR_CONNECTION_REFUSED`（`js/lighting/lighting-editor.js` など起動時に読むモジュールが一斉に）＝接続そのものを断られている。
  serve.py は `ThreadingHTTPServer` の受付待ちの列が既定の5本で、ブラウザは同時に6本まで接続するので、PC が混んで受付が遅れた時に列があふれた可能性がある
  （上の「画面テスト…のエラー」の表では、静かな時の実験で拒否は0件）。やり直すと通った。次に出たら、受付待ちの列を増やす（`request_queue_size`）のが対処の候補。
- **同じ日にさらに2回**（MEDIA の画面の調整の時。どちらも1件ずつやり直すと通った）:
  - `test-out/history/20261012_142221/`（e2e_nle を同時10）: `test_markers.py::test_marker_add_ctrl_e` の起動待ちの時間切れ。Log 領域に
    `net::ERR_CONNECTION_REFUSED`（`js/mapcheck/*.js` など起動時に読むモジュール）＝上と同じ形。
  - `test-out/history/20261012_143720/`（unit_py＋e2e_nle＋e2e_misc を同時）: `test_lanes.py::test_lane_states_saved_and_restored` の素材の読み込みで
    `TypeError: Failed to fetch`（呼び出し元に Kaspersky の `fetchCallImpl`）＝上の2つ目と同じ形。
  - 同時に回すテストの数が多い時に続けて出ている。対処の候補（`request_queue_size`・HTTP/1.1・同時の数を減らす）は上と同じで、まだ試していない。
- **2026-10-20**（曲を取り込んだ時の「曲を解析しますか？」を足した git worktree で、`run_tests.py e2e_nle e2e_project e2e_misc unit_js e2e e2e_info` を同時に）:
  `e2e_project/test_save_open.py::test_save_ctrl_s_first`（分けた片方の最初のテスト）の起動待ちの時間切れ。Log 領域に `net::ERR_CONNECTION_REFUSED`
  （`js/notes/chain-bezier.js` など起動時に読むモジュール）＝上と同じ形。`e2e_project` だけを回し直すと 36/36 通った。
- **2026-10-20にもう1回**（リンクの次の親の画面のキャンセルの作業。`run_tests.py e2e_nle e2e_project e2e_edit unit_js`＝計20に分けて同時。同じPCで別の作業フォルダの
  テストも流れていた）: `e2e_nle/test_clip_link_diffs.py::test_copy_link_parent_edit_reaches_other_diff` の起動待ちの時間切れ。Log 領域に
  `net::ERR_NO_BUFFER_SPACE`（`js/core/state.js`）＝上と同じ形。単独で回すと通った。
- **2026-10-20 にもう1回**（解析が終わった時の案内を足した git worktree で、`run_tests.py e2e_nle e2e_project e2e_misc unit_js unit_py` を同時に・
  `test-out/history/20261020_084731/`）: e2e_nle で3件。`test_analysis_clips.py::test_clips_sections_link_edit_only_and_undo` の起動待ちの時間切れ
  （Log 領域に `net::ERR_CONNECTION_REFUSED`・`js/vendor/three/addons/postprocessing/EffectComposer.js`）、`test_media_library_net.py::test_details_update_once_on_boot` の
  `TypeError: Failed to fetch`（Kaspersky の `fetchCallImpl`）、同じファイルの `test_prefs_media_tab` の待ち合わせの時間切れ＝どれも上と同じ形。
  `test_media_library_ui.py::test_measure_4000_rows_all_columns` も 52.3ms（基準 50ms）で落ちた（PC が混んでいた）。4件とも1件ずつ回し直すと通った。
- **2026-10-21**（v2.0.0-oz のリリース前の全テスト `run_tests.py -j 8`・694件。他の作業は何も動いていない）: `e2e/test_mapcheck.py::test_mapcheck_run_rich` が
  素材の読み込み（`load_fixture` の fetch）で `TypeError: Failed to fetch`（Kaspersky の `fetchCallImpl`）＝上と同じ形。同時の数が少なくても出る。
  `e2e -k test_mapcheck` を2回回し直すと2回とも通った。
- **2026-10-27**（v3 の色のブーストの git worktree で `run_tests.py unit_js e2e e2e_edit e2e_nle e2e_project`・同じPCで別の作業フォルダのテストとランク譜面の確かめも流れていた・
  `test-out/history/20261027_194535/`）: e2e_nle で `test_clip_link_diffs.py::test_copy_from_kid_links_to_its_parent` の素材の読み込みで `TypeError: Failed to fetch`
  （Kaspersky の `fetchCallImpl`）、`test_media_library.py::test_rescan_and_remove` の「外す」と `test_media_library_net.py::test_rate_selected_and_filtered` の
  「全曲データの状態」の待ち合わせの時間切れ＝上と同じ形。同じ回の `test_clip_link_cancel.py` の2件は下の「未保存のランプ」。5件とも1件ずつ回し直すと通った。
- **2026-11-15**（v3.2.0 の .dat に lightTranslationEventBoxGroups を足す作業・master で2回。他の作業は動いていない）: `run_tests.py e2e/test_export.py --update-golden`
  （同時3・`test-out/history/20261115_193951/`）で `e2e/test_export.py::test_export_after_bulk_import` の起動待ちの時間切れ（Log 領域に `net::ERR_NO_BUFFER_SPACE`・
  `js/audio/spectro-levels.js`）、`run_tests.py e2e_project …`（e2e_project を同時15・`20261115_194221/`）で `e2e_project/test_diff_ops.py::test_clear_all_current_and_undo` の
  起動待ちの時間切れ（`net::ERR_CONNECTION_REFUSED`・`js/mapcheck/*.js` など）＝どちらも上と同じ形。前者は `--changed` で、後者は `e2e_project/test_diff_ops.py` だけで回し直すと通った。
- **2026-11-22**（v2.2.0-oz のリリース前の全テスト `run_tests.py`・937件。同じ PC でチュートリアルの撮影（ヘッドレス Edge）が同時に流れていた・`test-out/history/20261122_164551/`）:
  `e2e_edit/test_arc_chain.py::test_arc_create_ctrl_r` と `visual/test_visual.py::test_layout_boot` の起動待ちの時間切れ（`net::ERR_CONNECTION_REFUSED`・
  `js/constants.js`・`js/mapcheck/env-tables.js` など起動時に読むモジュール）、`visual/test_visual.py::test_image_review_menu` の比べる画像の読み込みで
  `TypeError: Failed to fetch`＝どれも上と同じ形。`e2e_edit/test_arc_chain.py` と `visual --accept` で回し直すと全部通った（撮影はまだ流れていた）。
- **2026-12-05**（CLAUDE.md を開発メモへ分ける作業・変えたのは注釈と文書の字だけ。`run_tests.py --changed`・411件・9グループを同時に・`test-out/history/20261205_133055/`）:
  `e2e_misc/test_menus.py::test_menu_bar_layout_and_open_close`（分けた片方の最初のテスト）の起動待ちの時間切れ（`net::ERR_CONNECTION_REFUSED`・
  `js/three/chamfer-box.js`・`js/media/cover-parse.js`）＝上と同じ形。`e2e_misc/test_menus.py` だけで回し直すと 5 件とも通った。
- **2026-12-09**（言語パックの git worktree。起動の頭に訳の同期の XHR を 1 本足した。同じ PC の TIME_WAIT は約 460）: `e2e_misc/test_langpack.py` の最初の起動・
  `--changed master`（461件）の `e2e_misc/test_native.py::test_native_pick_out_folder`・`e2e_misc/test_automodder.py` だけの回の `test_am_failures` の起動待ちの時間切れ
  （`net::ERR_NO_BUFFER_SPACE`・`js/media/lib-filter.js`・`js/automodder/automodder-client.js`・`js/analysis/ana-clips.js`）、全テスト（976件・`test-out/history/20261209_153140/`）の
  `e2e_misc/test_automodder.py::test_am_tab_not_installed`（`net::ERR_CONNECTION_REFUSED`・`js/vendor/three/addons/postprocessing/EffectComposer.js` など）＝どれも上と同じ形
  （読めなかったのは静的なモジュールで、訳の XHR ではない）。どれも回し直すと通った。
- **2026-12-09 にもう1回**（言語パックの git worktree の `--changed master`・461件・`test-out/history/20261209_154140/`）: `e2e/test_place.py::test_place_undo_redo` と
  `e2e_nle/test_clip_link_cancel.py::test_delete_parent_cancel_restores_all_diffs` の起動待ちの時間切れ（`net::ERR_CONNECTION_REFUSED`・
  `js/vendor/three/addons/postprocessing/EffectComposer.js` など）＝上と同じ形。2 つだけ回し直すと通った。
- **2026-12-09 の 3 回目・違う所で**（段 2 の後の `--changed master`・500件・`test-out/history/20261209_162855/`）: `visual/test_visual.py::test_layout_analysis_band` が
  画面の比べの途中の `JS例外: TypeError: Failed to fetch`（`V.compare` の `load`＝基準の画像を読む fetch）で落ちた＝アプリの起動ではなく比べる側の通信が
  同じ形で断られた。`visual -k analysis_band` で回し直すと 7 件とも通った。
- **2026-12-13**（PREVIEW の色と色の選択画面の直し・master。`run_tests.py e2e_misc/test_preview_colors.py e2e_misc/test_preview_tempo.py`＝11件を3〜7に分けて同時に、を続けて7回）:
  3回で、分けた片方の最初のテスト（`test_preview_colors.py` の `test_preview_colors_after_media` が2回・`test_preview_follows_direct_colors` が1回）の起動待ちの時間切れ
  （`net::ERR_CONNECTION_REFUSED`・`js/core/history.js`・`js/three/editor-scene.js`・`js/preview/pv4-bridge.js` など起動時に読むモジュール・
  `test-out/history/20261213_110216/`・`110249/`・`110407/`）＝上と同じ形。テストの中身に入る前で、ほかの4回は11件とも通った。短い間を空けずに何度も回すと出やすい。
- **2026-12-13 にもう1回**（3連符の分割・置いたら向きを反転・知らない最上位の項目の書き戻し。`run_tests.py --changed`・425件・同じ PC で別の worktree の作業も動いていた・
  `test-out/history/20261213_133849/`）: `e2e_nle/test_clip_edit.py::test_copy_paste` の起動待ちの時間切れ（`net::ERR_CONNECTION_REFUSED`・`js/replay/replay-keep.js`・
  `js/mapcheck/*.js` など起動時に読むモジュール）＝上と同じ形。`e2e_nle/test_clip_edit.py` だけで回し直すと 10 件とも通った。
- **2026-12-13 の 3 回目**（Python 3.14.10 → 3.14.11 の全テスト・1124件・同じ PC で別の worktree のテストも動いていた・`test-out/history/20261213_192247/`）:
  `e2e_misc/test_menus.py::test_menu_bar_layout_and_open_close`（分けた片方の最初のテスト）の起動待ちの時間切れ（`net::ERR_CONNECTION_REFUSED`・
  `js/notes/chain-bezier.js` など起動時に読むモジュール）と、`e2e_nle/test_media_library.py::test_v4_song_and_music_lane` の素材の読み込みの
  `TypeError: Failed to fetch`（Kaspersky の `fetchCallImpl`）＝どちらも上と同じ形。2 つのファイルだけで回し直すと 25 件とも通った。
  続けて解析の部品（librosa 1.0.1 等）を上げた後の全テスト（1135件・ほかの作業は動いていない・`test-out/history/20261213_194739/`）でも、
  `e2e_nle/test_analysis_clips.py::test_clips_sections_link_edit_only_and_undo` の起動待ちの時間切れ（`net::ERR_CONNECTION_REFUSED`・
  `js/vendor/three/addons/postprocessing/EffectComposer.js` など）＝上と同じ形。そのファイルだけで回し直すと 7 件とも通った。
- **2026-12-17**（プロジェクトの控えの作業。同じ PC で別の worktree 3 つと別のアプリのテストが流れていて CPU が張り付いていた・`test-out/history/20261217_083755/`・`093919/`）:
  `e2e_misc/test_prefs.py` の 4 件・`e2e_misc/test_replay.py` の 2 件（どれも分けた片方の最初のテスト）の起動待ちの時間切れ（`net::ERR_CONNECTION_REFUSED`）＝上と同じ形。回し直すと通った。
- **2026-12-17**（アセットの見直し。数件だけの回を短い間に何度も・同じ PC で別の worktree のテストも動いていた）: `e2e_nle/test_media.py::test_drag_song_to_light_lane_expert` の
  起動待ちの時間切れが 2 回（`net::ERR_CONNECTION_REFUSED`・`js/replay/replay-pane.js`・`js/vendor/three/addons/postprocessing/EffectComposer.js` など）＝上と同じ形。回し直すと通った。
  `e2e_nle unit_py rules` を同時に回した時（`test-out/history/20261217_094357/`・`094832/`）にも `test_analysis_real.py::test_analysis_real_backend`・`test_media_library_ui.py::test_head_row_english` が
  同じ形で、`test_diff_copy_kinds.py::test_lights_send_with_analysis_clips` が下の「解析のメニューが出ない」と同じ形で、`test_media_library_ui.py::test_measure_4000_rows_all_columns` が 59.6ms（決まりは 50ms 以内・
  全体が重い）で 1 回ずつ落ち、回し直すとどれも通った。
  わざと壊して落ちるかを見る時は、この形の失敗を「気付いた」と数えないこと（1 回数え間違えた）。
- **原因が分かった**（2026-12-17・空いた PC で、Edge 10 個が同時に JS を全部読み直すのを 8 回ずつくり返して測った）。2 つある:
  - `ERR_CONNECTION_REFUSED`: serve.py の受付待ちの列が既定の 5 本で、受付が少し遅れるとあふれて断られる（待ち受けるだけで受け付けないサーバーへ 30 本つなぐと、5 本しか残らない）。
    列が 5 本の時は、2 回とも最初の起動が 1 つ失敗した（128 本では 0）。**配る物でも起き得る**ので、serve.py を 128 本にした（`test_accept_backlog`）。ウイルス対策ソフトの中継が一度受けてから切るので、つながったように見えてから断られる。
  - `ERR_NO_BUFFER_SPACE`・`Failed to fetch`: 閉じた後の接続（TIME_WAIT）が 1 万 8 千を超え、Windows が使い回す番号（49152〜65535 の 16384 個）を使い切っていた。テストの間だけ GET をつなぎっぱなしに
    すると 2 千以下になる（`cdp.py` の `_allow_static_cache`。配る物は 1 人で使うので今のまま＝起動 1 回で 150 本ほど）。
  - 直した後は 640 回の読み直しで、起動できなかったのは 0 回・1 つだけ読めなかったのが 1 回（`ERR_NO_BUFFER_SPACE`。CPU を埋めた時にも 1 回）。残りはウイルス対策ソフトの中継の中と見られるので、
    起動に要る JS が通信で読めなかった時だけ、テストの側で 1 回開き直す（`wait_ready`）。

### e2e_nle「帯のセクションの右クリック『クリップを作る…』…」で解析のメニューが出ない（2026-10-20・直したつもり・様子を見る）

- **起きたこと**: 解析中の知らせを帯の左寄せにした git worktree で `run_tests.py e2e_nle -k analysis -j 3`（`-k` なので分けずに1つの Edge で39件を順に）を
  回した時に1回、`test_analysis_clips.py::test_clips_sections_link_edit_only_and_undo` が「待ち合わせが 15.0 秒で終わりません: 解析のメニュー（最後の値 False）」
  （`test-out/history/20261020_195809/`）。帯の拍10（セクションの段）を右クリックしてもメニューが出なかった。このテストだけ・`-k test_clips_` を2回・`-k analysis` を
  もう1回・e2e_nle 全部を回し直すと、どれも通った。同じPCで別の作業フォルダのテストも流れていた可能性がある。
- **分かっていること**: 解析中の知らせ（`#anaMsg`）は左寄せになって拍10の辺りに重なるが、待ち合わせ（`wait_band`）は知らせが隠れる（`msg===''`）まで待つ。
  解析の結果が入るのと解析中を外すのは同じ同期の処理の中なので、隠れた後にまた出ることは無い。下の知らせ（`#errToast`）は画面の下で帯には重ならない。原因は調べ切れていない。
- **次に出たら見る所**: `last.txt` で、右クリックの直前の `window._dbgApp.analysis()`（`msg`・`running`）と、`document.elementFromPoint` で右クリックの位置にあった要素。
- **2026-12-17**: 再現はできていない。帯が出た直後に測った位置を右クリックしているので、押したのに外れる形（上の表）と同じと見て、続けて 2 回同じ位置になってから押すようにした（`band_point`・`menu_press`）。

### e2e_nle「カタログの右クリック『読み直す』…『−』で記録から外す」でページ内エラー（2026-10-20・未解決）

- **起きたこと**: 上の 2026-10-20 と同じ回（計20に分けて同時・別の作業フォルダのテストも同時）で、`test_media_library.py::test_rescan_and_remove` が
  `console.error: ライブラリを読み込めませんでした: media_lib（記録にないライブラリです）` で失敗（`t.no_errors()`）。単独で回すと通った。
- **分かっていること**: この文は `libRescan`（右クリック「読み直す」の最初の `rescan` の応答）と `libScanNative`（走査の続き。こちらは `alive()` で
  外したライブラリなら黙る）が、サーバーが `unknown-lib`（`media_library.py` の記録に無い id）を返した時に出す。サーバーは記録ファイル
  （`config/library.json`）の変化を (mtime_ns, size) で見て読み直す。テストの前に `t.fresh()` が記録を消し、`open_lib` が書き直す。原因は調べていない。
- **次に出たら見る所**: `last.txt` で、エラーが「読み直し」の待ち合わせの前に出たか（＝サーバーが書き直した記録をまだ読んでいない）、「−」の後か。

### e2e_nle「4000行・全部の列…列の幅の測り直しは 50ms 以内」が少し超える（2026-10-20・未解決）

- **起きたこと**: 難易度間コピーの作業の git worktree で `run_tests.py e2e_nle e2e_project e2e_edit e2e unit_js`（計20に分けて同時・同じPCで別の作業フォルダの
  テストも流れていた）の時、`test_media_library_ui.py::test_measure_4000_rows_all_columns` が「文字の大きさを変えた時の測り直し: 一番短い 59.2ms
  （[74.5, 69.1, 63.9, 59.2, 69.9]）」で失敗（`test-out/history/20261020_084925/`）。このテストだけを回し直すと通った。変更は MEDIA に関係しない（難易度間コピー）。
- **分かっていること**: 時間で判定するテストなので、CPU が混んでいると5回とも遅くなる。同時に回す数が多い時だけ出ている。
- **次に出たら見る所**: 単独で回して 50ms 以内なら混雑のせい。単独でも超えるなら `lib-table.js` の `measureWidths` が遅くなった（CLAUDE.md「MEDIA ライブラリ」の目安）。
- **2026-11-15**（v2.1.2-oz の準備の全テスト・同じ PC で撮影の Edge も動いていた・`test-out/history/20261115_200251/`）: 「並べ替えた時の測り直し: 一番短い 52.3ms」で失敗。
  ファイル単独で回し直すと通った（混雑のせい）。
- **2026-12-18**（note-feedback を master へ取り込んだ後の全テスト・1488件・この回は全体が前の回より 1.5〜2 倍遅かった・`test-out/history/20261218_210210/`）: 「並べ替えた時の測り直し: 一番短い 50.2ms
  （[71.7, 65.5, 66.9, 71.9, 50.2]）」で失敗。このテストだけを 2 回回し直すと 2 回とも通った（混雑のせい）。

### 画面テスト「曲の解析: 解析の帯」で未保存のランプが点いている（2026-10-27・2026-12-17 にテストを直した）

- **起きたこと**: 3つのブランチ（判定・読み込みと画面・審査の .txt の部品）を master にまとめた直後の `run_tests.py unit_js e2e e2e_nle e2e_project e2e_info e2e_edit e2e_misc visual`
  で、`test_image_analysis_band` が「要確認」（変化 2328px・1か所）。差分は右上の「未保存有り」のランプが点いていたことだけ（基準では消えている）。帯そのものは同じ。
- **再現の試み**: `visual -k analysis_band` を2回 → どちらも通った。続けて `visual` を全部 → この画面は通った（他の要確認は意図した変化だけ）。
- **分かっていること**: ランプは未保存の判定（`checkDirty`。操作の 0.5 秒後と 4 秒ごと）で点くので、撮る時刻と判定の時刻の前後で変わり得る。
  この時はテストのグループを8つ同時に流していて混んでいた。差分の画像は次の実行で上書きされて残っていない（要確認は `test-out/history/` に残らない）。
- **次に出たら見る所**: `test-out/visual/diff/analysis_band*.png` を消される前に別の所へ写す。ランプが点く理由（`_dbgApp.dirty()` の `same`・`sigPair()` の差）を
  撮る直前に記録すると、どの項目が違ったかが分かる。
- **e2e でも同じ形**（2026-10-27・上の「ページの読み込み…」の 2026-10-27 と同じ混んだ回）: `e2e_nle/test_clip_link_cancel.py` の
  `test_esc_cancel_menu_delete_and_enter_decides`・`test_unlink_parent_cancel` が「dirty: 実際 {…"lamp": true, "same": false} / 期待 {…"lamp": false…}」。
  操作の前と後の `_dbgApp.dirty()` を丸ごと比べていて、ランプ（`lamp`）だけが違った（`same` は同じ）＝判定の時刻の前後の違いと見られる。1件ずつ回し直すと通った。
  → 2026-12-17 に直した（CPU を埋めると 9 回に 2 回出た）: ランプは見ず、保存した時と同じか（`same`）だけを比べる。
- **関係していた見込みの不具合を直した**（2026-10-27・a317296 で取り込み）: 保存した後に難易度を切り替えただけで未保存になる誤検知（`projSig` がノーツ・ライトの配線＝
  今の難易度で決まる派生値・まだ無い難易度の空の退避・物の並びまで比べていた。docs/開発メモ/プロジェクトと保存.md「未保存検知」）。直した後の `visual` では解析の帯の基準の画像が
  「点いている」から「消えている」に変わった＝**いつの間にか点いた状態が基準として受け入れられていた**（`--accept` は要確認を全部受け入れるため）。
  以後も出るかは様子を見る。出なければ解決済みに移す。
- **2026-12-09 にもう1回**（言語パックの段 2 の git worktree の `--changed master`・500件・6 グループを同時に・`test-out/history/20261209_162136/`）: 同じ差分
  （右上の「未保存有り」のランプだけ・変化 2328px・1か所）。`visual -k analysis_band` で回し直すと通った（差分の画像は回し直しで消えて写せなかった）。
- **原因が分かった**（2026-12-13・PREVIEW の色の直しの後の `visual` 全体で続けて出た時に調べた）: 時刻の競争で、アプリの不具合ではない。
  - 帯が出た時の未保存の判定を時刻ごとに記録すると（`_dbgApp.dirty()` と `sigPair()` の項目ごとの差）、帯が出た後の `projSig` の違いは `ana`（解析の結果）だけ。
    解析の結果はプロジェクトに保存する中身なので、未保存は本当（ランプが点くのが正しい状態）。
  - ただし解析が終わるのは非同期（応答の待ち）で、終わった時に判定を呼ばない。［適用しない］の押した後の判定（0.5 秒後）の時はまだ結果が無く、
    ランプが点くのは次の 4 秒ごとの判定（`setInterval`・ページを開いた時から数える）。記録では［適用しない］から 3.4〜5.4 秒の間（ページの時刻 8 秒の判定）に点いた。
  - 撮るのは帯が出た直後（0.2 秒＋落ち着き 0.3 秒の後に 2 枚撮って比べる）。ページを開いてから撮るまでの秒（素材の読込・前の 2 画面の撮影）がちょうど 4 秒ごとの判定の前後に来るので、
    PC の混み具合・速さで「点く前に撮る（基準と同じ）」「撮る途中で点いて撮り直す（点いた絵＝要確認）」が入れ替わる。`-k analysis_band` だけだと前の 2 画面の撮影が早く終わり、点く前に撮りやすい。
  - 色の直しの前のコード（654a5e0 の worktree・基準の画像は写した）でも `visual` 全体を 2 回回して 1 回出た（同じ差分 2328px）。直しの後は 2 回とも出た。
  - 利用者の操作でも同じ: 解析が終わってから最大 4 秒ほどランプが遅れて点く（4 秒ごとの判定は非同期の変化の拾い漏れ対策として作ってある）。
  - 対処の候補（どれも未対処・決めるのは利用者）: ①画面テストの `analysis_band` の手順に「ランプが点くまで待つ」を足す（基準の画像を点いた絵に取り直す）、
    ②この画面だけ `#dirtyLamp` を比較から除く（mask。基準はそのまま）、③アプリで解析が終わった時に判定を呼ぶ（`checkDirtySoon`。ランプがすぐ点くようになる・基準は取り直し）。
  - **①を入れた**（2026-12-17・枝をまとめた時の全テストでも、この 1 枚だけが要確認になった。この時の基準は点いた絵だった）。③（アプリの側）は入れていない＝利用者の操作では、今も最大 4 秒ほど遅れて点く。
- **別の画面でも同じ形**（2026-12-13・解析の部品を上げた後の全テスト・`test-out/history/20261213_194739/`）: d3f0590 で足した `test_image_analysis_guide_onset`
  （打点も解析した時の「次にやること」の案内）が要確認（変化 1782px・1か所）。差分は右上の「未保存有り」のランプだけ。`visual -k analysis_guide` で回し直すと通った。
  解析の結果が出た後に撮る画面なので、上の対処の候補はこの画面にも要る。
  - **①を入れた**（2026-12-18・note-feedback を master へ取り込んだ時）: `analysis_guide`・`analysis_guide_onset` も、未保存のランプが点くまで待ってから撮る（基準は点いた絵）。
  - `analysis_onset_done`（打点が届いた時の知らせ）も同じ形だった（2026-12-21・画面を 2 つに分けて流した時は 5 回とも点く前に撮れ、基準の点いた絵と違った）→ ①を入れた。

### e2e_misc「同期（NLM → リプレイ）…0.12 秒に1回まで」の「送る間隔は 0.12 秒ほど以上」（2026-12-09・2026-12-17 に解決）

- **起きたこと**: 言語パックの git worktree の全テスト（976件・`test-out/history/20261209_153140/`）で、送った seek の間隔に 71ms・89ms が混ざった。
  `e2e_misc/test_automodder.py e2e_misc/test_replay.py` を同時に回した時も 88ms で落ちた（`20261209_153223/`）。
- **分かっていること**: 言語パックとは関係ない。master の中身（`git archive master` を一時の場所へ出した物）で同じ組み合わせを 2 回回すと 2 回とも同じ形で落ちた
  （84ms・99ms。2 回目は同じファイルの `test_replay_unlink` も落ちた）。このテストだけを回すと master もこのブランチも通る（ブランチで 3 回）。
  PC が混んでいる時に、間隔を空けて送った伝言が受ける側でまとまって届く（受けた時刻で測っている）と見られる。
- **2026-12-17 にも 1 回**（書き出しの条件の直しの全テスト・1056件・同じ PC でほかの worktree のテストが 3 つ動いていて CPU は 100%・`test-out/history/20261217_085432/`）:
  95ms が混ざった。このテストだけで 3 回回すと 3 回とも通った＝上と同じ形。
- **次に出たら見る所**: 間隔を送る側の時刻で測る・下限を少し緩める、が対処の候補（まだ試していない）。
- **直した**（2026-12-17）: 受けた時刻でなく、送った時刻（`_dbgApp.replay().sentAt`）で間隔を見る。

### e2e_misc「言語: 自動→English に切り替える…」で「設定画面の見出しも英語」が日本語のまま（2026-12-17・解決済み）

- **起きたこと**: 音量の直しの作業で、同じ PC でほかの worktree のテストが 4 つ動いている時に 1 回（`test_prefs.py::test_prefs_language`・`test-out/history/20261217_080423/`）。回し直すと通った。
- **原因**: 言語の読み込み（editor-app.js の `loadLang`）に順番の確かめが無い。テストは 日本語 → English と続けて選ぶので、先に頼んだ日本語の辞書の答えが後から届くと、
  English の画面を日本語で上書きする（保存の `bsnm_lang` は en のまま・開き直せば英語）。日本語の答えだけを 0.8 秒遅らせると必ず再現する。利用者の操作でも、続けて切り替えれば起き得る。
- **直した**: `loadLang` に番号を持たせ、後から頼んだ物があれば前の答えを捨てる（`_langSeq`）。確かめは `test_prefs_language_late_answer`（日本語の答えだけを遅らせる）。

### e2e_misc の審査の指摘「一覧の文字の大きさ」「済みの印・返事」（2026-12-17・2 つは解決済み・1 つは未解決）

- 控えの作業の `--changed` の回で 1 回ずつ（`test_review.py`）。6 回流し直しても再現しなかった物。
- **`test_review_font_size` の「開き直しても 20px: 実際 14」**（解決済み）: 開き直す時に `localStorage` を消した後、前のページの設定の保存（0.4 秒後）が走って空の設定が書かれ、初期値で始まる。
  `cdp.Editor.reload` が、消す前に前のページの通信を止めるようになって直った（上の「G でオン」と同じ原因）。
- **`test_review_done_reply_save_reopen_undo` の「開いた直後は未保存ではない」**（解決済み・CPU を埋めて 1 回出た）: 指摘が戻った所で見ていたが、保存済みの印は開き終わってから付く。開き終わるまで待つ形にした。
- **同じテストの「保存」の時間切れ**（未解決）: 2 回目の保存の後、未保存のランプが 15 秒消えなかった。CPU を埋めて 17 回回しても再現しない。メニューの項目を押す所も止まってから押すようになった（`still`）ので、
  押し外していたのなら直っている。また出たら、`__fake.writes` の数（書き込みまで行ったか）と、開いている画面（`#dirtyDlg[data-dlg]`・置き場所の注意など）を見る。

### e2e_misc「ヘルプ: チュートリアル・上級編は…」「NLM について…」で、開いた物の並びが違う（2026-12-17・解決済み）

- **起きたこと**: 上と同じ混んでいる時に 1 回ずつ（`test_menus.py::test_menu_help_pages_and_keys`・`test_menu_about`・`test-out/history/20261217_080731/`）。送った物の中身は合っていて、
  並びだけが入れ替わっていた。ファイルだけで回し直すと 5 件とも通った。
- **原因**: 通信の記録（`_SPY_JS`）が、サーバーの答えが届いた後に控えへ足す作り＝続けて頼んだ要求の答えが入れ替わって届くと、並びも入れ替わる。アプリの動きは正しい。
- **直した**: 頼んだ時に控えの場所を取っておき、答えは後から入れる（頼んだ順に並ぶ）。

### 画面テスト「曲データを読み込む: BPM変化の取り込みの確認」のエラー（2026-10-04・未解決）

- **起きたこと**: `run_tests.py visual --accept` の1回で、`崩れ:` のテスト（この画面を最初に撮るテスト）が「エラー」になった。
  続く `見た目:` のテストは場面を最初からやり直して通った。詳細は次の実行で `last.txt` が上書きされて残っていない
  （これをきっかけに `test-out/history/` と `test-out/visual/errors/` の記録を足した）。
- **当時の結果から分かること**
  - 「失敗」ではなく「エラー」＝ `AssertionError` ではない。確認画面を待つ `until`（15秒）の時間切れなら「失敗」になるので、それではない。
  - その回の所要時間は71秒で普段（67〜77秒）と同じ＝通信の時間切れ（60秒）や起動待ち（30秒）でもない。**すぐに起きる例外**。
  - やり直すと通った＝一時的。
- **再現の試み**: 画面テスト全部を通常で12回・`--accept` で10回、この場面だけを4回 → 一度も出ない（起きても30回に1回以下）。
- **可能性を下げたもの**（実験は `tools/test_diag.py`）

  | 疑ったもの | 実験 | 結果 |
  |---|---|---|
  | 開き直した直後、まだ古いページのまま次の操作へ進む（`wait_ready` の条件は古いページでも満たされる） | 未保存の変更なし・ありで開き直し計50回 | 0回 |
  | ウイルス対策ソフト等が、書いた直後の画像をつかむ | テストと同じ書き方で12,000回読み書き | 0回 |
  | `serve.py` の受付待ちの列（`request_queue_size=5`）があふれて接続を拒否される | ブラウザから同時に400件 | 0件（ブラウザは同時6接続までに抑える。Python から一斉に60〜120本なら一部が拒否・切断される） |

  直前の場面（譜面チェック）の終わりは未保存の変更が無く、開き直しで離脱時の確認は出ないことも確かめた。
- **残っている候補**: CDP のエラー応答（撮影・マウスの入力など）／ページ内の JS の例外（音源 `basic.wav` の取得、
  補助タブでの画像の読込 `createImageBitmap` など）。
- **次に出たら見る所**: `test-out/history/<日時>/visual_errors/tempo_import_dialog.txt` の「どこで」（準備の手順か撮影か）、
  例外の全文、「通信の失敗」（Log 領域）、「ページ・ブラウザの出来事」（ページの入れ替わり・クラッシュ）。

### e2e_nle「解析中の知らせ…枠の光の明滅・バーに流れる縞」が "none"・画面テスト「解析中」の見た目が変化（2026-10-29・解決済み）

- **起きたこと**: 全テストで `test_analysis.py::test_analysis_running_msg_left_and_motion`（実際 `["none","none","17%"]`）と、画面テストの `analysis_running`（変化 3095px）。
  単独で回しても毎回出た（同じ日の朝は通っていて、コードは変えていない）。
- **原因**: その PC の Windows の「アニメーション効果」がオフになっていた。テストの Edge がそれを `prefers-reduced-motion: reduce` として受け取り、
  アプリが作りどおりに縞と明滅を止めていた（画面テストの差は、止めた時に枠の光を薄く残す分）。
- **修正**: `tools/cdp.py` の `Editor.start` で `Emulation.setEmulatedMedia` を「減らさない」（`REDUCED_MOTION_OFF`）に固定した。減らす時を確かめるテストは
  終わったら同じ値へ戻す（`[]` で戻すと PC の設定に戻る）。

### 公開前の全テストでだけ落ちた 3 件（2026-12-17・解決済み）
- `test_cm_time_keys`「. の後の拍: 実際 0.125 / 期待 1」: 前のテストの設定（ChroMapper モードの分割 1/8）が次へ漏れた。ページの側で通信を止める直前に送った `__settings/save` が、初期値を書いた後に届く。
  → `tools/cdp.py` で、開き直す前のページ（Referer の `n`）からの保存を捨てる。
- `test_cm_alt_focus`「実際 [[], 2]」: `setTimeout` で書く記録を、書かれる前に読んでいた → 記録が 2 つになるまで待つ。
- `test_rescan_and_remove`「読み直しても同じ曲: 実際 ""」（単独でも 3 回に 1 回）: 読み直しが始まる前の「6 件・走査していない」を終わったと見間違えていた → 前のカードに印を付け、無くなるまで待つ。

### e2e_edit「手で変えた向き（Alt+ホイール・D・±90°）は…」の「G でオン」が時間切れ（2026-12-17・解決済み）

- **原因**: 前のテストが環境設定を変えてから 0.4 秒たつ頃に次のテストが始まると、`reload` が localStorage を消した後に前のページの設定の保存（0.4 秒後にまとめて保存）が走り、
  空の設定が `settings.json` に書かれた。次のページはテスト用の設定（`TEST_SETTINGS`）無しで始まる＝「置いたら向きを反転」が既定のオンで始まり、G でオフになった
  （設定を変えてから 0.36〜0.40 秒で開き直すと再現）。
- **直し**: `tools/cdp.py` の `reload` が、消す前に前のページの通信（`fetch`）を止める。

### e2e_nle「記録したフォルダが無い時は薄く表示し…」の「まだ無い: 実際 0 / 期待 1」（2026-10-20・解決済み）

- **起きたこと**: e2e_nle 全部（同時10）と同時に unit_js・check_js も回していた時に1回（`test_media_library.py::test_missing_library`）。1件だけやり直すと通った。
- **原因**: 無いフォルダのクリックは、走査を始める前（`/__lib/rescan` の応答）で「読み込めませんでした」を出す＝`scanning` は最初から false のまま。
  テストは `!scanning` を待ってから 0.3 秒だけ待っていたので、PC が混んで応答が 0.3 秒より遅いと知らせの前に数えていた。
- **修正**: 知らせが届くまで（最大約5秒）待ってから数える。
- **2026-12-17 に別の所で 1 回**（解決済み）: 同じテストの後半、フォルダを戻してクリックした後の「見つかれば読み込む: 実際 ["ok", 0] / 期待 ["ok", 1]」。走査を待つ部品（`wait_scanned`）は
  「見つからない」の間は待たないので、クリックの答えが届く前に通り、曲が入る前に読んでいた。曲が 1 つになるまで待つ形にした。

### e2e_nle「大きさのスライダーは兼用…」の「グリッドではサムネイルの大きさ」が詳細表示の値（2026-12-17・ほぼ解決）

- **起きたこと**: 画面テストと一緒に流した時に 1 回（`test_media_library_ui.py::test_font_size_slider_and_wheel`）。MEDIA が詳細表示のまま始まっていた。単独で 3 回流すと通った。
- **原因**: 前のテストが設定（グリッド／詳細など）を変えた直後に終わると、設定の写し（変えた 0.4 秒後に保存）が、`t.fresh()` が書き直した初期値の上に書かれる。
  変えてから 0.36〜0.44 秒後に `t.fresh()` を 40 回呼ぶと 5 回起きた。
- **直し**: `t.fresh()` が、初期値を書く前に前のページの通信を止める（同じ測り方で 2 回に減った）。残りは、止める前に送り出された保存が後から届いた分（数 ms の間だけ）。また出たら、
  設定を変えて終わるテストの最後に 0.5 秒待つ。

### e2e_nle「クリップの色…保存して開き直しても残る」が単独で回すと失敗（2026-10-11・解決済み）

- **起きたこと**: テストのEdgeをGPU描画にした後、このテストを単独で（`-k`）回すと毎回失敗した（開き直した後、色の四角のクリックで
  色の選択画面が開かない）。全テストでは他のテストの後に回るので通っていて、グループを分けて流すようにした時に表に出た。
- **原因**: 起動中に画面を覆うカバー（`#bootCover`）は、起動完了の合図（`_dbgApp.booted()`）の後、2フレーム待って薄くなり、0.24秒後に取り除かれる。
  起動待ち（`tools/cdp.py` の `wait_ready`）は合図の0.15秒後に進むので、その間のクリックがカバーに当たっていた。GPU描画で起動が速くなり、
  開き直した直後にクリックするこのテストで毎回起きるようになった。
- **修正**: `wait_ready` はカバーが取り除かれるまで待つ。
- 同じ調査で、描画を毎秒30回に抑えると開いた直後にアプリが自動で解像度を下げ、キャンバスが一瞬透明になることも分かった（`_pixel` で対応。上の「全部で約1分半」の説明）。

### unit_py「切り貼り表がおかしい時は変換せず bad-segs」のエラー（2026-10-04・解決済み）

- 同じ日の全テストで出た、別のたまのエラー（`ConnectionAbortedError: [WinError 10053]`）。
- 原因: `serve.py` の song.egg 変換が、エラーを返す時に送られた音源を読まずに応答して閉じていた。Windows では残ったデータのせいで
  接続がリセットされ、応答が届かないことがある（小さい音源ではタイミング次第）。v1.4.0-oz で修正し、8MB の本体で確かめるテストを追加
  （`unit_py/test_serve_api.py::test_convert_ogg_error_with_large_body`）。

### unit_py「__rating/__update のPOSTもヘッダー必須…」のエラー（2026-10-05・解決済み）

- 全テストで1回だけ、`/__update/status` の応答で `ConnectionAbortedError: [WinError 10053]`。単独で3回回しても再現せず。
- 原因: 上と同じ種類。song.egg 変換だけを直していて、`__update`・`__rating` の本体の要らない操作・不明な操作・403 の拒否は、
  送られた本体（テストでは `{}` の2バイト）を読まずに応答していた。8MB の本体を送ると毎回再現した。
- 修正: `serve.py` の `_reply()`・`_deny()` が応答の前に `_drain()` でまだ読んでいない本体を読み捨てるようにした（POSTの全部の応答が対象。
  使う本体は `_raw_body()` で1回だけ読む）。拒否する要求の本体は保存せず16MBを超えたら読まない・数値でない Content-Length は本体なしとして扱う
  （見直しで、拒否する要求に大きなメモリを使わせられる・壊れた要求に応答が返らない、という指摘があったため）。
  確かめるテスト: `unit_py/test_serve_api.py::test_post_reply_with_unread_body`・`test_post_broken_content_length`。

### 画面テストが46件まとめて「エラー」（2026-10-05・解決済み）

- **起きたこと**: 全テストの1回で、visual の全部（46件）がエラー。最初の1件は `Failed to parse URL from /test-out/visual/_tmp/boot_0.png`、
  残りはすべて `ReferenceError: __vis is not defined`。他のグループは全部通り、visual の所要時間が普段の倍（212秒）＝PCが混んでいた。
- **原因**: 画像の比較に使う補助タブ（`tools/cdp.py` の `new_tab`）が、目的のページへ移る前の about:blank の時点で「開けた」と判定していた
  （about:blank も `readyState` は `complete`）。そこへ比較用の JS を入れると、about:blank では相対URLの fetch ができず（1件目）、
  遅れてページが移ると入れた JS が消える（2件目以降）。補助タブは1回だけ作って使い回すので、外れると全部が落ちる。
  静かな時に40回開いても0回だった（混んでいる時だけ起きる）。
- **修正**: `new_tab` は `location` が http になったことも確かめてから返す（10秒で開けなければ例外）。

### e2e_edit「Chroma配色: …カラーパイ」の後片付けでエラー（2026-10-09・解決済み）

- **起きたこと**: v1.4.2-oz の準備の全テストで1回、テストの最後に環境設定を既定へ戻す所（`restore_settings`）で
  `SyntaxError: Failed to execute 'json' on 'Response': Unexpected end of JSON input`。`config/settings.json` を読んだら空だった。単独で3回回すと通った。
- **原因**: `serve.py` の `__settings/save` が、ファイルを空にしてから書いていた。保存と同時に読むと、空・途中までのファイルが返る
  （本体がテストで読んだのは、アプリが設定の変化を保存している最中）。同時に読み書きするテストで60回の保存中に9回の空を読めた。
- **修正**: 一時ファイルに書き終えてから置き換える（`_write_text_atomic`）・保存と `GET /config/settings.json` を同じ鍵（`_settings_lock`）で交互にする。
  確かめるテスト: `unit_py/test_serve_api.py::test_settings_save_never_half_written`（修正前は失敗することを確認済み）。
