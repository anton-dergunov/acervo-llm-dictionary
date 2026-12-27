# Writing practice as a queue

**Later.** Worth building once the Write sheet ([`../features/writing.md`](../features/writing.md)) has been used on the tablet
enough for this to be missed.

**The idea.** A Write tab beside Loops and Stories: the owner's characters, each drawn from memory when it is due.

- **By character, not by word**, since characters recur across words.
- **Attempts have to be recorded**, which the sheet does not do. An attempt is made once and never edited, so it can wait on the
  device the way a play does ([`../architecture/sync.md`](../architecture/sync.md)).
- **When a character is due** is worked out from its attempts, not stored.
- **Recognising a character** on its own, without the word around it, would be a second kind of question in the same queue.

**The cost.** Attempts are a new replicated record, so the database schema changes, which needs a step
([`../architecture/server.md`](../architecture/server.md), "Changing the schema").
