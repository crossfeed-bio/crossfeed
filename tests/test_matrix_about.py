"""The adjacency matrix CSV travels with a description of itself (#212)."""
import os

from grownet import matrix
from grownet.__main__ import main
from grownet.mgrowthdb import records_to_network


def _arc(source, target, strength, outcome="quantified", **extra):
    return {"source": source, "target": target, "source_name": source.upper(), "target_name": target.upper(),
            "effect": "facilitation" if (strength or 0) >= 0 else "inhibition", "strength": strength,
            "status": "present", "outcome": outcome, "study_id": "S1", "metric": "auc", "medium": "WC",
            **extra}


def _net(arcs, **settings):
    return records_to_network(arcs, meta={"tool_version": "9.9.9", "derived_at": "2026-10-12T09:00:00+00:00",
                                          "source_db": "mGrowthDB (live)", "absence": {"k": 1.0},
                                          "settings": {"derivation": "replicate", "metric": "auc", **settings}})


def test_the_description_says_what_the_grid_cannot():
    """Provenance, orientation, the meaning of 0 and NA, the settings, the sources."""
    about = matrix.matrix_about(_net([_arc("a", "b", 1.5)]), "x.csv")
    for said in ("9.9.9", "2026-10-12T09:00:00+00:00", "describes x.csv, 2 x 2", "Rows are the affected organism",
                 "Derivation: replicate", "Metric: auc", "(k = 1.0)", "0 is no arc", "NA is a comparison",
                 'metric: "auc"', "SOURCES", "S1"):
        assert said in about, f"{said!r} missing"


def test_two_settings_give_the_same_looking_grid_and_different_descriptions():
    """#212: `--metric max` changes every number and the CSV looks the same. The description does not."""
    auc = matrix.matrix_about(_net([_arc("a", "b", 1.5)], metric="auc"))
    peak = matrix.matrix_about(_net([_arc("a", "b", 1.5)], metric="max"))
    assert 'metric: "auc"' in auc and 'metric: "max"' in peak


def test_the_pairs_the_grid_leaves_at_zero_for_disagreeing_are_named():
    """`matrix_csv` dropped the conflicts `rows()` returns, so such a pair printed as 0 with nothing naming it."""
    net = _net([_arc("a", "b", 1.5), _arc("a", "b", -1.2, study_id="S2")])
    assert "0" in matrix.matrix_csv(net).splitlines()[1]
    about = matrix.matrix_about(net)
    assert "CONFLICTS: left at 0 because the arcs of the pair disagree in sign" in about
    assert "A on B (within one design: every arc unknown)" in about


def test_a_conflict_across_designs_is_told_apart_from_one_within_a_design():
    """Craig's agent, reading #278 and #280 together: of the All network's three sign conflicts one is
    biculture against drop-out, the result #278 names, and two are scatter among biculture arcs."""
    across = _net([_arc("a", "b", 1.5, evidence="biculture"), _arc("a", "b", -1.2, evidence="dropout",
                                                                    study_id="S2")])
    within = _net([_arc("a", "b", 1.5, evidence="biculture"), _arc("a", "b", -1.2, evidence="biculture",
                                                                    study_id="S2")])
    assert "A on B (across designs: biculture and dropout)" in matrix.matrix_about(across)
    assert "A on B (within one design: every arc biculture)" in matrix.matrix_about(within)


def test_an_na_cell_is_listed_with_its_bound():
    """An obligate arc's bound is a lower one and an abolished arc's an upper one; the sidecar said "at
    least" for both, so an abolished arc read "at least -2.5" (found in review)."""
    net = _net([_arc("a", "b", None, outcome="obligate", strength_bound=2.5),
                _arc("c", "b", None, outcome="abolished", strength_bound=-2.5)])
    assert "NA" in matrix.matrix_csv(net)
    about = matrix.matrix_about(net)
    assert "NA CELLS" in about and "A on B: at least +2.5" in about
    assert "C on B: at most -2.5" in about


def test_the_command_line_writes_it_beside_the_csv(tmp_path):
    out = tmp_path / "net.csv"
    fixture = os.path.join(os.path.dirname(__file__), "fixtures", "example_interactions.json")
    assert main(["derive", "SYNTHETIC-EXAMPLE", "--fixture", fixture, "--format", "matrix",
                 "--out", str(out)]) == 0
    about = (tmp_path / "net.about.txt").read_text(encoding="utf-8")
    assert "describes net.csv" in about and "SETTINGS: none recorded" in about
    assert matrix.about_name("a/b/grownet_matrix.csv") == "a/b/grownet_matrix.about.txt"
    assert matrix.about_name("matrix") == "matrix.about.txt"


def test_an_incomplete_run_says_so_beside_the_grid_and_in_graphml():
    """Round 2 of the review: neither the sidecar's INCOMPLETE block nor GraphML's completeness keys had a
    test that failed without them; and a failure only in the rate stage touches no cell."""
    import xml.etree.ElementTree as ET

    from grownet.export import to_graphml
    net = _net([_arc("a", "b", 1.5)])
    net.meta.update({"complete": False, "errors": ["S9: HTTP 404"]})
    about = matrix.matrix_about(net)
    assert "INCOMPLETE" in about and "a 0 below can be a" in about and "S9: HTTP 404" in about
    net.meta["errors"] = ["2 replicate(s) could not be read while reading growth rates"]
    assert "the cells below are not affected" in matrix.matrix_about(net)
    # one failure of each kind: the arcs' failure decides (round 3 of the review, `all` for `any`)
    both = ["S9: HTTP 404", "2 replicate(s) could not be read while reading growth rates"]
    net.meta["errors"] = list(both)
    mixed = matrix.matrix_about(net)
    assert "a 0 below can be a" in mixed and "the cells below are not affected" not in mixed
    net.meta["errors"] = both[1:]
    ns = "{http://graphml.graphdrawing.org/xmlns}"
    graph = ET.fromstring(to_graphml(net)).find(f"{ns}graph")
    data = {d.get("key"): d.text for d in graph.findall(f"{ns}data")}
    assert data["g_complete"] == "false" and "growth rates" in data["g_errors"]
    net.meta.update({"complete": True, "errors": []})
    assert "INCOMPLETE" not in matrix.matrix_about(net)


def test_the_sidecar_gives_the_r_line_that_keeps_the_names():
    about = matrix.matrix_about(_net([_arc("a", "b", 1.5)]))
    assert "read.csv(file, row.names = 1, check.names = FALSE)" in about


def test_the_report_does_not_call_a_technique_narrowed_run_all_of_mgrowthdb():
    """The Technique setting narrows a run as surely as the second box does: `--technique plates` keeps
    curves measured by plates and drops every replicate with none, taking the live All network from 42
    organisms and 356 arcs to 4 and 15, and the report's query line still read "all of mGrowthDB (every
    study, with every partner)" (found in review, 2026-12-22)."""
    from grownet.model import InteractionNetwork
    from grownet.report import report_text
    net = InteractionNetwork(meta={"settings": {"technique": "plates"}, "data": {}})
    result = {"network": net, "all": True, "studies": ["S1"], "resolved": [], "unresolved": [],
              "skipped": [], "errors": [], "settings": {"technique": "plates"}}
    said = report_text(result)
    assert "query: All, narrowed: every study measured by plates, the Technique setting" in said
    assert "all of mGrowthDB" not in said
    # and with no technique the line is the plain one, since nothing narrowed the run
    plain = dict(result, settings={}, network=InteractionNetwork(meta={"settings": {}, "data": {}}))
    assert "query: all of mGrowthDB (every study, with every partner)" in report_text(plain)


def test_the_0_and_na_sentences_name_where_each_list_is():
    """Both pointers were "(listed below)", which is every list in the file, and the sections they mean
    sit under their own headings (found in review, 2026-12-21; reverting either left the suite green,
    found 2026-12-22)."""
    from grownet.matrix import matrix_about
    from grownet.mgrowthdb import records_to_network
    net = records_to_network([
        {"source": "a", "target": "b", "source_name": "A", "target_name": "B", "effect": "facilitation",
         "strength": 1.0, "status": "present", "outcome": "quantified", "metric": "auc",
         "evidence": ["biculture"], "study_id": "S1"}])
    flat = " ".join(matrix_about(net).split())
    assert "the pair's arcs disagree in sign (listed under CONFLICTS below where this file has any)" in flat
    assert "listed under NA CELLS below, with the bound the network's arcs carry" in flat
    assert "(listed below)" not in flat and "listed below with the bound" not in flat


def test_every_section_the_sidecar_points_at_is_a_section_it_writes():
    """The 0-cell sentence points a reader at CONFLICTS, NA CELLS and SUPERNATANT PAIRS, and the
    conflicts heading was written as "LEFT AT 0 BECAUSE THE ARCS OF THE PAIR DISAGREE IN SIGN", so the
    pointer named a section the file does not have while the other two resolved (found in review,
    2026-12-22). This checks the pointers against the headings, so a rename of either is caught."""
    from grownet.matrix import matrix_about
    from grownet.mgrowthdb import records_to_network

    def arc(source, target, strength, evidence=("biculture",), outcome="quantified", metric="auc"):
        return {"source": source, "target": target, "source_name": source.upper(),
                "target_name": target.upper(), "effect": "facilitation" if strength else "inhibition",
                "strength": strength, "status": "present", "outcome": outcome, "metric": metric,
                "evidence": list(evidence), "study_id": "S1"}

    # a sign conflict, an NA cell and a pair whose only arc rests on a supernatant: all three sections
    net = records_to_network([
        arc("a", "b", 1.0), arc("a", "b", -1.0),                      # the pair disagrees in sign
        arc("c", "b", None, outcome="abolished"),                     # no ratio exists
        arc("d", "e", -2.0, evidence=("spent_medium",))])             # no cell in this matrix
    about = matrix_about(net)
    headings = [line.split(":")[0].split(" (")[0] for line in about.splitlines()
                if line[:1].isupper() and line.strip() == line and line.isupper() is False]
    for pointer in ("CONFLICTS", "NA CELLS", "SUPERNATANT PAIRS"):
        assert f"listed under {pointer}" in " ".join(about.split()), pointer
        assert any(line.startswith(pointer) for line in about.splitlines()), (pointer, headings)
