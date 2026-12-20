"""Acquire complete T&T registrations; never treat discovery rows as decks.

Public cEDHstats HTML is deliberately used instead of its robots-disallowed API.
Existing immutable TopDeck snapshots are preferred for registered compositions.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
UA = "jaiaFoster-cEDH-SlopResearch/1.0 (+https://github.com/jaiaFoster/cEDH)"
PAIR = {"Thrasios, Triton Hero", "Tymna the Weaver"}


def utcnow():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n")


class CachedHTTP:
    """URL/content-addressed cache, per-host throttle, bounded transient retries."""
    def __init__(self, root, offline=False):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.index_path = self.root / "http_index.json"
        self.index = json.loads(self.index_path.read_text()) if self.index_path.exists() else {}
        self.last = {}
        self.offline = offline

    def get(self, url, *, payload=None, interval=None):
        key = url + (" POST " + json.dumps(payload, sort_keys=True) if payload is not None else "")
        if key in self.index:
            meta = self.index[key]
            if meta.get("status") != 200:
                raise RuntimeError(f"cached HTTP failure {meta.get('status')}: {url}")
            body = gzip.decompress((self.root / meta["file"]).read_bytes())
            if hashlib.sha256(body).hexdigest() != meta["sha256"]:
                raise ValueError("HTTP cache hash mismatch")
            return body, meta
        if self.offline:
            raise RuntimeError("offline cache miss: " + url)
        host = urlsplit(url).hostname
        if host == "cedhstats.org" and (urlsplit(url).path.startswith("/api/") or
                urlsplit(url).path in {"/decklists/cards/suggest", "/commanders/search", "/search/suggest"}):
            raise ValueError("robots-disallowed cEDHstats route")
        gap = interval if interval is not None else (2.1 if host == "cedhstats.org" else 1.0)
        error = None
        for attempt in range(3):
            time.sleep(max(0, gap - (time.monotonic() - self.last.get(host, 0))))
            self.last[host] = time.monotonic()
            req = Request(url, data=None if payload is None else json.dumps(payload).encode(),
                          headers={"User-Agent": UA, "Accept": ("application/json" if host.startswith("api") else "text/html,*/*;q=0.5"),
                                   **({"Content-Type": "application/json"} if payload is not None else {})})
            try:
                with urlopen(req, timeout=40) as response:
                    body = response.read()
                    meta = {"url": url, "method": req.get_method(), "status": response.status,
                            "retrieved_at": utcnow(), "content_type": response.headers.get("Content-Type")}
                digest = hashlib.sha256(body).hexdigest()
                relative = "bodies/" + digest + ".gz"
                target = self.root / relative
                target.parent.mkdir(exist_ok=True)
                target.write_bytes(gzip.compress(body, mtime=0))
                meta.update(sha256=digest, file=relative, bytes=len(body))
                self.index[key] = meta
                dump(self.index_path, self.index)
                return body, meta
            except HTTPError as exc:
                error = {"url": url, "status": exc.code, "retrieved_at": utcnow(), "reason": str(exc)}
                if exc.code in {429, 500, 502, 503, 504} and attempt < 2:
                    try:
                        delay = float(exc.headers.get("Retry-After", 2 ** (attempt + 1)))
                    except ValueError:
                        delay = 2 ** (attempt + 1)
                    if delay > 60:
                        error["retry_after_seconds"]=delay
                        error["deferred"]=True
                        break  # honor a long server delay rather than retrying early
                    time.sleep(max(0, delay))
                    continue
                break  # never retry authorization/access denials
            except (URLError, TimeoutError) as exc:
                error = {"url": url, "status": 0, "retrieved_at": utcnow(), "reason": str(exc)}
                if attempt < 2:
                    time.sleep(2 ** (attempt + 1))
        self.index[key] = error
        dump(self.index_path, self.index)
        raise RuntimeError(str(error))


def parse_discovery_page(body):
    soup = BeautifulSoup(body, "html.parser")
    result = soup.select_one("#decklist-results")
    if result is None:
        raise ValueError("missing cEDHstats decklist results")
    count = re.search(r"([\d,]+) results?\b", result.get_text(" ", strip=True))
    if count is None:
        raise ValueError("missing result count")
    records = []
    for tr in result.select("tbody tr"):
        cells = tr.find_all("td", recursive=False)
        if len(cells) != 6:
            raise ValueError("unexpected registration column count")
        commander = cells[0].select_one('a[href^="/commanders/"]')
        pilot = cells[1].select_one('a[href^="/players/"]')
        event = cells[2].select_one('a[href^="/tournaments/"]')
        external = cells[0].select_one('a[href^="https://"]')
        date_matches = re.findall(r"[A-Z][a-z]{2} \d{1,2}, \d{4}", cells[2].get_text(" ", strip=True))
        size = re.search(r"([\d,]+) players", cells[2].get_text(" ", strip=True))
        if not (commander and pilot and event and date_matches and size):
            raise ValueError("incomplete discovery metadata")
        record_match = re.search(r"(\d+)\s*-\s*(\d+)\s*-\s*(\d+)", cells[4].get_text(" ", strip=True))
        pid = pilot["href"].rsplit("/", 1)[-1]
        tid = event["href"].rsplit("/", 1)[-1]
        records.append({"registration_id": tid + ":" + pid, "tournament_id": tid,
                        "tournament_name": event.get_text(" ", strip=True),
                        "date": datetime.strptime(date_matches[-1], "%b %d, %Y").date().isoformat(),
                        "tournament_size": int(size.group(1).replace(",", "")),
                        "placement": int(re.match(r"\d+", cells[3].get_text(" ", strip=True)).group()),
                        "record": ({"wins": int(record_match[1]), "losses": int(record_match[2]),
                                    "draws": int(record_match[3])} if record_match else None),
                        "pilot_id": "topdeck:" + pid, "provider_pilot_id": pid,
                        "pilot_name": pilot.get_text(" ", strip=True),
                        "commander_display": commander.get("title"),
                        "decklist_url": external.get("href") if external else None,
                        "discovery_source": "cedhstats.org"})
    pages = [int(m[1]) for a in result.select('a[href]')
             if (m := re.search(r"[?&]page=(\d+)", a["href"]))]
    return records, int(count[1].replace(",", "")), max(pages, default=1)


def discover(client, config, output):
    # One year, clipped locally: the site's rolling 6m need not mean six calendar months.
    base = "https://cedhstats.org/decklists?"
    rows = []
    page = last = 1
    expected = None
    while page <= last:
        url = base + urlencode({"commander_id": config["commander_id"], "min_players": config["min_players"],
                                "period": "1y", "sort": "date", "page": page})
        body, meta = client.get(url)
        batch, total, observed_last = parse_discovery_page(body)
        last = max(last, observed_last)
        if expected is not None and total != expected:
            raise ValueError("source changed during pagination; refresh into a new run")
        expected = total
        for row in batch:
            row.update(discovery_url=url, discovery_retrieved_at=meta["retrieved_at"], discovery_sha256=meta["sha256"])
        rows.extend(batch)
        print(f"discovery {page}/{last}: {len(rows)}/{total}", flush=True)
        page += 1
    if len(rows) != expected or len({r["registration_id"] for r in rows}) != len(rows):
        raise ValueError("pagination incomplete or overlapping")
    dump(output / "discovery_all.json", {"source_count": expected, "pages": last, "registrations": rows})
    eligible = [r for r in rows if config["start"] <= r["date"] <= config["end"] and r["tournament_size"] >= config["min_players"]]
    dump(output / "discovery_eligible.json", eligible)
    return eligible


def board_cards(board):
    if not isinstance(board, dict):
        raise ValueError("missing or malformed board")
    rows = []
    for displayed, value in board.items():
        if not isinstance(value, dict):
            raise ValueError("malformed card entry")
        count = value.get("count", value.get("quantity"))
        if isinstance(count, bool) or not isinstance(count, int) or count <= 0:
            raise ValueError("invalid card quantity")
        card = value.get("card", value)
        rows.append({"displayed_name": card.get("name") or displayed, "quantity": count,
                     "provider_card_id": card.get("scryfall_id") or card.get("id")})
    return rows


def archive_registration(row, manifest, archive, min_players=32):
    tid = row["tournament_id"]
    meta = manifest.get(tid)
    if meta is None:
        return None
    raw_path = archive / meta["raw_snapshot"]
    body = gzip.decompress(raw_path.read_bytes())
    if hashlib.sha256(body).hexdigest() != meta["content_hash"]:
        raise ValueError("immutable TopDeck snapshot hash mismatch")
    event = json.loads(body)
    pid = row["provider_pilot_id"]
    candidates = [(i, x) for i, x in enumerate(event.get("standings", []), 1) if x.get("id") == pid]
    if len(candidates) != 1:
        return None
    rank, registration = candidates[0]
    obj = registration.get("deckObj")
    if not isinstance(obj, dict) or not obj.get("Mainboard") or not obj.get("Commanders"):
        return None
    raw_date = datetime.fromtimestamp(event["startDate"], timezone.utc).date()
    if abs((raw_date - datetime.fromisoformat(row["date"]).date()).days) > 1:
        raise ValueError("tournament date disagreement > one timezone day")
    size = len(event["standings"])
    if size < min_players:
        raise ValueError("registered snapshot is below the configured minimum event size")
    return {"registration": dict(row, pilot_name_at_registration=registration.get("name"),
                registered_date_utc=raw_date.isoformat(), registered_tournament_size=size,
                registered_placement=registration.get("standing", rank),
                top_cut_size=event.get("topCut"),
                top_cut=rank <= event["topCut"] if isinstance(event.get("topCut"), int) and event["topCut"] > 0 else None,
                registered_record={k:registration.get(k) for k in ("wins", "losses", "draws", "byes")},
                composition_source="immutable_topdeck_registration", composition_retrieved_at=meta["captured_at"],
                composition_raw_path=raw_path.relative_to(ROOT).as_posix(), composition_sha256=meta["content_hash"],
                provider_metadata=obj.get("metadata"),
                metadata_disagreements={k:[row[k], v] for k,v in [("tournament_size",size),("placement",rank)] if row[k] != v}),
            "mainboard": board_cards(obj["Mainboard"]), "commanders": board_cards(obj["Commanders"])}


def acquire(config, output, offline=False):
    output.mkdir(parents=True, exist_ok=True)
    client = CachedHTTP(output / "http", offline)
    client.get("https://cedhstats.org/robots.txt")
    rows = discover(client, config, output)
    # Freeze the exact requested anchor. Never use Glacial Factory as an anchor.
    anchor_url = "https://api2.moxfield.com/v3/decks/all/" + config["anchor_moxfield_id"]
    anchor_body, anchor_meta = client.get(anchor_url)
    anchor = json.loads(anchor_body)
    dump(output / "anchor_raw.json", {"payload": anchor, "retrieval": anchor_meta})
    # Supplemental only. The canonical GitHub source remains the personal baseline.
    try:
        body,meta=client.get("https://api2.moxfield.com/v3/decks/all/"+config["personal_moxfield_id"])
        dump(output/"personal_boards_raw.json",{"payload":json.loads(body),"retrieval":meta})
    except RuntimeError as exc:
        dump(output/"personal_supplement_error.json",{"reason":str(exc),"canonical_source_unchanged":True})
    archive = ROOT / "data/tournament_snapshots/topdeck"
    manifest = json.loads((archive / "manifest.json").read_text())["events"]
    retrieved, errors = [], []
    for row in rows:
        try:
            complete = archive_registration(row, manifest, archive, config["min_players"])
            if complete is None:
                errors.append({"registration_id":row["registration_id"], "reason":"no complete immutable local registration", "fallback_required":True})
            else:
                retrieved.append(complete)
        except (KeyError, ValueError, OSError) as exc:
            errors.append({"registration_id":row["registration_id"], "reason":str(exc), "fallback_required":True})
    dump(output / "registered_contents_raw.json", retrieved)
    dump(output / "acquisition_errors.json", errors)
    print("ACQUIRED", len(rows), "discovered;", len(retrieved), "complete immutable contents;", len(errors), "require alternatives", flush=True)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--offline", action="store_true")
    args=p.parse_args(argv)
    config=json.loads(args.config.read_text())
    acquire(config, ROOT / config["dataset_path"], args.offline)


if __name__ == "__main__":
    main()
