"""Ten words read side by side, blind: written without the dictionary entry, close to it, and filling its gaps.

    .venv/bin/python experiments/article-benchmark/read_references.py serve     # then open the address it prints
    .venv/bin/python experiments/article-benchmark/read_references.py score

Standard library only. The versions of a word are shuffled with a fixed seed and shown as A, B and C; the page
never says which is which. Every tap is saved at once to `judged/ref-reading/labels.json`, so closing the tab
loses nothing. Open it through the server, never as a file. `score` says how often each version was called the
best and the worst.
"""

from __future__ import annotations

import argparse
import collections
import html
import json
import random
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
LABELS = HERE / "judged" / "ref-reading" / "labels.json"
MODEL = "flash"
VERSIONS = ("none", "faithful", "expand")
SEED = 20261224
# Chosen before anything was judged: languages the reader checks, four many-meanings words, four slang, two nouns.
WORDS = ("es-ES/picar", "es-ES/echar", "en-US/draw", "ru/ключ", "es-ES/molar", "es-ES/dar-la-lata", "en-US/sketchy",
         "ru/халява", "es-ES/la-manzana", "ru/подушка")
_lock = threading.Lock()


def order(word: str) -> list[str]:
    """The versions of a word in the order shown."""
    shuffled = list(VERSIONS)
    random.Random(f"{SEED}:{word}").shuffle(shuffled)
    return shuffled


def drafts() -> dict[str, dict[str, Any]]:
    held: dict[str, dict[str, Any]] = {}
    for version in VERSIONS:
        with (HERE / "runs" / f"ref-{MODEL}-{version}" / "articles.jsonl").open(encoding="utf-8") as lines:
            held[version] = {row["id"]: row["draft"] for row in map(json.loads, lines)}
    return held


def article(draft: dict[str, Any]) -> str:
    e = html.escape
    out = [f"<p class=gloss>{e(draft.get('shortGloss') or '')}</p><ol>"]
    for sense in draft["senses"]:
        terms = "; ".join(", ".join(g["terms"]) for g in sense.get("glosses") or [])
        out.append(f"<li>{e(sense['definition'])} <b>{e(terms)}</b>")
        out += [f"<p class=ex>{e(x['text'])}<br><i>{e(x.get('translation') or '')}</i></p>" for x in sense.get("examples") or []]
        out.append("</li>")
    out.append("</ol>")
    out += [f"<p class=note>{e(note)}</p>" for note in draft.get("notes") or []]
    return "".join(out)


def labels() -> dict[str, dict[str, str]]:
    return json.loads(LABELS.read_text(encoding="utf-8")) if LABELS.exists() else {}


STYLE = """body{font:17px/1.45 system-ui,sans-serif;margin:0 auto;max-width:1100px;padding:16px;background:#f6f4ef;color:#1d2a26}
.row{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}.card{background:#fff;border-radius:10px;padding:12px;font-size:15px}
ol{padding-left:20px}.ex{margin:4px 0;color:#333}.ex i,.gloss{color:#677}.note{border-left:3px solid #cba;padding-left:8px}
button{font:inherit;padding:8px 14px;margin:3px;border:1px solid #aba;border-radius:8px;background:#fff}
button.on{background:#0f6e5f;color:#fff}h2{margin:36px 0 8px}"""
SCRIPT = """let L=__LABELS__;function paint(){document.querySelectorAll('button').forEach(b=>
b.classList.toggle('on',(L[b.dataset.w]||{})[b.dataset.q]===b.dataset.v))}
document.querySelectorAll('button').forEach(b=>b.onclick=async()=>{const {w,q,v}=b.dataset;
const r=await fetch('/label',{method:'POST',body:JSON.stringify({w,q,v})}).catch(()=>null);
if(!r||!r.ok){alert('Not saved: is the server still running?');return}(L[w]=L[w]||{})[q]=v;paint()});paint()"""


def page() -> str:
    held, parts = drafts(), []
    for number, word in enumerate(WORDS, 1):
        shown = order(word)
        cards = "".join(f"<div class=card><b>{letter}</b>{article(held[version][word])}</div>"
                        for letter, version in zip("ABC", shown))
        asks = "".join(
            f"<div>{text} " + "".join(f"<button data-w='{word}' data-q='{field}' data-v='{value}'>{value}</button>"
                                      for value in ("A", "B", "C", "no difference")) + "</div>"
            for field, text in (("best", "Best to learn from:"), ("worst", "Worst:")))
        parts.append(f"<h2>{number}. {html.escape(held['none'][word]['headword'])}</h2><div class=row>{cards}</div>{asks}")
    script = SCRIPT.replace("__LABELS__", json.dumps(labels()))
    return (f"<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'><title>Three versions</title>"
            f"<style>{STYLE}</style><h1>Which article is better?</h1>{''.join(parts)}<script>{script}</script>")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_: Any) -> None:
        pass

    def reply(self, status: int, body: bytes = b"") -> None:
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        self.reply(200, page().encode()) if self.path == "/" else self.reply(404)

    def do_POST(self) -> None:  # noqa: N802
        said = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        if said.get("w") not in WORDS or said.get("q") not in ("best", "worst") or said.get("v") not in ("A", "B", "C", "no difference"):
            return self.reply(400)
        with _lock:
            held = labels()
            held.setdefault(said["w"], {})[said["q"]] = said["v"]
            LABELS.parent.mkdir(parents=True, exist_ok=True)
            LABELS.write_text(json.dumps(held, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        self.reply(200)


def score(held: dict[str, dict[str, str]]) -> dict[str, dict[str, int]]:
    """How often each version was called the best and the worst."""
    counts: dict[str, collections.Counter[str]] = {"best": collections.Counter(), "worst": collections.Counter()}
    for word, said in held.items():
        for field, letter in said.items():
            counts[field][order(word)["ABC".index(letter)] if letter in "ABC" else letter] += 1
    return {field: dict(count) for field, count in counts.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("serve", "score"))
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8767)
    args = parser.parse_args()
    if args.action == "score":
        print(json.dumps(score(labels()), ensure_ascii=False, indent=1))
        return
    page()   # a missing run is said here, not in the browser
    print(f"Open http://{args.host}:{args.port}/  (saved to {LABELS})", flush=True)
    ThreadingHTTPServer((args.host, args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
