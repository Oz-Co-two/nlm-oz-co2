# Non-Linear Mapper (NLM) — 開発メモ

Beat Saber譜面エディタ。原作者は helba さん（https://helba.flashhub.net/nlm/ ）で、
このリポジトリはその派生版。原作者からは note のコメント欄で公開・改変の許可を得ている
（2026-09-22、Oz-Co2名義での配布・修正版の配布も快諾）。
ライセンスは GPLv3。`preview-v4/preview-v4.js`（3Dプレビュー）がGPLv3の
ArcViewer（https://github.com/AllPoland/ArcViewer/ ）の移植であるため、プロジェクト全体をGPLv3としている
（移植は `preview-v4/env/*.json` の実データも含む。ChroMapper の仕様に準拠したアーク/チェーン作成など、詳細は `LICENSE` と `THIRD_PARTY_NOTICES.txt`）。
このファイルは他人の書いたコードを後から保守する際に、**コードを読むだけでは分からない・再発見に時間がかかる知識**
をまとめたもの。仕様の全文書き起こしはしていない（コード自体が正でありコピーは陳腐化するだけ）。

## このファイルの書き方（太らせない）

このファイルは毎回全部が読み込まれるので、小さく保つ（2026-12-05 に開発メモへ分けた・前の全文はタグ `before-claude-md-slim-20261205`）。
- **ここに書く物**: モジュールの地図（1 モジュール・1 話題を 1〜3 行）・守る決まり（〜したら〜も・〜しない・〜を通す）・よく使うコマンド・どこに何が書いてあるか。
- **ここに書かない物**: 経緯（前は〜だった・〜で直した）・日付・測った数値・試して見送った物・仕組みの細かい説明。それは `docs/開発メモ/<領域>.md` に足す
  （テストの事は `tests/README.md`、道具の使い方は `tools/README.md`）。
- 直しを入れた時: 守る決まりが増えたら、その項目に「決まり:」を 1 行足す（段落を足さない）。理由と詳しい説明は開発メモへ。
  同じ決まりを 2 つの節に書かない。分けた時の大きさより増やさない（増えたら重なりをまとめるか開発メモへ移す）。
- **コードを直す前に、その領域の開発メモを読む**（下の「構成」の各節の頭にファイルの名前・該当のファイルに触ると `.claude/rules/` の規則も案内を出す）。
- **このファイルは公開されるので、PC内のパス・サーバーの場所・鍵の設定など環境固有の情報は書かない**。`docs/開発メモ/` と `.claude/rules/` も公開される（同じ決まり）。

## 文書の案内

- 利用者向け: `README.md`／`README.en.md`・`CHANGELOG.md`／`CHANGELOG.en.md`・`docs/tutorial.md`・`docs/tutorial-advanced.md`（それぞれの `.en.md` と `docs/images/`）・`はじめにお読みください.txt`。訳す人向け: `docs/language-packs.md`（`.en.md`）・`CONTRIBUTING.md`・`TRANSLATORS.md`。
- `tests/README.md`（テストの仕組み・回すテストの選び方・対応表・画面の比較・テストの書き方・たまに出るエラーの記録）・
  `tools/README.md`（エディタを自動で動かして検証する cdp.py・曲の解析の道具・譜面チェックの突き合わせ・チュートリアルの画像の撮り直し・ビルドと配布・リリース用のファイル）。
- **領域ごとの開発メモ `docs/開発メモ/`**（仕組み・経緯・数値・はまりどころ）: ファイルの名前と何が書いてあるかは、下の「構成」の各節の頭と項目の「メモにある事」。
- `.claude/rules/` — 該当のファイルに触った時に「どの開発メモを読むか」を出す案内（Claude Code のパスで絞った規則・中身は案内だけ）。
  全部の領域にまたがるファイル（`js/runtime/editor-app.js`・`serve.py`・`app.py` など）は `入口と配線.md` にまとめてある。
  開発メモのファイルを足した・名前を変えた・モジュールを足した時はここの `paths` も直す。

## 全体構成

- Node/npm は使わない。ビルドツールなし、素のES Modules。
- `app.py` — デスクトップ版ランチャー。`pywebview`でWebView2(Edge Chromium)ネイティブウィンドウを開く。
  内部で`serve.py`をローカルの空きポートでスレッド起動し、`http://127.0.0.1:<port>/editor.html`を表示。
  窓の位置・大きさ・最大化は閉じる時に`config/window.json`へ残し、次に開く時に使う（決め方は `docs/開発メモ/exe版とサーバーの守り.md`）。
- `serve.py` — 静的ファイル配信＋ローカル専用API（`__settings/save`・`__asset/*`・`__convert/toOgg` 等）。`python serve.py` 単体でも起動し、表示される
  合言葉付きの URL（`http://127.0.0.1:8138/editor.html#k=…`・既定のブラウザで開く）で確かめられる（DevTools が使える最速の検証手段・開発用窓口は
  `editor.html?dev=1#k=…`）。合言葉は「構成」の「exe版とサーバーの守り」。
- `song_analysis/` — 曲の解析（テンポの推定・構成の解析。librosa 等）。serve.py の `/__analysis/*` から使う（下の「曲の解析」節）。
- `editor.html` → `js/main.js` → `js/runtime/editor-app.js`（実質1万行超のモノリシック本体）。
  UI・保存・書き出し・3D描画・音声処理が全部ここに入っている。
- `js/runtime/editor-runtime.js` / `js/project/save-system.js` は「メソッド一覧を持つラッパークラス」。
  実装は全部`editor-app.js`のクロージャ内にあり、これらはただの委譲層（`rt.foo`を呼ぶだけ）。
  関数を足した・消したら、ここの`methodNames`配列と対応メソッドも直す（忘れても動くが参照が浮く）。
- そのほかのモジュール（ここと「構成」に書いていない物）:
  - 同じ作りの委譲層（`methodNames` を持ち `rt.foo` を呼ぶだけ・install* が `rt.modules` に付ける）: `js/chart/sync.js`（難易度・フラット⇔クリップ）・
    `js/core/history.js`（Undo）・`js/info/info-panel.js`（INFO）・`js/lighting/lighting-editor.js`（ライトの編集）・`js/loop/tick-loop.js`（毎フレーム）・
    `js/media/media-panel.js`（MEDIA）・`js/modes/pane-modes.js`（ペインのモード）・`js/notes/notes-editor.js`（物を置く・作る）・`js/preview/pv4-bridge.js`（PREVIEW）・
    `js/project/export-system.js`（書き出し）・`js/three/editor-scene.js`（3D）・`js/ui/chrome.js`（ツールバー・訳・知らせ）。`audio-engine.js`・`nle-panel.js`・`graph-legacy.js` も同じ作り。
  - `js/runtime/create-runtime.js` — main.js の入口（editor-app.js を呼ぶだけ）。`js/core/state.js` — rt の状態のキーの一覧（説明用）と `summarizeState`。
  - `js/media/cover-parse.js` — 音源に埋め込まれた絵を取り出す（MP3・FLAC・OGG・MP4）。MEDIA の一覧の絵に使う。
  - `js/notes/chain-bezier.js`（チェーンの曲線＝実機の式）・`js/three/chamfer-box.js`（ノーツ・チェーンの 3D の形）— preview-v4 も使う。
  - `css/base.css`（フォント・枠・モード表示・未保存ランプと確認の画面）・`chrome.css`（メニューバー・環境設定・色の選択・ツールバー）・
    `editor3d.css`（3D ビュー・パイ・早見表・再生のツールバー）・`info.css`（INFO）。
  - `tools/check_js.py` — JS の構文・読み込みのエラーをヘッドレス Edge で見る（Node を使わない）。`tools/make_tutorial_shots.py`・`make_advanced_shots.py` — チュートリアル・上級編の画像を撮り直す（`--en`＝英語）。

## テスト

- **普段の修正・機能追加では、全テストは回さない**（取り決めの経緯・かかる時間と仕組みは `tests/README.md`）。直した所のテストと、影響しそうな周辺の
  グループ・テストだけを回す。どれを回したかは報告に書く。
- **回すテストは `run_tests.py --changed` で選ぶ**（ブランチ・worktree は `--changed master`）。変えたファイル→テストの表 `tests/select_map.json` で選び、
  本体の editor-app.js は変えた関数の名前で選ぶ。「表に無い関数」と出た物は中身を読んで、回すテストを足す（ファイル・`-k` を直接渡す）。
  選ぶのは目安なので、共通の部品を大きく変えた時は全部を回す。
- **決まりの確かめ `rules`**（ブラウザを使わず数秒・`--changed` ではいつも回る）: 新しいファイル・ダイアログ・パネル・serve.py の API・ショートカット・
  メニューの項目・訳・exe に同梱する .py を足すと、テストと表（`tests/select_map.json`・`tests/coverage_map.json`）に載せるまで落ちる。直し方は落ちた時のメッセージ、
  確かめない物の理由の書き方（`todo`・`manual`・`noNeed`）と見ている範囲は `tests/README.md`「対応表」。
- **全テスト（`.venv-build/Scripts/python.exe tools/run_tests.py`）はリリースの直前に1回だけ**: 版を上げた後、GitHubへ
  プッシュする前。そこで見つかった不具合は、その公開予定の版で直して一緒に出す。
- 画面には要約だけが出る。失敗の詳細は`test-out/last.txt`を読む。
- 失敗したら直してから報告する。自分の変更と無関係に見える失敗も、黙って飛ばさず報告に書く。
- 失敗・エラーのあった回は`test-out/history/<日時>/`に記録が残る。再現しない・まれな失敗は、`tests/README.md`の「たまに出るエラーの記録」に調べた結果を書き足す。
- 書き出しの中身を意図して変えた時だけ`--update-golden`。`git diff tests/golden/`で差分が意図どおりかを確かめ、報告に書く。
- 画面の「要確認」は、まず`test-out/visual/review.png`（変化した画面だけのまとめ1枚）を見る。意図どおりと言い切れない時は
  ユーザーに`test-out/visual/report.html`を見てもらう。意図どおりなら`--accept`で基準画像を更新する。
- 新しい機能を足したら、その機能のテストも足す（`tests/<グループ>/test_*.py`）。新しい画面・ダイアログは`tests/visual/`の画面一覧にも足す。
- テストのサーバーは、打点の分ける部品の案内ファイル・ANP の設定を一時フォルダで読む（`NLM_SEP_SHARED`・`NLM_ANP_CONFIG`＝`unitpy_helpers.py`・`tools/cdp.py`。利用者の本物の `%LOCALAPPDATA%` を読まない・書かない）。

## 構成（領域ごと）

下の各節は「何をするか・守る決まり・開発メモに何が書いてあるか」だけ。仕組み・経緯・数値は各節の頭に書いた開発メモにある。

### exe版とサーバーの守り
→ 詳しくは `docs/開発メモ/exe版とサーバーの守り.md`（WebView2 と File System Access API の制約・開発用窓口・ローカルサーバーのアクセス制御・セキュリティの約束事）

前提: 他人から受け取るファイル（.nlmf・.nlmclip・Info.dat・翻訳ファイル）の中身は信用しない。

- ファイルのハンドルとネイティブのパス（app.py の `Api.pick_*`・`fs_*`、JS の疑似ハンドル `mkNativeDir`/`mkNativeFile`・`tryAutoRestoreNativeInputs()`）— exe 版はダイアログの実パスを文字列で保存し、次回はダイアログ無しで繋ぎ直す。
  - 決まり: `FileSystemHandle` を IndexedDB・`localStorage` に保存しない（WebView2 が無言でクラッシュ・絶対に再導入しない）。
  - 決まり: 次回も使うファイル・フォルダはネイティブのパス方式で覚える（`songNode.nativePath`・`outDirPath`・`cover.data.nativePath` の形。ハンドルはセッション限定・絶対パスは取れない）。
  - 決まり: プロジェクト（.nlmf）の保存先の場所はサーバー（serve.py の `PROJECTS`）だけが持ち、JS は id で読む・書く（`/__project/*`）。場所が入るのはダブルクリック・exe のネイティブのファイル選び（`pick_project_*`）・落ちた回の印（`recover` で確かめる）だけ＝JS から場所を受ける口を作らない。
  - 決まり: ハンドルの扱いは exe 版で確かめる（クラッシュは `python serve.py`＋ブラウザでは再現しない）。
  - 決まり: `saveLibDirs()` は空のまま残す（ブラウザ版の経路から呼ばれる）。
  - 決まり: フォルダ選択ダイアログが一つ上の階層を開くのは直そうとしない（Windows の仕様）。
  - メモにある事: 上記の代替（曲・出力フォルダ・カバー画像・MEDIA のライブラリフォルダ）・疑似ハンドルが持つメソッド・pywebview の外のピッカー。
- クリックのたびに作り直す領域（`.oChk`・`refreshOutCards()`）— `setActiveOut()` から pointerdown のたびに `innerHTML` で作り直される。
  - 決まり: 残るボタン・input はカードを作る時に一度だけ作る固定の要素に置き、直接 `addEventListener` する（委譲でも直らない）。
- 開発用窓口（`window._dbg`＝`js/main.js`・`window._dbgApp`＝editor-app.js・`_cam`・`_ctl`）— pywebview の外で URL に `?dev=1` がある時だけ作る（`isDevMode()`/`NLM_DEV`）。
  - 決まり: 窓口を足す時も `isDevMode()` の時だけ作る（配布版に開発用の入口を残さない）。
  - 決まり: editor-app.js の中の状態を見る診断は `_dbgApp` に足し、値の複製を返すだけにする（書き換え機能を持たせない・`window._dbg` は main.js が作る）。
- ローカルサーバーのアクセス制御（serve.py の Host の確かめ・`X-NLM-Request`・合言葉 `SESSION_TOKEN`）— ブラウザ経由の攻撃と、ブラウザ以外からの直接の要求を防ぐ。
  - 決まり: 新しい POST API を足したら、JS の fetch に `X-NLM-Request: 1` を付ける（無いと 403 で無言に失敗）。
  - 決まり: 画面がヘッダー無しで読む物（`<script src>`・`<link>`・`<img>`・`import()`）を新しいフォルダに置いたら `PUBLIC_DIRS` に足す（無いと 403）。
  - 決まり: 合言葉の要らない物は許可リスト（`PUBLIC_FILES`/`PUBLIC_DIRS`）のまま。守る場所を列挙する形にしない（別名で抜けられる）。
  - 決まり: Python から直接要求するツール・テストは `X-NLM-Token` を付ける（`tools/cdp.py` の `ed.token`・unit_py の `H.req` は既定で付く）。
  - 決まり: テストで開き直す時は毎回 `cdp.Editor.url()` を呼ぶ（`#` 付きの同じ URL では読み込み直さない）。
  - 決まり: `python serve.py` の起動時の表示に日本語を入れない（出力をファイルへ回すと落ちる・`test_standalone_start_message`）。
  - 決まり: ローカル名でない Host を通す時は `NLM_ALLOWED_HOSTS` で足す（Host の確かめを外さない）。
  - 決まり: `translate_path` の `\`・ドライブ名・`..` の拒否と、`list_directory` を `asset/` の下だけにする制限を外さない。
  - メモにある事: 合言葉の渡し方（`#k=…`・`access_url()`）・`--no-browser`・`--port=`。
- `js/settings-mirror.js` — 先頭で、同じオリジンへの fetch/XHR に合言葉（`X-NLM-Token`）を自動で付ける。
  - 決まり: JS の通信で合言葉を個別に付けない。Cookie で渡さない（127.0.0.1 の Cookie は別ポートへ漏れる）。
- ファイル由来の文字列と CSP（`escHtml()`・`safeHex()`・editor.html の `Content-Security-Policy`）— 仕込まれたスクリプトを動かさない二重の守り。
  - 決まり: innerHTML へ入れるファイル由来の文字列は必ず `escHtml()` を通す（色を SVG 属性へは `safeHex()`・文字だけなら `textContent`）。
  - 決まり: インライン `<script>`・`onclick="..."` 等の HTML 属性ハンドラを書かない（イベントは `addEventListener`）。外部サイトの読み込み・`eval` も使わない。
  - 決まり: importmap を変えたら CSP の sha256 を計算し直す（1 行のまま・`base64(sha256(<script>と</script>の間の文字列))`）。
  - 決まり: 訳文に `<` があれば捨てる確かめ（langpack.py の `parse`・editor-app.js の `langTake()`）を外さない（訳文も innerHTML に入る）。
- ファイル読み書きの許可範囲（app.py の `_NativeAccess`・パスの字面の判定は `native_paths.py`）— JS へ渡す `fs_*`/`read_song_file` は任意のパスを受けない。
  - 決まり: 書き出しで新しい種類のファイルを作るようにしたら `_WRITE_EXTS` に足す（無いと `not-allowed` で失敗）。
  - 決まり: 許可済み出力フォルダは `pick_folder`（ネイティブのダイアログ）で選んだ物だけ。JS から許可を足す口を作らない。
  - 決まり: JS から来たパスに触る処理を足したら、先に `may_touch()` を通す（UNC は触るだけで NTLM の認証を送る）。
  - メモにある事: 書き込み・読み込みの範囲・`config/native_out_dirs.json`（`unc_files`/`unc_out_dirs`）・受けないパスの形。
- 書き込みの許可の自動化（app.py の `_auto_allow_file_rw`）— exe 版で、利用者が選んだ・ドラッグしたファイルへの保存を確認なしで許可する。
  - 決まり: 許可するのは種類が `FileReadWrite` で、この起動の `http://127.0.0.1:<port>` からの要求だけ（ほかは既定の確認のまま・利用者と合意）。
  - 決まり: `IsUserInitiated` を条件に使わない（WebView2 が常に False と報告する）。
  - 決まり: 自動テスト（ブラウザ）では通らない＝exe を CDP 付きで起動し、ドロップで作ったハンドルの `requestPermission` が確認なしで `granted` になるかを見る。

### プロジェクトと保存
→ 詳しくは `docs/開発メモ/プロジェクトと保存.md`（カバー画像の補正・開く／新規の時のカバー画像と書き出し先の控え・未保存検知・プロジェクトの控え（落ちた後の問い合わせ・exe での確かめ方も）・サーバーが書く保存先（落ちた後に元のファイルへ戻す）・置き場所の注意・クリップが無くても保存する・色の正と履歴・古い形式のプロジェクトを開く・削除済み機能・古いノード画面の名残り）

- `js/media/cover-fit.js` — カバー画像の補正（正方形・256以上・png/jpg）の処理と確認画面。入口は editor-app.js の `openCoverFit`。
  - 決まり: 元の画像ファイルは変えず、設定はカバーノードの `data.fit` だけに持つ（補正済みの画像に差し替えると開き直した時に補正が消える）。
  - 決まり: 書き出し・譜面チェックは `connectedCoverFit()` を通す（チェックは `measureCoverFit()` で寸法・名前だけ）。
  - 決まり: 画像を選び直したら `fit` を消す（同じ画像の「再接続」では残す）。
- 開く・新規の時の控え（`resetAllState` の `resetCoverState()`・`resetOutDirState()`）— 前のプロジェクトのカバー画像・書き出し先の参照を消す。
  - 決まり: プロジェクトごとのカバーの控えを足したら `resetCoverState`、書き出し先の控えを足したら `resetOutDirState` でも消す。
  - 決まり: 画像を非同期に読む所・書き出し先を確かめる所は、終わった時に今も同じ物かを確かめてから入れる（`_coverSeq`・`_coverGen`・`_outGen`）。
  - 決まり: Blob からカバーの参照を作る時は `coverBlobHandle` を通す（名前の無い Blob では書き出しが失敗する）。
- 保存（`saveProject`・`saveProjectCopy`）— クリップが無くても保存する（書き出しの「空なら止める」は別）。保存先は `_projTarget`（サーバーが書く＝exe のファイル選び・ダブルクリック）か `projFileHandle`（ブラウザ版）のどちらか 1 つ。
  - 決まり: 利用者の .nlmf を空にしてから書かない（サーバーは `_write_project`＝一時ファイルに書いてから置き換え・失敗は種類 `SaveError`）。
  - 決まり: 開くのに失敗したら保存先（`projFileHandle`・`_projTarget`）を外す（途中まで読んだ中身で開いたファイルを上書きしない）。
  - 決まり: 落ちた後に戻した時に元のファイルを保存先にするのは、サーバーがその時のままと確かめた時だけ（後で変わったら最初の保存で聞く・「バックアップから開く…」は付けない）。
- プロジェクトの控え（`project_backup.py`・serve.py の `/__backup/*`・`js/project/backup.js`）— exe の隣の `backup/`（保存のたび・上書きの前・編集中は `bsnm_bakAuto` の間隔）と片付け（`bsnm_bakKeep`）・「バックアップから開く…」・落ちた後の問い合わせ。
  - 決まり: 保存の経路を足したら `saveQueue`（同じ保存先へは 1 つずつ）と `saveRun` を通し、基準は書いた中身の印（`savedAs`）にする。開いたファイルへ書く前は `backupOld`・開いている最中は `_opening` を立てる。
  - 決まり: JS から受けるのは控えの id・名前・中身だけ。片付けで消すのは NLM の形の名前のふつうのファイルだけ（リンクの先・ほかの物に触らない）。
  - 決まり: 落ちた回の印（`backup/.runs/`）は未保存の自動の控えがある間だけ。アプリを閉じる経路を足したら `_closing_handler`（`end_run`）を通す。
  - 決まり: 起動の時に出す画面は editor-app.js の `STARTUP` の列に足す（1 つが閉じてから次）。
- `js/project/save-place.js` — 保存先が譜面のフォルダの中の時の注意（公式エディタが消すことがある）。
  - 決まり: 保存先を選ぶ所は `pickSaveFile` を通す（選び直した時に空のファイルを残さない）。調べるだけで、フォルダ・ファイルを作らない。
- 未保存検知（`projSig()`）— `buildProjectText` と同じ項目を副作用なしで直列化し、保存した時の値と比べる。閉じる確認は app.py の `events.closing`→JS の `__nlmAskQuit`。
  - 決まり: `buildProjectText` へ保存する項目を足したら `projSig` にも足す。自動で書き足される派生値（例 `infoBase._beatsPerMinute`）は除く。
  - 決まり: `view`（再生位置・ズーム・表示の左端）と、今の難易度・選択・並び順で変わる物は `projSig` に入れない（利用者の要望・確かめは `test_dirty_switch.py`）。
  - 決まり: 保存する最上位の項目を `buildProjectText` に足したら `PJ_KNOWN` にも足す（知らない項目＝後の版の物は開く時に `_pjExtra` へ控えて書き戻す・足さないと空の時にファイルの古い値が蘇る）。
  - 決まり: `metaDirty` を判定に使わない（Undo で戻らない等の穴）。
  - 決まり: 開いた後に遅れて入る物は `openLate` に足し、保存する中身を変える所は `lateSync` を通す（基準を取り直さない）。入れる前に `_openSeq` で今も同じプロジェクトかを確かめる。
  - 決まり: 3Dカメラの可動範囲（`clampCamera`）は再生ヘッドを必ず含める（開いた直後は曲末が暫定）。
  - 決まり: pywebview の `confirm_close` は使わない（英語固定）。closing の中で `evaluate_js` を待たない（UIスレッドでデッドロック）。
  - メモにある事: 今どの難易度を開いているかで変わる物は比べない（配線・空の難易度・フラットの並び）・`view` を入れない理由・閉じる確認・知らない最上位の項目の書き戻し。
- 色（ノーツ・ライト・ブーストの6色＝本体の `RED` 等と設定ノードの `red` 等）— 正は設定ノード。色の選択画面のスウォッチ・ツールバーの色の箱は履歴に積まずに直接変える（`setNoteColorHex` 等）。
  - 決まり: 'node' の履歴に色を控えない（Undo で本体の色だけを戻さない）。
  - 決まり: 色を直接変える経路を足したら `setColorDirect` を通す（'info' の控えにも入れる＝別の操作の Undo/Redo で直接変えた色が戻らない）。
  - 決まり: PREVIEW に渡す色を足したら `pv4Colors` と色の指紋 `pv4ColorSig` の両方に足す（直接の変更は履歴を通らない＝`pv4Frame` が `setColors` で色だけを入れ替える）。
  - 決まり: 色の選択画面（`ndColorEdit`）の位置は中身を入れた後に `place` で決める。
  - メモにある事: 色を変える経路（直接・履歴に積む）・'info' の控えへの入れ方と順番の微妙な場合・PREVIEW の色だけの入れ替え・色の選択画面の位置。
- 古い形式のプロジェクトを開く（`applyProject` の `oldAdoptDiffs`・`oldFixCur`）— `nlmf`・旧名 `bslm`/`bsnm`、`version:2` と `version` の無い v1 を開き、クリップの外の物をクリップへ入れる。
  - 決まり: 保存の形を変えたら、古い形の見本も足す（`tests/e2e_project/test_old_formats.py`・`old_format_helpers.py`）。
  - 決まり: v2 は「どのクリップの範囲にも無い物」だけを入れる（範囲の中で中身に無い物＝消した物は戻さない）。開いた後は未保存にしない。
  - メモにある事: 受け付ける形・クリップへ入れるやり方・入れる範囲。
- 削除済み機能（最近使ったファイル・古いノード画面の処理・曲フォルダ読込）— 意図して消した物。
  - 決まり: 「最近使ったファイル」は再導入しない（同じ発想の機能はネイティブのパス方式で＝決まりは「exe版とサーバーの守り」の節）。
  - 決まり: 消した物を戻す時は git の履歴から。`applyProject(null)` と `buildDefaultGraph` はテストが新規の代わりに使うので消さない。
  - メモにある事: 消した関数・部品の一覧・消せる範囲の調べ方（カバレッジ→参照をたどる→反証）。
- 古いノード画面の名残り（`songNode`・`graphEdges` ほか・`js/chart/graph-legacy.js`）— 保存ファイル・履歴に入る現役のデータと、レイヤー画面・保存・読込が使う関数。
  - 決まり: `songNode`/`graphEdges`/`extraNodes`/`graphIO`/`altIns`/`altOuts`/`altSongs`/`activeUids`/`cutSet` と `graph-legacy.js`（`ensureEdges`・`newDefaultGraph`・`sigConnected`・`sigPath`）は消さない。
  - 決まり: `sections` を差し替える所では必ず `relinkDiffEdges()` を呼ぶ（呼ばないと「配線が切断中」で置けない）。
  - 決まり: `loadLineDiff`/`fillDiffSelectFromInfo`（古い版の `lineDirs` の経路）・`ndFromScreen`/`ndCam`（MEDIA のドロップ）は消さない。

### NLEと編集
→ 詳しくは `docs/開発メモ/NLEと編集.md`（アークと端のノーツのつながり・単独編集・NLE のレーンの数と高さ・レーンの縦のスクロールバー・タイムラインの目盛り・再生位置の動かし方・NLE の上のホイールの量・スクロールの滑り・リンクしたクリップと難易度間コピー・3連符の分割と拍の最後の桁・置いたら向きを反転・クリップの端のつかみ方・同じマスの上書き・ギズモの矢印のつかみ方・床と枠の高さ・床の拍の線・ズームの中心）

- アークと端のノーツのつながり（`arcEndIs`）— つながりは保存せず「拍・列・段が一致」でその都度判定し、色・向き・ギズモでの移動を連動させる。
  - 決まり: ノーツを動かす・向きを変える操作を足したら `recolorLinkedSliders`・`redirLinkedSliders`・`arcLinkPlan` を通す（アークが置き去りになる）。
  - 決まり: クリックはノーツ優先のまま（`objUnder` が端のノーツを返す・`pickArcEndpoint` は端のノーツを拾わない）。
  - 決まり: 普段の全体移動の矢印は小さいまま（原作者の指定・大きいのはアークを1本選んだ間だけ＝`GIZMO_SCALE_BIG`）。
  - メモにある事: 連動させている操作・ミニギズモと筒の端のドラッグ（つながりを外す手段）・クリックはノーツ優先。
- 単独編集（`editOnlyTr`・`setEditOnly`・`objOffEditN`）— ノーツのレーンを1つだけ編集できるようにする（ライトには無い）。他のレーンはロックの判定 `objLockedN` で止め、`layerLockS` は書き換えない。
  - 決まり: 3Dでノーツ系を拾う・動かす処理を足したら `objLockedN`（`objUnder`）を通す。
  - 決まり: 3Dで物を置く経路を足したら、先に `editOnlyRefuse()` を呼ぶ（見えないレーンへ置かない）。
  - 決まり: 単独編集（`laneStates.editOnly`）は `projSig` に入れず履歴にも積まない（切り替えだけで未保存にしない＝利用者の決定）。
  - 決まり: テストは溝の帯の位置を数字で書かず `nleScreen().eo` の矩形を使う。
  - メモにある事: 行き先（`editOnlyPlan`）・他のレーンの物のクリック・ロックとの関係・溝の2段目の見た目。
- NLE のレーンの数と高さ（`laneDefN()`・`LANE_DEF_L`・`laneCountsOpen`・`laneGeom()`）— 既定はノーツ2本・ライト1本（ノーツは環境設定の `bsnm_noteLanes` で1〜5＝次の新規作成から・今のプロジェクトは変えない）。数は全難易度で共通・上限 `LANE_MAX`。高さは固定（ノーツ60px・ライト50px×溝の上の端のスライダー `#laneHSl`＝`bsnm_laneH`）で、欄の高さ・本数で変えない（利用者の決定）。
  - 決まり: 旧設定 `bsnm_laneratio` は読まない。
  - 決まり: 新規作成は `resetAllState` の `resetLanes()` で既定へ戻し、開く時は保存した数（`laneCountsOpen(pj)`）を `loadDiff` の前に入れる。
  - 決まり: 物・クリップを入れる経路は今あるレーンの中から探し、空きが無ければ一番上にレーンを足す（見えない段へ入れない）。まとめて作る物（解析からクリップを作る・自動ライティング）は `laneSlots`・`laneTake` を通す（一番上から続く空のレーンの下の側→足りない分だけ足す）。
  - 決まり: レーンを足す・消す操作の履歴は全難易度の `'diffs'`（'node' では他の難易度のクリップがずれる）。リンクの付け外し・名前や色・難易度間コピー・自動ライティング・解析からクリップを作るなど、他の難易度も変わる操作も同じ（`dumpDomain`/`restoreDomain`・`linkHist`/`clipHist`・1回の Undo で全難易度とロックが戻る）。
  - 決まり: `laneHt(lk)`/`laneVP(lk)` には必ずグループを渡す（ノーツとライトで高さが違う）。ライトのレーンの下の余りは「空き」（`laneVoid`）＝レーンとして描かない・物を入れない（`laneAtY` は一番下のライトのレーンに丸める）。溝・クリップの上の押せる所を足したら表示窓で切る。
  - 決まり: ノーツのレーンは溝の2段目の単独編集の帯（`EO_GUT`）が入る高さより低くしない（`laneMinOf`・ライトは溝が1段＝`LANE_MIN_L`）。
  - 決まり: テストの素材（basic/rich.nlmf）はノーツ3本・ライト3本のまま作る（`make_fixtures.py` の `keep_three_lanes`・多くのテストが前提）。一番下のレーンを使うテストは `nle_helpers.show_lane` でスクロールしてから。
  - メモにある事: 既定の本数・開く時の数・レーンを足して入れる経路・空のレーンの使い方・レーンの高さ（倍率・表示窓・空きの上の操作・`clipVisY`）。
- レーンの縦のスクロールバー（`#sbN`/`#sbL`・溝の左の `#sbNL`/`#sbLL`・`syncLaneSb`・`LANE_SBS`）— 右端と溝の左端の2組が同じスクロール位置を写し、同じ働きをする。
  - 決まり: 溝の部品は左端を空けて描く（`EO_GUT.x`・`LANE_LBL_X`。溝の左端を押すテストはスクロールバーに当たる）。
  - 決まり: 縦の位置は `ndcv.offsetTop`＋`laneTopOf` で決め、数を決め打ちしない。
- `js/nle/timeline-scale.js` — 拍の数字・縦の線の間引き（`beatNumStep`・`beatLineStep`）と、端で窓を送る速さ（`edgeScrollRate`）・NLE の上のホイールの量。
  - 決まり: 拍の数字・線を描く所を足したら、段を自分で決めずにこれを使う（打点モードの目盛りも）。
  - 決まり: NLE・Music・スペクトログラムの上のホイールは `tlWheel`（量は見えている広さに合わせる＝`wheelBeats`・環境設定 `bsnm_wheel2d`）。3D の上と ←→・打点モードは `stepBeat` のまま。
- 再生位置を動かす（`headJump`・`seekEase(拍,0,true)`・`headGrab`）— 再生中に動かしても止めずに続ける（`play()`・`stopS()` ではなく呼ぶ側で決める）。
  - 決まり: 再生位置を動かす経路を足したら、続ける（上の 3 つ）か止める（物を選んで見せる移動・曲末・1 コマ送り）かを選ぶ。押して動かせる目盛りは押した時に `headGrab` を 1 回呼ぶ（打点モードは `D.grab`）。
  - 決まり: クリックした瞬間に NLE の窓を飛ばさない（再生中は `tlSettle` で少しずつ寄せる。端で窓を送る `headEdge` は動かしてから）。
  - 決まり: 目盛りの上のマウスの拍は `tlSeekHover`（線とカーソルだけ・打点モードは `D.setSeekHover`）。`tlHoverBeat` へ入れない（Ctrl+E・C・貼り付けの位置が変わる）。
  - 決まり: 1 つずつ時間を動かす経路は `stepTo` を通し、3D の世界の物の位置は `worldBeat()`（`_tick` は `viewS`）から決める（`viewBeat()` だと、スクロールの滑り `js/three/view-slide.js`・`bsnm_slide` の間だけずれる）。
- リンクしたクリップ（editor-app.js の「リンクしたクリップ」の塊・`linkSync`）と `js/nle/clip-link.js`（確認の画面・帯）— 親だけ編集でき、子は親の中身を実体で持ち、全難易度へ写される。
  - 決まり: 3Dで物を置く・動かす経路を足したら `linkPlaceBlock`／`linkMoveBlocked` も通す（子の範囲に入った物が `linkSync` で消える）。
  - 決まり: 親が消え得る経路を足したら `linkTxBegin`→`linkTxMark`→`linkAskNextParents(orphans,tx)` で tx を渡す（次の親の画面の［キャンセル］で操作をまるごと取り消すため）。
  - 決まり: 3Dから子へは書き戻さない（`syncFlatToSections` は子を飛ばす・子は `linkRoN`/`linkRoL` で打てない）。
  - 決まり: リンク中は分割・結合させず、他の難易度とリンクしたクリップがあれば全消去を断る（`linkBlocksClear`）。
  - 決まり: 難易度間コピーは写す種類の物だけを写し、まだ無い難易度は空のタイムライン（`diffBlankStore`）として扱う（今の難易度のクリップの並びを複製しない）。
  - メモにある事: データ（`link`・`linkParent`・`linkDerived`）・子の作り直し・子は打てない・次の親・履歴・開く時（`linkSanitize`）・難易度間コピー・クリップのコピーと貼り付け。
- 分割（`snapVals`・`snapV`・3連符の 1/3・1/6）— 拍は「整数 ÷ n」で作り、足し引きでずれた最後の桁は `beatTidy` で 1/48 拍の目盛りへ戻す。
  - 決まり: クリップの頭・長さ・相対の拍、貼り付け・移動の拍を足し引きで作る所は `beatTidy` を通す（3連符の拍が 1e-16 ずれ、クリップの頭の物が隠れる・書き出しの拍がずれる）。
- 置いたら向きを反転（`autoFlipOn`・`bsnm_autoFlip`・既定はオン＝'0' の時だけオフ・G・ツールバー・環境設定の行）— 置くたびにその手（色）の次の向きを逆向きにする。手で変えた向きは次に置くまで上書きしない（`autoFlipTick` が見分ける）。
  - 決まり: ノーツを置く経路を足したら `autoFlipPlaced`、ブラシの手（色）を替える入口を足したら `autoFlipColor` を呼ぶ。
- 同じ拍の同じマスの上書き（`placePlan`・`js/notes/place-over.js`・`overwriteObj`）— 手で変えたブラシ（色・向き・種類）で置く拍の物を押すと上書き・変えていなければ選択。
  - 決まり: クリックの処理と置く予告は同じ `placePlan` を使う。ブラシを手の操作でなく変える所を足したら `brushMark` を呼ぶ（呼ばないと、選ぶつもりのクリックで書き換わる）。
- ギズモの矢印のつかみ方（`gizmoPick`・`gizmoClick`）— いつも手前に描き、NOTES は画面の距離でつかむ。動かさずに離したら矢印の下の物のクリック。
  - 決まり: 矢印をつかむ判定は `gizmoPick` だけを通す（LIGHTING・貼り付けの追従中はレイのまま＝隣のチップ・確定のクリックを奪わない）。
- 床と枠の高さ（`BASE_Y`）— 置く枠は床に着いている。空きのマスに奥のノーツが重なる時は、真ん中が近い方（`placeHit`）。
  - 決まり: 3D の高さは `cellPos`・`BASE_Y` から決める（数を直に書かない）。床の上に線を足したら `depthWrite:false`・`renderOrder` を 0 より小さくする（打点の床の線も・床の下へ出るアーク等が途切れる）。
- 3D の見え方・操作の選び（環境設定の「床の拍の線」`bsnm_beatLine`・「ズームの中心」`bsnm_zoomAt`）— すぐ効く。LIGHTING の線も同じ（`BEAT_LINES`）。
  - 決まり: 床の上の線・枠の下の端は同じ高さの厚みの無い面で作る（`FLOOR_LINE_Y`・`floorLineGeo`。高さが違うと赤い枠が拍の線を隠す）。
  - 決まり: 初めの値は `viewDefault`（`js/input/op-mode.js` の表）で決める（キーが無い＝初めの値・自分で選んだ時だけ保存）。
  - 決まり: 寄る・引く処理は `zoomCamera` を通す（位置と注視点を別々に範囲へ止めると、端で見下ろす角度が変わる）。

### 音と書き出し
→ 詳しくは `docs/開発メモ/音と書き出し.md`（3 つの「オフセット」・鳴らす源の差し替え・再生速度・曲の音量補正・曲の終わりを詰める・環境設定の音量（ミュージック音量の目盛り）・スペクトログラムと Music の波形の描き方・試聴ノード・song.egg の変換とキャッシュ・難易度の .dat の土台と必須の項目・書き出せる条件）

- 3 つの「オフセット」（`_noteJumpStartBeatOffset`・`_songTimeOffset`・`songNode.offset`）— 名前の似た別物。NJS飛来オフセット（拍・難易度別）・Info.dat から素通りするだけの値・曲の先頭の無音追加（`getSongOff()`）。
  - 決まり: 無音追加は `songNode.offset`（常に 0 以下・秒）で持つ。画面の ms との変換は `getLeadInMs`/`setLeadInMs`（符号が逆）。
  - 決まり: 無音追加と Music の配置は song.egg の音に焼き込む（`_songTimeOffset` に頼らない）。
  - 決まり: Music の鳴らし方（`play()`）を変えたら `eggPieces()`（＝`musicPieces()`）も合わせる（再生・書き出し・スペクトログラムが同じ表を使う）。
- 再生速度（`setPlaySpeed`・下の再生のツールバーの `#speedSl`・`js/audio/play-speed.js`）— 本編の再生だけを 25〜100% に遅くする（音の高さは変えない・覚えない＝新規と開くで 100%）。100% では伸ばす処理を通らない。
  - 決まり: 曲の秒 ⇔ AudioContext の時刻は `songAt`・`ctxAt`、実時間の長さ → 曲の長さは `songSpan` だけで直す（鳴らす物・「通ったばかり」の判定を足した時も。`startedAt`・`offset` を直に足し引きしない）。
- 曲の音量補正（`songNode.gainDb`・±20 dB・`#musicGain`）— NLE の Music レーンの溝の音量。再生は `songGain`、書き出しは `/__convert/toOgg` の `gainDb`→ffmpeg の `volume`。
  - 決まり: Music の音を鳴らす経路を足したら `songGain` へ繋ぐ。
  - 決まり: `gainDb` は 0 の時キーを持たない（0 に戻せば未保存のランプが消える）。
  - 決まり: 難易度ボタンの右の帯 `#musicBar` に部品を足さない（ほぼ満杯・画面テストで崩れになる）。
- 曲の終わりを詰める（スペクトログラムの溝の `#tailBtn`・`js/audio/song-tail.js`・`song-tail-dialog.js`・`songNode.fadeOut`）— 切る所は Music の区間（`musicSegs`）の終わりを縮めて持ち、フェードアウトは曲の終わり（`songEndSec`）の手前に掛ける。自動では切らない・最後の物から 2 秒は残す。
  - 決まり: 本編の音をまとめる部品は `newSrcG`・`tailArm` を通す（フェードが掛からない道を作らない）。`fadeOut` は 0 の時キーを持たず、0 の時の再生の予約・書き出しの命令は前と同じに保つ。
- 作業中の音量（`volCfg`・`setVolume`・`applyVolumes`・`js/audio/volume-panel.js`）— 右のフェーダー（マスター）・その上のポップアップ `#volPanel`・環境設定の 3 か所が同じ値を見る（マスター・ミュージック・ノーツ音・メトロノーム・打点の試聴）。
  - 決まり: 値は `setVolume` だけで変える。音量を足したら `VOL_ROWS` に 1 行・`applyVolumes` の倍率・初めの値（`VOL_FIRST`・`settings.default.json`）を足す。どれも書き出し（song.egg）に入れない（作業中の聞こえ方だけ）。
  - 決まり: NLE の上の道具の列（`#diffTools`）に部品を足したら、狭い窓で縮める・隠す順（css/nle.css の `@container`）も直す。列の左端は下の列の見出しの幅で動く（`updateNodeColLabel` の下）。
- `js/audio/loudness.js` — 音量補正の「自動調整」（BS.1770 の LUFS とトゥルーピーク）。測るのは `eggPieces()` の区間の元の音源。
  - 決まり: 自動では下げない（利用者の決定。目標 -9 LUFS・ピーク -1 dB で止める）。
- `js/audio/spectro-levels.js` — スペクトログラムと Music の波形の段の絵（音源の秒で持つ・作り直すのは音源が変わった時だけ）と、Music の区間の区切り（`specMusicSpans`）。
  - 決まり: 縮小した帯・レーンに音の絵を描く経路を足したら段の絵を使う（1 つ拾うとちらつく）。
  - 決まり: 絵はタイルのまま（1 枚のキャンバスに戻すと長い曲で描けない）。
  - 決まり: 描く重さを測る時はキャンバスを `getImageData` で読まずに待つ（何度も読むと Edge が CPU 描画に切り替える）。
  - メモにある事: 段の選び方・まとめ方（試して見送った物）・タイル・実際に鳴る音の並びで描く（`drawSpecPane`・`updateSpecBand`・`specMapSig()`）・テスト（位置は `_dbgApp.spec()`）。
- 試聴ノード（`t:'prev'`・未接続は `PREV_DEF`＝12 秒/10 秒）— Info.dat の `_previewStartTime`/`_previewDuration` を持つ。秒は元の音源の秒。
  - 決まり: 書き出す時は `eggOutSecOf()` で song.egg の秒へ直す（無音追加・Music の配置ぶんずれる）。
  - 決まり: 古いプロジェクトの移行 `migratePrevNode()` は `prevMig` を見て 1 回だけ（利用者が消した試聴ノードを復活させない）。
- song.egg の書き出し（serve.py の `/__convert/toOgg`）— OGG はそのまま写し、ほかは ffmpeg で変換。出力先の `.nlm-egg.json` で、音源の size/mtime・leadInMs・segs・gainDb・fade が前回と同じなら変換を飛ばす。
  - 決まり: ffmpeg の呼び出しには `creationflags=CREATE_NO_WINDOW` を付ける（無いと一瞬コンソール窓が出る）。
  - 決まり: `_reply()` を通さずに応答する POST API を足す時は、先に `_raw_body()` か `_drain()` を呼ぶ（読まずに閉じると Windows で接続がリセットされる）。
- 難易度の .dat の書き出し（`buildDiffJsonFor`）— 難易度の土台（`base`）を複製し、物の配列を上書きして書く。
  - 決まり: 必須の項目は書き出しの時に足す（土台は .nlmf に保存される＝雛形 `EMPTY_V3` を直すだけでは届かない）。雛形も合わせて直す。
  - 決まり: 書き出す難易度・書き出せる条件は「中身があるか」＝`diffBodyOf` の 1 つで決める（`exportDiffs` と `collectExportDiffs` を食い違わせない）。
  - 決まり: 設定ノードの「書き出される難易度」は表示だけ。`data.diffs`・`graph.out.diffs` は保存の時に前の版のために書くだけで、作業中の状態に持たない。
  - メモにある事: v3.2.0 の `lightTranslationEventBoxGroups`（`withLightTranslation`・BeatSaver が受け付けない）。

### 曲データの読み込み
→ 詳しくは `docs/開発メモ/曲データの読み込み.md`（BPM 変化の読み方・環境・0 を省いた V3・色のブースト・Standard 以外のモード・ライトボックス・v4 の譜面・NJS の変化・読み込み中の画面と重さ）

専用のファイルは無く、editor-app.js の中にある（v4 の Info を v2 の形へ写すのは `js/media/lib-native.js` の `infoToV2`）。

- テンポ（`tempoPartsFromDat`・`retimeFrag`・`tempoFromAudioData`）— 譜面の BPM 変化を全難易度で共通の NLM のテンポにする。難易度ごとに違えば一番多い難易度のテンポにし、ほかは `retimeFrag` で秒が同じになるよう拍を付け替える。
  - 決まり: v2 の `_events` の type 100（BPM 変化）をライトにしない。
  - 決まり: 拍 0 の BPM 変化も捨てずに取り込む。ただし基準の BPM（`BPM`＝Info.dat の値）は変えず、拍 0 のテンポパートで持つ（ゲームが飛来の計算に使う）。
  - 決まり: 別のテンポの表で拍⇔秒を計算する時は `tpBeatToSec`/`tpSecToBeat` を使う。
  - 決まり: PREVIEW（preview-v4.js）の拍→秒も本体のテンポの表で計算する（`pv4Push` が `tempoParts` を渡し `b2s` で求める・基準の BPM で割らない＝基準の BPM は飛来の計算だけ）。テンポの変更は `pv4TempoSig` で作り直す。
  - 決まり: 編集の合図に履歴の数（`undoStack.length`）だけを使わない（上限 `HIST_MAX` の後は積んでも数が変わらない＝PREVIEW は一番上の項目の参照も比べる `pv4HistSame`）。
  - 決まり: テンポの読み方を直したら `tools/bl_ranked_check.py` でランク譜面を確かめる（読み違えると秒で決まる判定に偽の違反）。
- 難易度の .dat を読む（`readBmFrag`→`parseDiffFragment`・v4 は `parseV4Into`・見分けは `isV4Dat`）— v2・v3・v4 の物とライトを NLM の形で持つ。
  - 決まり: 省いた項目・数でない値は既定の値で持つ（0。アークの `mu`・`tmu`、チェーンの `sc`・`s`、ライトの `f` は 1＝`mapcheck.js` の読み方と合わせる）。チェーンの分割数は `chainScOk` を通す（桁外れの数で固まらない）。
  - 決まり: 色のブーストは中では種類 5 のライト（i が正・保存の raw に o を残さない）。v3 の書き出しは `colorBoostBeatmapEvents` へ（`basicBeatmapEvents` に書かない）。
  - 決まり: Standard 以外のモードは読み込まないが、黙って捨てずに知らせる。
  - 決まり: v4 は読むだけ・書き出しは v3 のまま（v4 の書き出しは NJS の変化を編集できるようにする時に一緒に作る＝利用者の決定）。
- ライトボックス・NJS の変化（`srcLbx`・`srcNjs`・`srcLbxOf`・`srcNjsOf`）— NLM で扱えない物の数と並びを読み込んだクリップに持たせ、譜面チェックの入力（`collectMapCheckInput`）だけが使う。書き出す時は `exportLostNote` が知らせる。
  - 決まり: ライトボックスは読まない・編集も素通しも作らない（利用者の決定）。
  - 決まり: NJS の変化は書き出す .dat に入れない（譜面チェックの json にだけ）。拍は曲の拍のまま（クリップを動かしても動かさない）。
  - メモにある事: クリップの選び方（MEDIA から置いた時も）・開く時の確かめ（`decSec`・`srcNjsOk`）・v4 の「いつ」と「何を」・AudioData のテンポの丸め・知らせ。
- 環境（`setConnectedEnv`）— 新しく曲を（音源も）取り込んだ時だけ、読んだ譜面の環境を接続中の設定ノードへ入れる（音源が既にあれば今のまま）。
  - 決まり: 環境の名前はファイル由来＝英数字と `_` だけ受け付ける。
- 読み込み中の画面（`busyDialog`・`busyPaint`）と重さ（`lightHeavyWarn`）— 読み込みの区切りで画面を描かせ、ライトの多い譜面は 1 回知らせる。
  - 決まり: `await busyPaint()` は区切り（音源→難易度ごとの .dat→クリップの配置）でだけ呼ぶ（置く途中では返さない）。「曲を解析しますか？」は閉じてから。
  - 決まり: 描画の途中でライトごとに全部のライトをなめる処理を足さない（ライトの色は `boostLookup()`・画面の外のライトは描かない）。
  - 決まり: `projSig` の間隔を変えない（利用者の決定）＝ライトが `LIGHT_WARN_N` 以上なら `lightHeavyWarn` で知らせる。
  - メモにある事: 重さの原因（NLE の毎フレームの描画）・`CHIP_MAX`（editor-app.js の物）・テスト（`e2e_helpers.synth_load_js`・`gate=True`）。

### 曲の解析
→ 詳しくは `docs/開発メモ/曲の解析.md`（画面側の入口と帯・「曲を解析しますか？」・クリップを作るボタンと案内・解析からクリップを作る・本体に同梱する計算と API・librosa の版・exe への同梱）

- `js/analysis/song-analysis.js`（見た目は `css/analysis.css`）— 曲の解析の画面・通信・保存の形。editor-app.js は本体の状態との橋渡しだけ（`anaGrid`・`anaAtGrid`・`anaApplyTempo`・`anaExportMarkers`・`anaSeek`）。
  - 決まり: テンポの推定は自動では変えない（確認の画面で選ぶ・適用は履歴の領域 `'tempo'` に 1 回）。
  - 決まり: 急に出る画面（テンポの確認・「曲を解析しますか？」・次にやることの案内・「今の曲の打点の解析を始めますか？」・ライトの多い譜面の警告 `lightHeavyWarn`）は Enter で押さない・閉じない。
  - 決まり: テンポの確認の「② さらに無音を足す」（`js/analysis/lead-in.js`）は毎回オフから。内わけ（①＋②）・提案の行・適用する値をいつも同じ数字にし、足すのは拍の整数倍だけ（秒は `blcriteria.js` の `LEAD_MIN_SEC`・`LEAD_REC_SEC`）。
  - 決まり: `compare` は無音追加の拍の整数倍の違いを「今と同じ」と数え、譜面がある時は今の値に一番近い同じ拍の位置を提案する（ノーツが曲とずれるため）。
  - 決まり: 音源を新しく取り込む経路を足したら `anaAfterLoad()` も呼ぶ。プロジェクトを開いた時の自動読込・再接続・ドラッグ中の先読みでは呼ばない。
  - 決まり: 「曲を解析しますか？」は履歴・`projSig` に関係させない。
  - 決まり: 「曲を解析しますか？」の打点の時間の目安は分ける部品の状態（`onsetPack`）で選び、読めない・遅い時は待たずに両方の目安を出す（数字を変えたら `ana.ask.time*` の日英と打点.md の実測も）。
  - 決まり: 目盛りに効く状態を足したら `anaGrid` にも足す（足さないと変えても「解析し直して」が出ない）。
  - 決まり: 帯 `#anaPane` は結果がある時・解析中だけ出す（常に出すと NLE のレーンが最低の高さを割る）。
  - 決まり: 帯の上の知らせ `#anaMsg` の動きは opacity・transform だけ（再生中を重くしない）。目盛りが変わった時の知らせは右寄せのまま（左だと帯の頭の区切りを隠す）。
  - 決まり: 解析中の進み具合は `syncMsg` で文とバーの幅だけ書き換える（作り直すと縞が跳ねる）。段階の文を足したら `runText` にも足す（文の欄の幅を一番長い文で固定する）。
  - 決まり: いきなりクリップを作る画面は出さない（溝のボタンと案内まで・利用者の決定）。
  - 決まり: 溝の［🧩 クリップを作る］（`#anaAct`）はスペクトログラムの溝に重ねてある＝スペクトログラムの溝に何か描くなら重ならないようにする。
  - 決まり: ボタン・帯の見た目を変えたら案内の画像 `guide/ana-clips-btn-<ja|en>.png` を `tools/make_guide_shots.py` で撮り直す。
  - 決まり: 訳の `ana.guide.img` は `guide/` の .png の名前だけ受け付ける。
  - 決まり: 保存の `analysis` はファイル由来＝`load` は知っている項目・正しい形だけを残し、名前は canvas と textContent にだけ使う。
  - 決まり: Python から日本語で届く物はそのまま出さない（仮の名前は `ana.nm.*` で訳す・テンポの `error` は種類だけ）。
  - 決まり: テストの環境は「曲を解析しますか？」と案内を既定で出さず、「打点も解析する」は '0'（`Editor.TEST_SETTINGS`）＝確かめるテストは `bsnm_anaAsk`・`bsnm_anaGuide`・`bsnm_onsetAna` を消す。
  - メモにある事: 入口・テンポの確認の画面・曲を取り込んだ時の「曲を解析しますか？」・構成の帯・帯の上の知らせ・溝の［🧩 クリップを作る］と「次にやること」の案内・作成済みの印（`made`）・保存と履歴（`'ana'`）・目盛りが変わったかの判定・解析し直した時の名前の引き継ぎ・マーカーへの書き出し。
- `js/analysis/ana-clips.js` — 解析からクリップを作る確認の画面。作るのは editor-app.js の `anaOpenClips`/`anaMakeClips`（材料は `songAna.clipSource()`）。
  - 決まり: 作る操作は全難易度の `'diffs'` 1 回に積み（決まりは「NLEと編集」の節）、控えに `anaMade` を入れる（Undo で作成済みの印も戻る）。
  - メモにある事: 利用者と決めた形（一番上の新しいレーン・単独編集・同じ番号の自動リンク）・断る条件・作ったクリップは解析と繋がらない・`'diffs'` のやり直し。
- `tests/_lib/analysis_helpers.py` — 曲の解析のテストの部品。画面側のテスト（`test_analysis.py`・`test_analysis_clips.py`）は応答を偽物にする。
- `song_analysis/`（`tempo.py`・`structure.py`・`service.py`）— テンポと構成の計算。serve.py の `/__analysis/*`（すべて POST・エラーは種類・upload の上限 300MB）から使う。
  - 決まり: 計算を直す時は song_analysis を直す（tools の `tempo_leadin.py`・`analyze_structure.py` は表示だけ）。
  - 決まり: `service.py` は標準ライブラリだけ（librosa 等は解析を始めた時に読む＝serve.py の起動を遅くしない）。
  - 決まり: upload は失敗しても本体を最後まで読む（`store`・上限超えは合言葉を確かめた後に `_discard`）。
  - 決まり: 別のリポジトリ nlm-automap（Auto Note Plotter）が 4 つのファイルを手を加えずに写して使う＝名前・引数を変える・ファイルを足す時は向こうの写し方（nlm-automap の `tools/sync_nlm_analysis.py`）も考える。
  - 決まり: テンポが一定で Music を切っていない目盛りの秒は `nlm_grid` が TempoMap と同じ式で作り直す（秒の最後の桁 1 つで区切りが変わる）。
  - 決まり: librosa・numpy・scipy・scikit-learn の版を上げたら、結果が変わらないかを比べる（tools/README.md「librosa の版を上げる時」）。
  - 決まり: 解析の部品を足したら、ライセンス文を `nlm.spec` の `copy_metadata` で入れ、THIRD_PARTY_NOTICES.txt の 9. にも足す。
  - メモにある事: API と種類・仕事の列と取り消し・同じ計算を1回にする（HPSS・多数決）・構成の目盛り `at`・音源の置き場（`NLM-analysis/`・`NLM_ANALYSIS_DIR`）・librosa 1.0・exe への同梱と大きさ。

### 打点
→ 詳しくは `docs/開発メモ/打点.md`（利用者と決めた仕様・打点の形と寄せた結果の形の仕様・目盛り・API・拾い方と寄せ方・控え・分ける部品の口と開発用の道・分ける部品の入れ口（置き場・一覧・API と状態の形・エラーの種類・本物で確かめた事）・部品を入れる画面・画面（打点モード・選び方の式）・分割「打点」・印・試聴・分けた音の波形・ANP との関係）

- `song_analysis/onsets.py`（拾う）・`onset_snap.py`（形と確かめ・目盛りへ寄せる・numpy だけ）・`stems.py`（分けた音と打点の控え・分ける部品の口）— 分けた音から打点を拾い NLM の目盛りへ寄せる。serve.py の `/__analysis/onsets`（仕事）・`onsetSnap`（すぐ寄せ直す）。
  - 決まり: 打点は元の音源の秒で持ち、拍は目盛り（`anaGrid` と同じ値）から寄せ直す（拍だけで持たない）。形を変えたら `VER`・`SNAP_VER` を上げ、開発メモの仕様も直す（無くてもよい列＝`OPT_VOCAL` を足すだけなら上げない・列の無い打点も前と同じ答えに保つ）。
  - 決まり: 拾い方を変えたら `onsets.CALC` を上げる（控えを作り直す）。NLM の物が正＝ANP から写し直さない。
  - 決まり: 拾う所・寄せる所に行列の掛け算（`@`・`np.dot` 等）を使わない（BLAS のスレッドの数で答えが変わる）。
  - 決まり: 分ける部品の口は `stems.separator()` の 1 つ。開発用の道（`NLM_DEV_*`）は exe では使わず、JS から場所を渡す口を作らない。分けた音のファイルの時刻を変えない（控えの鍵）。
  - 決まり: 画面・ANP から来た打点の形は `check_onsets` を通す（ファイル由来）。
- `js/onsets/onset-data.js`（確かめ・区間・選び方・使う打点）・`onset-pane.js`（見た目は `css/onsets.css`）— 打点モード（下の NLE の列・NLE → 打点 → INFO）。editor-app.js は橋渡しだけ。
  - 決まり: JS の `checkOnsets` は Python の `check_onsets` と同じ決まりに保つ（片方を直したら両方・`test_onset_data.py` が突き合わせる）。
  - 決まり: 打点の形は履歴に積まない（領域 `'onset'` の控えはデータの番号と pick だけ）。寄せた結果は保存しない（開いた時・目盛りが変わった時に `onsetSnap`）。
  - 決まり: 選び方の T(a)・G(a) はつまみについて下がるだけに保つ（量を上げると足されるだけ＝単調・重みは `PICK`）。
  - 決まり: 寄せた結果の歌を読む所を足したら、弱い打点（前の音符にまとめた物・`weakOf`）を数えるかを決める。量 0.5 まで・区間の初めの選択・曲の終わりは弱い打点で変えない。
  - 決まり: 下の列の見出しは NLE・ONSET（打点モード）・INFO をいつも並べ（左上の窓と同じ `setModeSetLabel`）、Tab も常に NLE → 打点 → INFO（利用者の決定）。テスト・道具で INFO へ移す時は見出しの名前を押す（`e2e_helpers.node_col_to`）。
  - 決まり: 行の高さ・文字と部品の大きさは `paneSizes`（欄の高さだけ）で決め、描く所・当たりは `layout` の `L` から取る（px を直に書かない・選択やオン/オフで高さを変えない）。
  - 決まり: 打点の棒・印はキャンバスの画素で位置と幅を決めて描く（`inPx`・CSS の px で丸めると 125%・150% で幅が揺れる）。
  - 決まり: 「打点も解析する」（`bsnm_onsetAna`）はキーが無い＝部品が使えればオン（`autoOn`・自分で選んだ '1'／'0' が勝つ）。構成の後に打点まで行うかはどの入口も `withOnsetsOf` で決める。
  - 決まり: 部品の状態は sep-install-dialog.js の `post` を通して読む（読むたびに `onStatus` で控える＝既定・空の打点モード・「曲を解析しますか？」が合う）。
  - メモにある事: 画面の作り（行の高さ・歌の箱）・操作・区間の既定・解析の流れ・保存の形（pick）・寄せ直し・履歴・選び方の式と定数・後の段階へ引き継ぐ口・決めた事・曲の取り込みから打点の解析までの流れ（既定・チェック・空の中身・届いた知らせ・入れ終わった時の確認）。
- 分割「打点」（editor-app.js の `snapOnset`・`stepBeat`・`placeSnap`・`drawOnsetTicks`・計算は onset-data.js の `navStep`・`navSnap`）と試聴（`js/onsets/onset-click.js`）— ホイール・←→ が使う打点へ飛び、置く拍を打点のままにする・T で数字の分割と行き来（`snapToggle`）・NLE と 3D の印・再生中のクリック。
  - 決まり: 「打点」は `snap` に入れず `snapOnset` で持つ（`snap` は数字の分割のまま＝ギズモ・壁・クリップが数として使う）。時間を動かす・置く拍を決める経路を足したら `stepBeat`・`placeSnap`（`placeBeat`）を通す。3D の印はデータがあればいつも・床の線とはっきりした黄は「打点」の時だけ（今どちらの分割かの目印＝利用者の要望）。
  - 決まり: 試聴は打点モードの時だけ鳴らす（NLE ではノーツの音と混ざる＝利用者の要望）。AudioContext の時刻で先読みして予約し、止めた・飛ばした時は取り消す（`stopS`）。
  - メモにある事: 飛び方・置く拍の決め方・印・試聴・決めた事（docs/開発メモ/打点.md「分割『打点』・印・試聴」）。
- パートの音を聞く（`js/onsets/stem-play.js`・見た目は `css/stems.css`・溝の 🎧 は onset-pane.js の `drawSolo`）— 分けた音だけで本編を再生する（ソロ・札で戻す・無ければもう一度分ける）。serve.py の `/__analysis/stems`・`stem`・`separate`。
  - 決まり: 分けた音の API は音源の id とパートの名前（4 つ）だけを受け、場所は控えから決める（JS から場所を受けない）。
  - 決まり: 差し替えるのは本編の再生の源（`schedSongSrcs`）だけ＝書き出す song.egg・波形・試聴ノードは全部の音のまま。ソロは保存しない（プロジェクト・`projSig`・履歴に入れない）。
- 分けた音の波形（`song_analysis/stem_wave.py`＝材料と控え・serve.py の `/__analysis/stemWave`・`js/onsets/stem-wave.js`＝取ってきて描く）— 打点モードのラインの後ろに薄く描く。
  - 決まり: 描くのは `want`（打点モードを開いていて打点のデータがある時だけ呼ぶ＝取りに行く）と `draw` の 2 つだけを通す。拍の位置は `musicPieces`・`specMusicSpans` で決める（自分で計算しない）。
  - 決まり: 値の決め方を変えたら `stem_wave.CALC`、返す形を変えたら `VER` を両方（Python・JS）で上げる。
- `song_analysis/sep_pack.py`・`separator/`（`sep_install.py`・`separate.py`＝MIT・ANP から写した物）— 分ける部品（PyTorch＋Demucs）を利用者が入れる口（exe の隣の `plugins/separator/`・ANP が先に入れていれば ANP の場所の物を共通に使う）と、入れた部品で分ける所。serve.py の `/__separator/*`。
  - 決まり: PyTorch を本体のプロセスに読み込まない（pip・確かめ・分けるは別のプロセス）。`separator/` の台本は MIT のまま本体のコードを読み込まない。
  - 決まり: 取る物は `sep_install.py` の一覧だけ（`lock --write` で作り直す・手で書かない）。JS から受けるのは種類（auto・cpu・gpu）だけ。道具にエラーの文を足したら `sep_pack.KIND` に種類も足す。
  - 決まり: 一覧（`FILES`・`WEIGHTS`）と `MIN_VERSIONS` は ANP とそろえる（片方で上げたらもう片方も・NLM だけの `python` と `SIZES` は別）。
  - 決まり: ANP との約束（案内ファイル `StemSeparatorPack/pack.json`・パックの鍵 `use.lock`）は `sep_install.py` の「両アプリ共通の約束」に置き ANP と同じに保つ。案内ファイル・ANP の設定は `read_pointer`・`is_pack` を通す（ファイル由来・ANP の設定は書かない）。入れる・消す・分ける間は鍵を持つ。
  - 決まり: 状態の `anpUses` は ANP の使う順（ANP の `app/setup.py` の `sep_state`）をなぞって決める（`_anp_uses`・ANP の順が変わったら合わせる）。
  - 決まり: 部品を入れる画面（`js/onsets/sep-install-dialog.js`）は PC・道具から来た字（GPU の名前・置き場・ファイル名・detail）を textContent だけで出す。種類を足したら `ERR` の文と `tests/_lib/sepui_helpers.py` の状態の形も直す。
  - 決まり: 部品をインストールしている間（`busy.installing`）は打点の仕事を始めない（`runOnsets` の頭の `onsetBusy`）。

### 譜面チェック
→ 詳しくは `docs/開発メモ/譜面チェック.md`（BS Map Check の移植と再現している原作のクセ・結果パネル・NLM版 BL評価リストの項目ごとの判定の決め方と経緯・AutoModder との式の違い・自動ライティング）

- `js/mapcheck/mapcheck.js`（環境の表は `env-tables.js`）— BS Map Check（BeatLeaderプリセット）と bsmap の計算の移植。入力は書き出しと同じ `collectExportDiffs()`/`buildExportInfo()`、音源の長さは `eggLength()`（`collectMapCheckInput`）。
  - 決まり: 「原作と同じ結果」が最優先。わざと再現している原作のクセ（配列を並べ替えない・チェーンの `sec`・`mulQ`・照らされていないボム・角度のずらしは「向き − a」）を直さない（直すと原作とずれる）。
  - 決まり: このタブは NJS の変化を見ない。原作と違えるのは「原作が例外で項目ごと消える」所だけ。
  - 決まり: 原作の更新に追従した・移植を直したら `tools/mapcheck_difftest.py` で原作サイトと突き合わせる。
  - 決まり: 環境を足したら `env-tables.js` を bsmap の `environment.ts` から作り直す。
- `js/mapcheck/mapcheck-panel.js` — 結果パネル（タブの切り替え・拍のクリック）。項目名は `mc.k.<key>`（日本語の既定値はパネル内の `JA` 表）。
  - 決まり: 開いておくのは今の難易度（と全体・曲の情報）だけ。開閉を既定に戻すのは今の難易度が変わった時（`mapCheckPanel.diffChanged()`）だけで、再チェック・タブの行き来では保つ（タブごとの控え `openMem` から読む・描き直す前の中身から読まない）。
  - 決まり: 別の難易度の拍は `askYesNo` で確かめてから切り替える。
- `js/mapcheck/blcriteria.js`（表示は `blcriteria-view.js`）— NLM版 BL評価リスト。BeatLeader 公式の文章の基準を項目番号どおりに判定する NLM 独自の表（BS Map Check とは別物）。
  - 決まり: 枠と背景は青緑（`#mcPanel.blMode`）のまま（公式の結果と見間違えない）。
  - 決まり: 判定を直したら `tools/blcriteria_test.py` に加え、`tools/bl_ranked_check.py` で直す前と後を比べる。基準の改訂に追従したら `CRITERIA_DATE` も更新。
  - 決まり: 文面に定義が無く NLM が解釈した所は、コメントと画面の注記 `BL_NOTE_JA` に書く。
  - 決まり: スイングのまとまりは BS Map Check の物を使わない（45度ルールが判定できない）。角度のずらしは `cutAngle` で足す＝移植の `o.angle`（引く）と揃えない。
  - 決まり: 項目ごとの数え方は、ランク譜面で測って・利用者と決めた物＝変える前に開発メモの経緯を読む（R3.B の候補の範囲・R4.A.6 のスライダーの数え方・R4.B の同じ拍 `SAME_BEAT_SEC`・R7.B の見方・R8.A の数・R8.C の枠の外の壁・ライトボックスだった難易度は R10.A・R7.B を判定しない・時間を飛ばす区間 `SKIP_BPM` は要確認・NJS の変化の使い方）。
  - 決まり: R4.B の同じ拍の幅（`SAME_BEAT_SEC`）を変えても、他の判定の「同時」の幅（視界ブロック・重なり等）は変えない。
  - 決まり: BS Map Check の「中央の2マス幅の壁」は R8.A.2 に使わない（幅3以上の壁を位置に関係なく必ず出す）。
  - 決まり: 近似に頼る所（R5.A・R11.H.5 の★/Tech・R8.A の上限超え）は違反にせず要確認止まり。
  - 決まり: `buildExportInfo` の「Shuffle が 0 なら周期も 0」を戻さない（R1.B.2 が常に違反になる）。
  - メモにある事: スイング・R3.B・R4.A.6・R4.B・R5.A・R7.B・R8.A・R8.C・R10.A・ライトボックス・NJS の変化・時間を飛ばす区間・AutoModder との式の違い。
- `js/mapcheck/bl-stars.js` — R5.A・R11.H.5 の★/Tech の欄。「難易度を測る」プラグインがあれば BL評価リストを表示した時に自動で測る。
  - 決まり: BS Map Check のタブでは測らない・手で書き換えた欄は測り直しても上書きしない・値は保存しない。未導入の案内は説明を見てから押す2段階（AutoModder のタブも同じ）。
- `js/lighting/auto-light.js`（`generateAutoLights`）— 自動ライティングの生成。配置は editor-app.js の `autoLightPlan`/`applyAutoLight`、譜面チェックの入口の項目は `LIGHT_FIX_MC`/`LIGHT_FIX_BL`。
  - 決まり: R10.A の数は環境の表 `BASIC_TRACKS[env].l` の種別だけで数える（リング回転/ズーム・レーザー速度は入らない）。足りない拍は RINGS のフェードで埋めて1拍あたり1.2個。
  - 決まり: 既存のライトには触れない（空いているレーン＝`laneSlots`、無ければ一番上に足したレーンに、曲全体の1クリップで入れる）。BACK は消さない（R7.B）・色はバニラ（赤/青）のみ。
  - メモにある事: 入口は3つ・狙う項目・一番ノーツの多い難易度から全難易度へ配る。

### 審査の指摘
→ 詳しくは `docs/開発メモ/審査の指摘.md`（部品 3 つ・読む形・画面の作り・一覧と文字の大きさ・飛ぶ先の探し方・タイムラインの印・書き出し・保存と未保存と履歴・C3・実物の見本の扱い）

- `js/review/review-txt.js` — 審査の指摘の .txt（手書きの「拍 - 文」・Discord の本文）を読む・書く形。読み方の決まりはファイルの冒頭と `parseReviewText` のコメント。
  - 決まり: 拍は丸めずに返し、項目は書かれた順のまま。書く物は CRLF（書き出しの見本の textarea では LF に見える）。
- `js/review/review-data.js` — 保存の形へ移す・確かめる・飛ぶ先を探す・書き出しの形へ戻す・NLM の確かめの結果を指摘の形に・C3 の拍の直し。
  - 決まり: `review-txt.js`・`review-data.js` では DOM を使わない（画面は `review-panel.js`）。
- `js/review/review-panel.js`（見た目は `css/review.css`）— 一覧の浮きパネル `#rvPanel` と画面。editor-app.js は橋渡しだけ（`reviewJump`・`reviewSaveTxt`・`drawReviewMarks` ほか）。
  - 決まり: 指摘の文は他人の文章＝createElement＋textContent だけで組み立てる（innerHTML を使わない）。上限は `REVIEW_LIMITS`・`RV_LIMITS`。
  - 決まり: 一覧を譜面チェックのパネルのタブにしない（保存するデータで性質が違う）。
  - 決まり: 大きさは `--rv-fs` からの比率で書く（パネルの幅も）。文字の大きさのスライダーを行の右端に置かない（ドラッグ中に値が走る）。左への寄せは離した時（change）だけ。
  - 決まり: `bsnm_rvFont`・絞り込み・「済みを隠す」・飛んだ結果の印（≈／⚠）はプロジェクト・`projSig`・履歴に入れない。
  - 決まり: タイムラインの ▼ に名前付きのマーカー（プロジェクトの物）を使わない。
  - 決まり: 画面・ダイアログを足したら英語の点検 `review_helpers.review_tour` にも足す。
  - メモにある事: 入口・読み込みの確認（難易度の名前の表 `labels`）・一覧の並び・一覧の文字の大きさ・飛ぶ先の探し方（`JUMP_TOL`・`JUMP_NEAR`）・タイムラインの印。
- 書き出し（`#dirtyDlg[data-rv=rvExportDlg]`）— 返事を付けた物と NLM の確かめの結果を、クリップボードか出力フォルダの .txt へ。
  - 決まり: 返事は書いた拍のまま返す（C3 でも NLM の拍にしない）。
  - 決まり: NLM の確かめの結果の前書きの 1 行は英語で数を入れない（AutoModder が拍と読む）。
  - 決まり: 英語の文は `lang/en.json` を読み `blView(...).msg` で作る（`blcriteria-view.js` の `msg` を外さない）。★・Tech は `ratingClient.ratingOf`（譜面チェックの欄の手入力は使わない）。
  - 決まり: .txt は出力フォルダ（譜面のフォルダの 1 つ上）へ書く（譜面の zip に入れない）。
- 保存・未保存・履歴 — プロジェクトの `review`（無ければキーごと無し）。
  - 決まり: 読み込み・済み・返事は `projSig` の `rv` と履歴の領域 `'review'` に乗せる。開く時は `sanitizeReview` を通す（ファイル由来）。`resetAllState` で消す。
- C3（拍を付け替えた難易度）— クリップの `srcTp` から `origToNlm` で指摘の拍を NLM の拍に直す（飛ぶ・印は NLM の拍）。
  - 決まり: `retimeFrag` の式を変えたら `origToNlm` も合わせる（同じ式）。
- `tools/review_txt_check.py` — 手元に集めた実物の .txt をまとめて読み、読み落としを見る。
  - 決まり: 実物の見本（他人の文章）はリポジトリに入れない・結果もリポジトリの外へ。テストの見本は形だけまねた作り物にする。

### プラグイン（難易度を測る・AutoModder の判定）
→ 詳しくは `docs/開発メモ/プラグイン.md`（別配布の nlm-rating・nlm-automodder の NLM 側の作り・置き場・取り込みと照合・`PROTOCOL`・見せ方・公開の順・テスト）

- 2 つに共通（`rating_plugin.py`・`automodder_plugin.py`）— 別配布の .NET の自己完結 exe を exe隣の `plugins/<rating|automodder>/<版>/` へ取り込み（`current.json` で使う版を選ぶ・旧版は残す）、更新・実行する。
  - 決まり: 取得先 URL は各 .py に固定し、zip は `manifest.json` と照合してから展開する。JS から URL・パスを渡せるようにしない（署名なし exe を実行するため）。
  - 決まり: 通信仕様の版 `PROTOCOL` はプラグイン側 `Program.Protocol` と同じ値。入出力の形を変えたら両方を上げる（NLM は知らない protocol の版を取り込まない）。
  - 決まり: 公開はプラグインのリリースが先、それを使う NLM の版が後。
  - 決まり: 画面に「公式ツールではない」旨を必ず出す（難易度を測る＝近似値、AutoModder＝先頭の断り書きと下の注記）。
- `js/rating/rating-client.js`（表示は `rating-panel.js`）— 難易度を測る（BeatLeader の★の近似）。serve.py の `/__rating/*`、入力は `collectRatingInput`（書き出しと同じ Info.dat・.dat）。
  - 決まり: クライアントは「難易度を測る」パネルと BL評価リスト（R5.A・R11.H.5）で 1 つを共有する（どちらで測っても両方に出る）。
  - 決まり: 開くたびに測る所は `measure({ifChanged:true})` を通す（中身が同じなら exe を起動しない）。
  - 決まり: プラグインの版は本家の PP の版に合わせる（PPv4.1 → 4.1.x）。プラグインの保守・上流の追従はプラグインのリポジトリで（`build.py`→`tests/compare_bl.py`）。
  - メモにある事: 本家と同じ星を保証できない理由（Acc）・PPv4.1 の影響・ノーツ20個未満は計算しない（`tooFewNotes`）。
- `js/automodder/automodder-client.js`（タブの中身は `automodder-view.js`・見た目は `css/automodder.css`）— 譜面チェックの3つ目のタブ。AutoModder の自動の確かめを改変せずに組み立てたプラグインで判定する。serve.py の `/__automodder/*`、editor-app.js は `collectAutoModderInput` と `amClient` だけ。
  - 決まり: 通信するのはこのタブだけ（BS Map Check・BL評価リストのタブでは通信しない）。開いた時・開いたままの再チェックは `run({ifChanged:true})`。
  - 決まり: 枠は琥珀色のまま（BS Map Check・BL評価リスト（青緑）と見間違えない）。英語の文は訳さず、項目名だけ `am.k.<AutoModder の名前>` で訳す。
  - 決まり: 出力はファイル由来の文字を含む＝`automodder_plugin.py` で知っている項目・形だけを通し（結果は2万件・物は1件5000個まで＝超えたら `truncated`）、画面は `escHtml` を通す。
  - 決まり: 子の exe に PyInstaller・NLM の環境変数を渡さない（`_env_for_child` は要らない）。実行は1つずつ・時間切れ 300 秒。
  - メモにある事: 入力と曲の長さ（`eggLength()`）・見せ方（並び・まとめ・合格と統計・BPM）・ネットに繋がらない PC での置き方・後から付ける印。
- テスト — `tests/unit_py/test_automodder_plugin.py`（exe は差し替え。環境変数 `NLM_AUTOMODDER_ZIP` に配布の zip を入れると本物で動く）・`tests/e2e_misc/test_automodder.py`（応答は偽物・`tests/_lib/automodder_helpers.py`）。

### MEDIA ライブラリ
→ 詳しくは `docs/開発メモ/MEDIAライブラリ.md`（構成・フォルダの記録の約束・BeatSaver と全曲データ・ハッシュ・画面の配置・詳細表示の列の幅・NLM推定の★・テスト・アセット）

- `media_library.py`（記録・走査・キャッシュ・プレイ記録・`RatingCache`）・`map_hash.py`・`song_details.py`・`beatsaver_api.py`・`native_paths.py`（パスの字面の判定・app.py と共有）— MEDIA ライブラリの裏側。serve.py の `/__lib/*`・app.py の `lib_pick_folder`/`lib_pick_playdata` から使う。
  - 決まり: ライブラリのフォルダとプレイ記録の場所は、exe 版のダイアログで選んだ物だけ記録する。JS から増やす口を作らない（JS から受けるのは記録の id・相対パス・ファイル名だけ）。ライブラリは読むだけ。
  - 決まり: BeatSaver への問い合わせは、全曲データに無い曲で利用者が🔍を押して確かめた1曲だけ（まとめて・自動で・「今後は確認しない」は作らない）。
  - 決まり: 全曲データは jsDelivr からだけ・1日1回まで。取得は環境設定 ON の時に JS が頼む（Python から勝手に取りに行かない）。formatVersion が上がったら `song_details.py` を追従する。
  - 決まり: ハッシュは SongCore と同じ規則に保つ（BeatSaver・BeatLeader・PlayerData の levelId と一致させる）。
  - 決まり: NLM推定の★の同時の数（`bsnm_rateParallel`）の上限は CPU 数と 5 の小さい方（ブラウザの同時接続は6本まで）。
  - メモにある事: 構成・ハッシュ・NPS とダウンロード日・NLM推定の★。
- `js/media/lib-native.js`・`lib-table.js`・`lib-filter.js`・`lib-online.js`・`lib-layout.js`（見た目は `css/media.css`）— 画面側（通信と疑似ハンドル・詳細表示・絞り込み・全曲データと🔍・部品の配置）。editor-app.js は配線だけ。
  - 決まり: v4 の曲（`_v4`）は読む前に `ensureItemInfo` で本物の Info.dat を読む（`quickInfo` にライトショー等の名前が無い）。
  - 決まり: 見出しの行に部品を足したら、既定の MEDIA の幅で2段に収まるかを `tests/e2e_nle/test_media_library_ui.py` で確かめる。フィルター・件数・解除・表示の切り替え・大きさのスライダーは組 `#libFiltGrp` の中に置く。
  - 決まり: 画面の px を幅へ入れる時は `cssZoom()` で割る（UI文字サイズは CSS の zoom で掛かる）。
  - 決まり: ResizeObserver の中で、見ている要素より浅い要素の大きさを変えない（次の描画の前へ回す）。
  - 決まり: セルの描き方（`cell`）を変えたら列の定義の `mw` も合わせる（合わないと…で切れる）。行の高さは `rowHeightOf` で決める（CSS の `--lt-rh` と仮想スクロールの両方）。
  - 決まり: 列の幅を測る所（`measureWidths`）で行ごとに `toLocaleString`・DOM を作らない（4000行・全部の列で 50ms 以内が目安）。
  - 決まり: NLM推定の★は言葉と色を付けて出す（公式の★と見間違えないため）。
  - メモにある事: 画面の配置（見出しの行・`fitSearch`・UI文字サイズの zoom・`bsnm_libSideW`）・詳細表示の列の幅（`max`・`bsnm_libFont`）。
- アセット（`asset/*.nlmclip`・editor-app.js の `saveClipToAsset`・`scanAssetLibrary`・`placeClipLine`・一覧の絵と個数は `js/media/asset-view.js`・serve.py の `/__asset/*`）— クリップの中身を残し、MEDIA から別の所へ置く。
  - 決まり: 読む時は `assetContentOf` を通す（ファイル由来）。長さは保存したまま置く（丸めるとトリムで隠した物が出る）。
  - 決まり: 画面からは asset/ からの相対パス（`_fileRel`）で送り、serve.py は `_asset_file` を通す（ファイル名だけで消すと、別のフォルダの同じ名前の物が消える）。
  - 決まり: 入るレーンは `assetDropLane` だけで決める（置く前の絵と置く所が同じ関数。落としたレーン→上の一番近い空き→一番上に足す＝利用者の決定）。
  - メモにある事: ファイルの形・残さない物（色・リンク・元の曲の印）・一覧の読み直し・小さな絵と個数・名前と番号・入るレーン・保存の知らせ・削除の確認・空の時の案内・見本を写す時。
- テスト（素材は `tools/fixtures/media_lib/`）
  - 決まり: テストのサーバーは `NLM_NO_NET=1`（ネットへ出ない）・`NLM_PLAYDATA`（本物のプレイ記録を読まない）で動かす。記録はテストのデータフォルダの `config/library.json` に書く。
  - 決まり: テストの中で `import serve` するのはエディタを用意した後（前だと手元の `config/` を触る）。

### REPLAY の窓
→ 詳しくは `docs/開発メモ/REPLAY.md`（利用者と決めた形・BL のリプレイアプリの写し・裏側・別のオリジンの viewer・inspector を付けない訳・伝言・同期・ホイールのズーム・点数を重ねる・テンポパートのある譜面の直し・テスト）

- `js/replay/replay-pane.js`（見た目は `css/replay.css`）— 左上の窓の3つ目（MEDIA → PREVIEW → REPLAY・`setPvMode`/`PV_MODES`）の一覧⇄再生と、NLM との同期。editor-app.js の `rp…` と組む。
  - 決まり: 一覧は今の曲の、NLM から書き出した版のリプレイだけ。控えの無い版は灰色で「再生できません」と出すだけ（BeatSaver から取らない・リプレイの記録から組み立てない）。
  - 決まり: ズームは窓の上のホイールだけ（［−］［＋］・窓いっぱいは作らない）。JD はそろえない。
  - 決まり: 時計はリプレイ側の1つ。リプレイの秒＝`beatToTimeTM(拍)`（無音追加・Music の配置を足し引きしない）。
  - 決まり: 再生の経路（曲の音・通過音・メトロノーム・打点の試聴＝`onsetClickClock`）を足したら、`rpLink` の間は鳴らさない。
  - 決まり: REPLAY から離れる・一覧へ戻る・新規／開くではリプレイを止めて外す（そういう経路を足したら同じく・つないだまま残さない）。
  - 決まり: 窓の中を押した後は入力が窓へ行く。NLM へ届くのは bridge.js が渡す Tab と Ctrl の組み合わせだけ（`rpKeyFromViewer`）。
  - 決まり: 左上の窓の見出し（`setPvModeLabel`）の幅を変えたら、MEDIA の見出しの行（`tests/e2e_nle/test_media_library_ui.py` の幅の決まり）も見る。
  - メモにある事: 利用者と決めた形・伝言・同期（`bsnm_rpSync`）。
- `js/replay/replay-marks.js` — 点数を重ねる計算（DOM を使わない）。描くのは editor-app.js の `rpMarks…`・`drawReplayMarks`・`rpRing…`。
  - 決まり: 点の段と色は BL のリプレイアプリと同じにする（利用者の決定）。写しを上げたら `test_tiers_match_bl_viewer` で突き合わせ、違えば `CUT_TIERS`・`RP_COL` を直す。
  - 決まり: 数字の帯に印を足す時は、審査の指摘の ▼ と両方ある時の2段の高さに気を付ける。
  - 決まり: 描画の途中で物ごとに全部の出来事をなめない。
  - メモにある事: 点数を重ねる（`bsnm_rpMarks`・合わせ方・NLE と 3D の印）。
- `js/replay/replay-keep.js` — 書き出すたびに、書き出しの控え（Info.dat・難易度の .dat・カバー・song.egg）を裏側へ送る。
  - 決まり: 控えは書き出し先から読み直して送る（hash をバイトまで合わせる）。
- `replays.py`（`ReplayStore`・viewer）・`bsor.py`（.bsor を読む）— 裏側。serve.py の `/__replay/*`・app.py の `replay_pick_folder` から使う。
  - 決まり: リプレイのフォルダはダイアログで選んだ物だけ記録し、読むだけ。JS から場所・パスを渡す口を作らない（id はサーバーが付ける）。
  - 決まり: viewer は別のオリジン `http://localhost:<本体の番号＋20>`（`::1` と `127.0.0.1` の両方で待つ）で GET だけ出し、本体の画面・合言葉に触れさせない（[::1] は editor.html の CSP に書けない）。
  - 決まり: 拍 0 の BPM は写しを直さず `replays._viewer_dat` で足す。書き出しの形を変えた・写しを上げた時は `test_replay_real_tempo_not_from_zero`・`test_map_zip_tempo_from_zero` を見直す。
  - メモにある事: リプレイのフォルダ・「この曲」・書き出しの控え・viewer・テンポパートのある譜面の直し。
- `replay-viewer/blreplay/`（BL のリプレイアプリの写し）・`replay-viewer/bridge.js`（伝言の受け手・ホイールのズーム）・`tools/blreplay_fetch.py`（写す・確かめる）。
  - 決まり: 写しに手を入れない。直しは `tools/blreplay_fetch.py` の PATCHES だけ（写し直しも同じ道具・`--check` で指紋を確かめる）。
  - 決まり: A-Frame の inspector を付けない（`no_inspector` が止める）。写しを上げる時は、外からスクリプトを読む道がほかに足されていないかも見る（viewer の CSP では締めない＝写した物の側で外す）。
  - 決まり: 写しの行の終わりを `.gitattributes` で変えない・`.gitignore` の `build/`・`*.mp3` の例外を消さない。
  - 決まり: `nlm.spec` の datas に `replay-viewer/` を入れる（無いと組み立てが止まる＝わざと）。
  - 決まり: 伝言（`nlm:'blr'`）は相手の窓とオリジンを確かめ、送る先も決める。
  - 決まり: 写しを上げたら bridge.js の冒頭の「見直す所」を見る。
  - メモにある事: BL のリプレイアプリの写し・inspector を付けない訳・伝言・ホイールのズーム・WebView2 で確かめたこと。
- テスト（合成のリプレイ・控えは `tests/_lib/replay_fixture.py`・偽の窓は `tests/_lib/replay_helpers.py`）
  - 決まり: テストのサーバーは `NLM_REPLAYS`＝一時フォルダで動かす（利用者の本物を読まない・あれば自動の検出をしない）。
  - 決まり: 合成の譜面の .dat にも `basicBeatmapEvents` 等の項目を入れる（無いと BL のアプリが曲を読まない）。

### ChroMapper モード
→ 詳しくは `docs/開発メモ/ChroMapperモード.md`（決めた事・設定の形・キーの移し先・マウスとホイール・飛ぶカメラ・動きの違い・起動の時の画面・入れていない操作・exe で確かめる事）

- 操作のモード（`opMode`・`setOpMode`・`js/input/op-mode.js`）— 環境設定で NLM オリジナルモード⇔ChroMapper モード。割り当て・早見表＝`cm-keys.js`、入力＝`cm-input.js`、計算＝`dir-keys.js`・`obj-flip.js`・`fly-cam.js`、画面＝`op-dialogs.js`、中身＝editor-app.js の `cm…`。
  - 決まり: NLM オリジナルモードの操作を変えない（利用者の決定）。モードで変える所は `opMode==='cm'` の時だけ通る形にする。
  - 決まり: モードごとに覚える設定は `opGet`／`opSet` を通し（`PER_MODE`＝末尾 `Cm` のキー）、初めの値は `opDefault` の表で決める。直に `localStorage` を見ない。
  - 決まり: `bsnm_opMode` を `config/settings.default.json` に入れない（無い＝まだ聞いていない）。
  - 決まり: 操作（`ACTIONS`）を足したら `CM_KEYS` にも足す（ChroMapper モードだけの物は `def:null`・打点モードのキーも）。重なりの警告は両モードとも 0 件に保つ（`test_op_binds`）。
  - 決まり: 分割・時間の移動は NLM と同じ `setSnap`・`stepBeat`・`placeSnap` を通す（分割「打点」も効く・A/B に覚えるのは数字の分割だけ）。
  - 決まり: 選んだ物を動かす操作を足したら `moveHeld`（ギズモと共通）を通す。
  - 決まり: 飛ぶカメラにポインターロックを使わない（WebView2 で知らせの帯が出る）。
  - 決まり: 案内の文にキーの名前を直に書かない（`{key}` の穴と `data-hk`・`hkStr`）。

### メニューと表示言語
→ 詳しくは `docs/開発メモ/メニューと表示言語.md`（ショートカットと早見表・メニューバー・ヘルプと「NLM について」・訳の仕組み・言語パック・訳の確かめの道具・訳の PR の受け付け・翻訳の互換）

- ショートカット（editor-app.js の `ACTIONS`・`hit(e,id)`・早見表の `KEYS_COMMON` ほか）— キーの割り当て（ショートカット編集で変えられる）と、画面に浮かぶ早見表。
  - 決まり: キーのショートカットは `ACTIONS` に定義し、keydown では `hit(e,id)` で判定する（割り当てを変えられるように）。前の版の後に足す操作は `late:true`（利用者がそのキーをもう使っていれば譲る）。
  - 決まり: ショートカットを足したら早見表（`KEYS_*`・ChroMapper モードの `CM_SHEET_*`）にも `{id}` の形で足す（`keyText` が今のキーに置き換える）。
  - 決まり: 決め打ちのキーは素の時だけ（`mod`）。`hit` より前に「修飾キー付きなら return」を置かない（修飾キー付きの割り当てが効かなくなる）。
  - 決まり: 早見表に出すキー名は `escHtml` を通す（`bsnm_keymap` 由来）。
  - 決まり: 画面全体を覆う画面を足したら、開いている間のキーを裏へ渡さない（確認の画面は capture で `stopPropagation`・環境設定は `settingsKey`＝Esc で閉じる・再生のキーは止めるだけ）。
  - 決まり: 右下の共通の早見表に行を足したら、画面テストで下にはみ出さないか確かめる（3D ビューの高さぎりぎり）。
  - 決まり: LIGHTING の 3D の上では数字キーで難易度を変えない（1/2/3＝色 `lightCol1〜3`・4/5 は何もしない・利用者と決めた）。
  - メモにある事: 早見表の題名とたたみ方・モード表示の「［TAB］ 次の画面名」（`.mlNext`）のクリック。
- メニューバー（editor.html の `.mbWrap`・editor-app.js の `openMenu`・`syncMenu`・`runMenuAct`）— ファイル／譜面作り／確かめる／審査／環境設定／ヘルプ。開く時に `syncMenu` が今の状態へ合わせる。
  - 決まり: メニューに項目を足したら `runMenuAct` に足し、テストの `ITEMS`（`tests/e2e_misc/test_menus.py`）も直す。
  - 決まり: 項目のキーの表示は決め打ちで書かず `data-key` にする（ACTIONS の今の割り当てを出す）。
  - 決まり: 「環境設定」（`#mbSettings`）も押すと下に開く形のまま（利用者の要望）。テストで設定を開く時は見出し→項目の 2 回（`misc_helpers.open_prefs`）。
  - 決まり: テストでメニューの項目を押す時は `ed.menu_head(act)` と `cdp.MENU_ITEM`（`file_menu(ed, act)` はどのメニューの項目も押せる）。
  - 決まり: メニューバーの並びを変えたら、`README.en.md`・`docs/tutorial.en.md`・`はじめにお読みください.txt` の「言語 / Language」の位置の案内も直す。
- ヘルプ（serve.py の `/__help/open`・`/__help/openFile`・`js/help/about-dialog.js`・`css/help.css`）— ヘルプのページ・ライセンスの文書を開く・「NLM について」の画面。
  - 決まり: JS から送るのは名前（`HELP_DOCS`・`HELP_FILES` のキー）と言語だけにする（URL・パスは serve.py に固定）。
  - 決まり: 「NLM について」の著作権の行は LICENSE の冒頭と同じにする。
  - 決まり: テストのサーバーは `NLM_NO_OPEN=1` で実際には開かない（開く物は応答の `opened` で見る）。
- 表示言語（`lang/ja.json`・`lang/en.json`・`t()`/`tf()`・`data-i18n` 系・`m:` キー）— 日本語・英語と言語パック。訳の仕組みは 5 つ。
  - 決まり: 新しい文言は日本語を直書きせず、`lang/ja.json` と `lang/en.json` の両方にキーを足す。使わなくなったキーは消し、コードの予備の文は ja.json と同じにする。
  - 決まり: メッセージ（`stat()`/`showErr()`）の日本語を直したら `en.json` の `m:` キーも直す。
  - 決まり: 一度だけ組み立てる画面に文言を入れる時は `data-i18n` 系を付ける（言語を切り替えても前の言語のまま残る）。
  - 決まり: 画面・ダイアログを足したら `english_ui_helpers.tour()` にも足す（訳し漏れの点検）。
  - 決まり: serve.py のエラーは文言でなく種類（例 `exists`）で返し、JS が訳す。
  - 決まり: 日本語の文を直した・キーを足したら英語を確かめて `tools/i18n/langcheck.py --mark-checked <キー>`（残ると rules が落ちる）。
  - メモにある事: 訳の仕組み 5 つ・訳し漏れの見つけ方・ダイアログの種類名・langcheck の落とす物。
- 言語パック（`langpack.py`・serve.py の `/__lang/*`・`js/i18n-boot.js`・`js/i18n/langpack-dialog.js`）— 言語は `NLM_LANG`→`bsnm_lang`→ Windows の表示言語。利用者のパック（exe 隣の `lang/`）を同梱に重ねる。
  - 決まり: 同梱の訳を利用者の場所へ写さない（読む時に重ねる）。前の版の写しの文が `lang/history/released.json` にあれば使わない。
  - 決まり: 公開済みの訳の文を同じキーのまま直したら `tools/lang_history.py` で表を作り直してコミットする（langcheck・`make_release.py` が止める）。
  - 決まり: パックを読む決まりは `langpack.py` の 1 か所（訳の PR の確かめ `tools/i18n/packcheck.py` も読む）。キーの字の種類は問わない（`m:` は日本語の文）。
  - 決まり: パック由来の字（名前・作者）は textContent で出す。ページの無い言語（ヘルプ・変更履歴・更新）は英語にする（`helpLang`・`_ja_en`）。
  - 決まり: テストは「自動」を日本語に固定する（`NLM_OS_LANG=ja`）。`NLM_LANG` はテストに入れない（設定より先に効く）。
  - 決まり: 新しい設定項目（`bsnm_*`）は「キーが無い＝初期値」で動くように書く（旧 settings.json はあるキーだけ流し込む）。
  - 決まり: 訳の PR の決まり（`CONTRIBUTING.md` の日英・割合は packcheck の `NEW_MIN`）を変えたら両方の節とテストも直す。
  - メモにある事: 利用者と決めた事・重ね方・守りとキーの形・受け口・画面・最初の画面の前に訳す・exe で確かめた事・訳の PR の受け付け。

### ビルドと配布
→ 詳しくは `docs/開発メモ/ビルドと配布.md`（venv と Python の版・配布フォルダへの反映・版番号・ライセンス表示と LGPL・ffmpeg・Mark of the Web・本体とプラグインの更新・git の管理の範囲・公開の検査と手順）

- 開発用の venv（`.venv-build/`・Python 3.14）— ビルドと exe に同梱する部品を入れる。`.venv/` は tools のテンポ解析用でビルドには使わない。
  - 決まり: Python を 3.16 以降へ上げる前に pythonnet の対応を、3.15 でも解析の部品（numba・llvmlite 等）の対応と結果の見比べ（`tools/README.md`「librosa の版を上げる時」）を確かめる。
- `nlm.spec` — PyInstaller の組み立て（`dist/NonLinearMapper/` に exe＋`_internal/`）。
  - 決まり: `console=True` と app.py の `webview.start(debug=True)` は診断の時だけ（普段は両方無効でビルド）。
  - 決まり: 新しい .py を足したら `nlm.spec` の datas と hiddenimports に足す（serve.py が実行時に import する・無いと exe だけ起動に失敗する）。
- 配布フォルダへの反映 — 自動更新は `app_update.py` の `REPLACE_ITEMS`（exe・`_internal/`・案内文・ライセンス）だけ、`tools/build_and_deploy.py` は手元の配布フォルダ（例 `NLM-app/`）の exe と `_internal/` だけを入れ替える。
  - 決まり: `asset/`・`config/`・`lang/`（言語パック）・`plugins/`・`replays/`・`backup/`（プロジェクトの控え）はどちらでも上書きしない（利用者のデータ・`_data_root()`）。上書きの前に古い exe と `_internal` を退避する。
  - 決まり: 配布の zip は `dist/NonLinearMapper/` から作る（`NLM-app/` には自分の設定が入っている）。
- 版番号（`js/constants.js` の `APP_VERSION`）— 利用者向けの版の唯一の定義元（exe の窓の題名は app.py の `_app_version()` がこの行を正規表現で読む）。
  - 決まり: リリースではここを書き換え、GitHub のタグ・リリース名・配布 zip の名前（`NonLinearMapper-<版>.zip`）と揃える。
- 第三者のライセンス表示（`LICENSE`・`THIRD_PARTY_NOTICES.txt`）— `nlm.spec` が exe の隣へ写し、自動更新でも入れ替える（`app_update.py` の `REPLACE_ITEMS`）。
  - 決まり: 部品を足した・版を上げた時は、ビルドした `_internal` の実際の中身（DLL・dist-info・埋め込みモジュール）で THIRD_PARTY_NOTICES.txt を直す（pip の一覧で決めない）。
  - 決まり: LGPL の部品のソースは 1 つの zip（`LGPL-library-sources-<版>.zip`・`make_release.py` が `release-assets/lgpl-src/` から作る）でリリースに添付する。
  - 決まり: soundfile・soxr の版を上げたら、ソースを取り直し `release-assets/lgpl-src/SOURCES.txt` と THIRD_PARTY_NOTICES.txt の付録C を書き直す。
  - メモにある事: LGPL の部品の版とパッチの決め方・`--lgpl-only`・`build_and_deploy.py` が写さない物。
- ffmpeg（PATH 上・`winget install Gyan.FFmpeg`）— song.egg の変換に要る。
  - 決まり: 無い時は無言で失敗させず、入れ方を案内する。
- Mark of the Web 対策（app.py の `_unblock_dist_folder()`）— `_internal` の下のファイルから Zone.Identifier を消す。
  - 決まり: `main()` の先頭・`import webview` より前で呼ぶ（残ると .NET が DLL を拒み起動に失敗）。
- 本体の自動更新（`app_update.py`・serve.py の `/__update/*`・`js/update/update-dialog.js`・`css/update.css`）— 最新リリースの `update.json` を読み、確認・照合・差し替えをする。
  - 決まり: 起動時の確認は exe 版だけ・`bsnm_updateCheck` で止められる・通信の失敗は黙って無視。「更新しない」の版（`bsnm_updateSkip`）は起動時だけ出さない（「更新を確認…」からは出す）。
  - 決まり: 変更点は README ではなく `CHANGELOG.md`/`CHANGELOG.en.md` に日英両方で書く（行頭の太字が更新のお知らせ・日英で版の並びや見出しの数が違うと make_release が止まる）。
  - 決まり: `README.md`/`README.en.md` は片方を直したらもう片方も。GitHub のリリースノートも日英併記（日本語の後ろに `## English`）。
  - 決まり: 差し替えの引数（`--apply-update --target --pid --lang`）・update.json の形式（`FORMAT`）・zip の中身の形は版をまたぐ約束。形式を変える時は `FORMAT` を上げる。
  - 決まり: 別の PyInstaller 製 exe を起動する時は `_env_for_child()` を通す（子が正しく起動しない）。
  - 決まり: 差し替え役として起動された時は `main()` の先頭で抜ける（画面・サーバー・関連付けの登録をしない）。
  - 決まり: 取得先の URL は `app_update.py` に固定。JS から受け取るのは言語と、更新内容を開く版番号だけ。
  - メモにある事: 差し替えの流れ（`_update/new/`・`_previous_<版>/`）・update.json の中身。
- 取り込み済みのプラグインの更新の知らせ（`update-dialog.js` の `autoCheck`・`installUpdater` の `plugins`）— 本体の確認に続けて、難易度を測る・AutoModder を 1 つずつ確かめる。
  - 決まり: 取り込んでいないプラグインは check しない（GitHub へ行かない）。条件は本体と同じ（exe 版・`bsnm_updateCheck`）。
  - 決まり: 「更新しない」はプラグインごと（`bsnm_rtUpdSkip`/`bsnm_amUpdSkip`）。「詳しく見る」は版の形を確かめ、URL は固定（`open_notes`）。画面は 1 つずつ（`flow`・本体が先）。
  - 決まり: テストでは起動時の確認を読み込みの前に差す（`tests/_lib/plugin_update_helpers.py` の `pu_on_load`/`pu_off`）。
  - メモにある事: 更新内容（manifest.json の `notes`・`_clean_notes`）・公開済みの版の文の直し方（`build.py notes`）・ヘルプの「更新を確認…」・テスト。
- 公開の検査（`tools/public_check.py`・許す一覧 `tools/public_check_allow.json`）— 公開される中身（git が管理する物は全部）に PC の中の場所・ユーザー名・サーバーの場所・鍵などが無いかを探す（`rules`・`make_release.py`・`make_public.py` が流して止まる）。
  - 決まり: 探す値そのもの（ユーザー名・ホスト名・メール等）を、道具・許す一覧・テスト・文書に書かない（どれも公開される）。足す言葉は git の管理外の `tools/public_check.local.txt` へ。
  - 決まり: 許す一覧に入れるのは、中身を読んで公開して困らないと言い切れる物だけ（理由つき・迷う物は入れずに利用者に聞く）。
  - 決まり: `.claude/` は `rules/` だけを管理する（`.gitignore` の `.claude/*`・`!.claude/rules/` を変えない）。
  - 決まり: 道具が通っても終わりにしない。GitHub へ出す前に 1 回、前の公開から変わったファイル（画像は絵として）とリリースノート・告知文を AI が読んで確かめる（`tools/README.md`「公開の前の確認」・普段はしない＝利用者の決定）。
  - メモにある事: 作った時の経緯（探す物・見つからない物の一覧は `tools/README.md`「公開の検査」）。
- 公開のコミット（`tools/make_public.py`）— master の木から public に「<版> 公開」とタグを作る（GitHub が先なら取り込み忘れを止めてその上に）。
  - 決まり: 手で `git commit-tree` しない。GitHub で訳の PR をマージした後は `git fetch github`→ master へ取り込んでから作る（`tools/README.md`「訳の PR を取り込む手順」）。

## よく使うコマンド

テストの流し方は上の「テスト」。ここは領域ごとによく使う物（詳しい使い方は `tools/README.md`）。

- 曲の解析:
  - `.venv-build/Scripts/python.exe tools/tempo_leadin.py <音源>` — BPM と無音追加の提案を出す。
  - `.venv-build/Scripts/python.exe tools/analyze_structure.py <音源> --nlmf <プロジェクト.nlmf>` — 構成の解析の報告（HTML）と答え合わせ。
  - `.venv-build/Scripts/python.exe tools/make_guide_shots.py` — 案内の画像を日英とも撮る。
- メニューと表示言語:
  - `.venv-build/Scripts/python.exe tools/lang_history.py` — 公開した版の訳の表 `lang/history/released.json` を作り直す。
  - `.venv-build/Scripts/python.exe tools/run_tests.py e2e_misc/test_english_ui.py` — 英語の画面の訳し漏れを探す（全文は `test-out/english_ui.txt`）。
  - `.venv-build/Scripts/python.exe tools/make_tutorial_shots.py --en`（`make_advanced_shots.py --en` も）— 英語版のチュートリアルの画像を撮る。
- ビルドと配布:
  - `.venv-build/Scripts/python.exe tools/build_and_deploy.py` — ビルドして配布フォルダへ反映する。
  - `.venv-build/Scripts/python.exe -m PyInstaller --noconfirm --clean nlm.spec` — ビルドだけ（`dist/NonLinearMapper/`）。
  - `.venv-build/Scripts/python.exe tools/make_release.py` — リリースに添付する zip・update.json・LGPL のソースの zip を作る。
