# The spoken-usage-retrieval service, from the wheel pinned in pin.json beside this file.
#
# The image is Acervo's rather than that repository's, which is what its own contract asks for: the
# package never self-daemonizes, and process supervision, volumes, the URL and credentials are the
# host's. That also keeps the base image, the user and the healthcheck under the rules this
# deployment already lives by. See docs/features/spoken-clips.md §2.1–§2.3.
#
# The wheel reaches the build context through vendor/speech/, which scripts/fetch_speech.sh fills
# and scripts/package_acervo_server.sh carries into the release archive — the server builds from
# the extracted release, so an artifact that is not in the archive is not in the build context.
# Pinned by digest, in all four Dockerfiles alike. The tag moves whenever upstream republishes it —
# three times in three weeks — and a build that follows it throws away every layer below, reinstalling
# what had not changed. Upgrading the base is editing this digest, in all four
# (docs/operations/deployment.md, "What a deploy rebuilds").
FROM python:3.12-slim-bookworm@sha256:34386ef0cb081344d7ec1c103ba398e6e9f64e9ab3a1509accc92a4e24a07258

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    # Both defaults in the package are *relative* paths, which in a container means "wherever the
    # working directory happens to be". They must be set explicitly or the service quietly builds
    # its corpus somewhere that is not a mount.
    SPEECH_RETRIEVAL_DATA_DIR=/var/lib/speech/data \
    SPEECH_RETRIEVAL_CATALOGUE_DIR=/var/lib/speech/catalogues \
    # Outside /var/lib/speech/data, which is a mount and would hide it.
    SPEECH_RETRIEVAL_SENTENCE_MODEL_DIR=/opt/speech-models/sentences \
    SPEECH_RETRIEVAL_HOST=0.0.0.0 \
    SPEECH_RETRIEVAL_PORT=8000

WORKDIR /app

# The model that finds sentence ends in captions without punctuation, and in all Chinese ones: 565 MB,
# at the revisions `deploy/acervo/sentences/pin.json` names, before the wheel so that a new version of
# the wheel does not fetch it again.
COPY deploy/acervo/sentences /app/sentences-pin
RUN python /app/sentences-pin/fetch.py "$SPEECH_RETRIEVAL_SENTENCE_MODEL_DIR" --pin /app/sentences-pin/pin.json \
    && chmod -R a+rX /opt/speech-models

# No ffmpeg and no ffprobe: they are needed only by the optional audio path, which is off by
# default, and yt-dlp is reached as a Python module rather than as a system binary. No Stanza
# either — `analyzer=auto` falls back to simplemma and never downloads a model implicitly.
#
# `languages` splits Chinese, Japanese, Thai and Korean into words. Without it those are still
# searched, by character, but a word is not told from part of a longer one, and Korean and Japanese
# verbs are found only in the form typed.
#
# `sentences` runs the model above. The last line asks the package whether it accepts that model, because
# without it the corpus still works and only cuts badly, which nobody would notice.
COPY vendor/speech/*.whl /tmp/wheels/
RUN for wheel in /tmp/wheels/*.whl; do pip install --no-cache-dir "${wheel}[languages,sentences]" || exit 1; done \
    && rm -rf /tmp/wheels \
    && python -c "import os, pathlib, sys; from speech_retrieval.sentence_model import unavailable_reason; sys.exit(unavailable_reason(pathlib.Path(os.environ['SPEECH_RETRIEVAL_SENTENCE_MODEL_DIR'])))"

# `data` holds two very different things and they are mounted separately: `raw/` is acquired
# captions, which cost bandwidth and are the one thing here nothing may delete, while `index/` and
# `derived/` are rebuilt from it. `catalogues/` is the operator's channel list.
RUN mkdir -p /var/lib/speech/data/raw /var/lib/speech/data/index \
             /var/lib/speech/data/derived /var/lib/speech/data/reports \
             /var/lib/speech/catalogues \
    && chmod -R a+rwX /var/lib/speech

# **Everything below is ordered by how often it changes, rarest first**, and nothing runs after it:
# a layer is rebuilt when anything above it changed, and on the NAS each one costs seconds.
#
# `--chmod` on every `COPY`: the installer extracts a release under `umask 077`, so a copied file
# arrives owner-only and root-owned. The container runs as the deploying user and cannot open its
# own entry point — which reads as "Permission denied" from `/bin/sh` with nothing pointing at the
# cause.

# Seeding is not a convenience. An empty catalogue directory cannot be filled through the API —
# the repository only rewrites a `<language>.json` that already exists, and the schema rejects a
# catalogue with no sections — so a fresh mount would leave channel management with nothing to
# edit. `channels seed` never overwrites, which is why this can run unconditionally on every start
# rather than behind a test the entrypoint would have to get right.
COPY --chmod=755 deploy/acervo/speech/entrypoint.sh /usr/local/bin/speech-entrypoint
COPY --chmod=755 deploy/acervo/speech/serve.py /app/serve.py

# The player's target text is written by Acervo's providers rather than by a key this service holds:
# `serve.py` sends each call home to Acervo's `POST /companion/text`. So this image carries no model
# library and no provider key — only the few modules of Acervo's that the launcher imports, which
# need nothing beyond httpx, and the corpus wheel brings that. `create_app` takes both providers as
# arguments, a public entry point of that package, so the retrieval repository changes nothing. See
# docs/features/spoken-clips.md §2.13.
#
# Acervo's *server* image still never imports `speech_retrieval`, and this one never imports
# Acervo's graph, settings or database.
ENV PYTHONPATH=/app/src
COPY --chmod=755 src/acervo/__init__.py /app/src/acervo/__init__.py
COPY --chmod=755 src/acervo/access_log.py /app/src/acervo/access_log.py
COPY --chmod=755 src/acervo/trace.py /app/src/acervo/trace.py
COPY --chmod=755 src/acervo/speech /app/src/acervo/speech

EXPOSE 8000
ENTRYPOINT ["/usr/local/bin/speech-entrypoint"]
# Acervo's own entry point rather than the console script, so `create_app` is called with Acervo
# behind both provider stages. Without Acervo's address and the operator token it injects neither,
# and the service behaves exactly as `speech-retrieval serve` would.
CMD ["python", "/app/serve.py"]
