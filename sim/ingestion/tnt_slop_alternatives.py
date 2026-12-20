"""Legitimate complementary-source probes for unresolved T&T registrations.

Cached evidence is preserved. A latest-player result is never substituted for
an older event, and access/rate denials are not circumvented.
"""
import argparse
import json
from pathlib import Path
from urllib.parse import urlencode

from bs4 import BeautifulSoup
from sim.ingestion.tnt_slop_acquire import ROOT, CachedHTTP, dump


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--config",type=Path,required=True)
    p.add_argument("--offline",action="store_true");args=p.parse_args(argv)
    config=json.loads(args.config.read_text());root=ROOT/config["dataset_path"]
    client=CachedHTTP(root/"http",args.offline);audit=[]
    targets=[
        ("topdeck_public", "https://topdeck.gg/deck/summer-classic-3/mf8RjdotXVTyUOXG5IenUp8DPFs1",1),
        ("spellbinder_robots", "https://www.spellbinder.gg/robots.txt",2),
        ("spellbinder_event", "https://www.spellbinder.gg/events/summer-classic-3",2),
        ("mtgcontent_robots", "https://www.mtgcontent.com/robots.txt",10.1),
        ("mtgcontent_documented_api", "https://www.mtgcontent.com/api/decklists/latest?"+urlencode({"player":"Abhi Sharma [Monolith]","format":"cedh"}),10.1),
    ]
    for provider,url,interval in targets:
        try:
            body,meta=client.get(url,interval=interval)
            record={"provider":provider,"url":url,"status":meta["status"],"retrieval":meta}
            if provider=="spellbinder_event":
                soup=BeautifulSoup(body,"html.parser")
                links=list(dict.fromkeys(a["href"] for a in soup.select("a[href]") if a["href"].startswith("/decks/")))
                record["public_deck_links"]=links
                record["matching_player_visible"]="Abhi Sharma" in soup.get_text()
            if provider=="mtgcontent_documented_api":
                result=json.loads(body);deck=result.get("decklist") or {}
                record["returned_metadata"]={k:deck.get(k) for k in ["eventName","eventDate","sourceUrl","deckUrl","player","archetype"]}
                record["admission"]="not admitted: latest-player lookup alone cannot establish this missing July registration"
            audit.append(record)
        except (RuntimeError,ValueError) as exc:
            audit.append({"provider":provider,"url":url,"error":str(exc),"admission":"not admitted"})
        print("alternative",provider,audit[-1].get("status",audit[-1].get("error")),flush=True)
    dump(root/"alternative_source_audit.json",audit)


if __name__=="__main__":main()
