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
    """Karoline put that comparison out of scope: it measures competition within one species, not an arc.

    Her words are "intra-specific competition (diagonal of the interaction matrix)", and the rule follows
    the species. The reason no longer borrows the second half: the rule compares species, and two strains
    of one species can be two nodes whose comparison is an off-diagonal cell (found in review, 2026-12-22).
    """
    records, skipped = _derive()
    assert not any(r["condition"] == "JCM1254_in_JCM1254_LAC" for r in records)
    assert any("competition within one species" in why for _, why in skipped), skipped
    assert not any("diagonal" in why for _, why in skipped), skipped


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
                 "optical density", "per carbon source",
                 # "no collection time could be READ from the study": the page said "the study records
                 # no collection time", which is a claim about the study where the tool can only say
                 # what it read, and the same sentence in the report was corrected without this copy
                 # (found in review, 2026-12-22; reverting it left the suite green)
                 "no collection time could be read from the study"):
        assert said in row, said
    assert "the study records no collection time" not in row
    # the command line names the same setting, and the help text behind both is one entry
    name, switch, text = SETTINGS["include_spent_medium"]
    assert (name, switch) == ("Include spent-media experiments", "--no-spent-medium")
    for said in ("control", "carbon source", "collection time", "optical density", "no partner abundance",
                 "adjacency matrix", "the same species", "per recipient strain record"):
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
    assert "no collection time for the supernatant could be read from the study" in line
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
    # and an arc of the other design still says what it always said. This study holds only spent-medium
    # runs, so the comparison needs a network from elsewhere: as written, the loop ran over an empty list
    # and a `method` that said "spent medium" on EVERY arc passed (found in review, 2026-12-21).
    from test_derive import _replicate_study
    other, _ = derive.interactions_from_replicates(*_replicate_study())
    assert other, "the replicate study derives nothing, so this half says nothing again"
    for r in other:
        assert "spent medium" not in r["method"], r["method"]
        assert "co-culture" in r["method"], r["method"]


def test_a_self_run_is_refused_by_a_reason_that_names_the_species_it_shares():
    """The reason said "the organism grown in its own spent medium measures itself" of a line naming two
    organisms: in SMGDB00000024 the donor is B. longum subsp. infantis ATCC 15697 and the recipients three
    other B. longum strains, which the derivation puts on two different nodes. The rule is by species, as
    Karoline stated it, so the reason says species."""
    _, skipped = _derive()
    reasons = [why for what, why in skipped if "JCM1254_in_JCM1254_LAC" in what]
    assert len(reasons) == 1, skipped
    assert "Bifidobacterium bifidum" in reasons[0], "as a reader meets a species, not as a node key"
    assert "competition within one species" in reasons[0] and "out of scope" in reasons[0]
    # and not a position in the matrix, which this comparison need not have (found in review, 2026-12-22)
    assert "diagonal" not in reasons[0], reasons[0]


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
    assert "control E2" not in line and ", control " not in line
    # nor does it call the two sides the partner present and absent
    assert "replicates ? with / ? without" not in line


def _merged_spent_line(**over):
    """One report line for a merged arc, built as `records_to_network` builds a derived one."""
    from grownet.model import InteractionNetwork, Node, Study
    from grownet.report import _edge_line
    net = InteractionNetwork()
    net.add_study(Study(id="S1"))
    net.add_node(Node(id="a", name="Aaa aaa"))
    net.add_node(Node(id="b", name="Bbb bbb"))
    record = {"source": "a", "target": "b", "source_name": "Aaa aaa", "target_name": "Bbb bbb",
              "effect": "inhibition", "strength": -1.0, "weight": 1.0, "status": "present",
              "outcome": "quantified", "metric": "auc", "evidence": ["spent_medium"],
              "experiments": ["E1", "E2", "E3", "E4"], "study_id": "S1", "merged_arcs": 2,
              "strength_range": [-1.2, -0.8], "medium": "WC", "condition": "sm1; sm2", **over}
    net.add_edge(records_to_network([record]).edges[0])
    return _edge_line(net, net.edges[0])


def test_a_merge_of_spent_arcs_alone_names_no_run_and_no_control_either():
    """The 2026-12-21 fix asked whether the arc holds evidence of several KINDS, and a merge of
    spent-medium arcs holds one kind, so it still named the first experiment as the run and the rest as
    its controls: in SMGDB00000024 a merge of five named four other spent runs, each the spent-medium
    experiment of its own arc, as controls of this comparison (found in review, 2026-12-22)."""
    line = _merged_spent_line()
    assert ", control " not in line, line           # no experiment of this arc is named as a control
    assert "experiments E1, E2, E3, E4, over 2 merged comparisons, each with its own control" in line
    # and an unmerged arc still names its run and its control, which is what that sentence is for
    plain = _merged_spent_line(merged_arcs=0, experiments=["E1", "E2"], condition="sm1")
    assert "experiment E1, control E2" in plain, plain


def test_a_merged_arc_of_several_kinds_does_not_say_no_collection_time_was_read():
    """A merged arc carries a collection time only where every member rests on a supernatant (see
    `_merged`), so the report said no time could be read of a merge whose spent-medium member recorded
    one (found in review, 2026-12-22)."""
    mixed = _merged_spent_line(evidence=["biculture", "spent_medium"])
    assert "no collection time travels on an arc merged from several kinds of comparison" in mixed
    assert "could be read from the study" not in mixed
    # a merge of spent-medium arcs alone keeps the plain sentence, and a recorded time is printed
    assert "no collection time for the supernatant could be read from the study" in _merged_spent_line()
    assert "supernatant collected 24 h" in _merged_spent_line(collection_time="24 h")
    # and the sentence says what the field means: the words could not be read as a time, which is not
    # the same as the study stating that none was taken (`spent.collection_time`'s own docstring)
    assert "the study records no collection time" not in _merged_spent_line()


def test_a_derivation_that_cannot_make_this_comparison_says_it_does_not_read_the_setting():
    """`meta.settings_not_used` is what tells a reader a recorded setting was not honored. The integrated
    and steady-state forms make no spent-medium comparison and both list `include_dropout` for exactly
    that reason, so a reader of a gLV-mode network was told the spent-medium setting was honored."""
    from grownet.derive import output_meta
    from grownet.integrated import IntegratedDeriver
    from grownet.subcommunity import SteadyStateDeriver
    # read from the meta of a derived network, not from the module's text: a reviewer moved the value out
    # of what reaches the file and left the attribute in place, and a test that grepped the source passed
    # (found in review, 2026-12-21)
    for deriver in (IntegratedDeriver, SteadyStateDeriver):
        not_used = output_meta([], deriver=deriver)[1]["settings_not_used"]
        assert "include_spent_medium" in not_used, (deriver.__name__, not_used)
        assert "include_dropout" in not_used, (deriver.__name__, not_used)


def test_the_networks_own_limits_sentence_names_this_design():
    """`meta.provisional` carries "what the comparison cannot do as well as what it does" into every file,
    the report header and GraphML. It named three limits, none of them this design's, while deriving a
    study whose every arc is of it, and the limit the humans recorded (the plain medium still holds the
    carbon source the donor ate, so part of each strength is depletion) reached no surface at all."""
    text = derive.PROVISIONAL
    assert "Four limits" in text
    # and the four, each by a phrase only that limit holds: the count was a hand-written literal beside a
    # paragraph, so a reviewer deleted one limit, kept the word "Four", and passed (found in review,
    # 2026-12-21). The network's own sentence then promised four and named three.
    for limit in ("DIRECTLY OR THROUGH THE OTHERS",          # a drop-out arc may run through a third
                  "the same full-community measurement",     # drop-out arcs to one target share one side
                  "cell-free supernatant",                   # this design
                  "gLV coefficient computed from this comparison"):
        assert limit in text, limit
    assert "spent_medium" in text
    assert "depletion" in text and "carbon-free control" in text
    assert "never in the vessel" in text or "absent from the vessel" in text


def test_a_merged_arc_carries_every_members_method_sentence_and_the_page_says_so():
    """`_merged` took `arcs[0]`'s method, so a merged arc resting on a co-culture AND a supernatant told
    the reader whichever comparison happened to be first made the number (fixed 2026-12-21). The fix had
    no test and the help page still described the rule it replaced (found in review, 2026-12-22)."""
    from grownet import help as help_page
    from grownet.derive import _merged
    co = ("mean log2(auc in co-culture) minus mean log2(auc in monoculture)")
    spent_sentence = ("mean log2(auc in the cell-free supernatant) minus mean log2(auc in the plain "
                      "medium); the source is absent from the vessel")

    def member(method, evidence, strength):
        return {"method": method, "evidence": [evidence], "strength": strength, "study_id": "S1",
                "studies": [{"id": "S1"}], "effect": "inhibition", "status": "present",
                "source": "a", "target": "b", "outcome": "quantified"}

    merged = _merged([member(co, "biculture", -1.0), member(spent_sentence, "spent_medium", -1.2)])
    assert co in merged["method"] and spent_sentence in merged["method"], merged["method"]
    assert merged["method"].index(co) < merged["method"].index(spent_sentence)
    assert "merged: the median of 2 arc(s)" in merged["method"]
    # ... and the median is over the members that HAVE a ratio: an obligate or abolished member counts
    # toward the arc without entering it, and this sentence counted all of them, so 3 of the 12 live
    # merged arcs claimed a median over more arcs than there are numbers, contradicted by
    # `strength_range` in the same record (found in review, 2026-12-22)
    censored = {**member(spent_sentence, "spent_medium", None), "outcome": "abolished"}
    with_censored = _merged([member(co, "biculture", -1.0), censored])
    assert "merged: the median of 1 arc(s) of the 2, the rest obligate or abolished and carrying no " \
           "ratio" in with_censored["method"], with_censored["method"]
    assert with_censored["merged_arcs"] == 2
    # the same sentence twice is named once, which is every merge of one design
    same = _merged([member(co, "biculture", -1.0), member(co, "biculture", -1.4)])
    assert same["method"].count(co) == 1, same["method"]
    # and the page's table describes this rule, not the one it replaced
    said = dict((fields, text) for fields, text in help_page.MERGED_ATTRIBUTES)[("method",)]
    assert "first arc" not in said, said
    assert "every member" in said and "joined by" in said


def test_a_run_whose_donor_medium_is_unknown_says_that_and_not_that_a_monoculture_is_missing():
    """SMGDB00000022 holds a plain-mBHI monoculture of every one of its ten members, and its 56 spent runs
    were told "no monoculture of X in the plain medium on this carbon source to compare with" -- a sentence
    a reader checks against the study and finds false. The run states no carbon source, so there is
    nothing to match the control on; that is what it says now (fixed 2026-12-21, untested until a review
    of 2026-12-22)."""
    # two species, since a run between two strains of one species is out of scope for another reason
    strains = ({"name": "Clostridium innocuum I46", "NCBId": 1522},
               {"name": "Enterocloster clostridioformis YL32", "NCBId": 1531})
    spent_run = {"id": "E1", "name": "I46_in_YL32",
                 "description": ("Clostridium innocuum I46 was cultured in a 1:1 mix of fresh mBHI and "
                                 "spent medium of Enterocloster clostridioformis YL32."),
                 "communityStrains": [strains[0]], "bioreplicates": []}
    control = {"id": "E2", "name": "MonoCulture_I46", "description": "Clostridium innocuum I46 in mBHI.",
               "communityStrains": [strains[0]], "bioreplicates": []}
    donor_mono = {"id": "E3", "name": "MonoCulture_YL32",
                  "description": "Enterocloster clostridioformis YL32 in mBHI.",
                  "communityStrains": [strains[1]], "bioreplicates": []}
    runs = [spent_run, control, donor_mono]
    skipped = []
    derive.spent_designs(runs, "auc", skipped)
    reasons = [why for what, why in skipped if "I46_in_YL32" in what]
    assert len(reasons) == 1, skipped
    assert "the run does not say what the donor was grown on" in reasons[0], reasons[0]
    assert "no monoculture of" not in reasons[0], reasons[0]
    # and a run that DOES state a carbon source with no matching monoculture says the monoculture is what
    # is missing, which is the other sentence and the true one there
    sugar = dict(spent_run, name="I46_in_YL32_LAC",
                 description=("Clostridium innocuum I46 was cultured in carbon-free mBHI and cell-free "
                              "supernatant of Enterocloster clostridioformis YL32 grown on lactose "
                              "(ratio 1:1)."))
    skipped = []
    derive.spent_designs([sugar, control, donor_mono], "auc", skipped)
    reasons = [why for what, why in skipped if "I46_in_YL32_LAC" in what]
    assert len(reasons) == 1 and "no monoculture of" in reasons[0], (skipped, reasons)
    # and it names what the search it stands for actually required: the compound without its amount
    # (`plain_controls` matches on that), the same strain record, and the same base medium. The sentence
    # printed the raw token "1% lacto-n-tetraose" and named neither of the other two, so a reader looking
    # for the missing control looked for a narrower thing than the tool did (found in review, 2026-12-22)
    assert "that strain record and not another of the species" in reasons[0]
    assert "in unnamed medium on lactose to compare with" in reasons[0], reasons[0]

    amount = dict(sugar, name="I46_in_YL32_PCT",
                  description=("Clostridium innocuum I46 was cultured in carbon-free mBHI and cell-free "
                               "supernatant of Enterocloster clostridioformis YL32 grown on 1% lactose "
                               "(ratio 1:1)."))
    skipped = []
    derive.spent_designs([amount, control, donor_mono], "auc", skipped)
    said = [why for what, why in skipped if "I46_in_YL32_PCT" in what]
    assert said and "1% lactose" not in said[0] and "on lactose" in said[0], said


def test_a_merged_spent_arc_does_not_claim_one_carbon_source_for_every_comparison():
    """The design sentence says the recipient was compared against itself "in the plain medium on the
    same carbon source", which is one source, and a merge unions members from several: all 10 merged
    spent arcs of SMGDB00000024 asserted a single carbon source while their own `medium` field listed
    five (lactose, 2'-fucosyllactose, lacto-N-tetraose, lacto-N-neotetraose, 3'-sialyllactose). Every
    other sentence of this block was corrected for the merged case and this clause was left (found in
    review, 2026-12-22)."""
    merged = _merged_spent_line(medium="WC on lactose; WC on lacto-N-tetraose")
    assert "in the plain medium on that comparison's own carbon source" in merged, merged
    assert "on the same carbon source" not in merged
    # and an unmerged arc keeps the singular, which is true of it: it has one comparison and one control
    alone = _merged_spent_line(merged_arcs=0, experiments=["E1", "E2"], medium="WC on lactose")
    assert "in the plain medium on the same carbon source" in alone, alone


def test_a_censored_spent_arc_is_not_sent_to_an_na_cell_that_is_not_in_the_matrix():
    """"The cell is NA" is a claim about the adjacency matrix, and an arc resting on a supernatant has no
    cell there at all: `matrix.cells` leaves it out before anything asks whether it is censored, so the
    file holds 0 and the sidecar reads that 0 as "no arc for the pair". All 10 censored spent-medium arcs
    of the live SMGDB00000024 -- the very arcs this design exists to find -- sent a reader to an NA cell
    that the file does not hold (found in review, 2026-12-22)."""
    from grownet import report as report_module

    def edge(**over):
        record = {"source": "a", "target": "b", "source_name": "Aaa aaa", "target_name": "Bbb bbb",
                  "effect": "promotion", "strength": None, "weight": 1.0, "status": "present",
                  "outcome": "obligate", "metric": "auc", "evidence": ["spent_medium"],
                  "experiments": ["E1"], "study_id": "S1", **over}
        return records_to_network([record]).edges[0]

    spent = edge(strength_bound=2.0)
    said = report_module._mean_sd(spent)
    # "and reads 0" was in this sentence and said more than it knows: a pair with an in-vessel arc beside
    # this one has that arc's number in the cell (found in review, 2026-12-22)
    assert "this arc is in no cell of the matrix, the actor never having been in the vessel" in said
    assert "reads 0" not in said
    assert "the cell is NA" not in said
    # the control: an in-vessel arc of the same shape does have an NA cell, and says so
    vessel = edge(strength_bound=2.0, evidence=["biculture"])
    assert "the cell is NA and the arc carries the bound" in report_module._mean_sd(vessel)
    # and with no bound either, where the sentence is the other one
    bare = edge(strength_bound=None)
    assert "in no cell of the matrix" in report_module._mean_sd(bare)
    assert "the cell is NA" not in report_module._mean_sd(bare)
