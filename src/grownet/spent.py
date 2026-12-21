"""Reading a spent-medium (cell-free supernatant) experiment (#356, for the feature on #354).

A spent-medium run grows one organism in the medium another organism left behind. SMGDB00000024 is the
first such study in mGrowthDB: a recipient in carbon-free mZMB mixed one to one with the cell-free
supernatant of a donor grown on one of five carbon sources. Karoline, 2026-12-20, on what it is for: "the
idea is to report on the effect of media coming from one organism on another organism grown in it".

mGrowthDB records such a run like any other experiment, so what the derivation needs is spread over three
places and only one of them is structured:

  * the **recipient** is the experiment's single community strain, with its taxon, as for any experiment;
  * the **donor** is named in prose alone ("cell-free supernatant of Bifidobacterium bifidum JCM 1254"),
    in the experiment's name (`ATCC15697_in_JCM1254_LAC`) and in the compartment's name (`JLAC`). It is
    matched against the strains the study itself holds, never parsed as a species name in general: the
    network's nodes are the organisms the study measured, and a donor that matches none of them has no
    node and no curves, so nothing is derived from that experiment and the reason says which organism it
    could not place;
  * the **carbon source** the donor was grown on comes from the medium rule (`media.alterations`, #355),
    which reads "grown on lactose" as part of the medium's identity.

The donors of SMGDB00000024 need three different routes to reach their strain records, which is why there
are three and not one: one donor is written exactly as its strain record, one agrees with its record only
on genus and species (the record spells the designation "Cato VIP 5482" where the description writes
"VPI-5482"), and one agrees only on the designation (the record is "Bifidobacterium longum subsp. infantis
ATCC 15697", the description "Bifidobacterium infantis ATCC 15697"). Each route is tried in turn, most
specific first, and a phrase that reaches more than one of the study's nodes is refused rather than
guessed. Which route carried it is kept in `matched_by`, so a reader can see how a donor was placed.

The **collection time** of the supernatant is Karoline's requirement of 2026-12-20: "We also need to record
the time point at which spent medium was collected", since a medium collected in exponential phase and one
collected after a day are different media. mGrowthDB records none for this study, in the study or in any of
its 240 experiments, so the value reads `unrecorded` until a study states one. A description that states a
time or a growth phase has it read, in the study's own words.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .media import alterations, base_key

UNRECORDED = "unrecorded"

# "cell-free supernatant of Bifidobacterium bifidum JCM 1254 grown on lactose (ratio 1:1)". The donor ends
# where the medium does: at "grown on", a bracket, a list separator, or the end of the sentence.
# THE WORDS A STUDY USES FOR IT VARY. Anchored on "supernatant of" alone, this read 180 runs of
# SMGDB00000024 and none of the 83 in SMGDB00000022 ("was cultured in fresh mBHI and spent medium of
# Bacteroides caecimuris I48 (ratio 1:1)") or the 4 in SMGDB00000023, so the tool told a reader of a study
# titled "Growth of 10 OMM members in fresh mBHI and in spent media of other members" that it holds only
# monocultures (found in review, 2026-12-21).
_SPENT = r"(?:cell[\s-]free\s+)?(?:supernatant|spent\s+medi(?:um|a)|conditioned\s+medi(?:um|a)|culture\s+filtrate)"
# A period belongs to the name when a lowercase letter or a digit follows it ("subsp. infantis", "sp.
# 3_1_23", "str. MWF001") and ends the clause otherwise. Both the body and the terminator have to say so,
# since the body is lazy: with the terminator alone the donor of
# "supernatant of Bifidobacterium longum subsp. infantis ATCC 15697" read as "Bifidobacterium longum subsp".
_NOT_A_NAME_DOT = r"\.(?!\s*[a-z0-9])"
DONOR = re.compile(r"(?i)\b" + _SPENT + r" of\s+(?P<donor>(?:[^.;()]|\.(?=\s*[a-z0-9]))+?)\s*"
                   r"(?=\bgrown on\b|[;(]|" + _NOT_A_NAME_DOT + r"|\bwith \d|$)")
# a strain designation: at least two letters and two digits, however the two are spelled apart
# ("ATCC 15697", "VPI-5482", "MG1655"). One letter is not enough: "D4" and "M12" are designations of this
# study's strains too, and a single letter beside a number matches far too much prose.
_DESIGNATION = re.compile(r"(?i)\b([a-z]{2,})[\s-]*(\d{2,})\b")
# "collected after 24 h", "harvested in stationary phase". The study's own words are kept, not normalized:
# a reader of the arc sees what the study said. SMGDB00000024 states none of these.
_PHASE = r"(?:early[\s-]|mid[\s-]|late[\s-])?(?:exponential|stationary|log|lag)(?:\s+phase)?"
_WHEN = (r"\d+(?:\.\d+)?\s*(?:h|hr|hrs|hours?|min|minutes?|d|days?|wk|wks|weeks?)\b(?!\s*intervals?)|"
         + _PHASE)
# "sampled" is not in the verb list: a description that says the supernatant came from X "and OD was
# sampled at 3 h intervals for 48 h" then reported the recipient's reading interval as the donor's
# harvest time, which is a claim about what the medium was (found in review, 2026-12-21).
_COLLECT = r"(?:collected|harvested|taken|removed|filtered)"
COLLECTED = re.compile(r"(?i)supernatant\b[^.;]*?\b" + _COLLECT + r"\b[^.;]*?"
                       r"\b(?:after|at|in|during)\s+(?P<when>" + _WHEN + ")")
# A collection clause whose time this does not understand ("after 2 weeks of batch culture at OD600 1.0"):
# the field then said `unrecorded` and the report told the reader the study records no collection time,
# which is false. The study's own words are kept instead, which is what the field holds anyway.
_COLLECT_CLAUSE = re.compile(r"(?i)supernatant\b[^.;]*?\b" + _COLLECT + r"\b(?P<words>[^.;]{0,80})")


@dataclass(frozen=True)
class SpentMedium:
    """What one spent-medium experiment says: who made the medium, who grew in it, and under what."""

    recipient: str                  # the strain name as the study writes it
    recipient_taxon: int | None     # its NCBI taxon, where mGrowthDB records one
    donor: str                      # the donor as the description names it, not as its record reads
    donor_taxon: int | None
    donor_strain: str               # the study's own record for the donor, which the match reached
    carbon_source: str              # what the donor was grown on, from the medium rule; "" where unstated
    collection_time: str            # the study's words, or `unrecorded`
    matched_by: str                 # "name", "designation" or "genus and species"
    base_medium: str = ""           # `media.base_key` of the run, so a control's base can be compared

    @property
    def self_run(self) -> bool:
        """The donor and the recipient are the same SPECIES, so the run measures intraspecific competition.

        Karoline, 2026-12-20: "The organism grown in its own spent medium would measure intra-specific
        competition (diagonal of the interaction matrix)", which is not an arc.

        By species, and the network's nodes are not always species: where mGrowthDB gives a strain its own
        taxon id the node is that strain, so in SMGDB00000024 Bifidobacterium longum M12 (node
        `bifidobacterium longum`, its taxon refused as a join key because three strains share it) and
        Bifidobacterium longum subsp. infantis ATCC 15697 (node `ncbi:391904`) are two nodes of one
        species, and 15 runs between them are dropped by this rule. That is deliberate under her wording,
        which is about the organism and not about the node; the docstring claimed the opposite, that this
        compares nodes, and the reason the report gives says so too (found in review, 2026-12-21).
        Whether a sibling strain of one species counts as "its own" is hers to settle.
        """
        from .derive import genus_species
        return genus_species(self.recipient) == genus_species(self.donor_strain)


def genus_species_of(design) -> str:
    """The species the donor and the recipient share, for the reason a self run gives.

    The reason said "the organism grown in its own spent medium measures itself", which names one organism
    while the line beside it names two: in SMGDB00000024 the donor is B. longum subsp. infantis ATCC 15697
    and the recipients are three other B. longum strains, two nodes of one species (found in review).
    """
    return _genus_species(design.recipient) or _genus_species(design.donor_strain)


def strains_of(experiments) -> tuple:
    """Every community strain of a study, in the order its experiments give them, without repeats.

    The donor is matched against the study and not against one experiment, which holds its recipient alone.
    """
    found, seen = [], set()
    for exp in experiments:
        for strain in exp.get("communityStrains") or []:
            key = (strain.get("name"), strain.get("NCBId"))
            if key[0] and key not in seen:
                seen.add(key)
                found.append(strain)
    return tuple(found)


def _plain(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).split())


def _designations(text: str) -> set:
    return {f"{a.lower()}{b}" for a, b in _DESIGNATION.findall(text or "")}


def _names_of(strain: dict) -> set:
    """A strain's own spellings: mGrowthDB joins a strain's synonyms with "=" in one name field."""
    name = strain.get("name") or ""
    return {_plain(part) for part in name.split("=") if _plain(part)}


def _genus_species(name: str) -> str:
    """Genus and species, with the brackets mGrowthDB writes around a disputed genus removed.

    Its strain records hold "[Clostridium] innocuum" while a description names "Clostridium innocuum I46",
    so the genus-and-species route missed 32 of SMGDB00000022's runs and said "no strain of the study is
    Clostridium innocuum I46" with the strain in the list (found in review, 2026-12-21). Only this module
    strips them: `derive.genus_species` also keys nodes, and a node id is not ours to change here.
    """
    from .derive import genus_species
    return genus_species((name or "").replace("[", "").replace("]", ""))


def _match(phrase: str, strains) -> tuple:
    """(matched strains, how) for the donor phrase, by the most specific route that reaches any strain."""
    routes = (
        ("name", lambda s: _plain(phrase) in _names_of(s)),
        ("designation", lambda s: bool(_designations(phrase) & _designations(s.get("name") or ""))),
        ("genus and species", lambda s: _genus_species(phrase) == _genus_species(s.get("name") or "")),
    )
    # A route that reaches SEVERAL strains does not end the search: four records of SMGDB00000013 share
    # the designation MWF001, so "Comamonas testosteroni MWF001" was refused as ambiguous although its
    # genus and species place it uniquely (found in review, 2026-12-21). The routes are ordered by how
    # specific they are, so the first that places exactly one strain wins; where none does, the first
    # ambiguous one is returned, and `read` refuses it by name.
    ambiguous = ([], "")
    for how, fits in routes:
        found = [s for s in strains if fits(s)]
        if len(found) == 1:
            return found, how
        if found and not ambiguous[0]:
            ambiguous = (found, how)
    return ambiguous


def donor_phrase(experiment: dict) -> str:
    """The donor as the description names it, or "" where the experiment is not a spent-medium run."""
    found = DONOR.search(" ".join((experiment.get("description") or "").split()))
    return found.group("donor").strip() if found else ""


def collection_time(experiment: dict) -> str:
    """When the supernatant was collected, in the study's words, or `unrecorded`.

    `unrecorded` means the description says nothing about collecting it. Where it does say something this
    cannot read as a time ("after 2 weeks", "at OD600 of 1.0"), the study's own words are returned rather
    than `unrecorded`, because the report turns `unrecorded` into "the study records no collection time",
    which would then be false (found in review, 2026-12-21).
    """
    text = " ".join((experiment.get("description") or "").split())
    found = COLLECTED.search(text)
    if found:
        return found.group("when").strip()
    clause = _COLLECT_CLAUSE.search(text)
    if clause:
        words = clause.group("words").strip(" ,")
        return (clause.group(0)[:clause.group(0).index(words)].split("supernatant", 1)[1].strip() + " "
                + words).strip() if words else UNRECORDED
    return UNRECORDED


def carbon_source(experiment: dict) -> str:
    """The carbon source the donor was grown on, as the medium rule reads it (#355)."""
    for token in alterations(experiment):
        # the medium rule writes the study's own words for the supernatant, which vary by study, so the
        # prefix is matched against all of them and not against "supernatant of" alone
        if token.startswith("+") and " of " in token and " grown on " in token:
            return token.split(" grown on ", 1)[1]
    return ""


# an amount at the start of a carbon-source token: the study states one for its oligosaccharides and not
# for the lactose its supernatants were made on, and "2% lactose" and "lactose" are one carbon source
_AMOUNT = re.compile(r"(?i)^\d+(?:\.\d+)?\s*(?:%|mm|mmol|g/l|mg/l|mg/ml|um|µm|μm)\s*")


def carbon_compound(token: str) -> str:
    """What a carbon-source token names, without its amount: "2% lactose" and "lactose" are one source."""
    return _AMOUNT.sub("", (token or "").strip())


def plain_controls(design, experiments) -> list:
    """The experiments a spent-medium run is compared with: the recipient grown in the plain medium on the
    same carbon source (Karoline, 2026-12-20: "the control is organism grown in standard medium").

    Matched on the carbon source and not on the medium's whole identity, which cannot match by
    construction: the spent medium is the plain one with its carbon gone and a supernatant added. A control
    is any single-strain run that is not itself a spent-medium run, that states the same carbon source with
    or without its amount, and that is **the same strain record**, not merely the same species.

    The strain and not the species, though the network's nodes are species: SMGDB00000024 holds four
    Bifidobacterium longum strains, and matching by species gave each spent-medium run four controls, so
    the ratio would have carried the differences between those strains as if they were the medium's effect.
    The recipient's own monoculture is recorded in the same study under the same conditions, so there is no
    reason to reach for another strain's. Where the recipient has no monoculture on that carbon source,
    there is no control and the run yields no arc.
    """
    wanted = carbon_compound(design.carbon_source)
    found = []
    for exp in experiments:
        members = exp.get("communityStrains") or []
        if len(members) != 1 or donor_phrase(exp):
            continue
        strain = members[0]
        same = (strain.get("NCBId") == design.recipient_taxon
                if strain.get("NCBId") is not None and design.recipient_taxon is not None
                else (strain.get("name") or "") == design.recipient)
        if not same or (strain.get("name") or "") != design.recipient:
            continue
        sources = {carbon_compound(t[1:]) for t in alterations(exp) if t.startswith("+")}
        # and the same base medium: the spent medium is the plain one with its carbon gone and a
        # supernatant added, so the BASE has to be the same one or the ratio carries the difference
        # between two media (SMGDB00000022 states its monocultures with and without mucin, in a study
        # whose spent runs state neither; found in review, 2026-12-21)
        if wanted and wanted in sources and base_key(exp) == design.base_medium:
            found.append(exp)
    return found


def read(experiment: dict, strains) -> tuple:
    """(what the experiment says, "") for a spent-medium run, else (None, why it cannot be read).

    (None, "") for an experiment that is not a spent-medium run at all, so a caller can walk a whole study
    without separating them first.
    """
    phrase = donor_phrase(experiment)
    if not phrase:
        return None, ""
    members = experiment.get("communityStrains") or []
    if len(members) != 1:
        return None, (f"the supernatant of {phrase} was given to "
                      f"{len(members)} organisms; a spent-medium run grows one")
    found, how = _match(phrase, strains)
    if not found:
        return None, f"no strain of the study is {phrase}, so there is no node to carry the arc"
    # EVERY matched record, not every taxon id: SMGDB00000025 holds nine records "CD Strain 289" to
    # "CD Strain 298" under one taxon id, and SMGDB00000024 three Bifidobacterium longum strains under
    # taxon 216816, so counting taxa let a phrase that reaches nine organisms pass and silently name the
    # first of them as the donor (found in review, 2026-12-21).
    if len(found) > 1:
        return None, (f"{phrase} matches more than one strain of the study "
                      f"({', '.join(sorted(s.get('name') or '' for s in found))})")
    donor, recipient = found[0], members[0]
    return SpentMedium(recipient=recipient.get("name") or "",
                       recipient_taxon=recipient.get("NCBId"),
                       donor=phrase,
                       donor_taxon=donor.get("NCBId"),
                       donor_strain=donor.get("name") or "",
                       carbon_source=carbon_source(experiment),
                       collection_time=collection_time(experiment),
                       matched_by=how,
                       base_medium=base_key(experiment)), ""
