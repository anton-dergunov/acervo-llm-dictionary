# An API for agents

**Low priority, and kept small.** A coding agent should be able to look at the vocabulary and add to it. The likely use is triage of a
notes inbox, where a word worth learning goes straight to Acervo's Inbox.

## What is there already

- `POST /captures` takes any text and files the words it finds in the Inbox. This is the whole of "add a word".
- `POST /articles` saves one article, given as JSON.
- `GET /graph` returns every record: complete, and far too much for an agent that wants one word.

**What is missing** is a way to sign in without the account's password, and simple reads.

## What to build

**A token.** `admin` prints one long-lived token for an account. Only the routes below accept it.

- It is signed as a loop render's token is (`src/acervo/tokens.py`), with an audience of its own. So it cannot act as a normal
  session, and the database does not change.
- Changing the account's password cancels it. That is enough on a private network.

**Six routes:**

| Route does | Built on |
| --- | --- |
| List the vocabularies | the vocabulary records |
| List a vocabulary's words: id, headword, short meaning, topics | `src/acervo/article.py` |
| Read one word, by id or by headword | the same |
| Add text to the Inbox | the `capture` job, unchanged |
| Create or update one word | `save_article`, unchanged |
| Delete one word | the same tombstone the app writes |

- **An article is the JSON that `POST /articles` already takes**, so what is read can be edited and sent back. The server
  has no code yet that turns stored records into that JSON, only the client does. This is most of the work.
- **An update names the revision it was read at**, and an old one is refused, as everywhere else.
- **An addition through the Inbox is the normal way in**, because the owner sees it before it joins their words.
- Each refusal shows in `admin log`, as for every route.

**One page of documentation** with an example command for each route. That is what an agent reads.

## Not an MCP server

The one user in sight is a coding agent that has a shell, and for it an example command does the same with nothing to install. If
an assistant without a shell ever needs this, MCP can be a thin layer over the same six routes.

## Afterwards, elsewhere

The `/route` skill in `agentic-org-planner` could offer "add to Acervo" as a destination. That is a change to that repository, and
the owner's choice.
