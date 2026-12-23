"""Save Scryfall image links for the deck's own printings. Standard library only.

    python3 viz/fetch_images.py    # writes viz/data/card_images.json; rerun when the deck changes

The page loads the images from Scryfall's image host. Nothing is copied, cropped or altered.
"""
import json
import time
import urllib.request
from pathlib import Path

VIZ = Path(__file__).resolve().parent
DECK = VIZ.parent / "data/deck_sources/moxfield/tymna-thrasios/current.json"


def main():
    deck = json.loads(DECK.read_text())["cards"]
    out = {}
    for start in range(0, len(deck), 75):
        body = json.dumps({"identifiers": [{"id": c["scryfall_id"]} for c in deck[start:start + 75]]}).encode()
        req = urllib.request.Request("https://api.scryfall.com/cards/collection", body, {
            "Content-Type": "application/json", "Accept": "application/json", "User-Agent": "deck-shape/1.0"})
        got = json.load(urllib.request.urlopen(req, timeout=30))
        assert not got["not_found"], got["not_found"]
        for c in got["data"]:
            assert c["lang"] == "en" and c["image_status"] != "missing", c["name"]
            faces = [c] if "image_uris" in c else c["card_faces"]
            out[c["name"]] = [f["image_uris"]["normal"] for f in faces]
        time.sleep(0.2)
    assert set(out) == {c["name"] for c in deck}, set(out) ^ {c["name"] for c in deck}
    (VIZ / "data/card_images.json").write_text(json.dumps(dict(sorted(out.items())), indent=1) + "\n")
    print(len(out), "cards")


if __name__ == "__main__":
    main()
