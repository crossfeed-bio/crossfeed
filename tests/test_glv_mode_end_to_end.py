"""One search in gLV mode, end to end (#142 item 11).

The integrated form is what gLV mode selects, and it is the only form that produces a gLV coefficient, so
every package a reader simulates comes through here. Every other page, command-line, report, export and
threshold test asks for `derivation=replicate`, because the double those tests share measures two points
per set, which is all the specified comparison needs and far too few to fit a row from a time course. So
this form was covered end to end nowhere, which is why #142 item 5 survived twelve commits:
`meta.statistics` claimed Welch's t-test over replicate sets for networks derived by a form that compares
no sets.

This file is that coverage. The double serves simulated gLV time courses, `run_query` runs in gLV mode
with nothing else overridden, and the test asserts both halves: the search gives arcs, and what the
network says about itself describes the derivation that made them.

**It ran at the shipped defaults until 2026-10-10**, when the default went back to the specified
comparison and gLV mode became the way to reach the integrated form (Karoline: the comparison "should be
the lenient one that allows for drop-out communities", and the two forms were only ever compared for gLV
mode). The derivation under test is unchanged; only the route to it is.
"""
import math

import pytest

from grownet.gui import DEFAULTS, glv_mode, run_query

A = "Faecalibacterium prausnitzii A2-165"
B = "Blautia hydrogenotrophica DSM 10507"
TAXA = {A: 853, B: 53443}
# B facilitates A and A does not affect B, the same shape the other double has, with a self-limitation
# each so both rows are identifiable
RATES = {A: 0.4, B: 0.3}
EFFECTS = {(A, A): -4.0e-10, (A, B): 2.0e-10, (B, A): 0.0, (B, B): -3.0e-10}
START = {A: 1.0e7, B: 5.0e8}


def _simulate(members, inoculum, t_end=10.0, step=0.01, keep=20):
    """The community integrated with small Euler steps, kept every twentieth point: the measured curves a
    fit should recover the coefficients from."""
    x = dict(inoculum)
    times, series = [0.0], [dict(x)]
    for k in range(1, int(t_end / step) + 1):
        grown = {m: x[m] * (RATES[m] + sum(EFFECTS[(m, o)] * x[o] for o in members)) for m in members}
        x = {m: max(1e-12, x[m] + step * grown[m]) for m in members}
        if k % keep == 0:
            times.append(k * step)
            series.append(dict(x))
    return times, series


def _experiment(name, members):
    return {
        "id": "E_" + name, "name": name, "cultivationMode": "batch", "description": name,
        "compartments": [{"mediumName": "Wilkins-Chalgren Anaerobe Broth"}],
        "communityStrains": [{"name": m, "NCBId": TAXA[m]} for m in members],
        "bioreplicates": [{"id": f"{name}/{i}", "name": f"{name}_{i}"} for i in (0, 1, 2)],
    }


DESIGN = {"mono A": [A], "mono B": [B], "co": [A, B]}
EXPERIMENTS = [_experiment(name, members) for name, members in DESIGN.items()]
# one simulation per experiment and replicate, the replicates differing only in their inoculum
SERIES = {}
for _name, _members in DESIGN.items():
    for _i in (0, 1, 2):
        _factor = (0.9, 1.0, 1.1)[_i]
        SERIES[(_name, _i)] = _simulate(_members, {m: START[m] * _factor for m in _members})


class TimeCourseClient:
    """One study of three experiments whose bioreplicates carry measured time courses."""

    study_id = "SMGDB00000001"

    def get_study(self, study_id):
        # ONE study, as the docstring says: it used to answer every id with the same experiments, so the
        # species-list crawl saw all 500 ids holding its strains while its own `search` named one, and a
        # species query that reads the studies the crawl saw read 500 of them (found in review,
        # 2026-12-22). A fake whose two answers disagree tests nothing about either.
        if study_id != self.study_id:
            return {"id": study_id, "experiments": []}
        return {"id": study_id, "name": "simulated study", "url": "http://example/study",
                "uploadedAt": "2025-06-26T13:03:03+00:00", "publishedAt": "2025-06-29T10:25:52+00:00",
                "experiments": [{"id": e["id"]} for e in EXPERIMENTS]}

    def study_experiments(self, study_id):
        return EXPERIMENTS if study_id == self.study_id else []

    def get_experiment(self, experiment_id):
        return next(e for e in EXPERIMENTS if e["id"] == experiment_id)

    def get_bioreplicate(self, bioreplicate_id):
        name, _, index = str(bioreplicate_id).partition("/")
        return {"id": bioreplicate_id, "name": f"{name}_{index}", "isAverage": False,
                "measurementTimeUnits": "h",
                "measurementContexts": [
                    {"id": f"{name}/{index}/{m}", "techniqueType": "qpcr", "techniqueUnits": "Cells/mL",
                     "subject": {"type": "strain", "name": m}}
                    for m in DESIGN[name]]}

    def get_measurement_series(self, context_id):
        name, index, species = str(context_id).split("/")
        times, series = SERIES[(name, int(index))]
        return [(t, row[species], None) for t, row in zip(times, series, strict=True)]

    def search(self, strain_ncbi_ids=None, metabolite_chebi_ids=None):
        return {"studies": [self.study_id]}


def _glv_query():
    """Nothing overridden beyond the gLV mode button: what the page does when a reader presses it."""
    return run_query(TimeCourseClient(), [A, B], glv_mode({}))


def _arc(result, source, target):
    """The arc from `source` to `target`, looked up by the names their nodes carry."""
    net = result["network"]
    named = {nid: node.name for nid, node in net.nodes.items()}
    return next(e for e in net.edges if named.get(e.source) == source and named.get(e.target) == target)


def test_glv_mode_derives_arcs_from_a_time_course():
    result = _glv_query()
    # gLV mode selects the integrated form; the default is the specified comparison (2026-10-10)
    assert result["settings"]["derivation"] == "integrated" != DEFAULTS["derivation"]
    assert result["errors"] == [] and result["unresolved"] == []
    assert result["network"].edges, "gLV mode derived nothing from a time course"
    # B facilitates A, which is the only non-zero off-diagonal in the simulation
    facilitation = _arc(result, B, A)
    assert facilitation.effect == "facilitation" and facilitation.coefficient > 0
    assert facilitation.coefficient_unit.startswith("1/(h x ")
    # the identity the arc rests on, which is what makes it comparable with a ratio arc
    assert facilitation.strength is not None


def test_what_the_network_says_about_itself_describes_the_derivation_that_made_it():
    """#142 item 5, end to end: `meta.statistics` and `meta.provisional` used to be module constants
    copied into every network, so a file derived by the integrated form said it had run Welch's
    two-sided t-test on per-replicate log2 values and compared replicate sets."""
    meta = _glv_query()["network"].meta
    said = meta["statistics"]["test"]
    assert "Welch" not in said
    assert "fitted log2 strength" in said and "monoculture stage" in said
    assert "Satterthwaite" in said
    assert "Welch" not in meta["provisional"]
    assert "generalized Lotka-Volterra" in meta["provisional"]
    # and the rest of meta.statistics is still the machinery that ran: the correction and the count
    assert "Benjamini-Hochberg" in meta["statistics"]["correction"]
    assert meta["statistics"]["tests"] >= 0


def test_the_report_the_page_and_the_export_all_carry_the_derivations_own_words():
    """The claim travelled into the report, the page and GraphML, so each is checked where a reader meets
    it rather than only in `meta`."""
    from grownet.export import to_graphml
    from grownet.gui import render_result
    from grownet.report import report_text
    result = _glv_query()

    text = report_text(result)
    assert "Welch" not in text
    assert "fitted log2 strength" in text

    page = render_result("tok", result)
    assert "Welch" not in page

    graphml = to_graphml(result["network"])
    assert "Welch" not in graphml


def test_the_statistics_a_default_arc_carries_are_the_two_component_ones():
    """#142 item 2 end to end: an arc's `se` carries the monoculture stage, and says how much of it does."""
    result = _glv_query()
    arc = _arc(result, B, A)
    assert arc.se is not None and arc.sd is not None
    assert arc.se_replicates is not None and arc.se_rate_stage is not None
    assert arc.rate_stage_method.startswith("bootstrap of 3 monoculture replicate(s)")
    assert arc.rate_stage_n == 3
    # `se` is rounded to four decimals on the record, so the relation holds to half of the last digit
    assert arc.se == pytest.approx(math.sqrt(arc.se_replicates ** 2 + arc.se_rate_stage ** 2), abs=5e-5)


def test_the_package_prose_states_the_formula_the_derivation_actually_fitted():
    """#142 item 6: the gLV package's README.txt and the payload's `caveats.coefficients` stated the
    comparison's formula, `(r_with - r_without) / x_j` over a rate window, for every package including
    one derived by the integrated form, which fits the row from the time course and never takes that
    difference. Both now follow the derivation, and `caveats.derivation` names it."""
    import zipfile

    from grownet import matrix
    result = _glv_query()
    net, rates = result["network"], result.get("rates") or {}
    assert matrix.derivation_of(net) == "integrated"

    payload = matrix.glv_payload(net, rates)
    assert payload["caveats"]["derivation"] == "integrated"
    assert "(r_with - r_without)" not in payload["caveats"]["coefficients"]
    assert "integral(x_j dt)" in payload["caveats"]["coefficients"]

    with zipfile.ZipFile(io_bytes(matrix.glv_package(net, rates))) as archive:
        readme = archive.read("README.txt").decode("utf-8")
    assert "(r_with - r_without)" not in readme
    assert "fitted from the whole measured time course" in readme

    # and the comparison's own package still states the comparison's formula
    other = run_query(TimeCourseClient(), [A, B], {"derivation": "replicate", "metric": "growth_rate"})
    assert matrix.derivation_of(other["network"]) == "replicate"
    said = matrix.glv_payload(other["network"], other.get("rates") or {})["caveats"]["coefficients"]
    assert "(r_with - r_without)" in said


def io_bytes(data: bytes):
    import io
    return io.BytesIO(data)


def test_the_zip_and_the_payload_carry_the_same_numbers_to_four_significant_digits():
    """#142 item 15, Craig's agent on #135: that PR exists to establish that the two routes carry the same
    numbers, and each was tested against hand arithmetic on its own fixture rather than against the other.
    They agree to four significant digits, because `coefficient_csv` is `.4g` and the payload carries the
    raw float, so a reader who diffs them finds a difference in the fifth digit and should not have to
    wonder which is wrong."""
    import csv
    import io
    import zipfile

    from grownet import matrix
    result = _glv_query()
    net, rates = result["network"], result.get("rates") or {}
    payload = matrix.glv_payload(net, rates)

    with zipfile.ZipFile(io_bytes(matrix.glv_package(net, rates))) as archive:
        name = next(n for n in archive.namelist() if n.startswith("interaction_matrix"))
        rows = list(csv.reader(io.StringIO(archive.read(name).decode("utf-8"))))

    header, body = rows[0][1:], rows[1:]
    from_zip = {(row[0], header[j]): float(value)
                for row in body for j, value in enumerate(row[1:]) if value not in ("", "0")}
    block = payload["matrices"][0]
    names = block["organisms"]
    from_payload = {(names[i], names[j]): block["interactions"][i][j]
                    for i in range(len(names)) for j in range(len(names))}
    assert from_zip, "the package held no non-zero cell to compare"
    for key, value in from_zip.items():
        assert key in from_payload, key
        # four significant digits is what the CSV carries, and no more is claimed of the agreement
        assert value == pytest.approx(from_payload[key], rel=1e-4), key


class DeclineClient(TimeCourseClient):
    """The same study, measured well past the peak: every curve carries a decaying tail.

    Karoline, 2026-10-07: "the effect 1 organism has on another can change along the growth curve. this
    is not something we treat here, but something we can warn about." The integrated model has no death
    term, so the rows stop at the end of the plateau after the maximum, and a course measured three times
    as long as its growth phase is fitted on the early third of itself. On SMGDB00000002, her example,
    that is 0 to 32 of 120 measured hours.
    """

    # the growth phase is sampled every 0.2 h and runs to 10 h; the tail adds 20 points 1.5 h apart, so
    # the course runs to 40 h and the fit covers the first quarter of it
    TAIL_STEP, TAIL_POINTS, DECAY = 1.5, 20, 0.3

    def get_measurement_series(self, context_id):
        points = super().get_measurement_series(context_id)
        last_t, last_v, _ = points[-1]
        tail = [(last_t + self.TAIL_STEP * k, last_v * math.exp(-self.DECAY * self.TAIL_STEP * k), None)
                for k in range(1, self.TAIL_POINTS + 1)]
        return points + tail


def test_an_arc_fitted_on_part_of_the_course_says_which_part():
    """The window is a quarter of the course here (10 h of 40), so every arc carries the share, the
    caution and a note naming both spans. Without the tail the same search fits the whole course and
    carries neither."""
    from grownet.derive import WINDOW_PARTIAL

    arc = _arc(run_query(DeclineClient(), [A, B], glv_mode({})), B, A)
    assert arc.fit_window_share == pytest.approx(10.0 / 40.0, abs=0.05)
    assert WINDOW_PARTIAL in arc.cautions
    note = next(n for n in arc.notes if "the fit covers" in n)
    assert "of 0 to 40 h measured" in note and "no lag and no death term" in note

    whole = _arc(_glv_query(), B, A)
    assert whole.fit_window_share > 0.9        # the plateau rule trims the flat tail of the last point
    assert WINDOW_PARTIAL not in whole.cautions


def test_every_default_arc_says_how_large_a_rate_mismatch_would_explain_it_away():
    """#155 item 1: the monoculture rate is held fixed when the partners are fitted, so the arc absorbs
    any difference between the rate the organism had alone and the rate it had beside its partner, and
    nothing in a growth curve measures that difference. Here the simulated monocultures and co-cultures
    share one rate, so the arc is real and survives a large mismatch: B facilitates A with
    A_AB = 2e-10, and the rate would have to move by tens of per cent to cancel it.
    """
    arc = _arc(_glv_query(), B, A)
    assert arc.rate_mismatch_to_zero is not None
    assert abs(arc.rate_mismatch_to_zero) > 0.1, arc.rate_mismatch_to_zero
    # the sign says which way the held rate would have to move. A higher rate explains more of the
    # organism's own growth, which removes the need for a facilitating partner, so a facilitation arc is
    # cancelled by a higher rate and an inhibition arc by a lower one: the mismatch carries the sign of
    # the coefficient. The planted-mismatch test in test_integrated.py checks the magnitude.
    assert (arc.rate_mismatch_to_zero > 0) == (arc.coefficient > 0)


def test_both_derivations_cite_a_study_by_the_same_field():
    """mGrowthDB's study record has no `citation` key and never had: its keys are id, name, projectId,
    description, url, publishedAt, uploadedAt and experiments. The integrated path read `citation` and so
    wrote an empty one for every study, in the JSON, in the report's "cite the studies behind the edges
    you use" block and in the page's Sources, while the comparison read `name` and wrote the title. The
    published All artifact carried accession numbers in place of titles (found 2026-10-10).

    This asserts the two paths read the same field of the same record, which is the thing that drifted,
    rather than asserting a string.
    """
    import inspect
    import re

    from grownet import derive as replicate_path
    from grownet import integrated as integrated_path

    def cited_field(source: str) -> str:
        """The field ASSIGNED to study_citation, not any field named near it.

        This took a 160-character window after `"study_citation"` and returned the first of
        ("name", "citation", "title", "id") that appeared anywhere in it. The regression it documents is
        `{"study_citation": study.get("citation", ""), "study_name": study.get("name", "")}`, whose window
        holds both, and "name" was checked first, so the helper returned "name" for the broken source and
        for the fixed one alike: the test passed on the exact bug it was written for (found reviewing this
        test, 2026-10-10). It now reads the assignment.
        """
        match = re.search(r'"study_citation":\s*study\.get\(\s*"(\w+)"', source)
        if match is None:
            raise AssertionError("no study.get assigned to study_citation")
        return match.group(1)

    assert cited_field(inspect.getsource(replicate_path)) == "name"
    assert cited_field(inspect.getsource(integrated_path)) == "name"

    # and the helper tells the regression from the fix, which is what the old one could not do. These are
    # the two real sources, so the two assertions above are reachable rather than true of any source.
    regression = '    m = {"study_citation": study.get("citation", ""), "study_name": study.get("name", "")}'
    fixed = '    m = {"study_citation": study.get("name") or study.get("id", ""), "study_name": ""}'
    assert cited_field(regression) == "citation"           # the bug is visible now
    assert cited_field(fixed) == "name"                    # and distinguishable from the fix


def test_a_published_rate_does_not_move_with_a_display_flag():
    """#204, Karoline 2026-10-12 (option 1): the published rate is a property of the organism, so it comes
    from every row the derivation fitted, not from the arcs a display filter kept. It was a median over
    the surviving arcs, and `--include-absent` moved Roseburia's rate by 14 per cent on SMGDB00000007."""
    def rates(**over):
        r = run_query(TimeCourseClient(), [A, B], {**glv_mode({}), **over})
        organisms = (r["network"].meta.get("growth_rates") or {}).get("organisms", {})
        return {e["name"]: (e["rate"], e.get("capacity")) for e in organisms.values()}

    default, with_absent = rates(), rates(include_absent=True)
    assert default and with_absent
    shared = set(default) & set(with_absent)
    assert shared, (default, with_absent)
    assert {n: default[n] for n in shared} == {n: with_absent[n] for n in shared}
    # the simulation's own rates come back for both, whichever arcs the display keeps
    for name, (rate, _) in default.items():
        assert abs(rate - RATES[name]) < 0.05 * RATES[name], (name, rate)


def test_the_rate_is_the_median_over_every_fitted_row_not_the_kept_ones(monkeypatch):
    """The case the simulation above cannot show, since all its rows of one organism carry one rate: two
    rows of B fitted at different rates, one of which the absence threshold hides. The median over the
    kept row was 0.3; over every fitted row it is 0.4, with the flag or without it."""
    from test_gui import FakeClient

    import grownet.gui as gui

    def row(source, strength, sd, rate):
        return {"source": source, "target": "b", "source_name": source.upper(), "target_name": "B",
                "effect": "facilitation", "strength": strength, "weight": strength, "sd": sd, "se": sd / 2,
                "p_value": 0.01, "n_with": 3, "n_without": 3, "outcome": "quantified", "study_id": "S1",
                "metric": "integrated:two_stage", "fitted_rate": rate, "fitted_rate_unit": "1/h",
                "evidence": "biculture", "medium": "WC"}

    rows = [row("a", 2.0, 0.5, 0.3), row("c", 0.1, 1.0, 0.5)]        # the second is below k * sd
    monkeypatch.setattr(gui, "derive_interactions", lambda *a, **k: ([dict(r) for r in rows], []))
    got = {}
    for flag in (False, True):
        r = gui.run_query(FakeClient(), [], {**glv_mode({}), "include_absent": flag}, all_studies=True,
                          published=False)
        got[flag] = (r["network"].meta.get("growth_rates") or {}).get("organisms", {})["b"]["rate"]
    assert got[False] == got[True] == 0.4, got


def test_the_command_line_takes_the_rate_from_every_fitted_row_too(monkeypatch, tmp_path):
    """The same fix on `derive <study> --live --glv-mode --rates`, which overwrote its records with the
    kept ones before reading the rates from them."""
    from test_gui import FakeClient

    import grownet.derive as derive
    import grownet.mgrowthdb as mgrowthdb
    from grownet.__main__ import main

    def row(source, strength, sd, rate):
        return {"source": source, "target": "b", "source_name": source.upper(), "target_name": "B",
                "effect": "facilitation", "strength": strength, "weight": strength, "sd": sd, "se": sd / 2,
                "p_value": 0.01, "n_with": 3, "n_without": 3, "outcome": "quantified", "study_id": "S1",
                "metric": "integrated:two_stage", "fitted_rate": rate, "fitted_rate_unit": "1/h",
                "evidence": "biculture", "medium": "WC"}

    rows = [row("a", 2.0, 0.5, 0.3), row("c", 0.1, 1.0, 0.5)]
    monkeypatch.setattr(derive, "derive_interactions", lambda *a, **k: ([dict(r) for r in rows], []))
    monkeypatch.setattr(mgrowthdb, "MGrowthDBClient", lambda *a, **k: FakeClient())
    got = {}
    for flag in ([], ["--include-absent"]):
        out = tmp_path / f"r{len(flag)}.csv"
        main(["derive", "SMGDB00000001", "--live", "--glv-mode", "--rates", str(out), "--out",
              str(tmp_path / "n.json"), *flag])
        line = [x for x in out.read_text(encoding="utf-8").splitlines() if x.startswith("B,")][0]
        got[bool(flag)] = float(line.split(",")[1])
    assert got[False] == got[True] == 0.4, got



def test_glv_mode_with_genera_merged_still_reports_the_fitted_rates():
    """Round 2 of the review: the fitted rates are keyed by strain and a genus-merged network by genus, so
    filtering on `nid in net.nodes` kept none and the report said no growth rate could be computed."""
    r = run_query(TimeCourseClient(), [A, B], {**glv_mode({}), "merge_genera": True})
    organisms = (r["network"].meta.get("growth_rates") or {}).get("organisms", {})
    assert organisms and set(organisms) <= set(r["network"].nodes), organisms


def test_the_command_line_with_genera_merged_reports_the_fitted_rates_too(monkeypatch, tmp_path):
    """Round 3 of the review: the page's half of the fix above had a test and the command line's did not, so
    deleting `matrix.for_nodes` from `__main__._rates_of` left every test green and the rates file empty:
    the fitted rates are keyed by strain and a genus-merged network has genus nodes."""
    from test_gui import FakeClient

    import grownet.derive as derive
    import grownet.mgrowthdb as mgrowthdb
    from grownet.__main__ import main

    def row(source, name, rate):
        return {"source": source, "target": "b", "source_name": name, "target_name": "Roseburia intestinalis",
                "source_identity": "ncbi", "target_identity": "ncbi",
                "effect": "facilitation", "strength": 2.0, "weight": 2.0, "sd": 0.5, "se": 0.25,
                "p_value": 0.01, "n_with": 3, "n_without": 3, "outcome": "quantified", "study_id": "S1",
                "metric": "integrated:two_stage", "fitted_rate": rate, "fitted_rate_unit": "1/h",
                "evidence": "biculture", "medium": "WC"}

    rows = [row("a", "Blautia obeum", 0.3), row("c", "Blautia wexlerae", 0.5)]
    monkeypatch.setattr(derive, "derive_interactions", lambda *a, **k: ([dict(r) for r in rows], []))
    monkeypatch.setattr(mgrowthdb, "MGrowthDBClient", lambda *a, **k: FakeClient())
    out = tmp_path / "r.csv"
    main(["derive", "SMGDB00000001", "--live", "--glv-mode", "--merge-genera", "--rates", str(out), "--out",
          str(tmp_path / "n.json")])
    lines = out.read_text(encoding="utf-8").splitlines()[1:]
    assert [line.split(",")[0] for line in lines] == ["Roseburia"], lines      # the genus node, by its name
    assert float(lines[0].split(",")[1]) == 0.4                                # the median of 0.3 and 0.5


def test_glv_mode_names_a_renamed_strain_s_fitted_rate_on_its_genus_by_its_current_name():
    """Round 4 of the review (#24): the fitted rates carry the study's name, and the genus row listed the
    strain by it while the arcs used the current one."""
    from grownet.taxonomy import SpeciesIndex
    index = SpeciesIndex({"faecalibacterium prausnitzii": {853: A}, "blautia hydrogenotrophica": {53443: B}},
                         current={853: "Faecalibacterium duncaniae A2-165"})
    r = run_query(TimeCourseClient(), ["Faecalibacterium prausnitzii", "Blautia hydrogenotrophica"],
                  {**glv_mode({}), "merge_genera": True}, index=index)
    organisms = r["network"].meta["growth_rates"]["organisms"]
    assert organisms["Faecalibacterium"]["merged_from"] == ["Faecalibacterium duncaniae A2-165"], organisms


def test_the_command_line_measures_rates_for_a_genus_network_too(monkeypatch, tmp_path):
    """Round 15 of the review: `derive <study> --live --merge-genera --report-rates` asked for the
    monocultures of the network's nodes, which are genera, so no rate was computed for any; the page asks
    for the organisms of the arcs before the merge. The rate stage answers only for what it is asked."""
    from test_gui import FakeClient

    import grownet.derive as derive
    import grownet.mgrowthdb as mgrowthdb
    from grownet.__main__ import main

    def row(source, name):
        return {"source": source, "target": "b", "source_name": name, "target_name": "Roseburia intestinalis",
                "source_identity": "ncbi", "target_identity": "ncbi", "effect": "facilitation", "strength": 2.0,
                "weight": 2.0, "sd": 0.5, "se": 0.25, "p_value": 0.01, "n_with": 3, "n_without": 3,
                "outcome": "quantified", "study_id": "S1", "metric": "growth_rate:easylinear:5",
                "metric_with": 0.4, "metric_without": 0.1, "evidence": "biculture", "medium": "WC"}

    measured = {"a": {"name": "Blautia obeum", "rate": 0.3, "unit": "1/h", "n": 3, "studies": ["S1"]},
                "c": {"name": "Blautia wexlerae", "rate": 0.5, "unit": "1/h", "n": 3, "studies": ["S1"]},
                "b": {"name": "Roseburia intestinalis", "rate": 0.2, "unit": "1/h", "n": 3, "studies": ["S1"]}}

    def growth_rates(client, studies, wanted=None, **kwargs):
        return {k: v for k, v in measured.items() if k in (wanted or ())}, []
    rows = [row("a", "Blautia obeum"), row("c", "Blautia wexlerae")]
    monkeypatch.setattr(derive, "derive_interactions", lambda *a, **k: ([dict(r) for r in rows], []))
    monkeypatch.setattr(derive, "growth_rates", growth_rates)
    monkeypatch.setattr(mgrowthdb, "MGrowthDBClient", lambda *a, **k: FakeClient())
    out = tmp_path / "r.csv"
    main(["derive", "SMGDB00000001", "--live", "--derivation", "replicate", "--metric", "growth_rate",
          "--merge-genera", "--report-rates", "--rates", str(out), "--out", str(tmp_path / "n.json")])
    lines = {line.split(",")[0]: line for line in out.read_text(encoding="utf-8").splitlines()[1:]}
    assert set(lines) == {"Blautia", "Roseburia"}, lines
    assert float(lines["Blautia"].split(",")[1]) == 0.4                         # the median of 0.3 and 0.5
