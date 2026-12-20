"""Oracle identity, composition hashing, and fail-closed Commander deck validation.

Ordinary functional reprints remain distinct (e.g. Llanowar Elves / Elvish
Mystic). Only verified aliases or shared Oracle IDs are collapsed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import quote

from sim.ingestion.tnt_slop_acquire import ROOT, CachedHTTP, board_cards, dump


def name_key(name):
    s = unicodedata.normalize("NFKC", str(name)).translate(str.maketrans({"’":"'", "‘":"'", "‐":"-", "–":"-"}))
    s = s.replace("\\'", "'")
    return re.sub(r"\s+", " ", s).strip().casefold()


class IdentityError(ValueError):
    pass


class Resolver:
    def __init__(self, cards, aliases=None):
        self.cards = {c["oracle_id"]:c for c in cards}
        self.names = {}
        for c in cards:
            names = [c["name"], c.get("flavor_name"), c.get("printed_name")]
            names += [f.get("name") for f in c.get("card_faces", [])]
            for n in filter(None, names):
                k = name_key(n)
                previous = self.names.get(k)
                if previous is not None and previous != c["oracle_id"]:
                    raise IdentityError("ambiguous card name: " + n)
                self.names[k] = c["oracle_id"]
        for alias, target in (aliases or {}).items():
            target_id = self.names.get(name_key(target))
            if target_id is None:
                raise IdentityError("alias target unresolved: " + target)
            self.names[name_key(alias)] = target_id

    def resolve(self, displayed):
        identity = self.names.get(name_key(displayed))
        if identity is None:
            raise IdentityError("unresolved card: " + displayed)
        return self.cards[identity]

    def board(self, rows):
        counts = Counter()
        originals = defaultdict(list)
        for row in rows:
            q = row["quantity"]
            if isinstance(q, bool) or not isinstance(q, int) or q <= 0:
                raise IdentityError("invalid quantity")
            provider = self.cards.get(row.get("provider_card_id"))
            try:
                c = self.resolve(row["displayed_name"])
            except IdentityError:
                if provider is None:
                    raise
                c = provider  # verified Oracle ID can resolve an older displayed reskin name
            if provider is not None and provider["oracle_id"] != c["oracle_id"]:
                raise IdentityError("displayed name / Oracle ID disagreement")
            counts[c["oracle_id"]] += q
            originals[c["oracle_id"]].append(dict(row))
        return [{"oracle_id":oid, "name":self.cards[oid]["name"], "quantity":q,
                 "original_entries":originals[oid]} for oid,q in sorted(counts.items())]


def composition_hash(mainboard, commanders):
    canonical = {"commanders":sorted((c["oracle_id"],c["quantity"]) for c in commanders),
                 "mainboard":sorted((c["oracle_id"],c["quantity"]) for c in mainboard)}
    return hashlib.sha256(json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def normalize_deck(raw, resolver, *, allow_oversized_personal=False):
    main = resolver.board(raw["mainboard"])
    commanders = resolver.board(raw["commanders"])
    expected = {resolver.resolve(n)["oracle_id"] for n in ["Thrasios, Triton Hero", "Tymna the Weaver"]}
    if {c["oracle_id"] for c in commanders} != expected or sum(c["quantity"] for c in commanders) != 2:
        raise IdentityError("incorrect commander pair")
    count = sum(c["quantity"] for c in main)
    if count != 98 and (not allow_oversized_personal or count < 98):
        raise IdentityError(f"maindeck count {count}, expected 98")
    if expected & {c["oracle_id"] for c in main}:
        raise IdentityError("commander duplicated in maindeck")
    for c in main:
        oracle = resolver.cards[c["oracle_id"]]
        if set(oracle["color_identity"]) - set("WUBG"):
            raise IdentityError("off-color card: " + c["name"])
        text = oracle.get("oracle_text", "") + "\n".join(x.get("oracle_text", "") for x in oracle.get("card_faces", []))
        if c["quantity"] > 1 and "Basic" not in oracle["type_line"] and not re.search(r"A deck can have (any number|up to \w+).*cards named", text):
            raise IdentityError("singleton violation: " + c["name"])
    return {"deck_hash":composition_hash(main,commanders), "cards":main, "commanders":commanders,
            "mainboard_count":count, "validation_status":"valid" if count==98 else "oversized_personal_comparison_only",
            "current_legality_review":[c["name"] for c in main if resolver.cards[c["oracle_id"]].get("legalities",{}).get("commander") not in {None,"legal"}]}


def snapshot_rows(snapshot):
    return {"mainboard":[{"displayed_name":c["name"], "quantity":c["quantity"], "provider_card_id":c.get("scryfall_id")} for c in snapshot["cards"]],
            "commanders":[{"displayed_name":c["name"], "quantity":c["quantity"], "provider_card_id":c.get("scryfall_id")} for c in snapshot["commanders"]]}


def moxfield_rows(payload):
    boards = payload["boards"]
    commanders = board_cards(boards["commanders"]["cards"])
    partners = board_cards(boards.get("partners", {}).get("cards", {}))
    unique = {name_key(c["displayed_name"]):c for c in commanders + partners}
    return {"mainboard":board_cards(boards["mainboard"]["cards"]), "commanders":list(unique.values())}


def resolve_population_cards(client, names, output):
    """Current Scryfall collection batches, exact names; failures remain visible."""
    target = output / "oracle_cards.json"
    # Raw HTTP responses remain cached independently of this convenient vocabulary.
    names = sorted(set(names), key=name_key)
    previous=json.loads(target.read_text()) if target.exists() else {}
    resolved={c["oracle_id"]:c for c in previous.get("cards",[])}
    prior_resolver=Resolver(list(resolved.values()),previous.get("exact_name_bindings",{}))
    pending=[n for n in names if name_key(n) not in prior_resolver.names]
    missing = list(previous.get("batch_not_found",[]))
    for start in range(0, len(pending), 75):
        batch = pending[start:start+75]
        body,_ = client.get("https://api.scryfall.com/cards/collection", payload={"identifiers":[{"name":n} for n in batch]}, interval=.15)
        data = json.loads(body)
        if data.get("object") != "list":
            raise IdentityError("invalid Scryfall collection response")
        for c in data["data"]:
            if not c.get("oracle_id"):
                raise IdentityError("Scryfall card has no Oracle ID")
            resolved[c["oracle_id"]] = c
        missing.extend(x["name"] for x in data.get("not_found", []))
    # Preserve raw display names. Only deterministic exact-name lookup is permitted.
    # A batch response may resolve an alias to a canonical card; capture that binding.
    lookup = Resolver(list(resolved.values()))
    bindings = dict(previous.get("exact_name_bindings",{}))
    for n in names:
        try:
            lookup.resolve(n)
        except IdentityError:
            try:
                body,_ = client.get("https://api.scryfall.com/cards/named?exact="+quote(n), interval=.15)
                c=json.loads(body)
                if not c.get("oracle_id"):
                    raise IdentityError("named result lacks Oracle identity")
                resolved[c["oracle_id"]]=c
                bindings[n]=c["name"]
            except (RuntimeError, IdentityError):
                pass  # the complete deck will be quarantined, never fabricated
    result={"cards":sorted(resolved.values(),key=lambda c:c["name"]), "exact_name_bindings":bindings,
            "batch_not_found":sorted(set(missing)), "source":"https://api.scryfall.com"}
    dump(target,result)
    return Resolver(result["cards"],bindings)


def normalize(config, offline=False):
    root=ROOT/config["dataset_path"]
    output=ROOT/config["deck_dataset_path"]
    output.mkdir(parents=True,exist_ok=True)
    raws=json.loads((root/"registered_contents_raw.json").read_text())
    anchor_raw=json.loads((root/"anchor_raw.json").read_text())
    anchor_rows=moxfield_rows(anchor_raw["payload"])
    personal_source=json.loads((ROOT/config["personal_snapshot"]).read_text())
    if config.get("personal_snapshot_sha256") and hashlib.sha256((ROOT/config["personal_snapshot"]).read_bytes()).hexdigest()!=config["personal_snapshot_sha256"]:
        raise IdentityError("frozen personal source checksum mismatch")
    personal_rows=snapshot_rows(personal_source)
    supplemental=root/"personal_boards_raw.json"
    extra=json.loads(supplemental.read_text()) if supplemental.exists() else None
    live_rows=moxfield_rows(extra["payload"]) if extra else None
    names={c["displayed_name"] for d in [*raws,anchor_rows,personal_rows] for board in ["mainboard","commanders"] for c in d[board]}
    if live_rows:names.update(c["displayed_name"] for b in live_rows.values() for c in b)
    names.update(n for group in config["signature_packages"].values() for n in group)
    names.update(config["focus_cards"])
    resolver=resolve_population_cards(CachedHTTP(root/"http",offline), names, output)
    anchor=normalize_deck(anchor_rows,resolver)
    anchor.update(source=anchor_raw["retrieval"], moxfield_version=anchor_raw["payload"].get("version"),
                  modified_at=anchor_raw["payload"].get("lastUpdatedAtUtc"), role="fixed_CHUDS_reference_not_personal")
    dump(output/"anchor.json",anchor)
    personal=normalize_deck(personal_rows,resolver,allow_oversized_personal=True)
    personal.update(canonical_source=config["personal_snapshot"], canonical_sha256=hashlib.sha256((ROOT/config["personal_snapshot"]).read_bytes()).hexdigest(),
                    source_metadata={k:personal_source[k] for k in ["source","moxfield_version","moxfield_updated_at","retrieved_at","content_hash","counts"]},
                    considering_status="not captured by canonical repository snapshot; not inferred from mutable live list")
    personal_hashes={personal["deck_hash"]}
    if supplemental.exists():
        payload=extra["payload"]
        live=normalize_deck(live_rows,resolver,allow_oversized_personal=True)
        personal_hashes.add(live["deck_hash"])
        personal["live_supplement"]={"version":payload.get("version"),"modified_at":payload.get("lastUpdatedAtUtc"),
            "mainboard_count":live["mainboard_count"],"deck_hash":live["deck_hash"],"cards":live["cards"],
            "maybeboard_original_names":[c["displayed_name"] for c in board_cards(payload["boards"].get("maybeboard",{}).get("cards",{}))],
            "retrieval":extra["retrieval"],"used_as_primary_comparison":False}
        if (payload.get("version")==personal_source["moxfield_version"] and
                payload.get("lastUpdatedAtUtc")==personal_source["moxfield_updated_at"] and
                normalize_deck(moxfield_rows(payload),resolver,allow_oversized_personal=True)["deck_hash"]==personal["deck_hash"]):
            personal["considering_status"]="public maybeboard captured from matching canonical version"
            personal["considering_original_names"]=[c["displayed_name"] for c in board_cards(payload["boards"].get("maybeboard",{}).get("cards",{}))]
            personal["considering_source"]=extra["retrieval"]
    dump(output/"glacial_factory.json",personal)
    decks, valid, quarantined, excluded = {}, [], [], []
    for raw in raws:
        registration=raw["registration"]
        try:
            d=normalize_deck(raw,resolver)
        except IdentityError as exc:
            quarantined.append({"registration":registration,"reason":str(exc)})
            continue
        # Exclude personal composition or a traceable original Glacial source URL.
        metadata=json.dumps(registration.get("provider_metadata") or {})
        if d["deck_hash"] in personal_hashes or config["personal_moxfield_id"] in metadata or config["personal_moxfield_id"] in (registration.get("decklist_url") or ""):
            excluded.append({"registration":registration,"reason":"personal Glacial Factory composition or source URL"})
            continue
        key=d["deck_hash"]
        registration=dict(registration, deck_id="tnt-"+key[:20], deck_hash=key, validation_status="valid")
        valid.append(registration)
        if key not in decks:
            decks[key]=dict(d,deck_id="tnt-"+key[:20], appearances=[], original_card_name_variants={})
        decks[key]["appearances"].append(registration)
        for c in d["cards"]:
            variants=decks[key]["original_card_name_variants"].setdefault(c["oracle_id"],[])
            for e in c["original_entries"]:
                if e["displayed_name"] not in variants:variants.append(e["displayed_name"])
    dump(output/"unique_decks.json",list(sorted(decks.values(),key=lambda d:d["deck_hash"])))
    dump(root/"validated_registrations.json",valid)
    dump(root/"validation_errors.json",quarantined)
    dump(root/"personal_exclusions.json",excluded)
    print("NORMALIZED",len(valid),"registrations;",len(decks),"unique;",len(quarantined),"quarantined;",len(excluded),"personal excluded",flush=True)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config",type=Path,required=True)
    p.add_argument("--offline",action="store_true")
    args=p.parse_args(argv)
    normalize(json.loads(args.config.read_text()),args.offline)


if __name__=="__main__":main()
