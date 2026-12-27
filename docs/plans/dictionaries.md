# Dictionaries · install from Settings

The design as built is [`../features/dictionaries.md`](../features/dictionaries.md). Finding better sources is the owner's
task, in [`for-me/better-dictionaries.md`](for-me/better-dictionaries.md). The session below does not wait for it.

## Install a dictionary from Settings

Today a dictionary is compiled by a command on the laptop and travels with a deploy. Someone without a shell cannot add
one, and [Acervo Desktop](standalone-mac-app.md) needs a way. Without a dictionary, a language also loses the checks
on what a model wrote ([`capture.md`](../features/capture.md), "Compose's checks").

The choice to make first:

- **Compile on the user's machine.** The builder already reports progress to a caller, so this is a job and a row in
  Settings. The downloads are large: 3.2 GB for English, 1 GB for Spanish.
- **Download a compiled file.** Small and quick (Spanish is about 23 MB), but it means publishing the files. Most sources are
  share-alike, so each licence needs checking, and the attribution has to travel with the file.

Whichever is chosen, offer the dictionary when a vocabulary in its language is added.
