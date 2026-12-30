# The quick start · what a new Acervo opens on

An Acervo with no vocabulary has nothing to show, so it shows a card instead: one line on what Acervo is, and three
steps made of links. `web/src/QuickStart.tsx` draws it; the prototype has it at `?start=empty` and `?start=words`.

| Step | Its links | Ticked when |
| --- | --- | --- |
| Start a vocabulary | Settings ▸ Vocabularies; the [starters](../../vocabularies/README.md) on GitHub; Settings ▸ Data | there is a vocabulary |
| Add a dictionary | Settings ▸ Dictionaries | the server has one |
| Add a provider | Settings ▸ Providers; [the providers guide](../providers.md) on GitHub | the server can write an entry (`/health`) |

**It only links.** It asks for nothing itself and points at no button: Settings already does each step, and
[`../desktop.md`](../desktop.md) and the providers guide explain them. It says how a vocabulary differs from a
dictionary, because the two words are easily taken for one thing.

**It outlives the first step.** With no vocabulary it is the whole page, and cannot be closed, since nothing is behind
it. Once there is one it stays above **All words**, or the other two steps would go with the first. It is not shown over
a topic, the Inbox, a search or a word. It never closes by itself; ✕ closes it for good.

**Only someone new sees it.** That it is open is remembered on the device, and only a device that showed it with no
vocabulary remembers that, so an owner signing in on another tablet never meets it. A device whose first pull failed is
unread rather than new, and does not show it either. Signing out forgets it.

A step is ticked only for what the server has said, never while that is unknown. The dictionary step is left out where a
server has no place for dictionaries ([`../architecture/server.md`](../architecture/server.md), "What a server has").
