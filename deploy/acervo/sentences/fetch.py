"""Fetch the corpus's sentence model, as `pin.json` beside this file names it.

    python fetch.py FOLDER --pin pin.json

The corpus can download it itself (`speech-retrieval models download-sentences`), but only once its
wheel is installed, and then every new version of the wheel would fetch these 565 MB again. So this
runs before the wheel, with nothing but the standard library.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.request
from pathlib import Path

ATTEMPTS = 3


def fetch(url: str, target: Path, expected: str) -> None:
    digest = hashlib.sha256()
    with urllib.request.urlopen(url, timeout=60) as response, target.open("wb") as file:
        while block := response.read(1 << 20):
            digest.update(block)
            file.write(block)
    if digest.hexdigest() != expected:
        raise ValueError(f"{target.name} has the digest {digest.hexdigest()}, not {expected}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--pin", type=Path, required=True)
    args = parser.parse_args()
    pin = json.loads(args.pin.read_text(encoding="utf-8"))
    args.folder.mkdir(parents=True, exist_ok=True)
    for name, source in pin["files"].items():
        url = f"https://huggingface.co/{source['repository']}/resolve/{source['revision']}/{name}"
        for attempt in range(1, ATTEMPTS + 1):
            try:
                fetch(url, args.folder / name, source["sha256"])
                break
            except (OSError, ValueError) as error:
                print(f"{name}, attempt {attempt}: {error}", file=sys.stderr)
                if attempt == ATTEMPTS:
                    raise
                time.sleep(5 * attempt)
    # What the corpus looks for: it uses the folder only when the identity is the one it was tuned on.
    (args.folder / "model.json").write_text(
        json.dumps({"identity": pin["identity"], "license": "MIT"}, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
