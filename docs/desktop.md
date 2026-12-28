# Acervo Desktop

Acervo on one Mac, with nothing to set up around it: download it, open it, use it. Your words, pictures and
recordings stay on your Mac.

**This is an early version**, for trying Acervo. [Export your words](#keeping-your-words) now and then.

## What you need

- A Mac with Apple silicon (M1 or later) and macOS 14 or later.
- About 1.7 GB of disk space, and more for the pictures and recordings you make.
- To add words of your own, an account with a company that runs language models. Some are free. Reading a
  starter vocabulary needs none.

## Install it

1. Download the newest `Acervo-Desktop-….zip` from the
   [releases page](https://github.com/anton-dergunov/acervo-llm-dictionary/releases). It is about 800 MB.
2. Unzip it, and move **Acervo Desktop** to your Applications folder.
3. Open it. macOS says **“Acervo Desktop.app” Not Opened**, and that Apple could not verify it. It says this about
   every app whose maker has no paid Apple developer account. Choose **Done**, not **Move to Bin**.
4. Open **System Settings ▸ Privacy & Security**, scroll down to **Security**, and choose **Open Anyway** beside
   the line about Acervo Desktop. macOS asks for your password, once.

The first opening can take a minute or two while macOS checks the files. After that it opens in a few seconds.

## Start with words that are already there

There are [twenty starter vocabularies](../vocabularies/README.md) of about 500 everyday words each, with pictures,
recordings, stories and audio loops. Download one, leave it zipped, and choose it in **Settings ▸ Data ▸ Import**.

Safari unpacks a downloaded zip by itself. If you find a folder in Downloads instead of a zip, right-click the
folder and choose **Compress**.

## Dictionaries

**Settings ▸ Dictionaries** has free dictionaries for more than twenty languages, most of them made from Wiktionary. Choose
**Install** beside one: most take less than 30 MB, and the largest 140 MB. With one, a search also looks in the dictionary, a
word shows its forms, and what a model writes is checked against it. When you add a vocabulary, or import a starter,
Acervo offers the ones for its language.

## Add your own words

Acervo writes an entry, draws its pictures and records its voice by asking models that other companies run, with
an account of yours:

1. Get a key by following [the providers guide](providers.md). A free Gemini key is enough to write entries.
2. Add it in **Settings ▸ Providers ▸ Add a provider**.
3. Press **Add**, and paste a word, or the sentence you met it in.

The word or sentence is sent to the company whose key you added, and to nobody else.

## Audio loops

A loop says your words over music, each with its translation. Choose **Make a loop** in **Loops**, pick the words, the kind of
loop and one of fourteen styles of music, and it is ready in a few minutes. The loops of a starter vocabulary play
without any of this.

Making one needs a voice, and a loop of twelve words asks for between 24 and 72 recordings:

- **A Google Cloud account** is the simplest. Its WaveNet voices are free up to 4 million characters a month, far
  more than loops use. In **Settings ▸ Loops**, choose **Recorded once**.
- **Kokoro** on your own Mac is free and has no limit.
- **A free Gemini key is not enough.** Its voices make about ten recordings a day for each model.

[The providers guide](providers.md) says how to add each. A radio lesson or a story also needs a model that writes
text, which a free Gemini key does well.

The words and their translations are sent to the company whose voice you chose.

## The map of your words

The map shows every meaning you hold, with related ones beside each other. It appears once a provider that can read
meanings for it is added. **Cloudflare** is the best choice: it is free, takes seconds, and draws the best map. A
Google Cloud account does as well. A free Gemini key works too, but takes about eight minutes for a starter vocabulary, because
Google counts every meaning. Acervo goes on by itself, and you can use the app meanwhile. [The providers
guide](providers.md#the-map) says more.

The words, with their definitions and translations, are sent to that company when you open the map.

## Keeping your words

Everything is in one folder, `~/Library/Application Support/Acervo Desktop`. **Help ▸ Show Data in Finder** opens it,
and Time Machine backs it up like any other folder.

**Settings ▸ Data ▸ Export** writes your words to a zip that any Acervo can import, a later version or one on a
server. Switch on **Include pictures** for a complete copy.

## New versions

Acervo Desktop asks GitHub, where it is published, whether there is a newer version: when you open it, and once a day
while it is open. If there is one, it shows what changed and offers the download page. **Acervo Desktop ▸ Check for
Updates…** asks at once. Nothing about you or your words is sent.

To update, download the new version, quit Acervo Desktop, and put the new app in place of the old one. macOS asks for
**Open Anyway** again, as in steps 3 and 4 above. [What changed](desktop-changes.md) lists every version.

Your words stay where they are, and the new version opens them. If it has to change how they are stored, it first
keeps a copy as they were, in the `snapshots` folder beside them. If that change fails, it says why and leaves your
words unchanged. An older version cannot open words that a newer one has changed.

## What it does not have

The [self-hosted version](../README.md) also finds clips of native speakers, reads photos, fills Anki decks, and
keeps your phone and tablet in step. It composes new music for every loop, where Acervo Desktop has one piece for each
style.

## When something goes wrong

- **It says that it is already open.** Another copy of Acervo Desktop is running with the same words. Use that one.
- **It cannot open your words.** The message says why. Nothing has been changed.
- **An entry, a picture or a recording failed.** **Settings ▸ Activity** says why, and has **Try again**.

To report a problem, [open an issue](https://github.com/anton-dergunov/acervo-llm-dictionary/issues) and say what you did
and what you saw. The files ending in `.log` in the data folder help, but look through them first: they can contain
your words. **Never send the whole folder**: it holds your keys.

## Remove it

Export your words if you want them. Then delete **Acervo Desktop** from Applications, and the folders
`Acervo Desktop` in `~/Library/Application Support` and `com.acervo.desktop` in `~/Library/WebKit`.

## Whose work is inside

Acervo Desktop carries libraries, word lists and a speech recogniser made by other people. **Help ▸ Licences** lists
them, each with its licence.
