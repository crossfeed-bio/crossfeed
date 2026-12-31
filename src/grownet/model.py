"""The grownet neutral interaction-network model.

An InteractionNetwork is the neutral format grownet emits from experimentally grounded
co-growth data (mGrowthDB). Downstream tools (Syntropa, microbetag) read it.

Design notes (from the KU Leuven collaboration, 2026-09):
  * interactions are DIRECTED (source affects target) and CONDITION-SPECIFIC: a reliable
    network is specific to one experimental condition and one way of comparing growth
    curves (mono vs bi-culture, or sub-community).
  * every edge carries its PROVENANCE, the study or studies it was derived from, so
    attribution resolves at the edge level (per-study licenses are respected by citing
    the studies behind each edge, not by bundling).
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, fields

# The format a network declares. It moved to v1 with 0.2.0, because `significance` changed meaning:
# it was the corrected p-value, and it is now -log10 of that, so the same field holds a different quantity
# and runs the other way. A version is a promise about content (Craig, on #71), and this is the one signal
# that says the meaning of a field moved; without it a reader of a v0 file would misread a 0.2.0 network
# silently. Nothing else about the format changed, and the fields added since v0 are optional.
# It moves to v2 with 0.3.0 for a reason about readers rather than about meaning. The id is what
# `published.fresh` checks before an installed copy uses the daily All network, so that an older copy
# derives live rather than reading a network it cannot read (Karoline, 2026-10-04). #118 adds optional
# edge fields, and an installed 0.2.0 builds its edges with `Edge(**e)`, which raises on a field it does
# not know: under an unchanged id that copy would accept the daily artifact and then fail on it, inside
# the All button, within a day of the cron republishing from this branch (Craig's agent, on #121).
# It moves again to v3 before 0.3.0 ships, for the same reason: #155 item 1 adds two optional edge fields
# (`se_rate_selection`, `rate_selection_spread`), and a field addition moves the id whether or not the id
# it moves from was ever released. v2 was never tagged: it existed on unreleased main and on the daily All
# artifact built from it, which `published.fresh` refuses under a different id anyway. Moving rather than
# amending v2's entry keeps the rule absolute, since the one thing that made #121 possible was an
# exception to it (2026-10-08).
# v4 (Karoline, 2026-10-12, on #266, #217 and #209): one bump for five fields a reader could not get from
# a v3 file. On the edge, the unit of `metric_with` and `metric_without` (#214), the interval the metric
# was computed over and its unit (#213), and a drop-out arc's difference from the other removals of the
# same target (#209 option 2); on the node, why its `taxon_id` is not its identity (#217 option b). Nothing
# a v3 field means changes, so a v3 reader reads a v4 file with five fields it ignores.
# v5 (Karoline, 2026-11-06, #305: "Is the measurement technique recorded as an arc attribute? If not, please
# add."): one edge field, `technique`, and in the same move one node field, `merged_nodes`, the strains a
# genus node stands for, and in the same release one value of `evidence`, `steady_state`, for the arcs of the
# steady-state derivation, which a v4 reader's enum does not hold (found in a second review: this comment
# said only the two fields). Nothing a v4 field means changes for the values it had.
# v6 (Karoline, 2026-12-20, on the spent-media feature: "OK for all your suggestions, including the field
# that says unrecorded, so we can include this important info in the future"): one edge field,
# `collection_time`, when the supernatant a spent-medium arc rests on was taken off the donor. Her own
# experiments showed that the time of collection changes the result, and mGrowthDB has no field for it, so
# an arc says "unrecorded" rather than saying nothing, and a study that records it can be read without
# another format move. `evidence` gaining `spent_medium` in the same release moved nothing: a new value of
# an enum is not a new field, and a v5 reader's enum refusing it is handled where the older files are
# written, not here.
# v7 (Karoline, 2026-12-21, settling #367: "when a merged arc is derived from several evidences, then they
# should all be kept, so evidence becomes an array"): `evidence` holds a LIST of the values an arc rests
# on, on every arc and not only on a merged one, so a reader never branches on the type. It had held one
# value, and a merged arc had to pick: `dropout` where any arc merged into it was a drop-out arc, otherwise
# the first arc's value, which left the rest of what it rests on unsaid. The field keeps its name and gains
# no sibling, so `format-fields` cannot see this: it is a change of what the field HOLDS, which is the case
# the contract says to move the id for by hand. An older file is written with one value, by the rule above,
# so a reader of any older id sees exactly what it saw before (`packaging/publish_all.legacy_evidence`).
SCHEMA = "grownet.interaction_network/v7"
# Older ids a reader still accepts, newest first. A v0 document is valid: its `significance` means what v0
# said it means, which is why `grownet validate` names the version it read.
PREVIOUS_SCHEMAS = ("grownet.interaction_network/v6", "grownet.interaction_network/v5",
                    "grownet.interaction_network/v4", "grownet.interaction_network/v3",
                    "grownet.interaction_network/v2", "grownet.interaction_network/v1",
                    "grownet.interaction_network/v0")
KNOWN_SCHEMAS = (SCHEMA, *PREVIOUS_SCHEMAS)
# The id at which `evidence` became a list of every kind an arc rests on, where it was one value (#367).
EVIDENCE_LIST_FROM = 7


def holds_one_evidence(schema_id: str) -> bool:
    """Whether a document of this id holds ONE `evidence` value rather than the list /v7 made it.

    One place for the rule, because three answers hang on it: which form `validate_document` demands,
    which form the published schema demands of a document of that id, and which form `publish_all` writes
    into the file for an older format's readers. Written as a property of the id, not as "every id but the
    current one": that spelling meant the next move of the format would have called every /v7 document
    invalid and published a /v7 file with a bare string in it (both found in review, 2026-12-21).

    An id this cannot read raises rather than guessing: a guess here writes a file that every reader of
    that id refuses, and the convention is `/v<integer>` everywhere.
    """
    try:
        return int(schema_id.rsplit("/v", 1)[1]) < EVIDENCE_LIST_FROM
    except (IndexError, ValueError):
        raise ValueError(f"{schema_id!r} does not end in /v<integer>, so which form of `evidence` it "
                         "declares cannot be told; every id in KNOWN_SCHEMAS has to follow that shape") \
            from None
EFFECTS = ("facilitation", "inhibition", "neutral")
# what an edge was derived from: a mono versus bi-culture comparison (a direct interaction), or a full
# versus drop-out community comparison (not necessarily direct: strictly a hyper-arc, kept as an arc), a
# spent-medium comparison (the target in the source's cell-free supernatant against the target in the plain
# medium on the same carbon source: the source is not in the vessel, so the arc is the effect of what it
# left behind, and it is no gLV coefficient, since a coefficient multiplies the actor's abundance), or a
# gLV row fitted to the chemostat steady states of sub-communities (an effective coefficient: an effect
# that needs a third organism is folded into the pairs; the steady-state derivation)
EVIDENCE = ("biculture", "dropout", "steady_state", "spent_medium")
SPENT_MEDIUM = "spent_medium"


def as_evidence(value) -> tuple:
    """`value` as the tuple the field holds from v7, in `EVIDENCE` order and without repeats.

    One string is a list of one, which is how a document of any older id is read: its `evidence` holds a
    single value and means exactly the list of that one value. None and "" are the empty tuple.
    """
    if value is None or value == "":
        return ()
    values = (value,) if isinstance(value, str) else tuple(value)
    return tuple(v for v in EVIDENCE if v in values) + tuple(v for v in values if v not in EVIDENCE)
# what the comparison could say about the target's growth (grownet.interaction)
OUTCOMES = ("quantified", "obligate", "abolished", "no_growth")
# why an edge is low quality: hidden by default and never read as the absence of an interaction
QUALITY_FLAGS = ("single_replicate", "strains_pooled", "non_batch", "removed_member_detected")
# cautions a reader should see that do not make an edge low quality: it keeps its status and is shown
# The note a merged arc carries when some of its members record no medium: its `medium` names only those
# that do, and the gLV package counts the cell as one with an arc recording no medium (found in review).
MERGED_MEDIUM_UNRECORDED = "of the merged arcs record no medium"

CAUTIONS = ("two_replicates", "conditions_unverified", "stationary_phase_differs", "stationary_unchecked",
            "zero_at_start", "untested", "continuous_culture", "window_partial", "rate_unchecked")
# what a node's id rests on: the NCBI taxon id of the strain, or genus and species of its name (#23)
IDENTITIES = ("ncbi", "name", "genus")
# whether a comparison counts as an interaction under the absence threshold (grownet.derive.absence)
STATUSES = ("present", "absent")


# words before a genus that are not a genus: "Candidatus Arthromitus", "unclassified Bacteroides",
# "uncultured Candidatus ..." (Craig's agent on #85); an organism known only to its genus joins that genus
# (Karoline, 2026-09-28)
GENUS_QUALIFIERS = ("candidatus", "unclassified", "uncultured")


def genus_name(name: str) -> str:
    """The genus of an organism name, as mGrowthDB writes the name (not NCBI's lineage): its first word
    after any qualifier ("Candidatus Arthromitus" -> Arthromitus, "unclassified Bacteroides" ->
    Bacteroides). NCBI's brackets stay: "[Clostridium] scindens" is placed outside Clostridium, so its
    genus is [Clostridium], apart from Clostridium itself (Karoline, 2026-09-28)."""
    words = (name or "").split()
    while words and words[0].lower() in GENUS_QUALIFIERS:
        words = words[1:]
    if not words:
        return "unknown"
    first = words[0]
    if first.startswith("[") and first.endswith("]"):
        return "[" + first[1:-1].capitalize() + "]"
    return first.capitalize()


@dataclass(frozen=True)
class Study:
    """A source study behind one or more edges (the unit of attribution)."""

    id: str                       # e.g. an mGrowthDB study id like "SMGDB00000004"
    citation: str = ""            # human-readable citation
    license: str = ""             # the study's reported license (per-study; respected at edge level)
    url: str = ""


@dataclass(frozen=True)
class Node:
    """An organism (taxon or strain) in the network."""

    id: str                       # stable id within the network
    name: str = ""                # e.g. "Faecalibacterium prausnitzii"
    taxonomy: str = ""            # optional lineage or NCBI taxid
    model_ref: str = ""           # optional link to a metabolic model (for Syntropa)
    taxon_id: str = ""            # NCBI taxon id of the strain, as mGrowthDB records it
    species: str = ""             # genus and species from the name: the key to merge with species-level networks
    identity: str = ""            # what the id rests on: "ncbi" (the taxon id), "name" (genus and species),
    #                               or "genus" (a node that merges every strain of a genus)
    # why `taxon_id` is NOT this node's identity, where mGrowthDB gave it to different strains of one study
    # (SMGDB00000008: 1506553 is both L. clostridioforme and L. symbiosum). The id stays, since it is what
    # the source says; this says it is not a join key (Karoline, 2026-10-12, #217 option b). Empty otherwise.
    taxon_id_refused: str = ""
    # with Merge to genus: the node ids of the strains this genus node stands for, among the network's arcs,
    # sorted (Karoline, 2026-11-06: "Yes, add it", asked whether a genus node should list its strain ids).
    # Empty on every other node. v5
    merged_nodes: tuple = ()


@dataclass(frozen=True)
class Edge:
    """A directed, condition-specific interaction with edge-level provenance."""

    source: str                   # Node.id of the actor
    target: str                   # Node.id of the affected organism
    effect: str                   # one of EFFECTS
    strength: float | None = None       # e.g. a growth log-ratio
    # The three numbers of the test, in one direction each (Karoline, 2026-10-03): p_value is the raw
    # value of whatever test the derivation ran, which `meta.statistics.test` names (Welch's t-test on the
    # per-replicate log2 values for the specified comparison), q_value the same after correction for
    # multiple testing, and significance -log10(q_value), so that a larger significance means stronger
    # evidence and a continuous style can map it.
    significance: float | None = None   # -log10(q_value): larger is stronger, 0 at q = 1
    q_value: float | None = None        # p_value corrected for multiple testing (Benjamini-Hochberg or -Yekutieli)
    p_value: float | None = None        # the unadjusted p-value the correction started from
    weight: float | None = None         # |strength|, always positive, for widths and layouts
    effect_over_sd: float | None = None  # |strength| / sd, the quantity the absence threshold cuts
    status: str | None = None           # one of STATUSES, or None when undetermined (no spread)
    condition: str = ""           # the experimental condition (interactions are condition-specific)
    method: str = ""              # how the interaction was quantified
    study_ids: tuple = ()         # the studies supporting THIS edge (edge-level attribution)
    sd: float | None = None       # standard deviation of the strength, the spread of a single comparison
    se: float | None = None       # standard error of the strength, from the replicate spread
    n_with: int | None = None     # replicates with the source present
    n_without: int | None = None  # replicates with the source absent
    outcome: str | None = None    # one of OUTCOMES, or None when the deriver does not report one
    metric: str = ""              # the growth property compared (for example auc)
    quality: tuple = ()           # QUALITY_FLAGS that make the edge low quality; empty means no issue found
    notes: tuple = ()             # informative remarks that do not disqualify (an excluded outlier)
    # every kind of comparison this arc rests on, in `EVIDENCE` order; empty where nothing is recorded.
    # A list on every arc from v7, since a merged arc keeps all of them (Karoline, 2026-12-21) and a field
    # whose type depends on the arc makes every reader branch. `as_evidence` reads an older file's one
    # value into a list of one.
    evidence: tuple = ()
    community: tuple = ()         # Node ids of the community the edge was derived from, when applicable
    cautions: tuple = ()          # CAUTIONS: shown to the reader, without making the edge low quality
    experiments: tuple = ()       # ids of the experiments whose replicates the edge compares (its origin)
    cultivation_mode: str = ""    # batch, chemostat, and so on, as mGrowthDB records it
    medium: str = ""              # the growth medium the comparison ran in, as mGrowthDB names it (#113)
    # The partner's abundance over the target's growth window, in the co-cultures this arc compares: the
    # x_j* a gLV coefficient divides by (#118). None when the partner was not measured there.
    partner_abundance: float | None = None
    partner_abundance_unit: str = ""      # the abundance unit it was measured in, never converted
    partner_abundance_n: int | None = None  # co-culture replicates behind the median
    # The metric itself in each set. Under the specified comparison `strength` IS the log2 ratio of the
    # two, exactly, because both are 2 to the mean of that set's log2 values and `strength` is the
    # difference of those means; measured on the corpus, 0 of 208 arcs depart from it beyond rounding.
    # Under the integrated form the two are NOT a ratio of `strength`: the pair is the fitted row
    # evaluated with and without the partner's term, from the median coefficient over the replicates,
    # while `strength` is the mean of the per-replicate log2 effects, each at its own partner level. Two
    # averages of one fit, so they are close and not equal: 16 of 16 corpus arcs differ, by up to 0.42 in
    # log2, and on 2 the absence threshold (which acts on `strength`) lands the other way from the pair.
    # What IS exact under both is Karoline's formula of #123, `(with - without) / partner_abundance`,
    # which is what the gLV cell is built from and what makes this pair worth publishing.
    # A set that did not grow has 0 here, which is a sentinel under any metric but a rate (see
    # `derive.absolute_values`), so a censored pair is a measurement rather than a floor (#123).
    metric_with: float | None = None
    metric_without: float | None = None
    target_capacity: float | None = None       # the target's own plateau in the co-culture
    target_capacity_unit: str = ""
    target_capacity_n: int | None = None
    # A censored comparison has no ratio, so the arc carries a measured bound from the no-growth rule
    # and its matrix cell holds NA: at least this much facilitation, or at most this much inhibition
    # (#129; the cell held the bound briefly while 0.3.0 was prepared, and holds NA since 2026-10-08).
    strength_bound: float | None = None
    bound_rule: str = ""
    # What a derivation that fits the row rather than comparing sets has to say for itself (#127): the
    # coefficient it fitted, in 1/(time x abundance), and how well that fit was determined.
    coefficient: float | None = None
    coefficient_unit: str = ""
    fit_r2: float | None = None
    # the same row with every partner's effect set to zero: the line a fitted row has to beat to be a
    # measurement of an interaction rather than of the organism's own growth (#142 item 9)
    fit_null_r2: float | None = None
    fit_condition: float | None = None
    # the coefficient's own spread over the co-culture replicates, the replicates behind it, and the
    # monoculture stage's contribution on its own design: two disjoint designs rather than one mixed set,
    # so a reader can see which stage the uncertainty comes from (#142 item 2)
    coefficient_sd: float | None = None
    coefficient_n: int | None = None
    coefficient_sd_from_rate_stage: float | None = None
    # the share of the measured course the fitted rows cover, and the fractional change in the
    # monoculture rate that would drive this arc's coefficient to zero: what a reader needs to judge an
    # arc against the two things the model cannot check for itself
    fit_window_share: float | None = None
    rate_mismatch_to_zero: float | None = None
    # the parts of `se`, and how the monoculture stage was resampled for the second. The third is the
    # spread of the monoculture rates the condition matcher selected for this organism elsewhere in the
    # same study, which is a measured scale for how much stage 1 moves when the matched condition moves
    # (#155 item 1): `rate_selection_spread` is that spread in rate units and `se_rate_selection` is what
    # it contributes to `se`. Both are None where the organism has one selected rate in the study, which
    # is most arcs.
    se_replicates: float | None = None
    se_rate_stage: float | None = None
    se_rate_selection: float | None = None
    rate_selection_spread: float | None = None
    # the unit of `metric_with` and `metric_without`: the abundance unit for `max`, abundance x time for
    # `auc`, 1/time for a growth rate and for the integrated form's rates (#214)
    metric_unit: str = ""
    # how long the interval was that the metric was computed over, in `window_unit`: the shared window of
    # the curves compared, or the integrated fit's span. An area depends on it, so two arcs over different
    # intervals are not the same quantity (#213)
    window: float | None = None
    window_unit: str = ""
    # a drop-out arc's strength minus the median strength of the other drop-out arcs measured against the
    # same full community (same target, study, medium, metric and reference), where there are at least two
    # others: what this removal did beyond the level the whole group shares (#209 option 2). None otherwise
    vs_other_removals: float | None = None
    # the mGrowthDB technique the target was measured by (fc, qpcr, 16s, ...), every distinct one its curves
    # on both sides of the comparison used, joined by "; " (#305). One for an arc of the comparison, which
    # never compares a species across techniques (growth.check_comparable); the integrated form fits over
    # the co-culture and the monoculture rate, so it names both if they differ. "unrecorded" where
    # mGrowthDB names none. Empty in a file older than v5
    technique: str = ""
    # when the supernatant of a spent-medium arc was taken off the donor, as the study words it ("stationary
    # phase", "24 h"), or "unrecorded" where it says nothing, which is every study mGrowthDB holds today
    # (v6). None on any other arc: there is no supernatant to have collected. Karoline asked for the field
    # on 2026-12-20, with the "unrecorded" value, because the collection time changes what such an
    # experiment measures and mGrowthDB has nowhere to record it yet
    collection_time: str | None = None
    rate_stage_method: str = ""
    rate_stage_n: int | None = None
    merged_arcs: int | None = None  # arcs merged into this one (register item 14), None when not merged
    strength_range: tuple = ()    # (lowest, highest) log2 mean of the merged arcs
    supporting_pairs: int | None = None  # with genus merging: the distinct species (or strain) pairs behind it
    merged_pairs: tuple = ()      # with genus merging: those pairs, as "source -> target"

    def validate(self) -> list:
        problems = []
        if self.effect not in EFFECTS:
            problems.append(f"edge {self.source}->{self.target}: effect {self.effect!r} not in {EFFECTS}")
        if self.status is not None and self.status not in STATUSES:
            problems.append(f"edge {self.source}->{self.target}: status {self.status!r} not in {STATUSES}")
        if self.weight is not None and self.weight < 0:
            problems.append(f"edge {self.source}->{self.target}: weight {self.weight} is negative")
        for flag in self.quality:
            if flag not in QUALITY_FLAGS:
                problems.append(f"edge {self.source}->{self.target}: quality flag {flag!r} not in {QUALITY_FLAGS}")
        for flag in self.cautions:
            if flag not in CAUTIONS:
                problems.append(f"edge {self.source}->{self.target}: caution {flag!r} not in {CAUTIONS}")
        if self.outcome is not None and self.outcome not in OUTCOMES:
            problems.append(f"edge {self.source}->{self.target}: outcome {self.outcome!r} not in {OUTCOMES}")
        if isinstance(self.evidence, str) or not all(v in EVIDENCE for v in self.evidence):
            problems.append(f"edge {self.source}->{self.target}: evidence {self.evidence!r} is not a list "
                            f"of {EVIDENCE}")
        # the field is when a supernatant was collected, so it means nothing on an arc that rests on none,
        # and a reader filtering on it would silently take such an arc for a spent-medium one
        if self.collection_time is not None and SPENT_MEDIUM not in self.evidence:
            problems.append(f"edge {self.source}->{self.target}: collection_time "
                            f"{self.collection_time!r} on evidence {self.evidence!r}, where only "
                            f"{SPENT_MEDIUM} rests on a collected supernatant")
        if not self.study_ids:
            problems.append(
                f"edge {self.source}->{self.target}: no study_ids "
                "(edge-level attribution requires at least one)"
            )
        return problems


@dataclass
class InteractionNetwork:
    nodes: dict = field(default_factory=dict)     # id -> Node
    edges: list = field(default_factory=list)     # list[Edge]
    studies: dict = field(default_factory=dict)   # id -> Study
    meta: dict = field(default_factory=dict)      # source_db, query organisms, condition, tool version, ...
    schema: str = SCHEMA

    def add_study(self, study: Study) -> None:
        self.studies[study.id] = study

    def add_node(self, node: Node) -> None:
        self.nodes[node.id] = node

    def add_edge(self, edge: Edge) -> None:
        self.edges.append(edge)

    def validate(self) -> list:
        """Return every structural problem (empty list means the network is well formed)."""
        problems = []
        for e in self.edges:
            problems += e.validate()
            if e.source not in self.nodes:
                problems.append(f"edge references missing source node {e.source!r}")
            if e.target not in self.nodes:
                problems.append(f"edge references missing target node {e.target!r}")
            for sid in e.study_ids:
                if sid not in self.studies:
                    problems.append(f"edge {e.source}->{e.target} cites unknown study {sid!r}")
        return problems

    def to_dict(self) -> dict:
        return {
            "schema": self.schema,
            "meta": self.meta,
            "nodes": [asdict(n) for n in self.nodes.values()],
            "edges": [asdict(e) for e in self.edges],
            "studies": [asdict(s) for s in self.studies.values()],
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)

    @classmethod
    def from_dict(cls, d: dict) -> InteractionNetwork:
        net = cls(meta=d.get("meta", {}), schema=d.get("schema", SCHEMA))
        # a field this reader does not know is dropped for every record kind, not only for edges: Node
        # and Study raised on one, so the 0.2.0-against-0.3.0 failure stayed armed for the next release
        # that adds a node or study field (#142 item 10)
        known_nodes = {f.name for f in fields(Node)}
        known_studies = {f.name for f in fields(Study)}
        known = {f.name for f in fields(Edge)}
        for s in d.get("studies", []):
            net.add_study(Study(**{k: v for k, v in s.items() if k in known_studies}))
        for n in d.get("nodes", []):
            kept = {k: v for k, v in n.items() if k in known_nodes}
            if "merged_nodes" in kept:              # a JSON list, kept as the tuple the field is
                kept["merged_nodes"] = tuple(kept["merged_nodes"] or ())
            net.add_node(Node(**kept))
        for e in d.get("edges", []):
            # a field this reader does not know is dropped rather than raising, so a newer document is
            # read as far as it can be: `Edge(**e)` is what would have made 0.2.0 fail on a 0.3.0 network
            e = {k: v for k, v in e.items() if k in known}
            e["study_ids"] = tuple(e.get("study_ids", ()))
            e["community"] = tuple(e.get("community", ()))
            e["quality"] = tuple(e.get("quality", ()))
            e["notes"] = tuple(e.get("notes", ()))
            e["cautions"] = tuple(e.get("cautions", ()))
            e["experiments"] = tuple(e.get("experiments", ()))
            e["strength_range"] = tuple(e.get("strength_range", ()))
            # one value in a document of an older id, a list from v7: either reads as the list it means
            e["evidence"] = as_evidence(e.get("evidence"))
            e["merged_pairs"] = tuple(e.get("merged_pairs", ()))
            net.add_edge(Edge(**e))
        return net
