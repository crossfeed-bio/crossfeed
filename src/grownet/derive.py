"""Derive interactions from mGrowthDB growth data.

mGrowthDB serves raw growth (mono and co-culture), not interactions. An interaction is inferred by
comparing a strain's growth ALONE vs WITH a partner, under one condition. The COMPARISON METHOD is a
scientific choice owned by the collaboration (K. Faust): which growth metric, how to read a per-strain
signal inside a community, and the significance test.

That choice plugs in through the `Deriver` interface, and two methods are in it. `ReplicateDeriver`, in
this module, is the default: the comparison of replicate sets the collaboration specified and settled
(docs/METHOD_NOTES.md), and the only form that gives a drop-out arc or a censored one.
`IntegratedDeriver` (grownet.integrated) fits each organism's whole row from its time course and is what
gLV mode selects, since a coefficient should come from it (2026-10-10). Another method drops in the
same way, without touching the network model or the pipeline.

The retired `BaselineDeriver` that first ran this seam end to end was deleted in 0.3.0 (#139): the seam
has two real derivations now and needs no placeholder to demonstrate it. What it did is in
docs/METHOD_NOTES.md, where the register's `[baseline]` tags record which option it took in each menu.

"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from statistics import mean, median

from . import interaction, rates, spent
from . import media as media_rules
from . import selection as selecting
from .adapter import (
    UNREAD,
    culture_trace_replicates,
    ratio_trace_replicates,
    replicates_for_experiment,
)
from .growth import (
    SPIKE_FACTOR,
    GrowthCurve,
    Replicate,
    curve_features,
    fall_from_peak,
    mean_over,
    reached_stationary,
    spike,
)
from .interaction import (
    ABOLISHED,
    NO_GROWTH,
    OBLIGATE,
    QUANTIFIED,
    UNUSABLE,
    dropout_interaction_strengths,
    interaction_strength,
    rule_meta,
)
from .interaction import DROPOUT as DROPOUT_EVIDENCE
from .mgrowthdb import MGrowthDBClient, MGrowthDBError
from .model import MERGED_MEDIUM_UNRECORDED, as_evidence, genus_name
from .stats import CORRECTIONS, welch


def genus_species(name: str) -> str:
    """Genus + species key for matching a strain across experiments (drops the strain designation)."""
    return " ".join((name or "").split()[:2]).lower()


_gs = genus_species   # short alias used throughout this module


def _members(exp: dict) -> list:
    return [s.get("name", "") for s in exp.get("communityStrains", [])]


REPLICATE_METHOD = ("crossfeed replicate v1: mean log2({metric} in co-culture) minus mean log2({metric} in "
                    "monoculture) over replicate sets; absent when |mean| < k * sd; Welch's t-test "
                    "reported and corrected for multiple testing, not used to decide")
# The same comparison on a spent-medium run, where there is NO co-culture and no monoculture of two: every
# such arc carried the sentence above, which says the number is a co-culture against a monoculture, into
# the JSON, GraphML, the Cytoscape import and the matrix README, while every other surface of the tool
# said the source was never in the vessel (found in review, 2026-12-21).
# Why a run in another organism's spent medium is no monoculture of the organism in the vessel. TWO
# readings collect monocultures, `monoculture_rates` below and `integrated.IntegratedDeriver.derive`, and
# for a release only the first refused such a run: the second took it in and reported nothing at all, so a
# run vanished without a word (#365, authorized by Karoline on 2027-01-01). One constant and one label, so
# the two cannot say different things or drift apart, which is how the name abbreviations of the medium
# rule are kept in step as well.
SPENT_NOT_MONOCULTURE = ("grown in another organism's spent medium, so not a monoculture of its own: "
                         "no growth rate and no carrying capacity from it")


def spent_run_label(member: str, exp: dict) -> str:
    """How both readings name such a run: the organism, then the experiment as a reader can look it up."""
    return f"{member} [{exp.get('name', '') or _exp_id(exp)}]"


SPENT_METHOD = ("crossfeed replicate v1 (spent medium): mean log2({metric} in the source's cell-free "
                "supernatant) minus mean log2({metric} in the plain medium on the same carbon source) "
                "over replicate sets, with the source absent from the vessel; absent when |mean| < k * sd; "
                "Welch's t-test reported and corrected for multiple testing, not used to decide")
PRESENT, ABSENT = "present", "absent"
ABSENCE_THRESHOLD = 1.0    # k: absent when |log2 mean| < k * sd. k = 1 is the mean plus or minus sd rule
# What a network says about its own statistics. These are the **specified comparison's**: a derivation
# that tests something else says so through its own `statistics` attribute, which `output_meta` reads
# (#142 item 5). They were a module constant copied into every network, so a file derived by the
# integrated form claimed Welch's test over replicate sets, which that form does not run, and the claim
# travelled into the JSON, GraphML, the Cytoscape legend, the page and the daily artifact.
STATISTICS = {"test": "Welch's two-sided t-test on the per-replicate log2 values",
              "correction": "{name} over every comparison tested in this derivation",
              "role": "reported as support for an edge; presence is decided by the absence threshold"}

# Quality flags make an edge low quality: hidden by default, and never read as the absence of an
# interaction (Karoline, on #40). Notes inform without disqualifying, such as an excluded outlier.
SINGLE_REPLICATE = "single_replicate"
STRAINS_POOLED = "strains_pooled"
REMOVED_MEMBER_DETECTED = "removed_member_detected"
NON_BATCH = "non_batch"
# a continuous culture compared on a metric that suits it: shown, with the mode named (Karoline, 2026-10-03)
CONTINUOUS_CULTURE = "continuous_culture"
BATCH = "batch"           # the only cultivation mode derived by default (Karoline, #42)
# No caution marks a comparison whose curves are a whole-culture proxy. One was built on 2026-12-20 for the
# last clause of Karoline's decision of that day, "flag each such arc so a reader sees the proxy", and she
# removed it on 2026-12-21, having seen what it flagged: "Spent-medium is the only evidence type that can
# work with OD, no other evidence type accepts it. We have an attribute already that lists the technique.
# In addition, spent-medium experiments are usually carried out with OD, so this flag would become
# redundant with spent-medium evidence." The arc's `technique` field, which she asked for on #305, says
# what the curves were, and the report names it for these arcs (#371).


def cultivation(exp: dict) -> str:
    """The experiment's cultivation mode, lowercased, or "unspecified".

    A growth curve from a chemostat or a serial dilution does not mean what a batch curve means: an area
    under the curve or a maximum is meaningless under dilution, and a continuous-culture growth rate is a
    different quantity. So only batch experiments are derived by default (Karoline, #42), and a mode that
    is missing or unrecognized counts as not batch rather than being assumed to be batch.
    """
    return (exp.get("cultivationMode") or "unspecified").strip().lower()
# Cautions are shown without making an edge low quality (Karoline, on #47): the edge keeps its status.
TWO_REPLICATES = "two_replicates"
# experiments that differ only in their description (a supplement, a lineage) under identical recorded
# conditions, where nothing recorded says which monoculture or drop-out matches which (Karoline, 2026-09-27)
CONDITIONS_UNVERIFIED = "conditions_unverified"
# the rows of an integrated fit cover less than half the measured course, because the model has no lag
# term and no death term and so stops at the end of the plateau after the maximum. The effect one
# organism has on another can change along the growth curve, competition first and facilitation later;
# that is not treated here, and this says the coefficient describes the phase inside the window rather
# than the whole course (Karoline, 2026-10-07: "this is not something we treat here, but something we
# can warn about", with SMGDB00000002's Roseburia and Bacteroides as her example)
WINDOW_PARTIAL = "window_partial"
# An integrated arc whose held monoculture rate has nothing in the study to check it against: the organism
# has one matched monoculture set there, so no spread of selected rates exists and `se_rate_selection` is
# empty. The arc is still a measurement; what it lacks is any internal scale for the one assumption the
# design cannot test, that the monoculture rate is the rate the organism had in co-culture. Craig's agent
# on #155 item 1, whose sentence this is: such an arc should be "flagged as uncheckable rather than as
# checked and passed" (Karoline, 2026-10-08).
RATE_UNCHECKED = "rate_unchecked"
# with max as the measure (Karoline, 2026-09-28): one set reached stationary phase and the other did not,
# so the maximum of one may still be rising; or the curves are too sparse to tell
STATIONARY_DIFFERS, STATIONARY_UNCHECKED = "stationary_phase_differs", "stationary_unchecked"
# an obligate or abolished arc whose set without growth is zero from its first time point: no growth cannot
# be told from no inoculum or counts below detection (Karoline, 2026-09-28: "Obligate, with a caution")
ZERO_AT_START = "zero_at_start"
# With the q-value filter on, an arc that has no p-value (obligate or abolished: no finite ratio;
# a single replicate on one side: no spread) cannot be judged by it; it is kept and says so (Karoline,
# 2026-09-30: "Keep them, labeled untested")
UNTESTED = "untested"


def zero_start_cautions(zero_start, outcome: str) -> list:
    """The zero-at-start caution of an obligate or abolished comparison."""
    if not zero_start:
        return []
    side = "without" if outcome == OBLIGATE else "with" if outcome == ABOLISHED else None
    return [ZERO_AT_START] if side and zero_start.get(side) else []


def stationary_cautions(stationary, method: str, outcome: str) -> list:
    """The stationary-phase caution of a quantified comparison on max, from its two set verdicts."""
    if method != "max" or outcome != QUANTIFIED or not stationary:
        return []
    verdicts = (stationary.get("with"), stationary.get("without"))
    if None in verdicts:
        return [STATIONARY_UNCHECKED]
    return [STATIONARY_DIFFERS] if verdicts[0] != verdicts[1] else []


def condition_key(exp: dict):
    """What counts as the same condition: the recorded conditions AND the medium by the strict rule.

    Karoline, 2026-10-07: "the strict medium matching (exclusion of cases with modifications e.g. mucin
    addition) should be applied everywhere where medium matching is done." `conditions` compares the
    compartment records, and mGrowthDB states an added sugar, a removed carbon source or a supplement only
    in the **description**, which `media.identity` reads and `conditions` does not. So `conditions` alone
    put chemically different experiments under one key: on SMGDB00000014 a single `conditions` value
    covers twelve media, from plain minimal medium to minimal medium with 0.75 per cent linoleic acid and
    a tbhq antioxidant, and the monocultures of all twelve were offered to one co-culture, to be told
    apart afterwards by the wording of their descriptions.

    Every place that asks "is this the same condition" uses this, so the strict rule cannot hold in one
    path and not another: the monoculture index both derivations read, the drop-out designs, and the run
    variants.
    """
    return conditions(exp), media_identity(exp)["key"]


def media_identity(exp: dict) -> dict:
    """The medium an experiment ran in, by the strict rule (`media.identity`).

    One place, so every medium comparison in the tool means the same thing: the capacity merge, the
    chemostat check, the second box and what an arc says it was measured in (Karoline, 2026-10-07:
    "foodnet's strict medium rule should be applied in general").
    """
    return media_rules.identity(exp)


def conditions(exp: dict) -> str:
    """The culture conditions of an experiment as a comparable key: cultivation mode and compartments.

    Replicate sets are pooled only across experiments with identical conditions, since interactions are
    usually environmentally specific (Karoline, on #47); experiments under different conditions give
    separate edges. Filtering by environment is a separate question (#61).
    """
    return json.dumps([exp.get("cultivationMode"), exp.get("compartments", [])], sort_keys=True)


# The maximal abundance of a continuous culture is a quantity a comparison can use: the culture settles at
# a level, and the level with a partner against the level without it is the same comparison as in batch.
# An area under the curve and a growth rate are not: under dilution the area says how long the run was, and
# the rate is the dilution rate (Karoline, 2026-10-03: "we don't use data when they are from chemostat. But
# we can, when the growth curve property is max ... the no-chemostat filter is too harsh").
METRICS_FOR_CONTINUOUS_CULTURE = ("max",)


def keeps_continuous_culture(metric: str, include_non_batch: bool = False) -> bool:
    return include_non_batch or metric in METRICS_FOR_CONTINUOUS_CULTURE


def _batch_only(exps, include_non_batch: bool, skipped, metric: str = "auc") -> list:
    """The experiments a derivation may use, reporting each one left out with its mode.

    Continuous culture (chemostat, serial dilution) is kept when the metric is one it suits, and when the
    user asks for it with the advanced setting. A comparison never mixes modes: `conditions` carries the
    cultivation mode, so a chemostat co-culture is compared only with chemostat monocultures.
    """
    if keeps_continuous_culture(metric, include_non_batch):
        return list(exps)
    kept = []
    for exp in exps:
        mode = cultivation(exp)
        if mode == BATCH:
            kept.append(exp)
        else:
            skipped.append((exp.get("name", "") or _exp_id(exp),
                            f"{mode}, excluded by default with the growth property {metric}: an area under "
                            "the curve or a growth rate of a continuous culture is not comparable with a "
                            f"batch one. Use the growth property max, which it suits, or the advanced "
                            "setting"))
    return kept


def _note_unread_amounts(exps, skipped) -> None:
    """Name every experiment whose description states a concentration this run read no alteration from.

    Such a description gave an empty set of alterations, which is also what a plain medium gives, so the
    experiment joined the plain medium's group and was compared against it with nothing saying so (#362,
    where a bracket between the amount and the compound did it). The rules are not widened here: a guess
    at a concentration is worse than no reading of it. The run says what it could not read instead, and
    the experiment is still used, so this is a note in the report and not a skip (asked for in review,
    2026-12-29).
    """
    for exp in exps or ():
        amount = media_rules.unread_amount(exp)
        if amount:
            skipped.append((exp.get("name", "") or _exp_id(exp),
                            f"its description states {amount} and this run read no change to the medium "
                            "from it, so it was grouped with the plain medium. Check the description "
                            "against the group this arc rests on"))


def select_experiments(exps, selection, skipped, before=None, study_id="") -> list:
    """The experiments a selection asks for, with the monocultures a kept comparison needs.

    Karoline, 2026-10-04, choosing between a literal reading and this one: naming a co-culture also keeps
    the monocultures it is compared against, "chosen by the existing matching rules", because one id alone
    would otherwise give no arc at all. Those monocultures are the ones under the same conditions
    (`conditions`), from which `_choose_monocultures` picks as it always does; what came along is reported.

    An empty selection keeps everything.
    """
    _note_unread_amounts(exps, skipped)
    if selecting.empty(selection):
        return list(exps)
    kept = [e for e in exps if selecting.matches(e, selection)]
    # the monocultures a kept comparison needs: the same recorded conditions AND the same medium by the
    # strict rule, since `conditions` compares the compartment records and mGrowthDB states an added sugar
    # or a removed carbon source only in the description. Without the medium, naming one chemistry of
    # SMGDB00000014 pulled in the monocultures of all twelve (Karoline, 2026-10-07)
    wanted = {condition_key(e) for e in kept if len(_members(e)) > 1}
    added = [e for e in exps
             if e not in kept and len(_members(e)) == 1
             and condition_key(e) in wanted]
    if added:
        skipped.append(("monocultures kept alongside the experiments named",
                        ", ".join(sorted(_exp_id(e) for e in added))
                        + ": the comparisons you named are made against them"))
    if not kept:
        # `exps` has already been narrowed by the cultivation-mode filter, so "no experiment matches"
        # can name the selection when the growth property is the cause: naming A6 of SMGDB00000005, a
        # chemostat, said the box matched nothing while `--metric max` proves it matches, and the
        # refusal a reader acts on sent them to retype the box (found reviewing round 9). `before` is
        # the unfiltered list, used for the diagnosis only. And `study_ids_of` falls back to the words
        # "this study", which the caller prefixed with "study ", printing "study this study" twice: it
        # takes the study id it already holds instead.
        label = study_ids_of(exps) or study_ids_of(before or ()) or study_id or "this study"
        matched_before = [e for e in (before or ()) if selecting.matches(e, selection)] if before else []
        if matched_before:
            named = ", ".join(sorted(_exp_id(e) for e in matched_before)[:4])
            skipped.append((f"study {label}",
                            f"the experiments you named ({named}) are in this study and were left out "
                            "before the second box was read, by the cultivation-mode rule above: see "
                            "that reason, not this one. The second box matched them"))
        else:
            skipped.append((f"study {label}",
                            "no experiment of this study matches the media, experiments or studies "
                            "entered"))
    # a medium is matched as text, so one word reaches every medium whose name or description holds it,
    # and an added or removed compound makes another environment: say how many were read, since that is
    # what the strict rule is for (Karoline, 2026-10-07, "because such changes alter interactions")
    if selection.get("media"):
        labels = sorted({media_identity(e)["label"] for e in kept})
        if len(labels) > 1:
            skipped.append(("media matched by " + ", ".join(selection["media"]),
                            f"{len(labels)} different media, which are different environments and give "
                            "separate arcs, never one pooled set: " + "; ".join(labels)
                            + ". Name an experiment id in the second box to read one of them alone"))
    return kept + added


def study_ids_of(exps) -> str:
    """The studies a list of experiments belongs to, for a message, or "" when the list names none.

    This fell back to the words "this study", and its one caller prefixes the result with "study ", so an
    empty list printed "study this study" (found reviewing round 9). The caller chooses the fallback now.
    """
    return ", ".join(sorted({str(e.get("studyId", "")) for e in exps if e.get("studyId")}))


def _replicate_flags(n_with: int, n_without: int) -> tuple:
    """(quality, cautions) from the replicate counts of a comparison."""
    if n_with < 2 or n_without < 2:
        return [SINGLE_REPLICATE], []
    if min(n_with, n_without) == 2:
        return [], [TWO_REPLICATES]
    return [], []


NCBI, BY_NAME = "ncbi", "name"


def _designation(name: str) -> str:
    """The strain designation: what follows genus and species ("A2-165" in "Faecalibacterium duncaniae A2-165")."""
    return " ".join((name or "").split()[2:])


def strain_identities(exps, skipped) -> dict:
    """strain name -> {"id", "taxon_id", "species", "identity"} for every community strain of a study.

    A strain is identified by its NCBI taxon id (Karoline, #23): node id `ncbi:<id>`, so a strain renamed
    after a reclassification (411483 is "Faecalibacterium prausnitzii A2-165" in one study and
    "Faecalibacterium duncaniae A2-165" in others) stays one node, and two strains of one species stay
    two. The node is named with the strain name, so the network stays readable.

    An id is not trusted where it is ambiguous: when a study gives one taxon id to strains with different
    designations (in SMGDB00000008, 1506553 is both "Lachnoclostridium clostridioforme 2_1_49FAA" and
    "Lachnoclostridium symbiosum WAL-14673"), those strains, like strains without an id, are identified by
    genus and species instead (identity `name`), and the conflict is reported. `species` is always the
    genus and species of the name, the shared key for merging with species-level networks, derived from
    the name and not from a taxonomy lookup (Karoline, item 8 on #25).
    """
    names_by_taxon = {}
    for exp in exps:
        for strain in exp.get("communityStrains", []):
            if strain.get("NCBId") is not None and strain.get("name"):
                names_by_taxon.setdefault(str(strain["NCBId"]), set()).add(strain["name"])
    ambiguous = set()
    for taxon, names in names_by_taxon.items():
        if len({_designation(n) for n in names if _designation(n)}) > 1:
            ambiguous.add(taxon)
            skipped.append((f"taxon id {taxon}", "given to different strains in this study "
                            f"({', '.join(sorted(names))}); they are identified by genus and species instead"))
    identities = {}
    for exp in exps:
        for strain in exp.get("communityStrains", []):
            name = strain.get("name", "")
            taxon = None if strain.get("NCBId") is None else str(strain["NCBId"])
            # The first record of a name wins, EXCEPT over a record that carries no taxon id: one name
            # recorded with an id in one experiment and with NCBId null in another landed on a different
            # node depending on which experiment the API listed first, and the node id is what merges arcs
            # across studies and what a reader cites. No name in mGrowthDB does this today (checked over
            # all 32 studies), so this changes nothing live (found in review, 2026-12-22).
            # and over a record whose id is LARGER, where two ids are given to one name: preferring an
            # id over a null left that pair order-dependent, which is the property this rule exists to
            # remove, so the rule is the smallest id and not the first record. No name in mGrowthDB
            # carries two ids today, and none carries an id and a null (checked over all 1332
            # experiments and 128 strain names), so this changes nothing live (found in review,
            # 2026-12-22).
            if name in identities:
                here = identities[name].get("taxon_id") or ""
                if taxon is None or (here and (len(here), here) <= (len(taxon), taxon)):
                    continue       # (length, text) is numeric order for a digit string, and total for any
            if taxon is not None and taxon not in ambiguous:
                identities[name] = {"id": f"ncbi:{taxon}", "taxon_id": taxon, "species": genus_species(name),
                                    "identity": NCBI, "taxon_id_refused": ""}
            else:
                refused = (f"mGrowthDB gives taxon id {taxon} to different strains in this study "
                           f"({', '.join(sorted(names_by_taxon[taxon]))}), so it is not a join key"
                           if taxon in ambiguous else "")
                identities[name] = {"id": genus_species(name), "taxon_id": taxon or "",
                                    "species": genus_species(name), "identity": BY_NAME,
                                    "taxon_id_refused": refused}
    # A node that stands for SEVERAL strains is named for what they share, not for the first one seen.
    # mGrowthDB gives taxon 216816 to three strains of SMGDB00000024 (D4, M12 and SC664), so the three are
    # one node, and it took the name "Bifidobacterium longum M12": every arc of D4 and of SC664 then named
    # M12, and in the spent-medium report the same line named M12 three times and D4 once, for a run whose
    # description says D4 grew (14 of that study's arcs; found in review, 2026-12-21). The strains are in
    # `taxon_id_refused`, the run's own organism in the arc's start note, and its condition names it too.
    shared = {}
    for name, info in identities.items():
        shared.setdefault(info["id"], []).append(name)
    for names in shared.values():
        if len(names) <= 1:
            continue
        # ONE name per node, not one per strain: `info["species"]` is each strain's own species, so a taxon
        # id that mGrowthDB gives to two names of different species (411483 is Faecalibacterium prausnitzii
        # A2-165 and F. duncaniae A2-165) wrote two names on one node and whichever record came first won
        # — the input-order dependence this is here to remove. Where they disagree the label says both
        # (found in review, 2026-12-22).
        #
        # And the species AS THE RECORDS WRITE IT, not `genus_species`'s lowercased key: that key is for
        # matching, and capitalizing it turned SMGDB00000025's nine "CD Strain 29x" records into a node
        # labelled "Cd strain" and a bracketed genus into "[clostridium] innocuum".
        # keyed on the species with the brackets mGrowthDB writes around a disputed genus removed, as
        # `spent._genus_species` does: two records of one organism, one "[Clostridium] innocuum I46" and
        # one "Clostridium innocuum I46" under one taxon id, otherwise named it twice in one label
        # (found in review, 2026-12-22; mGrowthDB writes the bracketed form in SMGDB00000022 today)
        written = {}
        for name in sorted(names):
            info = identities[name]
            written.setdefault(info["species"].replace("[", "").replace("]", ""),
                               " ".join((name or "").split()[:2]))
        label = " or ".join(written[k] for k in sorted(written))
        for name in names:
            identities[name]["name"] = label
    return identities


def _identity(identities: dict, name: str) -> dict:
    return identities.get(name) or {"id": genus_species(name), "taxon_id": "", "species": genus_species(name),
                                    "identity": BY_NAME, "taxon_id_refused": ""}


def metric_unit(method: str, abundance: str, time: str) -> str:
    """The unit of a comparison's two absolute values under `method` (#214): the abundance unit for `max`,
    abundance x time for `auc`, 1/time for a growth rate. Empty where a unit is not recorded."""
    if method == "max":
        return abundance or ""
    if method == "auc":
        return f"{abundance} x {time}" if abundance and time else ""
    if str(method).startswith("growth_rate"):
        return f"1/{time}" if time else ""
    return ""


def _units(replicates, species) -> tuple:
    """(abundance unit, time unit) of `species` in the first of these replicates that measured it."""
    for rep in replicates:
        curve = rep.curve(species)
        if curve is not None:
            return curve.abundance_unit or "", curve.time_unit or ""
    return "", ""


def techniques_of(replicates, species) -> str:
    """Every distinct technique `species` was measured by in these replicates, sorted and joined by "; "
    (#305), "unrecorded" for a curve whose technique mGrowthDB does not name, "" for none."""
    found = {(curve.technique or "unrecorded") for rep in replicates
             if (curve := rep.curve(species)) is not None}
    return "; ".join(sorted(found))


def _mono_index(client, exps, skipped, spike_factor: float = SPIKE_FACTOR, identities=None) -> dict:
    """(node id, conditions, medium key) -> {run group: (monoculture replicates, the distinct strain names
    pooled under it, the ids of the experiments they come from, their descriptions, their names)}.

    The medium is part of the key by the strict rule (`condition_key`), so a monoculture in an unaltered
    medium is never offered to a co-culture in an altered one. `why_no_monoculture` turns a miss into a
    reason that names the medium that was there instead.

    Monocultures are pooled only when they are replicates: identical recorded conditions AND the same
    description apart from a run number (`run_group`), the rule communities already follow (Karoline, on
    #47 and on 2026-09-27). mGrowthDB records supplements, concentrations, starting densities and lineages
    in the description only, so monocultures that differ there were grown differently and stay apart.
    Only strains identified by name can pool different strains.
    """
    identities = identities if identities is not None else strain_identities(exps, [])
    index = {}
    for exp in exps:
        members = _members(exp)
        if len(members) != 1:
            continue
        replicates, skips = replicates_for_experiment(client, exp, spike_factor)
        skipped += skips
        key = (_identity(identities, members[0])["id"], *condition_key(exp))
        reps, strains, ids, descriptions, names = index.setdefault(key, {}).setdefault(
            run_group(exp), ([], set(), [], [], []))
        reps.extend(replicates)
        strains.add(members[0])
        ids.append(_exp_id(exp))
        descriptions.append(exp.get("description") or exp.get("name") or "")
        names.append(exp.get("name") or "")
    for (key, *_rest), groups in index.items():
        for _, (_, strains, _, _, _) in groups.items():
            if len(strains) > 1 and not key.startswith("ncbi:"):
                skipped.append((f"monocultures of {key}", f"{len(strains)} strains pooled into one monoculture set "
                                f"({', '.join(sorted(strains))}); edges using it are flagged {STRAINS_POOLED}"))
    return index


# ---- what a gLV coefficient is made of (#118) -----------------------------------------------------

# A gLV coefficient is an effect per unit of partner, so it needs the partner's abundance while the target
# was growing: `A_ij = r_i * (2^L - 1) / x_j_star`. Karoline chose `x_j_star` to be the partner's mean over
# the window the target's rate was fitted in (2026-10-06, on #116), because the coefficient is
# instantaneous and that window is the stretch the comparison's rate came from. Nothing here changes an
# arc: it adds a number beside it, and says why when there is none.
def partner_abundance(replicate, target: str, partner: str, rate_method: str = None,
                      window: int = None) -> dict:
    """{"value", "unit", "window", "reason"}: the partner's mean abundance over the target's rate window.

    `value` is None with a `reason` when the target has no fitted window (a curve that never rises), when
    the partner was not measured in this replicate, or when the window reaches outside the partner's
    curve.
    """
    target_curve, partner_curve = replicate.curve(target), replicate.curve(partner)
    if target_curve is None:
        return {"value": None, "unit": "", "window": None, "reason": f"{target} was not measured here"}
    if partner_curve is None:
        return {"value": None, "unit": "", "window": None,
                "reason": f"the partner {partner} was not measured in this replicate"}
    method = rate_method or rates.DEFAULT_METHOD
    try:
        if method == "baranyi":
            fit = rates.baranyi_fit(target_curve.times, target_curve.values)
        else:
            fit = rates.easylinear_fit(target_curve.times, target_curve.values,
                                       window if window is not None else rates.DEFAULT_WINDOW)
    except rates.RateUnavailable as e:
        return {"value": None, "unit": "", "window": None, "reason": f"no rate window for {target}: {e}"}
    start, end = fit.get("start"), fit.get("end")
    if start is None or end is None or end <= start:
        return {"value": None, "unit": "", "window": None,
                "reason": f"{target} has no window that rises, so there is nothing to average over"}
    value = mean_over(partner_curve, start, end)
    if value is None:
        return {"value": None, "unit": partner_curve.abundance_unit, "window": (start, end),
                "reason": f"the partner's curve does not cover {start:g} to {end:g} "
                          f"{partner_curve.time_unit}"}
    return {"value": value, "unit": partner_curve.abundance_unit, "window": (start, end), "reason": ""}


def target_capacity(replicates, target: str, max_fall: float = None,
                    spike_factor: float = None) -> dict:
    """{"value", "unit", "n", "skipped"}: the target's own plateau in these co-culture replicates.

    An organism that does not grow alone has no monoculture carrying capacity, so its self-limitation
    cannot be fitted the usual way. What it does have is a plateau beside its partner, and at that plateau
    the gLV balance reads `0 = r_i + A_ii x_i + sum_j A_ij x_j`, which fits `A_ii` (#123). Only curves
    `reached_stationary` certifies count, as in #118, and the median runs over the replicates that have
    one; abundances in different units are reported rather than converted.

    **The decline limit applies here too** (Karoline, 2026-10-07, `CAPACITY_MAX_FALL`). This is the other
    place a plateau becomes a self-limitation, and it was the only one that did not refuse a curve whose
    peak it had long since lost: `reached_stationary` certifies a culture that grew, peaked and declined,
    on purpose, and the limit is what keeps a peak that was held for one measurement out of a carrying
    capacity. Without it 18 live values rested on curves past the limit, several of them with every curve
    behind the value past it: SMGDB00000007's `bhbt` B. thetaiotaomicron fell by 67 to 159 times on all
    six (#155 item 10).
    """
    from .growth import spike
    from .interaction import SPIKE_FACTOR, _spike_reason
    limit = CAPACITY_MAX_FALL if max_fall is None else max_fall
    factor = SPIKE_FACTOR if spike_factor is None else spike_factor
    values, unit, skipped = [], "", []
    for i, replicate in enumerate(replicates):
        curve = replicate.curve(target)
        label = f"{target} in co-culture: replicate {replicate.name or i}"
        if curve is None:
            skipped.append((label, "no curve for this organism in this replicate"))
            continue
        # The spike limit applies here too, and did not: a spike is by construction a huge interior
        # maximum, which is what a plateau reads. The monoculture plateau path refuses the same curve in
        # its own words, and this one took it unannotated, so at --spike-factor 5 on SMGDB00000014 every
        # A. tumefaciens curve in At_Ct_ROS was declared implausible and its own arc refused while this
        # number still came out of the same three curves (#255 item 3).
        found = spike(curve, factor)
        if found:
            skipped.append((label, _spike_reason(replicate, target, found, factor)))
            continue
        settled = reached_stationary(curve, curve.times[-1])
        if settled is not True:
            skipped.append((label, "the curve is too sparse or does not rise, so stationary phase cannot "
                                   "be judged" if settled is None else
                                   "the curve had not reached stationary phase"))
            continue
        fall = fall_from_peak(curve, curve.times[-1])
        if fall is None:
            skipped.append((label, "the curve ends at zero or below, so what it held cannot be read "
                                   "from it"))
            continue
        if limit and fall > limit:
            skipped.append((label, f"the curve ends at 1/{fall:.3g} of its peak, further than the "
                                   f"{limit:g} times allowed: the peak is not a level this culture held"))
            continue
        unit = unit or curve.abundance_unit
        if curve.abundance_unit != unit:
            skipped.append((label, f"the plateau is in {curve.abundance_unit} and the others in {unit}; "
                                   "left out rather than converted"))
            continue
        values.append(curve_features(curve)["max"])
    return {"value": median(values) if values else None, "unit": unit if values else "",
            "n": len(values), "skipped": skipped}


def partner_abundances(replicates, target: str, partner: str, rate_method: str = None,
                       window: int = None, spike_factor: float = None) -> dict:
    """The same over a replicate set: the median of the replicates that have one, with the rest reported.

    {"value", "unit", "n", "skipped"}: `value` is None when no replicate gave one, and `skipped` holds a
    (label, reason) for each that did not, so the report says why rather than leaving a blank.
    """
    from .growth import spike
    from .interaction import SPIKE_FACTOR, _spike_reason
    factor = SPIKE_FACTOR if spike_factor is None else spike_factor
    values, unit, skipped = [], "", []
    for i, replicate in enumerate(replicates):
        # the same guard: `partner_abundance` reads the curve's own level, which a spike raises, and
        # this number is the x_j a gLV coefficient divides by (#255 item 3)
        curve = replicate.curve(partner)
        found = spike(curve, factor) if curve is not None else None
        if found:
            skipped.append((f"{partner} beside {target}: replicate {replicate.name or i}",
                            _spike_reason(replicate, partner, found, factor)))
            continue
        got = partner_abundance(replicate, target, partner, rate_method, window)
        if got["value"] is None:
            skipped.append((f"{partner} beside {target}: replicate {replicate.name or i}", got["reason"]))
            continue
        values.append(got["value"])
        unit = unit or got["unit"]
        if got["unit"] != unit:
            skipped.append((f"{partner} beside {target}: replicate {replicate.name or i}",
                            f"measured in {got['unit']}, and the others in {unit}; left out rather than "
                            "converted"))
            values.pop()
    return {"value": median(values) if values else None, "unit": unit, "n": len(values), "skipped": skipped}


# ---- growth rates beside a network (#108) --------------------------------------------------------

# A reported growth rate is an absolute quantity, not a comparison: the maximum specific growth rate of
# one organism in monoculture, which is what a generalized Lotka-Volterra simulator takes as r_i (Karoline,
# 2026-10-03: "report growth rates (main reason would be gLV support, but it could also be of interest for
# other reasons)", and the rate is the "Maximum specific growth rate in monoculture (easylinear, as
# mGrowthDB reports), median across replicates and studies, with the per-study values kept beside it").
#
# Monocultures only, and batch monocultures only: a rate from a co-culture is the organism's growth with a
# partner, which is the comparison, not the organism's own rate; and under dilution the rate a curve shows
# is the dilution rate (`METRICS_FOR_CONTINUOUS_CULTURE`).
# How far a certified curve may have fallen from its peak and still give a carrying capacity: the window
# maximum divided by the last measured value. `reached_stationary` certifies a culture that grew, peaked
# and then declined, because it has stopped growing, and the plateau recorded for it is the peak. On the
# live database (2026-10-07, all 1,331 per-strain batch curves) 443 certify and 417 of them, 94 percent,
# end more than 10 percent below their peak: the median certified curve ends at a third of its peak and
# the upper quartile at a tenth, so a decline is the ordinary shape of a batch culture of gut anaerobes
# and refusing every declining curve would take 20 of the 29 organism-study pairs that have a capacity
# down to none (Karoline, 2026-10-07: "I agree Craig's approach is too harsh"). The tail is a different
# matter: A. tumefaciens in SMGDB00000014 certifies with a peak of 8.2e7 against a last value of 1, and
# 18 curves fall by more than a thousandfold, where the peak is a spike and not a level anything held.
# 10 is the line between them and reads as a sentence: the culture still holds a tenth of its peak at the
# last measurement. It refuses 112 of the 443 and leaves 2 of the 29 pairs with no capacity, both in
# SMGDB00000012 and both named in `capacity_left_out`. The page and --capacity-max-fall can move it; 0
# switches the refusal off and keeps every certified plateau, as the tool did before 0.3.0.
CAPACITY_MAX_FALL = 10.0


def _collect_capacity(entry: dict, curve, label: str, medium: dict | None = None,
                      max_fall: float = CAPACITY_MAX_FALL) -> None:
    """Add this curve's plateau to an organism's capacities for the medium it was measured in, or say why
    it gives none.

    The plateau is certified by `reached_stationary` and taken as the curve's maximum. Every curve that
    gives none is named in `capacity_left_out`, which is what the help promises a reader. A curve that
    has fallen further from its peak than `max_fall` gives none either: see `CAPACITY_MAX_FALL`.

    `medium` is a `media.identity` result. Plateaus are collected per medium and never pooled across
    media, Karoline's decision of 2026-10-07: a capacity sits on the diagonal beside off-diagonals
    measured in one medium, so the two have to be the same medium. `merge_rates` chooses which.
    """
    settled = reached_stationary(curve, curve.times[-1])
    if settled is not True:
        entry["capacity_left_out"].append(
            (label, "the curve is too sparse or does not rise, so stationary phase cannot be judged"
             if settled is None else "the curve had not reached stationary phase"))
        return
    fall = fall_from_peak(curve, curve.times[-1])
    if fall is None:
        entry["capacity_left_out"].append(
            (label, "the curve ends at zero or below, so what it held cannot be read from it"))
        return
    if max_fall and fall > max_fall:
        entry["capacity_left_out"].append(
            (label, f"the curve ends at 1/{fall:.3g} of its peak, further than the {max_fall:g} times "
                    "allowed: the peak is not a level this culture held"))
        return
    medium = medium or {"key": "unnamed medium", "label": "unnamed medium"}
    at = entry["capacity_by_medium"].setdefault(medium["key"], {"label": medium["label"], "labels": [],
                                                                "groups": {}})
    # the alias table can make two spellings one medium, so every spelling behind a capacity is kept and
    # reported: a merge grownet made by hand is never silent (Karoline, 2026-10-07)
    if medium["label"] not in at["labels"]:
        at["labels"].append(medium["label"])
    # within a medium, one group per unit AND technique: plateaus are compared only within one technique
    # and unit, and which group is published is decided once every study is read, by time points, in
    # `merge_rates` (Karoline, 2026-10-14, #292). The first plateau's unit used to claim the medium.
    technique = curve.technique or ""
    group = at["groups"].setdefault((curve.abundance_unit, technique), {
        "unit": curve.abundance_unit, "technique": technique, "values": [], "falls": [], "curves": [],
        "points": 0})
    group["values"].append(curve_features(curve)["max"])
    group["falls"].append(fall)
    group["curves"].append(label)
    group["points"] += len(curve.times)


def monoculture_rates(client, exps, wanted=None, rate_method: str = None, window: int = None,
                      spike_factor: float = SPIKE_FACTOR, identities=None,
                      capacity_max_fall: float = CAPACITY_MAX_FALL) -> tuple:
    """({node id: {"name", "values", "unit", "replicates"}}, skipped): a rate per monoculture replicate.

    `wanted`, when given, is the node ids to read, so a search reads the rates of the organisms in its
    network and nothing else. A replicate whose curve carries an implausible spike, whose curve has no
    rate by this method, or whose rate is not positive is left out and reported, as in the derivation:
    nothing is replaced by another number. A value whose time unit differs from the first value of that
    organism is left out and reported too, since rates in different units are not one set.
    """
    method = rates.method_name(rate_method or rates.DEFAULT_METHOD,
                               window if window is not None else rates.DEFAULT_WINDOW)
    feature = rates.feature(method)
    skipped, found = [], {}
    identities = identities if identities is not None else strain_identities(exps, [])
    for exp in _batch_only(exps, False, skipped, method):
        members = _members(exp)
        if len(members) != 1:
            continue
        if spent.donor_phrase(exp):
            # a recipient grown in a donor's cell-free supernatant is one strain in the vessel and is not
            # that organism's monoculture: its rate and its plateau are the spent medium's, not the
            # organism's own, and r_i and the capacity are read as the organism's (#358). Measured when
            # this went in: the one such study, SMGDB00000024, gives no rate at all, since its curves are
            # culture-level optical density, so nothing published moves
            skipped.append((spent_run_label(members[0], exp), SPENT_NOT_MONOCULTURE))
            continue
        name = members[0]
        node = _identity(identities, name)
        if wanted is not None and node["id"] not in wanted:
            continue
        replicates, skips = replicates_for_experiment(client, exp, spike_factor)
        # a monoculture measured only at the culture level gives its rate and lag from that trace, and
        # never its capacity (Karoline, 2026-10-07, #140: "yes to #140 with option 1"). Its replicates
        # are otherwise dropped one by one as "no usable per-strain series".
        # only when NO per-strain series could be built at all: a strain-level curve is always preferred
        culture_level = not replicates
        if culture_level:
            replicates, skips = culture_trace_replicates(client, exp, name)
        skipped += skips
        # the node's own name where several strains share it, as the arcs and the matrix label it: the
        # raw name would print one strain's rate line under that strain while its arcs read as the
        # species (found in review, 2026-12-22; no such node yields a rate today)
        entry = found.setdefault(node["id"], {"name": node.get("name") or name,
                                              "values": [], "unit": "", "replicates": [],
                                              "method": method, "lag_method": rates.LAG_METHOD,
                                              "lags": [], "capacity_by_medium": {},
                                              "capacity_left_out": [], "starts": [], "sources": {}})
        medium = media_identity(exp)
        for i, rep in enumerate(replicates):
            label = f"{name} monoculture [{exp.get('name', '') or _exp_id(exp)}], replicate {rep.name or i}"
            curve = rep.curve(name)
            if curve is None:
                skipped.append((label, "no growth curve for this strain; no growth rate from it"))
                continue
            if spike(curve, spike_factor):
                skipped.append((label, "implausible spike in the curve; no growth rate from it"))
                entry["capacity_left_out"].append(
                    (label, "implausible spike in the curve, which would raise its maximum"))
                continue
            # a plateau is a property of the curve, so it is collected whether or not the chosen
            # estimator can fit this curve's slope. It used to sit after these refusals, which made the
            # carrying capacity, and so every diagonal, depend on the rate estimator (found 2026-10-06).
            try:
                value = feature(curve.times, curve.values)
            except rates.RateUnavailable as e:
                skipped.append((label, f"no growth rate: {e}"))
                _capacity_unless_culture(entry, curve, label, medium, capacity_max_fall, culture_level)
                continue
            if value <= 0:
                skipped.append((label, f"non-positive growth rate ({value:g})"))
                _capacity_unless_culture(entry, curve, label, medium, capacity_max_fall, culture_level)
                continue
            unit = f"1/{curve.time_unit}"
            if not entry["unit"]:
                entry["unit"] = unit
            if unit != entry["unit"]:
                skipped.append((label, f"growth rate in {unit}, and this organism's other rates are in "
                                       f"{entry['unit']}; left out rather than converted"))
                _capacity_unless_culture(entry, curve, label, medium, capacity_max_fall, culture_level)
                continue
            entry["values"].append(value)
            entry["replicates"].append(rep.name or str(i))
            # what the curve started at, for the rule against pooling across starting densities (#81),
            # and where the rate came from, which travels with it (#140)
            entry["starts"].append((curve.values[0] if curve.values and curve.values[0] > 0 else None,
                                    curve.abundance_unit, label))
            source = curve.technique if culture_level else "per-strain"
            entry["sources"][source] = entry["sources"].get(source, 0) + 1
            # the lag always comes from the Baranyi fit, the only estimator that has one, whichever
            # estimator produced the rate (Karoline, 2026-10-06: "use the lag from Baranyi and easylinear
            # since it works better"). A curve the Baranyi guards reject keeps its rate and has no lag.
            try:
                entry["lags"].append(rates.baranyi_fit(curve.times, curve.values)["lag"])
            except rates.RateUnavailable:
                pass
            _capacity_unless_culture(entry, curve, label, medium, capacity_max_fall, culture_level)
    for entry in found.values():
        _refuse_pooling_across_starts(entry, skipped)
    # an organism is kept when it has a rate or a certified plateau: a study where the estimator fitted
    # no rate still measured the plateau, and dropping it there made the capacity estimator-dependent
    # across studies as well (found 2026-10-06); and one whose rates were refused for their starting
    # spread, so the reason reaches the organism (found in review)
    return {nid: e for nid, e in found.items() if e["values"] or e["capacity_by_medium"] or e.get("refused")}, \
        skipped


# How far apart, as a ratio, the measured starting densities of one organism's monocultures in one study
# may be and still be pooled into one rate (Karoline, 2026-10-12, on #81: "I'd also pick b)").
MAX_START_SPREAD = 10.0


def _refuse_pooling_across_starts(entry: dict, skipped: list) -> None:
    """Leave out a study's rates for an organism whose monocultures started more than `MAX_START_SPREAD`
    times apart, measured at each curve's first time point (#81).

    A study that varies the starting density on purpose, as SMGDB00000015's Allee design does from 1e2 to
    9e6, makes the density the independent variable, and a median over it is not one organism's rate.
    mGrowthDB's `inoculumConcentration` is empty there, so the first measured value is the density, as
    Karoline set on 2026-10-08. Nothing is chosen among the densities: the study's rates for that organism
    are left out and named, and other studies still give it a rate. Only rates: a capacity is a plateau,
    where the start no longer is what differs.
    """
    starts = [(s, unit) for s, unit, _ in entry.get("starts") or [] if s]
    units = {unit for _, unit in starts}
    if len(starts) < 2 or len(units) != 1:
        return
    low, high = min(s for s, _ in starts), max(s for s, _ in starts)
    if high <= MAX_START_SPREAD * low:
        return
    why = (f"they started from {low:.3g} to {high:.3g} {units.pop()}, {high / low:.0f} times apart, and a rate "
           f"is not pooled across starting densities more than {MAX_START_SPREAD:g} times apart")    # #81
    skipped.append((f"{entry['name']} monocultures, growth rate", why + ": left out for this study"))
    # kept with the organism, so an organism left with no rate at all says why where its rate would be
    # (found in review: the page named two causes, both false, for SMGDB00000014's two organisms)
    entry["refused"] = why
    entry["values"], entry["replicates"], entry["lags"] = [], [], []
    entry["sources"] = {}


def _capacity_unless_culture(entry, curve, label, medium, capacity_max_fall, culture_level) -> None:
    """A capacity from a per-strain curve only: never from a culture-level trace (#140, option 1)."""
    if culture_level:
        return
    _collect_capacity(entry, curve, label, medium, capacity_max_fall)


def growth_rates(client, study_ids, wanted=None, rate_method: str = None, window: int = None,
                 spike_factor: float = SPIKE_FACTOR, progress=None,
                 capacity_max_fall: float = CAPACITY_MAX_FALL) -> tuple:
    """(rates, skipped) over several studies: each study's monoculture rates, merged by `merge_rates`.

    The studies are the ones the search read, so their experiments and curves are already cached and no
    rate costs a new request. A study that cannot be read is reported and the others still give rates.
    """
    per_study, skipped = [], []
    for i, study_id in enumerate(study_ids):
        if progress:
            progress(i, len(study_ids), f"Reading growth rates from {study_id}")
        try:
            study = client.get_study(study_id)
            exps = [client.get_experiment(e["id"]) for e in study.get("experiments", [])]
        except MGrowthDBError as e:
            # worded with UNREAD, so `adapter.unread` sees it and the run is marked incomplete: "could not be
            # read" is not "could not read", and a study unreadable during the rates left the run complete
            # with exit 0 (found in review)
            skipped.append((f"growth rates of {study_id}", f"{UNREAD} it: {e}"))
            continue
        found, skips = monoculture_rates(client, exps, wanted, rate_method, window, spike_factor,
                                         capacity_max_fall=capacity_max_fall)
        per_study.append((study_id, found))
        skipped += skips
    return merge_rates(per_study), skipped


# how a rate from culture-level counts alone begins its capacity_source, which the report reads (#140)
CULTURE_NONE = "none: the rate is from a culture-level"


class OrganismRates(dict):
    """The rates `merge_rates` returns, by node id, with `no_rate`: {node id: (name, why)} for an organism
    whose monocultures were read and gave no rate, where that is known (every study's rates refused for
    their starting spread, #81), so `matrix.for_nodes` can carry it to the page, the report and the
    package, for a strain and for its genus (found in review)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.no_rate: dict = {}

def _technique(group: dict) -> str:
    """A capacity group's technique as a reader reads it."""
    return group.get("technique") or "an unrecorded technique"


def choose_capacity_group(groups: list) -> tuple:
    """(chosen, others, tie) among one organism's plateau groups in one medium, each one unit and technique.

    Plateaus are compared only within one technique and unit; where several are available the one with
    more time points is used, a tie in time points goes to the one with more curves, and a tie left after
    that is named and nothing chosen, never decided by the order things were read (Karoline, 2026-10-13
    and 2026-10-14, #292). `tie` is the sentence saying so, "" when one was chosen.
    """
    if not groups:
        return None, [], ""
    ranked = sorted(groups, key=lambda g: (-g["points"], -len(g["values"])))
    best = ranked[0]
    if len(ranked) > 1 and (ranked[1]["points"], len(ranked[1]["values"])) == (best["points"], len(best["values"])):
        tied = [g for g in ranked if (g["points"], len(g["values"])) == (best["points"], len(best["values"]))]
        tie = ("the plateaus in " + " and in ".join(f"{g['unit']} by {_technique(g)}" for g in tied)
               + f" have as many time points ({best['points']}) and curves ({len(best['values'])}), so none is "
                 "chosen and this organism has no capacity")
        return None, ranked, tie
    return best, ranked[1:], ""


def merge_rates(per_study) -> dict:
    """{node id: {"name", "rate", "unit", "n", "studies", "per_study", ...}}: one growth rate per organism.

    `per_study` is (study id, what `monoculture_rates` found) for each study. The rate is the median over
    every monoculture replicate of every study, Karoline's "median across replicates and studies", with
    each study's own median kept beside it in `per_study` and the number of replicates behind it in `n`.
    A study whose rates for an organism are in another time unit is left out of its median and named in
    `other_units`.

    Beside the rate, and merged the same way, come the three numbers a gLV coefficient is made of (#118):
    `capacity` with `capacity_unit`, `capacity_n` and `capacity_per_study` (the monoculture plateau, only
    from curves certified to have reached stationary phase, left out rather than converted across
    abundance units, with every curve left out and why in `capacity_left_out`; a curve can give a rate
    and no capacity, so these stay out of `skipped`, where the rate itself was not left out), `lag` with
    `lag_n` and `lag_method` (always the Baranyi fit, the only estimator that has a lag, whichever one
    produced the rate), and `method`, the estimator the rate came from. Each is None when nothing
    qualified.

    **A capacity comes from one medium**, Karoline's decision of 2026-10-07: plateaus are collected per
    medium (`media.identity`) and the medium with the most certified curves is the one published, named
    in `capacity_medium`, with every other medium's curves named in `capacity_left_out` rather than
    pooled in. `capacity_media` therefore holds exactly one label, and `capacity_other_media` says what
    else this organism has a plateau in, so a reader who wants that medium can ask for it in the second
    box. Pooling plateaus over media was how this worked before 0.3.0, and it put a diagonal from two
    chemistries beside off-diagonals measured in one of them.
    """
    merged: dict = {}
    for study_id, found in per_study:
        for nid, entry in found.items():
            # the rate's unit is set by the first study that GAVE a rate: a study with plateaus and no rate
            # (curves too short for the window) set it to "", and every later study's rates were then
            # dropped as another unit, the organism with them (found in review)
            at = merged.setdefault(nid, {"name": entry["name"], "unit": "", "values": [],
                                         "studies": [], "per_study": {}, "other_units": [],
                                         "method": entry.get("method", ""), "lags": [],
                                         "lag_method": entry.get("lag_method", ""),
                                         "by_medium": {}, "capacity_left_out": []})
            if entry.get("refused"):
                at.setdefault("refused", []).append(f"{study_id}: {entry['refused']}")
            if entry["values"] and not at["unit"]:
                at["unit"] = entry["unit"]
            if entry["values"] and entry["unit"] != at["unit"]:
                # a rate in another time unit is not converted; its study's plateaus have no time unit and
                # are kept below, where this `continue` used to drop them from every count (found in review)
                at["other_units"].append(f"{study_id} ({entry['unit']})")
            else:
                if entry["values"]:
                    at["values"] += list(entry["values"])
                    at["studies"].append(study_id)
                    at["per_study"][study_id] = median(entry["values"])
                at["lags"] += list(entry.get("lags") or [])
                for source, n in (entry.get("sources") or {}).items():
                    at.setdefault("sources", {})[source] = at.setdefault("sources", {}).get(source, 0) + n
            at["capacity_left_out"] += list(entry.get("capacity_left_out") or [])
            for key, found_here in (entry.get("capacity_by_medium") or {}).items():
                one = at["by_medium"].setdefault(key, {"label": found_here["label"], "labels": [], "groups": {}})
                for spelling in found_here.get("labels") or ():
                    if spelling not in one["labels"]:
                        one["labels"].append(spelling)
                # merged per unit and technique across studies; the group is chosen below (#292)
                for group_key, group in found_here["groups"].items():
                    mine = one["groups"].setdefault(group_key, {
                        "unit": group["unit"], "technique": group["technique"], "values": [], "falls": [],
                        "curves": [], "points": 0, "per_study": {}})
                    mine["values"] += list(group["values"])
                    mine["falls"] += list(group["falls"])
                    mine["curves"] += list(group["curves"])
                    mine["points"] += group["points"]
                    mine["per_study"][study_id] = median(group["values"])
    out = OrganismRates()
    for nid, at in merged.items():
        if not at["values"]:
            if at.get("refused"):
                # with the name the study gave, so a genus of such strains can say whose they were
                out.no_rate[nid] = (at["name"],
                                    "its monocultures' growth rates were left out: " + "; ".join(at["refused"]))
            continue
        # the medium with the most certified curves is the one published; a tie goes to the first label,
        # so the choice does not depend on the order the studies were read in
        order = sorted(at["by_medium"].items(),
                       key=lambda kv: (-sum(len(g["values"]) for g in kv[1]["groups"].values()), kv[1]["label"]))
        medium_chosen = order[0][1] if order else None
        left_out = list(at["capacity_left_out"])
        # one entry per curve, as every other entry here is: one entry per medium was counted as one curve
        # in "N curve(s) gave no capacity" and in capacity_curves_left_out (found in review)
        for _key, other in order[1:]:
            left_out += [(curve, f"its plateau is in {other['label']}, and this organism's capacity is taken "
                                 f"from {medium_chosen['label']}, where more curves reached a plateau; plateaus are "
                                 "not pooled across media, since a capacity sits beside off-diagonals "
                                 "measured in one of them")
                         for group in other["groups"].values() for curve in group["curves"]]
        chosen, others, tie = choose_capacity_group(list(medium_chosen["groups"].values()) if medium_chosen else [])
        for group in others:
            left_out += [(curve, f"its plateau is in {group['unit']} by {_technique(group)}, and "
                                 + (tie if tie else
                                    f"this organism's capacity is taken from {chosen['unit']} by "
                                    f"{_technique(chosen)}, which has more time points ({chosen['points']} "
                                    f"against {group['points']})"
                                    if chosen["points"] != group["points"] else
                                    f"this organism's capacity is taken from {chosen['unit']} by "
                                    f"{_technique(chosen)}, with as many time points and more curves")
                                 + "; plateaus are compared only within one technique and unit")
                         for curve in group["curves"]]
        if medium_chosen is not None:
            chosen = dict(chosen or {}, label=medium_chosen["label"], labels=medium_chosen["labels"]) \
                if chosen else None
        out[nid] = {"name": at["name"], "rate": median(at["values"]), "unit": at["unit"],
                    "n": len(at["values"]), "studies": at["studies"], "per_study": at["per_study"],
                    "other_units": at["other_units"], "method": at["method"],
                    "lag": median(at["lags"]) if at["lags"] else None, "lag_n": len(at["lags"]),
                    "lag_method": at["lag_method"] if at["lags"] else "",
                    # where the rates came from: "per-strain", or "culture-level <technique>" for a
                    # monoculture measured only as a whole culture, with how many replicates each (#140)
                    "rate_sources": dict(at.get("sources") or {}),
                    "capacity": median(chosen["values"]) if chosen else None,
                    "capacity_unit": chosen["unit"] if chosen else "",
                    # the technique the plateau was measured by, and the time points behind it (#292)
                    "capacity_technique": chosen["technique"] if chosen else "",
                    "capacity_points": chosen["points"] if chosen else 0,
                    "capacity_tie": tie,
                    "capacity_n": len(chosen["values"]) if chosen else 0,
                    # how far the curves behind this plateau had fallen from their peak, merged the same
                    # way as the plateau itself: 1 is a curve that ended at its peak (Karoline, 2026-10-07)
                    "capacity_fall": median(chosen["falls"]) if chosen and chosen["falls"] else None,
                    "capacity_per_study": dict(chosen["per_study"]) if chosen else {},
                    "other_capacity_units": [f"{g['unit']} by {_technique(g)}" for g in others],
                    "capacity_left_out": left_out,
                    # one medium, never pooled (Karoline, 2026-10-07): the label of the medium the
                    # plateau was measured in, and what else this organism has a plateau in
                    "capacity_medium": chosen["label"] if chosen else "",
                    # every spelling the plateaus behind it were recorded under: more than one means the
                    # alias table merged two names that disagree, which is said rather than assumed
                    "capacity_medium_spellings": list(chosen["labels"]) if chosen else [],
                    "capacity_media": [chosen["label"]] if chosen else [],
                    "capacity_other_media": [other["label"] for _key, other in order[1:]]}
        if medium_chosen is not None and chosen is None:
            # the medium had plateaus and none could be chosen: its name is still what a reader asks for
            out[nid]["capacity_other_media"] = [label for _key, m in order for label in [m["label"]]]
        # a rate from a culture-level count says so where every consumer already reads the capacity's
        # provenance: growth_rates.csv's capacity_source, the gLV payload's carrying_capacity_source and
        # the report, without a new field in the released grownet.glv/v1 (found in review)
        # only when the rate rests on culture-level counts alone: beside per-strain curves the capacity is
        # missing because those never plateaued, not because of the count (found in review)
        sources = at.get("sources") or {}
        if sources and "per-strain" not in sources and out[nid]["capacity"] is None:
            out[nid]["capacity_source"] = (CULTURE_NONE + " " + ", ".join(
                f"{k.removeprefix('culture-level ')} count ({n} replicate(s))" for k, n in sorted(sources.items()))
                + ", which never gives a capacity")
    return out


_QUOTED = re.compile(r'["\u201c\u201d\']([^"\u201c\u201d\']+)["\u201c\u201d\']')


def _quoted(text: str) -> set:
    """The names a description quotes, as 'controls of the "bhri" experiment' quotes bhri."""
    return {q.strip().casefold() for q in _QUOTED.findall(text or "")}


def _qualifier(name: str) -> str:
    """The words of an experiment name before its last one, where studies put what sets a line apart:
    "Evolved AtCt" -> "evolved", "Ancestral At" -> "ancestral", "At" or "CtOa" -> "" (SMGDB00000013)."""
    return " ".join((name or "").casefold().split()[:-1])


# the word a description uses for the kind of culture; what precedes it names the organisms
_CULTURE_WORD = re.compile(r"\b(?:mono|co|bi)-?cultures?\b|\bcocultures?\b", re.I)


def _setting(description: str) -> str:
    """What a description says about how a culture was grown, with the organisms and the kind of culture
    taken out: the text after its culture word ("At monoculture grown on a minimal medium with 0.1% linoleic
    acid" -> "grown on a minimal medium with 0.1% linoleic acid"), or "" when it has none."""
    m = _CULTURE_WORD.search(description or "")
    return " ".join(description[m.end():].casefold().split()) if m else ""


def _choose_monocultures(groups: dict, exp: dict):
    """(the monoculture set a co-culture is compared with, how it was chosen), or (None, why) when that is
    not known. How: "only" (the one set there is), "named" or "qualifier".

    One set under the co-culture's recorded conditions: that one. Several, told apart only by their
    descriptions: the one whose description names the co-culture experiment, as study 7's controls do
    ('controls of the "bhri" experiment'); failing that, the one whose name carries the same qualifier as the
    co-culture's ("Evolved AtCt" with "Evolved At", "CtOa" with the plain "Ct", as in study 13); failing
    that, the one whose description words the growth the same way once the organisms and the kind of culture
    are taken out (`_setting`: study 14's "At+Ct co-culture grown on a minimal medium with 0.1% linoleic
    acid" with "At monoculture grown on a minimal medium with 0.1% linoleic acid"). Otherwise none is
    guessed (Karoline, 2026-09-27: "yes to 1-3", then "yes" to the qualifier rule; 2026-09-28: "Match
    identical wording").
    """
    if len(groups) == 1:
        return next(iter(groups.values())), "only"
    name = (exp.get("name") or "").strip().casefold()
    named = [g for g in groups.values() if any(name in _quoted(d) for d in g[3])]
    if len(named) == 1:
        return named[0], "named"
    qualifier = _qualifier(exp.get("name", ""))
    same = [g for g in groups.values() if {_qualifier(n) for n in g[4]} == {qualifier}]
    if not named and len(same) == 1:
        return same[0], "qualifier"
    setting = _setting(exp.get("description", ""))
    worded = [g for g in groups.values() if setting and any(_setting(d) == setting for d in g[3])]
    if not named and len(worded) == 1:
        return worded[0], "wording"
    labels = "; ".join(sorted({g[3][0][:70] for g in groups.values()}))
    return None, (f"{len(groups)} monoculture sets under this experiment's recorded conditions, told apart only by "
                  f"their descriptions ({labels}); none names this co-culture, so which one matches it is not "
                  "known and none is guessed")


def why_no_monoculture(index, node_id: str, exp: dict, base: str) -> str:
    """Why this experiment has no monoculture set, naming a medium that differs only in what was added.

    "No monoculture under this experiment's recorded conditions" is true and unhelpful when the
    monoculture is there in the unaltered medium: on SMGDB00000004 the co-cultures are recorded in mMCB
    with and without initial acetate while the monocultures are recorded in plain mMCB, so the strict
    rule refuses the comparison. The reader deserves to know that is what happened rather than that the
    data is missing (Karoline, 2026-10-07: "the strict medium matching ... should be applied everywhere
    where medium matching is done").
    """
    from .media import differing_alterations_of_keys

    cond, key = condition_key(exp)
    for other in sorted({other for (nid, other_cond, other) in index
                         if nid == node_id and other_cond == cond and other != key}):
        differ = differing_alterations_of_keys(key, other)
        if differ is None:
            continue
        mine, theirs = differ
        return (f"{base}; one was measured in the same base medium with {theirs or 'nothing added'} "
                f"where this experiment has {mine or 'nothing added'}, and an added or removed compound "
                "makes another environment, so the two are not compared. Name that experiment in the "
                "second box to read it on its own")
    return base


def _exp_id(exp: dict) -> str:
    return str(exp.get("id", exp.get("name", "")))


def _renamed(replicates, species: str):
    """The same replicates with their single curve named `species`.

    Monoculture and co-culture records are matched by node id (`strain_identities`), and one strain can
    carry different names in different records (taxon 411483 appears under two species names), so the name
    from the co-culture record is used for both. Only strains identified by name can pool genuinely
    different strains; such an edge is flagged `strains_pooled`.
    """
    out = []
    for replicate in replicates:
        curve = replicate.curves[0]
        if curve.species == species:
            out.append(replicate)
            continue
        renamed = GrowthCurve(species, curve.times, curve.values, curve.time_unit, curve.abundance_unit)
        notes = {species: replicate.notes[curve.species]} if curve.species in replicate.notes else {}
        out.append(Replicate([renamed], replicate.name, notes))
    return out


def classify(mean, outcome: str) -> str:
    """The direction of a comparison: facilitation or inhibition.

    `obligate` (the target's without-set did not grow in THIS comparison, by the no-growth rule) is the
    extreme of facilitation and `abolished` (its with-set did not grow) the extreme of inhibition; neither
    has a log2 ratio. Both are scoped to one comparison and say nothing about the organism elsewhere: on
    the corpus one pair is obligate in two conditions of a study and quantified in six others of the same
    study, once with the target reaching 3.5 times more WITHOUT the source than with it. That is a
    condition-dependent effect rather than a contradiction, and the word was read as a property of the
    organism until it was written down this way (2026-10-11).
    Otherwise the sign of the mean decides. A mean of exactly zero has no direction and is `neutral`, and
    is always absent (see `absence`). Whether the comparison counts as an interaction is `absence`'s
    business, not this function's.
    """
    if outcome == OBLIGATE:
        return "facilitation"
    if outcome == ABOLISHED:
        return "inhibition"
    if not mean:
        return "neutral"
    return "facilitation" if mean > 0 else "inhibition"


def effect_over_sd(mean, sd):
    """|log2 mean| / sd: the effect relative to its spread, the quantity the absence threshold k cuts.

    None when there is no log ratio (obligate, abolished) or no spread to divide by (a single replicate,
    or replicates that agree exactly).
    """
    if mean is None or sd is None or sd == 0:
        return None
    return abs(mean) / sd


def absence(mean, sd, outcome: str, k: float = ABSENCE_THRESHOLD):
    """`present` or `absent` under the absence threshold k (Karoline, option B on #54), or None.

    A comparison is absent when |log2 mean| < k * sd: its effect is smaller than k standard deviations
    of its own spread. k = 1 is the mean plus or minus sd rule; k = 0 marks nothing absent (except a mean
    of exactly zero), so everything can be exported and the cut tuned later on `effect_over_sd`. Obligate
    and abolished comparisons are present. With no spread estimate (a single replicate) the status is
    None: undetermined; such an edge is flagged single_replicate and shown. With zero spread and a
    non-zero mean the comparison is present.
    """
    if outcome in (OBLIGATE, ABOLISHED):
        return PRESENT
    if sd is None:
        return None          # checked before the zero mean: with no spread nothing can be decided
    if not mean:
        return ABSENT
    return ABSENT if abs(mean) < k * sd else PRESENT


def absolute_values(c: dict) -> tuple:
    """(with, without): the metric itself in each set, not its log2 ratio (#123).

    The comparison is a difference of means of log2 values, so 2 to that mean is the geometric mean of
    the metric in that set, and the ratio of the two is exactly the arc's strength. A set that did not
    grow has no log2 values and its value is 0, which is a SENTINEL rather than a measurement under any
    metric but a rate. Under a growth rate the 0 is measured, which is what #123 settled and what the
    formula below needs. Under `auc` or `max`, the shipped default being `auc`, the set did grow and
    failed a rule about how much, so its real value is above 0 and `bounded_strength` on the same arc
    carries how far: on the corpus the 15 censored arcs are all `auc`, all carry 0 here, and their own
    bounds put the without-side at up to 65 per cent of the with-side (2026-10-11). The 0 records that
    the no-growth rule rejected the set, and the outcomes obligate and abolished record which set:
    `A_ij = (r_with - r_without) / x_j_star` is then a measurement where the log2 ratio does not exist.
    """
    with_log2, without_log2 = c.get("with_log2") or [], c.get("without_log2") or []
    outcome = c.get("outcome")
    first = 2 ** mean(with_log2) if with_log2 else (0.0 if outcome == ABOLISHED else None)
    second = 2 ** mean(without_log2) if without_log2 else (0.0 if outcome == OBLIGATE else None)
    return first, second


def bounded_strength(c: dict) -> tuple:
    """(the log2 bound a censored comparison's cell holds, the rule behind it), or (None, "").

    A censored comparison has no ratio, because one side did not grow. The no-growth rule that said so
    bounds that side's metric (`interaction.no_growth_bound`), so the ARC carries a measured bound rather
    than a stated extreme, while the matrix cell holds NA (#129, settled 2026-10-08): the growing side's
    own geometric mean over that bound, with the sign of the outcome. An obligate pair gives a lower
    bound (at least this much facilitation) and an abolished one an upper bound (at most this much
    inhibition).
    """
    bound = c.get("bound") or {}
    # the rule travels even when there is no bound. `no_growth_bound` computes a reason when it cannot
    # measure a start ("the no-growth rule left no measured start to bound this set by") and this threw
    # it away, so a live censored arc published `bound_rule: ""`: on the corpus the *S. thermophilus*
    # arc, whose STneg monoculture starts at 0 in every replicate. `bound_rule` is the only field that
    # can say why a censored arc has no bound, and `matrix._reports_an_extreme` tells its five shapes
    # apart by exactly this field, so an empty one made a fresh 2026 arc indistinguishable from a
    # network saved before the machinery existed (#249-class, found reviewing round 9).
    if not bound.get("value"):
        return None, bound.get("rule", "")
    growing = c["with_log2"] if c["outcome"] == OBLIGATE else c["without_log2"]
    if not growing:
        return None, bound.get("rule", "")
    size = mean(growing) - math.log2(bound["value"])
    if size <= 0:
        # the bound is weaker than the measurement it is compared with, so it does not put the effect
        # away from zero. That happens with an area, where a culture that did not grow still carries the
        # area of its own inoculum; `max` and a growth rate are bounded tightly (#129).
        return None, (f"{bound['rule']}, which does not bound this effect away from zero: the arc carries "
                      "no bound and its cell is NA, and a comparison on the maximum or on the growth rate "
                      "bounds it tightly")
    return (round(size, 4) if c["outcome"] == OBLIGATE else round(-size, 4)), bound["rule"]


def _record(source: str, target: str, c: dict, method: str, quality: list, cautions: list, notes: list,
            cond: str, evidence, community, experiments, study_id, study_meta, identities=None,
            mode: str = BATCH, medium: str = "", partner: dict = None, capacity: dict = None,
            collection_time: str | None = None) -> dict:
    """One edge record from a comparison `c` (mean, sd, se, n_with, n_without, outcome, with_log2,
    without_log2), the shape `records_to_network` reads.

    `partner`, when given, is what `partner_abundances` found for the source beside the target: the
    abundance x_j* a gLV coefficient divides by (#118). It is an extra number about the same comparison,
    so a comparison whose partner was not measured keeps its arc, with the reason beside it.
    """
    mean, sd = c["mean"], c["sd"]
    _absolute = absolute_values(c)
    _bound = bounded_strength(c)
    test = welch(c["with_log2"], c["without_log2"])
    ratio = effect_over_sd(mean, sd)
    identities = identities or {}
    src, tgt = _identity(identities, source), _identity(identities, target)
    return {
        "source": src["id"], "source_name": src.get("name") or source,
        "target": tgt["id"], "target_name": tgt.get("name") or target,
        "source_taxon_id": src["taxon_id"], "source_species": src["species"], "source_identity": src["identity"],
        "target_taxon_id": tgt["taxon_id"], "target_species": tgt["species"], "target_identity": tgt["identity"],
        "source_taxon_id_refused": src.get("taxon_id_refused", ""),
        "target_taxon_id_refused": tgt.get("taxon_id_refused", ""),
        "effect": classify(mean, c["outcome"]),
        "strength": None if mean is None else round(mean, 4),
        "weight": None if mean is None else round(abs(mean), 4),
        "effect_over_sd": None if ratio is None else round(ratio, 4),
        "status": None,                 # present or absent, set at output from the threshold k
        "q_value": None,                # p_value corrected for multiple testing, set at output
        "significance": None,           # -log10(q_value), set at output
        "p_value": None if test is None else test["p"],
        "sd": None if sd is None else round(sd, 4),
        "se": None if c["se"] is None else round(c["se"], 4),
        "n_with": c["n_with"], "n_without": c["n_without"],
        "outcome": c["outcome"], "metric": method,
        "quality": quality, "cautions": cautions, "notes": notes, "cultivation_mode": mode,
        "medium": medium,
        "partner_abundance": (partner or {}).get("value"),
        "partner_abundance_unit": (partner or {}).get("unit", ""),
        "partner_abundance_n": (partner or {}).get("n"),
        "partner_abundance_left_out": list((partner or {}).get("skipped", ())),
        # the two absolute numbers the strength is the ratio of, and the target's own plateau in the
        # co-culture, which together fit a row that a ratio cannot (#123)
        "metric_with": _absolute[0], "metric_without": _absolute[1],
        "metric_unit": metric_unit(method, *(c.get("units") or ("", ""))),
        "technique": c.get("technique", ""),
        # when the supernatant was collected, on a spent-medium arc, and None on every other: there is no
        # supernatant behind a co-culture or a drop-out to have collected (#359)
        "collection_time": collection_time,
        # the interval both sides were measured over, which an area depends on (#213)
        "window": (None if not c.get("window") else round(c["window"][1] - c["window"][0], 6)),
        "window_unit": (c.get("units") or ("", ""))[1] if c.get("window") else "",
        "strength_bound": _bound[0], "bound_rule": _bound[1],
        "target_capacity": (capacity or {}).get("value"),
        "target_capacity_unit": (capacity or {}).get("unit", ""),
        "target_capacity_n": (capacity or {}).get("n"),
        "condition": cond,
        "method": (SPENT_METHOD if interaction.SPENT_MEDIUM in as_evidence(evidence)
                   else REPLICATE_METHOD).format(metric=method),
        # a list of every kind the arc rests on from v7, so one value from a caller reads as the list of
        # that one and a merge is a union rather than a choice (#367)
        "evidence": list(as_evidence(evidence)), "community": sorted(_identity(identities, m)["id"] for m in community),
        "experiments": list(experiments),
        "study_id": study_id, **study_meta,
    }


def _spike_notes(flagged, target: str) -> list:
    return [f"{f['role']} replicate {f['replicate']} left out: implausible spike, maximum "
            f"{f['ratio']:.0f} times its neighbors at {', '.join(f'{t:g}' for t in f['times'])}"
            for f in flagged if f["species"] == target]


def _no_growth_kwargs(no_growth) -> dict:
    alpha, factor = no_growth or (None, None)
    return {"no_growth_alpha": alpha, "no_growth_factor": factor}


def _pairwise(client, exp, monos, method, spike_factor, study_id, study_meta, records, skipped,
              identities=None, no_growth=None, variants=1,
              capacity_max_fall: float = CAPACITY_MAX_FALL) -> None:
    """The edges of one two-member co-culture against the monocultures of its members."""
    a, b = _members(exp)
    cond = exp.get("name", "")
    co_reps, skips = replicates_for_experiment(client, exp, spike_factor)
    skipped += skips
    sets, pooled, origin, matched = {}, {}, {}, set()
    for species in (a, b):
        key = (_identity(identities or {}, species)["id"], *condition_key(exp))
        groups = monos.get(key, {})
        chosen, how = _choose_monocultures(groups, exp) if groups else (None, "")
        why = "" if chosen else how
        if how in ("named", "qualifier", "wording"):
            matched.add(species)          # the match with this co-culture is recorded, by name
        found, strains, ids = (chosen[0], chosen[1], chosen[2]) if chosen else ([], set(), [])
        if not groups:
            skipped.append((f"{a} with {b} [{cond}]",
                            why_no_monoculture(
                                monos, key[0], exp,
                                f"no monoculture replicates for {species} under this experiment's "
                                "conditions")))
        elif not chosen:
            skipped.append((f"{a} with {b} [{cond}]", f"{species}: {why}"))
        sets[species] = _renamed(found, species)
        pooled[species] = len(strains) > 1 and not key[0].startswith("ncbi:")
        origin[species] = ids
    if not (sets[a] and sets[b] and co_reps):
        if not co_reps:
            skipped.append((f"{a} with {b} [{cond}]", "no usable co-culture replicates"))
        return
    try:
        result = interaction_strength(sets[a], sets[b], co_reps, a, b, method=method, spike_factor=spike_factor,
                                      **_no_growth_kwargs(no_growth))
    except ValueError as e:
        skipped.append((f"{a} with {b} [{cond}]", str(e)))
        return
    skipped += result["skipped"]
    for key, (source, target) in (("species_a", (b, a)), ("species_b", (a, b))):
        side = result[key]
        if side["outcome"] == NO_GROWTH:
            skipped.append((f"{source} -> {target} [{cond}]", f"no growth ({method}) in either set"))
            continue
        if side["outcome"] == UNUSABLE:
            skipped.append((f"{source} -> {target} [{cond}]",
                            side.get("reason") or "every replicate of a set was left out (see above)"))
            continue
        c = {"mean": side["mean"], "sd": side["sd"], "se": side["se"], "outcome": side["outcome"],
             "n_with": side["n_co"], "n_without": side["n_mono"],
             "with_log2": side["co_log2"], "without_log2": side["mono_log2"],
             "bound": side.get("bound"), "window": side.get("window"), "units": _units(co_reps, target),
             "technique": techniques_of([*co_reps, *sets[target]], target)}
        quality, cautions = _replicate_flags(c["n_with"], c["n_without"])
        cautions += stationary_cautions(side.get("stationary"), method, c["outcome"])
        cautions += zero_start_cautions(side.get("zero_start"), c["outcome"])
        if variants > 1 and not matched:
            # co-cultures of this pair under the same recorded conditions differ only in their description
            # (study 4's +Ac and -Ac), and nothing recorded says which one the monocultures match. When a
            # member's set was matched by name (study 7's controls, study 13's "Evolved" lines), the names
            # account for the variants, and the pair needs no caution
            cautions.append(CONDITIONS_UNVERIFIED)
        if pooled[target]:
            quality.append(STRAINS_POOLED)
        mode = cultivation(exp)
        if mode != BATCH:
            # with a metric the mode suits, the comparison holds and the arc is shown with a caution;
            # otherwise it was asked for with the advanced setting and stays low quality
            (cautions if method in METRICS_FOR_CONTINUOUS_CULTURE else quality).append(
                CONTINUOUS_CULTURE if method in METRICS_FOR_CONTINUOUS_CULTURE else NON_BATCH)
        kind, window = rates.fit_parts(method)
        # `_pairwise` already has the setting; both numbers were taking the raw co-culture replicates
        partner = partner_abundances(co_reps, target, source, kind, window, spike_factor)
        notes = _spike_notes(result["flagged"], target) + start_note(
            co_reps, sets[target], target, "in the co-culture", "in the monocultures")
        records.append(_record(source, target, c, method, quality, cautions,
                               notes, cond, "biculture", (a, b),
                               [_exp_id(exp), *origin[target]], study_id, study_meta, identities, mode,
                               media_identity(exp)["label"], partner,
                               target_capacity(co_reps, target, capacity_max_fall, spike_factor)))


# The metrics a spent-medium comparison may use, which is Karoline's decision of 2026-12-20 in full: "only
# for the area-under-the-curve or maximum metric, never for a growth rate or a carrying capacity". Both
# sides may be a culture-level proxy, and a rate depends on the proxy's linearity where a ratio of the same
# proxy does not.
SPENT_METRICS = ("auc", "max")


def _single_strain_replicates(client, exp, species: str, spike_factor: float, skipped: list) -> list:
    """The replicates of a single-strain run, per-strain series where there are any and the whole culture's
    trace otherwise (`ratio_trace_replicates`, which may read optical density for a ratio)."""
    found, skips = replicates_for_experiment(client, exp, spike_factor)
    if found:
        skipped += skips
        return found
    found, skips = ratio_trace_replicates(client, exp, species)
    skipped += skips
    return found


def _spent_medium(client, exp, design, controls, method, spike_factor, study_id, study_meta, records,
                  skipped, identities=None, no_growth=None) -> None:
    """The arc of one spent-medium run: the donor's effect on the recipient through what it left behind.

    `design` is `spent.read`'s reading of the run and `controls` the recipient's own monocultures in the
    plain medium on the same carbon source. One arc, from the donor to the recipient, with evidence
    `spent_medium` and no partner abundance: the donor is not in the vessel, so there is nothing of it to
    average over the window.
    """
    source, target = design.donor_strain, design.recipient
    cond = exp.get("name", "")
    label = f"{source} -> {target} [{cond}]"
    in_spent = _single_strain_replicates(client, exp, target, spike_factor, skipped)
    in_plain = [r for control in controls
                for r in _single_strain_replicates(client, control, target, spike_factor, skipped)]
    if not in_spent or not in_plain:
        skipped.append((label, "no usable replicates in the spent medium" if not in_spent else
                        "no usable replicates of the monoculture in the plain medium"))
        return
    side = interaction.spent_medium_strength(in_spent, in_plain, target, method=method,
                                             spike_factor=spike_factor, **_no_growth_kwargs(no_growth))
    skipped += side["skipped"]
    if side["outcome"] == NO_GROWTH:
        skipped.append((label, f"no growth ({method}) in the spent medium and none in the plain medium"))
        return
    if side["outcome"] == UNUSABLE:
        skipped.append((label, side.get("reason") or "every replicate of a set was left out (see above)"))
        return
    c = {"mean": side["mean"], "sd": side["sd"], "se": side["se"], "outcome": side["outcome"],
         "n_with": side["n_with"], "n_without": side["n_without"],
         "with_log2": side["with_log2"], "without_log2": side["without_log2"],
         "bound": side.get("bound"), "window": side.get("window"), "units": _units(in_spent, target),
         "technique": techniques_of([*in_spent, *in_plain], target)}
    quality, cautions = _replicate_flags(c["n_with"], c["n_without"])
    cautions += stationary_cautions(side.get("stationary"), method, c["outcome"])
    cautions += zero_start_cautions(side.get("zero_start"), c["outcome"])
    mode = cultivation(exp)
    if mode != BATCH:
        (cautions if method in METRICS_FOR_CONTINUOUS_CULTURE else quality).append(
            CONTINUOUS_CULTURE if method in METRICS_FOR_CONTINUOUS_CULTURE else NON_BATCH)
    notes = _spike_notes(side["flagged"], target) + start_note(
        in_spent, in_plain, target, "in the spent medium", "in the plain medium")
    records.append(_record(source, target, c, method, quality, cautions, notes, cond,
                           interaction.SPENT_MEDIUM, [target],
                           [_exp_id(exp), *(_exp_id(ctrl) for ctrl in controls)], study_id, study_meta,
                           identities, mode, media_identity(exp)["label"], None, None,
                           # the collection time is a field of its own from v6, so it is not also a note:
                           # one place for a reader to look, and one to keep right (#359)
                           design.collection_time))


def spent_designs(exps, method: str, skipped: list) -> list:
    """(experiment, design, controls) for every spent-medium run of a study that can give an arc.

    A run whose donor cannot be placed, whose donor and recipient are the same species, or that has no
    control is reported here and yields nothing. Karoline put the self runs out of scope on 2026-12-20:
    they "would measure intra-specific competition (diagonal of the interaction matrix)". The rule is the
    species and not the one strain record, so it also refuses a run between two strains that are two
    nodes of this network (15 of SMGDB00000024's 30 self runs are such a pair) -- which is the seventh
    open question of docs/METHOD_NOTES.md.
    """
    strains = spent.strains_of(exps)
    designs = []
    for exp in exps:
        design, why = spent.read(exp, strains)
        # The id as well as the name: a refusal is a line for whoever will go and fix mGrowthDB, and the
        # API is addressed by the id, which a derived arc prints but a refusal did not (found in review,
        # 2026-12-22).
        eid = _exp_id(exp)
        label = f"{exp.get('name') or eid}" + (f" ({eid})" if exp.get("name") and eid else "")
        if design is None:
            if why:
                skipped.append((label, why))
            continue
        if method not in SPENT_METRICS:
            skipped.append((label, f"a spent-medium comparison is derived on {' or '.join(SPENT_METRICS)} "
                                   f"and not on {method}: the curves may be a culture-level proxy"))
            continue
        if design.self_run:
            # NOT "the diagonal of the interaction matrix": the rule is about the species, and two strains
            # of one species can be two nodes of this network, 15 runs of SMGDB00000024 among them, whose
            # comparison would sit off the diagonal. The sentence says what the rule is (found in review,
            # 2026-12-22).
            skipped.append((f"{design.donor_strain} -> {design.recipient} [{label}]",
                            f"the donor and the recipient are both {spent.species_label(design)}, so this "
                            "run measures competition within one species, which is out of scope for this "
                            "tool, whether or not the two strains are one node of this network"))
            continue
        controls = spent.plain_controls(design, exps)
        if not controls:
            # Where the run states no carbon source, that is the reason, and not a missing monoculture:
            # SMGDB00000022 holds a monoculture in plain mBHI for every one of its ten members, and 56 of
            # its runs were told there is none "on this carbon source", a search this cannot even make
            # since neither side names a carbon source (found in review, 2026-12-21)
            # and it names what `plain_controls` looked for: the compound without its amount, which is
            # what that search matches on, and the strain record and base medium it also requires, so a
            # reader who goes to the study looks for the same thing the tool looked for (found in
            # review, 2026-12-22: the sentence printed "1% lacto-n-tetraose" and named neither)
            skipped.append((f"{design.donor_strain} -> {design.recipient} [{label}]",
                            f"no monoculture of {design.recipient}, that strain record and not another "
                            f"of the species, in {design.base_medium} on "
                            f"{spent.carbon_compound(design.carbon_source)} to compare with"
                            if design.carbon_source else
                            "the run does not say what the donor was grown on, and the comparison is "
                            "against the recipient in the plain medium on that same carbon source, so "
                            "there is no control to pair it with"))
            continue
        designs.append((exp, design, controls))
    return designs


def start_note(with_reps, without_reps, target: str, with_side: str, without_side: str) -> list:
    """The note saying what `target` was inoculated at on each side of a comparison, or that it could not be
    read. Reported, never matched on (Karoline, 2026-10-08, #172); the integrated form wrote it and the
    replicate form did not, so the default derivation's arcs, drop-out ones included, never said that their
    two sides began far apart (#297). The wording is the integrated form's. Where a side has no positive
    first value, or the sides are in different units, the arc says so: silence read as "the densities
    matched" (Craig's agent)."""
    from .integrated import starting_densities
    got = starting_densities(with_reps, without_reps, target)
    if not got:
        return [f"the starting density of {target} could not be compared {with_side} and {without_side}: a "
                "side has no positive first value, or the two are in different units"]
    return [f"started at {got['co']:.3g} {got['unit']} {with_side} and {got['mono']:.3g} {without_side}, a "
            f"factor of {got['ratio']:.2f}" + (", so the two sides of this comparison did not begin at the "
                                                "same density" if got["ratio"] > 3 else "")]


def run_group(exp: dict) -> str:
    """What must agree, besides the structured conditions, for experiments to be replicates of each other.

    mGrowthDB does not detail medium components well: in SMGDB00000004 `RI_BH +Ac` and `RI_BH -Ac` (with
    and without initial acetate) have identical conditions, and only the description tells them apart
    (Karoline, on #47). So experiments of one community are pooled only when their descriptions also agree,
    ignoring a trailing run number, which is how duplicate runs are told apart ("All 1", "All 2"). Pooling
    similar but not identical conditions would need a good description of them, and is not done for now.
    """
    text = (exp.get("description") or exp.get("name") or "").strip()
    return re.sub(r"[\s_-]*\d+$", "", text).casefold()


def dropout_designs(exps, skipped) -> list:
    """The drop-out designs among a study's experiments: [(members, full experiments, {removed: experiments})].

    A design is a community of three or more members (the full community) together with experiments under
    the same conditions that each hold it minus exactly one member. Experiments of one community are
    pooled when they are replicates: identical conditions and the same `run_group`. Otherwise they give
    separate arcs, so a full community or a drop-out with several groups takes part in several designs.
    Not every member needs a drop-out (Karoline, on #47). A community of more than two members that is
    neither a full community with a drop-out nor a drop-out of one is reported, with what was missing.
    """
    by_condition = {}
    for exp in exps:
        members = frozenset(_members(exp))
        if len(members) >= 2:
            groups = by_condition.setdefault(condition_key(exp), {}).setdefault(members, {})
            groups.setdefault(run_group(exp), []).append(exp)
    designs, used = [], set()
    for communities in by_condition.values():
        for members, full_groups in communities.items():
            if len(members) < 3:
                continue
            partners = {r: list(communities[members - {r}].values())
                        for r in sorted(members) if members - {r} in communities}
            if not partners:
                continue
            for full in full_groups.values():
                remaining = {r: list(groups) for r, groups in partners.items()}
                while any(remaining.values()):
                    # one group per removed member per design; a member with several groups takes more designs
                    drops = {r: groups.pop(0) for r, groups in remaining.items() if groups}
                    designs.append((members, full, drops))
                used.update(id(e) for e in full)
            used.update(id(e) for groups in partners.values() for group in groups for e in group)
    for exp in exps:
        if len(_members(exp)) > 2 and id(exp) not in used:
            skipped.append((exp.get("name", ""), f"community of {len(_members(exp))} members with no drop-out "
                            "experiment (the community without one member) under the same conditions, and "
                            "not itself a drop-out of one; no arcs derived"))
    return designs


def _community_replicates(client, exps, members, role, spike_factor, skipped) -> tuple:
    """(replicates holding exactly `members`, what else they measured) for pooled experiments.

    A curve for a strain outside the community (in mGrowthDB the removed member is still measured) is
    taken off the replicate. When it shows a positive signal it is returned in `detected`, as
    (replicate, strain, maximum), since the drop-out may not be clean (Karoline, on #47). A replicate
    missing a member's curve cannot be compared and is left out, with a reason.
    """
    replicates, detected = [], []
    for exp in exps:
        reps, skips = replicates_for_experiment(client, exp, spike_factor)
        skipped += skips
        for rep in reps:
            outside = [c for c in rep.curves if c.species not in members]
            detected += [(rep.name, c.species, max(c.values)) for c in outside if max(c.values) > 0]
            missing = sorted(set(members) - set(rep.species))
            if missing:
                skipped.append((f"{exp.get('name', '')}: {rep.name}",
                                f"{role} replicate has no usable curve for {', '.join(missing)}; left out"))
                continue
            kept = [c for c in rep.curves if c.species in members]
            replicates.append(Replicate(kept, rep.name, {k: v for k, v in rep.notes.items() if k in members}))
    return replicates, detected


def _detected_note(role: str, detected) -> str:
    found = ", ".join(f"{strain} in replicate {name} (maximum {peak:g})" for name, strain, peak in detected)
    return f"a strain outside the {role} was measured with a positive signal: {found}"


def _common_start(full, dropouts, skipped) -> tuple:
    """(full, dropouts) unchanged, with every curve that starts after the design's usual start reported.

    Curves are compared only from a common start time (Karoline's specification, #1). A member whose first
    measurement is missing leaves its replicate out of that member's own arcs only
    (`interaction.dropout_interaction_strengths`); the replicate still serves every other member (Karoline,
    2026-09-28: "Only for its own arcs"). The usual start is the most common first time point in the design.
    """
    reps = [*full, *(r for group in dropouts.values() for r in group)]
    firsts = Counter(c.times[0] for r in reps for c in r.curves)
    if len(firsts) < 2:
        return full, dropouts
    start = firsts.most_common(1)[0][0]

    def report(role, replicates):
        for rep in replicates:
            late = [c for c in rep.curves if not math.isclose(c.times[0], start, abs_tol=1e-9)]
            if late:
                skipped.append((f"{role} replicate {rep.name}", "curve(s) starting after the common start "
                                f"{start:g}: " + ", ".join(f"{c.species} at {c.times[0]:g}" for c in late)
                                + "; this replicate is left out of those species' own arcs only, since curves "
                                "are compared only from a common start"))

    for r, group in dropouts.items():
        report(f"community without {r}", group)
    report("full community", full)
    return full, dropouts


def _variants(exps) -> dict:
    """(members, recorded conditions) -> how many description variants (`run_group`) of that community a
    study holds: more than one means experiments that differ only in their description."""
    groups = {}
    for exp in exps:
        groups.setdefault((frozenset(_members(exp)), *condition_key(exp)), set()).add(run_group(exp))
    return {key: len(g) for key, g in groups.items()}


def _dropout(client, design, method, spike_factor, study_id, study_meta, records, skipped,
             identities=None, no_growth=None, variants=None) -> None:
    """The arcs of one drop-out design, from `grownet.interaction.dropout_interaction_strengths`."""
    members, full_exps, drops = design
    label = f"drop-out design of {len(members)} members ({', '.join(e.get('name', '') for e in full_exps)})"
    full, full_detected = _community_replicates(client, full_exps, members, "full community",
                                                spike_factor, skipped)
    dropouts, detected = {}, {}
    for removed, exps in drops.items():
        reps, found = _community_replicates(client, exps, members - {removed}, f"community without {removed}",
                                            spike_factor, skipped)
        if reps:
            dropouts[removed], detected[removed] = reps, found
        else:
            skipped.append((f"{label}, without {removed}", "no usable replicates"))
    full, dropouts = _common_start(full, dropouts, skipped)
    if not full or not dropouts:
        skipped.append((label, "no usable full community replicates" if not full else "no usable drop-out"))
        return
    try:
        result = dropout_interaction_strengths(full, dropouts, method=method, spike_factor=spike_factor,
                                               **_no_growth_kwargs(no_growth))
    except ValueError as e:
        skipped.append((label, str(e)))
        return
    skipped += result["skipped"]
    for arc in result["arcs"]:
        removed, target = arc["source"], arc["target"]
        arc = {**arc, "units": _units(full, target),
               "technique": techniques_of([*full, *dropouts.get(removed, ())], target)}
        quality, cautions = _replicate_flags(arc["n_with"], arc["n_without"])
        cautions += stationary_cautions(arc.get("stationary"), method, arc["outcome"])
        cautions += zero_start_cautions(arc.get("zero_start"), arc["outcome"])
        notes = _spike_notes([f for f in result["flagged"] if f["role"] in ("full community",
                              f"community without {removed}")], target)
        if full_detected or detected[removed]:
            quality.append(REMOVED_MEMBER_DETECTED)
            if full_detected:
                notes.append(_detected_note("full community", full_detected))
            if detected[removed]:
                notes.append(_detected_note(f"community without {removed}", detected[removed]))
        mode = cultivation(full_exps[0])
        if mode != BATCH:
            (cautions if method in METRICS_FOR_CONTINUOUS_CULTURE else quality).append(
                CONTINUOUS_CULTURE if method in METRICS_FOR_CONTINUOUS_CULTURE else NON_BATCH)
        # the full community or this drop-out comes in variants told apart only by their descriptions, so
        # which drop-out goes with which full community is not recorded (Karoline, 2026-09-27)
        # the same key `_variants` builds, which carries the medium by the strict rule: looking up a
        # 2-tuple against a 3-tuple missed every time and silently turned the caution off (2026-10-07)
        key = condition_key(full_exps[0])
        if (variants or {}).get((frozenset(members), *key), 1) > 1 or \
                (variants or {}).get((frozenset(members - {removed}), *key), 1) > 1:
            cautions.append(CONDITIONS_UNVERIFIED)
        # "the source", not mGrowthDB's own string for the removed member: the arc line, the page, the
        # matrix and the rates table all name a node once, and this clause named the record instead, so
        # an All report said "Bacteroides thetaiotaomicron Cato VIP 5482 -> ..." and then "without
        # Bacteroides thetaiotaomicron VPI-5482" of one organism, 23 times, where mGrowthDB spells one
        # taxon two ways across two studies. The arc the note sits under names the source already
        # (found in review, 2026-12-22).
        notes += start_note(full, dropouts.get(removed, ()), target, "in the full community",
                            "without the source")
        cond = ", ".join(e.get("name", "") for e in drops[removed])
        experiments = [_exp_id(e) for e in [*full_exps, *drops[removed]]]
        records.append(_record(removed, target, arc, method, quality, cautions, notes, cond, arc["evidence"],
                               members, experiments, study_id, study_meta, identities, mode,
                               media_identity(full_exps[0])["label"]))


def _wanted(exps, keep) -> set:
    """The member names `keep(name, taxon id)` accepts, over a study's experiments."""
    return {s.get("name") for exp in exps for s in exp.get("communityStrains", [])
            if s.get("name") and keep(s.get("name"), s.get("NCBId"))}


def relevant_experiments(exps, keep, dropout: bool = True) -> list:
    """The experiments a derivation limited to `keep` reads: monocultures of kept strains, two-member
    co-cultures of two kept strains, and every experiment of a drop-out design holding at least two kept
    members. A design is kept whole, since its common start is taken over all its drop-outs, so leaving
    one out could change which replicates are compared. With `keep` None: every experiment that can take
    part in a comparison, so every one with two or more members, and the monocultures of strains that
    appear in a two-member co-culture of the study, by the strain identity `_mono_index` keys them with (so
    renamed and pooled strains match as there); a monoculture no co-culture is compared with is not read
    (audit of 2026-09-28: All read 2195 replicates, many of studies with only monocultures)."""
    if keep is None:
        identities = strain_identities(exps, [])
        partners = {_identity(identities, m)["id"] for exp in exps if len(_members(exp)) == 2
                    for m in _members(exp)}
        return [exp for exp in exps if len(_members(exp)) != 1
                or _identity(identities, _members(exp)[0])["id"] in partners]
    wanted = _wanted(exps, keep)
    ids = set()
    for exp in exps:
        members = set(_members(exp))
        if (len(members) == 1 and members <= wanted) or (len(members) == 2 and members <= wanted):
            ids.add(id(exp))
    if dropout:
        for members, full, drops in dropout_designs(exps, []):
            if len(members & wanted) >= 2:
                ids.update(id(e) for e in [*full, *(e for group in drops.values() for e in group)])
    return [exp for exp in exps if id(exp) in ids]


def interactions_from_replicates(client, study: dict, exps: list, study_id: str = None,
                                 method: str = "auc", spike_factor: float = SPIKE_FACTOR,
                                 dropout: bool = True, include_non_batch: bool = False,
                                 no_growth_alpha: float = None, no_growth_factor: float = None, keep=None,
                                 selection=None, capacity_max_fall: float = CAPACITY_MAX_FALL,
                                 spent_medium: bool = True):
    """The specified comparison, run on a study: (records, skipped).

    Three designs give edges. Each two-member co-culture is compared with the monoculture replicates of
    its members under the same conditions (`grownet.interaction.interaction_strength`, evidence
    `biculture`). Each drop-out design (`dropout_designs`) compares the full community with the community
    without one member (`grownet.interaction.dropout_interaction_strengths`, evidence `dropout`), unless
    `dropout` is False. Drop-out arcs are included by default, labeled by evidence (Craig and Karoline,
    register item 2). Each spent-medium run (`spent_designs`) compares the recipient grown in a donor's
    cell-free supernatant with the same recipient's monoculture in the plain medium on the same carbon
    source (evidence `spent_medium`), unless `spent_medium` is False; one arc per carbon source, and never
    for a metric other than `SPENT_METRICS` (Karoline, 2026-12-20).

    Every edge carries its mean, sd, se and replicate counts, an effect from `classify`, `quality` flags
    that make it low quality, `cautions` that do not (two replicates on a side), `notes` (an excluded
    outlier), and the ids of the `experiments` it compares, so edges that share replicates can be told
    apart. One edge per experiment; merging edges is a separate decision. Filtering low-quality edges
    happens at output (`select_edges`), so nothing computed is lost. Only batch experiments are derived
    unless `include_non_batch` is set; every edge records its `cultivation_mode`, and a non-batch edge is
    flagged `non_batch` (Karoline, #42). `no_growth_alpha` and `no_growth_factor` set the no-growth rule
    (`grownet.interaction.grew`; None means the defaults there). `selection` is what the page's second box
    asks for, media, experiments or studies (`grownet.selection`, #113); None looks at everything.
    """
    no_growth = (no_growth_alpha, no_growth_factor)
    study_id = study_id or study.get("id")
    study_meta = {
        "study_citation": study.get("name", study_id),
        "study_url": study.get("url", ""),
        "study_license": "",
    }
    records, skipped = [], []
    if exps and all(len(_members(exp)) < 2 for exp in exps):
        # SMGDB00000015 holds 91 monocultures and nothing else: say so first, not only per replicate
        # A spent-medium run holds one strain too, and this sentence then told a reader of SMGDB00000022,
        # a study of 83 such runs, that an interaction needs a co-culture (found in review, 2026-12-21).
        spent_runs = sum(1 for exp in exps if spent.donor_phrase(exp))
        skipped.append((f"study {study_id}", f"only monocultures ({len(exps)} experiments of one strain each): "
                        "an interaction needs a co-culture or a community to compare with"
                        if not spent_runs else
                        f"every experiment holds one strain ({len(exps)} of them), of which {spent_runs} "
                        "grow one organism in another's spent medium: such a run gives an arc where the "
                        "study also holds that organism's monoculture in the plain medium on the same "
                        "carbon source, and the reasons below say which ones do not"))
    before_batch = list(exps or ())      # kept for the diagnosis below, not for deriving
    exps = _batch_only(exps, include_non_batch, skipped, method)
    # the second box: media, experiments or studies (#113). Identities and variants are still read from
    # every experiment, so matching a strain to its monocultures is unchanged by what is selected.
    identities = strain_identities(exps, skipped)
    exps = select_experiments(exps, selection, skipped, before=before_batch, study_id=study_id)
    # with `keep`, only what can give an interaction between kept strains is read (a search with "only the
    # species entered"); identities and variants still come from every experiment, so matching is unchanged
    relevant = {id(e) for e in relevant_experiments(exps, keep, dropout)}
    wanted = _wanted(exps, keep) if keep is not None else None
    monos = _mono_index(client, [e for e in exps if id(e) in relevant], skipped, spike_factor, identities)
    variants = _variants(exps)
    for exp in exps:
        if len(_members(exp)) == 2:
            if id(exp) not in relevant:
                if wanted is not None and set(_members(exp)) & wanted:
                    skipped.append((" with ".join(_members(exp)) + f" [{exp.get('name', '')}]",
                                    "not derived: the partner is not among the species entered"))
                continue
            _pairwise(client, exp, monos, method, spike_factor, study_id, study_meta, records, skipped,
                      identities, no_growth,
                      variants[(frozenset(_members(exp)), *condition_key(exp))],
                      capacity_max_fall)
    if dropout:
        for design in dropout_designs(exps, skipped):
            if wanted is not None and len(design[0] & wanted) < 2:
                continue
            _dropout(client, design, method, spike_factor, study_id, study_meta, records, skipped, identities,
                     no_growth, variants)
    elif any(len(_members(exp)) > 2 for exp in exps):
        skipped.append(("communities of more than two members", "drop-out designs switched off; no arcs derived"))
    if spent_medium:
        for exp, design, controls in spent_designs(exps, method, skipped):
            if wanted is not None and not {_identity(identities, design.donor_strain)["id"],
                                           _identity(identities, design.recipient)["id"]} <= wanted:
                continue
            _spent_medium(client, exp, design, controls, method, spike_factor, study_id, study_meta,
                          records, skipped, identities, no_growth)
    elif any(spent.donor_phrase(exp) for exp in exps):
        skipped.append(("spent-medium experiments", "spent-medium designs switched off; no arcs derived"))
    return records, skipped


def is_low_quality(record) -> bool:
    return bool(record.get("quality"))


# -log10 of a q-value of exactly zero is infinite, which no file format carries. Welch reports p = 0 when
# neither side varies and the means differ, so the case is real but extreme; it is reported as this cap.
SIGNIFICANCE_CAP = 15.0


def significance_of(q_value) -> float | None:
    """-log10(q): larger is stronger evidence, 0 at q = 1 (Karoline, 2026-10-03)."""
    if q_value is None:
        return None
    if q_value <= 0:
        return SIGNIFICANCE_CAP
    return round(min(SIGNIFICANCE_CAP, -math.log10(q_value)), 4)


def adjust_significance(records, correction: str = "bh") -> int:
    """Fill each record's `q_value` and `significance`, in place.

    `q_value` is the record's p-value corrected for multiple testing, and `significance` is -log10 of it,
    so a larger significance means stronger evidence and a style can map it continuously. `correction` is
    "bh" (Benjamini-Hochberg, the default) or "by" (Benjamini-Yekutieli, valid under any dependence
    between the tests).

    The family is every comparison tested in this derivation, edges, absences and low-quality ones alike,
    since all were tested. Returns the number of tests. Records without a p-value (a single replicate on
    a side) are not tests and keep both fields None.
    """
    tested = [r for r in records if r.get("p_value") is not None]
    adjust = CORRECTIONS[correction][1]
    for record, adjusted in zip(tested, adjust([r["p_value"] for r in tested]), strict=True):
        # significant figures, not decimal places: `round(q, 6)` published an adjusted p below 5e-7 as
        # exactly 0.0, which is the strongest q-value there is and passes any filter, and `significance`
        # then came out as infinity. A strong result should not be rounded into a certainty (#155 item 14)
        record["q_value"] = float(f"{adjusted:.6g}") if adjusted else 0.0
        record["significance"] = significance_of(record["q_value"])
    return len(tested)


# Low-quality flags that leave an edge out of the output by default (Karoline, on #40 and #54). A
# single-replicate edge is shown by default and marked in the Cytoscape style instead (Karoline, on #62):
# it keeps its flag and its undetermined status, since with no spread there is nothing to decide absence on.
HIDDEN_BY_DEFAULT = (STRAINS_POOLED, REMOVED_MEMBER_DETECTED, "non_batch")


def is_hidden_by_default(record) -> bool:
    return any(flag in HIDDEN_BY_DEFAULT for flag in record.get("quality", ()))


def select_edges(records, include_low_quality: bool = False, include_absent: bool = False) -> tuple:
    """(edges, hidden) at output: what every file and the Cytoscape push hold.

    Edges with a flag in HIDDEN_BY_DEFAULT are left out unless asked, and so are edges below the absence
    threshold (Karoline, 2026-10-03: "The arc number reported in Cytoscape is not identical to the arc
    number we see because of hidden arcs"). Leaving the absences out keeps one number: what the page
    shows, what a file holds and what Cytoscape counts are the same. `include_absent` puts them back for a
    reader who wants to move the threshold in Cytoscape on `effect_over_sd` without deriving again, which
    is why they were exported before (her option B on #54). Single-replicate edges stay: they are
    interactions whose spread is unknown, shown and marked. `hidden` counts both kinds.
    """
    edges, hidden = [], {"low_quality": 0, "absent": 0}
    for record in records:
        if is_hidden_by_default(record) and not include_low_quality:
            hidden["low_quality"] += 1
        elif record.get("status") == ABSENT and not include_absent:
            hidden["absent"] += 1
        else:
            edges.append(record)
    return edges, hidden


# The fields that describe one comparison rather than a pair: a merged arc keeps them only where all its arcs
# agree (`_merged`). Window, metric values and vs_other_removals are handled beside them.
COMPARISON_FIELDS = (
    "strength_bound", "bound_rule", "target_capacity", "target_capacity_unit", "target_capacity_n",
    "coefficient", "coefficient_unit", "coefficient_sd", "coefficient_n", "coefficient_sd_from_rate_stage",
    "fit_r2", "fit_condition", "fit_null_r2", "fit_window_share", "rate_mismatch_to_zero",
    "se_replicates", "se_rate_stage", "se_rate_selection", "rate_selection_spread", "rate_stage_method",
    "rate_stage_n")


def _merged(arcs: list) -> dict:
    """One arc for several arcs of one source, target and sign (register item 14, Karoline 2026-09-27).

    The strength is the median of the arcs' log2 means, with their range; obligate and abolished arcs,
    which have no ratio, count toward the arc without entering the median, and an arc made only of them
    keeps that outcome. A median has no sd, se or combined test, so those stay empty rather than invented.
    It lists every study, experiment and condition it rests on, and is drop-out evidence if any of its arcs
    is, since it may then be indirect.
    """
    numeric = [a["strength"] for a in arcs if a.get("strength") is not None]
    strength = round(median(numeric), 4) if numeric else None
    outcomes = {a.get("outcome") for a in arcs}
    # the arcs[0] fallback cannot fire today: obligate is a facilitation and abolished an inhibition (`_effect`),
    # and only arcs of one sign are merged, so arcs without a log2 mean share one outcome; it stays as a guard
    # against a future sign rule (Craig's agent)
    outcome = QUANTIFIED if numeric else (outcomes.pop() if len(outcomes) == 1 else arcs[0].get("outcome"))

    def union(key):
        seen = []
        for a in arcs:
            for x in a.get(key) or []:
                if x not in seen:
                    seen.append(x)
        return seen

    studies = []
    for a in arcs:
        # an arc fitted across studies names them all in its own `studies` (the steady-state derivation);
        # reading only `study_id` kept the first and lost the others (raised in review of the pooling)
        for st in a.get("studies") or [{"id": a["study_id"], "citation": a.get("study_citation", ""),
                                        "license": a.get("study_license", ""), "url": a.get("study_url", "")}]:
            if st["id"] not in {s["id"] for s in studies}:
                studies.append(dict(st))
    conditions = list(dict.fromkeys(a.get("condition", "") for a in arcs))

    def agreed(key, empty):
        """The members' value when they all carry the same one, else empty: a merged arc spread `arcs[0]`
        and so said one member's window and metric values about a median of several (found in review)."""
        values = {repr(a.get(key)) for a in arcs}
        return arcs[0].get(key, empty) if len(values) == 1 else empty

    # Every field that describes ONE comparison keeps its value only where all merged arcs agree: a merged
    # arc spread `arcs[0]`, so a genus arc that was the median of five carried one obligate member's bound
    # and rule beside a quantified median strength, and one member's coefficient and fit (found in review).
    one_comparison = {key: agreed(key, "" if isinstance(arcs[0].get(key), str) else None)
                      for key in COMPARISON_FIELDS if key in arcs[0]}
    # the rule stays only beside the bound it produced: members whose bounds differ keep the same rule
    # text, and a rule with no bound reads as "the rule bounds nothing" (shape 2 of
    # `matrix._reports_an_extreme`), which dropped a merged obligate arc from the gLV package without a
    # word, where main named the pair's sign conflict (found in review). Members that all bound nothing
    # stay that.
    if one_comparison.get("strength_bound") is None and any(a.get("strength_bound") is not None for a in arcs):
        one_comparison["bound_rule"] = ""
    # the coefficient of a merged arc is the median of its members', as its strength is the median of
    # theirs, where every member has one in one unit; the gLV package's cell for the arc is that median
    coefficients = [a.get("coefficient") for a in arcs]
    if all(c is not None for c in coefficients) and len({a.get("coefficient_unit") for a in arcs}) == 1:
        one_comparison["coefficient"] = median(coefficients)
    # a member in units of its own r_i - D (a steady-state row without a scale) keeps the merged arc out of a
    # matrix of 1/(time x abundance): merged with scaled members, its unit was "" and its cell came from the
    # median log2 ratio times another study's rate (found in a sixth review)
    unscaled = next((a.get("coefficient_unit") for a in arcs
                     if "in units of r_i - D" in (a.get("coefficient_unit") or "")), None)
    if unscaled:
        one_comparison["coefficient_unit"], one_comparison["coefficient"] = unscaled, None
    return {**arcs[0], **one_comparison,
            # what was measured and over how long, only where every merged arc agrees; and never one
            # removal's difference from its group, which a merged arc is not
            "window": agreed("window", None), "window_unit": agreed("window_unit", ""),
            "metric_unit": agreed("metric_unit", ""), "vs_other_removals": None,
            "metric_with": agreed("metric_with", None), "metric_without": agreed("metric_without", None),
            "strength": strength, "weight": None if strength is None else round(abs(strength), 4),
            "sd": None, "se": None, "effect_over_sd": None, "p_value": None, "q_value": None,
            "significance": None,
            "n_with": None, "n_without": None, "outcome": outcome,
            "status": PRESENT if any(a.get("status") == PRESENT for a in arcs) else None,
            "quality": union("quality"), "cautions": union("cautions"),
            "notes": union("notes") + ([f"{unrecorded} of {len(arcs)} {MERGED_MEDIUM_UNRECORDED}"]
                                       if 0 < (unrecorded := sum(1 for a in arcs if not a.get("medium")))
                                       < len(arcs) else []),
            "experiments": union("experiments"), "community": sorted(set(union("community"))),
            # every kind the merged arcs rest on, in EVIDENCE order (Karoline, 2026-12-21, #367: "when a
            # merged arc is derived from several evidences, then they should all be kept"). It had been
            # one value, DROPOUT where any merged arc was a drop-out arc and otherwise the first arc's,
            # which said nothing about the rest; an older file is written that way still, where this list
            # is collapsed for it (`packaging/publish_all.legacy_evidence`).
            "evidence": list(as_evidence([v for a in arcs for v in as_evidence(a.get("evidence"))])),
            "condition": "; ".join(c for c in conditions if c),
            "cultivation_mode": "; ".join(dict.fromkeys(a.get("cultivation_mode", "") for a in arcs)),
            "medium": "; ".join(dict.fromkeys(a.get("medium", "") for a in arcs if a.get("medium"))),
            # every technique the merged arcs rest on, as for the media: merging does not ask that they
            # agree (Karoline, 2026-11-06, #305: "Yes, allow it"), so this is where a reader sees it did.
            # Sorted, as `techniques_of` sorts a single arc's, so one set of techniques is one string: in
            # first-seen order "qpcr; fc" and "fc; qpcr" were two categories to a filter (found in review)
            "technique": "; ".join(sorted({t for a in arcs
                                           for t in (a.get("technique") or "").split("; ") if t})),
            # The collection time belongs to a supernatant, so a merged arc carries one only where every
            # arc in it rests on a supernatant; mixed with a co-culture or a drop-out arc the merged arc is
            # no longer a spent-medium arc, and a time on it would say a supernatant it does not rest on
            # was collected then. Where they all do, every distinct time, as the techniques are (#359).
            # How a merged arc should report evidence of several kinds at all is a question for the
            # humans, since merging across evidence is Karoline's choice of 2026-09-27 and reporting the
            # spent-medium arcs separately is her choice of 2026-12-20
            "collection_time": ("; ".join(sorted({a.get("collection_time") for a in arcs}))
                                if all(a.get("collection_time") for a in arcs) else None),
            **_merged_partner(arcs),
            # not `arcs[0]`'s: the method sentence says which comparison made the number, and an arc
            # resting on a supernatant and a co-culture took whichever came first, so in one input order
            # an arc whose own evidence says `spent_medium` carried "mean log2(auc in co-culture) minus
            # mean log2(auc in monoculture)", the sentence this release took out (found in review,
            # 2026-12-21). Where the members disagree the merged arc names each of them.
            # ... over the members that HAVE a ratio: an obligate or abolished member counts toward the
            # arc without entering the median, as `_merged` says, and this sentence counted all of them,
            # so 3 of the 12 live merged arcs claimed a median over more arcs than there are numbers --
            # contradicted by `strength_range` in the same record, which is numeric-only (found in review,
            # 2026-12-22)
            "method": (f"{_merged_method(arcs)}; merged: the median of {len(numeric)} arc(s)"
                       + (f" of the {len(arcs)}, the rest obligate or abolished and carrying no ratio"
                          if len(numeric) < len(arcs) else "")),
            "merged_arcs": len(arcs),
            "strength_range": [min(numeric), max(numeric)] if numeric else [],
            "studies": studies, "study_id": studies[0]["id"]}


def _merged_method(arcs: list) -> str:
    """The method sentence of a merged arc: the members' own, in order, without repeats."""
    seen = []
    for a in arcs:
        method = a.get("method", "")
        if method and method not in seen:
            seen.append(method)
    return " and ".join(seen)


def _merged_partner(arcs: list) -> dict:
    """The partner abundance of a merged arc: the median over the arcs that carry one, and only over one
    abundance unit, since abundances in different units are not one set (#118)."""
    units = {a.get("partner_abundance_unit") for a in arcs
             if a.get("partner_abundance") is not None and a.get("partner_abundance_unit")}
    unit = units.pop() if len(units) == 1 else ""
    values = [a["partner_abundance"] for a in arcs
              if a.get("partner_abundance") is not None and a.get("partner_abundance_unit") == unit] if unit else []
    left_out = [x for a in arcs for x in a.get("partner_abundance_left_out") or []]
    if not unit:
        left_out = left_out + [(f"{arcs[0].get('source_name', '')} beside "
                                f"{arcs[0].get('target_name', '')}", "the merged arcs measure the partner "
                                "in different abundance units; left out rather than converted")
                               ] if len(units) > 1 else left_out
    return {"partner_abundance": median(values) if values else None,
            "partner_abundance_unit": unit if values else "",
            "partner_abundance_n": sum(a.get("partner_abundance_n") or 0 for a in arcs) if values else 0,
            "partner_abundance_left_out": left_out}


def merge_parallel(edges: list, merge: bool = True, min_studies: int = 1) -> tuple:
    """(edges, meta) with the parallel arcs of each source and target merged (register item 14).

    Karoline's choices (2026-09-27): arcs with the same source and target merge, across conditions, studies
    and evidence; the strength is their median; arcs whose signs disagree are not merged, only arcs that
    agree; merging is an advanced setting, off by default. Absent arcs (no interaction found) have no
    direction and stay separate. `min_studies` then keeps arcs resting on at least that many studies.
    """
    info = {"merge_arcs": merge, "merged": 0, "left_apart_for_disagreeing_signs": 0, "min_studies": min_studies,
            "below_min_studies": 0, "rule": "same source and target; median of the log2 means; signs must agree"}
    if not merge and min_studies <= 1:
        return edges, info                    # off, as by default: every arc exactly as derived
    groups = {}
    for e in edges:
        groups.setdefault((e["source"], e["target"]), []).append(e)
    out, merged, conflicts = [], 0, 0
    for arcs in groups.values():
        signed = [a for a in arcs if a.get("status") != ABSENT and a.get("effect") in ("facilitation", "inhibition")]
        rest = [a for a in arcs if a not in signed]
        signs = {a["effect"] for a in signed}
        if merge and len(signed) >= 2 and len(signs) == 1:
            out.append(_merged(signed))
            merged += 1
        else:
            conflicts += merge and len(signs) > 1
            out.extend(signed)
        out.extend(rest)
    kept = [e for e in out if len(e.get("studies") or [e]) >= min_studies]
    return kept, {**info, "merged": merged, "left_apart_for_disagreeing_signs": conflicts,
                  "below_min_studies": len(out) - len(kept)}


SUPPORT_LEVELS = ("species", "strain")


def _organism(arc: dict, side: str) -> str:
    return arc.get(f"{side}_name") or arc.get(f"{side}_species") or arc[side]


def _pair(arc: dict, level: str, name_of: dict) -> str:
    """The pair of organisms an arc joins, at the level the search asked about: its species, or its strains.
    Each node is named once (`name_of`, the first name seen for its id), so a strain that two studies name
    differently (411483 as F. prausnitzii and as F. duncaniae A2-165) counts once (code review of
    2026-09-28)."""
    names = [name_of.get(arc[side], _organism(arc, side)) for side in ("source", "target")]
    if level == "strain":
        return " -> ".join(names)
    return " -> ".join(genus_species(n).capitalize() for n in names)


def merge_genus(edges: list, merge: bool = False, level: str = "species", current: dict | None = None) -> tuple:
    """(edges, meta) with every node merged into its genus and the arcs between two genera merged by sign.

    Karoline's choices (2026-09-28): an advanced setting, off by default; nodes merge at the genus level
    and arcs merge by sign, so two genera can be joined by a facilitation arc and an inhibition arc;
    `supporting_pairs` counts the distinct pairs behind a genus arc, as species pairs or, when only strains
    (taxon ids) were entered, strain pairs; interactions within one genus stay, as an arc from the genus to
    itself; absent arcs are recorded as before, one per genus pair, and hidden like any absent arc. It runs
    after `merge_parallel`, so with both settings on a pair measured in several studies counts once.
    The genus is the first word of the name mGrowthDB gives (`model.genus_name`), not NCBI's lineage.

    `current` maps a taxon id to its current name, the one its most recent study uses (#24). A strain node
    is shown by that name, so its genus and its `merged_pairs` are taken from it too, rather than from the
    name the study behind each arc used: 411483 was merged and listed as F. prausnitzii while its node read
    F. duncaniae (found in review). As for the nodes, only a side whose identity is its taxon id is renamed.
    """
    current = current or {}

    def organism(e, side):
        taxon = str(e.get(f"{side}_taxon_id") or "")
        if e.get(f"{side}_identity") == "ncbi" and taxon.isdigit() and int(taxon) in current:
            return current[int(taxon)]
        return _organism(e, side)

    info = {"merge_genus": merge, "level": level, "genus_arcs": 0,
            "rule": "nodes by genus; arcs by source genus, target genus and sign; median of the log2 means"}
    if not merge:
        return edges, info
    groups, name_of, members = {}, {}, {}
    for e in edges:
        for side in ("source", "target"):
            name_of.setdefault(e[side], organism(e, side))
            # the strains each genus node stands for, which the node keeps (merged_nodes, 2026-11-06)
            members.setdefault(genus_name(organism(e, side)), set()).add(e[side])
    for e in edges:
        kind = ABSENT if e.get("status") == ABSENT else e.get("effect")
        key = (genus_name(organism(e, "source")), genus_name(organism(e, "target")), kind)
        groups.setdefault(key, []).append(e)
    out = []
    for (source, target, kind), arcs in groups.items():
        arc = dict(arcs[0]) if len(arcs) == 1 else _merged(arcs)
        if kind == ABSENT:
            arc["status"] = ABSENT                       # every arc behind it found no interaction
        pairs = sorted({_pair(a, level, name_of) for a in arcs})
        arc.update({side: genus for side, genus in (("source", source), ("target", target))})
        for side, genus in (("source", source), ("target", target)):
            # and no strain's refused taxon id, which the genus node does not carry: the live
            # Lachnoclostridium node said 1506553 was refused, from its first strain (2026-11-06)
            arc.update({f"{side}_name": genus, f"{side}_taxon_id": "", f"{side}_species": "",
                        f"{side}_identity": "genus", f"{side}_taxon_id_refused": "",
                        f"{side}_merged_nodes": sorted(members[genus])})
        arc.update(supporting_pairs=len(pairs), merged_pairs=pairs,
                   method=f"{arc.get('method', '')}; merged to genus: {len(arcs)} arcs over {len(pairs)} "
                          f"{level} pairs")
        out.append(arc)
    return out, {**info, "genus_arcs": len(out), "from_arcs": len(edges)}


# How to read a derived network, on the page and in every file written from it, so a file that travels
# without the page (a download, the daily All network) states its own terms (Craig's agent, #96). It is
# part of a derivation's meta, not of the format: `derive --fixture` only formats given records.
# This travels into the report's header, into GraphML as a graph attribute, and into a methods section,
# so it carries what the comparison cannot do as well as what it does. It named neither limit while this
# form was the alternative; it is the default again since 2026-10-10, so the omission now reaches every
# reader rather than one who chose it (found reviewing #199).
PROVISIONAL = ("Each interaction compares a species' growth in the set that holds its partner, or what "
               "that partner left behind, against the set without it, across replicates "
               "(mean log2 difference). An interaction is reported when |mean| is at least k standard "
               "deviations (the absence threshold, default 1: the mean plus or minus its standard deviation "
               "stays on one side of zero). Welch's t-test, corrected for multiple testing, is shown "
               "as supporting evidence and does not decide; with few replicates, more experiments may change "
               "any of these results. Four limits of this derivation travel with every network it makes. "
               "An arc from a community compared with the same community without one member (evidence "
               "dropout) says the removed member affects the target, DIRECTLY OR THROUGH THE OTHERS, so it "
               "is not on its own evidence of an interaction between those two; each such arc is marked. "
               "Every drop-out arc to one target is also computed against the same full-community "
               "measurement, so part of each is how the target fared in that community rather than what "
               "removing this member did; the report counts the arcs that share one. "
               "An arc from a spent-medium experiment (evidence spent_medium) compares the target grown "
               "in the source's cell-free supernatant with the target grown in the plain medium on the "
               "same carbon source, so the source is never in the vessel and the arc is the effect of "
               "what it left behind, not of the two organisms growing together; and the plain medium "
               "still holds the carbon source the source consumed while it made that supernatant, so part "
               "of each such strength is depletion rather than what was left behind, which a carbon-free "
               "control without supernatant would separate and no study in mGrowthDB holds. "
               "And a gLV coefficient computed from this comparison is a difference of two separately "
               "fitted growth rates divided by one partner mean, which carries the organism's own density "
               "as a confound that no number of replicates removes; gLV mode fits the row instead, which "
               "is what a coefficient should come from (see docs/METHOD_NOTES.md and docs/LIMITATIONS.md "
               "in the grownet repository).")


# Appended to the caution when the filter is on, since the caution then no longer holds: the adjusted p-value
# decides too
FILTER_NOTE = (" With the q-value filter on (the q-value is the p-value adjusted for multiple testing), an "
               "interaction is also left out when its q-value is above {q:g}; arcs without a p-value are "
               "kept and marked untested.")


def filter_significance(records, max_adjusted_p: float | None = None) -> tuple:
    """(records, info): the advanced filter on the adjusted p-value, off by default (register item 31).

    Karoline (2026-09-30): "add an advanced option, by default off, that allows filtering arcs on adjusted
    p-value". With it on, an interaction (status present) whose adjusted p-value is above `max_adjusted_p`
    is left out and counted, like a low-quality edge ("Left out, counted"); absent and undetermined arcs are
    not interactions and stay as they are. An arc without a p-value is kept with the caution `untested`.
    It runs after the adjustment and before merging, so a merged arc rests only on arcs that passed.
    """
    info = {"max_adjusted_p": max_adjusted_p, "left_out": 0, "untested": 0}
    if max_adjusted_p is None:
        return records, info
    kept = []
    for record in records:
        if record.get("p_value") is None:
            record["cautions"] = [*record.get("cautions", []), UNTESTED]
            info["untested"] += 1
        # adjust_significance gives every record with a p-value its q-value, so `q_value` is None here
        # only if the adjustment was skipped: a guard, not a case (Craig's agent, reviewing #106)
        elif record.get("status") == PRESENT and (record.get("q_value") is None
                                                  or record["q_value"] > max_adjusted_p):
            info["left_out"] += 1
            continue
        kept.append(record)
    return kept, info


def _project_meta() -> dict:
    """Where a reader of this file alone can find the project, its schema and the documents it cites."""
    from .help import REPOSITORY
    from .schema import SCHEMA_DOC
    return {"repository": REPOSITORY,
            "schema_url": SCHEMA_DOC.get("$id", ""),
            "method_notes": f"{REPOSITORY}/blob/main/docs/METHOD_NOTES.md",
            "limitations": f"{REPOSITORY}/blob/main/docs/LIMITATIONS.md"}


def _no_growth_meta(deriver, alpha, factor, edges) -> dict:
    """What this network says about the no-growth rule, taken from the DERIVATION and not from the settings.

    A derivation without such a rule says so, and carries no counts, because a 0 there reads as a
    measurement: the published All artifact said the rule had been applied and had found no obligate
    organism in the whole of mGrowthDB, where the comparison finds 15 (#215 item 1).

    A censored arc can still exist under such a derivation, from the fit rather than from this rule
    (#201), which is why the reason names where a count would have come from instead of implying there
    are none.
    """
    if not getattr(deriver, "no_growth_rule", True):
        return {"applied": False,
                "why": (f"the {getattr(deriver, 'name', 'chosen')} derivation has no no-growth rule, so "
                        "no comparison was censored by one and no count here would be a measurement; a "
                        "censored arc under this derivation comes from the fit and says so in its "
                        "bound_rule")}
    said = rule_meta(alpha, factor)
    censored = {"obligate": sum(1 for e in edges if e.get("outcome") == OBLIGATE),
                "abolished": sum(1 for e in edges if e.get("outcome") == ABOLISHED)}
    if not said.get("applied"):
        # ... and the same holds when the rule is switched OFF by an alpha of 0, which is the documented
        # way to switch it off: the block said `"applied": false` and credited the rule with 3 obligate
        # and 8 abolished arcs in the same object, every one of them censored by a non-positive metric
        # instead. On SMGDB00000024 that run leaves every arc field byte-identical to the default one and
        # still reported 10 (found in review, 2026-12-22). The counts are kept under a name that says
        # where they came from, since they are real arcs a reader will meet.
        return {**said,
                "why": ("the no-growth rule was switched off (alpha 0), so no comparison was censored by "
                        "it and no count here would be a measurement of it; a censored arc under this "
                        "run was censored by a non-positive metric and says so in its bound_rule"),
                "censored_without_the_rule": censored}
    return {**said, **censored}


def against_other_removals(records) -> None:
    """Set `vs_other_removals` on each drop-out record: its strength minus the median strength of the other
    drop-out arcs measured against the same full community, where there are at least two others (#209).

    Every drop-out arc to one target compares a removal with ONE full-community measurement, so each arc
    is that target's level plus what this removal did, and on study 8 the target explained 61.6 per cent of
    the variance of its arcs and the removed member 11.1. This publishes the second part beside the arc
    (Karoline, 2026-10-12: option 2). Presence, the q-value and the strength stay as they are. Computed
    over every record before any filter, so what a display hides does not move it.
    """
    groups: dict = {}
    for r in records:
        if DROPOUT_EVIDENCE in as_evidence(r.get("evidence")) and r.get("strength") is not None \
                and r.get("metric_with") is not None:
            key = (r.get("target"), r.get("study_id"), r.get("medium"), r.get("metric"), r.get("metric_with"))
            groups.setdefault(key, []).append(r)
    for r in records:
        r["vs_other_removals"] = None
    for members in groups.values():
        if len(members) < 3:
            continue
        for r in members:
            others = [o["strength"] for o in members if o is not r]
            r["vs_other_removals"] = round(r["strength"] - median(others), 4)


def output_meta(records, include_low_quality: bool = False, correction: str = "bh",
                absence_threshold: float = ABSENCE_THRESHOLD, no_growth_alpha: float = None,
                no_growth_factor: float = None, merge_arcs: bool = False, min_studies: int = 1,
                merge_genera: bool = False, support_level: str = "species",
                max_adjusted_p: float | None = None, include_absent: bool = False,
                deriver=None, current: dict | None = None) -> tuple:
    """(edges, meta) for writing a network.

    Sets each record's `status` from the absence threshold k (None, undetermined, for a low-quality
    edge, which is never read as an absence) and its `significance` from the chosen correction, drops
    low-quality edges unless asked, and records all of it in `meta`, so a file says how it was made and
    how many edges each rule touched. `meta.no_growth` records the no-growth rule the derivation ran with,
    since the count of obligate and abolished edges depends on it (#37); pass the same values given to
    the derivation.

    `deriver` is the derivation that made these records, and `meta.statistics` and `meta.provisional`
    come from it: a derivation states what it tests and what is provisional about it, as it already
    states its `name` and `method`. Without it the specified comparison's words are used, which is what
    every network said before 2026-10-07 whatever had derived it (#142 item 5).

    `current` (taxon id to current name, #24) names the strains that the genus merge groups and lists.
    """
    for record in records:
        # a low-quality edge is never read as the absence of an interaction (Karoline, on #40; #50)
        record["status"] = None if is_low_quality(record) else absence(
            record.get("strength"), record.get("sd"), record.get("outcome"), absence_threshold)
    against_other_removals(records)
    tests = adjust_significance(records, correction)
    records, significance_filter = filter_significance(records, max_adjusted_p)
    edges, hidden = select_edges(records, include_low_quality, include_absent)
    if max_adjusted_p is not None:
        hidden["not_significant"] = significance_filter["left_out"]
    edges, merge = merge_parallel(edges, merge_arcs, min_studies)
    edges, genus = merge_genus(edges, merge_genera, support_level, current)
    said = dict(getattr(deriver, "statistics", None) or STATISTICS)
    statistics = {**said, "correction": said["correction"].format(name=CORRECTIONS[correction][0]),
                  "tests": tests, "filter": significance_filter}
    if max_adjusted_p is not None:
        statistics["role"] = (f"presence is decided by the absence threshold, and an interaction whose "
                              f"q-value (the adjusted p-value) is above {max_adjusted_p:g} is left out "
                              "(the q-value filter)")
    # how many the threshold marked absent, whether or not they are in the file
    absent = hidden["absent"] + sum(1 for e in edges if e.get("status") == ABSENT)
    base = getattr(deriver, "provisional", None) or PROVISIONAL
    provisional = base + ("" if max_adjusted_p is None else FILTER_NOTE.format(q=max_adjusted_p))
    meta = {"provisional": provisional, "statistics": statistics,
            "absence": {"rule": "absent when |log2 mean| < k * sd", "k": absence_threshold, "absent": absent},
            "no_growth": _no_growth_meta(deriver, no_growth_alpha, no_growth_factor, edges),
            # Where to find the project, its schema and the two documents `provisional` tells a reader
            # to read. `provisional` ends "(see docs/METHOD_NOTES.md and docs/LIMITATIONS.md in the
            # grownet repository)" and the only URLs in a network were the study DOIs and the mGrowthDB
            # API: the string `github` did not appear anywhere, and `schema` is a bare id rather than a
            # URL. For a format its own schema calls "the neutral, openly citable interaction-network
            # format", the artifact carried no pointer to itself (#218 item 1).
            "project": _project_meta(),
            # alpha 0 switches the no-growth test off; the factor is still read for the bounds of comparisons
            # censored because a set's metric was not positive, so it is marked unread only where none was
            # (found in review, twice: it was marked unread while it moved those bounds)
            "settings_not_used": sorted(set(getattr(deriver, "ignores", ()) or ())
                                        | ({"no_growth_factor"} if no_growth_alpha == 0 and not any(
                                            e.get("outcome") in (OBLIGATE, ABOLISHED) for e in edges)
                                           else set())),
            "filters": {"include_low_quality": include_low_quality, "include_absent": include_absent},
            "hidden": hidden, "merge": merge,
            "genus": genus}
    return edges, meta


# ---- the pluggable derivation seam ---------------------------------------------------------------

class Deriver:
    """Strategy interface: turn a study and its experiment records into interaction records.

    The comparison method (the growth metric, how to read a per-strain signal inside a community, the
    significance test) is the scientific choice owned by the collaboration. A Deriver is how a chosen
    method plugs in: subclass it, implement `derive`, and it slots into `derive_interactions` and the
    CLI without touching the neutral model or the pipeline. Keep the record shape that
    `grownet.mgrowthdb.records_to_network` reads, and record what the data does not support in
    `skipped` rather than inventing a value.
    """

    name = "abstract"
    method = ""
    # what a network derived this way says about its own statistics and about what is provisional in it.
    # None means the specified comparison's words, which is what every derivation used to claim whether
    # or not it ran that test (#142 item 5): a derivation that tests something else states it here.
    statistics = None
    provisional = None
    # Whether this derivation HAS a no-growth rule. `output_meta` built that block from the settings for
    # every derivation, so a form without one published `{"applied": true, "obligate": 0, "abolished": 0}`
    # and a reader of the All artifact concluded the rule had run over every study and found no organism
    # in mGrowthDB that grows only with a partner. The comparison finds 15 on the same corpus the same
    # day. Present and wrong is worse than missing, because a reader trusts it (#215 item 1).
    no_growth_rule = True
    # Whether this derivation applies the page's second box (`selection`: media, experiments or studies)
    # itself, after reading strain identities from EVERY experiment of the study, as an identity is only
    # trusted when no other experiment gives its taxon id to another strain. `derive_interactions` hands
    # such a deriver the selection; any other deriver is given the selected experiments only. The second
    # box used to reach the specified comparison alone, so under the integrated form naming a medium
    # changed nothing while gLV mode's message said it keeps a simulation to one environment (found in
    # review, 2026-11-06).
    applies_selection = False
    # The settings this derivation does not read, so the record of a run does not claim they were used.
    # Under the integrated form a reader saw "Include drop-out communities: on" where it derives none,
    # and changing `--metric` gave byte-identical networks while the recorded value changed (#215 item 3,
    # the mechanism of #194). It travels in `meta` so a reader of the FILE can see it too.
    ignores = ()

    def derive(self, study: dict, exps: list):
        """Return (records, skipped). `records` is a list of dicts for records_to_network; `skipped` is a
        list of (label, reason) for pairs the data did not cleanly support."""
        raise NotImplementedError


class ReplicateDeriver(Deriver):
    """The comparison the collaboration specified, over replicate growth curves.

    Reads each replicate's measured series through `grownet.adapter`, compares the replicate sets with
    `grownet.interaction.interaction_strength` (area under the curve by default; maximal abundance or a
    growth rate selectable), and emits edges carrying the standard error and the replicate counts.

    **This is the default derivation.** It was so until 0.3.0, the integrated form of #127 was for one
    release, and it is again since 2026-10-10, because it is the only form that gives a drop-out arc or a
    censored one. The integrated form is what gLV mode selects.
    """

    name = "replicate-v1"
    needs_client = True
    applies_selection = True
    statistics = STATISTICS
    provisional = PROVISIONAL

    def __init__(self, method: str = "auc", spike_factor: float = SPIKE_FACTOR, client=None,
                 dropout: bool = True, include_non_batch: bool = False, no_growth_alpha: float = None,
                 no_growth_factor: float = None, keep=None, selection=None,
                 capacity_max_fall: float = CAPACITY_MAX_FALL, spent_medium: bool = True):
        self.keep = keep
        self.selection = selection
        self.method = method
        self.spike_factor = spike_factor
        self.client = client
        self.dropout = dropout
        # the spent-medium designs, on by default like the drop-out ones: both are comparisons of the
        # default derivation that a reader may want out of a network (#360)
        self.spent_medium = spent_medium
        self.include_non_batch = include_non_batch
        self.no_growth_alpha = no_growth_alpha
        self.no_growth_factor = no_growth_factor
        # the decline limit reaches the co-culture plateau too, which is the other place a plateau
        # becomes a self-limitation and the only one that did not refuse a lost peak (#155 item 10)
        self.capacity_max_fall = capacity_max_fall

    def derive(self, study: dict, exps: list):
        if self.client is None:
            raise ValueError("ReplicateDeriver needs a client: it reads each replicate's measured series")
        return interactions_from_replicates(self.client, study, exps, study.get("id"),
                                            self.method, self.spike_factor, self.dropout,
                                            self.include_non_batch, self.no_growth_alpha,
                                            self.no_growth_factor, self.keep, self.selection,
                                            self.capacity_max_fall, self.spent_medium)


def derive_interactions(client: MGrowthDBClient, study_id: str, deriver: Deriver = None,
                        metric: str = "auc", spike_factor: float = SPIKE_FACTOR, dropout: bool = True,
                        include_non_batch: bool = False, no_growth_alpha: float = None,
                        no_growth_factor: float = None, keep=None, selection=None,
                        capacity_max_fall: float = CAPACITY_MAX_FALL, spent_medium: bool = True):
    """Fetch a study and its experiments from the API, then derive interactions with `deriver`
    (default: ReplicateDeriver, the specified comparison). `metric`, `spike_factor`, `dropout`,
    `spent_medium` and `capacity_max_fall` configure the default deriver only. `selection`, the page's
    second box, applies to every deriver: one that `applies_selection` is handed it, any other is given
    the selected experiments.
    A deriver that reads measured series says so with `needs_client`."""
    deriver = deriver or ReplicateDeriver(method=metric, spike_factor=spike_factor, dropout=dropout,
                                         include_non_batch=include_non_batch, no_growth_alpha=no_growth_alpha,
                                         no_growth_factor=no_growth_factor, keep=keep, selection=selection,
                                         capacity_max_fall=capacity_max_fall, spent_medium=spent_medium)
    if getattr(deriver, "needs_client", False) and getattr(deriver, "client", None) is None:
        deriver.client = client
    if getattr(deriver, "needs_client", False):
        # read the study's growth curves in parallel first; the derivation then finds them cached
        from .fetch import prefetch_studies
        prefetch_studies(deriver.client, [study_id], include_non_batch, keep=getattr(deriver, "keep", None),
                         dropout=getattr(deriver, "dropout", True))
    study = dict(client.get_study(study_id))
    study.setdefault("id", study_id)
    exps = [client.get_experiment(e["id"]) for e in study.get("experiments", [])]
    if selection is None or selecting.empty(selection):
        return deriver.derive(study, exps)
    if getattr(deriver, "applies_selection", False):
        # the same search hands every study the same selection, so the one deriver instance carries it
        deriver.selection = selection
        return deriver.derive(study, exps)
    # a derivation that does not read the second box itself is given what the box selects
    skipped: list = []
    exps = select_experiments(exps, selection, skipped, study_id=study_id)
    records, more = deriver.derive(study, exps)
    return records, skipped + list(more)
