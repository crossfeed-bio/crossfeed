"""The adjacency matrix and the gLV package, on hand-built networks (#108).

Karoline's conventions, 2026-10-03: a cell holds the log2 mean as it is; the diagonal is -1 by convention;
rows are affected and columns are the actor; an empty or absent cell is 0; each organism appears once, so
arcs of one pair are merged across studies by their median, and a pair whose arcs disagree in sign is left
at 0 and named. Then, on the first build: "obligate and abolished arcs need to carry numbers reflecting
the strong effect, how about 10 with the appropriate sign?", so a comparison with no ratio enters the
matrix as +10 (obligate) or -10 (abolished).

Those conventions are the **adjacency matrix**, which is what this file checks. The gLV package left them
behind on #119, on her decision on #116: it holds fitted coefficients, one matrix per abundance unit, and
`tests/test_glv_coefficients.py` checks it.
"""
import csv
import io
import zipfile

from grownet import matrix
from grownet.mgrowthdb import records_to_network


def _net(records):
    return records_to_network(records)


def _arc(source, target, strength, **extra):
    return {"source": source, "target": target, "source_name": source.upper(), "target_name": target.upper(),
            "effect": "facilitation" if strength > 0 else "inhibition", "strength": strength,
            "weight": abs(strength), "status": "present", "outcome": "quantified", "study_id": "S1", **extra}


def _read(text):
    table = list(csv.reader(io.StringIO(text)))
    names = table[0][1:]
    # a censored cell is written `NA` since #129 settled, which float() cannot read: it is kept as it is
    values = {(row[0], names[i]): (cell if cell == "NA" else float(cell))
              for row in table[1:] for i, cell in enumerate(row[1:])}
    return names, values


def test_a_cell_is_the_effect_of_the_column_on_the_row():
    # one arc: a affects b by +1.5. dx_b/dt reads row b, column a
    names, values = _read(matrix.matrix_csv(_net([_arc("a", "b", 1.5)])))
    assert names == ["A", "B"]
    assert values[("B", "A")] == 1.5          # the actor is the column
    assert values[("A", "B")] == 0.0          # nothing says b affects a
    assert values[("A", "A")] == 0.0 and values[("B", "B")] == 0.0


def test_the_glv_matrix_carries_minus_one_on_the_diagonal():
    names, values = _read(matrix.matrix_csv(_net([_arc("a", "b", 1.5)]), matrix.DIAGONAL))
    assert values[("A", "A")] == -1.0 and values[("B", "B")] == -1.0
    assert values[("B", "A")] == 1.5          # the diagonal is a convention, the rest is untouched


def test_each_organism_appears_once_and_parallel_arcs_merge_by_their_median():
    # the same pair in three studies: +1, +2, +6 give the median, not the mean (4.5 would be the mean)
    arcs = [_arc("a", "b", 1.0, study_id="S1"), _arc("a", "b", 2.0, study_id="S2"),
            _arc("a", "b", 6.0, study_id="S3")]
    names, values = _read(matrix.matrix_csv(_net(arcs)))
    assert names == ["A", "B"] and values[("B", "A")] == 2.0


def test_a_pair_whose_arcs_disagree_in_sign_is_left_at_zero_and_named():
    arcs = [_arc("a", "b", 1.0, study_id="S1"), _arc("a", "b", -2.0, study_id="S2")]
    net = _net(arcs)
    names, values = _read(matrix.matrix_csv(net))
    assert values[("B", "A")] == 0.0
    _, _, conflicts = matrix.rows(net)
    assert conflicts == [("B", "A")]          # (affected, actor), by their labels


def test_an_absent_arc_is_zero():
    _, values = _read(matrix.matrix_csv(_net([_arc("a", "b", -0.2, status="absent")])))
    assert values[("B", "A")] == 0.0          # the threshold judged it no interaction


def test_an_obligate_arc_is_plus_ten_and_an_abolished_one_minus_ten():
    """Karoline, 2026-10-03: "obligate and abolished arcs need to carry numbers reflecting the strong
    effect, how about 10 with the appropriate sign?" Neither has a log2 ratio, since one side did not grow
    at all. The stated extreme carried that cell until #129 settled on 2026-10-08: the cell is now `NA`,
    the measured bound travels on the arc, and the number 10 is in no output. 0 would be wrong in the
    other direction, since it reads as no interaction about the strongest effect there is."""
    arcs = [dict(_arc("a", "b", 1.0), strength=None, outcome="obligate", effect="facilitation"),
            dict(_arc("a", "c", 1.0), strength=None, outcome="abolished", effect="inhibition")]
    text = matrix.matrix_csv(_net(arcs))
    _, values = _read(text)
    assert values[("B", "A")] == "NA" and values[("C", "A")] == "NA"
    assert not any(cell in ("10", "-10") for row in text.splitlines()[1:] for cell in row.split(",")[1:])
    assert sorted(matrix.bounded_cells(_net(arcs))) == [("B", "A", None), ("C", "A", None)]


def test_an_arc_with_no_ratio_does_not_pull_the_median_of_the_arcs_that_have_one():
    # one study quantified the pair at +1.5, another found the target obligate on the source. The cell
    # keeps the measured value: an extreme that is a convention must not outvote a measurement
    # (register item 14: such arcs count without entering the median)
    arcs = [_arc("a", "b", 1.5, study_id="S1"),
            dict(_arc("a", "b", 1.0, study_id="S2"), strength=None, outcome="obligate")]
    _, values = _read(matrix.matrix_csv(_net(arcs)))
    assert values[("B", "A")] == 1.5
    assert matrix.bounded_cells(_net(arcs)) == []     # and the cell is not listed as censored either


def test_a_censored_arc_that_contradicts_a_measured_arc_leaves_the_cell_at_zero():
    # an obligate arc (facilitation, so positive) against a measured -2.0: the signs disagree, so the
    # pair is not merged. The censored arc carries no number since #129 settled, and its DIRECTION still
    # counts in the disagreement, which is what keeps this cell a conflict rather than -2.0
    arcs = [_arc("a", "b", -2.0, study_id="S1"),
            dict(_arc("a", "b", 1.0, study_id="S2"), strength=None, outcome="obligate")]
    net = _net(arcs)
    _, values = _read(matrix.matrix_csv(net))
    assert values[("B", "A")] == 0.0                  # a conflict is 0 and named, not NA
    assert matrix.rows(net)[2] == [("B", "A")]
    assert matrix.bounded_cells(net) == []


def test_the_rates_file_says_what_each_median_rests_on():
    net = _net([_arc("a", "b", 1.5)])
    rates = {"a": {"rate": 0.42, "unit": "1/h", "n": 6, "studies": ["S1", "S2"],
                   "method": "growth_rate:easylinear:5", "lag": 1.25, "lag_method": "baranyi",
                   "capacity": 2.0e8, "capacity_unit": "Cells/mL", "capacity_n": 4}}
    table = list(csv.reader(io.StringIO(matrix.rates_csv(rates, net))))
    # capacity_curves_left_out added 2026-10-06: an empty capacity read as absence, because the curves
    # that gave none were collected and never shown where the capacity is read
    # capacity_fall_from_peak added 2026-10-07: the plateau is the peak of a curve that may have declined
    # after it, so what those curves held at their last measurement travels with the number
    # doubling_time added 2026-10-08 (#173): ln(2) / rate, in the time unit of the rate, derived from the
    # column beside it. ln(2) / 0.42 = 1.6504 h by hand
    assert table[0] == ["organism", "growth_rate", "unit", "replicates", "studies", "method", "lag",
                        "lag_method", "carrying_capacity", "capacity_unit", "capacity_curves",
                        "capacity_curves_left_out", "capacity_fall_from_peak", "capacity_medium",
                        "capacity_source", "doubling_time", "capacity_technique", "dilution"]
    # the lag names its own estimator, since it is Baranyi's whichever one produced the rate
    assert table[1] == ["A", "0.42", "1/h", "6", "S1 S2", "growth_rate:easylinear:5", "1.25", "baranyi",
                        "2e+08", "Cells/mL", "4", "", "", "", "", "1.65", "", ""]
    # a rate with none of the gLV quantities keeps its row and leaves them empty (#118)
    plain = list(csv.reader(io.StringIO(matrix.rates_csv({"a": {"rate": 0.42, "unit": "1/h"}}, net))))
    assert plain[1] == ["A", "0.42", "1/h", "", "", "", "", "", "", "", "", "", "", "", "", "1.65", "", ""]

    # and a capacity that rests on fewer curves than were read says how many gave none, so an empty or
    # thin capacity does not read as absence (found 2026-10-06)
    thin = {"a": {"rate": 0.42, "unit": "1/h", "capacity": 2.0e8, "capacity_unit": "Cells/mL",
                  "capacity_n": 1, "capacity_left_out": [("A rep 2", "had not reached stationary phase"),
                                                         ("A rep 3", "had not reached stationary phase")]}}
    # read by name rather than by position, since columns are appended over time (the fall from the peak
    # and the medium in 2026-10-07, the doubling time in 2026-10-08), and this fixture states none of them
    thin_table = list(csv.reader(io.StringIO(matrix.rates_csv(thin, net))))
    assert dict(zip(thin_table[0], thin_table[1], strict=True))["capacity_curves_left_out"] == "2"
    assert len(table) == 2                    # b has no rate, so it has no row


def test_the_package_holds_a_matrix_the_rates_and_a_readme():
    """The three files, and the README's standing content. What the numbers in them are is #119's, in
    tests/test_glv_coefficients.py: coefficients, so the package needs growth-rate arcs."""
    rate = {"rate": 0.4, "n": 3, "unit": "1/h", "method": "growth_rate:baranyi", "capacity": 1.0e9,
            "capacity_unit": "Cells/mL", "capacity_n": 3}
    net = _net([_arc("a", "b", 1.5, metric="growth_rate:baranyi", partner_abundance=2.0e8,
                     partner_abundance_unit="Cells/mL"),
                _arc("b", "a", -0.5, metric="growth_rate:baranyi", partner_abundance=1.0e8,
                     partner_abundance_unit="Cells/mL")])
    net.meta.update({"tool_version": "9.9.9", "absence": {"k": 1.0}, "source_db": "mGrowthDB (live)"})
    with zipfile.ZipFile(io.BytesIO(matrix.glv_package(net, {"a": rate}))) as archive:
        assert sorted(archive.namelist()) == ["README.txt", "growth_rates.csv",
                                              "interaction_matrix.Cells_per_mL.csv"]
        readme = archive.read("README.txt").decode()
        _, values = _read(archive.read("interaction_matrix.Cells_per_mL.csv").decode())
    # only A has a rate and a capacity, so only A is in the matrix: -0.4 / 1e9
    assert values == {("A", "A"): -4.0e-10}
    assert "A[i][j] is the effect of j on i" in readme
    assert "k = 1.0" in readme
    # an organism that cannot be fitted is named, since a simulation needs its parameters from elsewhere
    assert "B: no growth rate" in readme


def test_the_order_is_stable_so_two_runs_line_up():
    arcs = [_arc("b", "a", 1.0), _arc("c", "a", 1.0)]
    first = matrix.matrix_csv(_net(arcs))
    second = matrix.matrix_csv(_net(list(reversed(arcs))))
    assert first == second and first.splitlines()[0] == ",A,B,C"


def test_a_genus_node_takes_the_median_rate_of_its_strains():
    # a network merged to the genus level has no strain nodes, so Blautia's rate is the median of the two
    # Blautia strains that have one: 0.3 and 0.5 give 0.4
    net = _net([dict(_arc("blautia", "roseburia", 1.0), source_name="Blautia", target_name="Roseburia",
                     source_identity="genus", target_identity="genus")])
    rates = {"ncbi:1": {"name": "Blautia hydrogenotrophica DSM 10507", "rate": 0.3, "unit": "1/h", "n": 2,
                        "studies": ["S1"]},
             "ncbi:2": {"name": "Blautia wexlerae", "rate": 0.5, "unit": "1/h", "n": 1, "studies": ["S2"]}}
    aligned = matrix.for_nodes(net, rates)
    assert aligned["blautia"]["rate"] == 0.4 and aligned["blautia"]["n"] == 3
    assert aligned["blautia"]["studies"] == ["S1", "S2"]
    assert "roseburia" not in aligned            # no monoculture of any Roseburia strain, so no rate


def test_a_cell_with_no_ratio_is_named_as_such():
    """A reader has to know which cells hold no number and why. Since #129 settled (2026-10-08) such a
    cell is `NA` and `bounded_cells` names it, with the arc's measured bound where there is one; this arc
    carries none, so the listing reports None. `tests/test_measured_bound.py` checks a real bound."""
    net = _net([dict(_arc("a", "b", 1.0), strength=None, outcome="obligate")])
    assert matrix.bounded_cells(net) == [("B", "A", None)]
    assert matrix.counts(net)["arcs"] == 1            # it reaches the matrix: a cell a reader sees


def test_an_arc_from_one_organism_to_itself_is_counted_apart_from_the_cells():
    """A self pair has no cell of its own, so it is not counted as one.

    `--merge-genera` produces within-genus arcs by design (Karoline, on `derive.merge_genus`:
    "interactions within one genus stay, as an arc from the genus to itself"), and the plain matrix writes
    the DIAGONAL at that position. Counting them as cells promised 45 where the CSV held 44, and the arc
    the JSON reported printed as 0, which in that file means no interaction (#248).

    Nothing read `cells` or `within_one_organism`: reverting `counts` to `len(values)` and 0 left the
    whole suite green, so the page could promise a cell the CSV does not hold again (found reviewing
    round 10).
    """
    net = _net([_arc("a", "b", 1.0), _arc("a", "a", 0.5)])
    got = matrix.counts(net)
    # the counts are a PARTITION of the arcs the matrix saw, so a self arc is in exactly one of them: it
    # was in `arcs` and in `within_one_organism` both, and the four numbers the page prints as one
    # explanation of one gap did not close -- 149 + 19 + 7 against 175 on the live --merge-genera matrix
    # (found in review, 2026-12-22)
    assert got["arcs"] == 1                       # the one that makes a cell
    assert got["within_one_organism"] == 1        # the other is a pair with itself
    assert got["cells"] == 1                      # and so makes no cell: only A -> B does
    assert got["arcs"] + got["spent_medium"] + got["within_one_organism"] == 2

    # the CSV is the thing that must agree, so it is read rather than assumed: exactly one off-diagonal
    # position carries a number, and the self pair's position holds the diagonal
    _names, values = _read(matrix.matrix_csv(net))
    off = {pair: v for pair, v in values.items() if pair[0] != pair[1] and v not in (0, 0.0)}
    assert len(off) == got["cells"], (off, got)
    assert values[("A", "A")] == 0.0              # the diagonal, not the 0.5 arc


def test_a_rate_is_reported_under_the_name_the_network_uses():
    # a strain renamed after a reclassification (411483) carries its current name in the network; the rates
    # must not fall back to the name the study that measured them used (#24)
    net = _net([_arc("ncbi:411483", "b", 1.0, source_name="Faecalibacterium duncaniae")])
    rates = {"ncbi:411483": {"name": "Faecalibacterium prausnitzii A2-165", "rate": 0.7, "unit": "1/h",
                             "n": 3, "studies": ["S1"]}}
    assert matrix.for_nodes(net, rates)["ncbi:411483"]["name"] == "Faecalibacterium duncaniae"
    assert "Faecalibacterium duncaniae" in matrix.rates_csv(matrix.for_nodes(net, rates), net)


def test_the_network_says_which_media_its_arcs_came_from():
    """Karoline, 2026-10-04: a gLV simulation is of one environment, so the package says which media its
    numbers were measured in, and says it loudly when there is more than one."""
    one = _net([dict(_arc("a", "b", 1.5), medium="mMCB")])
    one.meta.update({"tool_version": "9.9.9", "absence": {"k": 1.0}})
    assert matrix.media(one) == ["mMCB"]

    mixed = _net([dict(_arc("a", "b", 1.5), medium="mMCB"),
                  dict(_arc("b", "a", -0.5, study_id="S2"), medium="Wilkins-Chalgren")])
    mixed.meta.update({"tool_version": "9.9.9", "absence": {"k": 1.0}})
    assert matrix.media(mixed) == ["mMCB", "Wilkins-Chalgren"]


def test_the_package_counts_the_arcs_a_glv_simulation_should_not_use():
    """Karoline, 2026-10-04: drop-out arcs may act through a third species, so a package that holds them
    says how many and which switch leaves them out."""
    net = _net([_arc("a", "b", 1.5, evidence="dropout"), _arc("b", "a", 1.0, evidence="biculture")])
    net.meta.update({"tool_version": "9.9.9", "absence": {"k": 1.0}})
    assert matrix.dropout_arcs(net) == 1
    direct = _net([_arc("a", "b", 1.5, evidence="biculture")])
    assert matrix.dropout_arcs(direct) == 0


def test_an_ill_conditioned_matrix_prints_no_equilibrium_and_says_why():
    """#142 item 9: the equilibrium was solved with no condition estimate, `steady.solve`'s only test
    being an absolute pivot below 1e-300, and printed to four significant digits with a categorical
    verdict. A near-singular block returned a number like 1e24 and had it reported as a steady state, and
    a change of 0.05 percent in one coefficient flipped the verdict. The condition number now decides
    whether the solution is printed at all, and is printed beside it when it is."""
    from grownet.steady import MAX_EQUILIBRIUM_CONDITION, condition_of
    nearly = [[-1.0e-10, -1.0e-10], [-1.0e-10, -1.0e-10 * (1 + 1e-12)]]
    assert condition_of(nearly) > MAX_EQUILIBRIUM_CONDITION
    assert condition_of([[-1.0e-10, 0.0], [0.0, -2.0e-10]]) < MAX_EQUILIBRIUM_CONDITION
    assert condition_of([[0.0, 0.0], [0.0, 0.0]]) == float("inf")


def test_the_readme_states_the_diagonal_the_derivation_actually_produced():
    """#155 item 11. The off-diagonal prose was branched by derivation and the diagonal's was not, so the
    default's README said `K_i` is "the plateau of the curves that reached stationary phase" when on that
    path `A_ii` is a parameter of the fit and `K = -r_i / A_ii` is derived from it, the opposite
    direction. The same package's `growth_rates.csv` said `capacity_source = "fitted from the monoculture
    time courses"` two files away.
    """
    from grownet import matrix

    integrated = " ".join(matrix.DIAGONAL_PROSE["integrated"])
    replicate = " ".join(matrix.DIAGONAL_PROSE["replicate"])
    assert "FITTED, not divided" in integrated
    assert "K_i = -r_i / A[i][i]" in integrated and "the plateau that fit implies" in integrated
    assert "capacity_source" in integrated          # where a reader checks it per organism
    # the comparison measures the plateau and divides, which is the other direction
    assert "the plateau of the curves that reached stationary phase" in replicate
    assert "FITTED, not divided" not in replicate
    # and each names the section that holds the diagonals its own path cannot fit
    assert "DIAGONALS THAT ARE NOT A FIT" in integrated
    assert "SELF-LIMITATION FITTED AT A CO-CULTURE PLATEAU" in replicate


def test_a_diagonal_that_is_not_a_fit_is_named_in_the_readme():
    """The integrated path's equivalent of SELF-LIMITATION FITTED AT A CO-CULTURE PLATEAU, which is
    populated from `edge.target_capacity` and so was unreachable there: an organism whose fit implies no
    plateau has a measured one put in its place, and appeared in no section at all (#155 item 11)."""
    from grownet import matrix

    got = {"matrices": [], "censored_cells": [], "left_out": [], "pairs_left_out": [],
           "across_units": [], "obligate_rows": [], "plateau_rows": [],
           "rate_methods": ["integrated:two_stage"], "lag_methods": [],
           "substituted_rows": [("Streptococcus thermophilus STpos",
                                 "-r/K at the measured plateau 0.105 g/L of 1 monoculture curve(s): "
                                 "the fit implies none")]}
    net = _net([_arc("a", "b", 1.5)])
    net.meta["settings"] = {"derivation": "integrated"}
    text = matrix.readme_from(got, net, {})
    heading = "\nDIAGONALS THAT ARE NOT A FIT\n"      # the section, not the prose that points at it
    assert heading in text
    assert "Streptococcus thermophilus STpos" in text and "the fit implies none" in text
    assert "its A[i][i] came out at or above zero" in text
    # and the section is absent when every diagonal is a fit, though the prose still names it
    plain = matrix.readme_from({**got, "substituted_rows": []}, net, {})
    assert heading not in plain and "DIAGONALS THAT ARE NOT A FIT below names" in plain


def test_a_genus_row_counts_replicates_and_keeps_where_its_capacity_came_from():
    """Round 3 of the review, on a live gLV package with --merge-genera: Agrobacterium has one strain, whose
    row says 3 replicates, 3 capacity curves and a capacity fitted from the monoculture time courses, and
    its genus row said 1, 1 and nothing. A genus of one strain is that strain; a genus of several sums the
    replicates and the curves its capacity rests on, and says where the capacity came from, or that the
    strains disagree."""
    net = _net([dict(_arc("agro", "blautia", 1.0), source_name="Agrobacterium", target_name="Blautia",
                     source_identity="genus", target_identity="genus")])
    fitted = "fitted from the monoculture time courses"
    agro = {"name": "Agrobacterium tumefaciens C58", "rate": 0.6, "unit": "1/h", "n": 1, "replicates": 3,
            "studies": ["S1"], "capacity": 2e8, "capacity_unit": "Cells/mL", "capacity_n": 1,
            "capacity_curves": 3, "capacity_source": fitted, "capacity_medium": "WC",
            "per_study": {"S1": 0.6}, "capacity_left_out": [["S1 rep 4", "no plateau"]]}
    b1 = {"name": "Blautia hydrogenotrophica", "rate": 0.3, "unit": "1/h", "n": 1, "replicates": 3,
          "studies": ["S1"], "capacity": 1e8, "capacity_unit": "Cells/mL", "capacity_n": 1,
          "capacity_curves": 3, "capacity_source": fitted, "capacity_medium": "WC"}
    b2 = {**b1, "name": "Blautia wexlerae", "replicates": 2, "capacity": 3e8, "capacity_curves": 2}
    aligned = matrix.for_nodes(net, {"ncbi:1": agro, "ncbi:2": b1, "ncbi:3": b2})

    one = aligned["agro"]
    assert {k: one[k] for k in ("replicates", "capacity_curves", "capacity_source", "capacity_medium")} == \
        {"replicates": 3, "capacity_curves": 3, "capacity_source": fitted, "capacity_medium": "WC"}
    assert one["name"] == "Agrobacterium" and one["merged_from"] == ["Agrobacterium tumefaciens C58"]
    # whole: what a merge of several empties is the strain's here
    assert one["per_study"] == {"S1": 0.6} and one["capacity_left_out"] == [["S1 rep 4", "no plateau"]]

    two = aligned["blautia"]
    assert two["capacity"] == 2e8                                   # median of 1e8 and 3e8
    assert two["replicates"] == 5 and two["capacity_curves"] == 5   # 3 + 2, not the 2 fitted rows
    assert two["capacity_source"] == fitted and two["capacity_medium"] == "WC"

    # strains that disagree say so, rather than one of them speaking for the genus
    b3 = {**b2, "capacity_source": "-r/K at the measured plateau", "capacity_medium": "mMCB"}
    mixed = matrix.for_nodes(net, {"ncbi:2": b1, "ncbi:3": b3})["blautia"]
    assert mixed["capacity_source"] == f"mixed: -r/K at the measured plateau; {fitted}"
    assert mixed["capacity_medium"] == "mixed: WC; mMCB"
    # and a strain with no plateau neither counts curves nor speaks for the capacity it is not in
    b4 = {**b2, "capacity": None, "capacity_curves": None, "capacity_source": "none: no plateau"}
    partial = matrix.for_nodes(net, {"ncbi:2": b1, "ncbi:3": b4})["blautia"]
    assert partial["capacity"] == 1e8 and partial["capacity_curves"] == 3
    assert partial["capacity_source"] == fitted and partial["replicates"] == 5
    # with no capacity at all there are no curves to count, and every strain's reason is kept
    b5 = {**b1, "capacity": None, "capacity_curves": 0, "capacity_source": "none: the fit implies none"}
    none = matrix.for_nodes(net, {"ncbi:2": b5, "ncbi:3": b4})["blautia"]
    assert none["capacity"] is None and none["capacity_curves"] is None
    assert none["capacity_source"] == "mixed: none: no plateau; none: the fit implies none"


def test_a_renamed_strain_s_rate_joins_its_genus_by_its_current_name():
    """Round 4 of the review (#24): the genus merge of the arcs used the current name and the rates the
    study's, so `merged_from` said F. prausnitzii beside arcs saying F. duncaniae, and a strain moved to
    another genus left that genus with no rate, hence no diagonal."""
    rate = {"name": "Faecalibacterium prausnitzii A2-165", "rate": 0.7, "unit": "1/h", "n": 3, "studies": ["S1"]}
    genus = dict(source_identity="genus", target_identity="genus")
    same = _net([dict(_arc("faecalibacterium", "blautia", 1.0), source_name="Faecalibacterium",
                      target_name="Blautia", **genus)])
    row = matrix.for_nodes(same, {"ncbi:411483": rate}, {411483: "Faecalibacterium duncaniae A2-165"})
    assert row["faecalibacterium"]["merged_from"] == ["Faecalibacterium duncaniae A2-165"]
    assert matrix.for_nodes(same, {"ncbi:411483": rate})["faecalibacterium"]["merged_from"] == [
        "Faecalibacterium prausnitzii A2-165"], "without current names, the study's (the control)"
    moved = _net([dict(_arc("ruminococcus", "blautia", 1.0), source_name="Ruminococcus", target_name="Blautia",
                       **genus)])
    assert "ruminococcus" not in matrix.for_nodes(moved, {"ncbi:411483": rate})
    got = matrix.for_nodes(moved, {"ncbi:411483": rate}, {411483: "Ruminococcus duncaniae A2-165"})
    assert got["ruminococcus"]["rate"] == 0.7
    # a rate keyed otherwise is not renamed, as a name-keyed node is not, even when its key is the id's digits
    kept = matrix.for_nodes(same, {"411483": rate}, {411483: "Faecalibacterium duncaniae A2-165"})
    assert kept["faecalibacterium"]["merged_from"] == ["Faecalibacterium prausnitzii A2-165"]


def test_a_genus_row_of_several_strains_says_what_a_strain_row_says_beside_its_numbers():
    """Round 4 of the review. A genus of several strains dropped `n_label`, so the report called the summed
    fitted rows "monoculture replicate(s)" and the capacity rows "curve(s)" where growth_rates.csv said 5;
    and it dropped the lag's method, the plateau's fall and its media, which a genus of one strain kept."""
    from grownet.model import InteractionNetwork
    from grownet.report import report_text
    net = _net([dict(_arc("blautia", "roseburia", 1.0), source_name="Blautia", target_name="Roseburia",
                     source_identity="genus", target_identity="genus")])
    strain = {"rate": 0.3, "unit": "1/h", "n": 1, "n_label": "fitted row(s)", "studies": ["S1"],
              "lag": 0.5, "lag_method": "baranyi", "capacity": 1e8, "capacity_unit": "Cells/mL", "capacity_n": 1,
              "capacity_curves": 3, "replicates": 3, "capacity_fall": 2.0, "capacity_media": ["WC"],
              "capacity_medium": "WC", "capacity_source": "fitted from the monoculture time courses"}
    rates = {"ncbi:1": {**strain, "name": "Blautia hydrogenotrophica"},
             "ncbi:2": {**strain, "name": "Blautia wexlerae", "capacity_curves": 2, "replicates": 2,
                        "capacity_fall": 4.0}}
    row = matrix.for_nodes(net, rates)["blautia"]
    assert row["n_label"] == "fitted row(s)" and row["lag_method"] == "baranyi"
    assert row["capacity_fall"] == 3.0 and row["capacity_media"] == ["WC"]       # median of 2 and 4
    csv_row = dict(zip(*[line.split(",") for line in matrix.rates_csv({"blautia": row}).splitlines()[:2]],
                       strict=True))
    assert csv_row["lag_method"] == "baranyi" and csv_row["capacity_fall_from_peak"] == "3"
    shown = InteractionNetwork()
    shown.meta["growth_rates"] = {"rule": "r", "organisms": {"blautia": row}}
    text = report_text({"network": shown, "resolved": [], "unresolved": [], "studies": [], "errors": [],
                        "skipped": [], "entries": []})
    # the rate is the median of the strains' own rates, resting on their two fitted rows (round 5: "median
    # of 2 fitted row(s)" named a median that was not taken)
    assert ("median of the 2 strains' rates (Blautia hydrogenotrophica, Blautia wexlerae), resting on 2 "
            "fitted row(s)") in text and "monoculture replicate(s)" not in text, text
    assert ("the median of the 2 strains' capacities (Blautia hydrogenotrophica, Blautia wexlerae), resting on "
            "2 row(s)") in text, text
    assert "a genus of several strains: the median of its strains' rates" in matrix.rate_meta(
        net, {"blautia": row}, "integrated:two_stage")["rule"]
    # a genus of ONE strain carries merged_from too, and is that strain's rate (round 6: `> 1` was unpinned)
    one = matrix.for_nodes(net, {"ncbi:1": rates["ncbi:1"]})
    assert one["blautia"]["merged_from"] == ["Blautia hydrogenotrophica"]
    assert "a genus" not in matrix.rate_meta(net, one, "integrated:two_stage")["rule"]
    # and the package README states the same rule, which kept the old words (round 6)
    pnet = _net([dict(_arc("blautia", "roseburia", 1.0), source_name="Blautia", target_name="Roseburia",
                      source_identity="genus", target_identity="genus", metric="growth_rate:easylinear:5")])
    got = matrix.coefficients(pnet, {"blautia": row})
    assert "a genus of several strains: the median of its strains' rates" in matrix.readme_from(
        got, pnet, {"blautia": row})
    assert "a genus of several" not in matrix.readme_from(matrix.coefficients(pnet, one), pnet, one)
    # a strain with no capacity neither makes the medium "mixed" nor adds a fall, a medium or a lag method
    bare = {**strain, "name": "Blautia obeum", "capacity": None, "capacity_medium": "", "capacity_media": ["mGAM"],
            "capacity_fall": 9.0, "capacity_curves": None,       # whatever it carries, it is not behind the capacity
            "lag": None, "lag_method": "", "capacity_other_media": ["YCFA"]}
    partial = matrix.for_nodes(net, {"ncbi:1": rates["ncbi:1"], "ncbi:3": bare})["blautia"]
    assert partial["capacity_medium"] == "WC" and partial["capacity_fall"] == 2.0
    # one strain's plateau is that strain's, not "the median of the strains' capacities" (round 6)
    assert partial["capacity_from"] == ["Blautia hydrogenotrophica"]
    shown.meta["growth_rates"]["organisms"] = {"blautia": partial}
    alone = report_text({"network": shown, "resolved": [], "unresolved": [], "studies": [], "errors": [],
                         "skipped": [], "entries": []})
    assert "Blautia hydrogenotrophica's alone, from 1 row(s)" in alone and "capacities" not in alone, alone
    assert partial["capacity_media"] == ["WC"] and partial["capacity_other_media"] == []
    assert partial["lag_method"] == "baranyi"
    # a median of three is the middle one, not the mean (5 here)
    third = {**strain, "name": "Blautia luti", "capacity_fall": 9.0}
    assert matrix.for_nodes(net, {**rates, "ncbi:4": third})["blautia"]["capacity_fall"] == 4.0
    # no strain with a lag: no method, rather than "mixed: " (every row in gLV mode)
    nolag = {k: {**v, "lag": None, "lag_method": ""} for k, v in rates.items()}
    assert matrix.for_nodes(net, nolag)["blautia"]["lag_method"] == ""
    # plateaus in two units give no capacity, and then no fall and no media either
    other_unit = {**rates["ncbi:2"], "capacity_unit": "OD", "capacity_media": ["mGAM"]}
    split = matrix.for_nodes(net, {"ncbi:1": rates["ncbi:1"], "ncbi:2": other_unit})["blautia"]
    assert split["capacity"] is None and split["capacity_fall"] is None
    assert split["capacity_media"] == [] and split["capacity_other_media"] == []
    # strains whose plateau is in each other's medium leave no OTHER medium: both are the capacity's
    swapped = {"ncbi:1": {**rates["ncbi:1"], "capacity_other_media": ["mGAM"]},
               "ncbi:2": {**rates["ncbi:2"], "capacity_media": ["mGAM"], "capacity_other_media": ["WC"]}}
    both = matrix.for_nodes(net, swapped)["blautia"]
    assert both["capacity_media"] == ["WC", "mGAM"] and both["capacity_other_media"] == []
    # strains that plateaued in different media are not an alias merge (round 6: each medium printed as a
    # spelling "read as one medium by the alias table")
    spelled = {k: {**v, "capacity_medium_spellings": v["capacity_media"]} for k, v in swapped.items()}
    spelled["ncbi:2"]["capacity_medium"] = "mGAM"
    shown.meta["growth_rates"]["organisms"] = {"blautia": matrix.for_nodes(net, spelled)["blautia"]}
    mixed = report_text({"network": shown, "resolved": [], "unresolved": [], "studies": [], "errors": [],
                         "skipped": [], "entries": []})
    assert "capacity measured in mixed: WC; mGAM" in mixed and "alias table" not in mixed, mixed
    # the other media a plateau is in travel, as on a strain row, and reach the report
    elsewhere = {k: {**v, "capacity_other_media": ["mGAM"], "capacity_medium_spellings": ["WC", "Wilkins-Chalgren"]}
                 for k, v in rates.items()}
    row = matrix.for_nodes(net, elsewhere)["blautia"]
    assert row["capacity_other_media"] == ["mGAM"]
    # and so do the spellings the alias table read as one medium, which METHOD_NOTES says is never silent
    assert row["capacity_medium_spellings"] == ["WC", "Wilkins-Chalgren"]
    shown.meta["growth_rates"]["organisms"] = {"blautia": row}
    text = report_text({"network": shown, "resolved": [], "unresolved": [], "studies": [], "errors": [],
                        "skipped": [], "entries": []})
    assert "a plateau in mGAM is not pooled into the capacity above" in text, text
    assert "Wilkins-Chalgren" in text and "read as one medium by the alias table" in text, text


def test_a_genus_of_measured_strains_counts_their_replicates_in_the_payload_as_the_csv_does():
    """Round 5 of the review: a measured strain row counts its replicates in `n` and has no `replicates`,
    so a genus row of two had `replicates` None, and the payload sent null where the zip's csv said 7."""
    net = _net([dict(_arc("blautia", "roseburia", 1.0), source_name="Blautia", target_name="Roseburia",
                     source_identity="genus", target_identity="genus", metric="growth_rate:easylinear:5")])
    strain = {"rate": 0.3, "unit": "1/h", "studies": ["S1"], "capacity": 1e8, "capacity_unit": "Cells/mL",
              "capacity_n": 3}
    row = matrix.for_nodes(net, {"ncbi:1": {**strain, "name": "Blautia hydrogenotrophica", "n": 3},
                                 "ncbi:2": {**strain, "name": "Blautia wexlerae", "n": 4}})["blautia"]
    assert row["replicates"] == 7
    detail = [d for d in matrix.glv_payload(net, {"blautia": row})["growth_rate_detail"]
              if d["organism"] == "Blautia"]
    assert [d["replicates"] for d in detail] == [7]
    # and a row whose `replicates` is present but empty falls back to `n`, as the csv does
    detail = matrix.glv_payload(net, {"blautia": {**row, "replicates": None}})["growth_rate_detail"]
    assert [d["replicates"] for d in detail if d["organism"] == "Blautia"] == [row["n"]]


# ---- a genus row, round 6 of the review: the guards and counts the tests above left open -------------

_GENUS_NET = _net([dict(_arc("blautia", "roseburia", 1.0), source_name="Blautia", target_name="Roseburia",
                         source_identity="genus", target_identity="genus", metric="growth_rate:easylinear:5")])
_STRAIN = {"rate": 0.3, "unit": "1/h", "n": 1, "n_label": "fitted row(s)", "studies": ["S1"], "capacity": 1e8,
           "capacity_unit": "Cells/mL", "capacity_n": 1, "replicates": 3, "capacity_media": ["WC"],
           "capacity_medium": "WC", "capacity_medium_spellings": ["WC", "Wilkins-Chalgren"],
           "capacity_other_media": ["YCFA"], "capacity_source": "fitted from the monoculture time courses"}


def _genus_report(row):
    from grownet.model import InteractionNetwork
    from grownet.report import report_text
    shown = InteractionNetwork()
    shown.meta["growth_rates"] = {"rule": "r", "organisms": {"blautia": row}}
    return report_text({"network": shown, "resolved": [], "unresolved": [], "studies": [], "errors": [],
                        "skipped": [], "entries": []})


def test_a_genus_whose_plateaus_are_in_two_units_has_no_capacity_and_names_no_medium_for_it():
    """Plateaus in Cells/mL and in OD are not converted, so the genus has no capacity, and the medium, the
    other media and the alias spellings of one were still said beside it (report and payload)."""
    row = matrix.for_nodes(_GENUS_NET, {"ncbi:1": {**_STRAIN, "name": "Blautia a"},
                                        "ncbi:2": {**_STRAIN, "name": "Blautia b", "capacity_unit": "OD"}})["blautia"]
    assert row["capacity"] is None and row["capacity_medium"] == ""
    assert row["capacity_other_media"] == [] and row["capacity_medium_spellings"] == []
    text = _genus_report(row)
    assert "capacity measured in" not in text and "not pooled" not in text and "alias" not in text, text
    units = "(Cells/mL by an unrecorded technique, OD by an unrecorded technique)"
    assert "no capacity: its strains' plateaus are in different units or techniques " + units in text, text


def test_a_genus_of_one_strain_reads_as_that_strain():
    row = matrix.for_nodes(_GENUS_NET, {"ncbi:1": {**_STRAIN, "name": "Blautia a"}})["blautia"]
    text = _genus_report(row)
    assert "strains' rates" not in text and "strains' capacities" not in text, text
    assert "a genus" not in matrix.rate_meta(_GENUS_NET, {"blautia": row}, "easylinear")["rule"]


def test_the_rule_names_a_genus_of_several_beside_one_of_one():
    rates = {"ncbi:1": {**_STRAIN, "name": "Blautia a"}, "ncbi:2": {**_STRAIN, "name": "Blautia b"},
             "ncbi:3": {**_STRAIN, "name": "Roseburia c"}}
    assert "a genus of several" in matrix.rate_meta(_GENUS_NET, matrix.for_nodes(_GENUS_NET, rates),
                                                     "easylinear")["rule"]


def test_a_strain_whose_replicates_are_empty_counts_its_rows():
    """integrated.py writes rows whose `replicates` is present and None; the sum falls back to `n` there."""
    rates = {"ncbi:1": {**_STRAIN, "name": "Blautia a", "n": 2, "replicates": None},
             "ncbi:2": {**_STRAIN, "name": "Blautia b", "n": 3, "replicates": 4}}
    assert matrix.for_nodes(_GENUS_NET, rates)["blautia"]["replicates"] == 6


def test_a_genus_whose_plateaus_are_in_two_units_leaves_every_plateau_out_and_says_why():
    """Round 7 of the review: such a genus has no capacity, while growth_rates.csv said 1 curve was left out
    of 10 that plateaued, and the report kept a strain's "capacity is taken from WC" beside no capacity.
    Strain a: 4 curves in WC and 3 in mGAM (named as left out by its own merge), Cells/mL; strain b: 3 in OD."""
    taken = ("r", "its plateau is in mGAM, and this organism's capacity is taken from WC, where more curves "
                  "reached a plateau")
    # capacity_n counts what each plateau rests on (rows here, as `n_label` says); capacity_curves is the
    # monoculture replicates in gLV mode and is not what the left-out entries count (round 8 of the review)
    rates = {"ncbi:1": {**_STRAIN, "name": "Blautia a", "capacity_n": 4, "capacity_curves": 9,
                        "capacity_left_out": [taken] * 3},
             "ncbi:2": {**_STRAIN, "name": "Blautia b", "capacity_unit": "OD", "capacity_n": 3, "capacity_curves": 9,
                        "capacity_left_out": [("q", "the curve never reached a plateau")]}}
    row = matrix.for_nodes(_GENUS_NET, rates)["blautia"]
    assert row["capacity"] is None and len(row["capacity_left_out"]) == 1 + 4 + 3 + 3
    assert not any("taken from" in why for _, why in row["capacity_left_out"])
    # a strain's plateaus in another medium keep their own names; their unit is their medium's (round 9)
    assert [what for what, _ in row["capacity_left_out"]].count("r") == 3
    units = "(Cells/mL by an unrecorded technique, OD by an unrecorded technique)"
    assert sum("plateaued in different units or techniques " + units in why
               for _, why in row["capacity_left_out"]) == 10
    table = matrix.rates_csv({"blautia": row}).splitlines()
    assert dict(zip(table[0].split(","), table[1].split(","), strict=True))["capacity_curves_left_out"] == "11"
    text = _genus_report(row)
    assert "11 row(s) gave no capacity" in text and "taken from" not in text, text


def test_the_integrated_package_readme_states_the_genus_rule_too():
    """Round 7 of the review: the clause was tested on the replicate README only, and the integrated one,
    which gLV mode writes, has its own wording."""
    net = _net([dict(_arc("blautia", "roseburia", 1.0), source_name="Blautia", target_name="Roseburia",
                     source_identity="genus", target_identity="genus", metric="integrated:two_stage",
                     coefficient=-1e-10)])
    net.meta["settings"] = {"derivation": "integrated"}
    rates = matrix.for_nodes(net, {"ncbi:1": {**_STRAIN, "name": "Blautia a", "method": "integrated:two_stage"},
                                   "ncbi:2": {**_STRAIN, "name": "Blautia b", "method": "integrated:two_stage"}})
    readme = matrix.readme_from(matrix.coefficients(net, rates), net, rates)
    assert "the median over the fitted rows" in readme, "the integrated wording"
    assert "a genus of several strains: the median of its strains' rates" in readme


def test_the_genus_guards_the_seventh_review_round_left_open():
    """Round 7 of the review, mutants that survived: the count of strains behind a capacity, a genus with
    no capacity listing strains behind one, the units sentence on a row that has a capacity, a unitless
    capacity counted into capacity_n; and the reason the README and the payload give for no capacity."""
    rates = {"ncbi:1": {**_STRAIN, "name": "Blautia a"}, "ncbi:2": {**_STRAIN, "name": "Blautia b"},
             "ncbi:3": {**_STRAIN, "name": "Blautia c", "capacity": None, "capacity_n": 0}}
    three = matrix.for_nodes(_GENUS_NET, rates)["blautia"]
    assert "the median of the 2 strains' capacities (Blautia a, Blautia b)" in _genus_report(three)
    split = matrix.for_nodes(_GENUS_NET, {"ncbi:1": {**_STRAIN, "name": "Blautia a"},
                                          "ncbi:2": {**_STRAIN, "name": "Blautia b", "capacity_unit": "OD"}})
    assert split["blautia"]["capacity_from"] == []
    # integrated.py writes a strain row with a capacity and plateaus in other units beside it
    has_one = {**_STRAIN, "name": "Blautia a", "other_capacity_units": ["S1 (OD)", "S2 (CFU/mL)"]}
    assert "no capacity" not in _genus_report(has_one)
    unitless = {"ncbi:1": {**_STRAIN, "name": "Blautia a", "capacity_n": 2},
                "ncbi:2": {**_STRAIN, "name": "Blautia b", "capacity_unit": "", "capacity_n": 3}}
    assert matrix.for_nodes(_GENUS_NET, unitless)["blautia"]["capacity_n"] == 2
    # the README and the payload give the true reason: the plateaus were reached, in two units
    got = matrix.coefficients(_GENUS_NET, split)
    reasons = dict(got["left_out"])
    units = "(Cells/mL by an unrecorded technique, OD by an unrecorded technique)"
    assert "its strains' plateaus are in different units or techniques " + units + ", which are not compared" in \
        reasons["Blautia"], reasons
    assert "reached stationary phase" not in reasons["Blautia"]
    # and the rule says what the capacity is, as the rate's
    assert "its capacity the median of the capacities of those of its strains that have one, in one unit" in \
        matrix.rate_meta(_GENUS_NET, matrix.for_nodes(_GENUS_NET, rates), "easylinear")["rule"]


def test_a_split_unit_genus_of_replicate_rows_counts_its_curves():
    """Round 8 of the review: the default derivation's strain rows carry no capacity_curves, and the count
    must come from capacity_n there too; each plateau is named with its unit."""
    strain = {k: v for k, v in _STRAIN.items() if k not in ("n_label", "capacity_curves", "replicates")}
    rates = {"ncbi:1": {**strain, "name": "Blautia a", "capacity_n": 3},
             "ncbi:2": {**strain, "name": "Blautia b", "capacity_unit": "OD", "capacity_n": 2}}
    row = matrix.for_nodes(_GENUS_NET, rates)["blautia"]
    names = [what for what, _ in row["capacity_left_out"]]
    assert names == ["Blautia a: plateau 1 of 3 (Cells/mL)", "Blautia a: plateau 2 of 3 (Cells/mL)",
                     "Blautia a: plateau 3 of 3 (Cells/mL)", "Blautia b: plateau 1 of 2 (OD)",
                     "Blautia b: plateau 2 of 2 (OD)"], names
    assert "5 curve(s) gave no capacity" in _genus_report(row)


def test_a_genus_whose_strains_rates_are_in_different_time_units_has_no_rate():
    """Round 10 of the review: the median was taken across 1/h and 1/d with the unit "", the matrix read it
    in its own unit, and the report printed a doubling time in hours. Which unit wins is not decided, so the
    genus has none, and is listed without a rate. A strain's own rates in another unit are carried up."""
    rates = {"ncbi:1": {**_STRAIN, "name": "Blautia a", "unit": "1/h", "other_units": ["S2 (1/d)"]},
             "ncbi:2": {**_STRAIN, "name": "Blautia b", "rate": 7.2, "unit": "1/d", "other_units": ["S3 (1/min)"]}}
    got = matrix.for_nodes(_GENUS_NET, rates)
    assert "blautia" not in got
    meta = matrix.rate_meta(_GENUS_NET, got, "m")
    assert "Blautia" in meta["without_a_rate"]
    # and says why, in the meta, the report and the README (round 11 of the review)
    why = ("its strains' growth rates are in different time units (Blautia a 1/h; Blautia b 1/d), which are not "
           "converted")
    assert meta["why_without_a_rate"] == {"Blautia": why}
    from grownet.model import InteractionNetwork
    from grownet.report import report_text
    shown = InteractionNetwork()
    shown.meta["growth_rates"] = meta
    assert f"      Blautia: {why}" in report_text({"network": shown, "resolved": [], "unresolved": [], "studies": [],
                                                    "errors": [], "skipped": [], "entries": []})
    assert dict(matrix.coefficients(_GENUS_NET, got)["left_out"])["Blautia"].startswith(why)
    same = {"ncbi:1": rates["ncbi:1"], "ncbi:2": {**rates["ncbi:2"], "rate": 0.3, "unit": "1/h"}}
    row = matrix.for_nodes(_GENUS_NET, same)["blautia"]
    assert row["unit"] == "1/h" and row["other_units"] == ["Blautia a: S2 (1/d)", "Blautia b: S3 (1/min)"]
    assert "rates in another time unit left out: Blautia a: S2 (1/d)" in _genus_report(row)


def test_an_organism_that_grows_only_with_a_partner_says_why_it_has_no_rate_too():
    """Round 15 of the review: Agrobacterium in SMGDB00000014 grows only with a partner and had its rates
    refused for their starting spread; the package said only the first, and R reads only the package."""
    net = _net([dict(_arc("p", "o", 1.0), outcome="obligate", strength=None, weight=None, source_name="P",
                     target_name="O", metric="growth_rate:easylinear:5", metric_with=0.4, metric_without=0.0)])
    rates = matrix.NodeRates({"p": {**_STRAIN, "name": "P"}})
    rates.no_rate["O"] = "its monocultures' growth rates were left out: S14: they started 24 times apart (#81)"
    reasons = dict(matrix.coefficients(net, rates)["left_out"])
    assert "O" in reasons, reasons
    assert reasons["O"].endswith("; it has no growth rate: " + rates.no_rate["O"]), reasons["O"]
    # with no reason known, nothing is added (round 16: "it has no growth rate: None" reached R)
    bare = dict(matrix.coefficients(net, matrix.NodeRates({"p": {**_STRAIN, "name": "P"}}))["left_out"])
    assert bare["O"].endswith("so its self-limitation cannot be fitted"), bare["O"]


def test_a_merged_arc_on_a_genus_without_a_rate_says_so_and_is_in_no_matrix():
    """Round 16 of the review: the genus package said "the rates behind this arc were not recorded" of a
    merged arc whose members recorded theirs (it is converted with the affected genus's own rate, which it
    lacked), and listed the pair as an effect "left at 0" though that genus is in no matrix."""
    net = _net([dict(_arc("p", "o", -0.3266), source_name="Comamonas", target_name="Agrobacterium",
                     merged_arcs=2, partner_abundance=2.78e8, partner_abundance_unit="Cells/mL",
                     metric="growth_rate:easylinear:5")])
    got = matrix.coefficients(net, {"p": {**_STRAIN, "name": "Comamonas"}})
    assert not [row for row in got["pairs_left_out"] if row[0] == "Agrobacterium"], got["pairs_left_out"]
    ((affected, actor, why),) = [row for row in got["across_units"] if row[0] == "Agrobacterium"]
    assert why.startswith("a merged arc is converted with Agrobacterium's own growth rate, which it has none of")
    assert why.endswith("; Agrobacterium is in no matrix"), why


def test_the_package_routes_each_left_out_effect_where_it_is():
    """Round 17 of the review. (1) A pair whose arcs split across units still has a cell from the rest; the
    split-off arcs were listed under "left at 0 ... cannot be fitted" beside that value. (2) A merged arc with
    no median ratio said the rates behind it were not recorded. (3) Two organisms in no matrix read "is"."""
    split = _net([dict(_arc("b", "a", 1.0, study_id=s), partner_abundance=2e8, partner_abundance_unit=u,
                       metric="growth_rate:easylinear:5", metric_with=0.4, metric_without=0.2)
                  for s, u in (("S1", "Cells/mL"), ("S2", "Cells/mL"), ("S3", "CFUs/mL"))])
    rates = {nid: {**_STRAIN, "name": nid.upper()} for nid in ("a", "b")}
    got = matrix.coefficients(split, rates)
    assert not got["pairs_left_out"], got["pairs_left_out"]
    ((affected, actor, why),) = got["arcs_left_out"]
    assert (affected, actor) == ("A", "B") and "1 arc(s) of this pair measure the actor in CFUs/mL" in why
    assert "cannot be fitted" not in why
    # and the payload carries it for R, which prints it (round 18: no test read the payload's list)
    assert matrix.glv_payload(split, rates)["caveats"]["arcs_left_out"] == [["A", "B", why]]
    readme = matrix.readme_from(got, split, rates)
    assert "These pairs have arcs left out of their cell" in readme and "These effects are left at 0" not in readme
    merged = _net([dict(_arc("b", "a", 1.0), strength=None, weight=None, outcome="obligate", merged_arcs=3,
                        partner_abundance=2e8, metric="growth_rate:easylinear:5")])
    reasons = {(a, b): w for a, b, w in matrix.coefficients(merged, rates)["pairs_left_out"]}
    assert reasons[("A", "B")].startswith("a merged arc whose members do not all have a ratio"), reasons
    both = _net([dict(_arc("b", "a", -0.3), merged_arcs=2, partner_abundance=2e8,
                      metric="growth_rate:easylinear:5")])
    ((_, _, why),) = matrix.coefficients(both, {})["across_units"]
    assert why.endswith("; A and B are in no matrix"), why


def test_a_merged_obligate_arc_still_counts_in_the_sign_check():
    """Round 17 of the review (High, a regression from main): two obligate arcs with different bounds
    merged into an arc with no bound but the same rule, read as "the rule bounds nothing", and dropped out
    of the package without a word; beside an inhibition the cell then held the inhibition's number, where
    main named the pair's sign conflict. Alone, the obligate pair wrote a 0 named nowhere."""
    from grownet.derive import _merged
    member = {"source": "a", "target": "c", "source_name": "A", "target_name": "C", "effect": "facilitation",
              "strength": None, "outcome": "obligate", "status": "present", "study_id": "S1",
              "bound_rule": "no growth: at most 1.5 times its start", "metric": "growth_rate:easylinear:5",
              "metric_with": 0.4, "metric_without": 0.0, "partner_abundance": 2e8,
              "partner_abundance_unit": "Cells/mL"}
    merged = _merged([{**member, "strength_bound": 5.14}, {**member, "study_id": "S2", "strength_bound": 4.42,
                                                           "metric_with": 0.5}])
    assert merged["strength_bound"] is None and merged["bound_rule"] == "", "no rule without its bound"
    inhibition = {**member, "effect": "inhibition", "strength": -0.3558, "outcome": "quantified",
                  "bound_rule": "", "study_id": "S3", "metric_with": 0.3, "metric_without": 0.4}
    rates = {nid: {**_STRAIN, "name": nid.upper()} for nid in ("a", "c")}
    both = matrix.coefficients(_net([merged, inhibition]), rates)
    assert ("C", "A") in [(a, b) for block in both["matrices"] for a, b in block["conflicts"]], both["matrices"]
    alone = matrix.coefficients(_net([merged]), rates)
    named = {(a, b): why for a, b, why in alone["pairs_left_out"]}
    assert named[("C", "A")].startswith("a merged arc whose members do not all have a ratio"), named
    # members that all bound nothing stay that way
    nothing = _merged([{**member, "strength_bound": None}, {**member, "study_id": "S2", "strength_bound": None}])
    assert nothing["bound_rule"] == member["bound_rule"]
    # members whose bounds agree keep the bound and its rule; one bounded member beside one that bounds
    # nothing keeps neither, as no single bound is the merged arc's (round 18: both survived as mutants)
    agree = _merged([{**member, "strength_bound": 5.14}, {**member, "study_id": "S2", "strength_bound": 5.14}])
    assert (agree["strength_bound"], agree["bound_rule"]) == (5.14, member["bound_rule"])
    mixed = _merged([{**member, "strength_bound": 5.14}, {**member, "study_id": "S2", "strength_bound": None}])
    assert (mixed["strength_bound"], mixed["bound_rule"]) == (None, "")


def test_an_unfitted_effect_is_routed_by_where_its_organisms_are():
    """Round 17 of the review: an unfitted pair whose organisms sit in different unit matrices was listed
    as left at 0 though no cell exists; the actor, not only the affected, can be the one in no matrix; and a
    plain arc with no recorded rates is not called a merged one."""
    c_ml = dict(_STRAIN, capacity_unit="Cells/mL")
    od = dict(_STRAIN, capacity_unit="OD")
    rates = {"a": {**c_ml, "name": "A"}, "b": {**od, "name": "B"}, "c": {**c_ml, "name": "C"}}
    net = _net([dict(_arc("b", "a", 0.5), partner_abundance=None, metric="growth_rate:easylinear:5"),
                dict(_arc("c", "a", 0.5), partner_abundance=2e8, metric="growth_rate:easylinear:5")])
    got = matrix.coefficients(net, rates)
    across = {(a, b): why for a, b, why in got["across_units"]}
    assert across[("A", "B")].endswith("B is counted in OD and A in Cells/mL, so this effect is in neither matrix")
    plain = {(a, b): why for a, b, why in got["pairs_left_out"]}
    assert ("A", "B") not in plain
    # and the package then says an effect between organisms counted differently was measured (round 17)
    assert "1 effect(s) between organisms counted differently were measured" in \
        matrix.glv_payload(net, rates)["caveats"]["units"]
    # the actor in no matrix: D acts on A, and A is in one
    actor_out = _net([dict(_arc("d", "a", 0.5), partner_abundance=None, metric="growth_rate:easylinear:5")])
    ((affected, actor, why),) = matrix.coefficients(actor_out, {"a": {**c_ml, "name": "A"}})["across_units"]
    assert (affected, actor) == ("A", "D") and why.endswith("; D is in no matrix"), why
    # a plain arc on an organism with no rate: not called a merged arc
    plain_arc = _net([dict(_arc("a", "d", 0.5), partner_abundance=2e8, metric="growth_rate:easylinear:5")])
    ((_, _, why),) = matrix.coefficients(plain_arc, {"a": {**c_ml, "name": "A"}})["across_units"]
    assert "merged arc" not in why and why.startswith("the rates behind this arc were not recorded"), why


def test_a_genus_whose_strains_plateau_in_two_units_takes_the_one_with_more_time_points():
    """Karoline, 2026-10-14 (#292): where plateaus are in several units or techniques, the one with more time
    points is used. Blautia a's plateau is in Cells/mL by fc over 20 points, Blautia b's in OD over 8: the
    genus's capacity is a's, in Cells/mL, where it used to have none; with as many points it has none."""
    a = {**_STRAIN, "name": "Blautia a", "capacity_technique": "fc", "capacity_points": 20}
    b = {**_STRAIN, "name": "Blautia b", "capacity_unit": "OD", "capacity": 0.8, "capacity_technique": "od",
         "capacity_points": 8}
    row = matrix.for_nodes(_GENUS_NET, {"ncbi:1": a, "ncbi:2": b})["blautia"]
    assert row["capacity"] == a["capacity"] and row["capacity_unit"] == "Cells/mL"
    assert row["capacity_from"] == ["Blautia a"]
    tied = matrix.for_nodes(_GENUS_NET, {"ncbi:1": a, "ncbi:2": {**b, "capacity_points": 20}})["blautia"]
    assert tied["capacity"] is None



def test_a_genus_does_not_pool_its_strains_plateaus_across_techniques():
    """#292, "Technique and unit": Blautia a's plateau is in Cells/mL by fc over 20 points (1e8), Blautia b's
    in Cells/mL by 16S over 8 (3e8). The genus's capacity is a's alone, not the median 2e8 of the two."""
    a = {**_STRAIN, "name": "Blautia a", "capacity_technique": "fc", "capacity_points": 20}
    b = {**_STRAIN, "name": "Blautia b", "capacity": 3e8, "capacity_technique": "16s", "capacity_points": 8}
    row = matrix.for_nodes(_GENUS_NET, {"ncbi:1": a, "ncbi:2": b})["blautia"]
    assert row["capacity"] == 1e8 and row["capacity_from"] == ["Blautia a"]


def test_the_rates_file_names_the_technique_of_the_plateau():
    """#292: growth_rates.csv names the technique a capacity was measured by, in its last column."""
    rates = {"a": {**_STRAIN, "name": "A", "capacity_technique": "fc"}}
    table = list(csv.reader(io.StringIO(matrix.rates_csv(rates))))
    # the technique's column, beside the dilution rate appended after it (2026-11-06), empty for a batch rate
    at = table[0].index("capacity_technique")
    assert table[1][at] == "fc" and table[0][-1] == "dilution" and table[1][-1] == ""


def test_the_payload_and_the_report_name_the_technique_of_the_plateau():
    """#292: the gLV payload carries the plateau's technique beside its unit, and the report says it."""
    from grownet.model import InteractionNetwork
    from grownet.report import report_text
    rate = {**_STRAIN, "name": "A", "capacity_technique": "fc"}
    net = _net([dict(_arc("b", "a", 0.5), partner_abundance=2e8, metric="growth_rate:easylinear:5",
                     metric_with=0.4, metric_without=0.2)])
    (detail,) = [d for d in matrix.glv_payload(net, {"a": rate, "b": {**_STRAIN, "name": "B"}})["growth_rate_detail"]
                 if d["organism"] == "A"]
    assert detail["carrying_capacity_technique"] == "fc"
    plain = InteractionNetwork()
    plain.meta["growth_rates"] = {"rule": "r", "organisms": {"a": rate}}
    text = report_text({"network": plain, "resolved": [], "unresolved": [], "studies": [], "errors": [],
                        "skipped": [], "entries": []})
    assert "capacity measured in WC by fc" in text, text


def test_the_counts_do_not_count_an_arc_the_grid_does_not_hold():
    """The page says "N arc(s) that reach it make M cell(s)" and explains the gap as arcs of one pair
    merging by their median. A spent-medium arc is in no cell at all (the source is absent from the
    vessel, and a cell multiplies the actor's abundance), and counting it among the arcs that reach the
    grid had the page explain 90 absences of the daily network as merges. Hand built: two arcs of
    different pairs, one of each kind, so the grid holds exactly one cell."""
    net = _net([
        {"source": "a", "target": "b", "source_name": "Aaa aaa", "target_name": "Bbb bbb",
         "effect": "inhibition", "strength": -1.0, "status": "present", "outcome": "quantified",
         "metric": "auc", "evidence": ["biculture"], "study_id": "S1"},
        {"source": "c", "target": "b", "source_name": "Ccc ccc", "target_name": "Bbb bbb",
         "effect": "facilitation", "strength": 2.0, "status": "present", "outcome": "quantified",
         "metric": "auc", "evidence": ["spent_medium"], "study_id": "S1"}])
    count = matrix.counts(net)
    assert count["arcs"] == 1, "only the biculture arc reaches the grid"
    assert count["spent_medium"] == 1, "and the other is counted where the page can name it"
    assert count["cells"] == len(matrix.cells(net)[0]) == 1


def test_the_readme_beside_the_grid_names_a_merged_arc_for_both_its_kinds():
    """The sentence that explains which arcs the grid leaves out calls them spent-medium arcs.

    A merged arc resting on a supernatant AND a co-culture is left out too, and the number it leaves out
    is then a median of both comparisons, which this sentence said nothing about: the README beside the
    matrix is where a reader learns why a cell is empty (found in review, 2026-12-21). No pair in
    mGrowthDB is measured both ways today, so the clause is for the day one is.
    """
    net = _net([
        {"source": "a", "target": "b", "source_name": "Aaa aaa", "target_name": "Bbb bbb",
         "effect": "inhibition", "strength": -1.0, "status": "present", "outcome": "quantified",
         "metric": "auc", "evidence": ["spent_medium"], "study_id": "S1"},
        {"source": "c", "target": "b", "source_name": "Ccc ccc", "target_name": "Bbb bbb",
         "effect": "inhibition", "strength": -2.0, "status": "present", "outcome": "quantified",
         "metric": "auc", "evidence": ["biculture", "spent_medium"], "merged_arcs": 2, "study_id": "S1"}])
    about = " ".join(matrix.matrix_about(net).split())   # the README is wrapped; read it as sentences
    assert "2 arc(s) of this network are not in this matrix" in about
    assert "1 of them rest on another comparison as well, merged with this one" in about
    assert "median of both" in about
    # and with no such arc the clause is absent, so the sentence does not promise a merge that is not there
    plain = _net([{"source": "a", "target": "b", "source_name": "Aaa aaa", "target_name": "Bbb bbb",
                   "effect": "inhibition", "strength": -1.0, "status": "present", "outcome": "quantified",
                   "metric": "auc", "evidence": ["spent_medium"], "study_id": "S1"}])
    assert "rest on another comparison" not in " ".join(matrix.matrix_about(plain).split())


def test_the_readme_names_the_pairs_whose_cells_read_zero_for_having_no_cell():
    """The sidecar enumerated four reasons a cell is 0 and none of them was this one, so a reader of the
    live All matrix was told that 26 pairs had no arc derived when every arc of theirs rests on a
    supernatant -- 10 of those arcs obligate or abolished, which is the recipient not growing in the
    supernatant at all (found in review, 2026-12-22). The pairs are listed, as NA cells and sign
    conflicts are."""
    net = _net([
        {"source": "a", "target": "b", "source_name": "Aaa aaa", "target_name": "Bbb bbb",
         "effect": "inhibition", "strength": -1.0, "status": "present", "outcome": "quantified",
         "metric": "auc", "evidence": ["spent_medium"], "study_id": "S1"},
        {"source": "b", "target": "a", "source_name": "Bbb bbb", "target_name": "Aaa aaa",
         "effect": "inhibition", "strength": None, "status": "present", "outcome": "abolished",
         "metric": "auc", "evidence": ["spent_medium"], "study_id": "S1"},
        {"source": "c", "target": "d", "source_name": "Ccc ccc", "target_name": "Ddd ddd",
         "effect": "inhibition", "strength": -2.0, "status": "present", "outcome": "quantified",
         "metric": "auc", "evidence": ["biculture"], "study_id": "S1"}])
    about = matrix.matrix_about(net)
    flat = " ".join(about.split())
    assert "every arc of the pair rests on a cell-free supernatant and has no cell here" in flat
    assert "SUPERNATANT PAIRS" in about
    assert "Bbb bbb <- Aaa aaa (1 arc(s))" in about
    assert "Aaa aaa <- Bbb bbb (1 arc(s), 1 of them obligate or abolished)" in about
    assert "Ddd ddd <- Ccc ccc" not in about, "a pair with a real cell is not in this list"
    # and the pairs are the ones the function names, whatever the record order
    assert matrix.spent_medium_pairs(net) == [
        ("Aaa aaa", "Bbb bbb", " (1 arc(s), 1 of them obligate or abolished)"),
        ("Bbb bbb", "Aaa aaa", " (1 arc(s))")]


def test_the_settings_block_says_what_the_run_applied_where_the_setting_is_a_default():
    """A setting left alone is recorded as null, and `meta.no_growth` holds what ran, so the block read
    "no_growth_alpha: null" beside the 50 obligate and 26 abolished arcs that the test at alpha 0.05
    produced. A reader checking which rule censored an arc had the file that says nothing and a report
    elsewhere that says 0.05 (found in review, 2026-12-22)."""
    net = _net([{"source": "a", "target": "b", "source_name": "Aaa aaa", "target_name": "Bbb bbb",
                 "effect": "inhibition", "strength": -1.0, "status": "present", "outcome": "quantified",
                 "metric": "auc", "evidence": ["biculture"], "study_id": "S1"}])
    net.meta.update({"settings": {"no_growth_alpha": None, "no_growth_factor": None, "metric": "auc"},
                     "no_growth": {"alpha": 0.05, "factor": 1.5, "applied": True}})
    about = matrix.matrix_about(net)
    assert "no_growth_alpha: null   <- the run applied 0.05" in about
    assert "no_growth_factor: null   <- the run applied 1.5" in about
    assert "metric: \"auc\"\n" in about, "a setting that was given carries no such note"
    # and a derivation with no such rule says nothing it cannot measure
    net.meta["no_growth"] = {"applied": False, "why": "this derivation has no no-growth rule"}
    assert "the run applied" not in matrix.matrix_about(net)


def test_the_supernatant_pairs_section_ends_where_the_next_paragraph_begins():
    """Every other section of this file ends with a blank line, and this one did not: the two paragraphs
    that follow it were printed under the heading, as part of the list of pairs, where a reader takes
    "In R: read.csv(...)" for a pair (found in review, 2026-12-22)."""
    net = _net([
        {"source": "a", "target": "b", "source_name": "Aaa aaa", "target_name": "Bbb bbb",
         "effect": "inhibition", "strength": -1.0, "status": "present", "outcome": "quantified",
         "metric": "auc", "evidence": ["spent_medium"], "study_id": "S1"}])
    lines = matrix.matrix_about(net).splitlines()
    at = next(i for i, line in enumerate(lines) if line.startswith("SUPERNATANT PAIRS"))
    listed = []
    for line in lines[at + 2:]:
        if not line.strip():
            break
        listed.append(line)
    assert listed == ["  Bbb bbb <- Aaa aaa (1 arc(s))"], listed


def test_a_pair_with_a_judged_absent_arc_of_its_own_is_not_said_to_rest_only_on_a_supernatant():
    """A pair can hold a judged-absent arc IN the vessel beside its supernatant arcs, and then "every arc
    of these pairs rests on a cell-free supernatant" is false: 1 of the 26 live pairs is that pair, whose
    drop-out arc in SMGDB00000008 was compared in the vessel and judged no interaction (found in review,
    2026-12-22). Its cell reads 0 for both reasons, so it stays in the list and the note says what else
    is there."""
    net = _net([
        {"source": "a", "target": "b", "source_name": "Aaa aaa", "target_name": "Bbb bbb",
         "effect": "inhibition", "strength": -1.0, "status": "present", "outcome": "quantified",
         "metric": "auc", "evidence": ["spent_medium"], "study_id": "S1"},
        {"source": "a", "target": "b", "source_name": "Aaa aaa", "target_name": "Bbb bbb",
         "effect": "none", "strength": 0.0, "status": "absent", "outcome": "quantified",
         "metric": "auc", "evidence": ["dropout"], "study_id": "S2"}])
    assert matrix.spent_medium_pairs(net) == [
        ("Bbb bbb", "Aaa aaa", " (1 arc(s), and 1 arc of this pair was compared in the vessel and "
                               "was judged no interaction)")]
    about = matrix.matrix_about(net)
    assert "every arc of the pair that this matrix would take rests on a cell-free" in about
    # and the heading of the section says the same, rather than claiming every arc of the pair
    assert "SUPERNATANT PAIRS: left at 0 because every arc of the pair that this matrix would take" in about


def test_a_supernatant_bound_is_not_part_of_a_cell_s_bound():
    """`bounded_cells` is the NA cells of THIS matrix, and a supernatant arc has no cell in it: a pair
    with an in-vessel censored arc and a supernatant censored arc published the median of the two as the
    cell's bound, which is a bound on no comparison anybody ran (found in review, 2026-12-22)."""
    net = _net([
        {"source": "a", "target": "b", "source_name": "Aaa aaa", "target_name": "Bbb bbb",
         "effect": "promotion", "strength": None, "strength_bound": 1.0, "status": "present",
         "outcome": "obligate", "metric": "auc", "evidence": ["biculture"], "study_id": "S1"},
        {"source": "a", "target": "b", "source_name": "Aaa aaa", "target_name": "Bbb bbb",
         "effect": "promotion", "strength": None, "strength_bound": 5.0, "status": "present",
         "outcome": "obligate", "metric": "auc", "evidence": ["spent_medium"], "study_id": "S1"}])
    assert matrix.bounded_cells(net) == [("Bbb bbb", "Aaa aaa", 1.0)]


def test_the_pairs_section_reads_the_judged_absent_arcs_wherever_the_run_keeps_them():
    """A run that leaves the absent arcs out of the file still DRAWS them in the picture, which names them
    on 15 of the 26 live pairs, while the sidecar beside it scanned only the network and so promised a
    note that the published run could never print (found in review, 2026-12-22)."""
    present = _net([
        {"source": "a", "target": "b", "source_name": "Aaa aaa", "target_name": "Bbb bbb",
         "effect": "inhibition", "strength": -1.0, "status": "present", "outcome": "quantified",
         "metric": "auc", "evidence": ["spent_medium"], "study_id": "S1"}])
    absent = _net([
        {"source": "a", "target": "b", "source_name": "Aaa aaa", "target_name": "Bbb bbb",
         "effect": "none", "strength": 0.0, "status": "absent", "outcome": "quantified",
         "metric": "auc", "evidence": ["dropout"], "study_id": "S2"}])
    assert matrix.spent_medium_pairs(present) == [("Bbb bbb", "Aaa aaa", " (1 arc(s))")]
    assert matrix.spent_medium_pairs(present, absent) == [
        ("Bbb bbb", "Aaa aaa", " (1 arc(s), and 1 arc of this pair was compared in the vessel and "
                               "was judged no interaction)")]
    assert "was compared in the vessel" in matrix.matrix_about(present, absent_net=absent)


def test_a_judged_absent_arc_of_the_pair_says_where_it_was_compared():
    """"Compared in the vessel" was false of 14 of the 15 live pairs that hold one: those arcs rest on a
    supernatant themselves, in the study where nothing was ever in a vessel, so the note said the opposite
    of the truth under a heading about an organism that was never in one (found in review, 2026-12-22)."""
    def pairs(evidence):
        present = _net([
            {"source": "a", "target": "b", "source_name": "Aaa aaa", "target_name": "Bbb bbb",
             "effect": "inhibition", "strength": -1.0, "status": "present", "outcome": "quantified",
             "metric": "auc", "evidence": ["spent_medium"], "study_id": "S1"}])
        absent = _net([
            {"source": "a", "target": "b", "source_name": "Aaa aaa", "target_name": "Bbb bbb",
             "effect": "none", "strength": 0.0, "status": "absent", "outcome": "quantified",
             "metric": "auc", "evidence": evidence, "study_id": "S2"}])
        return matrix.spent_medium_pairs(present, absent)[0][2]

    # ... each clause in the number it counts: "1 arc(s) ... rest ... and were" disagreed with itself
    # on 13 of today's 14 live notes (found in review, 2026-12-22)
    assert "1 arc of this pair rests on a supernatant too and was judged no interaction" \
        in pairs(["spent_medium"])
    assert "compared in the vessel" not in pairs(["spent_medium"])
    assert "1 arc of this pair was compared in the vessel and was judged no interaction" \
        in pairs(["dropout"])
    # and two of them read as two
    two = _net([{"source": "a", "target": "b", "source_name": "Aaa aaa", "target_name": "Bbb bbb",
                 "effect": "none", "strength": 0.0, "status": "absent", "outcome": "quantified",
                 "metric": "auc", "evidence": ["dropout"], "study_id": sid} for sid in ("S2", "S3")])
    present = _net([_arc("a", "b", 2.0, evidence=["spent_medium"], study_id="S1")])
    assert "2 arcs of this pair were compared in the vessel and were judged no interaction" \
        in matrix.spent_medium_pairs(present, two)[0][2]


def test_a_self_arc_is_counted_once_whatever_it_rests_on():
    """Two live supernatant arcs from one genus to itself under --merge-genera fell between the two
    sentences: counted among the arcs resting on a spent medium, where the sentence says the picture marks
    their pair (the picture draws the diagonal, and the pairs list skips a self pair), and left out of the
    within-one-organism count, which the picture's own diagonal hover named -- 7 against the page's 5
    (found in review, 2026-12-22)."""
    net = _net([
        {"source": "a", "target": "a", "source_name": "Aaa aaa", "target_name": "Aaa aaa",
         "effect": "inhibition", "strength": -1.0, "status": "present", "outcome": "quantified",
         "metric": "auc", "evidence": ["spent_medium"], "study_id": "S1"},
        {"source": "a", "target": "a", "source_name": "Aaa aaa", "target_name": "Aaa aaa",
         "effect": "facilitation", "strength": 1.0, "status": "present", "outcome": "quantified",
         "metric": "auc", "evidence": ["biculture"], "study_id": "S1"},
        {"source": "b", "target": "c", "source_name": "Bbb bbb", "target_name": "Ccc ccc",
         "effect": "inhibition", "strength": -2.0, "status": "present", "outcome": "quantified",
         "metric": "auc", "evidence": ["spent_medium"], "study_id": "S1"}])
    count = matrix.counts(net)
    assert count["within_one_organism"] == 2, count
    # ... and in that one only: `spent_medium_arcs`, which the file beside the grid and the picture's
    # caption print, drops it too, so the three counts partition the arcs the matrix saw (found in the
    # next round of the same review, where the file said 21 against the page's 19)
    assert count["spent_medium"] == 1, count            # the one that is not a pair with itself
    # the two agree while no spent arc is judged absent, which is every network without --include-absent
    assert matrix.spent_medium_arcs(net) == count["spent_medium"], matrix.spent_medium_arcs(net)


def test_the_arcs_a_sign_conflict_kept_out_of_a_cell_are_counted_apart():
    """The page explained the gap between the arcs that reach the grid and the cells they make as arcs of
    one pair merging by their median: of the live 17-arc gap, 3 merged and 14 are in the three
    sign-conflict pairs, which `cells` refuses to merge -- the opposite of the reason given (found in
    review, 2026-12-22)."""
    net = _net([
        {"source": "a", "target": "b", "source_name": "Aaa aaa", "target_name": "Bbb bbb",
         "effect": "inhibition", "strength": -1.0, "status": "present", "outcome": "quantified",
         "metric": "auc", "evidence": ["biculture"], "study_id": "S1"},
        {"source": "a", "target": "b", "source_name": "Aaa aaa", "target_name": "Bbb bbb",
         "effect": "facilitation", "strength": 2.0, "status": "present", "outcome": "quantified",
         "metric": "auc", "evidence": ["biculture"], "study_id": "S2"}])
    count = matrix.counts(net)
    assert count["in_conflict"] == 2 and count["conflict_pairs"] == 1, count
    # ... and a SELF pair is not one of them, the CONFLICTS list beside the grid dropping it for the same
    # reason the diagonal sentence exists. Counting them had the page report 34 arcs in 17 pairs of the
    # live --merge-genera run where that list held 15, and 4 of the 34 were also inside the
    # within-one-organism count, so the gap read 41 against a real 35 (found in review, 2026-12-22).
    with_self = _net([
        {"source": "a", "target": "a", "source_name": "Aaa", "target_name": "Aaa",
         "effect": "inhibition", "strength": -1.0, "status": "present", "outcome": "quantified",
         "metric": "auc", "evidence": ["biculture"], "study_id": "S1"},
        {"source": "a", "target": "a", "source_name": "Aaa", "target_name": "Aaa",
         "effect": "facilitation", "strength": 2.0, "status": "present", "outcome": "quantified",
         "metric": "auc", "evidence": ["biculture"], "study_id": "S2"}])
    count = matrix.counts(with_self)
    assert count["in_conflict"] == 0 and count["conflict_pairs"] == 0, count
    assert count["within_one_organism"] == 2, count
    about = matrix.matrix_about(with_self)
    assert not any(line.startswith("CONFLICTS") for line in about.splitlines()), about


def test_the_judged_absent_arcs_are_keyed_as_the_network_is_keyed():
    """A run reads its judged-absent arcs before the genus merge, so under --merge-genera they were strain
    ids where the network holds genus names: no pair of theirs matched, and the note the picture and this
    file print was absent from every genus run -- 167 mentions in the live All picture, 0 in the
    --merge-genera one (found in review, 2026-12-22)."""
    from grownet.derive import merge_genus

    present = [{"source": "a", "target": "b", "source_name": "Aaa aaa", "target_name": "Bbb bbb",
                "effect": "inhibition", "strength": -1.0, "status": "present", "outcome": "quantified",
                "metric": "auc", "evidence": ["spent_medium"], "study_id": "S1"}]
    absent = [{"source": "a2", "target": "b2", "source_name": "Aaa other", "target_name": "Bbb other",
               "effect": "none", "strength": 0.0, "status": "absent", "outcome": "quantified",
               "metric": "auc", "evidence": ["spent_medium"], "study_id": "S2"}]
    merged_present, _ = merge_genus([dict(r) for r in present], True)
    unmerged = matrix.spent_medium_pairs(_net(merged_present), _net([dict(r) for r in absent]))
    assert unmerged == [("Bbb", "Aaa", " (1 arc(s))")], unmerged
    merged_absent, _ = merge_genus([dict(r) for r in absent], True)
    said = matrix.spent_medium_pairs(_net(merged_present), _net(merged_absent))
    assert said == [("Bbb", "Aaa", " (1 arc(s), and 1 arc of this pair rests on a supernatant too and "
                                  "was judged no interaction)")], said


def test_what_the_grid_holds_is_one_sentence_and_counts_a_single_organism_in_the_singular():
    """The picture's line carried the supernatant clause and not the self-arc one, so a run whose only
    left-out arcs were an organism with itself said nothing about them, and both lines read "1 organisms"
    where a matrix has one (found in review, 2026-12-22). One sentence in one place, so the two cannot
    drift again.
    """
    base = {"organisms": 4, "cells": 3, "arcs": 5, "spent_medium": 0, "within_one_organism": 0}
    assert matrix.what_the_grid_holds(base) == "4 organism(s), 3 cell(s) from 5 arc(s)"
    assert ";" not in matrix.what_the_grid_holds(base)
    one = matrix.what_the_grid_holds({**base, "organisms": 1, "cells": 1, "arcs": 1})
    assert one == "1 organism, 1 cell from 1 arc", one
    # the self-arc clause alone, which the picture's line used to drop
    self_only = matrix.what_the_grid_holds({**base, "within_one_organism": 2})
    assert self_only.endswith("; 2 arc(s) are an organism with itself, which the diagonal of a plain "
                              "adjacency matrix does not carry"), self_only
    both = matrix.what_the_grid_holds({**base, "spent_medium": 7, "within_one_organism": 2})
    assert both.count(";") == 2 and "rest on a spent medium" in both and "with itself" in both


def test_an_empty_matrix_says_it_is_empty_instead_of_explaining_cells_it_has_none_of():
    """A 0 x 0 matrix is a file of one empty field, and the sidecar described its rows, columns, diagonal,
    0 cells and NA cells, then handed the reader `read.csv(file, row.names = 1)` -- which on that file
    stops with "first five rows are empty: giving up" (checked in R 4.6, 2026-12-22). It says what the
    file is and what could have emptied it, and keeps the settings the run used (found in review).
    """
    from grownet.model import InteractionNetwork
    said = matrix.matrix_about(InteractionNetwork(meta={"settings": {"min_studies": 5}}), "m.csv")
    assert "describes m.csv, 0 x 0" in said
    assert "EMPTY" in said and "holds one empty field and no grid" in said
    assert "first five rows are empty: giving up" in said
    assert "rests on a cell-" in said and "free supernatant, which has no cell here" in said
    # nothing about cells that are not there, and no recipe to read it with
    for absent in ("READING IT", "Rows are the affected organism", "NA is a comparison",
                   "0 is no arc", "read.csv(file", "check.names = FALSE", "SOURCES"):
        assert absent not in said, absent
    # ... and the settings the run was given are still here, where a reader looks for them
    assert "SETTINGS\n  min_studies: 5" in said
    # the control: one organism is a grid, and gets the full description back
    one = matrix.matrix_about(_net([_arc("a", "b", 1.0)]), "m.csv")
    assert "EMPTY" not in one and "READING IT" in one and "check.names = FALSE" in one


def test_the_sidecar_marks_a_setting_the_derivation_never_read():
    """The report marks them and the sidecar listed them flat, so under the integrated form the file
    beside the grid printed 8 keys -- `include_dropout: true` where that form derives no drop-out arc,
    `metric` where the metric changes no number -- as if each had shaped the grid (found in review,
    2026-12-22). The two surfaces now say the same thing about the same keys.
    """
    from grownet.model import InteractionNetwork
    meta = {"settings": {"include_dropout": True, "metric": "auc", "min_studies": 1},
            "settings_not_used": ["include_dropout", "metric"]}
    said = matrix.matrix_about(InteractionNetwork(meta=meta), "m.csv")
    assert "include_dropout: true   <- not read by this derivation, so it did not shape this grid" in said
    assert "metric: \"auc\"   <- not read by this derivation" in said
    assert "min_studies: 1\n" in said and "min_studies: 1   <-" not in said
    # alpha 0 switches the test off, and the note says that rather than blaming the derivation
    off = matrix.matrix_about(InteractionNetwork(meta={
        "settings": {"no_growth_alpha": 0, "no_growth_factor": 1.5},
        "settings_not_used": ["no_growth_factor"]}), "m.csv")
    assert "alpha 0 switches the test off and nothing was censored" in off
    # a default recorded as null still reports what the run applied, as it did before
    ran = matrix.matrix_about(InteractionNetwork(meta={
        "settings": {"no_growth_alpha": None}, "no_growth": {"alpha": 0.05}}), "m.csv")
    assert "no_growth_alpha: null   <- the run applied 0.05" in ran


def test_the_count_beside_the_grid_covers_every_arc_the_grid_left_out_judged_absent_ones_too():
    """`cells` skips a spent-medium arc BEFORE it looks at status, so a judged-absent one is left out of
    the grid too; the count that describes the exclusion filtered on `status != "absent"`, so the
    sentence read "120 arc(s) of this network are not in this matrix" of a live `--include-absent` grid
    that left out 146. The 26 judged-absent supernatant arcs fell between the exclusion and its own
    description (found in review, 2026-12-29). The exclusion is the behaviour; the count follows it.

    `counts()["spent_medium"]` keeps its own filter on purpose: it partitions the arcs that REACH the
    matrix, and an arc with no strength and no censoring is in none of its parts. Two populations, and
    each sentence says which one it means.
    """
    def net(*statuses):
        return _net([{"source": "a", "target": "b", "source_name": "Aaa aaa", "target_name": "Bbb bbb",
                      "effect": "facilitation" if st != "absent" else "none",
                      "strength": 2.0 if st != "absent" else None, "status": st,
                      "outcome": "quantified", "metric": "auc", "evidence": ["spent_medium"],
                      "study_id": f"S{i}"} for i, st in enumerate(statuses)])

    both = net("present", "absent", "absent")
    assert matrix.spent_medium_arcs(both) == 3, "every arc the grid left out"
    assert matrix.spent_medium_arcs(both, judged_absent=True) == 2
    # ... and the grid really did leave out all three: no cell of it holds any of them
    assert matrix.cells(both)[0] == {}, matrix.cells(both)
    # the partition counts only the one that reaches the matrix at all
    assert matrix.counts(both)["spent_medium"] == 1, matrix.counts(both)
    # both sentences carry the whole number and name the judged-absent part of it
    about = matrix.matrix_about(both, "m.csv")
    assert "3 arc(s) of this network are not in this matrix" in about, about
    assert "2 of them were judged no interaction and" in about, about      # the line wraps after "and"
    import re

    from grownet import matrix_image
    svg = matrix_image.adjacency_svg(both)
    caption = " ".join(" ".join(re.findall(r">([^<>]+)<", svg)).split())   # the caption wraps into tspans
    assert "3 arc(s) of this network rest on a cell-free supernatant" in caption, caption
    assert "2 of them were judged no interaction." in caption, caption
    # the control: with none judged absent neither sentence invents the clause
    only_present = net("present", "present")
    assert matrix.spent_medium_arcs(only_present) == 2
    assert matrix.spent_medium_arcs(only_present, judged_absent=True) == 0
    assert "judged no interaction" not in matrix.matrix_about(only_present, "m.csv")
    # a SELF arc stays out of both, whatever its status: the diagonal is its reason
    self_absent = _net([{"source": "a", "target": "a", "source_name": "Aaa", "target_name": "Aaa",
                         "effect": "none", "strength": None, "status": "absent",
                         "outcome": "quantified", "metric": "auc", "evidence": ["spent_medium"],
                         "study_id": "S1"}])
    assert matrix.spent_medium_arcs(self_absent) == 0
    assert matrix.spent_medium_arcs(self_absent, judged_absent=True) == 0
