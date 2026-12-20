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

from .media import alterations

UNRECORDED = "unrecorded"

# "cell-free supernatant of Bifidobacterium bifidum JCM 1254 grown on lactose (ratio 1:1)". The donor ends
# where the medium does: at "grown on", a bracket, a list separator, or the end of the sentence.
DONOR = re.compile(r"(?i)\bsupernatant of\s+(?P<donor>[^.;()]+?)\s*(?=\bgrown on\b|[.;(]|\bwith \d|$)")
# a strain designation: at least two letters and two digits, however the two are spelled apart
# ("ATCC 15697", "VPI-5482", "MG1655"). One letter is not enough: "D4" and "M12" are designations of this
# study's strains too, and a single letter beside a number matches far too much prose.
_DESIGNATION = re.compile(r"(?i)\b([a-z]{2,})[\s-]*(\d{2,})\b")
# "collected after 24 h", "harvested in stationary phase". The study's own words are kept, not normalized:
# a reader of the arc sees what the study said. SMGDB00000024 states none of these.
_PHASE = r"(?:early[\s-]|mid[\s-]|late[\s-])?(?:exponential|stationary|log|lag)(?:\s+phase)?"
_WHEN = r"\d+(?:\.\d+)?\s*(?:h|hr|hrs|hours?|min|minutes?|d|days?)\b|" + _PHASE
COLLECTED = re.compile(r"(?i)supernatant\b[^.;]*?\b(?:collected|harvested|taken|sampled)\b[^.;]*?"
                       r"\b(?:after|at|in|during)\s+(?P<when>" + _WHEN + ")")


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

    @property
    def self_run(self) -> bool:
        """The donor and the recipient are one node, so the run measures an organism against itself.

        Karoline, 2026-12-20: "The organism grown in its own spent medium would measure intra-specific
        competition (diagonal of the interaction matrix)", which is not an arc. This is a comparison of
        nodes and not of names, because the derivation keys species by genus and species: in
        SMGDB00000024 three Bifidobacterium longum strains grow in the supernatant of Bifidobacterium
        longum subsp. infantis, which is the same node under a different taxon.
        """
        from .derive import genus_species
        return genus_species(self.recipient) == genus_species(self.donor_strain)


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
    from .derive import genus_species
    return genus_species(name)


def _match(phrase: str, strains) -> tuple:
    """(matched strains, how) for the donor phrase, by the most specific route that reaches any strain."""
    routes = (
        ("name", lambda s: _plain(phrase) in _names_of(s)),
        ("designation", lambda s: bool(_designations(phrase) & _designations(s.get("name") or ""))),
        ("genus and species", lambda s: _genus_species(phrase) == _genus_species(s.get("name") or "")),
    )
    for how, fits in routes:
        found = [s for s in strains if fits(s)]
        if found:
            return found, how
    return [], ""


def donor_phrase(experiment: dict) -> str:
    """The donor as the description names it, or "" where the experiment is not a spent-medium run."""
    found = DONOR.search(" ".join((experiment.get("description") or "").split()))
    return found.group("donor").strip() if found else ""


def collection_time(experiment: dict) -> str:
    """When the supernatant was collected, in the study's words, or `unrecorded`."""
    found = COLLECTED.search(" ".join((experiment.get("description") or "").split()))
    return found.group("when").strip() if found else UNRECORDED


def carbon_source(experiment: dict) -> str:
    """The carbon source the donor was grown on, as the medium rule reads it (#355)."""
    for token in alterations(experiment):
        if token.startswith("+supernatant of ") and " grown on " in token:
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
        if wanted and wanted in sources:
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
    if len({s.get("NCBId") for s in found}) > 1:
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
                       matched_by=how), ""
