# Making a language pack

This guide explains how to translate the screens of Non-Linear Mapper (NLM), Oz-Co2 edition, into another language. If you are a
translator, this page is all you need to make and share a language pack. You do not need to modify or redistribute the app.
日本語: [language-packs.md](language-packs.md)

The app includes Japanese (the default) and English. Other languages become available when you install a language pack made as
described here.

## 1. What a language pack is

- **A single flat JSON file.** Its content is one level of `{"key": "translated text", …}` (no nesting). Use UTF-8.
- **The file name is the language code**: `<code>.json` (e.g. `ko.json`, `zh-Hant.json`, `pt-BR.json`). The code may use letters,
  digits, `-` and `_` (up to 32 characters).
- Each key is a fixed name for one text on the screen (e.g. `menu.settings` = "Preferences" in the menu bar). Keep the app's keys as
  they are and translate only the values.

```json
{
 "lang.name": "한국어",
 "lang.author": "your name",
 "lang.for": "v2.3.0-oz",
 "menu.settings": "(translation of “Preferences”)",
 "m:曲を読み込みました": "(translation of “Song loaded”)"
}
```

## 2. Export a template (the list of texts to translate)

The app writes out a "template" that lists every text to translate.

1. In the menu bar, click **Preferences** → **Preferences…**, and on the first tab click **Language packs…** in the
   **言語 / Language** row.
2. In the window that opens, click **Export template**.
3. `template.<code>.json` is written to the pack folder (see "Where packs are kept" in section 5). The code is the current screen
   language (e.g. `template.en.json` when the screen is in English). **Open pack folder** opens that folder.

The template has the same form as a language pack.

- Right before each key there is a note line `"//<key>": "ja: <Japanese> ｜ en: <English>"` (Japanese and English samples).
- The values are the translations of the current screen language. Exported from the Japanese screen, the values are empty; exported
  from the English screen, they contain the English text. Replace them with your translation. If you leave untranslated values
  empty, the "translated" count in the list stays accurate.
- `lang.for` contains the version of the app that wrote the template.
- `//about` and `//howto` at the top are explanatory notes.

When you are done, rename the file to `<code>.json` (e.g. `ko.json`). A name with two dots such as `template.ko.json` is not read
as a language pack.

If you prefer the source, the repository's [`lang/en.json`](../lang/en.json) (English) and [`lang/ja.json`](../lang/ja.json)
(Japanese) are also available.

## 3. Rules for writing a pack

### Reserved keys

| Key | Content |
|---|---|
| `lang.name` | The language name shown in the list, written in that language (e.g. `한국어`). If missing, the code is shown. |
| `lang.author` | The author's name (the "Author" column in the list). |
| `lang.for` | The app version the pack was made for (the "For version" column in the list). |

These three are not counted as translations.

### Values

- Keys starting with `//` are notes and are not read.
- An empty value `""` means "not translated" (another language's text is shown, in the order of section 4).
- Values must be strings. Numbers, arrays and objects are skipped.
- **Values containing `<` are discarded** (skipped), because some texts go into the screen's HTML. Use `( )`, quotation marks and so on
  when you need brackets.
- Values containing control characters other than line breaks and tabs are skipped too.
- A value can be up to 4000 characters and a file up to 4 MB. Longer values are skipped, and larger files are not read.
- The number of skipped values appears in the list as "n unusable translations skipped".

### Keys

- Use the keys of the template as they are. Keys that the app does not have are not counted or used.
- Besides names such as `menu.settings`, NLM has **keys that are Japanese text themselves**: `m:` (messages shown at the bottom of the
  screen), `sk:` and `skk:` (the shortcut lists floating on the screen). Keep these keys unchanged too and translate only the values
  (keys are never shown on the screen).

### Placeholders `{name}`

Parts enclosed in `{ }`, such as `{n}`, `{name}` or `{err}`, are "placeholders" where the app inserts a number or a name. Placeholders
such as `{noteArc}` in the shortcut lists are replaced with the current key assignment.

- Keep each placeholder in your translation without changing the name inside. You may move it to fit your language's word order.
- If you remove a placeholder, the number or name that belongs there will not appear on the screen. A placeholder name the app does
  not know is shown as the literal `{…}` text.

We recommend leaving names such as Non-Linear Mapper, NLM, Beat Saber, BeatLeader, BeatSaver and Chroma untranslated.

## 4. How untranslated texts are shown

For a text that the selected language's pack does not have (missing key, empty value or skipped value), the app looks in this order
and shows the first one it finds:

1. The pack for the selected language
2. English (the English included with the app; if you put an `en.json` in the pack folder, that comes first)
3. Japanese (the app's original text)

In other words, untranslated texts are shown in English. The help pages, the changelog and update notices exist only in Japanese and
English, so with other languages the English ones are opened.

## 5. Installing and choosing a pack

1. In the **Language packs…** window of **言語 / Language**, click **Install language pack…** and choose the pack's JSON file.
2. When it is installed, the app reports "Installed “name” (code): n of m texts translated." and asks "Switch to this language?".
   Click **Switch** to show the screen in that language (you do not need to restart the app).
3. To switch later, choose the language in the **言語 / Language** list. Languages with untranslated texts appear as "name (n/m)".

- "Auto (Windows display language: …)" only chooses Japanese or English (Japanese on Japanese Windows, otherwise English). Choose an
  installed language yourself.
- Installing a pack with the same code replaces the previous pack.
- If the app says "It contains no translations for this app", the keys do not match the app's keys (check the key names).
- If you delete the pack of the selected language from the pack folder, the app goes back to the same language as "Auto".

### Where packs are kept (the pack folder)

Installed packs are copied to the app's **pack folder**. **Open pack folder** opens it.

- The pack folder is the `lang` folder in the same folder as `NonLinearMapper.exe`. It is kept when the app is updated.
- Templates (`template.<code>.json`) are written here too.
- You may edit the files in the pack folder directly. Changes take effect when you choose the language again or restart the app.
- If you put `en.json` or `ja.json` in the pack folder, you can reword the app's built-in English or Japanese texts key by key.

## 6. When the app is updated

- A new version may add texts (keys) or change keys. Texts whose keys are missing from your pack are shown in English (section 4).
  Keys that the app no longer has are simply not used and do no harm.
- The "Translated / total" column of the language pack list shows how much is left.
- To find what is missing: switch to your language and click **Export template**. The template contains your current translations,
  and the texts not yet translated have empty values. Translate the empty ones, rename the file to `<code>.json` and install it again
  (`lang.for` is the version that wrote the template).

## 7. Sharing a pack

- **You only need to share one JSON file.** People install it with **Install language pack…**. You do not need to modify or
  redistribute the app.
- The app never downloads language packs from the internet by itself. Tell people where to get your file (your own page and so on).
- If you want your pack bundled with the official app, open a pull request on the official repository
  (https://github.com/Oz-Co-two/nlm-oz-co2 ). The rules (which files you may change, the automatic check, at least 80% translated for a
  new language, and the list of translators TRANSLATORS.md) are in [CONTRIBUTING.md](../CONTRIBUTING.md#english).
