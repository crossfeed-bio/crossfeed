"""`evidence` as a list, the change of grownet.interaction_network/v7 (#367).

Karoline, 2026-12-21: "when a merged arc is derived from several evidences, then they should all be kept,
so evidence becomes an array."

Merging crosses evidence, which is her decision of 2026-09-27, so a merged arc can rest on a co-culture
comparison and on a supernatant at once. It had to name ONE kind: `dropout` where any arc merged into it
was a drop-out arc, otherwise the first arc's value, and the rest of what it rested on was unsaid. The
field holds every kind now, on every arc and not only on a merged one, so no reader branches on the type.

The field keeps its name and gains no sibling, so `format-fields` cannot see this. It is a change of what
the field HOLDS, which is the case the contract says to move the id for by hand, and the older files are
written with the one value they always held.
"""
import json
import xml.etree.ElementTree as ET

import pytest

from grownet.cytoscape import network_json
from grownet.derive import _merged
from grownet.export import to_graphml
from grownet.mgrowthdb import records_to_network
from grownet.model import EVIDENCE, SCHEMA, InteractionNetwork, as_evidence
from grownet.schema import validate_document

ARC = {"source": "a", "target": "b", "source_name": "A", "target_name": "B", "effect": "facilitation",
       "strength": 1.0, "study_id": "S1", "status": "present", "outcome": "quantified",
       "condition": "c", "method": "m", "experiments": [], "quality": [], "cautions": [], "notes": [],
       "community": []}


def _arc(evidence, strength=1.0, **extra):
    return {**ARC, "evidence": evidence, "strength": strength, **extra}


def test_the_id_moved_and_the_field_is_a_list_on_every_arc():
    """An unmerged arc carries a list of one: a field whose type depends on the arc makes every reader
    branch, and nothing in the format tells a reader which arcs were merged before it reads the field."""
    assert SCHEMA == "grownet.interaction_network/v7"
    net = records_to_network([_arc("biculture")])
    doc = net.to_dict()
    assert doc["schema"] == SCHEMA
    assert json.loads(net.to_json())["edges"][0]["evidence"] == ["biculture"]
    notes = []
    assert validate_document(doc, notes) == [] and not [n for n in notes if "declare" in n], notes
    assert InteractionNetwork.from_dict(doc).edges[0].evidence == ("biculture",)


def test_a_merged_arc_keeps_every_kind_it_rests_on_and_one_kind_stays_one():
    """The acceptance check, and the whole of the change: a co-culture comparison merged with a
    supernatant comparison says both, in EVIDENCE order, where it used to say "biculture" alone. Two
    co-culture arcs merge to one value, so nothing is invented for an arc that rests on one kind."""
    mixed = _merged([_arc("biculture", 1.0), _arc("spent_medium", 3.0)])
    assert mixed["evidence"] == ["biculture", "spent_medium"]
    # the order is the format's own, not the order the arcs happened to arrive in, so two runs of one
    # derivation cannot write two different lists for one arc
    assert _merged([_arc("spent_medium", 3.0), _arc("biculture", 1.0)])["evidence"] == mixed["evidence"]
    assert list(mixed["evidence"]) == [v for v in EVIDENCE if v in mixed["evidence"]]
    assert _merged([_arc("biculture", 1.0), _arc("biculture", 3.0)])["evidence"] == ["biculture"]
    # a drop-out arc in the merge is still named, which is what the old one-value rule was protecting:
    # such an arc may act through a third species, and now it says what else it rests on too
    three = _merged([_arc("biculture", 1.0), _arc("dropout", 2.0), _arc("spent_medium", 3.0)])
    assert three["evidence"] == ["biculture", "dropout", "spent_medium"]


def test_a_bare_string_is_not_a_document_of_this_format_and_a_list_is_not_one_of_an_older_format():
    """The two forms cannot pass for each other, in either direction: a reader of /v7 that meets a string
    reads one kind where the arc may rest on four, and a reader of /v6 meets a type its schema refuses."""
    doc = records_to_network([_arc("biculture")]).to_dict()
    doc["edges"][0]["evidence"] = "biculture"
    assert [p for p in validate_document(doc) if "must be a list" in p]
    older = {"schema": "grownet.interaction_network/v6", "meta": {}, "studies": [{"id": "S1"}],
             "nodes": [{"id": "a"}, {"id": "b"}],
             "edges": [{"source": "a", "target": "b", "effect": "facilitation", "study_ids": ["S1"],
                        "evidence": "dropout"}]}
    assert validate_document(older) == []
    older["edges"][0]["evidence"] = ["dropout"]
    # and the problem says which form that id declares: written as "not in (...)", a list read as a
    # misspelled value rather than as the wrong form for the id (found in review, 2026-12-21)
    assert [p for p in validate_document(older) if "must be one of" in p and "/v6 declares" in p]
    # a misspelling of the value itself is still reported as one
    older["edges"][0]["evidence"] = "dropuot"
    assert [p for p in validate_document(older) if "not in" in p]


def test_a_file_written_before_v7_reads_as_the_list_of_its_one_value():
    """The one value an older file holds means the list of that one, so a /v6 network opens here with
    nothing lost and nothing invented."""
    doc = {"schema": "grownet.interaction_network/v6", "meta": {}, "studies": [{"id": "S1"}],
           "nodes": [{"id": "a"}, {"id": "b"}],
           "edges": [{"source": "a", "target": "b", "effect": "facilitation", "study_ids": ["S1"],
                      "evidence": "dropout"}]}
    assert InteractionNetwork.from_dict(doc).edges[0].evidence == ("dropout",)
    assert as_evidence("dropout") == ("dropout",) and as_evidence(None) == ()
    assert as_evidence(["spent_medium", "biculture"]) == ("biculture", "spent_medium")
    assert as_evidence(["dropout", "dropout"]) == ("dropout",)


def test_the_exports_name_every_kind_in_one_column():
    """GraphML and Cytoscape hold no list in an attribute, so both take the kinds joined, in the format's
    order. Cytoscape reads that column to decide whether its merge collapses parallel edges, so an arc
    resting on two kinds stays apart from one resting on either."""
    net = records_to_network([_merged([_arc("biculture", 1.0), _arc("spent_medium", 3.0)])])
    graphml = ET.fromstring(to_graphml(net))
    ns = "{http://graphml.graphdrawing.org/xmlns}"
    assert [d.text for d in graphml.iter(f"{ns}data") if d.get("key") == "e_evidence"] == \
        ["biculture; spent_medium"]
    (edge,) = network_json(net)["elements"]["edges"]
    assert edge["data"]["interaction"] == "biculture; spent_medium"


def test_the_matrix_leaves_out_an_arc_that_rests_on_a_supernatant_at_all():
    """Karoline's decision of 2026-12-20 is that the spent-media arcs are reported separately, and such an
    arc has no partner abundance for a coefficient to multiply. A merged arc holding `spent_medium` rests
    partly on one, so it stays out of the matrix as a pure one does."""
    from grownet.matrix import cells, spent_medium_arcs
    net = records_to_network([_merged([_arc("biculture", 1.0), _arc("spent_medium", 3.0)]),
                              _arc("biculture", 2.0, source="b", target="a")])
    assert [e.evidence for e in net.edges] == [("biculture", "spent_medium"), ("biculture",)]
    assert spent_medium_arcs(net) == 1
    # only the arc that rests on no supernatant takes a cell, and it is the one from b to a
    values, _conflicts = cells(net)
    assert list(values) == [("a", "b")]


@pytest.mark.parametrize(("schema", "written"), [
    ("grownet.interaction_network/v3", "dropout"),
    ("grownet.interaction_network/v6", "dropout")])
def test_an_older_file_holds_the_one_value_it_always_held(schema, written):
    """Its own merge rule, read back: `dropout` where the arc rests on a drop-out comparison, otherwise
    the first kind. A reader of any id published before /v7 sees what it saw before."""
    import sys
    sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "packaging"))
    import publish_all

    assert publish_all.legacy_evidence(["biculture", "dropout"]) == written
    assert publish_all.legacy_evidence(["biculture"]) == "biculture"
    assert publish_all.legacy_evidence([]) is None
    payload = {"format": "grownet.all_result/v1",
               "network": {"schema": SCHEMA, "meta": {"tool": "grownet"},
                           "nodes": [{"id": "a"}, {"id": "b"}], "studies": [{"id": "S1"}],
                           "edges": [{"source": "a", "target": "b", "effect": "facilitation",
                                      "study_ids": ["S1"], "evidence": ["biculture", "dropout"]}]}}
    older = publish_all.legacy_payload(payload, schema)
    assert [e["evidence"] for e in older["network"]["edges"]] == [written]
    assert validate_document(older["network"]) == [], "a string is what that format declares"


def test_an_arc_that_rests_on_a_kind_an_older_format_cannot_name_is_left_out_whole():
    """Collapsing is not a way to smuggle an arc into a file whose readers refuse one of its kinds: a
    co-culture arc merged with a supernatant one would collapse to "biculture" and tell a reader of the
    older file that it rests on a co-culture alone, so it is left out as a pure spent-medium arc is."""
    import sys
    sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "packaging"))
    import publish_all

    edges = [{"source": "a", "target": "b", "evidence": ["biculture"]},
             {"source": "a", "target": "b", "evidence": ["biculture", "spent_medium"]},
             {"source": "a", "target": "b", "evidence": ["spent_medium"]}]
    v5 = publish_all.left_out_for(edges, "grownet.interaction_network/v5")
    assert [e["evidence"] for e in v5] == [["biculture", "spent_medium"], ["spent_medium"]]
    # /v6 readers know the value, so both stay, and each is written with the one value they expect
    assert publish_all.left_out_for(edges, "grownet.interaction_network/v6") == []
