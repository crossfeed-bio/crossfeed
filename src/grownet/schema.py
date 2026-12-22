"""The neutral interaction-network format: a published JSON Schema and a dependency-free validator.

What grownet emits (grownet.model.InteractionNetwork.to_dict) is the contract downstream tools read
(Syntropa, microbetag). SCHEMA_DOC is the canonical JSON Schema (draft-07); it is also shipped as
`schema/interaction_network.schema.json` so any tool in any language can validate against a file.

`validate_document` is NOT equivalent to that schema and this line used to say it was (#235 item 1). It
checks the enums, the required fields, a negative weight, and referential integrity that the schema
cannot express: every edge endpoint is a declared node, every cited study is declared, and every edge
carries at least one supporting study (the edge-level attribution the collaboration adopted).
It checks **no numeric type, no `minimum` and no `maximum` and no string type**, so a document it calls
valid can fail the shipped schema: measured on 2026-10-11, one hand-written network passed
`grownet validate` and failed the schema nine ways, among them a `strength` of `"big"`, a `significance`
of -3.0 against `minimum: 0`, a `q_value` of 7.5 against `maximum: 1` and a `n_with` of 2.5 against
`integer`. A downstream tool that wants the types, the bounds and the per-id rules validates the file against
`schema/interaction_network.schema.json` with a JSON Schema library; this validator is the
dependency-free subset of THOSE, and `validate_document`'s own docstring has always been accurate about
which. Neither is the whole contract: the shipped schema cannot express the referential rules above (an
arc's `source` and `target` must be nodes of the file, its `study_ids` studies of the file), so a file
that names a node it does not declare passes the schema and fails here. The rules a reader is most likely
to act on -- which form `evidence` takes at a given id, and that `collection_time` belongs only to an arc
resting on a supernatant -- are in both, as `if`/`then` pairs in the schema.
"""
from __future__ import annotations

import json
import os

from .model import (
    CAUTIONS,
    EFFECTS,
    EVIDENCE,
    IDENTITIES,
    KNOWN_SCHEMAS,
    OUTCOMES,
    QUALITY_FLAGS,
    SPENT_MEDIUM,
    STATUSES,
    InteractionNetwork,
    holds_one_evidence,
)

# The committed copy of the schema, inside a checkout. It is for the repository's own tools, the gate
# and the tests: an installed copy has no such file (the path would land above site-packages), and
# nothing in `src/` reads it, because `schema_json()` writes the same document from the code. The sdist
# carries it through MANIFEST.in so a packager can run the tests (found missing 2026-10-06).
SCHEMA_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "schema", "interaction_network.schema.json",
)

# What `meta` holds (#117, Craig while approving 0.2.0: "`meta` is still unconstrained in the schema ...
# the release that moves the version is the natural place to declare those sub-properties").
#
# Two kinds of key, said in the descriptions so a reader knows which to depend on:
#   * a **promise**: the format states it and a later version will not change its meaning silently;
#   * **recorded**: written because it is useful to have, and free to change with the thing it describes
#     (the settings of a run, for example, change whenever a setting is added).
#
# It stays permissive on purpose: no `additionalProperties`, so a network written by a later version, the
# fixtures and the daily All network all keep validating. Declaring a key constrains its type, not its
# presence.
META_DESCRIPTION = ("how this network was made. The keys described as part of the format are the ones a "
                    "current derivation always writes, and what they mean does not change; the others "
                    "are recorded because they are useful, and may change with what they describe. "
                    "Neither kind is required here, because one shape validates /v0, /v1 and /v2 and an "
                    "older artifact does not carry every key a current one does. Keys not declared here "
                    "are allowed, so a network from a later version still validates.")
# Craig's agent, on #136: eight keys said "a promise of the format" while `meta` has no `required` list,
# so `meta = {}` validates and the word did work the file does not back. A `required` list is the wrong
# fix, since it would apply to /v0 and /v1 too and an older artifact without `statistics` or `absence`
# would start failing, against what #141 promises about 0.1.x and 0.2.x files. So the wording says what
# is true: a current derivation writes these, and their meaning is fixed (#142 item 15).
_PROMISE = "part of the format, and written by every current derivation: "
_RECORDED = "recorded, not promised: "
META_PROPERTIES = {
    "tool": {"type": "string", "description": _PROMISE + "the tool that derived this network"},
    "tool_version": {"type": "string", "description": _PROMISE + "its version"},
    # Both were added on 2026-10-11 and NOT declared here, so grownet 0.4.0 validated its own output and
    # told a reader `meta has 'project', which this version of the format does not declare: a reader of
    # this version ignores it, so check the spelling or the version`. The keys are part of this version;
    # the note was the schema not knowing it, which is the undeclared-key machinery of #155 item 5 doing
    # its job on a real omission. Found by installing 0.4.0 from PyPI and validating what it derived.
    "project": {"type": "object",
                "description": "where to find the project, its schema and the two documents "
                               "`provisional` cites: a reader of this file alone had no URL for any of "
                               "them"},
    "settings_not_used": {"type": "array", "items": {"type": "string"},
                          "description": "the settings this run does not read (the derivation's, and the "
                                         "no-growth factor when alpha 0 switched the test off and nothing "
                                         "was censored), so a recorded value is not taken for one that was "
                                         "used"},
    # `provenance` takes it from `datetime.now().astimezone()`, so it is the LOCAL date of whoever ran
    # the derivation; `derived_at` beside it carries the time with its offset, which is what says which
    # day that was anywhere else. The description said UTC, which it has never been (#155 item 14).
    "derived_on": {"type": "string", "description": _PROMISE + "the local date it was derived; "
                                                    "derived_at beside it carries the offset"},
    "derived_at": {"type": "string", "description": _PROMISE + "when it was derived, to the second"},
    "source_db": {"type": "string",
                  "description": _PROMISE + "where the growth data came from, and whether live or a "
                                            "fixture"},
    "provisional": {"type": "string",
                    "description": _PROMISE + "present while the derivation method is provisional, "
                                              "saying so in words"},
    "absence": {"type": "object",
                "description": _PROMISE + "the absence threshold this network was written with: k, and "
                                          "how many comparisons fell below it"},
    "statistics": {"type": "object",
                   "description": _PROMISE + "the test behind p_value and q_value, the correction used "
                                             "and how many comparisons it ran over"},
    "query": {"type": "string", "description": _RECORDED + "what was searched: species, all, or a study"},
    "species": {"type": "array", "description": _RECORDED + "the names typed into the search"},
    "studies": {"type": "array", "description": _RECORDED + "the studies the search read; one it could "
                                                 "not read is named in errors instead"},
    # a run that could not read a study wrote it here as a source and recorded the failure nowhere in the
    # file, so `validate` passed it and a reader could not tell a complete run from an incomplete one (#247)
    "errors": {"type": "array", "items": {"type": "string"},
               "description": _RECORDED + "what could not be read from mGrowthDB; empty when nothing failed"},
    "complete": {"type": "boolean",
                 "description": _RECORDED + "false when anything the run asked for could not be read, so "
                                            "the network holds less than the data does"},
    # a single-study derivation records which study it was, and this was emitted and undeclared: the
    # agreement test covered node, edge and study and not `meta`, so nothing compared the two (#155 item 14)
    "study_id": {"type": "string", "description": _RECORDED + "the one study this network was derived "
                                                  "from, where a derivation read a single study"},
    "settings": {"type": "object", "description": _RECORDED + "every setting the run used"},
    # the daily artifact is built from main between releases, under the last release's tool_version
    "build": {"type": "object",
              "description": _RECORDED + "the commit and the workflow run that built this file, where it "
                                         "was built by the repository's daily workflow"},
    # written by `grownet.slices.fp_bh` and undeclared for as long as that module has existed, found by
    # Craig's agent on #274 with a syntax-tree walk; the test that came with #274 read only the
    # `net.meta["x"] = ` form and this key arrives as a `meta=` dict literal
    "slice": {"type": "string",
              "description": _RECORDED + "which slice script wrote this network: fp_bh is the FP/BH study, "
                                         "end to end, from grownet.slices.fp_bh"},
    "selection": {"type": "object",
                  "description": _RECORDED + "what the second box asked for: media, experiments or "
                                             "studies"},
    "no_growth": {"type": "object", "description": _RECORDED + "the no-growth rule's own numbers"},
    "filters": {"type": "object", "description": _RECORDED + "what was filtered out of the output"},
    "hidden": {"type": "object", "description": _RECORDED + "how many arcs were hidden, and why"},
    "merge": {"type": "object", "description": _RECORDED + "what merging parallel arcs did"},
    "genus": {"type": "object", "description": _RECORDED + "what merging to the genus level did"},
    "data": {"type": "object",
             "description": _RECORDED + "the data version: the API, when it was read, and what the "
                                        "database reported about itself"},
    "growth_rates": {"type": "object",
                     "description": _RECORDED + "the growth rates reported beside the network, with the "
                                                "rule they were derived by and the organisms that have "
                                                "none"},
}

def _one_evidence_ids() -> tuple:
    """The ids whose documents hold ONE `evidence` value, for the schema's own conditional."""
    return tuple(x for x in KNOWN_SCHEMAS if holds_one_evidence(x))


SCHEMA_DOC = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "$id": "https://raw.githubusercontent.com/crossfeed-bio/crossfeed/main/schema/interaction_network.schema.json",
    "title": "grownet interaction network",
    "description": ("The neutral, openly citable interaction-network format grownet emits from "
                    "mGrowthDB co-growth data. Interactions are directed and condition-specific, and "
                    "every edge carries the studies it was derived from (edge-level attribution)."),
    "type": "object",
    "required": ["schema", "nodes", "edges", "studies"],
    # Permissive here too, for the same reason it is permissive inside `meta` and inside every record:
    # a network written by a later version still validates. `additionalProperties: False` at this one
    # level made the document root the strictest part of the schema while `node`, `study` and `edge`
    # declared nothing of the kind, so a future top-level key was invalid to the schema and valid to
    # `grownet validate`, and a future record key was the other way round. The standalone viewer
    # deliberately preserves unknown top-level fields on export, so it could write a file this schema
    # rejected (#155 item 5).
    "properties": {
        "schema": {"enum": list(KNOWN_SCHEMAS)},
        "meta": {"type": "object", "description": META_DESCRIPTION, "properties": META_PROPERTIES},
        "nodes": {"type": "array", "items": {"$ref": "#/definitions/node"}},
        "edges": {"type": "array", "items": {"$ref": "#/definitions/edge"}},
        "studies": {"type": "array", "items": {"$ref": "#/definitions/study"}},
    },
    "definitions": {
        "node": {
            "type": "object",
            "required": ["id"],
            "properties": {
                "id": {"type": "string"},
                "name": {"type": "string"},
                "taxonomy": {"type": "string"},
                "model_ref": {"type": "string"},
                "taxon_id": {"type": "string"},
                "species": {"type": "string"},
                "identity": {"enum": [*IDENTITIES, ""]},
                # why taxon_id is not this node's identity; empty where it is (v4, #217)
                "taxon_id_refused": {"type": "string"},
                # v5: the strain node ids a genus node stands for
                "merged_nodes": {"type": "array", "items": {"type": "string"}},
            },
        },
        "edge": {
            "type": "object",
            "required": ["source", "target", "effect", "study_ids"],
            "properties": {
                "source": {"type": "string"},
                "target": {"type": "string"},
                "effect": {"enum": list(EFFECTS)},
                "strength": {"type": ["number", "null"]},
                "significance": {"type": ["number", "null"], "minimum": 0},
                "q_value": {"type": ["number", "null"], "minimum": 0, "maximum": 1},
                "condition": {"type": "string"},
                "method": {"type": "string"},
                "study_ids": {"type": "array", "items": {"type": "string"}, "minItems": 1},
                "p_value": {"type": ["number", "null"]},
                "weight": {"type": ["number", "null"], "minimum": 0},
                "effect_over_sd": {"type": ["number", "null"], "minimum": 0},
                "status": {"enum": [*STATUSES, None]},
                "sd": {"type": ["number", "null"]},
                "se": {"type": ["number", "null"]},
                "n_with": {"type": ["integer", "null"]},
                "n_without": {"type": ["integer", "null"]},
                "outcome": {"enum": [*OUTCOMES, None]},
                "metric": {"type": "string"},
                "quality": {"type": "array", "items": {"enum": list(QUALITY_FLAGS)}},
                "notes": {"type": "array", "items": {"type": "string"}},
                # From v7 a list of every kind the arc rests on, where it was one value; null, as
                # before, for an arc that records none (#367). ONE document schema covers every id in
                # `schema.enum`, and a /v0 to /v6 file holds the single value, so this has to accept both
                # forms or the published schema refuses every older file the project itself writes: on
                # 2026-12-21 it refused all four of them, 236 to 358 arcs each, while `validate_document`
                # called them valid. Which form belongs to which id is the `allOf` at the end of this
                # document: draft-07 `if`/`then` on the document's own `schema`, which a review of
                # 2026-12-21 showed does express the rule, so the published contract keeps it too and
                # not `validate_document` alone.
                "evidence": {"anyOf": [{"type": "null"},
                                       {"enum": list(EVIDENCE)},
                                       {"type": "array", "items": {"enum": list(EVIDENCE)}}]},
                "community": {"type": "array", "items": {"type": "string"}},
                "cautions": {"type": "array", "items": {"enum": list(CAUTIONS)}},
                "experiments": {"type": "array", "items": {"type": "string"}},
                "cultivation_mode": {"type": "string"},
                "medium": {"type": "string"},
                "partner_abundance": {"type": ["number", "null"]},
                "partner_abundance_unit": {"type": "string"},
                "partner_abundance_n": {"type": ["integer", "null"]},
                "metric_with": {"type": ["number", "null"]},
                "metric_without": {"type": ["number", "null"]},
                "target_capacity": {"type": ["number", "null"]},
                "target_capacity_unit": {"type": "string"},
                "target_capacity_n": {"type": ["integer", "null"]},
                "strength_bound": {"type": ["number", "null"]},
                "bound_rule": {"type": "string"},
                "coefficient": {"type": ["number", "null"]},
                "coefficient_unit": {"type": "string"},
                "fit_r2": {"type": ["number", "null"]},
                "fit_null_r2": {"type": ["number", "null"]},
                "fit_window_share": {"type": ["number", "null"]},
                "rate_mismatch_to_zero": {"type": ["number", "null"]},
                # merging parallel arcs and merging to the genus: emitted since 0.2.0 and declared only
                # now, which is the drift `tests/test_schema.py` closes the loop on (#142 item 10)
                "merged_arcs": {"type": ["integer", "null"]},
                "strength_range": {"type": "array", "items": {"type": "number"}},
                "supporting_pairs": {"type": ["integer", "null"]},
                "merged_pairs": {"type": "array", "items": {"type": "string"}},
                "fit_condition": {"type": ["number", "null"]},
                # the coefficient's uncertainty, as two disjoint designs: the co-culture replicates, and
                # the monoculture stage resampled over its own replicates (#142 item 2)
                "coefficient_sd": {"type": ["number", "null"]},
                "coefficient_n": {"type": ["integer", "null"]},
                "coefficient_sd_from_rate_stage": {"type": ["number", "null"]},
                "se_replicates": {"type": ["number", "null"]},
                "se_rate_stage": {"type": ["number", "null"]},
                # and the third component, where the study matched this organism to more than one
                # monoculture set: the spread of the rates those sets fitted, and what it contributes
                # to `se` (#155 item 1)
                "se_rate_selection": {"type": ["number", "null"]},
                "rate_selection_spread": {"type": ["number", "null"]},
                # v4: the unit of metric_with and metric_without (#214), the interval the metric was
                # computed over (#213), and a drop-out arc against the other removals of its target (#209)
                "metric_unit": {"type": "string"},
                "window": {"type": ["number", "null"]},
                "window_unit": {"type": "string"},
                "vs_other_removals": {"type": ["number", "null"]},
                # v5: the technique the target was measured by (#305)
                "technique": {"type": "string"},
                # v6: when the supernatant of a spent-medium arc was collected (#359), as the study words
                # it or "unrecorded"; null on any other arc, which rests on no supernatant
                "collection_time": {"type": ["string", "null"]},
                "rate_stage_method": {"type": "string"},
                "rate_stage_n": {"type": ["integer", "null"]},
            },
        },
        "study": {
            "type": "object",
            "required": ["id"],
            "properties": {
                "id": {"type": "string"},
                "citation": {"type": "string"},
                "license": {"type": "string"},
                "url": {"type": "string"},
            },
        },
    },
    # Which form of `evidence` belongs to which id, in the draft this file declares. `definitions.edge`
    # accepts both, because one document schema covers every id in `schema.enum`; this says which one a
    # document of a given id may hold, so a downstream tool that iterates `edge["evidence"]` and would
    # read a bare string as its characters is told the file is wrong rather than valid. Without it the
    # published schema was strictly weaker than `validate_document`, while the module docstring called it
    # the full contract (found in review, 2026-12-21).
    "allOf": [
        {"if": {"required": ["schema"], "properties": {"schema": {"enum": list(_one_evidence_ids())}}},
         "then": {"properties": {"edges": {"items": {"properties": {
             "evidence": {"anyOf": [{"type": "null"}, {"enum": list(EVIDENCE)}]}}}}}},
         "else": {"properties": {"edges": {"items": {"properties": {
             "evidence": {"anyOf": [{"type": "null"},
                                    {"type": "array", "items": {"enum": list(EVIDENCE)}}]}}}}}}},
        # `collection_time` says when a supernatant was collected, so an arc resting on no supernatant
        # must not carry one: `Edge.validate` has refused that since /v6 and the published schema said
        # nothing, so a downstream tool following the docstring accepted 120 arcs of today's file that
        # grownet itself calls invalid (found in review, 2026-12-22). Both forms of the field, since one
        # document schema covers every id.
        {"properties": {"edges": {"items": {
            "if": {"required": ["collection_time"], "properties": {"collection_time": {"type": "string"}}},
            "then": {"required": ["evidence"],
                     "properties": {"evidence": {"anyOf": [
                         {"const": SPENT_MEDIUM},
                         {"type": "array", "contains": {"const": SPENT_MEDIUM}}]}}}}}}},
    ],
}


def schema_json(indent: int = 2) -> str:
    """The canonical schema as a JSON string (the exact content of the shipped schema file)."""
    return json.dumps(SCHEMA_DOC, indent=indent, ensure_ascii=False) + "\n"


def _objs(x):
    return x if isinstance(x, list) and all(isinstance(i, dict) for i in x) else None


_META_TYPES = {"string": str, "array": list, "object": dict, "boolean": bool}
# Every type a meta key is declared with must be one `_meta_problems` can check: one it cannot made
# `grownet validate` raise KeyError on a good file, and the meta key walk of #274 proves a key is DECLARED,
# not that its declared type is honored (Craig's agent, on #276). Failing at import puts it on the
# developer's machine rather than in a reader's validate.
assert {d["type"] for d in META_PROPERTIES.values()} <= set(_META_TYPES), (
    "a meta key is declared with a type _META_TYPES does not check: "
    f"{sorted({d['type'] for d in META_PROPERTIES.values()} - set(_META_TYPES))}")


def _meta_problems(meta: dict, notes: list = None) -> list:
    """Where a declared key of `meta` holds the wrong kind of value. A key this schema does not declare is
    left alone, which is what keeps a network from a later version valid here (#117).

    An undeclared key goes to `notes`, as `_unknown_keys` does for a record: the two sat in the same
    function treating the same situation differently, one silent and one calling the file invalid, and
    both are now a note (#155 item 14 and item 5).
    """
    problems = []
    for key, value in sorted(meta.items()):
        declared = META_PROPERTIES.get(key)
        if declared is None:
            if notes is not None:
                notes.append(f"meta has {key!r}, which this version of the format does not declare: a "
                             "reader of this version ignores it, so check the spelling or the version")
            continue
        if value is None:
            continue
        kind = _META_TYPES[declared["type"]]
        # bool is an int in Python and none of the other kinds, so it is refused everywhere but where a
        # boolean is declared
        if not isinstance(value, kind) or (isinstance(value, bool) and kind is not bool):
            problems.append(f"meta.{key} must be {declared['type']}, not {type(value).__name__}")
    # a valid file can still be an incomplete run, and the file is the only thing a later reader has (#247)
    if meta.get("complete") is False and notes is not None:
        errors = meta.get("errors") if isinstance(meta.get("errors"), list) else []
        notes.append(f"this network records {len(errors)} error(s) and is INCOMPLETE: it holds what could be "
                     "read from mGrowthDB, not all the run asked for (meta.errors names them)")
    return problems


def declared_keys(kind: str) -> set:
    """The keys the shipped JSON Schema declares for "node", "edge" or "study"."""
    return set(SCHEMA_DOC.get("definitions", {}).get(kind, {}).get("properties") or {})


def _unknown_keys(lists: dict) -> list:
    """Every key in the document that no record kind declares, named with where it is.

    The model drops such a key when it reads the file, so nothing else reports it. A newer document read
    by an older grownet will have keys this copy does not know, which is the point of dropping them, so
    the message says the version rather than calling the file invalid.
    """
    out = []
    for key, kind in (("nodes", "node"), ("edges", "edge"), ("studies", "study")):
        declared = declared_keys(kind)
        if not declared:
            continue
        for i, item in enumerate(lists.get(key, [])):
            for name in sorted(set(item) - declared):
                out.append(f"{key}[{i}] has {name!r}, which this version of the format does not declare: "
                           "a reader of this version drops it, so check the spelling or the version")
    return out


# The format ids where `significance` is -log10 of the q-value. In /v0 it held the corrected p-value
# itself, which is exactly the change of meaning that moved the id (AGENTS.md), so the cross-check below
# must not be applied to a /v0 document.
_MINUS_LOG10_SCHEMAS = tuple(x for x in KNOWN_SCHEMAS if not x.endswith("/v0"))
# The ids whose `evidence` holds one value rather than the list v7 made it (#367). Written as a property
# of the id, like the line above: as `tuple(x for x in KNOWN_SCHEMAS if x != SCHEMA)` it meant "every id
# but the current one", so the next move of the format would have put /v7 in this set and reported every
# /v7 document, the published one included, as invalid (found in review).
_ONE_EVIDENCE_SCHEMAS = _one_evidence_ids()


def validate_document(doc, notes: list = None) -> list:
    """Return every problem with `doc` as a grownet interaction-network document (empty list = valid).

    Dependency-free. Checks the top-level shape, per-item required fields and the effect enum, the
    non-empty study_ids on every edge, and (when the shape is sound) referential integrity via the model.

    A key no record kind declares is **not** a problem. It goes to `notes` when one is passed, because the
    reader drops it and this document is from a version this copy does not know: calling it invalid
    contradicted the schema's own promise that a network from a later version still validates, and it
    skipped the referential-integrity pass below, which runs only when there are no problems. So one
    unrecognized field turned off every remaining check (#155 item 5).
    """
    if not isinstance(doc, dict):
        return ["document is not a JSON object"]

    problems = []
    if doc.get("schema") not in KNOWN_SCHEMAS:
        problems.append(f"schema is {doc.get('schema')!r}, expected one of {list(KNOWN_SCHEMAS)}")
    if "meta" in doc and not isinstance(doc["meta"], dict):
        problems.append("meta must be an object")
    elif "meta" in doc:
        problems += _meta_problems(doc["meta"], notes)

    lists = {}
    for key in ("nodes", "edges", "studies"):
        lst = _objs(doc.get(key, []))
        if lst is None:
            problems.append(f"{key} must be a list of objects")
        else:
            lists[key] = lst

    # a key no record kind declares: the reader drops it rather than raising, which is what keeps an
    # older copy of grownet working on a newer file, so `validate` is the only place a misspelling is
    # caught at all and it has to name it (#142 item 10). Named, not refused (#155 item 5).
    if notes is not None:
        notes += _unknown_keys(lists)

    for i, n in enumerate(lists.get("nodes", [])):
        if not n.get("id"):
            problems.append(f"nodes[{i}] missing id")
        if n.get("identity", "") not in (*IDENTITIES, ""):
            problems.append(f"nodes[{i}] identity {n.get('identity')!r} not in {IDENTITIES}")
    for i, s in enumerate(lists.get("studies", [])):
        if not s.get("id"):
            problems.append(f"studies[{i}] missing id")
    for i, e in enumerate(lists.get("edges", [])):
        if not e.get("source") or not e.get("target"):
            problems.append(f"edges[{i}] missing source or target")
        if e.get("effect") not in EFFECTS:
            problems.append(f"edges[{i}] effect {e.get('effect')!r} not in {EFFECTS}")
        if e.get("status") is not None and e.get("status") not in STATUSES:
            problems.append(f"edges[{i}] status {e.get('status')!r} not in {STATUSES}")
        if isinstance(e.get("weight"), (int, float)) and e["weight"] < 0:
            problems.append(f"edges[{i}] weight must not be negative")
        # An arc from an organism to ITSELF is legitimate: `--merge-genera` produces within-genus arcs by
        # design (Karoline, on `derive.merge_genus`: "interactions within one genus stay, as an arc from
        # the genus to itself"). But the plain adjacency matrix writes the DIAGONAL at that position, so
        # such an arc takes no cell of its own, and a hand-built records file with one careless
        # copy-paste gave a document whose JSON held 2 arcs, whose matrix held 1, and which `validate`
        # called fine with nothing saying an arc had been dropped (#222 item 2). A note, not a problem,
        # because the merged case is real.
        if notes is not None and e.get("source") and e.get("source") == e.get("target"):
            notes.append(f"edges[{i}] runs from {e['source']!r} to itself: legitimate for a merged genus, "
                         "and it takes no cell of its own in the adjacency matrix, where that position "
                         "holds the diagonal")
        # `significance` and `q_value` are two views of one number from /v1 on, where significance became
        # -log10(q). A records file written to the /v0 convention, where it held the q-value itself,
        # validated cleanly and the report printed both side by side without comment: significance 0.02
        # read as -log10(q) means q about 0.95, against a q_value orders of magnitude away (#222 item 3).
        # Checked only for the ids where the relation holds, and only as a note, since a reader may have
        # rounded.
        if notes is not None and doc.get("schema") in _MINUS_LOG10_SCHEMAS:
            sig, q = e.get("significance"), e.get("q_value")
            if isinstance(sig, (int, float)) and isinstance(q, (int, float)) and 0 < q <= 1:
                import math
                want = min(15.0, -math.log10(q))
                if abs(sig - want) > max(0.05, 0.02 * want):
                    notes.append(f"edges[{i}] significance {sig:.4g} is not -log10(q_value) "
                                 f"({want:.4g}) as {doc.get('schema')} declares: a file written to the "
                                 "/v0 convention, where significance held the q-value itself, reads as a "
                                 "much weaker result than its own q_value states")
        quality = e.get("quality", [])
        if not isinstance(quality, (list, tuple)) or any(q not in QUALITY_FLAGS for q in quality):
            problems.append(f"edges[{i}] quality must be a list of {QUALITY_FLAGS}")
        cautions = e.get("cautions", [])
        if not isinstance(cautions, (list, tuple)) or any(c not in CAUTIONS for c in cautions):
            problems.append(f"edges[{i}] cautions must be a list of {CAUTIONS}")
        experiments = e.get("experiments", [])
        if not isinstance(experiments, (list, tuple)) or not all(isinstance(x, str) for x in experiments):
            problems.append(f"edges[{i}] experiments must be a list of experiment ids")
        # The published schema says string or null and this loop said nothing, so a number or a list here
        # passed one validator and failed the other -- in the one field whose referential rule this module
        # now claims both validators hold (found in review, 2026-12-22)
        if e.get("collection_time") is not None and not isinstance(e["collection_time"], str):
            problems.append(f"edges[{i}] collection_time must be the study's words as a string, or null")
        if e.get("outcome") is not None and e.get("outcome") not in OUTCOMES:
            problems.append(f"edges[{i}] outcome {e.get('outcome')!r} not in {OUTCOMES}")
        # From v7 the field is a list; a document of an older id holds one value and is read as the list
        # of that one (`model.as_evidence`), so each id is checked against the type its own readers wrote
        # and a file cannot carry the other form unnoticed (#367).
        evidence = e.get("evidence")
        if doc.get("schema") in _ONE_EVIDENCE_SCHEMAS:
            if evidence is not None and (not isinstance(evidence, str) or evidence not in EVIDENCE):
                # a list here is not a candidate for the enum, and saying "not in" of one reads as a
                # misspelling rather than as the wrong form for this id (found in review)
                problems.append(f"edges[{i}] evidence {evidence!r} must be one of {EVIDENCE}, or null, "
                                f"which is what {doc.get('schema')} declares"
                                if not isinstance(evidence, str) else
                                f"edges[{i}] evidence {evidence!r} not in {EVIDENCE}")
        elif evidence is not None and (isinstance(evidence, str) or not isinstance(evidence, (list, tuple))
                                       or any(v not in EVIDENCE for v in evidence)):
            problems.append(f"edges[{i}] evidence {evidence!r} must be a list of {EVIDENCE}, which is "
                            f"what {doc.get('schema')} declares")
        community = e.get("community", [])
        if not isinstance(community, (list, tuple)) or not all(isinstance(m, str) for m in community):
            problems.append(f"edges[{i}] community must be a list of node ids")
        if not e.get("study_ids"):
            problems.append(f"edges[{i}] has no study_ids (edge-level attribution requires at least one)")

    if not problems:
        try:
            problems += InteractionNetwork.from_dict(doc).validate()
        except (TypeError, KeyError, ValueError) as ex:
            problems.append(f"could not load document into the model: {ex}")
    return problems


def validate_file(path: str) -> list:
    """Validate a network JSON file on disk. Returns the problem list (empty = valid)."""
    with open(path, encoding="utf-8") as f:
        return validate_document(json.load(f))
