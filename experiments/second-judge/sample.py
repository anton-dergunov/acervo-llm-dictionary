"""Draw the second judge's sample: severity-3 claims of the first judge, as compact packets.

    cd experiments/second-judge
    ../../.venv/bin/python sample.py          # writes packets.jsonl, prints the counts

Takes 10 claims per vocabulary at random from `../compose-judge/runs/full/results.json`, IPA claims
excluded (the Wiktionary and eSpeak NG pass checked those fields afterwards). Within a vocabulary the
sample follows where the claims are, so a category's share of the sample is its share of the claims;
`report.py` weights by each vocabulary's population to estimate the overall rate.

A packet carries the claim, the original part at its path (from the compose file's `draftBefore`)
and what the first judge's correction made of it, trimmed to what a reader judges.
Packets are ordered round-robin over vocabularies, so any batch of 25 mixes languages.
"""

from __future__ import annotations

import collections
import json
import random
import re
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
RESULTS = HERE.parent / "compose-judge" / "runs" / "full" / "results.json"
STARTER = ROOT / "data" / "starter"
PER_VOCABULARY = 10
SEED = 20261203
DROP = {"id", "order", "definitionLang", "textLang", "translationLang", "origin", "sourceAttestationId",
        "modelId", "videoRef", "videoTitle", "videoChannel", "videoStart", "videoEnd", "clipRef",
        "imageRef", "emotion", "images", "emoji", "matchedForm", "matchedTranslationForm", "was"}


def is_ipa(category: str) -> bool:
    return "ipa" in category


def trim(value: Any) -> Any:
    """Only what a reader judges: no ids, provenance, media or empty fields."""
    if isinstance(value, dict):
        out = {k: trim(v) for k, v in value.items() if k not in DROP}
        return {k: v for k, v in out.items() if v not in (None, [], {}, "")}
    if isinstance(value, list):
        return [trim(v) for v in value]
    return value


def at(entry: dict[str, Any], path: str) -> Any:
    """The value at a path like `senses[1].examples[0].text`; None when it is not there."""
    value: Any = entry
    for name, index in re.findall(r"([A-Za-z]+)(?:\[(\d+)\])?", path):
        if not isinstance(value, dict) or name not in value:
            return None
        value = value[name]
        if index:
            if not isinstance(value, list) or int(index) >= len(value):
                return None
            value = value[int(index)]
    return value


def corrected_part(corrected: dict[str, Any], path: str) -> Any:
    """What the correction made of the part at `path`."""
    match = re.match(r"senses\[(\d+)\]", path)
    if match:
        was = int(match.group(1))
        senses = [s for s in corrected.get("senses") or [] if s.get("was") == was]
        return trim(senses) if senses else "(this sense was removed)"
    if path == "senses":
        new = [s for s in corrected.get("senses") or [] if s.get("was") is None]
        return trim(new) if new else "(no sense added)"
    root = re.match(r"[A-Za-z]+", path).group(0)
    return trim(corrected.get(root))


def original_part(draft: dict[str, Any], path: str) -> Any:
    if path == "senses":
        return [s.get("definition") for s in draft.get("senses") or []]
    return trim(at(draft, path))


def main() -> None:
    results = json.loads(RESULTS.read_text())
    by_vocab: dict[str, list[tuple[str, int, dict]]] = collections.defaultdict(list)
    for key, value in results.items():
        if not value.get("corrected"):
            continue
        for index, fault in enumerate(value.get("faults") or []):
            if fault.get("severity") == 3 and not is_ipa(fault.get("category", "")):
                by_vocab[key.split("/")[0]].append((key, index, fault))

    rng = random.Random(SEED)
    chosen: dict[str, list[dict]] = {}
    skipped = collections.Counter()
    for vocab in sorted(by_vocab):
        packets: list[dict] = []
        for key, index, fault in rng.sample(by_vocab[vocab], min(PER_VOCABULARY, len(by_vocab[vocab]))):
            compose = STARTER / vocab / "compose" / f"{key.split('/', 1)[1]}.json"
            draft = json.loads(compose.read_text()).get("draftBefore") if compose.exists() else None
            if not draft:
                skipped["no draftBefore"] += 1
                continue
            packets.append({
                "id": f"{key}#{index}",
                "language": vocab,
                "headword": draft["headword"],
                "pos": draft.get("pos"),
                "shortGloss": draft.get("shortGloss"),
                "category": fault["category"],
                "path": fault.get("path"),
                "quote": fault.get("quote"),
                "claim": fault.get("why"),
                "original": original_part(draft, fault.get("path") or ""),
                "corrected": corrected_part(results[key]["corrected"], fault.get("path") or ""),
            })
        chosen[vocab] = packets

    ordered = [p for row in zip(*chosen.values()) for p in row]
    ordered += [p for packets in chosen.values() for p in packets[min(map(len, chosen.values())):]]
    with (HERE / "packets.jsonl").open("w") as out:
        for packet in ordered:
            out.write(json.dumps(packet, ensure_ascii=False) + "\n")

    population = collections.Counter(f["category"] for items in by_vocab.values() for _, _, f in items)
    sampled = collections.Counter(p["category"] for p in ordered)
    print(f"{len(ordered)} packets; skipped {dict(skipped)}")
    for category, n in population.most_common():
        print(f"  {category:24} population {n:5}  sampled {sampled[category]:3}")


if __name__ == "__main__":
    main()
