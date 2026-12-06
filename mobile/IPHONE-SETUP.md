# 聞き流し on iPhone: setup

There are two parts:

1. **The listening app** on your home screen. It plays the playlists your PC makes, on loop, with the screen locked.
2. **The "聞き流し Look Up" Shortcut.** Select or copy Japanese text in any app (YouTube, Instagram, X, Safari…), and a popup shows the reading and meaning with a **Save** button. Saved words go to a OneDrive folder, and the PC adds them to Anki.

You need no Mac and no paid Apple account.

---

## Part 1: The listening app

### Install it (once)

1. On the iPhone, open **Safari** (it must be Safari) and go to **https://warrrruinseason-ctrl.github.io/kikinagashi/**
2. Tap the **Share** button, then **Add to Home Screen**, then **Add**.
3. Open **聞き流し** from your home screen. It opens full screen like a normal app.

### Listen to random words (no PC needed)

1. In the app, tap **Random**.
2. Pick a **Level** (Easy, Medium, Hard or all) and **How many**, then tap **Add random words**.
3. Tap **▶** on the Listen page. For each word you hear the word twice, its English meaning, and the word again. The list plays on loop.

- Tap **Add random words** again at any time to add more to the same list.
- In **Words**, tap **✕** on a word you already know. It leaves the list and is not picked again.
- **Shuffle the order** mixes the list. **Start a new list** replaces it with new words.
- Turn **Say the English meaning** off to hear Japanese only.

The app downloads its 340 words (about 3 MB) the first time you add some. After that, adding words works offline.

### Add a playlist from the PC

1. On the PC, build a playlist as usual. It lands in `OneDrive › Documents › Claude › Cluade Code › Kikinageshi › exports`.
2. In the app, tap **Playlists**, then **Import from Files**.
3. Go to that exports folder in OneDrive and tap **Select** (top right). Tick the **.mp3** and the **.json** with the same name, then tap **Open**.
4. The playlist is now saved on the phone and plays offline. You can delete it later with **Delete** (the OneDrive file stays).

### Listening

- **Loop playlist**: plays the playlist over and over.
- **Repeat this card**: stays on the current word until you switch it off.
- **⏮ / ⏭**: previous or next word. These also work from the lock screen and from earphones (double or triple press on AirPods).
- **Speed** and **Stop after** (a sleep timer) are on the Listen page.
- **Words** shows the whole list. Tap a word to jump to it.

---

## Part 2: The "聞き流し Look Up" Shortcut

You build this once in the **Shortcuts** app (it's built into the iPhone). It takes about 10 minutes. Type the names exactly as written.

### Before you start

In the **Files** app, go to `OneDrive › Documents › Claude › Cluade Code › Kikinageshi` and make a new folder called **inbox**.

### Build the shortcut

Open **Shortcuts**, tap **+**, and name it **聞き流し Look Up**. Then add these actions in order. Use the search bar at the bottom to find each one.

1. Tap the **ⓘ** (details) at the bottom, and turn on **Show in Share Sheet**. Back in the editor, the first line now says *Receive Any input from Share Sheet*. Tap **Any** and leave only **Text** ticked. Tap the words after **If there's no input** and choose **Get Clipboard**.
2. **URL Encode**: Encode **Shortcut Input**.
   Then **Get Contents of URL**. In the URL box type
   `https://jisho.org/api/v1/search/words?keyword=`
   and then, right after `=`, insert the variable **URL Encoded Text**.
3. **Get Dictionary Value**. Set it to: Get **Value** for **data** in **Contents of URL**.
4. **Get Item from List**. Set it to: Get **First Item** from **Dictionary Value**. Then tap that action's result and **Rename** it to `Entry`.
5. **Get Dictionary Value**: Get **Value** for `japanese.1.word` in **Entry**. Rename its result to `Word`.
6. **Get Dictionary Value**: Get **Value** for `japanese.1.reading` in **Entry**. Rename it to `Reading`.
7. **Get Dictionary Value**: Get **Value** for `senses.1.english_definitions` in **Entry**.
8. **Combine Text**: Combine **Dictionary Value** with **Custom** `, `. Rename it to `Meaning`.
9. **Text**: type (inserting the variables):
   ```
   Word 【Reading】
   Meaning
   ```
10. **Choose from Menu**. Set the prompt to the **Text** from step 9. Make two options: **Save** and **Close**.
11. Under **Save**, add:
    1. **Text**, with these variables separated by a **Tab** (if you can't type a Tab, use ` | `):
       `Current Date` `Word` `Reading` `Meaning` `Shortcut Input`
       Tap **Current Date** and set its format to **ISO 8601**.
    2. **Set Name**: set the name of **Text** to `word.txt`.
    3. **Save File**. Turn **Ask Where to Save** off. Tap the folder and choose `OneDrive › … › Kikinageshi › inbox`. Turn **Overwrite If File Exists** off (iPhone adds a number to the name for each new word).
    4. **Show Notification**: `Saved Word`.
12. Leave **Close** empty.

### Make it one tap away

- **Back Tap:** Settings › Accessibility › Touch › **Back Tap** › **Double Tap** › choose **聞き流し Look Up**. Now: copy Japanese text, then double-tap the back of the phone.
- **Action Button** (iPhone 15 Pro and later): Settings › Action Button › **Shortcut** › **聞き流し Look Up**.
- **Share sheet:** select text, tap **Share**, then **聞き流し Look Up**. If it isn't in the list, scroll to the end, tap **Edit Actions**, and add it.

### Tips

- Select just the word if you can. The dictionary turns conjugated forms back into the dictionary form (剥いて becomes 剥く).
- If you select a whole sentence, you get the first word of it. The whole sentence is still saved with the word, so the Anki card keeps it as context.
- Text burned into a video (subtitles in the picture) can't be selected on iPhone. That's an Apple limit, not a setting.
- Words written only in kana (like やばい) have no kanji form, so **Word** comes out empty and only the reading shows. That's fine.
- The lookup needs internet.
