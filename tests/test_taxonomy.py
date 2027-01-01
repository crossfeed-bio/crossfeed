"""Species name to NCBI taxon id, against a fake mGrowthDB client (no live calls)."""
import pytest

from grownet.mgrowthdb import MGrowthDBError
from grownet.taxonomy import resolve_species, species_index

FP, BH, RI = 853, 53443, 536231


class _FakeClient:
    """Answers study_experiments for two studies; every other study id is absent, as the API behaves."""

    def __init__(self, studies):
        self.studies = studies
        self.asked = []

    def study_experiments(self, study_id):
        self.asked.append(study_id)
        if study_id not in self.studies:
            raise RuntimeError(f"mGrowthDB returned HTTP 404 for {study_id}")
        return self.studies[study_id]


def _exp(*strains):
    return {"communityStrains": [{"name": n, "NCBId": t} for n, t in strains]}


def _client():
    return _FakeClient({
        "SMGDB00000001": [_exp(("Faecalibacterium prausnitzii A2-165", FP),
                               ("Blautia hydrogenotrophica DSM 10507", BH))],
        "SMGDB00000003": [_exp(("Roseburia intestinalis L1-82", RI)), _exp(("Faecalibacterium prausnitzii", FP))],
    })


def test_index_collects_names_and_ids_across_studies():
    index = species_index(_client())
    assert index["faecalibacterium prausnitzii"] == {FP: "Faecalibacterium prausnitzii A2-165"}
    assert index["blautia hydrogenotrophica"] == {BH: "Blautia hydrogenotrophica DSM 10507"}
    assert index["roseburia intestinalis"] == {RI: "Roseburia intestinalis L1-82"}


def test_crawl_stops_after_consecutive_misses():
    client = _client()
    species_index(client)
    # the two studies, then MISS_RUN misses in a row after the last one, then it stops
    from grownet.taxonomy import MISS_RUN
    assert client.asked[-1] == f"SMGDB{3 + MISS_RUN:08d}"
    assert len(client.asked) == 3 + MISS_RUN


def test_a_gap_of_missing_studies_does_not_hide_later_ones():
    # twelve absent ids between two studies (2 to 13): the old limit of five stopped before the second
    from grownet.taxonomy import species_index as index_of
    later = _client()
    later.studies = {"SMGDB00000001": later.studies["SMGDB00000001"], "SMGDB00000014": later.studies["SMGDB00000003"]}
    assert len(index_of(later)) == len(species_index(_client()))


def test_name_and_taxon_id_both_resolve():
    index = species_index(_client())
    r = resolve_species(["Faecalibacterium prausnitzii", " 53443 ", ""], index)
    assert r["taxon_ids"] == [FP, BH]
    assert r["resolved"][0] == ("Faecalibacterium prausnitzii", {FP: "Faecalibacterium prausnitzii A2-165"})
    assert r["resolved"][1] == ("53443", {BH: "Blautia hydrogenotrophica DSM 10507"})
    assert r["unresolved"] == []


def test_strain_designation_and_case_are_ignored():
    index = species_index(_client())
    r = resolve_species(["faecalibacterium PRAUSNITZII L2-6"], index)
    assert r["taxon_ids"] == [FP]


def test_unknown_name_is_reported_not_guessed():
    r = resolve_species(["Escherichia coli"], species_index(_client()))
    assert r["unresolved"] == ["Escherichia coli"] and r["taxon_ids"] == []


def test_a_name_with_several_strain_ids_uses_them_all():
    strains = _exp(("Bacteroides fragilis NCTC 9343", 1), ("Bacteroides fragilis YCH46", 2))
    client = _FakeClient({"SMGDB00000001": [strains]})
    r = resolve_species(["Bacteroides fragilis"], species_index(client))
    # the species-level id and the strain-level ids are the same species: search with all of them
    assert r["taxon_ids"] == [1, 2]
    entry, matches = r["resolved"][0]
    assert entry == "Bacteroides fragilis"
    assert matches == {1: "Bacteroides fragilis NCTC 9343", 2: "Bacteroides fragilis YCH46"}


def test_repeated_entries_give_one_id():
    index = species_index(_client())
    r = resolve_species(["Faecalibacterium prausnitzii", "853"], index)
    assert r["taxon_ids"] == [FP]
    assert [e for e, _ in r["resolved"]] == ["Faecalibacterium prausnitzii", "853"]


@pytest.mark.parametrize("bad", [{"communityStrains": [{"name": "No id"}]}, {"communityStrains": []}, {}])
def test_strains_without_ids_are_ignored(bad):
    assert species_index(_FakeClient({"SMGDB00000001": [bad]})) == {}


def test_common_ways_of_typing_are_understood_and_the_rest_say_why():
    from grownet.taxonomy import split_entries
    index = {"blautia hydrogenotrophica": {476272: "Blautia hydrogenotrophica DSM 10507"},
             "blautia obeum": {40520: "Blautia obeum ATCC 29174"}}
    entries = split_entries(["Blautia hydrogenotrophica, Blautia obeum", "- 476272", "NCBI:txid40520"])
    assert entries == ["Blautia hydrogenotrophica", "Blautia obeum", "476272", "NCBI:txid40520"]
    r = resolve_species(entries + ["B. obeum", "Blautia hydrogentrophica", "99999999", "%%%", "Blauta"], index)
    assert [e for e, _ in r["resolved"]] == entries                          # commas, a dash, txid: all fine
    why, hints = r["reasons"], r["suggestions"]
    assert why["Blauta"] == "no genus or species of this name in mGrowthDB" and hints["Blauta"] == ["Blautia"]
    assert hints["B. obeum"] == ["Blautia obeum"]                              # an abbreviated genus
    assert hints["Blautia hydrogentrophica"] == ["Blautia hydrogenotrophica"]  # a close spelling
    assert why["99999999"] == "no strain in mGrowthDB has NCBI taxon id 99999999"   # not taken as found
    assert why["%%%"].startswith("not readable")


def test_the_current_name_is_the_most_recently_published_one():
    from grownet.taxonomy import species_index as build

    class Dated(_FakeClient):
        dates = {"SMGDB00000001": "2025-11-01", "SMGDB00000003": "2024-01-01"}

        def get_study(self, sid):
            if sid not in self.studies:
                from grownet.mgrowthdb import MGrowthDBError
                raise MGrowthDBError("mGrowthDB returned HTTP 404", status=404)   # as the real client does
            return {"id": sid, "publishedAt": self.dates[sid], "experiments": [{"id": sid}]}

        def get_experiment(self, eid):
            return self.studies[eid][0]

        def study_experiments(self, sid):
            return [self.get_experiment(e["id"]) for e in self.get_study(sid)["experiments"]]

    client = Dated({"SMGDB00000001": [_exp(("Faecalibacterium duncaniae A2-165", FP))],
                    "SMGDB00000003": [_exp(("Faecalibacterium prausnitzii A2-165", FP))]})
    index = build(client)
    assert index.current[FP] == "Faecalibacterium duncaniae A2-165"          # study 1 is the more recent
    assert "faecalibacterium prausnitzii" in index and "faecalibacterium duncaniae" in index   # both resolve


def test_the_current_name_keeps_the_strain_designation_mgrowthdb_gives_it():
    """#24: the most recent study names taxon 411483 "Faecalibacterium duncaniae", with no designation,
    while two earlier ones call it "Faecalibacterium duncaniae A2-165" (live, 2026-10-12). The current name
    is the latest species, under the latest name mGrowthDB gives with a designation."""
    from grownet.taxonomy import current_name
    live = ["Faecalibacterium prausnitzii A2-165", "Faecalibacterium duncaniae A2-165",
            "Faecalibacterium duncaniae A2-165", "Faecalibacterium duncaniae"]
    assert current_name(live) == "Faecalibacterium duncaniae A2-165"
    # a designation under the OLD species is not carried onto the new one: no name is composed
    assert current_name(["Faecalibacterium prausnitzii A2-165", "Faecalibacterium duncaniae"]) == \
        "Faecalibacterium duncaniae"
    # the latest name stands when it carries a designation, even if an older one is longer
    assert current_name(["Blautia hydrogenotrophica DSM 10507 T", "Blautia hydrogenotrophica DSM 10507"]) == \
        "Blautia hydrogenotrophica DSM 10507"
    assert current_name(["Roseburia intestinalis"]) == "Roseburia intestinalis"


def test_a_genus_alone_stands_for_every_strain_of_it():
    # Karoline (2026-09-28): a genus entered resolves to all its strains in mGrowthDB, and the species it
    # expanded to are listed; "[Clostridium]" is placed outside Clostridium, so it is not Clostridium
    index = {"blautia hydrogenotrophica": {476272: "Blautia hydrogenotrophica DSM 10507"},
             "blautia obeum": {40520: "Blautia obeum ATCC 29174", 7: "Blautia obeum A2-235"},
             "[clostridium] scindens": {29347: "[Clostridium] scindens ATCC 35704"},
             "clostridium butyricum": {1492: "Clostridium butyricum"}}
    r = resolve_species(["blautia", "Clostridium"], index)
    assert r["taxon_ids"] == [476272, 40520, 7, 1492] and r["unresolved"] == []
    assert r["genera"] == {"blautia": ["Blautia hydrogenotrophica", "Blautia obeum"],
                           "Clostridium": ["Clostridium butyricum"]}
    assert resolve_species(["[Clostridium]"], index)["genera"] == {"[Clostridium]": ["[clostridium] scindens"]}


def test_an_organism_known_only_to_its_genus_is_in_that_genus():
    index = {"bacteroides fragilis": {1: "Bacteroides fragilis NCTC 9343"},
             "unclassified bacteroides": {2: "unclassified Bacteroides"}}
    assert resolve_species(["Bacteroides"], index)["taxon_ids"] == [1, 2]


# ---- an unreachable corpus read does not cost a day ------------------------------------------------

class _FlakyStudies:
    """`get_study` fails the first `failures` times it is asked for any id, then answers."""

    def __init__(self, held, failures, error):
        self.held, self.failures, self.error = held, failures, error
        self.reads, self.waits = 0, []

    def get_study(self, study_id):
        self.reads += 1
        if self.failures > 0:
            self.failures -= 1
            raise self.error
        if study_id not in self.held:
            raise MGrowthDBError(f"no such study: {study_id}", status=404)
        return {"id": study_id, "experiments": []}

    def get_experiment(self, _):
        return None


def _crawl(client, max_studies=4, miss_run=2):
    from grownet.fetch import study_ids_in_order
    return study_ids_in_order(client, "SMGDB{:08d}", max_studies, miss_run, sleep=client.waits.append)


def test_a_corpus_read_that_waiting_fixes_is_asked_again_before_the_crawl_gives_up():
    """#380, Craig's agent: the daily All network failed on 2026-12-21 and 2026-12-24 in this one place,
    before anything was derived or published, and both tracebacks end here. The artifact read got a
    run-level retry in #335 on top of the fail-closed floor of #275; this path, which reads the corpus
    itself, had none, so an id still unreachable after the client's own three attempts ended the whole
    crawl and the day's publish with it.

    One read of four fails here, so the crawl has to come back with the study it holds and to have waited
    once. Its own retry is ON TOP of the client's: `MGrowthDBClient._request` already tries a network
    failure or a 5xx three times, so reaching this retry means an id unreadable after those.
    """
    client = _FlakyStudies({"SMGDB00000001"}, 1, MGrowthDBError("timed out", status=None))
    assert _crawl(client) == ["SMGDB00000001"]
    assert client.waits == [2.0]


def test_an_answer_that_waiting_cannot_fix_ends_the_crawl_on_the_first_read():
    """The retry is the transient case alone and not a blanket, which is the rule `previous_arcs` keeps
    for the artifact read. A 403 is not an answer waiting fixes, so it raises at once and waits not at
    all: four slow reads behind a delay would report the same thing later."""
    client = _FlakyStudies({"SMGDB00000001"}, 1, MGrowthDBError("forbidden", status=403))
    with pytest.raises(MGrowthDBError, match="could not be read"):
        _crawl(client)
    assert client.waits == []
    assert client.reads == 4          # the batch is asked for WORKERS ids at a time, once, and no more


def test_an_unreachable_corpus_still_ends_the_crawl_and_says_how_often_it_asked():
    """The floor does not move: a corpus that cannot be read is never read as mGrowthDB holding fewer
    studies. What changes is that it is believed only after the reads run out, and the message says so,
    because a log that does not say how often it asked cannot tell an outage from a blip."""
    client = _FlakyStudies({"SMGDB00000001"}, 99, MGrowthDBError("timed out", status=None))
    with pytest.raises(MGrowthDBError, match="on 4 of 4 reads"):
        _crawl(client)
    assert client.waits == [2.0, 4.0, 8.0]
