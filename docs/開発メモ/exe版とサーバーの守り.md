# exe 版とサーバーの守り（開発メモ）

CLAUDE.md から移した、この領域の詳しい開発メモ（仕組み・経緯・数値・はまりどころ）。2026-12-05 に移した（移した時は文のまま・
その後の直しは git の履歴・移す前の CLAUDE.md は開発の履歴のタグ `before-claude-md-slim-20261205`＝公開版には無い）。CLAUDE.md には、ここの概要と守る決まりだけを残してある。
**この領域のコードを直す前に読む。直した時、経緯・数値・詳しい説明はここに足す**（CLAUDE.md に足すのは決まりの 1 行だけ）。

書いてある事: WebView2 と File System Access API の制約（ハンドルの失効・IndexedDB でのクラッシュ・ネイティブのパス方式）・開発用窓口（`_dbg`・`_dbgApp`）・serve.py のアクセス制御（Host・`X-NLM-Request`・合言葉）・セキュリティの約束事（`escHtml`・CSP・ファイル読み書きの許可範囲・書き込みの許可の自動化）・窓の位置と大きさ（`config/window.json`）。

文中の「上の〜」「下の〜」「〜の節」のうち同じファイルの中を指す所は、移す前の CLAUDE.md の並びでの言い方のまま（上下が今の並びと違う所がある）。
ほかのファイルの節を指す所は、ファイルの名前を添えてある（2026-12-05）。

## WebView2 / File System Access API の重大な制約（はまりどころ）

このアプリはブラウザの`File System Access API`（`showOpenFilePicker`/`showDirectoryPicker`等）に
大きく依存しているが、**pywebviewのWebView2埋め込み環境ではこのAPIに固有の制約がある**。

1. **ハンドルはセッション限定**。`FileSystemFileHandle`/`FileSystemDirectoryHandle`はJSON化できず、
   アプリを再起動する（あるいはプロジェクトを開き直す）と全て失効する。`outDirHandle`・カバー画像の
   `_coverHandles`・曲の`songNode.handle`は全て「セッション中のみ」（コード内のコメントにもその旨あり）。
2. **絶対パスは一切取得できない**。`File.name`はファイル名のみでフォルダパスを含まない。これは
   WebView2固有の制限ではなくChromiumの仕様なので、ホスト側の設定では回避できない。
3. **ハンドルをIndexedDBに保存して自動復元する手法は、このWebView2環境でネイティブクラッシュする**。
   `addRecent()`（最近使ったファイル）・`persistSongHandle()`（曲の自動復元）・`saveLibDirs()`
   （ライブラリフォルダの自動復元）が実際にこれをやっていて、**保存直後にアプリ全体が無言で
   クラッシュする不具合の直接原因だった**（2026-09-20の調査で特定・修正済み）。
   → **今後もこの手法（`FileSystemHandle`をIndexedDBや`localStorage`に保存する）は絶対に再導入しないこと。**
   通常のChrome/Edgeでは問題なく動くため、テストがブラウザ経由（`python serve.py`）だけだと再現しない。
4. **上記の代替**: 曲の自動読込だけは`pywebview`のネイティブファイルダイアログ経由に置き換えた
   （`app.py`の`Api.pick_song_file`/`read_song_file`、JSの`openSongFileNative`/`tryAutoLoadSongNative`）。
   pywebviewの`create_file_dialog`は実際の絶対パスを返すので、それを`songNode.nativePath`（文字列）
   としてプロジェクトJSONへ保存すれば、次回はダイアログ無し・IndexedDB不要で自動読込できる。
   **MEDIA のライブラリフォルダも同じ考え方で記録する**（2026-10-12。ダイアログの実パスを `config/library.json` へ。`MEDIAライブラリ.md`）。
   `saveLibDirs()` は空のまま残してある（ブラウザ版の一時的なフォルダの経路から呼ばれるため）。
   **出力フォルダ・カバー画像も同じ方式に移行済み**（2026-09-21）。`Api.pick_folder`/`pick_image_file`/`fs_*`
   （app.py）と、JSの疑似ハンドル`mkNativeDir`/`mkNativeFile`（`getDirectoryHandle`/`getFileHandle`/`createWritable`/
   `getFile`だけを実装したFileSystemHandle互換）で包むので、`exportMap`は無改修で動く。実パスは
   `infoGraph.outs[oid].outDirPath`と`cover.data.nativePath`に保存し、プロジェクトを開いた直後に
   `tryAutoRestoreNativeInputs()`が存在確認のうえダイアログ無しで自動接続する（パスが無ければ従来どおり「再接続」）。
   ただし出力フォルダは**このPCでダイアログから選んだことがあるもの**だけ（下の「ファイル読み書きの許可範囲」参照）。
   ダイアログは保存済みパスを開始位置にして開く。旧方式の`showDirectoryPicker({id})`は前回の場所を勝手に覚え、
   出力先を変えた後も古い場所で開いてしまっていた。pywebview外（`python serve.py`+ブラウザ）では従来のブラウザピッカーへ戻る。
   **プロジェクト（.nlmf）の「開く…」「名前を付けて保存…」「コピーを保存…」も exe ではネイティブのファイル選び**（2026-12-18・app.py の `pick_project_open`/`pick_project_save`）。
   落ちた後にバックアップから戻した時、元のファイルへ上書きするため（利用者の要望）。こちらは場所を JS へ渡さず、serve.py の表 `PROJECTS` にだけ入れて id を返す
   （JS は id で `/__project/*` を頼む＝`fs_*` のように JS が場所を持って渡す形にしなかった）。詳しくは `プロジェクトと保存.md`「サーバーが書く保存先」。
5. **フォルダ選択ダイアログが毎回「一つ上の階層」を表示する**のはWindows標準のフォルダ選択ダイアログの
   仕様（選んだフォルダの親フォルダを一覧表示し、目的のフォルダをクリックさせる）。
   `showDirectoryPicker({id:'...'})`のid指定で「前回の場所を覚える」までは改善できるが、
   この一手間自体はブラウザ/OS側の挙動でこちらからは変更できない。
6. **`.oChk`のような「クリックのたびに`innerHTML`で再生成される領域」にボタンを置くと、
   クリックした瞬間に自分自身が再生成されてclickイベントの発火先を失う**（`refreshOutCards()`が
   `setActiveOut()`経由でpointerdownのたびに同期的に呼ばれるため）。恒久的なボタン/inputは
   カード生成時に一度だけ作る固定要素側に置き、直接`addEventListener`すること。デリゲーション
   （祖先要素でのイベント委譲）で解決しようとしても、対象要素が既に detached なら意味がない。

## 開発用窓口とローカルサーバーのアクセス制御（2026-09-28）

- `window._dbg`（main.js・ランタイム全体）/`window._dbgApp`（editor-app.js・読み取り専用）/`_cam`/`_ctl`は
  **pywebview外かつURLに`?dev=1`の時だけ**作る（`isDevMode()`/`NLM_DEV`）。配布版に開発用の入口を残さないため。
  診断を足すなら`_dbgApp`へ（値の複製を返すだけにし、書き換え機能は持たせない）。
- 検証は`tools/cdp.py`（ヘッドレスEdge＋CDP。撮影・本物の入力・JS実行）と`tools/fixtures/`を使う。詳細は`tools/README.md`。
  決まった確認は`tests/`のテストにして`tools/run_tests.py`で回す（CLAUDE.md の「テスト」・`tests/README.md`）。
- `serve.py`はHostヘッダーがローカル名でない要求を403にし（DNSリバインディング対策・追加は`NLM_ALLOWED_HOSTS`）、
  **POSTは`X-NLM-Request: 1`ヘッダー必須**（他サイトからのCSRF対策）。**新しいPOST APIを足したら、JS側のfetchにも
  このヘッダーを付けること**（付け忘れると403で無言に失敗する）。
- **合言葉**（2026-10-11）: 上の守りはブラウザ経由の攻撃だけを防ぎ、ブラウザ以外から直接送られると通る。そこで起動ごとの
  `SESSION_TOKEN` を `X-NLM-Token` ヘッダーで求める（POST 全部と、`PUBLIC_FILES`/`PUBLIC_DIRS` 以外の GET）。
  - 画面へは URL の `#k=…`（`access_url()`）で渡し、`settings-mirror.js` の先頭が同じオリジンへの fetch/XHR に自動で付ける
    ＝JS の通信で個別に付ける必要は無い。Cookie では渡さない（127.0.0.1 の Cookie はポートを区別せず別ポートのページへ漏れる）。
  - 合言葉なしで返すのは許可リストの静的ファイル（`<script src>`・`<link>`・`<img>`・`import()` はヘッダーを付けられない）だけ。
    **画面がヘッダー無しで読み込む物を新しいフォルダに置いたら `PUBLIC_DIRS` に足す**（足さないと403）。守る場所を列挙する形に
    してはいけない（asset/ 内のジャンクション等の別名で抜けられる）。
  - Python から直接要求するツール・テストは `X-NLM-Token` を付ける（`tools/cdp.py` の `ed.token`、unit_py の `H.req` は既定で付ける）。
    `cdp.Editor.url()` は呼ぶたびに `?n=` を変える（`#` 付きの同じ URL へ移ると読み込み直さない＝テストの開き直しが効かない）。
  - `python serve.py` は起動時に合言葉付きの URL を英語で表示しブラウザで開く（`--no-browser`・`--port=`）。表示に日本語を
    入れない（日本語を表せない文字コードで出力をファイルへ回すと起動前に落ちる。test_standalone_start_message）。
- **プロジェクトの控え**（`/__backup/*`・2026-12-17）: JS から受けるのは控えの id（サーバーが付けた物＝置き場の中の名前の SHA-256）・種類・プロジェクトの名前・曲名・中身だけで、場所は受けない。
  フォルダの名前はプロジェクトの名前から作る（使えない字・装置の名前・`..` を避ける＝`_folder_of`）。本体の上限は 128MB（超えたら `_discard` で読み捨てて種類で返す）。`backup/` は静的な配信の許可リストに入れない
  （exe では本体のフォルダの外＝合言葉があっても配信されない）。残す期間は settings.json の選択肢だけを読む。詳しくは `プロジェクトと保存.md`。
- **受付待ちの列**（`_MainServer`・`_ViewerHTTP` の `request_queue_size`＝128・2026-12-17）: 既定の 5 だと、PC が混んで受付が遅れた時に、画面の読み込み（同時に 6 本・ウイルス対策ソフトの中継も重なる）が
  あふれて Windows が接続を断る（`net::ERR_CONNECTION_REFUSED`）。起動時に読む JS が 1 つでも読めないと、起動が暗い画面で止まる。テストでは「起動が 30 秒以内に終わらない」として
  たまに出ていた（`tests/README.md`「ページの読み込み・素材の取得が通信の段階で失敗する」）。測った所、列が 5 なら受け付ける前につながるのは 5 本・128 なら 128 本。
- **プロジェクトの保存先**（`/__project/*`・2026-12-18）: JS から受けるのは保存先の id（サーバーが付けた乱数）・中身・曲名・「上書きする」を選んだかだけで、場所は受けない。
  表（`PROJECTS`）に場所が入るのは、ダブルクリックで渡されたファイル・app.py のネイティブのファイル選び・落ちた回の印（`backup/.runs/` の中のサーバーが書いた物）だけ。
  印の場所はファイル由来として確かめる（`recover`＝形・長さ 4096 字まで・.nlmf/.bslm/.bsnm・`may_touch`＝UNC はこのPCで選んだ・ダブルクリックした物だけ・あるか・大きさと更新時刻）。
  画面へは名前・フォルダの名前・譜面のフォルダの中かだけを返す（前の `/__openarg` は場所も返していた＝やめた）。書く口は前の `/__openarg/save` と同じ書き方（`_write_project`）。
- `serve.py`の`translate_path`は`\`・ドライブ名・`..`を含むパスを404にする（Windowsではこれらでフォルダ外を読めてしまう）。
  フォルダ一覧（`list_directory`）は`asset/`配下だけ許可（画面の一覧は 2026-12-17 から `/__asset/list`。フォルダ一覧のページは画面からは使っていない）。

## セキュリティの約束事（2026-09-28の点検で導入）

他人から受け取るファイル（.nlmf・.nlmclip・Info.dat・翻訳ファイル）の中身は信用しない、が前提。
- **innerHTMLへ差し込む値のうちファイル由来の文字列は必ず`escHtml()`を通す**（editor-app.js冒頭）。色をSVG属性へ
  差し込む時は`safeHex()`。点検時、.nlmfの曲名(`graph.song.name`)がそのままinnerHTMLに入りスクリプトが実行できた。
  テキストだけなら`textContent`を使うのが一番安全。
- **CSP**（editor.htmlの`<meta http-equiv="Content-Security-Policy">`）: インライン`<script>`と`onclick="..."`等の
  HTML属性ハンドラは禁止（二重の守り。1つ目の約束を破っても仕込まれたスクリプトは動かない）。イベントはJSで
  `addEventListener`する。importmapだけはsha256で許可しているので、**importmapを変えたらハッシュを計算し直す**
  （改行コードで値が変わらないよう1行のまま。`base64(sha256(<script>と</script>の間の文字列))`）。
  外部サイトの読み込み・`eval`も不可（今は使っていない）。
- 翻訳ファイルの訳文に`<`が含まれていたら`loadLang()`が捨てて既定文にする（訳文もinnerHTMLに入るため）。
- **ファイル読み書きの許可範囲**（app.pyの`_NativeAccess`）: JSへ渡す`fs_*`/`read_song_file`は任意パスを受けない。
  - 書き込み: 許可済み出力フォルダの中だけ、拡張子は`_WRITE_EXTS`（.dat/.egg/.json/画像・審査の指摘の形の書き出しの .txt）だけ。
    **書き出しで新しい種類のファイルを作るようにしたら`_WRITE_EXTS`に足すこと**（足さないと`not-allowed`で失敗する）。
  - 許可済み出力フォルダ＝`pick_folder`（ネイティブのフォルダ選択ダイアログ）で選ばれたフォルダ。exe隣の
    `config/native_out_dirs.json`に保存され次回も自動接続できる。JS側から許可を足す口は作らないこと。
  - 読み込み: 音源/画像の拡張子、そのセッションでダイアログから選んだファイル、許可済み出力フォルダの中だけ。
  - ネットワーク上のパス（`\\server\share\...`）は存在確認・実体の解決だけで接続と認証（NTLM）が起きるので、`may_touch()`が字面だけで
    「このPCでダイアログから選んだファイル・許可済み出力フォルダの中」と確かめてから触る（選んだUNCは`native_out_dirs.json`の
    `unc_files`/`unc_out_dirs`に保存）。`\\?\`・`\??\`・相対パス等は受けない。**JSから来たパスに触る処理を足したら、先に`may_touch()`を通すこと。**
- **ブラウザのファイル選択で選んだファイルへの書き込みの許可**（2026-10-11・app.pyの`_auto_allow_file_rw`）: 「開く…」等で選んだファイルは読み込みの
  許可しか付かず、保存の`requestPermission({mode:'readwrite'})`で WebView2 が画面の上の端に枠の無い確認を出していた（見落としやすく、見た目・位置は変えられない）。
  exe版では`CoreWebView2.PermissionRequested`で、種類が`FileReadWrite`かつこの起動の`http://127.0.0.1:<port>`からの要求だけを、確認なしで許可する
  （`SavesInProfile=False`。他の種類・別の画面は既定の確認のまま）。対象は利用者が選んだかドラッグした物だけ＝書き出し先フォルダと同じ考え方（利用者と合意）。
  「操作から始まった要求だけ」も条件にしたかったが、WebView2 はこの種類の`IsUserInitiated`を常に False と報告する（実機で確認）ため使っていない。
  自動テスト（ブラウザ）では通らない。実機での確かめ方: exe を CDP 付きで起動し、`Input.dispatchDragEvent`でファイルをドロップして
  `getAsFileSystemHandle()`でハンドルを作り（ファイル選択画面は自動で押せないため）、`requestPermission`が確認なしで`granted`になるかを見る。

## 窓の位置と大きさ（app.py・config/window.json・2026-10-18）

CLAUDE.md の「全体構成」から移した（2026-12-09・CLAUDE.md を小さく保つため。中身は前のまま）。

- 窓の位置・大きさ・最大化は、実際に閉じる時に `config/window.json` へ残し、次に開く時に使う（play-list と同じ作り）。
- 値は pywebview の論理の値・最大化中は `RestoreBounds`・タイトルバーが今の画面に見えない位置は使わない。未保存の 3 択でキャンセルした時は残さない。
