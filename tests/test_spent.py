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
