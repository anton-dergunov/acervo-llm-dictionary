"""The management CLI.

Registration is closed, so this is the only way an account comes into being. It writes through the
service layer rather than over HTTP, which is why it needs no password of its own and no superuser:
there is no superuser to have.
"""

from __future__ import annotations

import argparse
import getpass
import json
import sys
import time
from collections import defaultdict
from typing import Any

from acervo import activity, logfiles, seed_data
from acervo.domain.projection import COLLECTION_BY_NAME, projected
from acervo.models import journal
from acervo.repository import accounts, graph, jobs
from acervo.repository.session import open_database
from acervo.settings import Settings, settings as read_settings

SEED_DEVICE = "acervoseed"


def _read_password(prompt: str) -> str:
    """The password, from a terminal or from a pipe, but always after saying it wants one.

    `docker exec -i` without `-t` gives a pipe, not a terminal — so echo cannot be suppressed and
    `getpass` is not an option. Printing the prompt anyway is what separates "waiting for you" from
    "hung": without it the command sits silent with the cursor on a blank line, which is exactly what
    it looks like when something has locked up.
    """
    print(prompt, end="", file=sys.stderr, flush=True)
    if sys.stdin.isatty():
        # A terminal, so the typing can be hidden. `getpass` writes its own prompt; ours has already
        # gone to stderr, so it is given an empty one.
        password = getpass.getpass("")
    else:
        password = sys.stdin.readline().rstrip("\n")
    print(file=sys.stderr)
    return password


def create_account(settings: Settings, email: str) -> int:
    open_database(settings.database_path)
    password = _read_password(f"Password for {email}: ")
    if sys.stdin.isatty():
        if password != getpass.getpass("Repeat it: "):
            print("The passwords do not match.", file=sys.stderr)
            return 2
    try:
        created = accounts.create(email, password)
    except (ValueError, accounts.AccountExists) as refusal:
        print(str(refusal), file=sys.stderr)
        return 2
    # Deliberately not the record id. It is the `ownerId` on every record this account will hold,
    # not a secret — but an unexplained 15-character string next to a password prompt reads like one,
    # and nobody typing this command has a use for it.
    print(f"Created {created['email']}.")
    return 0


def _open_activity_log(settings: Settings) -> None:
    """Write this command's lines into the server's activity log, as the server's own would be.

    A command run with `docker exec` is a second process beside the server; `admin log` reads the
    one file, so what this command did is found where everything else is. Not fatal, for the
    server's reason: a log that cannot be opened must not stop the work.
    """
    if not settings.activity_log_path:
        return
    try:
        logfiles.open_rotating(activity.LOGGER, settings.activity_log_path,
                               settings.activity_log_bytes, settings.activity_log_keep)
    except OSError as unwritable:
        print(f"The activity log could not be opened ({unwritable}); this command's lines are not kept.",
              file=sys.stderr)


def delete_account(settings: Settings, email: str, dry_run: bool) -> int:
    """Delete an account, its rows and the files only it names, after a snapshot of the database.

    Without `--dry-run` it asks for the address again: there is no undoing this for the media, which
    no snapshot holds. Read with echo on, since an address is no secret: a hidden prompt that has
    been answered looks exactly like one still waiting.
    """
    from acervo.services import accounts as account_service

    open_database(settings.database_path)
    _open_activity_log(settings)
    if not dry_run:
        print(f"This deletes {email}, its words and its files for good. "
              "Type the address again to go on: ", end="", file=sys.stderr, flush=True)
        typed = sys.stdin.readline().strip()
        if typed != email.strip():
            print("The address did not match; nothing was deleted.", file=sys.stderr)
            return 2
    if not dry_run:
        print("Taking a snapshot, then deleting the rows and the files...", file=sys.stderr, flush=True)
    try:
        outcome = account_service.delete_account(settings, email, dry_run=dry_run)
    except account_service.Refused as refusal:
        print(str(refusal), file=sys.stderr)
        return 2
    rows = sum(outcome.rows.values())
    verb = "Would delete" if dry_run else "Deleted"
    print(f"{verb} {email}: {rows:,} rows, {outcome.files:,} files ({outcome.bytes / 1_000_000:,.1f} MB).")
    for table, count in sorted(outcome.rows.items(), key=lambda item: (-item[1], item[0])):
        print(f"  {table:<24} {count:>8,}")
    if outcome.shared:
        print(f"{outcome.shared:,} file(s) another account also names are kept.")
    if outcome.missing:
        print(f"{outcome.missing:,} file(s) its rows named were already gone.")
    if dry_run:
        print("Nothing was deleted.")
    else:
        print(f"The database as it was before is in {outcome.snapshot}")
        print("  (its pictures and recordings are not in it; delete that file once you are sure)")
    return 0


def list_snapshots(settings: Settings) -> int:
    from acervo.services import snapshots

    found = snapshots.listed(settings)
    if not found:
        print(f"No snapshots in {settings.snapshots_path}.")
        return 0
    for one in found:
        print(f"{one.name:<48} {one.size / 1_000_000:>8.1f} MB")
    print(f"{len(found)} snapshot(s) in {settings.snapshots_path}.")
    return 0


def take_snapshot(settings: Settings) -> int:
    from acervo.services import snapshots

    open_database(settings.database_path)
    _open_activity_log(settings)
    try:
        taken = snapshots.take(settings, snapshots.MANUAL)
    except snapshots.SnapshotFailed as failure:
        print(str(failure), file=sys.stderr)
        return 2
    assert taken is not None
    print(f"{taken.path}  {taken.size / 1_000_000:.1f} MB")
    return 0


def restore_snapshot(settings: Settings, name: str) -> int:
    """Put a snapshot in place of the database. Run beside a stopped server: `./deploy.sh
    --restore-snapshot NAME` does exactly that, in a one-off container of the new image."""
    from acervo.services import snapshots

    _open_activity_log(settings)
    try:
        restored = snapshots.restore(settings, name)
    except snapshots.RestoreRefused as refusal:
        print(str(refusal), file=sys.stderr)
        return 2
    print(f"Restored {restored.snapshot.name}.")
    if restored.replaced is not None:
        print(f"The database it replaced is kept as {restored.replaced.path}")
        print(f"  (to undo this, restore {restored.replaced.name})")
    print(f"{restored.accounts} account(s) have a new dataset identity: each device stops syncing "
          "and asks whether to replace its copy with the server's.")
    return 0


def show_backups(settings: Settings) -> int:
    """Each account's repository and its last run. Never the token."""
    from acervo.services import backup

    open_database(settings.database_path)
    for owner in accounts.all_ids():
        account = accounts.by_id(owner) or {}
        found = backup.view(settings, owner)
        last = found["lastRun"] or {}
        if not found["remote"]:
            print(f"{account.get('email', owner)}: no repository")
            continue
        said = last.get("error") or last.get("message") or last.get("outcome") or "never run"
        print(f"{account.get('email', owner)}: {found['remote']}  last run {last.get('at', '-')}: {said}")
    return 0


def run_backup(settings: Settings, email: str) -> int:
    """Back one account up now, in this process: what Back up now queues as a job."""
    from acervo.errors import ApiError
    from acervo.services import backup

    open_database(settings.database_path)
    _open_activity_log(settings)
    owner = _owner(email)
    if owner is None:
        return 2
    try:
        outcome = backup.run(settings, owner)
    except ApiError as failure:
        print(failure.message, file=sys.stderr)
        return 2
    if outcome is None:
        print(f"{email} has set no repository (Settings ▸ Data ▸ Back up to git).", file=sys.stderr)
        return 2
    print(f"{outcome.outcome} {outcome.commit}: {outcome.words:,} words, {outcome.pictures:,} pictures"
          + (f" ({outcome.missing} named but missing)" if outcome.missing else "")
          + (f"\n{outcome.message}" if outcome.message else ""))
    return 0


def seed(settings: Settings, email: str) -> int:
    open_database(settings.database_path)
    owner = accounts.by_email(email)
    if owner is None:
        print(f"No account for {email}. Create one first with `accounts create`.", file=sys.stderr)
        return 2

    held = graph.held_ids(owner["id"])
    changes: dict[str, list[dict[str, Any]]] = defaultdict(list)
    skipped = 0
    for name, row in seed_data.demo_records(owner["id"]):
        if row["id"] in held:
            # The graph route is not the old per-record create: re-posting a stored record at
            # revision zero is a stale write, not a no-op. Skipping by id is what makes a second run
            # harmless.
            skipped += 1
            continue
        collection = COLLECTION_BY_NAME[name]
        changes[collection.key].append(projected(collection, {**row, "revision": 0}))

    written = sum(len(records) for records in changes.values())
    if written:
        # Disposable demonstration words: enriching them would spend the owner's allowances on
        # vocabulary nobody meant to keep.
        graph.merge_graph(owner["id"], SEED_DEVICE, changes, enqueue=None)
    print(f"Seeded {written} records for {email}; {skipped} already held.")
    return 0


def show_takes(settings: Settings) -> int:
    from acervo.pronunciation import takes

    kept, size = takes.usage(settings.takes_path)
    print(f"{kept} takes, {size / 1_000_000:.1f} MB, in {settings.takes_path}")
    return 0


def prune_takes(settings: Settings, older_than_days: float, dry_run: bool) -> int:
    """Empty the take cache by hand, which is the only thing that ever empties it.

    The store is unbounded on purpose. A twelve-word loop is about seventy takes of a few hundred
    kilobytes, so a year of daily loops is single-digit gigabytes — small beside the dictionaries and
    the media volume, and both of those are managed the same way: deliberately, when you care.
    Sweeping it on a timer would quietly time-limit the thing the cache exists for, which is that a
    render abandoned half way resumes against the takes it already paid for.
    """
    from acervo.pronunciation import takes

    kept, size = takes.usage(settings.takes_path)
    if dry_run:
        stale, freed = takes.prune(settings.takes_path, older_than_days, dry_run=True)
        print(f"{stale} of {kept} takes are older than {older_than_days:g} days "
              f"({freed / 1_000_000:.1f} of {size / 1_000_000:.1f} MB). Nothing was deleted.")
        return 0
    gone, freed = takes.prune(settings.takes_path, older_than_days)
    print(f"Deleted {gone} of {kept} takes, freeing {freed / 1_000_000:.1f} MB.")
    return 0


def _owner(email: str | None) -> str | None:
    """The account a command is about: the one named, or the only one there is. None, having said
    why, when there is no such account or more than one to choose from."""
    if email:
        account = accounts.by_email(email)
        if account is None:
            print(f"There is no account for {email}.", file=sys.stderr)
            return None
        return account["id"]
    held = accounts.all_ids()
    if len(held) != 1:
        print("This server holds more than one account; name one with --owner-email.", file=sys.stderr)
        return None
    return held[0]


def anki_command(settings: Settings, command: str, email: str | None) -> int:
    """Anki by hand: the same functions the push and pull jobs run (`services/anki.py`), printing
    what they do on stderr and the result on stdout.

    A job and a command never use the robot's collection at once — whichever comes second is told the
    robot is busy — so running one of these while the server is up is safe."""
    from acervo.services import anki

    open_database(settings.database_path)
    try:
        if command == "export-state":
            result = anki.export_state(settings)
        elif command == "adopt-server":
            result = anki.adopt_server(settings)
        else:
            owner = _owner(email)
            if owner is None:
                return 2
            result = {"bootstrap": anki.bootstrap, "push": anki.push, "pull": anki.pull}[command](
                settings, owner)
    except Exception as failure:  # noqa: BLE001 - every refusal is reported in its own words
        print(f"Anki {command} failed: {getattr(failure, 'message', '') or failure}", file=sys.stderr)
        return 2
    print(json.dumps({"operation": command, **result}, indent=2, ensure_ascii=False, default=str))
    return 0


def show_story(settings: Settings, story_id: str, email: str | None) -> int:
    """A story's parts as they are stored: the text, the passages, and what each was read as.

    A reading command, and the one place a story's *audio* can be looked at without a browser. What
    it is for is the question the interface cannot answer — whether a passage carries the direction
    the writer wrote, or an empty one because the voice that answered could not take it, and where
    each passage sits in the recording.
    """
    owner = _owner(email)
    if owner is None:
        return 2

    story = graph.owned_records(owner, "stories", [story_id]).get(story_id)
    if story is None:
        print(f"There is no story {story_id} in that account.", file=sys.stderr)
        return 2
    parts = [row for row in graph.story_parts(owner, story_id) if not row.get("deleted")]
    words = [row for row in graph.story_words(owner, story_id) if not row.get("deleted")]
    print(f"{story.get('emoji') or ''} {story.get('title') or '(untitled)'}   {story_id}")
    print(f"{story.get('language')}  ·  {len(parts)} parts  ·  {len(words)} words"
          f"  ·  written by {story.get('modelId') or '-'}")
    for part in sorted(parts, key=lambda row: row.get("position", 0)):
        segments = part.get("audioSegments") or []
        directed = sum(1 for one in segments if (one.get("direction") or "").strip())
        print(f"\n{'-' * 76}\nPART {part.get('position', 0) + 1}  {part.get('heading') or ''}   {part['id']}")
        print(f"  picture: {part.get('imageRef') or '(none)'}"
              f"{'  ' + (part.get('failureReason') or '') if part.get('failureReason') else ''}")
        print(f"  recording: {part.get('audioRef') or '(none)'}")
        if part.get("audioRef"):
            print(f"             {part.get('audioProviderId')}:{part.get('audioModelId')}"
                  f"  voice {part.get('audioVoice')}  ·  {len(segments)} passages, {directed} directed")
        print(f"  text: {part.get('text') or ''}")
        for index, one in enumerate(segments, 1):
            print(f"    {index:>2}. [{float(one.get('start') or 0):6.2f}-{float(one.get('end') or 0):6.2f}] "
                  f"{one.get('direction') or '(no direction sent)'}")
            print(f"        {(one.get('text') or '').strip()!r}")
    return 0


def serve(settings: Settings, host: str, port: int) -> int:
    import uvicorn

    from acervo.access_log import quiet_health_probes
    from acervo.api.app import API_ROOT, create_app

    config = uvicorn.Config(create_app(settings), host=host, port=port, log_level="info")
    quiet_health_probes(f"{API_ROOT}/health")
    uvicorn.Server(config).run()
    return 0


def providers(settings: Settings) -> int:
    """Print the providers this server may call, and whose account each one spends.

    It calls nothing and spends nothing: every line comes from the server's own store, and is what
    Settings ▸ Providers shows. A laptop tool's providers are `providers.local.json`, which this does
    not read.
    """
    from acervo.services.providers import load

    open_database(settings.database_path)
    found = load(settings)
    if not len(found):
        print("No providers. Add them in Settings ▸ Providers.")
    for row in found:
        why = row.reason()
        print(f"{'yes' if why is None else 'no ':>3}  {row.label} ({row.id}, {row.family.label})")
        for kind in row.kinds:
            print(f"     {kind:<9} {', '.join(row.models_for(kind))}")
        # The same facts Settings ▸ Providers renders. Four characters at each end of a key is the
        # whole disclosure, here as there.
        if row.credential.key:
            print(f"     key       {row.key_hint()}")
        elif row.credential.file:
            print("     key       a credentials file")
        for name, value in row.settings.items():
            print(f"     setting   {name}={value}")
        if (account := row.identity()) is not None:
            print(f"     account   {account}")
        if row.check is not None:
            print(f"     checked   {row.checked_at}: {row.check.said}")
        if why is not None:
            print(f"     why not   {why}")
    return 0


def call_timings(settings: Settings) -> int:
    """How long each job actually takes, per model, from the call log.

    The reading a timeout should be set from. A bound picked by feel is either so long that a dead
    connection reads as a hung page — two minutes of "Writing a brief…" for a brief that takes two
    seconds — or so short that a legitimately slow answer is thrown away. The durations have been
    recorded all along; this is the part that was missing.
    """
    path = settings.call_log_path
    if not path or not path.exists():
        print(f"No call log at {path or '(disabled)'}.")
        return 1
    # Rotated files too, oldest first, so a summary is not silently a summary of the last few hours.
    lines: list[str] = []
    for file in activity.rotated(path):
        lines.extend(file.read_text(encoding="utf-8", errors="replace").splitlines())

    rows = journal.summarise(lines)
    if not rows:
        print(f"{len(lines)} line(s) in {path}, none of them a model call.")
        return 1
    print(f"{'job':10} {'provider:model':46} {'ok':>4} {'fail':>5} "
          f"{'median':>7} {'p95':>7} {'worst':>7} {'lost':>8}")
    for row in rows:
        print(f"{row.caller:10} {row.pair:46} {row.answered:4d} {row.failed:5d} "
              f"{row.at(.5):6.2f}s {row.at(.95):6.2f}s {row.at(1):6.2f}s {row.lost:7.2f}s")
    slowest = max(row.at(1.0) for row in rows)
    print(f"\nSlowest answer seen: {slowest:.2f}s. A timeout wants headroom over that, not over a "
          f"guess — and a call past it is not slow, it is gone.")
    # What each model's answers needed correcting, from the checks that run inside the chain, and how
    # many were kept in doubt or not checked at all. A pair passed over by a check is a `fail` above,
    # with its sentence in `admin log --failed`.
    corrected = journal.fixes(lines)
    if corrected:
        print(f"\n{'job':10} {'provider:model':46} {'ok':>4}  corrected")
        for fixed in corrected:
            listed = ", ".join(f"{label} ×{count}" for label, count in fixed.fields.items())
            print(f"{fixed.caller:10} {fixed.pair:46} {fixed.answers:4d}  {listed}")
    return 0


def show_log(settings: Settings, identifier: str, failed: bool, lines: int) -> int:
    """The three logs as one account of what happened, in the order it happened.

    The model-call log, the job log and the activity log are each written for their own question,
    and "why did that not happen" usually crosses all three: a job that failed, the provider that
    refused it, the request that was told no. Each line says which file it came from.

    With an id, everything filed under it — a job's id shows the job, its steps and every model call
    and take made on its behalf; a request's shows what it was refused and what it had asked of a
    model; an operation's, read off the loop generator's own log, leads back to the job. Without
    one, the most recent lines; `--failed` keeps only the ones that went wrong.
    """
    sources = {"call": settings.call_log_path, "job": settings.job_log_path,
               "act": settings.activity_log_path}
    found = activity.select(activity.entries(sources), identifier=identifier, failed=failed)
    if not found:
        what = f"filed under {identifier}" if identifier else "to show"
        print(f"Nothing {what}{' that failed' if failed else ''} in "
              f"{', '.join(str(path) for path in sources.values() if path)}.")
        return 1
    # Everything about one id is the point of asking for it; otherwise the newest are.
    for when, level, source, text in (found if identifier else found[-lines:]):
        print(f"{when} {source:<4} {level:<7} {text}")
    return 0


def open_jobs(settings: Settings, as_json: bool) -> int:
    """What a deploy reads before it touches anything: how many jobs are open, and of what kind."""
    open_database(settings.database_path)
    held = jobs.open_jobs()
    by_kind: dict[str, int] = defaultdict(int)
    for job in held:
        by_kind[job["kind"]] += 1
    if as_json:
        print(json.dumps({"open": len(held), "byKind": dict(sorted(by_kind.items()))}))
    elif not held:
        print("No jobs are open.")
    else:
        kinds = ", ".join(f"{count} {kind}" for kind, count in sorted(by_kind.items()))
        print(f"{len(held)} job(s) open ({kinds}).")
    return 0


def list_jobs(settings: Settings, limit: int = 30) -> int:
    """Recent jobs and why the failed ones failed.

    It listed only *open* jobs and printed neither `error` nor `message`, so the one thing an
    operator comes here for — a render that failed and the sentence saying why — was the one thing
    it could not show. The message is indented under its job rather than run onto the row, because a
    provider's own wording is a sentence and not a column.
    """
    open_database(settings.database_path)
    held = jobs.latest(limit)
    if not held:
        print("No jobs have run.")
        return 0
    for job in held:
        subject = job["subject"] or {}
        print(f"{job['id']}  {job['state']:<10} {job['kind']:<16} "
              f"{subject.get('kind', '')}:{subject.get('id', '')}  {job['createdAt']}")
        if job.get("error") or job.get("message"):
            said = " ".join(str(job.get("message") or "").split())
            print(f"    {job.get('error') or ''}{': ' if job.get('error') and said else ''}{said}")
    return 0


def cancel_jobs(settings: Settings, job_id: str | None, wait: float) -> int:
    """Cancel every open job (or one), and wait for the runner to let go of the running ones.

    Cancellation is cooperative: the runner stops at its next check, between model calls. A call
    already in flight is abandoned rather than waited out — after `wait` seconds the job is closed
    as cancelled whether or not the runner has agreed, because the process is about to stop anyway.
    """
    open_database(settings.database_path)
    if job_id is None:
        running = jobs.cancel_all()
    else:
        job = next((j for j in jobs.open_jobs() if j["id"] == job_id), None)
        if job is None:
            print(f"No open job {job_id}.", file=sys.stderr)
            return 2
        jobs.request_cancel(job["ownerId"], job_id)
        running = [job] if job["state"] == "running" else []
    deadline = time.monotonic() + max(0.0, wait)
    while running and time.monotonic() < deadline:
        still = {j["id"] for j in jobs.open_jobs() if j["state"] == "running"}
        running = [j for j in running if j["id"] in still]
        if running:
            time.sleep(0.5)
    if running:
        abandoned = jobs.abandon_running()
        print(f"Abandoned {abandoned} job(s) still in a model call.")
    print("Cancelled." if job_id else "Every open job is cancelled.")
    return 0


def vocabulary_named(owner: str, given: str) -> dict[str, Any] | None:
    """One of the owner's vocabularies, by id, by name, or by a language code only one of them has.

    Anything else prints the vocabularies there are, so the next try can name one.
    """
    kept = graph.owner_vocabularies(owner)
    wanted = given.strip().lower()
    for match in (
        [one for one in kept if one["id"] == given.strip()],
        [one for one in kept if (one.get("displayName") or "").lower() == wanted],
        [one for one in kept if one["language"].lower() == wanted],
    ):
        if len(match) == 1:
            return match[0]
    print(f"No one vocabulary is called {given!r}. The vocabularies are:", file=sys.stderr)
    for one in kept:
        print(f"  {one['id']}  {one['language']:<8}  {one.get('displayName') or ''}", file=sys.stderr)
    return None


def show_map(settings: Settings, email: str, given: str) -> int:
    """A vocabulary's map as last drawn: its fingerprint, its size, and whether its regions are named.

    Reading only. It never draws: that is the route's, which is the one place that knows when a map
    is out of date.
    """
    from acervo.services import meaning

    open_database(settings.database_path)
    owner = accounts.by_email(email)
    if owner is None:
        print(f"No account for {email}.", file=sys.stderr)
        return 2
    vocabulary = vocabulary_named(owner["id"], given)
    if vocabulary is None:
        return 2
    name = vocabulary.get("displayName") or vocabulary["language"]
    stored = meaning.stored_map(settings, owner["id"], vocabulary["id"])
    if stored is None:
        print(f"No map of {name} has been drawn for {email} yet; opening the map draws it.")
        return 0
    regions = [r for r in stored["regions"] if r["level"] == "region"]
    print(f"{name}  ·  {stored['senses']} senses  ·  {stored['words']} words  ·  "
          f"{len(regions)} regions  ·  names {stored['names']}")
    print(f"fingerprint {stored['fingerprint']}  ·  model {stored['model']}")
    for region in stored["regions"]:
        labels = region["labels"]
        indent = "    " if region["level"] == "hood" else ""
        print(f"{indent}{region['id']:>4}  {region['count']:>4}  {labels.get('name') or '-':<32}"
              f"{' · '.join(labels.get('words') or [])}")
    return 0


def export_map(settings: Settings, email: str, given: str, output: str) -> int:
    """Every sense of a vocabulary with the text and the vector the map was drawn from, one JSON line
    each — for the discovery experiment, which then needs no encoder of its own."""
    import json

    from acervo.services import meaning

    open_database(settings.database_path)
    owner = accounts.by_email(email)
    if owner is None:
        print(f"No account for {email}.", file=sys.stderr)
        return 2
    vocabulary = vocabulary_named(owner["id"], given)
    if vocabulary is None:
        return 2
    rows = meaning.vectors(settings, owner["id"], vocabulary["id"])
    with open(output, "w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"Wrote {len(rows)} senses to {output}.")
    return 0


def enqueue_missing(settings: Settings, email: str, given: str, limit: int, dry_run: bool) -> int:
    """Queue ordinary `enrich` jobs for words that are missing something.

    The corner case the event-driven design leaves: words that existed before it, or an import that
    asked for nothing. It is the same job, the same steps and the same progress view as a save's —
    not a second pipeline — and nothing runs it on a schedule.
    """
    from acervo.work.enrich import incomplete

    open_database(settings.database_path)
    owner = accounts.by_email(email)
    if owner is None:
        print(f"No account for {email}.", file=sys.stderr)
        return 2
    vocabulary = vocabulary_named(owner["id"], given) if given else None
    if given and vocabulary is None:
        return 2
    words = incomplete(settings, owner["id"], vocabulary=vocabulary["id"] if vocabulary else "", limit=limit)
    for word in words:
        print(f"{word['headword']}  {', '.join(word['lacking'])}")
        if not dry_run:
            jobs.enqueue(owner["id"], "enrich", trigger="backfill",
                         subject_kind="lexeme", subject_id=word["id"])
    what = "would be enriched" if dry_run else "queued"
    print(f"{len(words)} word(s) {what}.")

    # And the music kept before a kept bed was given its own: the same `music` job keeping one
    # queues, replaying the bed from its family and seed. Not per vocabulary — a bed belongs to none.
    beds = [bed for bed in graph.owner_beds(owner["id"]) if not bed.get("audioRef")]
    for bed in beds:
        print(f"music  {bed['styleId']}  seed {bed['seed']}  kept {bed['createdAt'][:10]}")
        if not dry_run:
            jobs.enqueue(owner["id"], "music", trigger="backfill",
                         subject_kind="bed", subject_id=bed["id"])
    what = "would be given their music" if dry_run else "queued for their music"
    print(f"{len(beds)} kept bed(s) {what}.")
    return 0


def show_samples(settings: Settings) -> int:
    from acervo.loops import samples

    kept, size = samples.usage(settings.samples_path)
    print(f"{kept} style samples, {size / 1_000_000:.1f} MB, in {settings.samples_path}")
    return 0


def clear_samples(settings: Settings, dry_run: bool) -> int:
    """Empty the style samples. The warming job makes them again after the next start, and a tap
    makes one the job has not reached."""
    from acervo.loops import samples

    gone, freed = samples.clear(settings.samples_path, dry_run=dry_run)
    verb = "Would delete" if dry_run else "Deleted"
    print(f"{verb} {gone} style samples, {freed / 1_000_000:.1f} MB.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="acervo.admin", description="Manage an Acervo server.")
    commands = parser.add_subparsers(dest="command", required=True)

    account_parser = commands.add_parser("accounts", help="accounts")
    account_commands = account_parser.add_subparsers(dest="account_command", required=True)
    create = account_commands.add_parser("create", help="create an account, reading the password from stdin")
    create.add_argument("--email", required=True)
    delete = account_commands.add_parser(
        "delete", help="delete an account, its rows and the files only it names, after a snapshot")
    delete.add_argument("--email", required=True)
    delete.add_argument("--dry-run", action="store_true", help="say what would go, delete nothing")

    snapshots_parser = commands.add_parser("snapshots", help="the database's own copies")
    snapshot_commands = snapshots_parser.add_subparsers(dest="snapshot_command", required=True)
    snapshot_commands.add_parser("list", help="every snapshot, oldest first")
    snapshot_commands.add_parser("take", help="take one now; kept until deleted by hand")
    restore_parser = snapshot_commands.add_parser(
        "restore", help="put a snapshot in place of the database; only with the server stopped")
    restore_parser.add_argument("name", help="as `snapshots list` shows it")

    backup_parser = commands.add_parser("backup", help="the git backup of each account's words and pictures")
    backup_commands = backup_parser.add_subparsers(dest="backup_command", required=True)
    backup_commands.add_parser("show", help="each account's repository and its last run")
    run_backup_parser = backup_commands.add_parser("run", help="back one account up now")
    run_backup_parser.add_argument("--email", required=True)

    seed_parser = commands.add_parser("seed", help="insert disposable demonstration vocabulary")
    seed_parser.add_argument("--owner-email", required=True)

    commands.add_parser("providers", help="the providers this server may call, and as whom")

    anki_parser = commands.add_parser("anki", help="Anki by hand: what the push and pull jobs do")
    anki_commands = anki_parser.add_subparsers(dest="anki_command", required=True)
    for name, text in (
        ("bootstrap", "make the first collection on an empty Anki server, and switch the loop on"),
        ("push", "bring Anki up to date with the vocabulary now"),
        ("pull", "read Anki's review state and history now"),
        ("export-state", "print what a pull would read, storing nothing"),
        ("adopt-server", "take over an Anki server a device has already uploaded to"),
    ):
        one = anki_commands.add_parser(name, help=text)
        one.add_argument("--owner-email", default=None,
                         help="whose vocabulary, where the server holds more than one account")

    commands.add_parser("calls", help="how long each job takes per model, from the call log")

    log_parser = commands.add_parser("log", help="the three logs as one, in the order it happened")
    log_parser.add_argument("id", nargs="?", default="",
                            help="a job, request or operation id: everything filed under it")
    log_parser.add_argument("--failed", action="store_true", help="only what went wrong")
    log_parser.add_argument("--lines", type=int, default=60,
                            help="how many of the newest lines, when no id is given")

    jobs_parser = commands.add_parser("jobs", help="the work the server is doing")
    job_commands = jobs_parser.add_subparsers(dest="job_command", required=True)
    open_parser = job_commands.add_parser("open", help="how many jobs are open")
    open_parser.add_argument("--json", action="store_true")
    job_commands.add_parser("list", help="every open job")
    cancel_parser = job_commands.add_parser("cancel", help="cancel open jobs")
    which = cancel_parser.add_mutually_exclusive_group(required=True)
    which.add_argument("--all", action="store_true")
    which.add_argument("job_id", nargs="?")
    cancel_parser.add_argument(
        "--wait", type=float, default=30.0,
        help="seconds to wait for the runner before abandoning a job still in a model call",
    )
    enqueue_parser = job_commands.add_parser("enqueue", help="queue work for words that lack it")
    enqueue_parser.add_argument("kind", choices=("enrich",))
    enqueue_parser.add_argument("--missing", action="store_true", required=True,
                                help="every word missing a clip search, a picture or a recording, "
                                     "and every kept bed missing its music")
    enqueue_parser.add_argument("--owner-email", required=True)
    enqueue_parser.add_argument("--vocabulary", default="", help="only this vocabulary: its id, its name, or its language")
    enqueue_parser.add_argument("--limit", type=int, default=0, help="at most this many words")
    enqueue_parser.add_argument("--dry-run", action="store_true", help="print them and queue nothing")

    story_parser = commands.add_parser("stories", help="stories, as they are stored")
    story_commands = story_parser.add_subparsers(dest="story_command", required=True)
    show_story_parser = story_commands.add_parser("show", help="one story's parts, passages and directions")
    show_story_parser.add_argument("story_id", help="the story's record id")
    show_story_parser.add_argument("--owner-email", default=None,
                                   help="whose story, where the server holds more than one account")

    takes_parser = commands.add_parser("takes", help="the loop take cache")
    take_commands = takes_parser.add_subparsers(dest="take_command", required=True)
    take_commands.add_parser("show", help="how many takes are kept, and what they weigh")
    prune_parser = take_commands.add_parser("prune", help="delete takes untouched for a while")
    prune_parser.add_argument("--older-than", type=float, default=90,
                              help="in days; a take a render used recently survives")
    prune_parser.add_argument("--dry-run", action="store_true", help="say what would go, delete nothing")

    samples_parser = commands.add_parser("samples", help="the music styles' samples")
    sample_commands = samples_parser.add_subparsers(dest="sample_command", required=True)
    sample_commands.add_parser("show", help="how many samples are kept, and what they weigh")
    clear_parser = sample_commands.add_parser("clear", help="delete every sample")
    clear_parser.add_argument("--dry-run", action="store_true", help="say what would go, delete nothing")

    map_parser = commands.add_parser("map", help="the meaning map")
    map_commands = map_parser.add_subparsers(dest="map_command", required=True)
    show_map_parser = map_commands.add_parser("show", help="a vocabulary's map as last drawn")
    export_map_parser = map_commands.add_parser("export", help="texts and vectors, for the discovery experiment")
    for one in (show_map_parser, export_map_parser):
        one.add_argument("--owner-email", required=True)
        one.add_argument("--vocabulary", required=True, help="its id, its name, or its language")
    export_map_parser.add_argument("--output", required=True, help="a JSON-lines file to write")

    serve_parser = commands.add_parser("serve", help="run the HTTP service")
    serve_parser.add_argument("--host", default="0.0.0.0")  # noqa: S104 - the container's own port
    serve_parser.add_argument("--port", type=int, default=8000)

    arguments = parser.parse_args(argv)
    settings = read_settings()
    if arguments.command == "calls":
        return call_timings(settings)
    if arguments.command == "log":
        return show_log(settings, arguments.id, arguments.failed, arguments.lines)
    if arguments.command == "accounts":
        if arguments.account_command == "delete":
            return delete_account(settings, arguments.email, arguments.dry_run)
        return create_account(settings, arguments.email)
    if arguments.command == "snapshots":
        if arguments.snapshot_command == "list":
            return list_snapshots(settings)
        if arguments.snapshot_command == "restore":
            return restore_snapshot(settings, arguments.name)
        return take_snapshot(settings)
    if arguments.command == "backup":
        if arguments.backup_command == "show":
            return show_backups(settings)
        return run_backup(settings, arguments.email)
    if arguments.command == "seed":
        return seed(settings, arguments.owner_email)
    if arguments.command == "providers":
        return providers(settings)
    if arguments.command == "anki":
        return anki_command(settings, arguments.anki_command, arguments.owner_email)
    if arguments.command == "stories":
        return show_story(settings, arguments.story_id, arguments.owner_email)
    if arguments.command == "map":
        if arguments.map_command == "show":
            return show_map(settings, arguments.owner_email, arguments.vocabulary)
        return export_map(settings, arguments.owner_email, arguments.vocabulary, arguments.output)
    if arguments.command == "takes":
        if arguments.take_command == "show":
            return show_takes(settings)
        return prune_takes(settings, arguments.older_than, arguments.dry_run)
    if arguments.command == "samples":
        if arguments.sample_command == "show":
            return show_samples(settings)
        return clear_samples(settings, arguments.dry_run)
    if arguments.command == "jobs":
        if arguments.job_command == "open":
            return open_jobs(settings, arguments.json)
        if arguments.job_command == "list":
            return list_jobs(settings)
        if arguments.job_command == "enqueue":
            return enqueue_missing(settings, arguments.owner_email, arguments.vocabulary,
                                   arguments.limit, arguments.dry_run)
        return cancel_jobs(settings, None if arguments.all else arguments.job_id, arguments.wait)
    return serve(settings, arguments.host, arguments.port)


if __name__ == "__main__":
    raise SystemExit(main())
