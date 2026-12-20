"""Data-pipeline regressions; synthetic fixtures never enter research datasets."""
import copy
import unittest

from sim.ingestion.deck_identity import Resolver, IdentityError, composition_hash, normalize_deck, name_key
from sim.ingestion.tnt_slop_acquire import board_cards, parse_discovery_page
from sim.analysis.tnt_slop import classify, rate, inclusion_class, inclusion_grid, month_labels, share
from collections import Counter


def card(name, oid, typ="Creature", colors=None, **kw):
    return dict(name=name,oracle_id=oid,type_line=typ,color_identity=colors or [],oracle_text="",**kw)


class DeckIdentityTests(unittest.TestCase):
    def setUp(self):
        self.cards=[card("Thrasios, Triton Hero","t"),card("Tymna the Weaver","y")]
        self.cards += [card("Fixture card "+str(i),str(i)) for i in range(98)]
        self.resolver=Resolver(self.cards)
        self.raw={"mainboard":[{"displayed_name":"Fixture card "+str(i),"quantity":1} for i in range(98)],
                  "commanders":[{"displayed_name":n,"quantity":1} for n in ["Thrasios, Triton Hero","Tymna the Weaver"]]}

    def test_names_unicode_and_escaped_punctuation(self):
        self.assertEqual(name_key("  Hazel’s   Brewmaster "),name_key("Hazel's Brewmaster"))
        self.assertEqual(name_key("Hazel\\'s Brewmaster"),name_key("Hazel's Brewmaster"))

    def test_flavor_reskin_and_printing_share_oracle_identity(self):
        r=Resolver([card("Nuka-Cola Vending Machine","a",flavor_name="Sunset Sarsaparilla Machine")])
        a=r.board([{"displayed_name":"Sunset Sarsaparilla Machine","quantity":1,"provider_card_id":"printing-x"}])
        b=r.board([{"displayed_name":"Nuka-Cola Vending Machine","quantity":1,"provider_card_id":"printing-y"}])
        self.assertEqual(composition_hash(a,[]),composition_hash(b,[]))

    def test_verified_provider_oracle_id_resolves_older_alias(self):
        r=Resolver([card("Hargilde, Kindly Runechanter","same-oracle")])
        b=r.board([{"displayed_name":"Dustin, Gadget Genius","quantity":1,"provider_card_id":"same-oracle"}])
        self.assertEqual(b[0]["name"],"Hargilde, Kindly Runechanter")

    def test_unknown_name_and_id_fail_closed(self):
        with self.assertRaises(IdentityError):self.resolver.board([{"displayed_name":"Unknown fixture","quantity":1,"provider_card_id":"unknown"}])

    def test_oracle_id_conflict_is_rejected(self):
        with self.assertRaises(IdentityError):self.resolver.board([{"displayed_name":"Fixture card 1","quantity":1,"provider_card_id":"2"}])

    def test_functional_reprints_are_not_merged(self):
        r=Resolver([card("Llanowar Elves","elf-1"),card("Elvish Mystic","elf-2")])
        self.assertNotEqual(r.resolve("Llanowar Elves")["oracle_id"],r.resolve("Elvish Mystic")["oracle_id"])

    def test_dfc_front_and_complete_name_resolve_same_identity(self):
        r=Resolver([card("Sink into Stupor // Soporific Springs","sink",card_faces=[{"name":"Sink into Stupor"},{"name":"Soporific Springs"}])])
        self.assertEqual(r.resolve("Sink into Stupor")["oracle_id"],r.resolve("Sink into Stupor // Soporific Springs")["oracle_id"])

    def test_complete_deck_and_commander_pair(self):
        self.assertEqual(normalize_deck(self.raw,self.resolver)["mainboard_count"],98)

    def test_incomplete_and_oversized_decks_rejected(self):
        for change in [-1,1]:
            raw=copy.deepcopy(self.raw)
            if change<0:raw["mainboard"].pop()
            else:raw["mainboard"].append({"displayed_name":"Fixture card 0","quantity":1})
            with self.assertRaises(IdentityError):normalize_deck(raw,self.resolver)

    def test_explicit_personal_oversize_never_legalizes_tournament_list(self):
        raw=copy.deepcopy(self.raw)
        raw["mainboard"].append({"displayed_name":"Extra fixture","quantity":1})
        resolver=Resolver(self.cards+[card("Extra fixture","extra")])
        d=normalize_deck(raw,resolver,allow_oversized_personal=True)
        self.assertNotEqual(d["validation_status"],"valid")

    def test_wrong_pair_rejected(self):
        raw=copy.deepcopy(self.raw);raw["commanders"][0]["displayed_name"]="Fixture card 0"
        with self.assertRaises(IdentityError):normalize_deck(raw,self.resolver)

    def test_hash_is_order_and_printing_independent(self):
        a=normalize_deck(self.raw,self.resolver)
        raw=copy.deepcopy(self.raw);raw["mainboard"].reverse();raw["commanders"].reverse()
        for c in raw["mainboard"]:c["provider_card_id"]="another-printing"
        b=normalize_deck(raw,self.resolver)
        self.assertEqual(a["deck_hash"],b["deck_hash"])

    def test_hash_changes_for_material_card_version(self):
        a=normalize_deck(self.raw,self.resolver)
        changed=copy.deepcopy(a["cards"]);changed[0]["quantity"]+=1
        self.assertNotEqual(a["deck_hash"],composition_hash(changed,a["commanders"]))

    def test_invalid_provider_quantities_rejected(self):
        for value in [0,-1,True,"1",None]:
            with self.assertRaises(ValueError):board_cards({"Name":{"count":value}})


class CohortStatisticsTests(unittest.TestCase):
    def test_discovery_recovers_complete_registration_metadata(self):
        html='''<div id="decklist-results">1 result<table><tbody><tr>
        <td><a href="https://topdeck.gg/deck/event/pid">Deck</a><a href="/commanders/thrasios-tymna" title="Thrasios, Triton Hero / Tymna the Weaver">T&amp;T</a></td>
        <td><a href="/players/pid">Pilot</a></td><td><a href="/tournaments/event">Event</a>Nov 7, 2026 · 64 players</td>
        <td>4 /64</td><td>3 - 1 - 2</td><td>1500</td></tr></tbody></table></div>'''
        rows,total,pages=parse_discovery_page(html)
        self.assertEqual((total,pages),(1,1))
        self.assertEqual(rows[0]["date"],"2026-11-07")
        self.assertEqual(rows[0]["tournament_size"],64)
        self.assertEqual(rows[0]["record"],{"wins":3,"losses":1,"draws":2})

    def test_discovery_missing_rows_are_not_accepted_as_decks(self):
        with self.assertRaises(ValueError):parse_discovery_page("<html>Loading...</html>")

    def test_exact_primary_integer_boundaries(self):
        config={"strict_threshold":.77,"broad_threshold":.70}
        self.assertEqual(classify(76,config),"strict")
        self.assertEqual(classify(75,config),"broad_only")
        self.assertEqual(classify(69,config),"broad_only")
        self.assertEqual(classify(68,config),"outside")

    def test_similarity_is_multiset_intersection(self):
        self.assertEqual(share(Counter({"island":4,"a":1}),Counter({"island":2,"b":1})),2)

    def test_inclusion_count_and_percentage(self):
        r=rate(3,4);self.assertEqual(r["fraction"],.75)
        self.assertLess(r["ci95"][0],.75);self.assertGreater(r["ci95"][1],.75)

    def test_empty_cohort_is_unavailable_not_zero(self):
        self.assertIsNone(rate(0,0)["fraction"])

    def test_classification_boundaries_before_rounding(self):
        self.assertEqual(inclusion_class(.95),"Locked core")
        self.assertEqual(inclusion_class(.80),"Archetype standard")
        self.assertEqual(inclusion_class(.0499),"Experimental")
        self.assertEqual(inclusion_class(.05),"Spice")

    def test_pilot_deck_and_registration_weights_differ(self):
        apps=lambda p,n:[{"pilot_id":p,"date":"2026-12-01","top_cut":False} for _ in range(n)]
        ds=[{"deck_hash":"a","cohort":"strict","cards":[{"oracle_id":"a","quantity":1}],"eligible_appearances":apps("p1",10)+apps("p2",1)},
            {"deck_hash":"b","cohort":"strict","cards":[{"oracle_id":"b","quantity":1}],"eligible_appearances":apps("p1",1)}]
        g=inclusion_grid(ds,["a","b"],{"end":"2026-12-20","bootstrap_seed":1,"bootstrap_trials":100})
        r=g["overall"]["all"]["cards"]["a"]
        self.assertEqual(r["unique_decks"]["fraction"],.5)
        self.assertAlmostEqual(r["registrations"]["fraction"],11/12)
        self.assertAlmostEqual(r["pilot_weighted"]["fraction"],.75)
        self.assertEqual(g["outside"]["all"]["unique_decks"],0)

    def test_configurable_month_labels(self):
        self.assertEqual(month_labels("2026-11-20","2027-01-01"),["2026-11","2026-12","2027-01"])


if __name__=="__main__":unittest.main()
