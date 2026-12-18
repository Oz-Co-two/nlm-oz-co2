# 訳（言語パック）の送り方

English: [下へ（English below）](#english)

Non-Linear Mapper（NLM）Oz-Co2版の訳を、公式のアプリに入れたい人のための決まりです。日本語の文が正で、後ろの English はその訳です。

小さな個人のプロジェクトなので、訳の中身を確かめたり、相談に乗ったりする余裕がありません。その代わり、決まりを機械的にして、
自動の確かめが通った物はそのまま入れます。

## 1. 出し方

1. このリポジトリをフォークします。
2. `lang/<記号>.json` を足すか直します。作り方は [docs/language-packs.md](docs/language-packs.md) にあります。ひな形（訳す文の一覧）は、アプリのメニューバーの「環境設定」→「環境設定…」の「言語 / Language」の［言語パック…］→［ひな形を書き出す］で作れます。
3. 初めての人は、[TRANSLATORS.md](TRANSLATORS.md) に自分の行を足します。
4. Pull Request を出します（説明は英語か日本語）。自動の確かめ（Language pack check）が動きます。落ちたら、記録の `FAIL` の行を見て直し、もう一度 push します。初めての人の Pull Request は、確かめが動くまで少し待つことがあります（GitHub の決まり）。
5. 確かめが通っていて、変えたのが下の 2. のファイルだけなら、そのままマージします。マージした訳は、次の版のアプリに同梱されます。それまでは、JSON を自分で配って、アプリの［言語パックをインストール…］で入れてもらえます。

Pull Request にぶつかり（conflict）があると、確かめは動きません。TRANSLATORS.md の行は言語の記号の順に並べてください。

## 2. 1 つの Pull Request で変えてよい物

- `lang/<記号>.json`（いくつでも）と `TRANSLATORS.md` だけです。ほかのファイル（`lang/` の下のフォルダの中の物も）が混ざった Pull Request は、訳の Pull Request として扱いません。
- 新しい言語は、画面の文の 80% 以上を訳してから出してください（訳していない文は英語で出ます）。もうある言語の更新は、割合を問いません。
- 日本語はこのアプリの開発の元の言語なので、`lang/ja.json` は作者（Oz-Co2）が作ります。Pull Request では直しません（日本語の文の誤りは Issue へ）。

## 3. 自動の確かめが見る事

手元でも `python tools/i18n/packcheck.py lang/<記号>.json` で同じ確かめができます（Python だけで動きます）。

- ファイルの名前が `<記号>.json`（英数字と `-`・`_`、32 字まで）で、ふつうのファイル（シンボリックリンクでない）。`ja` と `template.*` は使えません。
- UTF-8 の JSON で、平ら（`{"キー": "文"}` の 1 段）。同じキーが 2 回無い。4MB まで。
- `lang.name`（その言語の字で書いた言語の名前）・`lang.author`（訳した人の名前だけ・リンクは TRANSLATORS.md へ）・`lang.for`（合わせたアプリの版）がある。
- 値は文字列で、`<` と制御文字（改行・タブのほか）を含まず、4000 字まで。キーはアプリの物のまま（`m:曲を読み込みました` のような日本語のキーも、そのまま残します）。
- 穴 `{name}` が、元の文（日本語か英語）と同じ。
- 元の文に無い URL（`http://`・`https://`・`www.`）が無い。
- 新しい言語は、80% 以上を訳している。
- アプリに無いキーは落としませんが、使われません（記録に注意として出ます）。
- `TRANSLATORS.md` は、表の行を足す・直すだけ（表の外の文は 1 字も変えない・行を消さない・列の数は見出しと同じ・`<` と画像は使えない・同じ記号の行を 2 つ作らない）。

## 4. こちらがしない事

- 訳の中身の正しさは確かめません（持ち主はその言語を読めません）。訳は訳した人に任せます。
- 訳し方について、質問や直しのお願いをしません。
- 返事や、取り込む時期を約束しません。
- 確かめが落ちたまま 30 日たった Pull Request は、閉じることがあります。
- 理由を説明せずに入れないことがあります（宣伝・関係の無い文・人を傷つける言葉など）。

## 5. 同じ言語を別の人が直す時

- 確かめが通れば、ほかと同じようにマージします。
- Pull Request の説明で、TRANSLATORS.md のその言語の人に @ で知らせてください。訳し方の相談は、訳す人どうしでお願いします（持ち主は間に入りません）。

## 6. 入れてはいけない物

- 元の文に無い URL・宣伝・アプリと関係の無い文・人を傷つける言葉。

## 7. ライセンス

- Pull Request を出した時点で、その訳をアプリと同じライセンス（GPLv3・[LICENSE](LICENSE)）で配ることに同意したものとします。著作権は訳した人のままです。
- 自分で訳した物か、配ってよい物だけを送ってください。機械翻訳を使った時は、自分で見直してから送ってください。

## 8. 貢献の示し方

- アプリの言語パックの一覧の「作者」の列（パックの `lang.author`。何人かなら「A, B」）。
- [TRANSLATORS.md](TRANSLATORS.md) の一覧（名前はハンドルで構いません。リンクは任意で、自分で書きます）。
- 新しい言語が入った版の変更履歴とリリースノート。
- GitHub の貢献者の一覧（マージされた Pull Request）。

## 9. 英語（`lang/en.json`）の直し

- 誤字や不自然な言い回しの直しは、同じ形で受け付けます。
- ボタンや用語の名前を変える直しは入れません（チュートリアルと画像が同じ言葉を使っているため）。

## 10. 言語パックのほか

- コードの Pull Request や機能の要望も読みますが、返事と取り込みは約束しません。

---

# English

How to send a translation (language pack). The Japanese text above is authoritative, and this English text is a translation of it.

This is a small personal project, so there is no time to review the content of translations or to discuss them. Instead, the rules
are mechanical: a pull request that passes the automatic check is merged as it is.

## 1. How to send

1. Fork this repository.
2. Add or edit `lang/<code>.json`. How to make one: [docs/language-packs.en.md](docs/language-packs.en.md). You can get a template (the list of texts to translate) from the app: in the menu bar, "Preferences" > "Preferences…" > "言語 / Language" > "Language packs…" > "Export template".
3. If this is your first translation, add your own row to [TRANSLATORS.md](TRANSLATORS.md).
4. Open a pull request (describe it in English or Japanese). The automatic check (Language pack check) runs. If it fails, read the `FAIL` lines in the log, fix them and push again. For a first-time contributor, the check may wait a little before it runs (a GitHub rule).
5. If the check passes and you changed only the files in section 2, your pull request is merged as it is. Merged translations are bundled with the next version of the app. Until then, you can share the JSON file yourself; people install it with "Install language pack…" in the app.

If your pull request has a conflict, the check does not run. Keep the rows of TRANSLATORS.md in order of the language code.

## 2. What one pull request may change

- Only `lang/<code>.json` (any number of them) and `TRANSLATORS.md`. A pull request that also changes other files (including anything in folders under `lang/`) is not handled as a translation pull request.
- A new language needs at least 80% of the texts translated (untranslated texts are shown in English). Updates of an existing language can have any percentage.
- Japanese is the language the app is developed in, so `lang/ja.json` is made by the author (Oz-Co2). Do not edit it in a pull request (report mistakes in the Japanese text as an Issue).

## 3. What the automatic check looks at

You can run the same check yourself: `python tools/i18n/packcheck.py lang/<code>.json` (only Python is needed).

- The file name is `<code>.json` (A-Z, a-z, 0-9, `-` and `_`, up to 32 characters), and it is a regular file (not a symbolic link). `ja` and `template.*` cannot be used.
- UTF-8 JSON, flat (one level of `{"key": "text"}`). No key appears twice. Up to 4 MB.
- It has `lang.name` (the name of the language, written in that language), `lang.author` (the translators' names only; put links in TRANSLATORS.md) and `lang.for` (the app version you translated for).
- Values are strings, do not contain `<` or control characters (other than line breaks and tabs), and are up to 4000 characters. Keys are the app's keys as they are (keep keys written in Japanese, such as `m:曲を読み込みました`, unchanged).
- Placeholders `{name}` are the same as in the original text (Japanese or English).
- No URL (`http://`, `https://`, `www.`) that is not in the original text.
- A new language has at least 80% of the texts translated.
- Keys the app does not have do not fail the check, but they are not used (the log shows a note).
- In `TRANSLATORS.md`, only table rows are added or edited (keep the text outside the table exactly as it is, do not remove rows, use the same number of columns as the header, do not use `<` or images, and do not make two rows for the same code).

## 4. What we do not do

- We do not check whether a translation is correct (the maintainer cannot read your language). The translation is up to the translators.
- We do not ask questions or request changes about how something is translated.
- We do not promise replies or when a translation is included.
- A pull request whose check has been failing for 30 days may be closed.
- We may decline a pull request without giving a reason (advertising, unrelated text, hurtful words and so on).

## 5. When someone else edits the same language

- If the check passes, it is merged like any other pull request.
- In the pull request description, mention (@) the people listed for that language in TRANSLATORS.md. Please discuss translation choices among the translators (the maintainer does not step in).

## 6. What must not be included

- URLs that are not in the original text, advertising, text unrelated to the app, and hurtful words.

## 7. License

- By opening a pull request, you agree that your translation is distributed under the same license as the app (GPLv3: [LICENSE](LICENSE)). You keep the copyright of your translation.
- Send only translations you made yourself or that you are allowed to share. If you used machine translation, review it yourself before sending.

## 8. How contributions are credited

- The "Author" column of the language pack list in the app (`lang.author` in the pack; for several people, "A, B").
- The list in [TRANSLATORS.md](TRANSLATORS.md) (a handle is fine; a link is optional, and you write it yourself).
- The changelog and release notes of the version that adds a new language.
- GitHub's list of contributors (merged pull requests).

## 9. Fixes to English (`lang/en.json`)

- Fixes of typos and unnatural wording are accepted in the same way.
- Changes to the names of buttons or terms are not accepted (the tutorial and its images use the same words).

## 10. Other than language packs

- Code pull requests and feature requests are read, but replies and merging are not promised.
