"""VIZ-001: inline the saved map and the keep rule into one self-contained page.

    python3 viz/build_page.py     # writes viz/dist/deck-shape.html (standard library only)
"""
import json
from pathlib import Path

VIZ = Path(__file__).resolve().parent
page = (VIZ / "src/index.html").read_text(encoding="utf-8")
data = json.loads((VIZ / "data/creature_factory.json").read_text(encoding="utf-8"))
rule = (VIZ / "src/keep_rule.js").read_text(encoding="utf-8").split("if (typeof module")[0]
blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
for mark, text in (("/*DATA*/null", blob), ("/*KEEP_RULE*/", rule)):
    assert page.count(mark) == 1, mark
    page = page.replace(mark, text)
out = VIZ / "dist/deck-shape.html"
out.parent.mkdir(exist_ok=True)
out.write_text(page, encoding="utf-8")
print(out, len(page.encode()) // 1024, "KB")
