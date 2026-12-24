# Non-Linear Mapper (NLM) — Oz-Co2 edition

A map editor for Beat Saber. It runs as a desktop app on Windows (pywebview + WebView2).

日本語: [README.md](README.md)

![The Non-Linear Mapper editor (top left: 3D preview, top right: NLE timeline, bottom: 3D note editing view)](docs/images/NLM-editor-en.png)

## What is this

This repository is a fork of **Non-Linear Mapper 0.8 beta** by [helba](https://helba.flashhub.net/nlm/).
helba kindly gave permission (in the comments on note) to publish, modify and redistribute it as this fork.

- **Original / official site**: https://helba.flashhub.net/nlm/ (Japanese)
- **Reference manual**: https://helba.flashhub.net/nlm/manual/ (Japanese)
- **Original changelog**: https://helba.flashhub.net/nlm/changelog.html (Japanese)
- **Tutorials for this fork** (with screenshots): [basic](docs/tutorial.en.md) — from loading a song to placing notes, exporting and saving /
  [advanced](docs/tutorial-advanced.en.md) — faster workflows, song analysis (tempo & structure), Edit only, linked clips, the MEDIA library, tempo, lights, the INFO screen, the checks before publishing, checking your replays and responding to ranking review notes

The English tutorials show the English UI; the Japanese tutorials ([basic](docs/tutorial.md) / [advanced](docs/tutorial-advanced.md)) show the Japanese UI.

## Highlights

- **Video-editor-style timeline (NLE)**: notes and lights are stored in clips on lanes, so you can split, copy, move and mirror whole sections of a map.
  Markers, tempo parts (BPM changes), the waveform and a spectrogram are shown on the same timeline.
- **Song analysis**: suggests the BPM and the lead-in silence (with warnings for off-beats, beat shifts and wandering tempo), and shows the song's structure
  on the NLE — sections with tentative names (Intro, Verse, Chorus, ...) and numbers, where the same number means the same content. You can rename them per number,
  export them as markers, and create empty clips from them (linked by number, using empty lanes first).
- **Placing notes on the onsets (ONSETS)**: splits the song into vocals, drums, bass and other and picks up where they sound (onsets). Choose the parts for each section,
  then jump from onset to onset with the wheel or ← / → and place notes. The component that splits songs (about 1 GB for the CPU version, about 5 GB for the GPU version)
  is installed separately, only by those who want it ([how to use it](docs/tutorial-advanced.en.md#placing-notes-on-the-onsets-onsets)). The analysis runs on your PC
- **Edit only**: limit 3D editing to one note lane; notes on other lanes can't be changed by accident.
- **Linked clips**: link clips with the same content (such as every chorus, even across difficulties) so that editing the parent updates all of them.
- **3D placement view** and a **game-like 3D preview** with the environment and lights (ported from [ArcViewer](https://github.com/AllPoland/ArcViewer/))
- **ChroMapper mode**: matches the keys and mouse controls to ChroMapper for people who are used to it (W/A/S/D directions, right-drag camera, and more).
  Switch any time in Preferences ([table of controls](docs/tutorial-advanced.en.md#coming-from-chromapper-chromapper-mode)). Not affiliated with ChroMapper
- **INFO screen**: song info, difficulties, cover image, the song select preview section and export settings are connected as nodes
- **Map check (BeatLeader criteria)**: a port of [BS Map Check](https://github.com/KivalEvan/BeatSaber-MapCheck) by Kival Evan (BeatLeader preset).
  Click a beat in the results to jump to those notes.
- **NLM BL criteria list**: NLM's own checklist that follows the written BeatLeader Ranking Criteria in their numbered order.
  It is only a guide, not an official judgement. Checked against 189 BeatLeader ranked maps: 99% of the difficulties that passed the review show no violation.
- **AutoModder checks**: runs the automatic checks of AutoModder (a ChroMapper extension that reviewers often use) unchanged, with its default settings,
  in a tab of the map check panel, using the optional plugin [nlm-automodder](https://github.com/Oz-Co-two/nlm-automodder). **Not an official BeatLeader or AutoModder tool.**
- **Ranking review notes**: load review notes ("beat - text" .txt files or the text of a Discord message), jump to each note on the map,
  mark notes as done, add replies and export them in the same form. NLM's check results can be exported in that form too.
- **REPLAY (watch your replays)**: shows BeatLeader replays of maps you exported from NLM and played, in the same viewer as BeatLeader's web replays
  ([BeatSaber-Web-Replays](https://github.com/BeatLeader/BeatSaber-Web-Replays)), in the top-left pane. It syncs with NLM's playback position, and misses, bad cuts and score colors
  can be shown on the map in the NLE and the 3D view. Even if you edit and export again after playing, the replay plays with the map you played.
- **Estimate difficulty (approx. BeatLeader stars)**: shows ★ and Pass / Tech / Acc with the optional plugin [nlm-rating](https://github.com/Oz-Co-two/nlm-rating).
  The values are approximations and this is **not an official BeatLeader tool**.
- **Bring in existing maps**: load v2, v3 and v4 maps (tempo changes and environment included) with "Load song data" or by dragging them from MEDIA.
  NLM exports in the v3 format.
- **MEDIA library**: remembers your song folders (e.g. CustomLevels) and lists them as a grid or as a table with one row per difficulty
  (★, NJS, NPS, length, upload date, download date, play count, ...). Sort by any column and filter by ★, length, NJS, NPS, difficulty, mode and more.
  ★ for unranked maps can be estimated with nlm-rating (shown as "NLM est.", not official).
- **Auto lighting**: generates basic vanilla lights from your notes on an empty lane (or a new one), so your own lights are kept
- **Cover image fix**: makes the cover square / at least 256×256 / png when exporting, without changing the original file
- **song.egg export**: converts non-OGG audio with ffmpeg and writes the lead-in silence, the Music clip placement and the song volume adjustment into the audio
- **Assets**: save patterns and lights you use often as clips and reuse them elsewhere or in other songs. The MEDIA list shows a small picture of the contents, the number of objects and the length
- **Project backups**: kept automatically when you save and every few minutes while you edit, so you can go back to an earlier state. If the app crashes, it asks at the next start whether to restore from the backup
- **UI language**: Japanese and English, plus other languages with language packs
- **In-app updates** (from v1.3.0-oz)

See [CHANGELOG.en.md](CHANGELOG.en.md) for the changes in each version.

## Installation and updates

### Installation

1. Download the latest `NonLinearMapper-v〇.〇.〇-oz.zip` from [Releases](https://github.com/Oz-Co-two/nlm-oz-co2/releases)
2. Extract it to a place you can write to (Desktop, Documents, etc.)
3. Run `NonLinearMapper.exe` (it needs the `_internal` folder next to it)

From v2.0.0-oz the app includes the components for song analysis (tempo & structure), so the zip is about 123 MB (about 296 MB after extracting; as of v3.0.0-oz).

The exe is not code-signed, so Windows SmartScreen may show "Windows protected your PC" on the first launch.
In that case, click "More info" → "Run anyway".

On the first launch, `config/` (preferences) and `asset/` (clips you saved with "Save to assets") are created next to the exe. `backup/` (backups of your projects) is added when you save a project.
`lang/` is created when you install a language pack.

### UI language (English / language packs)

**The UI language follows the Windows display language**: Japanese on Japanese Windows, otherwise English.
To change it, click **Preferences** in the menu bar at the top left (**環境設定** in the Japanese UI, between 審査 and ヘルプ),
choose **Preferences…** (**環境設定…**) in the menu that opens, and on the first tab change **言語 / Language**
(Auto, 日本語, English, or an installed language pack). The setting is kept for the next launch.

Other languages can be added with a language pack made by a translator (a `.json` file such as `ko.json`):
click **Language packs…** next to **言語 / Language** → **Install language pack…**.
**Export template** in the same window writes a file for translators (with Japanese and English samples for each text).
Installing `en.json` or `ja.json` lets you reword the built-in texts.
How to make a language pack: [Making a language pack](docs/language-packs.en.md). To get a translation bundled with the official app,
see [CONTRIBUTING.md](CONTRIBUTING.md#english); the people who helped translate are listed in [TRANSLATORS.md](TRANSLATORS.md).

### ffmpeg (needed to write song.egg and to analyze some audio formats)

To export song.egg from audio that is not OGG (and to write the lead-in silence, the song volume adjustment or a trimmed song end into the audio), `ffmpeg` must be on the PATH.
"Analyze song" also uses it to read formats such as m4a (other than wav, mp3, ogg and flac).
**It is not installed automatically**, so install it beforehand:

```bash
winget install Gyan.FFmpeg
```

If ffmpeg is missing when you export, NLM shows how to install it.
If you install it while NLM is running, close NLM and start it again (NLM looks for ffmpeg when it starts).

### Where to save project files (.nlmf)

Save `.nlmf` files **outside** the folder of the exported map (the song folder inside CustomLevels).
Beat Saber's official editor (the level editor inside the game) seems to rebuild the map's folder when it saves a map, so files it doesn't know may disappear.
Just exporting from NLM doesn't delete them.

### Project backups

NLM automatically keeps backups of your project in `backup/` next to the exe, when you save and every few minutes while you edit (every 2 minutes at first).
Choose "Open from backup…" in the File menu to go back to one by date (the original file does not change). If the app crashes, it asks whether to restore from the backup the next time it starts.
Backups are deleted automatically after 6 months. With "Project backups" in Preferences you can change how often backups are made while you edit (every 1, 2, 5 or 10 minutes, or off) and how long they are kept (1 month to 1 year, or never delete).

### Updating

**From v1.3.0-oz on, you can update inside the app.** When a new version is available, its headlines are shown at startup;
choose "Update" and the app downloads it and restarts. You can also use "Check for updates…" in the Help menu.
From v2.1.1-oz on, new versions of installed plugins ("Estimate difficulty" and the map check's "AutoModder") are announced the same way
(plugin updates are installed without restarting the app).

- `config/`, `asset/`, `lang/`, `plugins/`, `replays/` and `backup/` (preferences, clips, language packs, plugins, copies of exported maps for REPLAY, project backups) are kept; only `NonLinearMapper.exe` and `_internal/` are replaced.
- The previous version is kept (one generation only) in `_previous_<version>` next to the exe. If something goes wrong with the new version,
  close the app and copy `NonLinearMapper.exe` and `_internal` from that folder back to the original place (you can delete the folder if you don't need it).
- If you choose "Don't update", you won't be notified at startup again until an even newer version comes out. The startup check can be turned off in Preferences.
- If the app folder is not writable (for example under Program Files), it cannot update itself; use the manual steps below.

To update manually (or from v1.2.0-oz or earlier):

1. Close the app
2. Back up the folder you are using now (copy the whole folder)
3. Download the new zip and extract it **to a different place from your current folder**
   (extracting over the old folder can leave old files behind and cause problems)
4. Copy these folders from the old folder to the new one (next to `NonLinearMapper.exe`):
   - `config/` … preferences, shortcut assignments, etc.
   - `asset/` … clips saved with right-click → "Save to assets" in the NLE (not needed if you never saved any)
   - `lang/` … only if you installed a language pack or edited translations yourself
   - `plugins/` … installed plugins (Estimate difficulty, AutoModder) and the component that splits songs into parts (for the onset analysis, about 1–5 GB). If you don't copy it, install them again when you use them
   - `replays/` … copies of exported maps used by REPLAY (from v2.2.0-oz; if you don't copy it, earlier replays may show "Can't play")
   - `backup/` … backups of your projects (if you don't copy it, earlier backups are not listed in "Open from backup…")
5. Start the new `NonLinearMapper.exe` and check that the version in the window title and at the top right of the screen is the new one
   (opening `.nlmf` files by double-click switches to the new exe automatically when it starts)
6. If everything works, you can delete the old folder

Project files (`.nlmf`) are saved wherever you chose, separately from the app folder, so they are not affected.
Projects saved with a newer version can be opened with an older version, but settings of features added in the newer version are ignored.

When updating from v1.1.0-oz or earlier to v1.2.0-oz or later, select the export folder of each existing project once again with
"Reconnect output folder / cover image" (see [v1.2.0-oz in the CHANGELOG](CHANGELOG.en.md#v120-oz)).

## Feedback

Bug reports and suggestions are welcome on [GitHub Issues](https://github.com/Oz-Co-two/nlm-oz-co2/issues) (English is fine).
The author is a Japanese speaker and uses translation, so replies may take a while.

## License

Released under the **GNU General Public License v3.0 (GPLv3)**. See [LICENSE](LICENSE) for details.

GPLv3 (rather than MIT) was chosen because the 3D preview engine (`preview-v4/`) contains a port (code and environment scene data)
of the Beat Saber map viewer [ArcViewer](https://github.com/AllPoland/ArcViewer/) by AllPoland, which is released under GPLv3.
Because GPLv3 is a copyleft license, the whole project, which includes that part, is released under GPLv3.

The full license texts of bundled third-party components (three.js, pywebview, etc.) are in [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt).
The release zip also contains LICENSE and THIRD_PARTY_NOTICES.txt, next to the exe.
For "Analyze song", the exe version bundles librosa, NumPy, SciPy, scikit-learn, Numba and others
(including the LGPL libraries libsndfile and libsoxr; where to get their source code is in the same file).
The component that splits songs for "Placing notes on the onsets" (PyTorch, Demucs and trained data) is not included in NLM; the PC of each person who wants it downloads it from the official sources.
Only the scripts that install and run it (`separator/`) are MIT (see Part 4 of THIRD_PARTY_NOTICES.txt).
The map check (BeatLeader criteria) is a port of [BS Map Check](https://github.com/KivalEvan/BeatSaber-MapCheck) (MIT) by Kival Evan.

The add-on plugin [nlm-rating](https://github.com/Oz-Co-two/nlm-rating) used by "Estimate difficulty" is a separate program (MIT) that is not included in NLM.
It uses BeatLeader's [RatingAPI](https://github.com/BeatLeader/RatingAPI) and [beatleader-analyzer](https://github.com/BeatLeader/beatleader-analyzer) (MIT).

The add-on plugin [nlm-automodder](https://github.com/Oz-Co-two/nlm-automodder) used by the "AutoModder" tab of the map check is also a separate program (MIT)
that is not included in NLM. It uses the automatic checks of [AutoModder](https://github.com/LightAi39/ChroMapper-AutoModder) (MIT) by LightAi39 without modification.
It is not an official BeatLeader or AutoModder tool.

The upload date, rating, ranked status and ★ in the MEDIA library come from the song data published by Kinsi's
[BeatSaberScrappedData](https://github.com/kinsi55/BeatSaberScrappedData) (originally from BeatSaver, BeatLeader and ScoreSaber; the same data some Beat Saber mods use).
Your PC downloads it from jsDelivr at most once a day; nothing about you or your songs is sent (you can turn this off in Preferences → MEDIA).
Only for a song that is not in that data, and only when you press 🔍 and confirm, that one song's identifier (hash) is sent to the public [BeatSaver](https://beatsaver.com/) API.
The play counts and personal bests are read from Beat Saber's own play data file on your PC (read-only).
NLM only reads your song folders and never writes to them.

- Original author: [helba](https://helba.flashhub.net/nlm/)
- Improvements in this fork: Oz-Co2

### A request to those who distribute modified versions

If you distribute a modified version of NLM, please consider giving it a name or label that sets it apart from the original NLM
and this Oz-Co2 edition (for example, "NLM — <your name> edition"). This is only a request, so that questions and bug reports
do not get mixed up. It adds no conditions to the GPLv3, and not following it is not a license violation.

In particular, please check where automatic updates come from. At startup, this edition of NLM checks the latest release of
this repository (`REPO` in `app_update.py`). If you distribute it unchanged, people using your modified version will see update
notices for this edition, and updating will overwrite your version with this one. Please point it to your own repository,
or remove the update check, before you distribute it. The help pages (`HELP_REPO` in `serve.py`) also point to this repository.
(The original version by helba has no automatic updates, so this does not apply if you modify the original.)

## Building and running from source

The development notes (Japanese) describe the build steps and the internals in detail: [CLAUDE.md](CLAUDE.md) gives the overview and the rules to follow, and [docs/開発メモ/](docs/開発メモ/) explains how each area works and why (the build steps are in [ビルドと配布.md](docs/開発メモ/ビルドと配布.md)). In short:

```bash
# Development venv (Python 3.14; 3.15 or later is not supported yet because of pythonnet)
py -3.14 -m venv .venv-build
.venv-build/Scripts/python -m pip install pywebview pythonnet pyinstaller
# Components for song analysis (song_analysis/). NLM runs without them, but "Analyze song" is not available
.venv-build/Scripts/python -m pip install librosa scipy scikit-learn

# Build
.venv-build/Scripts/python -m PyInstaller --noconfirm --clean nlm.spec
# → NonLinearMapper.exe + _internal/ are written to dist/NonLinearMapper/
```

For quick checks during development, start the local server with `python serve.py` and open the editor in your browser
(DevTools are available). On startup it prints a URL with an access key (`http://127.0.0.1:8138/editor.html#k=…`) and opens it
in your default browser (use `--no-browser` to skip that). The access key changes every time the server starts.

- Opening the page with `?dev=1` in the URL (e.g. `http://127.0.0.1:8138/editor.html?dev=1#k=…`) enables the developer hooks
  (`window._dbg` / `window._dbgApp`) in the DevTools console. They are not created in the distributed exe or without `?dev=1`.

`tools/` contains scripts used during development (tempo / beat grid analysis, song structure analysis reports — the calculation is the same `song_analysis/`
as "Analyze song" in the app —, build and deploy, JS syntax check, automated tests,
map check comparison tests, counting false findings on ranked maps, checking how review note files are read, release file creation, tutorial screenshots). They are not meant for regular users,
and their documentation ([tools/README.md](tools/README.md), [tests/README.md](tests/README.md)) is in Japanese.

## Using it on Linux and other non-Windows systems (for reference, untested)

> **This section is for reference only.** The author does not have Linux or similar environments and **has not tested any of this**.
> It describes what should probably work technically. If something does not work, the author basically cannot help.
> The source code is published under GPLv3, so please fork and modify it yourself if you need to.
> There is no plan for official support at the moment, but to gauge interest, please comment or react (👍 etc.) on
> [Issue #1 "Linux support"](https://github.com/Oz-Co-two/nlm-oz-co2/issues/1).

The desktop version (exe) is Windows only. On Linux, pywebview (used to make it a desktop app) does not work well with the
File System Access API that the editor relies on, and replacing all of it with native dialogs would take work.

Instead, **running the local server and opening the editor in a browser** should work with the current code.
**No build is needed.** Extra pip packages are needed only for "Analyze song" (`pip install librosa scipy scikit-learn`;
without them, only the analysis is unavailable).

```bash
git clone https://github.com/Oz-Co-two/nlm-oz-co2.git
cd nlm-oz-co2
python3 serve.py
```

On startup the terminal shows a URL with an access key (`http://127.0.0.1:8138/editor.html#k=…`), and it opens in your default browser.
If your default browser is not Chrome, Chromium or Edge, open the shown URL in one of them. The access key changes every time
the server starts, so a bookmarked URL will not work after a restart. Press `Ctrl+C` in the terminal to stop the server.

**Things to note (expected)**

- **A Chromium-based browser is required.** Firefox lacks the required API, so files cannot be saved or loaded.
  Brave may also have the API disabled depending on its settings.
- **ffmpeg** is needed to export `song.egg` (install it with `sudo apt install ffmpeg` etc.; not needed if your audio is OGG and you use neither lead-in nor the song volume adjustment).
  "Analyze song" also uses it to read formats such as m4a.
- **Limitations**: automatic reconnection of the output folder and cover image is desktop-only. In the browser you need to select them
  again each time you open a project.
- **"Estimate difficulty" is not available**, because the add-on plugin (nlm-rating) is a Windows exe only.
- **The "AutoModder" tab of the map check is not available either**, because the add-on plugin (nlm-automodder) is a Windows exe only.
- **MEDIA library**: folders added in the browser are not remembered, and the table only shows what is in each `Info.dat`
  (NPS, length, upload date, play data, etc. are desktop-only).
- **Keep the terminal open.** Closing it stops the server. Opening `editor.html` directly with `file://` does not work either.
- **Where things are saved**: preferences and clips saved with "Save to assets" go to `config/` and `asset/` in the cloned folder, and project backups go to `backup/`.
- Only access via `127.0.0.1` / `localhost` is accepted, and everything except the editor's own files (saving, preferences,
  assets, etc.) needs the access key. If you get "403 Forbidden" or the editor says the URL has no access key,
  see Troubleshooting below.

## Troubleshooting

### "403 Forbidden", or saving and preferences do not work, with the editor started by `python serve.py`

For safety, the local server checks two things.

- **Access key**: saving, preferences, assets, etc. only work from a page opened with the `#k=…` (access key) part of the URL
  shown at startup (so that other accounts on the same PC, or other devices on the network, cannot use them).
  If you open `http://127.0.0.1:8138/editor.html` without the key, or keep using a page opened before the server was restarted,
  the editor says the URL has no access key, or saving and so on fail. Reopen the editor with the URL shown in the terminal when the
  server started.
- **Host name**: only access by the names `127.0.0.1` / `localhost` / `[::1]` is accepted (to prevent other websites from reading
  and writing through it). If you access it by another name through Docker or WSL port forwarding, a reverse proxy, etc., set the allowed
  names, comma-separated, in the environment variable `NLM_ALLOWED_HOSTS`. The shown URL still says `127.0.0.1`, so replace that
  part with your name when opening it (keep the `#k=…` part).

```bash
NLM_ALLOWED_HOSTS=nlm.local,192.168.0.10 python serve.py
```

When you connect to a server on another machine over your LAN, the connection is not encrypted (HTTP), so anyone who can watch the
traffic on that network can also read the access key. Use it only on a network you trust.

### "Failed to resolve Python.Runtime.Loader.Initialize from ...\Python.Runtime.dll" at startup

When you download the zip with a web browser, Windows marks it as "downloaded from the internet" (Mark of the Web).
The mark is carried over to the DLLs when you extract it with Explorer, and the .NET runtime may refuse to load them.

**The app removes this mark automatically at startup, so this normally does not happen.** If it still happens, remove it manually:

1. Right-click the downloaded zip and open "Properties"
2. At the bottom of the "General" tab, check "Unblock" and click OK
3. Extract the unblocked zip again and start the app
