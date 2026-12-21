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
    assert "no strain of the study" in reason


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
    found = spent.plain_controls(design, [good, other_sugar, other_strain, other_base, another_run, run])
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


def test_a_collection_clause_this_cannot_read_as_a_time_keeps_the_studys_words():
    """`unrecorded` is "the study says nothing", which the report turns into "records no collection time".

    A description that states a collection in words this does not parse was reported as stating nothing,
    and a recipient's own sampling interval was reported as the donor's harvest time, which is a claim
    about what the medium was. Both are hand written here, since no study in mGrowthDB states a time.
    """
    def when(extra):
        return spent.collection_time({"description":
            "X was cultured in carbon-free mZMB and cell-free supernatant of Bifidobacterium bifidum JCM "
            "1254 grown on lactose (ratio 1:1)." + extra})
    assert when(" The supernatant was collected after 24 h.") == "24 h"
    assert when(" The supernatant was collected after 2 weeks.") == "2 weeks"
    # a clause whose time this cannot read keeps the words rather than claiming the study is silent
    unreadable = when(" The supernatant was collected at an OD600 of 1.0.")
    assert unreadable != spent.UNRECORDED and "OD600" in unreadable
    # and nothing about the recipient's own readings is a collection time: neither the interval nor the
    # times themselves, which are two separate guards, so each has its own case here
    assert when(" OD was sampled at 3 h intervals for 48 h.") == spent.UNRECORDED
    assert spent.collection_time({"description":
        "X was cultured in carbon-free mZMB and cell-free supernatant of Bifidobacterium bifidum JCM "
        "1254, and OD was sampled at 6 h and 24 h"}) == spent.UNRECORDED
    # an interval is not a time either: "harvested at 3 h intervals" is several collections, so the words
    # are kept and no single time is claimed
    repeated = when(" The supernatant was harvested at 3 h intervals.")
    assert repeated != "3 h" and "intervals" in repeated
    assert when("") == spent.UNRECORDED
