"""The collection time of a spent-medium arc's supernatant, the field of
grownet.interaction_network/v6 (#359).

Karoline, 2026-12-20, settling the spent-media feature: "OK for all your suggestions, including the field
that says unrecorded, so we can include this important info in the future." Her own experiments showed
that when the supernatant was collected changes the result, and mGrowthDB has no field for it, so an arc
says "unrecorded" rather than saying nothing.

The same release gave `evidence` its fourth value, `spent_medium`, which moved no id: a new value of an
enum is not a new field. It does decide what the older files may hold, which the last tests here pin.
"""
import json
import xml.etree.ElementTree as ET

import pytest

from grownet.cytoscape import network_json
from grownet.export import to_graphml
from grownet.mgrowthdb import records_to_network
from grownet.model import SCHEMA, InteractionNetwork
from grownet.schema import validate_document

SPENT = {"source": "a", "target": "b", "source_name": "A", "target_name": "B", "effect": "facilitation",
         "strength": 1.0, "study_id": "S1", "evidence": "spent_medium", "collection_time": "stationary phase"}


def test_the_v6_field_reaches_the_file_graphml_cytoscape_and_validation():
    net = records_to_network([SPENT])
    doc = net.to_dict()
    assert doc["schema"] == SCHEMA
    assert doc["edges"][0]["collection_time"] == "stationary phase"
    notes = []
    assert validate_document(doc, notes) == [] and not [n for n in notes if "declare" in n], notes
    assert InteractionNetwork.from_dict(doc).edges[0].collection_time == "stationary phase"
    graphml = ET.fromstring(to_graphml(net))
    ns = "{http://graphml.graphdrawing.org/xmlns}"
    assert "collection_time" in {k.get("attr.name") for k in graphml.iter(f"{ns}key")}
    assert [d.text for d in graphml.iter(f"{ns}data")
            if d.get("key") == "e_collection_time"] == ["stationary phase"]
    (edge,) = network_json(net)["elements"]["edges"]
    assert edge["data"]["collection_time"] == "stationary phase"


def test_a_study_that_records_no_collection_time_says_unrecorded_rather_than_nothing():
    """Karoline asked for the value by name, so that a study which does record it can be read later
    without another format move. Every study mGrowthDB holds today records none."""
    net = records_to_network([{**SPENT, "collection_time": "unrecorded"}])
    assert net.edges[0].collection_time == "unrecorded"
    assert validate_document(net.to_dict()) == []


def test_a_collection_time_on_an_arc_that_rests_on_no_supernatant_is_a_problem():
    """A co-culture or a drop-out arc collected no supernatant, so a time on one says something that did
    not happen, and a reader filtering on the field would take such an arc for a spent-medium one."""
    doc = records_to_network([{**SPENT, "evidence": "biculture"}]).to_dict()
    problems = validate_document(doc)
    assert problems and "collection_time 'stationary phase' on evidence ('biculture',)" in problems[0]
    assert records_to_network([{**SPENT, "evidence": "biculture"}]).edges[0].validate()
    # and the same arc with no time is fine: the field is optional, not required of every arc
    assert validate_document(records_to_network(
        [{**SPENT, "evidence": "biculture", "collection_time": None}]).to_dict()) == []


def test_an_older_file_still_reads_and_validates():
    """An addition, not a change of meaning: a file written before /v6 is valid and reads with no time."""
    doc = {"schema": "grownet.interaction_network/v5", "meta": {}, "studies": [{"id": "S1"}],
           "nodes": [{"id": "a"}, {"id": "b"}],
           "edges": [{"source": "a", "target": "b", "effect": "facilitation", "study_ids": ["S1"]}]}
    assert validate_document(doc) == []
    assert InteractionNetwork.from_dict(doc).edges[0].collection_time is None


def test_a_merged_arc_carries_a_collection_time_only_where_every_arc_rests_on_a_supernatant():
    """Merging crosses evidence (Karoline, 2026-09-27), so a merge can mix a spent-medium arc with a
    co-culture one. The merged arc is then not a spent-medium arc, and a collection time on it would name a
    collection behind only part of it. Where every arc rests on a supernatant, every distinct time, as the
    techniques are."""
    from grownet.derive import _merged

    def arc(evidence, collected, strength):
        return {"source": "a", "target": "b", "effect": "facilitation", "strength": strength,
                "status": "present", "outcome": "quantified", "evidence": evidence, "study_id": "S1",
                "collection_time": collected, "condition": "c", "method": "m", "experiments": [],
                "quality": [], "cautions": [], "notes": [], "community": []}
    both = _merged([arc("spent_medium", "stationary phase", 1.0),
                    arc("spent_medium", "stationary phase", 2.0)])
    assert (both["collection_time"], both["evidence"]) == ("stationary phase", ["spent_medium"])
    two = _merged([arc("spent_medium", "24 h", 1.0), arc("spent_medium", "stationary phase", 2.0)])
    assert two["collection_time"] == "24 h; stationary phase"
    mixed = _merged([arc("spent_medium", "stationary phase", 1.0), arc("biculture", None, 2.0)])
    assert mixed["collection_time"] is None, "no time on an arc that is no longer a spent-medium arc"
    # and from /v7 it says so: the merged arc keeps both kinds, where it had named one (#367)
    assert mixed["evidence"] == ["biculture", "spent_medium"]
    # which keeps every merged arc valid: a time with evidence biculture is a problem of the document
    assert validate_document(records_to_network([mixed]).to_dict()) == []


@pytest.mark.parametrize(("schema", "kept"), [
    ("grownet.interaction_network/v3", ("biculture", "dropout")),
    ("grownet.interaction_network/v4", ("biculture", "dropout")),
    ("grownet.interaction_network/v5", ("biculture", "dropout", "steady_state"))])
def test_an_older_file_holds_no_arc_whose_evidence_its_readers_refuse(schema, kept):
    """An installed copy validates `evidence` against its own list and reports a value outside it as a
    PROBLEM, so one spent-medium arc in the file it fetches makes that whole file invalid to it and sends
    it to derive All live, which is the load the daily file exists to prevent. The value sits in a field
    every one of these formats declares, so there is nothing to remove but the arc."""
    import sys
    sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "packaging"))
    import publish_all

    def arc(evidence):
        return {"source": "a", "target": "b", "effect": "facilitation", "study_ids": ["S1"],
                "evidence": evidence, "strength": 1.0,
                "collection_time": "unrecorded" if evidence == "spent_medium" else None}
    edges = [arc(e) for e in ("biculture", "dropout", "steady_state", "spent_medium")]
    payload = {"format": "grownet.all_result/v1",
               "network": {"schema": SCHEMA, "meta": {"tool": "grownet"}, "nodes": [{"id": "a"}, {"id": "b"}],
                           "edges": edges, "studies": [{"id": "S1"}]}}
    older = publish_all.legacy_payload(payload, schema)
    assert [e["evidence"] for e in older["network"]["edges"]] == list(kept)
    assert not any("collection_time" in e for e in older["network"]["edges"]), "a field it does not declare"
    assert validate_document(older["network"]) == []
    # the same rule the live check subtracts before it compares the arc counts, so the two cannot disagree
    assert [e["evidence"] for e in publish_all.left_out_for(edges, schema)] == \
        [e for e in ("biculture", "dropout", "steady_state", "spent_medium") if e not in kept]


def test_the_publish_writes_every_format_and_the_live_check_accounts_for_the_arcs_left_out(tmp_path,
                                                                                          monkeypatch):
    """End to end on the daily artifact: one spent-medium arc in the run, every format written, and the
    live check's "the same arcs in number as the current one" rule expecting the older files to be short by
    exactly that arc rather than reporting it as a mismatch."""
    import sys
    sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "packaging"))
    import live_check
    import publish_all
    from test_gui import FakeClient

    from grownet.gui import run_query
    from grownet.model import Edge

    def with_a_spent_medium_arc(*a, **k):
        result = run_query(FakeClient(), [], dict(publish_all.DEFAULTS), all_studies=True, published=False)
        net = result["network"]
        first = net.edges[0]
        net.edges.append(Edge(source=first.target, target=first.source, effect="facilitation",
                              strength=1.0, evidence=("spent_medium",), collection_time="unrecorded",
                              study_ids=first.study_ids, condition="B_in_A_lactose", status="present",
                              metric="auc", outcome="quantified", technique="culture-level od",
                              # the numbers any arc of the comparison carries, so what the live check has
                              # left to say about this one is the partner abundance alone
                              experiments=("E1", "E2"), metric_with=0.9, metric_without=0.45,
                              n_with=3, n_without=3, p_value=0.01, q_value=0.02, significance=1.7,
                              sd=0.2, se=0.12, weight=1.0, effect_over_sd=5.0, community=(first.source,)))
        return result

    monkeypatch.setattr(publish_all, "run_query", with_a_spent_medium_arc)
    out = tmp_path / "out"
    assert publish_all.main(str(out), None, previous=lambda: None) == 0
    current = json.loads((out / publish_all.FILE).read_text(encoding="utf-8"))
    spent = [e for e in current["network"]["edges"] if e["evidence"] == ["spent_medium"]]
    assert len(spent) == 1 and spent[0]["collection_time"] == "unrecorded"
    for schema in publish_all.older_formats():
        older = json.loads((out / publish_all.file_for(schema)).read_text(encoding="utf-8"))
        held = [e for e in older["network"]["edges"] if e.get("evidence") == "spent_medium"]
        # /v6 readers know the value, so their file keeps the arc, with the one value their `evidence`
        # holds; the formats before it refuse the value, so theirs is short by exactly that arc
        if "spent_medium" in publish_all.LEGACY_EVIDENCE[schema]:
            assert len(held) == 1
            assert len(older["network"]["edges"]) == len(current["network"]["edges"])
        else:
            assert not held
            assert len(older["network"]["edges"]) == len(current["network"]["edges"]) - 1
    problems = live_check.check_published(str(out))[0]
    # the arc has no partner abundance, which the live check reads as a violation until the rule learns
    # about this design (its own task); nothing else is reported, and in particular no older file is
    # reported for holding a different number of arcs than the current one
    assert not [p for p in problems if "arcs, where the current one has" in p or "refuse the whole file" in p], \
        problems
    assert all("partner_abundance" in p or "partner abundance" in p for p in problems), problems
