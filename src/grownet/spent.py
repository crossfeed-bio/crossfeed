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

from .media import NAME_ABBREVS, alterations, base_key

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
# `(?-i:...)`, because the whole pattern is case-insensitive and `[a-z0-9]` therefore matched the capital
# of the NEXT sentence: "... supernatant of B. longum subsp. infantis ATCC 15697. The cells were harvested
# after 72 h." read as one donor name, which is the very failure this rule is for (found in review,
# 2026-12-22; the live corpus is unaffected, since its donor clauses all end at "grown on" or a comma
# first). And after the abbreviations a name writes, whatever follows them: "str. MWF001" begins with a
# capital, and the lowercase rule alone cut that name at "Comamonas testosteroni str".
# so the rule is written as what a NAME writes: one of those abbreviations, word-bounded, followed by an
# epithet or a designation, or a period between two digits ("2.4.1"). Three earlier spellings of it each
# let a clause run into the next sentence (every one found in review, and none of them on a description
# mGrowthDB holds today, whose donor clauses end at "grown on" or a comma first):
#   * "a lowercase letter or a digit follows" under `(?i)`, which matched the capital of the next sentence;
#   * the same rule case-sensitive, where the digit half joined "... caecimuris I48. 16S rRNA gene
#     sequencing confirmed ..." into the name;
#   * the abbreviations without a word boundary, where "taken from the cultivar. Growth was monitored"
#     joined on the "var" inside "cultivar", and with anything at all allowed after them, where a name
#     ENDING in "sp." ("spent medium of Ruegeria sp. Growth was monitored") took the next sentence too.
_LOWER = r"(?-i:[a-z])"
# ONE list, and the lookbehinds below are built from it: they were two hand-written copies, and where
# they disagree `_NOT_A_NAME_DOT` blocks the terminator while `_IN_NAME_DOT` refuses the body, so DONOR
# matches nothing at all -- dropping `subsp`, `spp`, `bv` or `pv` from the copy here left the whole
# suite green while cutting the donor off at the abbreviation (found in review, 2026-12-22).
# `serovar` and `biovar` are entries of their own: `\bvar` cannot match inside them, so the claim that
# they end in "var" and need none was false and "Brucella abortus biovar. 1" was cut at "biovar" (same
# review; no Salmonella or Brucella record in mGrowthDB today). A CAPITALIZED serovar epithet with no
# digit ("serovar. Typhimurium LT2") still ends the clause: what may follow an abbreviation is `_EPITHET`,
# and widening it to any capital is what let a name swallow the next sentence. Such a name comes out as
# "Salmonella enterica serovar", which no strain record matches, so the run is refused and named rather
# than read wrongly.
# ... read from `media`, which applies the same list to the same organism names in the medium key, so
# the two rules cannot drift: the medium rule had no name-period rule at all while this one did, and two
# donors keyed as one medium for a year's worth of abbreviated genera (found in review, 2026-12-29).
_ABBREVS = NAME_ABBREVS
_ABBREV = r"(?:" + "|".join(_ABBREVS) + r")"
# What a name writes after such an abbreviation: an epithet (a lowercase word, which no sentence begins
# with) or a designation, a token holding a digit ("MWF001", "K-12", "3_1_23", "1"). A designation also
# has to be followed by something a NAME is followed by, since mGrowthDB breaks a sentence before a digit
# and "spent medium of Ruegeria sp. 1F187 cells were removed by filtration" read the next sentence into
# the name and then matched its designation to another study's record, giving a confidently wrong donor,
# Vibrio tasmaniensis 1F-187, where the description says Ruegeria (found in review, 2026-12-22; the same
# shape with "OD600", mGrowthDB's own word, was not even caught by the no-record refusal). What a name is
# followed by: the end, a clause separator, "grown on", a replicate count, another abbreviation (so that
# "str. K-12 substr. MG1655" stays whole), or the "=" of an equivalent-name list.
# A culture-collection prefix, which carries no digit of its own, belongs to the designation: the live
# records `Variovorax sp. JGI 001013-H06` (SMGDB00000019) and the common `sp. DSM 17395` spelling were cut
# at the abbreviation, so the donor read as "Variovorax sp", which no record matches -- a refusal, but one
# that quotes a mangled name back at the reader (found in review, 2026-12-22). Neither study writes a
# spent-medium description today, so this is reachable and unobserved.
# The collections are NAMED, because the first version took any two-to-six-letter capital word and so took
# the one that opens the next sentence: "spent medium of Ruegeria sp. OD 600, measured hourly" read the
# donor as "Ruegeria sp. OD 600", which is mGrowthDB's own word for the reading, and HPLC, PCR and DNA
# open sentences in method prose the same way (found in the next round of the same review).
_COLLECTIONS = (r"ATCC|DSMZ|DSM|JCM|NCTC|NCIMB|NCCB|CCUG|CECT|LMG|KCTC|NBRC|CGMCC|JGI|VPI|WAL|CIP|BCRC"
                r"|NRRL|ATTC|KB|YL")
_DESIGNATION = (r"(?:(?-i:" + _COLLECTIONS + r")\s+)?"
                r"(?:[A-Za-z0-9][-_A-Za-z0-9]*(?-i:\d)[-_A-Za-z0-9]*|(?-i:\d)[-_A-Za-z0-9]*)")
_NAME_GOES_ON = (r"(?=\s*(?:$|[;(,.]|=|with\s+\d|grown on\b|" + _ABBREV + r"\.))")
_EPITHET = r"(?:" + _LOWER + r"|" + _DESIGNATION + _NAME_GOES_ON + r")"
# A period belongs to the name when a lowercase letter follows it, which is a genus initial or an epithet
# ("B. caecimuris", "subsp. infantis"); when it follows one of the abbreviations above, word-bounded, and
# a designation or an epithet follows ("str. MWF001"); or when it sits between two digits ("2.4.1").
# ... or when it sits between a letter and a digit with no space ("A.3.12"), which is the same rule as
# between two digits: mGrowthDB breaks a sentence with a space after the period, so a digit touching it is
# part of the name. The live record `Pseudomonas putida A.3.12` (SMGDB00000031) matched NO rule, so DONOR
# matched nothing at all and `read` returned (None, ""), which the derivation drops without a line
# anywhere -- the run vanished rather than being refused (found in review, 2026-12-22).
_IN_NAME_DOT = (r"(?:\.(?=\s*" + _LOWER + r")|\b" + _ABBREV + r"\.(?=\s*" + _EPITHET + r")"
                r"|(?<=(?-i:\d))\.(?=(?-i:\d))|(?<=(?-i:[A-Za-z]))\.(?=(?-i:\d)))")
# and the period that ENDS a clause is every other one, which is that rule negated
_CLAUSE_DOT = r"\.(?!\s*" + _LOWER + r")(?!(?-i:\d))"
_NOT_AN_ABBREV = "".join(rf"(?<!\b{word})" for word in _ABBREVS)
_NOT_A_NAME_DOT = (r"(?:" + _NOT_AN_ABBREV + _CLAUSE_DOT
                   + r"|" + _CLAUSE_DOT + r"(?!\s*" + _EPITHET + r"))")
# The comma is in both, body and terminator: the comment above has always said a list separator ends the
# donor and no pattern said so, so "conditioned medium of Bacteroides caecimuris I48, harvested in late
# stationary phase" read the whole clause as the donor's name and then said "no strain of the study is
# Bacteroides caecimuris I48, harvested in late stationary phase" (found in review, 2026-12-21).
DONOR = re.compile(r"(?i)\b" + _SPENT + r" of\s+(?P<donor>(?:[^.;(),]|" + _IN_NAME_DOT + r")+?)\s*"
                   r"(?=\bgrown on\b|[;(,]|" + _NOT_A_NAME_DOT + r"|\bwith \d|$)")
# A strain designation: at least two letters and two digits, however the two are spelled apart
# ("ATCC 15697", "VPI-5482", "MG1655"), or at least four characters that mix letters and digits with no
# two letters together ("1F187", "A3M17", both donors of SMGDB00000023, whose runs said "no strain of the
# study is 1F187" of a study holding `Vibrio tasmaniensis 1F-187`; found in review, 2026-12-21). One
# letter beside one number is still not a designation: "D4" and "M12" are designations of SMGDB00000024's
# strains and a single letter beside a number matches far too much prose.
_DESIGNATION = re.compile(r"(?i)\b([a-z]{2,})[\s-]*(\d{2,})\b")
# and one token that mixes letters and digits, at least four characters of them, with at least two digits:
# "1F187", "A3M17".
_MIXED = re.compile(r"(?i)\b(?=[a-z0-9-]*[a-z])(?=[a-z0-9-]*\d)[a-z0-9-]{4,}\b")
# "collected after 24 h", "harvested in stationary phase". The study's own words are kept, not normalized:
# a reader of the arc sees what the study said. SMGDB00000024 states none of these.
_PHASE = r"(?:early[\s-]|mid[\s-]|late[\s-])?(?:exponential|stationary|log|lag)(?:\s+phase)?"
_WHEN = (r"\d+(?:\.\d+)?\s*(?:h|hr|hrs|hours?|min|minutes?|d|days?|wk|wks|weeks?)\b(?!\s*intervals?)|"
         + _PHASE)
# Neither "sampled" nor "taken" is in the verb list, and for the same reason: a description that says
# the supernatant came from X "and OD was sampled at 3 h intervals for 48 h", or "and OD600 readings were
# taken at 48 h", then reported the recipient's reading interval as the donor's harvest time, which is a
# claim about what the medium was (found in review, 2026-12-21, both of them).
_COLLECT = r"(?:collected|harvested|removed|filtered)"
# Anchored on the same wording as the donor, not on "supernatant": a study that writes "spent medium of"
# throughout then said nothing of its collection time and the report called that "the study records no
# collection time for the supernatant", which is the false sentence this field exists to avoid. The
# clause has to be about the medium, so the verb follows the wording inside one sentence.
# A period inside a name ends no clause, so "supernatant of Bifidobacterium longum subsp. infantis ATCC
# 15697 ... collected after 24 h" read as two sentences and the time was lost, for the very donors the one
# spent-media study holds. `_TO_VERB` below carries that rule, in the tempered form the clause-break fix
# gave it; the plain `_IN_SENTENCE` it was built from is gone with the comment that described it
# (found in review, 2026-12-22; no description records a time today).
# AFTER the verb the clause ends at a comma as well: "spent medium of X, filtered through a 0.22 um
# membrane, and its growth was monitored by optical density at 24 h" reported the recipient's reading
# time as the medium's, in one sentence and with a verb from the list, which the sentence rule cannot
# catch (found in review, 2026-12-22).
_IN_CLAUSE = r"(?:[^.;,]|" + _IN_NAME_DOT + r")"
# BEFORE the verb a comma was allowed, and that left the same false reading open the other way round:
# "spent medium of Bacteroides caecimuris I48, and the cells of the recipient were harvested for
# counting at 24 h" read the recipient's own counting time as the medium's collection time, in one
# sentence and with a verb from the list (found in review, 2026-12-22). A comma there is allowed only
# where the verb itself follows it, which is the participle attached to the medium ("supernatant of X,
# collected after 24 h"), and not where a new subject stands between them.
# "and" breaks the clause as a comma does, and for the same reason: "spent medium of Bacteroides
# caecimuris I48 (ratio 1:1) and cells were harvested for counting at 24 h", which is a live description
# with one clause added, reported the recipient's counting time as the supernatant's collection time with
# no comma anywhere in it, so the comma was never what made the reading false (found in review,
# 2026-12-22).
#
# Then enumerating the joiners was found to be a losing game, twice over in one round (found in review,
# 2026-12-22):
#  - `with` was one of them, and **every** live spent-medium description ends with "with N replicates"
#    (267 of 267, measured). It consumed the one break the rule allowed, so the moment a study states its
#    collection time in the ordinary place -- "... (ratio 1:1) with 2 replicates, collected after 24 h" --
#    the field read `unrecorded` and the report said the study records none, which is the false sentence
#    this field exists to avoid. But `with` is NOT harmless: it heads the absolute construction, which
#    carries a new subject and a participle -- "with recipient cells harvested for counting at 24 h" is
#    the same defect as "and cells were harvested", in two words instead of three -- so dropping it moved
#    the defect rather than removing it (found in the next round of the same review). It is a break again,
#    except in front of a bare quantity, which is the replicate count and nothing else.
#  - A subordinating conjunction joins a new subject exactly as "and" does: "before recipient cells were
#    harvested for counting at 24 h", and the same with after, while, until and so that, all reported the
#    recipient's time as the medium's. Five of five survived the round-6 rule.
#
# So the rule is stated as what it was always after: NO NEW SUBJECT stands between the wording for the
# medium and the verb. The span is a run of segments; a break may begin a new segment only where the verb
# itself or a CONNECTOR follows it, and a connector is a word that cannot be a subject (a conjunction, a
# relative pronoun, an auxiliary). "and cells were harvested" fails because "cells" is neither; "X, which
# had been grown on lactose, was collected after 48 h" passes, segment by segment, because each break is
# followed by one. A span this cannot read leaves the time unrecorded rather than claiming one.
_BREAK = (r"(?:,\s*|\bwith\s+(?!\d)|\band\s+|\bthen\s+|\bbefore\s+|\bafter\s+|\bwhile\s+|\buntil\s+"
          r"|\bonce\s+|\bwhereupon\s+|\bso that\s+|\bbut\s+|\bafter which\s+)")
_CONNECT = (r"(?:and|then|which|that|who|was|were|is|are|had been|have been|having been|had|has)\s+")
_SEGMENT = r"(?:(?!" + _BREAK + r")(?:[^.;,]|" + _IN_NAME_DOT + r"))*?"
_TO_VERB = (r"(?:" + _SEGMENT + _BREAK + r"(?=\s*(?:" + _CONNECT + r"|" + _COLLECT + r"\b))" + r")*?"
            + _SEGMENT)
# A possessive in front of the wording for the medium refers back to the RECIPIENT, and its clause is not
# about the medium: "... grown on lactose (ratio 1:1) and its own supernatant was removed for metabolomics
# at 48 h" gave the anchor a second mention of the word with a clause of the recipient's after it, and the
# recipient's removal time was reported as the medium's (found in review, 2026-12-22). "The supernatant
# was collected after 24 h", a sentence of its own, is the shape Karoline's own work writes and is read.
#
# Tested in `collection_time` and not as a lookbehind on the pattern, because a lookbehind there sits in
# front of `_SPENT`, whose "cell-free" prefix is OPTIONAL: the engine simply restarts at "supernatant",
# where what precedes it is "free " and no lookbehind fires. "and its own CELL-FREE supernatant was
# removed ... at 48 h" read 48 h, in the very wording SMGDB00000024 uses for the medium in 180 of its
# runs, and "the recipient's own" was missing from the list besides (found in the same review).
_POSSESSIVE = re.compile(r"(?i)(?:its|their|his|her|the recipient's|the organism's)(?:\s+own)?\s*$")


def _the_recipient_s(text: str, at: int) -> bool:
    """Whether the wording for the medium at `at` is the recipient's own, by what stands in front of it.

    Asked of the text and not of the pattern, so that the optional "cell-free" prefix cannot step over
    the test: whatever part of the wording the match began at, the words before the whole phrase are the
    ones read.
    """
    before = text[:at]
    for prefix in ("cell-free ", "cell free ", "cellfree ", "spent ", "conditioned ", "own "):
        if before.lower().endswith(prefix):
            before = before[: -len(prefix)]
    return bool(_POSSESSIVE.search(before))


COLLECTED = re.compile(r"(?i)\b" + _SPENT + r"\b" + _TO_VERB
                       + r"\b" + _COLLECT + r"\b"
                       + _IN_CLAUSE + r"*?\b(?:after|at|in|during)\s+(?P<when>" + _WHEN + ")")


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
        mine, theirs = genus_species(self.recipient), genus_species(self.donor_strain)
        # "Bacteroides sp. 3_1_23" and "Bacteroides sp. 2_1_22" are two species of one genus, both
        # records of SMGDB00000010 under taxon ids of their own, and genus-and-species collapses them to
        # "bacteroides sp." Reading that as one organism dropped the run with a line that named two
        # (found in review, 2026-12-21), so an unidentified species counts as the same one only where the
        # whole names agree.
        if mine and mine.split()[-1].rstrip(".") in ("sp", "spp"):
            return _plain(self.recipient) == _plain(self.donor_strain)
        return mine == theirs


def genus_species_of(design) -> str:
    """The species the donor and the recipient share, for the reason a self run gives.

    The reason said "the organism grown in its own spent medium measures itself", which names one organism
    while the line beside it names two: in SMGDB00000024 the donor is B. longum subsp. infantis ATCC 15697
    and the recipients are three other B. longum strains, two nodes of one species (found in review).
    """
    return _genus_species(design.recipient) or _genus_species(design.donor_strain)


def species_label(design) -> str:
    """The species as a reader of a report meets it: capitalized, which `genus_species` is not, since it
    is a node key (the reason read "both bifidobacterium longum"; found in review, 2026-12-21)."""
    shared = genus_species_of(design)
    return shared[:1].upper() + shared[1:] if shared else shared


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
    found = {f"{a.lower()}{b}" for a, b in _DESIGNATION.findall(text or "")}
    return found | {_plain(m).replace(" ", "") for m in _MIXED.findall(text or "")
                    if len(re.sub(r"[^0-9]", "", m)) >= 2}


def _names_of(strain: dict) -> set:
    """A strain's own spellings: mGrowthDB joins a strain's synonyms with "=" in one name field."""
    name = strain.get("name") or ""
    return {_plain(part) for part in name.split("=") if _plain(part)}


def _genus_species(name: str) -> str:
    """Genus and species, with the brackets mGrowthDB writes around a disputed genus removed.

    Its strain records hold "[Clostridium] innocuum" while a description names "Clostridium innocuum I46",
    so the genus-and-species route missed the 8 runs of SMGDB00000022 whose donor is that organism and
    said "no strain of the study is Clostridium innocuum I46" with the strain in the list (found in
    review, 2026-12-21; a first note of it said 32, which was every unplaced run of that study and not
    the brackets' share). Only this module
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
    singles: list = []
    for how, fits in routes:
        found = [s for s in strains if fits(s)]
        if len(found) == 1 and not any(found[0] is s for s in singles):
            singles.append(found[0])
        if found and len(found) > 1 and not ambiguous[0]:
            ambiguous = (found, how)
    # A LESS specific route naming a DIFFERENT strain is a disagreement, not a fallback. "spent medium of
    # Ruegeria sp. 1F187" parses correctly and then matched the designation 1F187 to another study's
    # Vibrio tasmaniensis 1F-187, while its genus and species place Ruegeria sp. A3M17: the first route to
    # place exactly one strain won, and nothing asked whether another placed a different one. The arc went
    # out naming an organism the description does not mention, with no parse error to see (found in review,
    # 2026-12-22; both records are live, and both are in SMGDB00000023 -- the study ids this comment first
    # gave were wrong: SMGDB00000031 is where `Pseudomonas putida A.3.12` above lives, which is another
    # story altogether; re-read live, 2026-12-22). Two routes naming two strains
    # is the same situation as one route naming two, so `read` refuses it the same way and names both.
    if len(singles) > 1:
        return singles, "two routes"
    if singles:
        for how, fits in routes:
            if [s for s in strains if fits(s)] == singles:
                return singles, how
    return ambiguous


# "Bacteroides thetaiotaomicron VPI-5482 was cultured in carbon-free mZMB and cell-free supernatant of
# ...": every spent-medium description in mGrowthDB names the organism that grew before the verb.
# The comma terminates the subject, as it terminates the donor: a description opening "Unlike ATCC 15697,
# Bifidobacterium longum M12 was grown in ..." read the whole clause as the organism that grew, placed it
# on ATCC 15697's record, and then refused a sound run with a sentence naming M12 on both sides of a
# disagreement (found in review, 2026-12-22; no description in mGrowthDB does this today).
# `inoculated`, `propagated`, `resuspended`, `transferred` and `suspended` are in the list because a verb
# outside it skipped the whole check: with no subject found, `read` had nothing to compare against the
# study's own record, so "Bacteroides thetaiotaomicron VPI-5482 was inoculated into ... supernatant of
# Bifidobacterium bifidum JCM 1254", with a third organism recorded as the organism of the run, was read
# and the arc went out under that record's name -- the same sentence with "was cultured in" is refused
# (found in review, 2026-12-22).
RECIPIENT = re.compile(r"(?i)(?:^|,)\s*(?P<recipient>(?:[^.;(),]|" + _IN_NAME_DOT + r")+?)\s+was\s+"
                       r"(?:cultured|grown|cultivated|incubated|inoculated|propagated|resuspended"
                       r"|transferred|suspended)\b")


def recipient_phrase(experiment: dict) -> str:
    """The organism the description says was grown, or "" where it does not say."""
    return recipient_clause(experiment)[0]


def recipient_clause(experiment: dict) -> tuple:
    """(the organism the description says was grown, whether that subject stands AFTER the medium).

    Both parts are read inside the sentence that names the medium, which is the sentence the arc is about.

    The second part is what tells a clause ABOUT THE DONOR from the sentence's own subject. They read
    alike once resolved, so a guard that only asked what the subject resolves to cleared a real
    disagreement: "Bifidobacterium longum was cultured in ... supernatant of Bifidobacterium infantis
    ATCC 15697" with Escherichia coli recorded as the organism of the run went out saying E. coli grew
    (found in review, 2026-12-22).

    "After a comma" was the first answer to that and is the wrong question, twice over (found in the next
    round of the same review): one leading adverbial -- "In carbon-free mZMB, Bifidobacterium longum was
    cultured in ..." -- put the sentence's OWN subject after a comma and cleared that disagreement again,
    and a preculture clause written as a sentence of its own, BEFORE the one naming the medium, could
    never clear anything, so a sound run was refused with the unactionable sentence the guard exists to
    prevent. A clause about the donor's preculture stands after the medium it precultured; the sentence's
    own subject stands before it.
    """
    whole = text = " ".join((experiment.get("description") or "").split())
    # the sentence that names the medium, so that a subject in another one is not read as this run's. A
    # period inside a name ends no sentence here either, which is what `_NOT_A_NAME_DOT` is for.
    medium = DONOR.search(text)
    if medium:
        starts = [0, *(m.end() for m in re.finditer(_NOT_A_NAME_DOT, text[: medium.start()]))]
        ends = [len(text), *(medium.start() + m.start()
                             for m in re.finditer(_NOT_A_NAME_DOT, text[medium.start():]))]
        text = text[starts[-1]:ends[1] if len(ends) > 1 else len(text)]
        medium = DONOR.search(text)
    found = RECIPIENT.search(text)
    if not found and whole != text:
        # ... and where that sentence names no grower, the preceding ones are read: a description that
        # names it in a sentence of its own ("Bifidobacterium longum M12 was cultured in carbon-free mZMB.
        # The medium was mixed one to one with cell-free supernatant of ...") left this with nothing to
        # return, so `read` skipped the comparison altogether and accepted whatever the run recorded --
        # the very hole the sentence scope was meant to close, reopened for the descriptions that use two
        # sentences (found in review, 2026-12-22; no live description has more than one sentence today).
        # A subject standing before the medium is never a clause of the donor's, so it stands as the
        # sentence's own subject does.
        found = RECIPIENT.search(whole)
        if found and found.start() < whole.index(text):
            return found.group("recipient").strip(), False
        found = None
    if not found:
        return "", False
    return found.group("recipient").strip(), bool(medium) and found.start() > medium.start()


def donor_phrase(experiment: dict) -> str:
    """The donor as the description names it, or "" where the experiment is not a spent-medium run."""
    found = DONOR.search(" ".join((experiment.get("description") or "").split()))
    return found.group("donor").strip() if found else ""


def collection_time(experiment: dict) -> str:
    """When the spent medium was collected, in the study's own words, or `unrecorded`.

    A time this cannot read reads as `unrecorded`, which is what the field means: the study says nothing
    this tool could turn into a collection time. A fallback that returned the clause's own words instead
    was tried on 2026-12-21 and taken out the same day: because the clause may start at the donor phrase's
    own "supernatant", it returned things like "of Bifidobacterium bifidum JCM 1254 grown on lactose,
    filtered through a 0" (truncated mid-number, since the window stops at a period) and the report then
    printed them as "supernatant collected <those words>". It also undid the guard against reading a
    recipient's reading interval as a harvest time, by returning the interval clause as free text, and it
    raised IndexError on a sentence beginning with a capital "Supernatant". A field that says nothing is
    better than one that says something false about what the medium was.
    """
    text = " ".join((experiment.get("description") or "").split())
    for found in COLLECTED.finditer(text):
        if _the_recipient_s(text, found.start()):
            continue
        return found.group("when").strip()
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
        # The control has to be the SAME STRAIN, by name: a sibling strain under the shared taxon id is
        # another organism, and this once tested the taxon ids first, which no outcome could depend on
        # (the name test below is strictly stronger; found in review, 2026-12-21)
        if (members[0].get("name") or "") != design.recipient:
            continue
        sources = {carbon_compound(t[1:]) for t in alterations(exp) if t.startswith("+")}
        # and the same base medium: the spent medium is the plain one with its carbon gone and a
        # supernatant added, so the BASE has to be the same one or the ratio carries the difference
        # between two media. It refuses no control in mGrowthDB today, where every study states one base
        # medium throughout; a first reading of this cited SMGDB00000022's monocultures with and without
        # mucin, which `base_key` reads as the same base `mbhi`, since mucin is an alteration and not the
        # base (found in review, 2026-12-21). The alteration sets are what would tell those apart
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
        # "no strain of the study is Clostridium clostridioforme YL32" was said of a study holding that
        # organism as `Enterocloster clostridioformis`, its current name: a reader of a ten-member study
        # was told three of its members are not in it. Matching across renames is a method question; the
        # sentence says what the tool actually did (found in review, 2026-12-21).
        return None, (f"no strain record of the study matches {phrase} as this run writes it, so there is "
                      "no node to carry the arc")
    # EVERY matched record, not every taxon id: SMGDB00000025 holds nine records "CD Strain 289" to
    # "CD Strain 298" under one taxon id, and SMGDB00000024 three Bifidobacterium longum strains under
    # taxon 216816, so counting taxa let a phrase that reaches nine organisms pass and silently name the
    # first of them as the donor (found in review, 2026-12-21).
    if len(found) > 1:
        return None, (f"{phrase} matches more than one strain of the study "
                      f"({', '.join(sorted(s.get('name') or '' for s in found))})")
    donor, recipient = found[0], members[0]
    # The description names the organism that grew, and mGrowthDB's own `communityStrains` does too. Where
    # the two disagree the run cannot be read: in SMGDB00000024, `VPI5482_in_JCM1254_LNnT` describes
    # Bacteroides thetaiotaomicron VPI-5482 growing in B. bifidum's supernatant while its one community
    # strain is B. longum subsp. infantis ATCC 15697, and the arc went out as if ATCC 15697 had grown
    # there, beside another arc of the same pair, medium and direction with a contradictory strength
    # (found in review, 2026-12-21). Data are corrected in mGrowthDB, never here, so the run is refused
    # and the report says which two records disagree.
    said, after_comma = recipient_clause(experiment)
    if said:
        # Not "resolves to exactly one record": a subject that resolves to SEVERAL (a bare "Bifidobacterium
        # longum", where SMGDB00000024 holds four such records) went unchecked, and a run whose own record
        # is in none of them went out under that record's name (found in review, 2026-12-22). Where the
        # description places the organism on no record at all the names are a rename apart, which is not a
        # disagreement: `read` has no way to tell, so those runs are left to the donor rule.
        by_description, _ = _match(said, strains)
        names = {(x.get("name") or "") for x in by_description}
        # And not where the subject resolves to the DONOR: `RECIPIENT` takes the first subject after any
        # comma, so a clause about the donor's own preculture ("..., Bacteroides caecimuris I48 was grown
        # in mBHI for 24 h beforehand") became the subject, and the refusal then read "the description
        # says I48 was grown in the spent medium of I48 and the study records innocuum ...; the two
        # disagree", which is not a statement a reader can act on. A description cannot be saying the
        # donor grew in its own supernatant and be describing a disagreement at the same time (found in
        # review, 2026-12-22).
        # The donor's record among the matches, not only alone: `_match` resolves a bare species to every
        # record of it, so a preculture clause naming the donor by species ("..., Bifidobacterium longum
        # was grown on lactose for 24 h beforehand", where study 24 holds four records of that species)
        # gave a superset, the guard did not fire, and the run was refused with the very sentence the
        # guard exists to remove (found in review, 2026-12-22).
        if (donor in by_description or (donor.get("name") or "") in names) and after_comma:
            names = set()
        if names and (recipient.get("name") or "") not in names:
            return None, (f"the description says {said} was grown in the spent medium of {phrase} and the "
                          f"study records {recipient.get('name')} as the organism of this run; the two "
                          "disagree, so which organism the curves belong to cannot be told")

    return SpentMedium(recipient=recipient.get("name") or "",
                       recipient_taxon=recipient.get("NCBId"),
                       donor=phrase,
                       donor_taxon=donor.get("NCBId"),
                       donor_strain=donor.get("name") or "",
                       carbon_source=carbon_source(experiment),
                       collection_time=collection_time(experiment),
                       matched_by=how,
                       base_medium=base_key(experiment)), ""
