"""The maps side by side, to look at: `out/maps.html`. Private when it holds `own`, so never committed.

    .venv/bin/python experiments/map-embeddings/page.py
"""

from __future__ import annotations

import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from embed import OUT, vocabulary
from score import NOT_SUBJECTS, plane, vectors

from acervo.meaning import contours, regions

HERE = Path(__file__).parent
ARMS = {"e5-small": "Today: e5-small, on the server", "qwen3-0.6b-cluster": "Cloudflare: Qwen3 0.6B (proposed)",
        "gemini-2-topic@768": "Gemini Embedding 2 (proposed)", "gemini-1-cluster@768": "Gemini Embedding 1",
        "bge-m3": "Cloudflare: BGE-M3"}
NAMES = {"own": "Your Spanish words", "es-ES": "Spanish starter", "zh-CN": "Chinese starter"}


def drawn(job: tuple[str, str]) -> dict:
    arm, name = job
    meanings, xy, v = vocabulary(name), plane(arm, name), vectors(arm, name)
    region = regions.cut(xy)[0]
    labels = []
    for r in np.unique(region):
        inside = np.where(region == r)[0]
        x, y = xy[inside].mean(axis=0)
        labels.append([round(float(x)), round(float(y)), regions.central_words([m.headword for m in meanings], v, list(inside), 2)])
    return {"xy": [[round(float(a)), round(float(b))] for a, b in xy], "lines": contours.contours(xy), "labels": labels}


PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Maps from five embedding models</title>
<style>
:root{color-scheme:light;--bg:#f7f7f5;--card:#fff;--ink:#191919;--soft:#666;--line:#d9d9d4;--dot:#c4c4be;--a:#257de0;--b:#f47230;--c:#00b894}
@media(prefers-color-scheme:dark){:root{color-scheme:dark;--bg:#111;--card:#191919;--ink:#efefef;--soft:#9c9c9c;--line:#3a3a38;--dot:#4c4c49;--a:#338ced;--b:#e76624;--c:#00a888}}
*{box-sizing:border-box}body{margin:0;padding:24px;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,sans-serif}
h1{font-size:22px;margin:0 0 4px}p{margin:0 0 16px;color:var(--soft);max-width:70ch}
nav{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 12px}button{font:inherit;padding:5px 12px;border:1px solid var(--line);border-radius:16px;background:var(--card);color:var(--ink);cursor:pointer}
button[aria-pressed=true]{border-color:var(--ink);font-weight:600}button i{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:6px}
main{display:grid;grid-template-columns:repeat(auto-fit,minmax(360px,1fr));gap:16px}
figure{margin:0;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px}figcaption{font-weight:600}figcaption span{display:block;font-weight:400;color:var(--soft);font-size:13px}
svg{display:block;width:100%;height:auto}path{fill:none;stroke:var(--line);stroke-width:2}
circle{fill:var(--dot)}circle.on{stroke:var(--card);stroke-width:2}
text{font-size:30px;fill:var(--ink);text-anchor:middle;paint-order:stroke;stroke:var(--card);stroke-width:7px;pointer-events:none}
#tip{position:fixed;pointer-events:none;background:var(--ink);color:var(--card);padding:4px 9px;border-radius:6px;font-size:13px;display:none;z-index:2}
</style>
<h1>Maps from five embedding models</h1>
<p>Pick up to three topics. On a better map, the words of a subject sit together. Actions, Describing, Little words and Misc are last because they are not subjects, and are left out of the score. Point at a dot for its word. The label on each area is its two most central words.</p>
<nav id="names"></nav><nav id="topics"></nav><main id="maps"></main><div id="tip"></div>
<script>
const D=__DATA__,ink=["var(--a)","var(--b)","var(--c)"];let name=Object.keys(D.names)[0],picked=[];
const el=(t,p={},...k)=>{const n=Object.assign(document.createElement(t),p);n.append(...k);return n};
const esc=s=>s.replace(/[&<>"]/g,c=>`&#${c.charCodeAt(0)};`);
function start(){picked=[0,1,2,null].slice(0,3);draw()}
function draw(){
 const v=D.vocabularies[name],slot=t=>picked.indexOf(t);
 names.replaceChildren(...Object.entries(D.names).map(([k,l])=>{const b=el("button",{textContent:l,onclick(){name=k;start()}});b.setAttribute("aria-pressed",k===name);return b}));
 topics.replaceChildren(...v.topics.map((t,i)=>{const b=el("button",{onclick(){const s=slot(i);if(s>=0)picked[s]=null;else{const f=picked.indexOf(null);picked[f<0?2:f]=i}draw()}});
  if(slot(i)>=0){const d=el("i");d.style.background=ink[slot(i)];b.append(d)}b.append(t);b.setAttribute("aria-pressed",slot(i)>=0);return b}));
 maps.replaceChildren(...Object.entries(D.arms).map(([a,l])=>{const m=v.maps[a],s=v.scores[a];
  const order=m.xy.map((_,i)=>{const h=v.has[i].map(slot).filter(x=>x>=0);return[i,h.length?Math.min(...h):-1]}).sort((x,y)=>(x[1]>=0)-(y[1]>=0));
  const f=el("figure");f.innerHTML=`<figcaption>${l}<span>Of the 10 closest words, ${Math.round(s.mapSubject*100)}% share a subject (${Math.round(s.chanceSubject*100)}% by chance)</span></figcaption>
  <svg viewBox="-40 -40 1080 1080">${m.lines.map(([,p])=>{let d="";for(let i=0;i<p.length;i+=2)d+=(i?"L":"M")+p[i]+" "+p[i+1];return`<path d="${d}"/>`}).join("")}
  ${order.map(([i,s])=>`<circle data-i="${i}" cx="${m.xy[i][0]}" cy="${m.xy[i][1]}" r="${s<0?5:10}" ${s<0?"":`class="on" style="fill:${ink[s]}"`}/>`).join("")}
  ${m.labels.map(([x,y,w])=>`<text x="${Math.max(110,Math.min(890,x))}" y="${y}">${esc(w.join(", "))}</text>`).join("")}</svg>`;
  f.onpointermove=e=>{const i=e.target.dataset?.i;tip.style.display=i?"block":"none";if(i){tip.textContent=v.words[i]+" · "+(v.has[i].map(t=>v.topics[t]).join(", ")||"no topic");tip.style.left=Math.min(innerWidth-220,e.clientX+12)+"px";tip.style.top=e.clientY+14+"px"}};
  f.onpointerleave=()=>tip.style.display="none";return f}))}
start();
</script></html>"""

if __name__ == "__main__":
    names = {k: v for k, v in NAMES.items() if (OUT / "vectors" / f"e5-small.{k}.npy").exists()}
    jobs = [(arm, name) for name in names for arm in ARMS]
    with ProcessPoolExecutor(4) as pool:
        maps = dict(zip(jobs, pool.map(drawn, jobs)))
    scores = {(s["arm"], s["vocabulary"]): s for s in json.loads((HERE / "scores.json").read_text())}
    data = {"arms": ARMS, "names": names, "vocabularies": {}}
    for name in names:
        meanings = vocabulary(name)
        topics = sorted((t for t, _ in Counter(t for m in meanings for t in m.topics).most_common()), key=lambda t: t in NOT_SUBJECTS)
        data["vocabularies"][name] = {
            "topics": topics, "words": [m.headword for m in meanings],
            "has": [sorted(topics.index(t) for t in m.topics) for m in meanings],
            "maps": {arm: maps[arm, name] for arm in ARMS}, "scores": {arm: scores[arm, name] for arm in ARMS}}
    (OUT / "maps.html").write_text(PAGE.replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")), encoding="utf-8")
    print(OUT / "maps.html")
