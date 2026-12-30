"""VIZ-001: build the page from src/ and the saved map. Standard library only.

    python3 viz/build_page.py

Writes dist/cloud/ for the live site at /cloud. Its security policy allows no inline script
                         or style and no outside fonts, so those are separate files here.
                         Copy to commander-doubles-web/public/cloud/ on commander-doubles-league.
"""
import gzip
import json
import re
import shutil
import subprocess
from pathlib import Path

VIZ = Path(__file__).resolve().parent
page = (VIZ / "src/index.html").read_text(encoding="utf-8")
data = json.loads((VIZ / "data/creature_factory.json").read_text(encoding="utf-8"))
images = json.loads((VIZ / "data/card_images.json").read_text(encoding="utf-8"))
table = json.loads(gzip.decompress((VIZ / "dist/cloud/data/cards.json.gz").read_bytes()))["cards"]
facts = {c[0]: c for c in table}
for c in data["cards"]:
    c["img"] = images[c["name"]]
    extra = facts[c["name"]][5] if len(facts[c["name"]]) > 5 else {}
    c.update({k: extra[x] for k, x in (("mana", "m"), ("tapped", "t"), ("dork", "d"), ("rock", "r")) if x in extra})
def picture(key):  # same address as imageOf in src/shape.js
    i = key.rstrip("+")
    return [f"https://cards.scryfall.io/normal/{side}/{i[0]}/{i[1]}/{i}.jpg" for side in (("front", "back") if key.endswith("+") else ("front",))]


data["deck"]["commanders"] = [{"name": n, "cost": facts[n][1], "colors": facts[n][5]["c"], "type": facts[n][2], "img": [images[n]] if isinstance(images.get(n), str) else images.get(n) or picture(facts[n][4])} for n in data["deck"]["commanders"]]
reps = json.loads((VIZ / "data/reps.json").read_text(encoding="utf-8"))
data.update(json.loads((VIZ / "data/creature_factory_links.json").read_text(encoding="utf-8")))
data["meta"] = {"retrieved": reps["retrieved"], "decks": [{k: d[k] for k in ("slug", "nick", "name", "colors", "share", "ppg")} for d in reps["decks"]]}
# The deck menu: every commander's builds, each with one tournament list and the Moxfield lists that fit it
stats = json.loads(gzip.decompress((VIZ / "dist/cloud/data/stats.json.gz").read_bytes()))["builds"]
picks, mox = [json.loads((VIZ / f"data/{f}.json").read_text(encoding="utf-8")) for f in ("build_lists", "moxfield_lists")]
for d, r in zip(data["meta"]["decks"], reps["decks"]):
    kind, theirs = next((k["builds"] for k in stats if k["lists"] == r["lists"]), None), mox["decks"].get(r["lists"], {})
    found = lambda p: {k: p[k] for k in ("slug", "place", "field", "event")}
    d["builds"] = [{"name": b["name"], "what": b["what"], "share": b["who"][1], "ppg": b["stats"]["ppg"], "list": found({**r, **picks[r["lists"]][b["id"]]}), "mox": theirs.get(b["id"], [])}
                   for b in sorted(kind, key=lambda b: -b["who"][1])] if kind else [{"list": found(r), "mox": theirs.get("", [])}]
data["sixty"] = {}
for fmt in ("modern", "legacy"):
    own = json.loads((VIZ / f"data/{fmt}.json").read_text(encoding="utf-8"))
    data["sixty"][fmt] = {**{k: own[k] for k in ("since", "banned", "from", "to", "events", "lists", "average")},
                          "decks": [{k: d[k] for k in ("slug", "name", "colors", "entries", "share", "wins", "losses")} for d in own["decks"]]}
data["shapes"] = json.loads(subprocess.run(["node", VIZ / "build_shapes.js"], capture_output=True, text=True, check=True).stdout)
data["packages60"] = json.loads((VIZ / "packages_60.json").read_text(encoding="utf-8"))["packages"]
data["amulet"] = json.loads((VIZ / "data/amulet_guide.json").read_text(encoding="utf-8"))
data["pods"] = json.loads((VIZ / "data/pods.json").read_text(encoding="utf-8"))
nick = {tuple(sorted(d["commanders"])): d["nick"] for d in reps["decks"] if d.get("nick")}
for d in data["pods"]["decks"]:
    if nick.get(tuple(d["cmd"])):
        d["nick"] = nick[tuple(d["cmd"])]
known = json.loads((VIZ / "data/card_notes.json").read_text(encoding="utf-8"))
index = {c["name"].split(" // ")[0]: i for i, c in enumerate(data["cards"])}
data["notes"] = known["notes"]
data["primers"] = json.loads((VIZ / "data/primers.json").read_text(encoding="utf-8"))["decks"]
for slug, p in data["primers"].items():  # every line needs an author with a link
    assert {a for a, _ in p["hands"]} | {a for a, _ in p["cards"].values()} == set(p["by"]), slug
talk, did = [json.loads((VIZ / f"data/{f}.json").read_text(encoding="utf-8")) for f in ("discord", "discord_results")]
kind = next(k["builds"] for k in stats if k["lists"] == talk["lists"])
assert set(talk["cards"]) == set(did["cards"]) and set(talk["beat"]) == set(did["decks"]), "run build_talk.py again"
assert set(talk["builds"]) == {b["id"] for b in kind} and not {n for n in [*talk["cards"], *(t[k] for t in talk["tests"] for k in ("out", "in"))] if n not in {k.split(" // ")[0] for k in facts}}
data["talk"] = {"lists": talk["lists"], "of": did["lists"], "kind": [{k: b.get(k, 0) for k in ("id", "name", "marks", "least")} for b in kind], **{k: talk[k] for k in ("builds", "hands", "cards", "tests")},
                "beat": {k: d["say"] for k, d in talk["beat"].items()}, "results": did["cards"], "decks": did["decks"]}
data["lines"] = [{**x, "cards": [index[n] for n in x["cards"]]} for x in known["extra_lines"]]
data["sources"] = {k: {"by": "Deck owner's own testing"} if k == "own" else {"by": s["by"], "url": s["url"]}
                   for k, s in known["sources"].items()}
code = lambda f: (VIZ / "src" / f).read_text(encoding="utf-8").split("if (typeof module")[0]
blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
for mark, text in (("/*DATA*/null", blob), ("/*PLAN*/", code("plan.js")), ("/*SHAPE*/", code("shape.js")), ("/*AMULET*/", code("amulet.js")), ("/*SWAPS*/", code("swaps.js")), ("/*SCORES*/", code("scores.js")), ("/*EDIT*/", code("edit.js")), ("/*TRYOUT*/", code("tryout.js")), ("/*OPEN*/", code("open.js")), ("/*STARS*/", code("stars.js")), ("/*TALK*/", code("talk.js")), ("/*MOXFIELD*/", code("moxfield.js"))):
    assert page.count(mark) == 1, mark
    page = page.replace(mark, text)

names = re.findall(r"^(?:async )?function (\w+)", page, re.M)
assert len(names) == len(set(names)), [n for n in names if names.count(n) > 1]  # a second function of one name silently replaces the first

site = VIZ / "dist/cloud"
site.mkdir(parents=True, exist_ok=True)
style = re.search(r"<style>\n(.*?)</style>", page, re.S)
script = re.search(r"<script>\n(.*?)</script>", page, re.S)
faces = "".join(
    f'@font-face{{font-family:"{fam}";font-weight:{w};font-display:swap;src:url(/cloud/{f}) format("woff2")}}\n'
    for fam, w, f in [("Alegreya", 600, "alegreya-latin-600-normal.woff2")]
    + [("Alegreya Sans", w, f"alegreya-sans-latin-{w}-normal.woff2") for w in (400, 500, 700)])
html = page.replace(style.group(0), '<link rel="stylesheet" href="/cloud/deck.css">')
html = html.replace(script.group(0), '<script src="/cloud/deck.js"></script>')
html = re.sub(r'<link rel="stylesheet" href="https://fonts[^>]*>\n', "", html)
html = html.replace("</title>", '</title>\n<meta name="robots" content="noindex">', 1)
assert "<style" not in html and "<script>" not in html and "fonts.googleapis" not in html
(site / "index.html").write_text(html, encoding="utf-8")
(site / "deck.css").write_text(faces + style.group(1), encoding="utf-8")
(site / "deck.js").write_text(script.group(1), encoding="utf-8")
(site / "amulet.js").write_text(code("amulet.js"), encoding="utf-8")  # the same file again, run as a worker
for f in (VIZ / "src/fonts").iterdir():
    shutil.copy(f, site / f.name)
print("built", len(page.encode()) // 1024, "KB page and", site)
