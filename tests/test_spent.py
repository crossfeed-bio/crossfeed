"""Reading a spent-medium (cell-free supernatant) experiment (`grownet.spent`), on SMGDB00000024.

The study grows a recipient in carbon-free mZMB mixed with the cell-free supernatant of a donor, which
mGrowthDB records like any other experiment: the recipient is the single community strain, and the donor is
named only in prose. So the donor has to be matched against the strains the study itself holds, and the
three donors of this study need three different routes to get there, which the first test pins.

Karoline asked for the collection time to be recorded (2026-12-20): "We also need to record the time point
at which spent medium was collected", and agreed it reads "unrecorded" until a study states one, since this
one states none anywhere.
"""


from grownet import spent

# The strains SMGDB00000024 holds, as mGrowthDB writes them, with the taxon each carries. Three are donors.
STRAINS = (
    {"name": "Bifidobacterium longum subsp. infantis ATCC 15697 = JCM 1222 = DSM 20088", "NCBId": 391904},
    {"name": "Bifidobacterium bifidum JCM 1254", "NCBId": 398514},
    {"name": "Bacteroides thetaiotaomicron Cato VIP 5482", "NCBId": 226186},
    {"name": "Bifidobacterium breve", "NCBId": 1685},
    {"name": "Bifidobacterium longum M12", "NCBId": 216816},
    {"name": "Bifidobacterium longum D4", "NCBId": 216816},
    {"name": "Phocaeicola vulgatus", "NCBId": 821},
    {"name": "Escherichia coli str. K-12 substr. MG1655", "NCBId": 511145},
)


def _exp(name, description, recipient=None, medium="mZMB"):
    """One experiment as mGrowthDB serves it: one community strain, one compartment."""
    strains = [s for s in STRAINS if s["name"] == recipient] if recipient else []
    return {"name": name, "description": description, "communityStrains": strains,
            "compartments": [{"mediumName": medium}]}


def _spent(recipient_token, donor_phrase, sugar, recipient_name, extra=""):
    return _exp(f"{recipient_token}_in_X",
                f"{recipient_name.split(' =')[0]} was cultured in carbon-free mZMB and cell-free "
                f"supernatant of {donor_phrase} grown on {sugar} (ratio 1:1) with 3 replicates.{extra}",
                recipient=recipient_name)


def test_the_three_donors_of_this_study_resolve_to_its_own_strains():
    """Each donor is written differently from the strain record it belongs to, and needs its own route.

    Hand computed from the names above:
      * "Bifidobacterium bifidum JCM 1254" is the strain's whole name, so the name itself matches;
      * "Bacteroides thetaiotaomicron VPI-5482" is the strain "Bacteroides thetaiotaomicron Cato VIP 5482",
        whose designation disagrees (VPI-5482 against VIP 5482), so genus and species carry it;
      * "Bifidobacterium infantis ATCC 15697" is the strain "Bifidobacterium longum subsp. infantis ATCC
        15697 = JCM 1222 = DSM 20088", whose genus and species are Bifidobacterium longum, so only the
        designation ATCC 15697 reaches it.
    """
    cases = {
        "Bifidobacterium bifidum JCM 1254": (398514, "name"),
        "Bacteroides thetaiotaomicron VPI-5482": (226186, "genus and species"),
        "Bifidobacterium infantis ATCC 15697": (391904, "designation"),
    }
    for phrase, (taxon, route) in cases.items():
        design, reason = spent.read(_spent("I1", phrase, "lactose", "Bifidobacterium breve"), STRAINS)
        assert reason == "", phrase
        assert design.donor_taxon == taxon, phrase
        assert design.matched_by == route, phrase


def test_the_recipient_is_the_community_strain_and_the_carbon_source_is_read():
    """The recipient needs no matching: mGrowthDB records it as the experiment's single community strain.
    The sugar comes from the medium rule, which reads "grown on lactose" as the donor's carbon source."""
    design, reason = spent.read(
        _spent("ATCC15697", "Bifidobacterium bifidum JCM 1254", "lactose",
               "Bifidobacterium longum subsp. infantis ATCC 15697 = JCM 1222 = DSM 20088"), STRAINS)
    assert reason == ""
    assert design.recipient_taxon == 391904
    assert design.recipient == "Bifidobacterium longum subsp. infantis ATCC 15697 = JCM 1222 = DSM 20088"
    assert design.donor == "Bifidobacterium bifidum JCM 1254"
    assert design.carbon_source == "lactose"


def test_each_carbon_source_of_the_study_is_read_as_the_study_writes_it():
    """The five sugars, in the two forms the study uses: a bare name, and an amount with the abbreviation
    after it. The amount belongs to the medium's identity, so it is kept as written."""
    cases = {"lactose": "lactose",
             "1% (w/v) 2'-fucosyllactose (2'-FL)": "1% 2'-fucosyllactose",
             "1% (w/v) lacto-N-tetraose (LNT)": "1% lacto-n-tetraose",
             "1% (w/v) lacto-N-neotetraose (LNnT)": "1% lacto-n-neotetraose",
             "1% (w/v) 3'-sialyllactose (3'-SL)": "1% 3'-sialyllactose"}
    for written, expected in cases.items():
        design, reason = spent.read(
            _spent("I1", "Bifidobacterium bifidum JCM 1254", written, "Bifidobacterium breve"), STRAINS)
        assert reason == "", written
        assert design.carbon_source == expected, written


def test_an_organism_the_study_does_not_hold_is_refused_with_its_reason():
    """A donor nobody in the study matches derives nothing, and says which organism it could not place:
    the alternative is guessing a node the network has no curves for."""
    design, reason = spent.read(
        _spent("I1", "Lactiplantibacillus plantarum WCFS1", "lactose", "Bifidobacterium breve"), STRAINS)
    assert design is None
    assert "Lactiplantibacillus plantarum WCFS1" in reason
    # the sentence says what the tool did, not that the organism is absent: SMGDB00000022 holds three
    # of its members under their current names and the runs name the older ones (found in review)
    assert "no strain record of the study matches" in reason


def test_a_donor_that_matches_two_strains_of_the_study_is_refused():
    """A donor written as the bare species cannot be placed here: Bifidobacterium longum reaches M12 and
    D4, which are one node (216816), and also the subsp. infantis record (391904), which is another. Two
    nodes answer to it, and picking either would invent the design. Two strains of one node would not be
    ambiguous, since the arc would be the same either way."""
    design, reason = spent.read(
        _spent("I1", "Bifidobacterium longum", "lactose", "Bifidobacterium breve"), STRAINS)
    assert design is None
    assert "Bifidobacterium longum" in reason and "more than one strain" in reason


def test_a_recipient_in_its_own_supernatant_is_recognized():
    """The study grows every recipient in every donor's supernatant, its own included
    (JCM1254_in_JCM1254_LAC). That run measures the organism against itself, which Karoline placed on the
    diagonal of the interaction matrix and out of the arcs, so the reader marks it."""
    design, reason = spent.read(
        _spent("JCM1254", "Bifidobacterium bifidum JCM 1254", "lactose",
               "Bifidobacterium bifidum JCM 1254"), STRAINS)
    assert reason == ""
    assert design.self_run


def test_two_strains_of_one_species_are_the_same_node_and_so_also_a_self_run():
    """Less obvious than the run above, and the reason the mark is not just a name comparison: the
    derivation keys species by genus and species, so Bifidobacterium longum M12 grown in the supernatant of
    Bifidobacterium longum subsp. infantis ATCC 15697 is one node against itself, though the two strains
    carry different taxa (216816 and 391904)."""
    design, reason = spent.read(
        _spent("M12", "Bifidobacterium infantis ATCC 15697", "lactose", "Bifidobacterium longum M12"),
        STRAINS)
    assert reason == ""
    assert design.donor_taxon == 391904 and design.recipient_taxon == 216816
    assert design.self_run
    # and a recipient of another species in the same supernatant is not a self run
    other, _ = spent.read(
        _spent("I1", "Bifidobacterium infantis ATCC 15697", "lactose", "Bifidobacterium breve"), STRAINS)
    assert not other.self_run


def test_the_collection_time_is_unrecorded_until_a_study_states_one():
    """SMGDB00000024 states no collection time, in the study or in any of its 240 experiments, so the
    value says so rather than inventing one. Where a study does state a time or a growth phase, it is read:
    Karoline's own spent-media work is the reason the field is wanted."""
    design, _ = spent.read(
        _spent("I1", "Bifidobacterium bifidum JCM 1254", "lactose", "Bifidobacterium breve"), STRAINS)
    assert design.collection_time == spent.UNRECORDED
    stated = {" Supernatant was collected after 24 h.": "24 h",
              " The supernatant was harvested after 48 hours.": "48 hours",
              " Supernatant collected at 16h.": "16h",
              " Supernatant was collected in stationary phase.": "stationary phase",
              " Supernatant was collected at late exponential phase.": "late exponential phase"}
    for extra, expected in stated.items():
        design, reason = spent.read(
            _spent("I1", "Bifidobacterium bifidum JCM 1254", "lactose", "Bifidobacterium breve", extra),
            STRAINS)
        assert reason == "", extra
        assert design.collection_time == expected, extra


def test_an_experiment_that_is_not_a_spent_medium_run_is_not_read():
    """A monoculture of the same study, and a co-culture elsewhere, are not spent-medium runs: the reader
    says nothing about them rather than refusing them, so a caller can walk a whole study."""
    mono = _exp("MonoCulture_ATCC15697_LAC",
                "Bifidobacterium infantis ATCC 15697 was cultured in mZMB with 2% (w/v) lactose with 3 "
                "replicates.", recipient="Bifidobacterium breve")
    assert spent.read(mono, STRAINS) == (None, "")
    pair = _exp("At+Ct", "At and Ct grown on a minimal medium with 0.1% linoleic acid")
    assert spent.read(pair, STRAINS) == (None, "")


def test_the_strains_a_study_holds_are_collected_from_its_experiments():
    """The donor is matched against the whole study, not one experiment: each experiment holds only its
    own recipient, so the caller collects the study's strains first. One strain per experiment here, so
    three experiments give three strains, and a repeat is not counted twice."""
    experiments = [_exp("a", "", recipient="Bifidobacterium breve"),
                   _exp("b", "", recipient="Bifidobacterium longum M12"),
                   _exp("c", "", recipient="Bifidobacterium breve")]
    assert spent.strains_of(experiments) == ({"name": "Bifidobacterium breve", "NCBId": 1685},
                                             {"name": "Bifidobacterium longum M12", "NCBId": 216816})


# ---------------------------------------------------------------------------------------------------
# What a review of 2026-12-21 found in this reader, each pinned by the case that was wrong.
# ---------------------------------------------------------------------------------------------------

def test_every_wording_mgrowthdb_uses_for_a_spent_medium_is_read_as_one():
    """The design is one design whatever a study calls it, and two studies call it something else.

    SMGDB00000022 ("Growth of 10 OMM members in fresh mBHI and in spent media of other members") writes
    "spent medium of Bacteroides caecimuris I48 (ratio 1:1)" for 83 of its 93 experiments and
    SMGDB00000023 writes the same for 4; anchored on "supernatant of" alone, the reader saw none of them
    and the derivation told a reader of that study that it holds only monocultures. The phrasings here are
    quoted from the live records (`description` of I46_in_I48 and of 1F187-fed runs) and from this study.
    """
    donor = "Bacteroides caecimuris I48"
    sentences = (f"Clostridium innocuum I46 was cultured in fresh mBHI and spent medium of {donor} "
                 "(ratio 1:1) with 2 replicates.",
                 f"Clostridium innocuum I46 was cultured in fresh mBHI and spent media of {donor} "
                 "(ratio 1:1) with 2 replicates.",
                 f"X was cultured in carbon-free mZMB and cell-free supernatant of {donor} grown on "
                 "lactose (ratio 1:1) with 3 replicates.",
                 f"X was grown in conditioned medium of {donor} (ratio 1:1).",
                 f"X was grown in the culture filtrate of {donor} (ratio 1:1).")
    for sentence in sentences:
        assert spent.donor_phrase({"description": sentence}) == donor, sentence


def test_a_period_inside_a_strain_name_does_not_end_the_donor():
    """"subsp.", "sp." and "str." are parts of a name, and the clause ends at a period that is not.

    Measured against the live records: 18 strain names in mGrowthDB hold a period. With the clause ending
    at any period, "supernatant of Bifidobacterium longum subsp. infantis ATCC 15697" read as
    "Bifidobacterium longum subsp", which matched all four B. longum records of SMGDB00000024 and was
    refused as ambiguous, and "Bacteroides sp. 3_1_23" read as "Bacteroides sp", which matched nothing.
    """
    cases = {"Bifidobacterium longum subsp. infantis ATCC 15697 = JCM 1222 = DSM 20088":
             "X was grown in the cell-free supernatant of {} grown on lactose.",
             "Bacteroides sp. 3_1_23": "X was grown in the cell-free supernatant of {} grown on glucose.",
             "Comamonas testosteroni str. MWF001": "X was grown in spent medium of {} (ratio 1:1).",
             # and a period that ends the sentence still ends the donor
             "Bifidobacterium bifidum JCM 1254": "X was grown in the cell-free supernatant of {}."}
    for name, sentence in cases.items():
        assert spent.donor_phrase({"description": sentence.format(name)}) == name, name


def test_a_bracketed_genus_matches_the_same_name_without_the_brackets():
    """mGrowthDB writes a disputed genus in brackets in its strain records and not in its descriptions.

    SMGDB00000022's records hold "[Clostridium] innocuum" while its descriptions name "Clostridium
    innocuum I46", so 32 of its runs were refused with "no strain of the study is Clostridium innocuum
    I46" while that strain sat in the list.
    """
    strains = ({"name": "[Clostridium] innocuum", "NCBId": 1522},
               {"name": "Bacteroides caecimuris", "NCBId": 1796613})
    design, reason = spent.read(
        {"name": "I46_in_I48", "compartments": [{"mediumName": "mBHI"}],
         "description": "Clostridium innocuum I46 was cultured in fresh mBHI and spent medium of "
                        "Bacteroides caecimuris I48 (ratio 1:1) with 2 replicates.",
         "communityStrains": [{"name": "[Clostridium] innocuum", "NCBId": 1522}]}, strains)
    assert reason == ""
    assert design.donor_strain == "Bacteroides caecimuris"
    # and the recipient is the bracketed record itself, so a self run is still a self run
    assert spent.genus_species_of(design) == "clostridium innocuum"


def test_a_route_that_reaches_several_strains_falls_through_to_the_next():
    """The routes are ordered by how specific they are, not by what each one resolves.

    SMGDB00000013 holds four records sharing the designation MWF001, so "Comamonas testosteroni MWF001"
    was refused as ambiguous by the designation route although its genus and species place it uniquely.
    """
    strains = tuple({"name": f"{genus} str. MWF001", "NCBId": taxon} for genus, taxon in
                    (("Agrobacterium tumefaciens", 358), ("Comamonas testosteroni", 285),
                     ("Microbacterium saperdae", 1930), ("Ochrobactrum anthropi", 529)))
    found, how = spent._match("Comamonas testosteroni MWF001", strains)
    assert how == "genus and species" and [s["name"] for s in found] == ["Comamonas testosteroni str. MWF001"]
    # and where no route places exactly one, the ambiguous one is returned so `read` can name them
    found, how = spent._match("MWF001", strains)
    assert how == "designation" and len(found) == 4


def test_a_phrase_reaching_several_strain_records_is_refused_even_under_one_taxon_id():
    """The refusal counts matched RECORDS: SMGDB00000025 holds nine records under one taxon id.

    Counting distinct taxon ids let a phrase that reaches nine organisms pass and silently name the first
    of them as the donor. SMGDB00000024 has the same shape with three B. longum strains under 216816.
    """
    strains = tuple({"name": f"CD Strain {n}", "NCBId": 1496} for n in range(289, 298))
    design, reason = spent.read(
        {"name": "r_in_cd", "compartments": [{"mediumName": "mZMB"}],
         "description": "X was cultured in carbon-free mZMB and cell-free supernatant of CD Strain "
                        "grown on glucose (ratio 1:1).",
         "communityStrains": [{"name": "Bifidobacterium breve", "NCBId": 1685}]}, strains)
    assert design is None
    assert "matches more than one strain of the study" in reason
    assert "CD Strain 289" in reason and "CD Strain 297" in reason


def test_the_control_is_the_recipients_monoculture_on_the_same_carbon_source_and_base_medium():
    """`plain_controls` chooses the denominator of every spent-medium arc, and had no test of its own.

    Hand built from this study's shape: the run is Bifidobacterium breve in a supernatant made on
    lactose, in mZMB. The control has to be the same strain record, on lactose with or without its
    amount, not itself a spent-medium run, and in the same base medium: the spent medium is the plain one
    with its carbon gone and a supernatant added, so a different base carries the difference between two
    media into the ratio (SMGDB00000022 states its monocultures with and without mucin).
    """
    run = _spent("I1", "Bifidobacterium bifidum JCM 1254", "lactose", "Bifidobacterium breve")
    design, reason = spent.read(run, STRAINS)
    assert reason == ""
    good = _exp("MonoCulture_breve_LAC", "Bifidobacterium breve was cultured in mZMB with 2% (w/v) "
                "lactose with 3 replicates.", recipient="Bifidobacterium breve")
    other_sugar = _exp("MonoCulture_breve_2FL", "Bifidobacterium breve was cultured in mZMB with 2% (w/v) "
                       "2'-fucosyllactose with 3 replicates.", recipient="Bifidobacterium breve")
    other_strain = _exp("MonoCulture_M12_LAC", "Bifidobacterium longum M12 was cultured in mZMB with 2% "
                        "(w/v) lactose with 3 replicates.", recipient="Bifidobacterium longum M12")
    other_base = _exp("MonoCulture_breve_LAC_WC", "Bifidobacterium breve was cultured in WC with 2% (w/v) "
                      "lactose with 3 replicates.", recipient="Bifidobacterium breve", medium="WC")
    another_run = _spent("I2", "Bacteroides thetaiotaomicron VPI-5482", "lactose", "Bifidobacterium breve")
    # and a CO-CULTURE of the recipient on the same carbon source in the same medium is not the plain
    # medium: the method sentence and the report both say the control is the recipient alone, and with
    # this experiment in the list the denominator would be its growth beside a live partner. The
    # single-strain rule was the one property of this function no test stated (found in review,
    # 2026-12-21, by a mutation that took the rule out and passed).
    co_culture = {"name": "CoCulture_breve_vulgatus_LAC", "compartments": [{"mediumName": "mZMB"}],
                  "description": "Bifidobacterium breve was co-cultured with Phocaeicola vulgatus in mZMB "
                                 "with 2% (w/v) lactose with 3 replicates.",
                  "communityStrains": [{"name": "Bifidobacterium breve", "NCBId": 1685},
                                       {"name": "Phocaeicola vulgatus", "NCBId": 821}]}
    found = spent.plain_controls(design, [good, other_sugar, other_strain, other_base, another_run, run,
                                          co_culture])
    assert [e["name"] for e in found] == ["MonoCulture_breve_LAC"]


def test_a_sibling_strain_of_one_taxon_is_not_the_control():
    """The control is the recipient's own STRAIN RECORD, which two strains of one taxon make load bearing.

    SMGDB00000024 holds Bifidobacterium longum M12 and D4 under taxon 216816, so they are one node of the
    network and the taxon says they are the same organism; the name is what separates them. Matching by
    the taxon alone gave the run both monocultures, and a measured arc of +1.00 (the supernatant doubled
    the recipient) became 0.00, with a sibling strain's growth reported as the medium's effect. Hand
    computed: M12's monoculture and D4's are both controls under the taxon rule, only M12's under this one.
    """
    run = _spent("M12", "Bifidobacterium bifidum JCM 1254", "lactose", "Bifidobacterium longum M12")
    design, reason = spent.read(run, STRAINS)
    assert reason == "" and design.recipient == "Bifidobacterium longum M12"
    mine = _exp("MonoCulture_M12_LAC", "Bifidobacterium longum M12 was cultured in mZMB with 2% (w/v) "
                "lactose with 3 replicates.", recipient="Bifidobacterium longum M12")
    sibling = _exp("MonoCulture_D4_LAC", "Bifidobacterium longum D4 was cultured in mZMB with 2% (w/v) "
                   "lactose with 3 replicates.", recipient="Bifidobacterium longum D4")
    assert sibling["communityStrains"][0]["NCBId"] == mine["communityStrains"][0]["NCBId"] == 216816
    assert [e["name"] for e in spent.plain_controls(design, [mine, sibling])] == ["MonoCulture_M12_LAC"]


def test_what_counts_as_a_collection_time_and_what_the_field_says_when_nothing_does():
    """A time the tool cannot read is `unrecorded`, and nothing about the recipient is a collection time.

    A fallback returning the clause's own words was tried and taken out the same day: the clause may start
    at the donor phrase's own wording, so it returned "of Bifidobacterium bifidum JCM 1254 grown on
    lactose, filtered through a 0" and the report printed that as when the supernatant was collected; it
    also handed back a sampling-interval clause as free text, undoing the guard below. Every case is hand
    written, since no study in mGrowthDB states a time at all.
    """
    def when(extra):
        return spent.collection_time({"description":
            "X was cultured in carbon-free mZMB and cell-free supernatant of Bifidobacterium bifidum JCM "
            "1254 grown on lactose (ratio 1:1)." + extra})
    assert when(" The supernatant was collected after 24 h.") == "24 h"
    assert when(" The supernatant was collected after 2 weeks.") == "2 weeks"
    # a clause whose time this cannot read says `unrecorded`, which is what the field means: the study
    # says nothing this tool can turn into a collection time
    assert when(" The supernatant was collected at an OD600 of 1.0.") == spent.UNRECORDED
    # the wording the study uses is the donor's own, not "supernatant" alone: a study that writes "spent
    # medium of" throughout could state no collection time at all, and the report then said the study
    # records none "for the supernatant" (found in review, 2026-12-21)
    assert spent.collection_time({"description":
        "Akkermansia muciniphila YL44 was cultured in fresh mBHI and spent medium of Bacteroides "
        "caecimuris I48 (ratio 1:1). The spent medium was collected after 24 h."}) == "24 h"
    # and a sentence that opens with the wording capitalized is read, not raised over
    assert spent.collection_time({"description":
        "X was cultured in cell-free supernatant of Y grown on lactose (ratio 1:1). Supernatant was "
        "harvested after 16 h."}) == "16 h"
    # and nothing about the recipient's own readings is a collection time: neither the interval nor the
    # times themselves, which are two separate guards, so each has its own case here
    assert when(" OD was sampled at 3 h intervals for 48 h.") == spent.UNRECORDED
    assert spent.collection_time({"description":
        "X was cultured in carbon-free mZMB and cell-free supernatant of Bifidobacterium bifidum JCM "
        "1254, and OD was sampled at 6 h and 24 h"}) == spent.UNRECORDED
    # an interval is not a time either: "harvested at 3 h intervals" is several collections, so no single
    # time is claimed, by this route or by any other
    assert when(" The supernatant was harvested at 3 h intervals.") == spent.UNRECORDED
    # nor is a reading of the recipient's own curve, whatever verb the study puts on it: "taken" was in
    # the verb list for one day, which read "OD600 readings were taken at 48 h" as the harvest time
    assert when(" OD600 readings were taken at 48 h.") == spent.UNRECORDED
    assert spent.collection_time({"description":
        "X was cultured in cell-free supernatant of Y grown on lactose and OD600 readings were taken at "
        "48 h"}) == spent.UNRECORDED
    assert when("") == spent.UNRECORDED


def test_a_run_whose_two_records_disagree_about_who_grew_is_refused():
    """mGrowthDB names the organism twice: in the description and in `communityStrains`.

    In SMGDB00000024 two runs disagree. `VPI5482_in_JCM1254_LNnT` describes Bacteroides thetaiotaomicron
    VPI-5482 growing in B. bifidum JCM 1254's supernatant and records B. longum subsp. infantis ATCC 15697
    as its one community strain, so the arc went out as if ATCC 15697 had grown there, beside an arc of
    the same pair, medium and direction with a contradictory strength (found in review, 2026-12-21). Data
    are corrected in mGrowthDB and never here, so the run is refused and the reason names both records.
    """
    strains = ({"name": "Bifidobacterium bifidum JCM 1254", "NCBId": 398514},
               {"name": "Bacteroides thetaiotaomicron VPI-5482", "NCBId": 818},
               {"name": "Bifidobacterium longum subsp. infantis ATCC 15697", "NCBId": 391904})
    description = ("Bacteroides thetaiotaomicron VPI-5482 was cultured in carbon-free mZMB and cell-free "
                   "supernatant of Bifidobacterium bifidum JCM 1254 grown on 1% (w/v) "
                   "lacto-N-neotetraose (ratio 1:1) with 3 replicates.")
    design, reason = spent.read({"name": "VPI5482_in_JCM1254_LNnT", "description": description,
                                 "communityStrains": [strains[2]]}, strains)
    assert design is None
    assert "Bacteroides thetaiotaomicron VPI-5482 was grown" in reason
    assert "Bifidobacterium longum subsp. infantis ATCC 15697 as the organism of this run" in reason
    assert "disagree" in reason
    # and the same run, recorded the way the rest of the study records it, is read
    design, reason = spent.read({"name": "VPI5482_in_JCM1254_LNnT", "description": description,
                                 "communityStrains": [strains[1]]}, strains)
    assert reason == "" and design.recipient == "Bacteroides thetaiotaomicron VPI-5482"
    assert design.donor_strain == "Bifidobacterium bifidum JCM 1254"
    # A PERIOD INSIDE THE NAME ends no clause here either, as it ends none in the donor phrase: the rule
    # was pinned for the donor and not for the organism that grew, so a description naming
    # "Bifidobacterium longum subsp. infantis ATCC 15697" -- one of this study's own records -- read as
    # naming nobody and the disagreement went unseen (found in review, 2026-12-22)
    subsp = description.replace("Bacteroides thetaiotaomicron VPI-5482",
                                "Bifidobacterium longum subsp. infantis ATCC 15697")
    assert spent.recipient_phrase({"description": subsp}) == \
        "Bifidobacterium longum subsp. infantis ATCC 15697"
    design, reason = spent.read({"name": "ATCC15697_in_JCM1254_LNnT", "description": subsp,
                                 "communityStrains": [strains[1]]}, strains)
    assert design is None and "disagree" in reason, reason
    # and every verb mGrowthDB writes for it, not only the one this study happens to use: the donor reader
    # is tested on "was grown in conditioned medium of", so a reader of only "cultured" would see no
    # subject at all on such a study (found in review, 2026-12-22)
    for verb in ("cultured", "grown", "cultivated", "incubated"):
        said = description.replace("was cultured in", f"was {verb} in")
        assert spent.recipient_phrase({"description": said}) == \
            "Bacteroides thetaiotaomicron VPI-5482", verb
        _design, why = spent.read({"name": "VPI5482_in_JCM1254_LNnT", "description": said,
                                   "communityStrains": [strains[2]]}, strains)
        assert "disagree" in why, (verb, why)
    # `was inoculated into` is in the verb list too, since a verb outside it skipped the whole check and
    # let a run go out under a third organism's name (found in review, 2026-12-22), so this description's
    # own subject is read and no guard is needed for it
    assert spent.recipient_phrase({"description": "Bacteroides thetaiotaomicron VPI-5482 was inoculated "
                                   "into cell-free supernatant of Bifidobacterium bifidum JCM 1254, with "
                                   "3 replicates."}) == "Bacteroides thetaiotaomicron VPI-5482"
    # A CLAUSE ABOUT THE DONOR is no disagreement: where the description's only readable subject stands
    # AFTER the wording for the medium, it is the donor's own preculture, and the refusal then said the
    # donor grew in its own supernatant AND that the two records disagree (found in review, 2026-12-22)
    preculture = ("Cell-free supernatant of Bifidobacterium bifidum JCM 1254 was mixed 1:1 with carbon-free "
                  "mZMB, Bifidobacterium bifidum JCM 1254 was grown on 1% lacto-N-neotetraose for 24 h "
                  "beforehand, with 3 replicates.")
    assert spent.recipient_phrase({"description": preculture}) == "Bifidobacterium bifidum JCM 1254"
    design, reason = spent.read({"name": "VPI5482_in_JCM1254_LNnT", "description": preculture,
                                 "communityStrains": [strains[1]]}, strains)
    assert reason == "" and design is not None, reason
    assert design.recipient == "Bacteroides thetaiotaomicron VPI-5482"
    # and by SPECIES, not only by the donor's own strain name: `_match` resolves a bare species to every
    # record of it, so this clause gave a superset of the donor, the guard did not fire, and the run was
    # refused with the very sentence the guard exists to remove. Study 24 holds four Bifidobacterium
    # longum records, so a species-level preculture clause is its own data's shape (found in review,
    # 2026-12-22).
    by_species = preculture.replace("Bifidobacterium bifidum JCM 1254 was grown",
                                    "Bifidobacterium bifidum was grown")
    two_records = (*strains, {"name": "Bifidobacterium bifidum DSM 20456", "NCBId": 398514})
    design, reason = spent.read({"name": "VPI5482_in_JCM1254_LNnT", "description": by_species,
                                 "communityStrains": [strains[1]]}, two_records)
    assert reason == "" and design is not None, reason
    assert design.recipient == "Bacteroides thetaiotaomicron VPI-5482"
    # and the guard still fires where the subject is a THIRD record, which is the disagreement it is for
    third = preculture.replace("mZMB, Bifidobacterium bifidum JCM 1254 was grown",
                               "mZMB, Bifidobacterium longum subsp. infantis ATCC 15697 was grown")
    assert third != preculture
    _design, why = spent.read({"name": "VPI5482_in_JCM1254_LNnT", "description": third,
                               "communityStrains": [strains[1]]}, strains)
    assert "disagree" in why, why


def test_a_period_after_a_names_abbreviation_does_not_end_the_clause_whatever_follows_it():
    """The rule was written as "a lowercase letter or a digit follows", under a case-insensitive pattern.

    So `[a-z0-9]` matched the capital of the NEXT sentence and "supernatant of B. longum subsp. infantis
    ATCC 15697. The cells were harvested after 72 h." read as one donor name -- the failure the rule
    exists to prevent, the other way round (found in review, 2026-12-22). Making the test case-sensitive
    then cut "Comamonas testosteroni str. MWF001" at "str", so the abbreviations a name writes are named.
    """
    def donor(text):
        return spent.donor_phrase({"description": text})

    assert donor("X in the spent medium of Comamonas testosteroni str. MWF001.") == \
        "Comamonas testosteroni str. MWF001"
    assert donor("X in supernatant of Bacteroides sp. 3_1_23 grown on lactose.") == "Bacteroides sp. 3_1_23"
    assert donor("X in the spent medium of Bifidobacterium longum subsp. infantis ATCC 15697.") == \
        "Bifidobacterium longum subsp. infantis ATCC 15697"
    # and a sentence that follows is a sentence, not more of the name
    assert donor("X was cultured in the cell-free supernatant of Bifidobacterium longum subsp. infantis "
                 "ATCC 15697. The cells were harvested after 72 h.") == \
        "Bifidobacterium longum subsp. infantis ATCC 15697"
    assert donor("X was grown in the cell-free supernatant of Bifidobacterium bifidum JCM 1254. The cells "
                 "were harvested after 72 h.") == "Bifidobacterium bifidum JCM 1254"


def test_a_collection_time_survives_a_period_inside_the_donor_name():
    """`DONOR` was taught that a period inside a name ends no clause; the collection clause was not.

    "supernatant of Bifidobacterium longum subsp. infantis ATCC 15697 ... collected after 24 h" read as
    two sentences, so the time was lost and the report said the study records none -- the false sentence
    this field exists to avoid, for the very donors the one spent-media study holds (found in review,
    2026-12-22).
    """
    def when(donor, clause):
        return spent.collection_time({"description": f"X was cultured in carbon-free mZMB and cell-free "
                                                     f"supernatant of {donor} grown on lactose, {clause} "
                                                     f"(ratio 1:1)."})
    assert when("Bifidobacterium bifidum JCM 1254", "collected after 24 h") == "24 h"   # the control
    assert when("Bifidobacterium longum subsp. infantis ATCC 15697", "collected after 24 h") == "24 h"
    assert when("Escherichia coli str. K-12 substr. MG1655", "harvested in late stationary phase") == \
        "late stationary phase"
    assert when("Bacteroides sp. 3_1_23", "collected at 18 hours") == "18 hours"
    # and a sentence of its own is still not a harvest of the medium, whatever verb it uses: the clause
    # has to be about the supernatant, in the sentence that names it
    assert spent.collection_time({"description": "X was cultured in cell-free supernatant of "
                                                 "Bifidobacterium longum subsp. infantis ATCC 15697. The "
                                                 "recipient was sampled after 24 h."}) == spent.UNRECORDED
    assert spent.collection_time({"description": "X was grown in the cell-free supernatant of "
                                                 "Bifidobacterium bifidum JCM 1254. The cells were "
                                                 "harvested after 72 h."}) == spent.UNRECORDED
    assert spent.collection_time({"description": "X was grown in the cell-free supernatant of "
                                                 "Bifidobacterium longum subsp. infantis ATCC 15697. The "
                                                 "cells were harvested after 72 h."}) == spent.UNRECORDED


def test_the_organism_that_grew_is_read_up_to_the_first_comma():
    """The subject ends where the clause ends, as the donor phrase does.

    "Unlike ATCC 15697, Bifidobacterium longum M12 was grown in ..." read the whole opening as the
    organism that grew, placed it on ATCC 15697's record, and then refused a sound run with a sentence
    naming M12 on both sides of a disagreement (found in review, 2026-12-22). No description in
    mGrowthDB opens this way today.
    """
    strains = ({"name": "Bifidobacterium bifidum JCM 1254", "NCBId": 398514},
               {"name": "Bifidobacterium longum M12", "NCBId": 216816},
               {"name": "Bifidobacterium longum subsp. infantis ATCC 15697", "NCBId": 391904})
    tail = ("was grown in carbon-free mZMB and cell-free supernatant of Bifidobacterium bifidum JCM 1254 "
            "grown on lactose (ratio 1:1) with 3 replicates.")
    plain = {"name": "M12_in_JCM1254_LAC", "description": f"Bifidobacterium longum M12 {tail}",
             "communityStrains": [strains[1]]}
    design, reason = spent.read(plain, strains)                       # the control: the run as it stands
    assert reason == "" and design.recipient == "Bifidobacterium longum M12"
    with_clause = dict(plain, description=f"Unlike ATCC 15697, Bifidobacterium longum M12 {tail}")
    assert spent.recipient_phrase(with_clause) == "Bifidobacterium longum M12"
    design, reason = spent.read(with_clause, strains)
    assert reason == "", reason
    assert design.recipient == "Bifidobacterium longum M12"


def test_a_description_naming_several_records_is_still_checked_against_the_one_recorded():
    """The cross-check fires on what the description's organism could be, not only on a single match.

    A bare "Bifidobacterium longum" resolves to all four B. longum records of SMGDB00000024, so a rule
    that asked for exactly one match let a run through whose own record is in none of them, and the arc
    went out under that record's name (found in review, 2026-12-22).
    """
    strains = ({"name": "Bifidobacterium bifidum JCM 1254", "NCBId": 398514},
               {"name": "Bifidobacterium longum M12", "NCBId": 216816},
               {"name": "Bifidobacterium longum D4", "NCBId": 216816},
               {"name": "Bacteroides thetaiotaomicron VPI-5482", "NCBId": 818})
    description = ("Bifidobacterium longum was cultured in carbon-free mZMB and cell-free supernatant of "
                   "Bifidobacterium bifidum JCM 1254 grown on lactose (ratio 1:1).")
    exp = {"name": "longum_in_JCM1254_LAC", "description": description}
    # the control: recorded as one of the organisms the description can mean, the run is read
    design, reason = spent.read(dict(exp, communityStrains=[strains[2]]), strains)
    assert reason == "" and design.recipient == "Bifidobacterium longum D4"
    # recorded as an organism the description cannot mean, it is refused and the reason names both
    design, reason = spent.read(dict(exp, communityStrains=[strains[3]]), strains)
    assert design is None
    assert "Bifidobacterium longum was grown" in reason
    assert "Bacteroides thetaiotaomicron VPI-5482 as the organism of this run" in reason
    # and a description whose organism matches NO record is a rename, not a disagreement: the donor rule
    # decides, as it did before this check existed
    renamed = dict(exp, description=description.replace("Bifidobacterium longum was",
                                                        "Lactobacillus reuteri DSM 20016 was"),
                   communityStrains=[strains[1]])
    design, reason = spent.read(renamed, strains)
    assert reason == "" and design.recipient == "Bifidobacterium longum M12"


def test_two_unidentified_species_of_one_genus_are_not_one_organism():
    """`genus_species` keeps two words, so "Bacteroides sp. 3_1_23" and "Bacteroides sp. 2_1_22" both read
    as "bacteroides sp." SMGDB00000010 holds both records, under taxon ids of their own, and reading them
    as one organism dropped the run as the diagonal of the matrix with a line naming two organisms (found
    in review, 2026-12-21). The donor's period is what makes those names readable at all."""
    strains = ({"name": "Bacteroides sp. 3_1_23", "NCBId": 457390},
               {"name": "Bacteroides sp. 2_1_22", "NCBId": 469588})
    design, reason = spent.read(
        {"name": "2_1_22_in_3_1_23", "communityStrains": [strains[1]],
         "description": "Bacteroides sp. 2_1_22 was cultured in spent medium of Bacteroides sp. 3_1_23 "
                        "(ratio 1:1) with 3 replicates."}, strains)
    assert reason == "" and design.donor_strain == "Bacteroides sp. 3_1_23"
    assert not design.self_run, "two species of one genus, two nodes, one arc between them"
    # and a strain in its own spent medium is still the diagonal
    own, reason = spent.read(
        {"name": "3_1_23_in_3_1_23", "communityStrains": [strains[0]],
         "description": "Bacteroides sp. 3_1_23 was cultured in spent medium of Bacteroides sp. 3_1_23 "
                        "(ratio 1:1) with 3 replicates."}, strains)
    assert reason == "" and own.self_run


def test_a_designation_the_study_writes_as_one_token_reaches_its_strain():
    """SMGDB00000023 writes its donors as bare designations, "spent medium of 1F187", and holds the record
    `Vibrio tasmaniensis 1F-187`. Two letters were required before the digits, so two of that study's four
    spent runs told the user "no strain of the study is 1F187" with the strain in the list (found in
    review, 2026-12-21)."""
    strains = ({"name": "Vibrio cyclitrophicus ZF270", "NCBId": 1134433},
               {"name": "Vibrio tasmaniensis 1F-187", "NCBId": 212663},
               {"name": "Ruegeria sp. A3M17", "NCBId": 1288004})
    for donor, record in (("1F187", "Vibrio tasmaniensis 1F-187"), ("A3M17", "Ruegeria sp. A3M17")):
        design, reason = spent.read(
            {"name": f"ZF270_in_{donor}", "communityStrains": [strains[0]],
             "description": f"Vibrio cyclitrophicus ZF270 was cultured in spent medium of {donor} "
                            "(TR + digested alginate) with 6 replicates."}, strains)
        assert reason == "", reason
        assert design.donor_strain == record and design.matched_by == "designation"
    # one letter beside one number is still not a designation, or "D4" would reach any record holding a 4
    assert spent._designations("Bifidobacterium longum D4") == set()


def test_the_donor_ends_at_a_list_separator_as_its_rule_says():
    """The rule has always said the donor ends at "grown on", a bracket, a list separator or the end of
    the sentence, and no pattern said so for the comma, so a clause after the name was read as part of it
    and the run was refused by its own name (found in review, 2026-12-21)."""
    assert spent.donor_phrase({"description":
        "Akkermansia muciniphila YL44 was cultured in conditioned medium of Bacteroides caecimuris I48, "
        "harvested in late stationary phase."}) == "Bacteroides caecimuris I48"
    # and a name holding a period still comes back whole
    assert spent.donor_phrase({"description":
        "X was cultured in cell-free supernatant of Bifidobacterium longum subsp. infantis ATCC 15697 "
        "grown on lactose."}) == "Bifidobacterium longum subsp. infantis ATCC 15697"


def test_a_spent_medium_run_grows_exactly_one_organism():
    """Two organisms in the vessel is a co-culture in a supernatant, which this design does not describe:
    the arc's "without" side is one organism in the plain medium, so a second organism in the "with" side
    would make the pair incomparable. The refusal was asserted nowhere (found in review, 2026-12-22)."""
    strains = ({"name": "Bifidobacterium bifidum JCM 1254", "NCBId": 398514},
               {"name": "Bifidobacterium longum M12", "NCBId": 216816},
               {"name": "Bacteroides thetaiotaomicron VPI-5482", "NCBId": 818})
    description = ("Bifidobacterium longum M12 was cultured in carbon-free mZMB and cell-free supernatant "
                   "of Bifidobacterium bifidum JCM 1254 grown on lactose (ratio 1:1).")
    exp = {"name": "M12_in_JCM1254_LAC", "description": description}
    design, why = spent.read(dict(exp, communityStrains=[strains[1]]), strains)   # the control: one grew
    assert why == "" and design.recipient == "Bifidobacterium longum M12"
    design, why = spent.read(dict(exp, communityStrains=[strains[1], strains[2]]), strains)
    assert design is None and why, why


def test_a_period_ends_the_donor_clause_unless_a_name_writes_it():
    """Three spellings of this rule each let a clause run into the next sentence, and mGrowthDB already
    writes the shape: SMGDB00000016's EMGDB000000237 has "...a total volume of 4.8 mL. 200 uL of sample
    for flow cytometry...", a sentence break before a digit (all found in review, 2026-12-22)."""
    def donor(text):
        return spent.donor_phrase({"description": text})

    # what a name writes: a genus initial, an epithet, a designation after an abbreviation, a version
    assert donor("X in spent medium of B. caecimuris I48, taken off it.") == "B. caecimuris I48"
    assert donor("X in spent medium of Comamonas testosteroni str. MWF001.") == \
        "Comamonas testosteroni str. MWF001"
    assert donor("X in spent medium of Escherichia coli str. K-12 substr. MG1655.") == \
        "Escherichia coli str. K-12 substr. MG1655"
    assert donor("X in spent medium of Bacteroides sp. 3_1_23 grown on lactose.") == \
        "Bacteroides sp. 3_1_23"
    assert donor("X in spent medium of Rhodobacter sphaeroides 2.4.1 grown on lactose.") == \
        "Rhodobacter sphaeroides 2.4.1"
    # and what ends the clause: the next sentence, whether it opens with a capital, a count or a gene
    assert donor("X in spent medium of Bifidobacterium longum subsp. infantis ATCC 15697. The cells were "
                 "harvested after 72 h.") == "Bifidobacterium longum subsp. infantis ATCC 15697"
    assert donor("X in spent medium of Bacteroides caecimuris I48. 16S rRNA gene sequencing confirmed the "
                 "purity of both cultures.") == "Bacteroides caecimuris I48"
    assert donor("X in spent medium of Bacteroides caecimuris I48. 200 uL of sample was removed at 24 h.") \
        == "Bacteroides caecimuris I48"
    # a word merely ENDING in one of the abbreviations is not one: "cultivar" ends in "var"
    assert donor("X in spent medium of B. caecimuris I48 from the cultivar. Growth was monitored by "
                 "OD600.") == "B. caecimuris I48 from the cultivar"
    assert donor("X in spent medium of B. caecimuris I48 from the cultivar. 200 uL of sample was removed "
                 "at 24 h.") == "B. caecimuris I48 from the cultivar"
    # and "sp." can END a name, where what follows it is the next sentence and not an epithet
    assert donor("Vibrio cyclitrophicus ZF270 was cultured in spent medium of Ruegeria sp. Growth was "
                 "monitored with optical density with 3 replicates.") == "Ruegeria sp"


def test_a_collection_time_is_read_from_the_collect_verb_s_own_clause():
    """After the verb the clause ends at a comma too: "spent medium of X, filtered through a 0.22 um
    membrane, and its growth was monitored by optical density at 24 h" reported the RECIPIENT's reading
    time as the medium's, in one sentence and with a verb from the list, which the sentence rule cannot
    catch (found in review, 2026-12-22). It is the same claim the "sampled"/"taken" guard is for."""
    def when(text):
        return spent.collection_time({"description": text})

    assert when("X was cultured in fresh mBHI and spent medium of Bacteroides caecimuris I48, filtered "
                "through a 0.22 um membrane, and its growth was monitored by optical density at 24 h "
                "with 2 replicates.") == "unrecorded"
    assert when("X in spent medium of B. caecimuris I48 in a 24 deep-well plate with a total volume of "
                "4.8 mL. 200 uL of sample for flow cytometry counts was removed at 24 h.") == "unrecorded"
    assert when("X in spent medium of B. caecimuris I48 from the cultivar. Cells were harvested at "
                "24 h.") == "unrecorded"
    # the digit-opening sentence, which the donor rule's own test uses and this one did not: the capital
    # C above is refused by `_EPITHET` whichever way the word boundary on the abbreviations goes, so it
    # left that boundary untested here (found in review, 2026-12-22)
    assert when("X in spent medium of B. caecimuris I48 from the cultivar. 200 uL of sample was removed "
                "at 24 h.") == "unrecorded"
    # BEFORE the verb a comma was allowed, which left the same false reading open the other way round:
    # the recipient's own counting time, in one sentence, with a verb from the list and a new subject
    # between the medium and the verb (found in review, 2026-12-22)
    assert when("X was cultured in fresh mBHI and spent medium of Bacteroides caecimuris I48, and the "
                "cells of the recipient were harvested for counting at 24 h with 2 replicates.") == \
        "unrecorded"
    assert when("X in spent medium of B. caecimuris I48 (ratio 1:1), and the recipient was removed from "
                "the plate at 24 h.") == "unrecorded"
    # and the participle attached to the medium still reads, which is the one comma this allows
    assert when("X in the spent medium of B. caecimuris I48, which was collected during late stationary "
                "phase.") == "late stationary phase"
    assert when("X in the spent medium of B. caecimuris I48, and then filtered at 24 h.") == "24 h"
    # the controls: a time in the verb's own clause is read, across a name's period included
    assert when("X in cell-free supernatant of Bifidobacterium longum subsp. infantis ATCC 15697 grown on "
                "lactose, collected after 24 h (ratio 1:1).") == "24 h"
    assert when("X in the spent medium of Escherichia coli str. K-12, harvested in late stationary "
                "phase.") == "late stationary phase"


def test_every_abbreviation_a_name_writes_is_tested_and_both_copies_of_the_list_are_one_list():
    """`_ABBREV` and the lookbehinds of `_NOT_A_NAME_DOT` were two hand-written copies of one list, and
    where they disagree the terminator is blocked while the body refuses the character, so `DONOR`
    matches nothing at all: dropping `subsp`, `spp`, `bv` or `pv` from one copy left the whole suite
    green while cutting the donor off at the abbreviation -- `subsp.` being the one the live spent-media
    study writes (found in review, 2026-12-22). The entries were reachable only with a capitalized or
    numeric designation, and every assertion used a lowercase epithet, which the first branch of
    `_IN_NAME_DOT` handles without the list at all. One assertion per entry, each with a designation.
    """
    def donor(text):
        return spent.donor_phrase({"description": text})

    # named here and not read from the module: a loop over `_ABBREVS` alone tests whatever the list
    # happens to hold, so deleting an entry passed by not being tested (found while checking this test)
    assert set(spent._ABBREVS) == {"serovar", "biovar", "subsp", "substr", "spp", "str", "var", "sp",
                                   "bv", "pv"}
    for abbrev in ("serovar", "biovar", "subsp", "substr", "spp", "str", "var", "sp", "bv", "pv"):
        name = f"Genus species {abbrev}. MWF001"
        assert donor(f"X in the spent medium of {name} grown on lactose.") == name, abbrev
        # and the numeric designation, which `_EPITHET`'s bare-digit alternative is for: without it
        # "bv. 1" came out as "Brucella melitensis bv" with the suite green (same review)
        numeric = f"Genus species {abbrev}. 1"
        assert donor(f"X in the spent medium of {numeric} grown on lactose.") == numeric, abbrev
    # the two copies are one list, so they cannot drift apart again
    for abbrev in ("serovar", "biovar", "subsp", "substr", "spp", "str", "var", "sp", "bv", "pv"):
        assert rf"(?<!\b{abbrev})" in spent._NOT_A_NAME_DOT, abbrev
    assert spent._NOT_A_NAME_DOT.count("(?<!") == len(spent._ABBREVS)
    # and a word that merely ENDS in one of them is not one: "cultivar" holds "var", and a period after
    # it ends the clause, which is what the word boundary is for
    assert donor("X in the spent medium of B. caecimuris I48 from the cultivar. 200 uL was removed.") == \
        "B. caecimuris I48 from the cultivar"


def test_a_name_s_designation_must_be_followed_by_what_a_name_is_followed_by():
    """mGrowthDB breaks a sentence before a digit, and "spent medium of Ruegeria sp. 1F187 cells were
    removed by filtration" read the next sentence into the name and then matched its designation to
    ANOTHER study's record: the arc said Vibrio tasmaniensis 1F-187 fed the recipient where the
    description says Ruegeria, which is a confident wrong answer and not a refusal. The same shape with
    "OD600", mGrowthDB's own word for what it measures, was not even caught by the no-record refusal
    (found in review, 2026-12-22). Both are study 23's own vocabulary: it writes `Ruegeria sp. A3M17`
    and `1F187` in its live descriptions."""
    def donor(text):
        return spent.donor_phrase({"description": text})

    assert donor("Vibrio cyclitrophicus ZF270 was cultured in spent medium of Ruegeria sp. 1F187 cells "
                 "were removed by filtration.") == "Ruegeria sp"
    assert donor("X was cultured in spent medium of Ruegeria sp. OD600 was recorded every 30 min.") == \
        "Ruegeria sp"
    # and every shape where the designation IS the name's own: a separator, the end, "grown on", a
    # replicate count, another abbreviation, or the "=" of an equivalent-name list
    assert donor("X in spent medium of Ruegeria sp. A3M17 (MB + polymeric alginate).") == \
        "Ruegeria sp. A3M17"
    assert donor("X in the spent medium of Comamonas testosteroni str. MWF001.") == \
        "Comamonas testosteroni str. MWF001"
    assert donor("X in the spent medium of Escherichia coli str. K-12 substr. MG1655 grown on lactose.") \
        == "Escherichia coli str. K-12 substr. MG1655"
    assert donor("X in the spent medium of Genus species sp. MWF001 with 3 replicates.") == \
        "Genus species sp. MWF001"
    assert donor("X in the spent medium of Brucella abortus biovar. 1 (ratio 1:1).") == \
        "Brucella abortus biovar. 1"
    # a lowercase epithet needs no such test, since no sentence begins with one
    assert donor("X in cell-free supernatant of Bifidobacterium longum subsp. infantis ATCC 15697 grown "
                 "on lactose.") == "Bifidobacterium longum subsp. infantis ATCC 15697"


def test_a_collection_time_is_not_read_across_a_new_subject_or_from_the_recipient_s_own_supernatant():
    """The comma rule closed only the comma'd form of the false reading. The same claim with no comma
    anywhere -- a live description with one clause added -- still reported the recipient's counting time
    as the supernatant's collection time, and a second mention of the word ("and its own supernatant was
    removed for metabolomics at 48 h") gave the anchor a clause of the recipient's with no break in it at
    all (found in review, 2026-12-22)."""
    def when(text):
        return spent.collection_time({"description": text})

    assert when("Clostridium innocuum I46 was cultured in fresh mBHI and spent medium of Bacteroides "
                "caecimuris I48 (ratio 1:1) and cells were harvested for counting at 24 h.") == \
        "unrecorded"
    assert when("X in spent medium of B. caecimuris I48 (ratio 1:1) with 2 replicates and the plates "
                "were filtered in stationary phase.") == "unrecorded"
    assert when("X in cell-free supernatant of Bifidobacterium bifidum JCM 1254 grown on lactose (ratio "
                "1:1) and its own supernatant was removed for metabolomics at 48 h.") == "unrecorded"
    # and the shapes a study states a time in, which are what the field exists for, still read: a
    # sentence of its own, a participle on the medium, and a connector after the break
    assert when("X in cell-free supernatant of Y grown on lactose (ratio 1:1) with 3 replicates. "
                "Supernatant was collected after 24 h.") == "24 h"
    assert when("X in cell-free supernatant of Y grown on lactose. The supernatant was harvested after "
                "48 hours.") == "48 hours"
    assert when("X in the spent medium of B. caecimuris I48, and then filtered at 24 h.") == "24 h"
    assert when("X in the spent medium of B. caecimuris I48 harvested at 48 h, with 3 replicates.") == \
        "48 h"


def test_a_clause_about_the_donor_is_cleared_by_where_its_subject_stands_and_not_by_a_comma():
    """The guard clears a disagreement where the description's subject is a clause about the donor's own
    preculture. Widened from "resolves to the donor alone" to "the donor is among the matches", it also
    cleared the sentence's OWN subject: "Bifidobacterium longum was cultured in ... supernatant of
    Bifidobacterium longum subsp. infantis ATCC 15697" with Escherichia coli recorded as the organism of
    the run was read, and the arc said E. coli grew.

    "After a comma" was the first answer to that, and it is the wrong question twice over (both found in
    the next round of the same review, 2026-12-22): one leading adverbial puts the sentence's own subject
    after a comma, and a preculture clause written as a sentence of its own, before the one naming the
    medium, could never clear anything -- so a sound run was refused with the unactionable sentence the
    guard exists to remove. A clause about a preculture stands AFTER the medium it precultured.
    """
    strains = ({"name": "Bifidobacterium bifidum JCM 1254", "NCBId": 398514},
               {"name": "Bacteroides thetaiotaomicron VPI-5482", "NCBId": 818},
               {"name": "Bifidobacterium longum subsp. infantis ATCC 15697", "NCBId": 391904},
               {"name": "Bifidobacterium longum M12", "NCBId": 216816},
               {"name": "Escherichia coli str. K-12 substr. MG1655", "NCBId": 511145},
               {"name": "[Clostridium] innocuum", "NCBId": 1522},
               {"name": "Bacteroides caecimuris I48", "NCBId": 1796613})

    def read(description, record):
        return spent.read({"name": "X", "description": description, "communityStrains": [record]}, strains)

    # the sentence's own subject disagrees with the record: refused, with or without a leading adverbial
    attack = ("Bifidobacterium longum was cultured in carbon-free mZMB and cell-free supernatant of "
              "Bifidobacterium longum subsp. infantis ATCC 15697 grown on lactose (ratio 1:1).")
    for description in (attack, "In carbon-free mZMB, " + attack[0].lower() + attack[1:]):
        design, why = read(description, strains[4])
        assert design is None and "the two disagree" in why, (description[:40], design, why)
    # and a preculture clause of the donor's, whose subject stands after the medium, is cleared
    preculture = ("Cell-free supernatant of Bifidobacterium bifidum JCM 1254 was mixed 1:1 with carbon-free "
                  "mZMB, Bifidobacterium bifidum JCM 1254 was grown on lactose for 24 h beforehand.")
    design, why = read(preculture, strains[1])
    assert why == "" and design.recipient == "Bacteroides thetaiotaomicron VPI-5482", why
    assert spent.recipient_clause({"description": preculture})[1] is True
    assert spent.recipient_clause({"description": attack})[1] is False
    # a preculture clause in a SENTENCE OF ITS OWN, before the one naming the medium, is not this run's
    # subject at all: the first subject in the string was read as the organism that grew, and a sound run
    # was refused saying Bacteroides caecimuris I48 grew in its own spent medium
    before = ("Bacteroides caecimuris I48 was grown in mBHI for 24 h beforehand. Clostridium innocuum I46 "
              "was cultured in fresh mBHI and spent medium of Bacteroides caecimuris I48 (ratio 1:1).")
    design, why = read(before, strains[5])
    assert why == "" and design is not None, why
    assert design.recipient == "[Clostridium] innocuum"
    assert design.donor_strain == "Bacteroides caecimuris I48"
    # and a verb the list did not hold skipped the check altogether, so a third organism's record carried
    # the arc: "was inoculated into" is read now, and the disagreement is refused
    verb = ("Bacteroides thetaiotaomicron VPI-5482 was inoculated into carbon-free mZMB and cell-free "
            "supernatant of Bifidobacterium bifidum JCM 1254 grown on lactose (ratio 1:1).")
    design, why = read(verb, strains[2])
    assert design is None and "the two disagree" in why, (design, why)


def test_two_match_routes_naming_two_strains_is_a_disagreement_and_not_a_fallback():
    """The routes are ordered by how specific they are and the first to place exactly one strain won, with
    nothing asking whether a less specific one placed a DIFFERENT strain. "spent medium of Ruegeria sp.
    1F187" parses correctly, and then its designation matched another study's Vibrio tasmaniensis 1F-187
    while its genus and species place Ruegeria sp. A3M17: the arc went out naming an organism the
    description does not mention, with no parse error to see. Both records are live, in SMGDB00000023 and
    SMGDB00000031 (found in review, 2026-12-22)."""
    strains = ({"name": "Ruegeria sp. A3M17", "NCBId": 1230373},
               {"name": "Vibrio tasmaniensis 1F-187", "NCBId": 212663},
               {"name": "Vibrio cyclitrophicus ZF270", "NCBId": 47951})
    found, how = spent._match("Ruegeria sp. 1F187", strains)
    assert how == "two routes" and len(found) == 2, (how, [s["name"] for s in found])
    design, why = spent.read({"name": "ZF270_in_1F187", "communityStrains": [strains[2]],
                              "description": "Vibrio cyclitrophicus ZF270 was cultured in spent medium of "
                                             "Ruegeria sp. 1F187 (TR + digested alginate) with 6 "
                                             "replicates."}, strains)
    assert design is None, design
    assert "matches more than one strain of the study" in why and "Ruegeria sp. A3M17" in why \
        and "Vibrio tasmaniensis 1F-187" in why, why
    # and the control that made the route order what it is: a designation shared by several records does
    # not block a genus and species that place the donor uniquely (2026-12-21)
    many = ({"name": "Comamonas testosteroni MWF001a", "NCBId": 285},
            {"name": "Agrobacterium tumefaciens MWF001", "NCBId": 358},
            {"name": "Microbacterium saperdae MWF001", "NCBId": 1930})
    found, how = spent._match("Comamonas testosteroni MWF001", many)
    assert how == "genus and species" and [s["name"] for s in found] == ["Comamonas testosteroni MWF001a"]


def test_a_dot_between_a_letter_and_a_digit_belongs_to_the_name():
    """`Pseudomonas putida A.3.12` is a live record (SMGDB00000031) that matched NO rule: the dot after
    "A" was neither part of a name nor the end of a clause, so DONOR matched nothing at all and `read`
    returned (None, ""), which the derivation drops without a line anywhere -- the run vanished rather
    than being refused (found in review, 2026-12-22). mGrowthDB writes a space after a sentence's period,
    so a digit touching one is part of the name, as between two digits already."""
    assert spent.donor_phrase({"description": "Citrobacter freundii ATCC 8090 was cultured in fresh medium "
                               "and spent medium of Pseudomonas putida A.3.12 (ratio 1:1) with 3 "
                               "replicates."}) == "Pseudomonas putida A.3.12"
    # and the space is what tells it from a sentence break, which is why the round-6 rule still holds
    assert spent.donor_phrase({"description": "X in spent medium of Ruegeria sp. 1F187 cells were removed "
                               "by filtration."}) == "Ruegeria sp"


def test_a_culture_collection_prefix_is_part_of_the_designation():
    """`Variovorax sp. JGI 001013-H06` is a live record (SMGDB00000019), and the common `sp. DSM 17395`
    spelling is the same shape: the prefix carries no digit, so the designation rule failed and the donor
    read as "Variovorax sp", which no record matches. A refusal, but one that quotes a mangled name back
    at the reader (found in review, 2026-12-22)."""
    for name in ("Variovorax sp. JGI 001013-H06", "Phaeobacter sp. DSM 17395", "Lactobacillus sp. ATCC 29149"):
        assert spent.donor_phrase({"description": f"X was cultured in spent medium of {name} (ratio 1:1)."}) \
            == name, name
    # and a prefix is not an excuse to swallow a sentence: a designation still needs what follows a name
    assert spent.donor_phrase({"description": "X in spent medium of Ruegeria sp. OD600 was recorded every "
                               "30 min."}) == "Ruegeria sp"


def test_a_collection_time_is_read_across_no_new_subject_whatever_joins_it():
    """Enumerating the joiners was a losing game twice over (found in review, 2026-12-22). `with` was one
    of them, and EVERY live spent-medium description ends with "with N replicates" (267 of 267, measured),
    so the moment a study states its time in the ordinary place the field read `unrecorded` and the report
    said the study records none -- the false sentence this field exists to avoid. And a subordinating
    conjunction joins a new subject exactly as "and" does: five of five such clauses reported the
    recipient's time as the medium's. The rule is now what it was always after: no new subject stands
    between the wording for the medium and the verb."""
    base = ("Clostridium innocuum I46 was cultured in fresh mBHI and cell-free supernatant of Bacteroides "
            "caecimuris I48 grown on lactose (ratio 1:1) ")
    for clause in ("and cells were harvested for counting at 24 h.",
                   "before recipient cells were harvested for counting at 24 h.",
                   "after the recipient was harvested for counting at 24 h.",
                   "so that recipient biomass could be harvested at 24 h.",
                   "while the recipient was filtered onto membranes at 24 h.",
                   "until recipient OD readings were collected at 48 h.",
                   "with 2 replicates and the plates were filtered in stationary phase.",
                   # `with` heads the absolute construction, which carries a new subject in two words
                   # where "and" takes three: dropping it from the breaks moved the defect rather than
                   # removing it, and nothing in this list held it, the one `with` line above being held
                   # by its "and" (found in review, 2026-12-22)
                   "with recipient cells harvested for counting at 24 h.",
                   "with OD600 readings removed at 48 h.",
                   "with the recipient filtered onto membranes at 24 h."):
        assert spent.collection_time({"description": base + clause}) == spent.UNRECORDED, clause
    # and the shapes that DO state the medium's own time, including the replicate count every live
    # description ends with, and an appositive between the medium and the verb
    stated = {
        "X in spent medium of B. caecimuris I48 (ratio 1:1), collected after 24 h.": "24 h",
        "X in spent medium of B. caecimuris I48 (ratio 1:1) with 2 replicates, collected after 24 h.": "24 h",
        "X in spent medium of B. caecimuris I48 with 2 replicates was collected after 24 h.": "24 h",
        "X in cell-free supernatant of B. bifidum JCM 1254, which had been grown on lactose, was collected "
        "after 48 h.": "48 h",
        "X in spent medium of B. caecimuris I48, filtered through a 0.22 um membrane, was collected after "
        "24 h.": "24 h",
        "X in the spent medium of B. caecimuris I48, and then filtered at 24 h.": "24 h",
        "X in cell-free supernatant of Y grown on lactose with 3 replicates. Supernatant was collected "
        "after 24 h.": "24 h",
    }
    for description, when in stated.items():
        assert spent.collection_time({"description": description}) == when, description


def test_the_recipient_s_own_supernatant_is_not_the_medium_whatever_it_is_called():
    """The possessive test was a lookbehind in front of the pattern, and the "cell-free" prefix of the
    wording for the medium is OPTIONAL: the engine restarted at "supernatant", where what precedes it is
    "free ", and no lookbehind fired. "and its own cell-free supernatant was removed ... at 48 h" read
    48 h in the very wording SMGDB00000024 uses for the medium in 180 of its runs, and "the recipient's
    own" was missing from the list besides (found in review, 2026-12-22). It is asked of the text now, so
    the prefix cannot step over it."""
    base = ("X was cultured in carbon-free mZMB and cell-free supernatant of Bifidobacterium bifidum JCM "
            "1254 grown on lactose (ratio 1:1) ")
    for clause in ("and its own supernatant was removed for metabolomics at 48 h.",
                   "and its own cell-free supernatant was removed for metabolomics at 48 h.",
                   "and its cell free supernatant was removed for metabolomics at 48 h.",
                   "and their own cell-free supernatant was removed for metabolomics at 48 h.",
                   "and the recipient's own supernatant was removed for metabolomics at 48 h.",
                   "and the recipient's own cell-free supernatant was removed at 48 h."):
        assert spent.collection_time({"description": base + clause}) == spent.UNRECORDED, clause
    # and a sentence of its own, which is the shape a study states a time in, is read
    assert spent.collection_time({"description": base + "with 3 replicates. The cell-free supernatant was "
                                  "collected after 24 h."}) == "24 h"


def test_a_designation_takes_only_a_named_culture_collection_in_front_of_it():
    """The prefix was first any two-to-six-letter capital word, which is also the shape of the word that
    opens the next sentence in method prose: "spent medium of Ruegeria sp. OD 600, measured hourly" read
    the donor as "Ruegeria sp. OD 600" -- OD600 being mGrowthDB's own word for the reading -- and HPLC,
    PCR and DNA open a sentence the same way (found in review, 2026-12-22)."""
    for text, donor in (
            ("X in spent medium of Variovorax sp. JGI 001013-H06, grown on glucose.",
             "Variovorax sp. JGI 001013-H06"),
            ("X in spent medium of Phaeobacter sp. DSM 17395.", "Phaeobacter sp. DSM 17395"),
            ("X in spent medium of Ruegeria sp. OD 600, measured hourly.", "Ruegeria sp"),
            ("X in spent medium of Ruegeria sp. PCR 16S, run in triplicate.", "Ruegeria sp"),
            ("X in spent medium of Ruegeria sp. HPLC 1260 was used.", "Ruegeria sp")):
        assert spent.donor_phrase({"description": text}) == donor, text


def test_the_grower_is_read_from_an_earlier_sentence_where_the_medium_s_own_names_none():
    """Scoping the clause to the sentence that names the medium closed one hole and opened another: a
    description that names the grower in a sentence of its own left `recipient_clause` with nothing to
    return, so `read` skipped the comparison and accepted whatever the run recorded -- the very hole the
    scope was meant to close (found in review, 2026-12-22; no live description has two sentences today).
    A subject standing before the medium is never a clause of the donor's."""
    two = ("Bifidobacterium longum M12 was cultured in carbon-free mZMB. The medium was mixed one to one "
           "with cell-free supernatant of Bifidobacterium bifidum JCM 1254 grown on lactose (ratio 1:1).")
    assert spent.recipient_clause({"description": two}) == ("Bifidobacterium longum M12", False)
    # and a clause of the donor's, which stands after the medium, still clears the comparison
    after = ("The medium was cell-free supernatant of Bifidobacterium bifidum JCM 1254, which was grown "
             "on lactose (ratio 1:1).")
    assert spent.recipient_clause({"description": after})[1] is True
