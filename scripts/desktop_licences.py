"""Write the licences of everything Acervo Desktop carries that is somebody else's, into one text file.

Run by `scripts/build_desktop.sh` with the interpreter being shipped, so what it lists is what is there:

    python3.12 -I scripts/desktop_licences.py <destination>
"""

from __future__ import annotations

import json
import re
import sys
import tarfile
from importlib.metadata import Distribution, distributions
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RULE = "\n" + "=" * 78 + "\n"
LICENCE_FILE = re.compile(r"(licen[cs]e|copying|notice|authors)", re.IGNORECASE)
TEXT = {"", ".txt", ".md", ".rst", ".apache", ".bsd"}

PYTHON = """Python 3.12, https://www.python.org, under the Python Software Foundation Licence; the build is
python-build-standalone, https://github.com/astral-sh/python-build-standalone."""
WHISPER = """Whisper base, OpenAI's speech recogniser, https://github.com/openai/whisper, MIT, as converted for
CTranslate2 at https://huggingface.co/Systran/faster-whisper-base, MIT."""


def packages() -> list[str]:
    found = {(one.metadata["Name"] or "").lower(): one for one in distributions()}
    return [_package(found[name]) for name in sorted(found) if name]


def _package(one: Distribution) -> str:
    about = one.metadata
    named = about.get("License-Expression") or "; ".join(
        each.rsplit(" :: ", 1)[-1] for each in about.get_all("Classifier") or [] if each.startswith("License ::")
    ) or (about.get("License") or "see its page").splitlines()[0]
    home = about.get("Home-page") or next(
        (each.split(",", 1)[1].strip() for each in about.get_all("Project-URL") or []), "")
    texts = []
    for file in one.files or []:
        if LICENCE_FILE.search(file.name) and file.suffix.lower() in TEXT:
            path = Path(str(one.locate_file(file)))
            if path.is_file():
                texts.append(path.read_text(encoding="utf-8", errors="replace").strip())
    return "\n\n".join([f"{about['Name']} {one.version}\nLicence: {named}\n{home}".strip(), *texts])


def interface() -> list[str]:
    """The packages built into the interface: every one the lock file does not mark as for development."""
    lock = json.loads((ROOT / "web" / "package-lock.json").read_text(encoding="utf-8"))
    entries = []
    for path, about in sorted(lock["packages"].items()):
        folder = ROOT / "web" / path
        if not path or about.get("dev") or about.get("devOptional") or not folder.is_dir():
            continue
        texts = [each.read_text(encoding="utf-8", errors="replace").strip()
                 for each in sorted(folder.iterdir()) if each.is_file() and LICENCE_FILE.match(each.name)]
        name = path.rsplit("node_modules/", 1)[-1]
        entries.append("\n\n".join(
            [f"{name} {about.get('version', '')}\nLicence: {about.get('license', 'see its page')}", *texts]))
    return entries


def music() -> str:
    """Whose instruments the loops' recorded music is played on, which each recording names itself."""
    pin = json.loads((ROOT / "deploy/acervo/lexibeat/pin.json").read_text(encoding="utf-8"))["recordings"]
    with tarfile.open(ROOT / "vendor/lexibeat-beds" / pin["file"]) as packed:
        beds = json.load(packed.extractfile(f"{pin['root']}/manifest.json"))["beds"].values()
    return "\n".join([
        "The loops' music: composed by LexiBeat, https://github.com/anton-dergunov/lexibeat, on recordings of",
        "instruments that were changed in pitch and mixed.", *sorted({one for bed in beds for one in bed["credits"]}),
        "CC-BY 3.0 is https://creativecommons.org/licenses/by/3.0/; CC0-1.0 gives its recordings to everybody.",
        "The piano is at https://archive.org/details/SalamanderGrandPianoV3."])


def data() -> list[str]:
    def read(path: str) -> str:
        return (ROOT / path).read_text(encoding="utf-8", errors="replace").strip()

    entries = [WHISPER]
    for language, pin in json.loads(read("deploy/acervo/strokes/pin.json"))["datasets"].items():
        about = pin.get("credit") or f"{pin['package']} {pin['version']}, {pin['url']}"
        entries.append(f"How characters are written ({language}): {about}\nLicence: {pin['licence']}\n\n"
                       + read(f"vendor/strokes/{language}/{pin['licenceFile']}"))
    accents = json.loads(read("deploy/acervo/accents/pin.json"))
    entries.append(f"Where Japanese words' pitch falls: {accents.get('credit') or accents.get('url', '')}\n\n"
                   + read("vendor/accents/LICENSE.txt"))
    entries.append(music())
    entries.append("The interface's fonts\n\n" + read("web/src/fonts/OFL.txt"))
    return entries


def main(destination: str) -> None:
    parts = ["What Acervo Desktop carries that other people made, and the licence each is under.",
             PYTHON, *data(), *packages(), *interface()]
    Path(destination).write_text(RULE.join(parts) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
