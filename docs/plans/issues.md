# Issues

Small defects, each deleted once fixed.

## A write made while an import is writing fails with SQLite's sentence

An import writes in one transaction, half a minute for a starter on the NAS
([`../features/export.md`](../features/export.md), "Import"). Reads go on meanwhile, but any other write
(a save, a capture, a job's step) waits `busy_timeout`, five seconds, and fails with "OperationalError:
database is locked", which reaches the owner as it is. It should say that an import is being written
and to try again in a moment, or wait for it.
