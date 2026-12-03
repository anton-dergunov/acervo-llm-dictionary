# Issues

Small defects, each deleted once fixed.

- **el-GR *κάθομαι* lost its colloquial sense "to live, reside"** (*Πού κάθεσαι;* "where do you live?"): the first judge removed it as wrong. Restoring it means a new sense and a picture match ([`experiments/second-judge/`](../../experiments/second-judge/README.md)).
- **The kaikki-es-ru, -en-ru, -ru-ru and -de-de dictionaries need rebuilding and deploying** to stop a plural's transcription standing for its headword in compose's evidence (fixed in the builder on 2 Dec 2026). The shipped starters do not depend on it.
- **No part of speech for conjunctions and prepositions.** The list (`PARTS_OF_SPEECH` in `web/src/domain.ts`, `POS_VALUES` in `src/acervo/domain/validation.py`, and compose's prompt) has none, so the starters file *but* and *with* as `expression`.
