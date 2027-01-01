"""Resolve species names to NCBI taxon ids, from mGrowthDB's own records.

mGrowthDB queries take NCBI taxon ids (`MGrowthDBClient.search`), while people type species names. Every
strain in mGrowthDB carries its taxon id (`NCBId` on an experiment's community strains), so the mapping is
built from the database itself: no second external service, and only names that mGrowthDB actually holds,
which are the only ones with data to find.

`species_index` crawls the studies once (the client caches responses, on disk when a cache_dir is set) and
returns genus and species keys mapped to the taxon ids seen under them. `resolve_species` turns what a
person typed, names or numeric taxon ids, into ids, and reports what mGrowthDB does not hold.

Nothing pulled here is written into the repository (see docs/DATA_GOVERNANCE.md).
"""
from __future__ import annotations

import difflib
import re

from .derive import genus_species
from .model import genus_name

STUDY_ID = "SMGDB{:08d}"
# stop crawling after this many consecutive study ids are absent. Study 3 is already missing; a larger gap
# (withdrawn or unpublished studies) would have hidden every later study from name lookups at 5, and now that
# the crawl runs in parallel, looking 25 ids further costs well under a second
MISS_RUN = 25
MAX_STUDIES = 500     # a hard stop, so a crawl can never run away


def _strain_entries(exp: dict):
    """(name, taxon id) for every community strain of an experiment that carries a taxon id."""
    for strain in exp.get("communityStrains", []):
        name, taxon = strain.get("name"), strain.get("NCBId")
        if name and taxon is not None:
            yield name, int(taxon)


class SpeciesIndex(dict):
    """The species list: genus and species key -> {taxon id: a name seen for it}, as a plain dict, plus
    `current`: taxon id -> its current name, the one used by the most recently published study holding it
    (Karoline, #24, 2026-09-18). Old names stay in the list, so they still resolve. `studies`: the ids of
    every study the crawl found, in id order, which the page's All network derives. `studies_with`: taxon
    id -> the ids of the studies whose experiments hold it, which the crawl sees and mGrowthDB's own
    strain search does not always return (see `studies_holding`)."""

    def __init__(self, *args, current=None, studies=(), studies_with=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.current = dict(current or {})
        self.studies = list(studies)
        self.studies_with = {k: list(v) for k, v in (studies_with or {}).items()}


def species_index(client, max_studies: int = MAX_STUDIES, progress=None) -> dict:
    """Map a genus and species key to {taxon id: a name seen for it}, crawled from mGrowthDB.

    Study ids are consecutive, so the crawl walks them and stops after MISS_RUN absent ids in a row. The
    studies and their experiments are read in parallel (`grownet.fetch`), then walked in id order, so the
    first name seen for a taxon is the same as a one-by-one crawl would keep. A study or experiment that
    cannot be read is skipped: a partial index is more useful than no index.
    """
    from .fetch import _each, study_ids_in_order

    if not (hasattr(client, "get_study") and hasattr(client, "get_experiment")):
        return _species_index_one_by_one(client, max_studies)
    ids = study_ids_in_order(client, STUDY_ID, max_studies, MISS_RUN)
    experiment_ids = [e["id"] for sid in ids for e in (client.get_study(sid) or {}).get("experiments", [])]
    _each(client.get_experiment, experiment_ids, progress, "Reading the species list of mGrowthDB")
    index, published, holds = {}, [], {}
    for order, sid in enumerate(ids):
        try:
            experiments = client.study_experiments(sid)       # from the cache the parallel reads filled
        except Exception:      # noqa: BLE001 - one unreadable study is skipped, the rest still count
            continue
        for exp in experiments:
            for name, taxon in _strain_entries(exp):
                index.setdefault(genus_species(name), {}).setdefault(taxon, name)
                # ... and WHERE it was seen, which is what a species search needs and mGrowthDB's strain
                # search does not always give: 64 of the 108 taxa in this crawl today sit in studies that
                # search does not return for them, and for 13 of the 28 studies that tag strains at all it
                # names not one of their taxa -- SMGDB00000024, the spent-media study, among them
                # (measured live taxon by taxon, 2026-12-22; see `studies_holding`)
                holds.setdefault(taxon, set()).add(sid)
        published.append(((client.get_study(sid) or {}).get("publishedAt") or "", order, experiments))
    seen: dict = {}
    for _, _, experiments in sorted(published, key=lambda p: (p[0], p[1])):    # the latest publication last
        for exp in experiments:
            for name, taxon in _strain_entries(exp):
                seen.setdefault(taxon, []).append(name)
    current = {taxon: current_name(names) for taxon, names in seen.items()}
    return SpeciesIndex(index, current=current, studies=ids,
                        studies_with={t: sorted(v) for t, v in holds.items()})


def studies_holding(index, taxon_ids, found=()) -> list:
    """The studies to search for these taxa: what mGrowthDB's strain search returned, plus what the
    species-list crawl saw, in id order.

    What is missing from the search is individual strain-to-study associations, not whole studies. Of
    today's 32 studies, 28 tag strains with NCBI ids in their experiments, and for 13 of those the search
    names the study for NOT ONE of its taxa -- SMGDB00000024 among them, so no species query could reach
    the spent-media study while `--all` derives 120 arcs from it, and the page told the reader "mGrowthDB
    holds these strains, but no study grows them", a negative the same tool's own All run disproves. One
    more, SMGDB00000018, is named for 4 of its 10 taxa and missing for 6, which is why the gap is read per
    association here and not per study. Of the 108 taxa in the crawl the search returns nothing at all for
    41 and some studies but not others for 23: 64 incomplete, 44 complete. (The remaining 4 studies tag no
    strain with an NCBI id at all, so there is nothing to index for them -- a separate matter, and not
    this one.) Measured live 2026-12-22, taxon by taxon; it is not a lag, SMGDB00000031 and 32 being
    indexed while SMGDB00000009 from November 2025 is not.

    The crawl is already in hand: it is what resolved the name. mGrowthDB's data are not corrected here;
    its index is simply not taken as the whole truth when this tool has read the experiments itself.
    """
    seen = {str(t) for t in taxon_ids}
    crawled = {sid for taxon, sids in getattr(index, "studies_with", {}).items() if str(taxon) in seen
               for sid in sids}
    return sorted({*found, *crawled})


def current_name(names: list) -> str:
    """The current name of a taxon from every name mGrowthDB gives it, oldest publication first (#24).

    The species is the most recent study's. The name is the most recent one under that species that
    carries a strain designation, where the most recent study gives none: taxon 411483 is "Faecalibacterium
    prausnitzii A2-165" in SMGDB00000004, "Faecalibacterium duncaniae A2-165" in studies 5 and 11, and
    "Faecalibacterium duncaniae" in study 10, the latest, so the strain was shown as the bare species and
    the designation a reader searched by was dropped. Only names mGrowthDB itself uses are returned: a
    designation is never moved from one name onto another (Karoline: data are corrected in mGrowthDB, not
    in the tool).
    """
    latest = names[-1]
    designated = [n for n in names if genus_species(n) == genus_species(latest) and len(n.split()) > 2]
    return designated[-1] if designated else latest


def _species_index_one_by_one(client, max_studies: int) -> dict:
    """The crawl for a client that only lists a study's experiments (as test doubles do)."""
    index, misses, found = {}, 0, []
    for n in range(1, max_studies + 1):
        if misses >= MISS_RUN:
            break
        try:
            experiments = client.study_experiments(STUDY_ID.format(n))
        except Exception:      # noqa: BLE001 - an absent id is expected; any other failure skips one study
            misses += 1
            continue
        misses = 0
        found.append(STUDY_ID.format(n))
        for exp in experiments:
            for name, taxon in _strain_entries(exp):
                index.setdefault(genus_species(name), {}).setdefault(taxon, name)
    return SpeciesIndex(index, studies=found)


# a list marker or numbering someone pasted along with a name: "- ", "* ", "1. ", "2) "
_BULLET = re.compile(r"^\s*(?:[-*\u2022]+|\d+[.)])\s+")
# an NCBI taxon id written the ways NCBI and papers write it: 476272, txid476272, NCBI:txid476272, taxid:476272
TAXON_ID = re.compile(r"(?i)^(?:ncbi\s*[:_-]?\s*)?(?:txid|taxid|taxon(?:\s*id)?)?\s*[:=]?\s*(\d+)$")
# what a species or strain name can hold: it starts with a letter (or "[" as in "[Clostridium] scindens")
_NAME = re.compile(r"^[\[A-Za-z][A-Za-z0-9 .,'\-\[\]()/:+]*$")


def split_entries(lines) -> list:
    """The entries in what someone typed or pasted: one per line, and also split at commas and semicolons,
    which no species or strain name contains; list markers are dropped."""
    out = []
    for line in lines:
        for part in re.split(r"[,;]", line or ""):
            part = _BULLET.sub("", part).strip()
            if part:
                out.append(part)
    return out


def _display(key: str) -> str:
    return key[:1].upper() + key[1:]


def _suggestions(text: str, index: dict) -> list:
    """Names mGrowthDB holds that the person may have meant: an abbreviated genus ("B. hydrogenotrophica"),
    or a close spelling."""
    key = genus_species(text)
    words = key.split()
    if len(words) >= 2 and (words[0].endswith(".") or len(words[0]) == 1):
        initial, epithet = words[0].rstrip(".")[:1], words[1]
        return [_display(k) for k in sorted(index)
                if len(k.split()) > 1 and k.split()[0].startswith(initial) and k.split()[1] == epithet][:8]
    return [_display(k) for k in difflib.get_close_matches(key, list(index), n=3, cutoff=0.8)]


def _genus_suggestions(key: str, index: dict) -> list:
    """Genera mGrowthDB holds that are spelled like the one typed."""
    genera = sorted({k.split()[0] for k in index})
    return [_display(g) for g in difflib.get_close_matches(key, genera, n=3, cutoff=0.8)]


def resolve_species(entries, index: dict) -> dict:
    """Resolve typed species names and taxon ids against an index from `species_index`.

    entries: strings, each a species name ("Faecalibacterium prausnitzii", strain designations and case
    ignored), a genus ("Blautia": every species of it that mGrowthDB holds, listed in "genera"), or a
    numeric NCBI taxon id ("853"), which is taken as given.

    One species name often carries several taxon ids in mGrowthDB: a species-level id and strain-level ids
    below it. They are the same species, so a name resolves to all of them and the caller shows which
    strains were used rather than asking the person to choose.

    An entry may carry a list marker ("- ", "1. ") and an id may be written as NCBI writes it ("txid476272").
    Returns {"taxon_ids": [ids in the order first seen], "resolved": [(entry, {taxon id: name})],
    "unresolved": [entries that gave nothing], "reasons": {entry: why}, "suggestions": {entry: [names]}}:
    unreadable text, a taxon id no strain in mGrowthDB carries, or a genus or name mGrowthDB does not hold,
    with the names it does hold that the person may have meant; "genera": {entry: [species]} for each
    genus entered.
    """
    out = {"taxon_ids": [], "resolved": [], "unresolved": [], "reasons": {}, "suggestions": {}, "genera": {}}

    def fail(text, reason, suggestions=()):
        out["unresolved"].append(text)
        out["reasons"][text] = reason
        if suggestions:
            out["suggestions"][text] = list(suggestions)

    for entry in entries:
        text = _BULLET.sub("", (entry or "")).strip()
        if not text:
            continue
        taxon_id = TAXON_ID.match(text)
        if taxon_id:
            taxon = int(taxon_id.group(1))
            name = next((names[taxon] for names in index.values() if taxon in names), None)
            if name is None:
                # an id no strain in mGrowthDB carries can give no result, so it is not taken as found
                fail(text, f"no strain in mGrowthDB has NCBI taxon id {taxon}")
                continue
            matches = {taxon: name}
        elif not _NAME.match(text):
            fail(text, "not readable as a species or strain name, nor as an NCBI taxon id")
            continue
        else:
            key = genus_species(text)
            matches = index.get(key)
            if not matches and len(key.split()) == 1:
                # a genus alone stands for every strain of it in mGrowthDB (Karoline, 2026-09-28), by the rule
                # the genus merge uses: "unclassified Bacteroides" is Bacteroides, "[Clostridium]" is not
                # Clostridium
                species = sorted(k for k in index if genus_name(k).lower() == genus_name(key).lower())
                if species:
                    matches = {t: n for k in species for t, n in index[k].items()}
                    out["genera"][text] = [_display(k) for k in species]
            if not matches:
                genus = len(key.split()) == 1
                fail(text, "no genus or species of this name in mGrowthDB" if genus
                     else "no species or strain of this name in mGrowthDB",
                     _genus_suggestions(key, index) if genus else _suggestions(text, index))
                continue
            matches = dict(matches)
        out["resolved"].append((text, matches))
        for taxon in matches:
            if taxon not in out["taxon_ids"]:
                out["taxon_ids"].append(taxon)
    return out
