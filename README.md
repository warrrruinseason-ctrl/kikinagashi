# 聞き流し (Kikinagashi)

This app turns your Anki vocab cards into one hands-free listening MP3. For each card you hear the word, its English meaning and the real line from the show. You can play the MP3 on loop on your PC, or listen to it on your iPhone through OneDrive.

## Start it

1. Open Anki. The AnkiConnect add-on must be installed.
2. Double-click `run.bat`. A black window opens and your browser shows the app at http://127.0.0.1:8790/.
3. Tick one or more decks (subdecks are included), then press **Build playlist**.
4. When it's done, the playlist plays in the page. Tick **Loop** to repeat it. While it plays, the current word and sentence show under the player. Click a row in the word list to jump to that card.

To stop the app, close the black window.

The first build takes a while because every voice line is downloaded once. The lines are kept in `cache\`, so later builds with the same cards are fast.

## Get the MP3 on your iPhone

Each playlist is saved in the `exports\` folder inside this OneDrive folder, for example `exports\Yomi no Sagai_2026-11-28_1405.mp3`. Next to it are:

- a `.txt` word list
- a `.srt` subtitle file with the word, meaning and sentence for each card

To listen on your iPhone:

1. Open the **OneDrive** app on the iPhone and go to `Documents › Claude › Cluade Code › Kikinageshi › exports`.
2. Tap **…** next to the MP3 and choose **Make available offline**, so it plays without internet.
3. Tap the MP3 to play it. OneDrive keeps playing when the screen is locked.

## Settings

Settings are saved in `settings.json` when you build or press **Save settings**.

- **Decks**: which decks to use. Subdecks are included.
- **Which cards**: all cards, cards added in the last N days, or cards due today.
- **Max cards** (default 30) and **Order** (newest first or shuffled).
- **What each card plays**: plays from top to bottom. Each part can be turned on or off, repeated, read by a chosen voice, and given its own pauses:

  | Part | Default |
  |---|---|
  | Word | on, 2 times, Nanami, 1.5 s between |
  | Reading (kana) | off |
  | English meaning | on, Aria, 1 s after |
  | Sentence | on, Nanami, 1.5 s after |
  | Closing word | on, Nanami |

  The voices are Nanami (Japanese, female), Keita (Japanese, male) and Aria (English, female).
- **Speed**: from -20% to +10% for all voices.
- **Gap between cards**: 2.5 s by default.
- **Repeat whole playlist in MP3**: puts the whole list in the file several times.
- **Read the word from its kana reading**: turn this on if a voice misreads a kanji word said on its own.

The English meaning is the first three dictionary meanings. Notes in brackets are shown on screen but not read aloud. For example, 捕る is read as "to catch, to capture".

## Command line (optional)

```
.venv\Scripts\python -X utf8 -m kikinagashi --deck "CrunchyRolls::Yomi no Sagai" --max 5
.venv\Scripts\python -X utf8 -m pytest -q
```

## First-time setup (only on a new PC)

```
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

You also need ffmpeg (`winget install ffmpeg`).

## Code layout

- `kikinagashi/anki.py`: reads from AnkiConnect (read-only; it never edits cards)
- `kikinagashi/cards.py`: turns the "Japanese Mining" note HTML into word, reading, meaning and sentence
- `kikinagashi/tts.py`: edge-tts voices with a disk cache
- `kikinagashi/build.py`: puts the audio in order, joins it into the MP3 and writes the .txt, .srt and .json files
- `kikinagashi/settings.py`: default settings and `settings.json`
- `kikinagashi/web.py` and `static/index.html`: the local web page

The card-loading and audio code does not depend on the web page, so a phone app can reuse it later.

## iPhone app

The `mobile/` folder is the iPhone version: a home screen web app that plays the playlists from `exports\`, plus an iOS Shortcut for looking up and saving words you see in other apps. It is published at https://warrrruinseason-ctrl.github.io/kikinagashi/ . Setup steps are in [mobile/IPHONE-SETUP.md](mobile/IPHONE-SETUP.md).

The app's **Random** tab needs no PC: it adds random words from a built-in list to a playlist that plays on loop. The list is `tools/vocab.tsv`. After you edit it, run `.venv\Scripts\python -X utf8 tools\build_vocab.py` to record the voices again into `mobile/vocab/`.
