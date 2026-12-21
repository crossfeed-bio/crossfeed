"""Spent-medium arcs in the replicate comparison (#358, the fourth task of #354).

Karoline's decisions of 2026-12-20, which these tests pin:

  * "the control is organism grown in standard medium", on the same carbon source;
  * "if you can, please pair on the sugar, so derive arcs specific for each medium (with its specific
    carbon source)", so one arc per carbon source and not one pooled arc;
  * "The organism grown in its own spent medium would measure intra-specific competition (diagonal of the
    interaction matrix)", so a self run is no arc;
  * optical density for "the area-under-the-curve or maximum metric" alone.

Every curve here is the same shape, 0.1, 0.2 and 0.4 at 0, 1 and 2 h, scaled. An area is linear in the
values, so the area of the shape at scale s is 0.45 s by the trapezoid rule ((0.1+0.2)/2 + (0.2+0.4)/2),
and the log2 ratio of two scaled copies is log2 of the ratio of their scales, exactly. The shape also
quadruples from its first point, so the no-growth rule counts both sides as grown.
"""
import math

from grownet import derive, matrix
from grownet.mgrowthdb import records_to_network

DONOR = "Bifidobacterium bifidum JCM 1254"
RECIPIENT = "Bifidobacterium breve I1"
STRAINS = ({"name": DONOR, "NCBId": 398514}, {"name": RECIPIENT, "NCBId": 1685})
SHAPE = (0.1, 0.2, 0.4)
# the scale of each run's curves: in the supernatant twice the control on lactose, half of it on
# 2'-fucosyllactose, so the two arcs are +1 and -1
SCALES = {"I1_in_JCM1254_LAC": 2.0, "MonoCulture_I1_LAC": 1.0,
          "I1_in_JCM1254_2FL": 1.0, "MonoCulture_I1_2FL": 2.0,
          "JCM1254_in_JCM1254_LAC": 2.0, "MonoCulture_JCM1254_LAC": 1.0}


class Client:
    """Every bioreplicate carries one culture-level optical density series and nothing per strain."""

    def get_bioreplicate(self, rid):
        return {"id": rid, "name": rid, "isAverage": False, "measurementTimeUnits": "h",
                "measurementContexts": [{"id": rid, "techniqueType": "od", "techniqueUnits": "OD600",
                                         "subject": {"type": "bioreplicate"}}]}

    def get_measurement_series(self, cid):
        scale = SCALES[cid.rsplit("_", 1)[0]]
        return [(float(t), value * scale, None) for t, value in enumerate(SHAPE)]


def _exp(name, description, strain, reps=2):
    return {"id": name, "name": name, "description": description, "cultivationMode": "batch",
            "communityStrains": [s for s in STRAINS if s["name"] == strain],
            "compartments": [{"mediumName": "mZMB"}],
            "bioreplicates": [{"id": f"{name}_{i}", "name": f"{name}_{i}"} for i in range(1, reps + 1)]}


def _spent(name, strain, sugar):
    return _exp(name, f"{strain} was cultured in carbon-free mZMB and cell-free supernatant of {DONOR} "
                      f"grown on {sugar} (ratio 1:1) with 2 replicates.", strain)


def _mono(name, strain, sugar):
    return _exp(name, f"{strain} was cultured in mZMB with 2% (w/v) {sugar} with 2 replicates.", strain)


def _study():
    return [_mono("MonoCulture_I1_LAC", RECIPIENT, "lactose"),
            _mono("MonoCulture_I1_2FL", RECIPIENT, "2'-fucosyllactose (2'-FL)"),
            _mono("MonoCulture_JCM1254_LAC", DONOR, "lactose"),
            _spent("I1_in_JCM1254_LAC", RECIPIENT, "lactose"),
            _spent("I1_in_JCM1254_2FL", RECIPIENT, "2'-fucosyllactose (2'-FL)"),
            _spent("JCM1254_in_JCM1254_LAC", DONOR, "lactose")]


def _derive(**kwargs):
    return derive.interactions_from_replicates(Client(), {"id": "S24"}, _study(), study_id="S24", **kwargs)


def test_one_arc_per_carbon_source_with_the_ratio_computed_by_hand():
    """Two sugars, two arcs, pointing opposite ways. On lactose the recipient's curve in the supernatant
    is twice the control's, so its area is twice the control's area (0.9 against 0.45) and the strength is
    log2 2 = +1; on 2'-fucosyllactose it is the other way round, so log2 (1/2) = -1. Each arc names its own
    medium, so the two are not pooled into one."""
    records, skipped = _derive()
    arcs = {r["medium"]: r for r in records if r["evidence"] == ["spent_medium"]}
    assert len(arcs) == 2, [r["condition"] for r in records]
    by_condition = {r["condition"]: r for r in arcs.values()}
    assert math.isclose(by_condition["I1_in_JCM1254_LAC"]["strength"], 1.0)
    assert math.isclose(by_condition["I1_in_JCM1254_2FL"]["strength"], -1.0)
    for arc in arcs.values():
        assert arc["source_name"] == DONOR and arc["target_name"] == RECIPIENT
        assert arc["metric"] == "auc" and arc["outcome"] == "quantified"
        assert arc["n_with"] == 2 and arc["n_without"] == 2


def test_each_arc_names_the_monoculture_it_was_compared_with_and_what_it_rests_on():
    """A reader has to be able to find the control and to see that the curves are a proxy."""
    records, _ = _derive()
    arc = next(r for r in records if r["condition"] == "I1_in_JCM1254_LAC")
    assert arc["experiments"] == ["I1_in_JCM1254_LAC", "MonoCulture_I1_LAC"]
    # what the curves were is the technique field and no caution of its own (Karoline, 2026-12-21)
    assert arc["technique"] == "culture-level od"
    # the two replicates of this fixture are a caution of their own; what the curves were is not
    assert arc["cautions"] == ["two_replicates"]
    # the collection time is a field of the format from v6, not a note (#359): this study records none
    assert arc["collection_time"] == "unrecorded"
    # the donor is not in the vessel, so there is nothing of it to average
    assert arc["partner_abundance"] is None and arc["partner_abundance_n"] is None
    # and the culture the arc comes from held the recipient alone
    assert arc["community"] == [arc["target"]]


def test_a_recipient_in_its_own_supernatant_gives_no_arc_and_says_why():
    """Karoline put that comparison on the diagonal of the interaction matrix, which is not an arc."""
    records, skipped = _derive()
    assert not any(r["condition"] == "JCM1254_in_JCM1254_LAC" for r in records)
    assert any("diagonal of the interaction matrix" in why for _, why in skipped), skipped


def test_the_setting_leaves_them_out_and_says_so():
    records, skipped = _derive(spent_medium=False)
    assert not any("spent_medium" in r["evidence"] for r in records)
    assert any("spent-medium designs switched off" in why for _, why in skipped)


def test_a_growth_rate_metric_derives_no_spent_medium_arc():
    """Karoline allowed the area under the curve and the maximum alone: a rate from a culture-level proxy
    is the thing #140 refused, and the ratio does not make it readable."""
    records, skipped = _derive(method="growth_rate:easylinear:5")
    assert not any("spent_medium" in r["evidence"] for r in records)
    assert any("a spent-medium comparison is derived on auc or max" in why for _, why in skipped)


def test_the_adjacency_matrix_holds_none_of_them():
    """A cell of the matrix multiplies the actor's abundance, and in a spent medium that abundance is
    zero: the arc is not a coefficient at all, so it is left out and the file beside the grid says so."""
    records, _ = _derive()
    net = records_to_network([{**r, "status": "present"} for r in records])
    assert matrix.spent_medium_arcs(net) == 2
    assert matrix.cells(net) == ({}, []), "no cell comes from a spent-medium arc"
    about = matrix.matrix_about(net)
    assert "2 arc(s) of this network are not in this matrix" in about
    assert "cell-free supernatant" in about


def test_a_spent_medium_run_is_not_read_as_the_organism_s_own_monoculture():
    """Its rate and its plateau belong to the spent medium, not to the organism, and r_i and the carrying
    capacity are read as the organism's own."""
    found, skipped = derive.monoculture_rates(Client(), _study(), identities={})
    assert found == {}
    assert any("grown in another organism's spent medium" in why for _, why in skipped), skipped


# ---- the setting, and what a reader is told (#360) ----

def test_the_setting_removes_exactly_the_spent_medium_arcs_and_nothing_else():
    """Karoline asked for a checkbox that includes or excludes them, beside the drop-out one. Off, the
    other arcs of the same run are untouched, down to every field."""
    with_them, _ = _derive()
    without, skipped = _derive(spent_medium=False)
    assert [r for r in with_them if r["evidence"] == ["spent_medium"]], "the fixture derives some"
    assert not [r for r in without if "spent_medium" in r["evidence"]]
    others = [r for r in with_them if "spent_medium" not in r["evidence"]]
    assert without == others, "an arc of another design changed with the setting"
    assert any("spent-medium designs switched off" in why for _, why in skipped)


def test_the_page_and_the_command_line_offer_the_setting_and_explain_the_design():
    """The acceptance check of the task: each surface renders and says what a spent-medium arc is, with no
    issue number anywhere in it (tests/test_interface.py scans every surface for those)."""
    from grownet.__main__ import build_parser
    from grownet.gui import DEFAULTS, _settings_block
    from grownet.help import SETTINGS

    assert DEFAULTS["include_spent_medium"] is True, "included by default"
    form = _settings_block(dict(DEFAULTS))
    assert 'name="include_spent_medium"' in form and "Include spent-media experiments" in form
    # under one heading with the drop-out setting, which is what Karoline asked for, and directly beside it
    heading = "Which comparisons the replicate derivation includes"
    assert heading in form
    assert form.index(heading) < form.index('name="include_dropout"') < form.index('name="include_spent_medium"')
    # the page's row says the control, the carbon source, the collection time and the proxy
    row = form[form.index('name="include_spent_medium"'):]
    row = row[:row.index("</div>")]
    for said in ("cell-free supernatant", "plain medium on the same carbon source", "collected",
                 "optical density", "per carbon source"):
        assert said in row, said
    # the command line names the same setting, and the help text behind both is one entry
    name, switch, text = SETTINGS["include_spent_medium"]
    assert (name, switch) == ("Include spent-media experiments", "--no-spent-medium")
    for said in ("control", "carbon source", "collection time", "optical density", "no partner abundance",
                 "adjacency matrix", "its own supernatant"):
        assert said in text, said
    cli = next(a for a in build_parser()._subparsers._actions if a.choices).choices["derive"].format_help()
    assert "--no-spent-medium" in cli and "cell-free supernatant" in cli


def test_the_report_names_the_donor_the_recipient_the_carbon_source_and_the_control():
    """The task's third acceptance check. The medium label carries the carbon source the supernatant was
    made on, and the experiment list carries the run and its control."""
    from grownet.report import _edge_line
    records, _ = _derive()
    net = records_to_network([{**r, "status": "present"} for r in records])
    arc = next(e for e in net.edges if e.condition == "I1_in_JCM1254_LAC")
    line = _edge_line(net, arc)
    assert f"spent medium: {RECIPIENT} in the cell-free supernatant of {DONOR}" in line
    assert "against " + RECIPIENT + " in the plain medium on the same carbon source" in line
    assert "grown on lactose" in line, "the carbon source, in the medium label"
    assert "experiment I1_in_JCM1254_LAC, control MonoCulture_I1_LAC" in line
    assert "the study records no collection time for the supernatant" in line
    # what the curves were, which the arc says in its technique field and which no caution repeats
    # (Karoline, 2026-12-21): the report is where a reader of the report meets it
    assert "both sides measured by culture-level od" in line
    assert "culture_level_proxy" not in line and "proxy" not in line
    # and the two sides are named for what they are: this design compares media, not partner present or
    # absent, so "with / without" would say the wrong thing
    assert "in the spent medium /" in line and "in the plain medium (auc)" in line
    assert "replicates 2 in the spent medium / 2 in the plain medium" in line


# ---------------------------------------------------------------------------------------------------
# What a review of 2026-12-21 found about what these arcs SAY, each pinned by the sentence that was wrong.
# ---------------------------------------------------------------------------------------------------

def test_the_method_field_of_a_spent_arc_does_not_claim_a_co_culture():
    """`method` travels into the JSON, GraphML, Cytoscape and the matrix README as what made the number.

    Every spent-medium arc carried "mean log2(auc in co-culture) minus mean log2(auc in monoculture)",
    which is the other design: there is no co-culture here, and every other surface of the tool says the
    source was never in the vessel.
    """
    records, _ = _derive()
    spent_arcs = [r for r in records if r["evidence"] == ["spent_medium"]]
    assert spent_arcs
    for r in spent_arcs:
        assert "co-culture" not in r["method"], r["method"]
        assert "cell-free supernatant" in r["method"] and "plain medium" in r["method"]
        assert "absent from the vessel" in r["method"]
    # and an arc of the other design still says what it always said
    other = [r for r in records if r["evidence"] != ["spent_medium"]]
    for r in other:
        assert "co-culture" in r["method"], r["method"]


def test_a_self_run_is_refused_by_a_reason_that_names_the_species_it_shares():
    """The reason said "the organism grown in its own spent medium measures itself" of a line naming two
    organisms: in SMGDB00000024 the donor is B. longum subsp. infantis ATCC 15697 and the recipients three
    other B. longum strains, which the derivation puts on two different nodes. The rule is by species, as
    Karoline stated it, so the reason says species."""
    _, skipped = _derive()
    reasons = [why for what, why in skipped if "JCM1254_in_JCM1254_LAC" in what]
    assert len(reasons) == 1, skipped
    assert "bifidobacterium bifidum" in reasons[0]
    assert "intraspecific competition" in reasons[0] and "diagonal of the interaction matrix" in reasons[0]


def test_a_merged_arc_resting_on_a_supernatant_and_a_co_culture_says_so():
    """A merge unions the kinds an arc rests on, and three sentences of the report tested for the spent
    kind by EQUALITY, so such an arc was described as a partner comparison ("replicates ? with / ?
    without"), lost every word about the supernatant, and listed other spent runs as its controls.

    Hand built: one biculture arc and one spent-medium arc of the same pair and sign, merged.
    """
    from grownet.model import InteractionNetwork, Node, Study
    from grownet.report import _edge_line
    net = InteractionNetwork()
    net.add_study(Study(id="S1"))
    net.add_node(Node(id="a", name="Aaa aaa"))
    net.add_node(Node(id="b", name="Bbb bbb"))
    net.add_edge(records_to_network(
        [{"source": "a", "target": "b", "source_name": "Aaa aaa", "target_name": "Bbb bbb",
          "effect": "inhibition", "strength": -1.0, "weight": 1.0, "status": "present",
          "outcome": "quantified", "metric": "auc", "evidence": ["biculture", "spent_medium"],
          "experiments": ["E1", "E2", "E3"], "study_id": "S1", "merged_arcs": 2,
          "strength_range": [-1.2, -0.8], "medium": "WC", "condition": "co1; sm1"}]).edges[0])
    line = _edge_line(net, net.edges[0])
    assert "spent medium: Bbb bbb in the cell-free supernatant of Aaa aaa" in line
    assert "rests on biculture and spent_medium and not on a supernatant alone" in line
    # and it does NOT name the first experiment as the run and the rest as its controls
    assert "control E2" not in line and "control" not in line.split("spent medium:")[1]
    # nor does it call the two sides the partner present and absent
    assert "replicates ? with / ? without" not in line


def test_a_derivation_that_cannot_make_this_comparison_says_it_does_not_read_the_setting():
    """`meta.settings_not_used` is what tells a reader a recorded setting was not honored. The integrated
    and steady-state forms make no spent-medium comparison and both list `include_dropout` for exactly
    that reason, so a reader of a gLV-mode network was told the spent-medium setting was honored."""
    from grownet import integrated, subcommunity
    for module in (integrated, subcommunity):
        source = open(module.__file__, encoding="utf-8").read()
        ignores = source[source.index("ignores = ("):]
        ignores = ignores[:ignores.index(")")]
        assert '"include_spent_medium"' in ignores, module.__name__
        assert '"include_dropout"' in ignores, module.__name__


def test_the_networks_own_limits_sentence_names_this_design():
    """`meta.provisional` carries "what the comparison cannot do as well as what it does" into every file,
    the report header and GraphML. It named three limits, none of them this design's, while deriving a
    study whose every arc is of it, and the limit the humans recorded (the plain medium still holds the
    carbon source the donor ate, so part of each strength is depletion) reached no surface at all."""
    text = derive.PROVISIONAL
    assert "Four limits" in text
    assert "spent_medium" in text and "cell-free supernatant" in text
    assert "depletion" in text and "carbon-free control" in text
    assert "never in the vessel" in text or "absent from the vessel" in text
