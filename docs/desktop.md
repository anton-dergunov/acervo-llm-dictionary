# Acervo Desktop

Acervo on one Mac, with nothing to set up around it: download it, open it, use it. Your words, pictures and
recordings stay on your Mac.

**This is an early version**, for trying Acervo. [Export your words](#keeping-your-words) now and then.

## What you need

- A Mac with Apple silicon (M1 or later) and macOS 14 or later.
- About 1.5 GB of disk space, and more for the pictures and recordings you make.
- To add words of your own, an account with a company that runs language models. Some are free. Reading a
  starter vocabulary needs none.

## Install it

1. Download the newest `Acervo-Desktop-….zip` from the
   [releases page](https://github.com/anton-dergunov/acervo-llm-dictionary/releases). It is about 700 MB.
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

## Add your own words

Acervo writes an entry, draws its pictures and records its voice by asking models that other companies run, with
an account of yours:

1. Get a key by following [the providers guide](providers.md). A free Gemini key is enough to write entries.
2. Add it in **Settings ▸ Providers ▸ Add a provider**.
3. Press **Add**, and paste a word, or the sentence you met it in.

The word or sentence is sent to the company whose key you added, and to nobody else.

## Keeping your words

Everything is in one folder, `~/Library/Application Support/Acervo Desktop`. **Help ▸ Show Data in Finder** opens it,
and Time Machine backs it up like any other folder.

**Settings ▸ Data ▸ Export** writes your words to a zip that any Acervo can import, a later version or one on a
server. Switch on **Include pictures** for a complete copy.

There are no automatic updates. A new version is a new download that replaces the old app, and your words stay
where they are. **Export them first**: while Acervo is this young, a new version may not be able to open the words
of an older one. It then says so and leaves them unchanged.

## What it does not have

The [self-hosted version](../README.md) also finds clips of native speakers, makes audio loops, draws the map of
meanings, reads photos, fills Anki decks, and keeps your phone and tablet in step. Acervo Desktop has none of
these, and no dictionaries to install yet.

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
