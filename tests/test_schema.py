"""The neutral-format contract: the shipped schema matches the code, and validation catches breakage."""
import json
from pathlib import Path

import pytest

from grownet.mgrowthdb import records_to_network
from grownet.model import EVIDENCE, KNOWN_SCHEMAS, SCHEMA
from grownet.schema import (
    _ONE_EVIDENCE_SCHEMAS,
    SCHEMA_DOC,
    SCHEMA_FILE,
    schema_json,
    validate_document,
)

ROOT = Path(__file__).resolve().parents[1]


def _good_doc():
    recs = [{
        "source": "a", "target": "b", "source_name": "A", "target_name": "B",
        "effect": "facilitation", "strength": 1.0, "significance": 0.01, "study_id": "S1",
    }]
    return records_to_network(recs).to_dict()


def test_shipped_schema_matches_code():
    # the file downstream tools validate against must equal the canonical schema in the code
    with open(SCHEMA_FILE, encoding="utf-8") as f:
        assert json.load(f) == SCHEMA_DOC


def test_schema_json_parses():
    assert json.loads(schema_json()) == SCHEMA_DOC


def test_valid_document_passes():
    assert validate_document(_good_doc()) == []


def test_missing_study_ids_rejected():
    doc = _good_doc()
    doc["edges"][0]["study_ids"] = []
    assert any("study_ids" in p for p in validate_document(doc))


def test_bad_effect_rejected():
    doc = _good_doc()
    doc["edges"][0]["effect"] = "magic"
    assert any("effect" in p for p in validate_document(doc))


def test_wrong_schema_rejected():
    doc = _good_doc()
    doc["schema"] = "something/v9"
    assert any("schema" in p for p in validate_document(doc))


def test_dangling_edge_endpoint_rejected():
    doc = _good_doc()
    doc["edges"][0]["target"] = "ghost"
    assert any("node" in p for p in validate_document(doc))


def test_non_object_rejected():
    assert validate_document([1, 2, 3]) == ["document is not a JSON object"]


# ---- edge evidence and community (#11) ----------------------------------------------------------------

def _dropout_doc():
    recs = [{"source": "a", "target": "b", "effect": "facilitation", "strength": 1.0, "study_id": "S1",
             "evidence": "dropout", "community": ["a", "b", "c"]}]
    return records_to_network(recs).to_dict()


def test_dropout_edge_round_trips_and_validates():
    from grownet.model import InteractionNetwork
    doc = _dropout_doc()
    assert doc["edges"][0]["evidence"] == ("dropout",)   # a JSON array once written out
    assert list(doc["edges"][0]["community"]) == ["a", "b", "c"]
    assert validate_document(doc) == []
    edge = InteractionNetwork.from_dict(json.loads(json.dumps(doc))).edges[0]
    assert edge.evidence == ("dropout",) and edge.community == ("a", "b", "c")


def test_unknown_evidence_rejected():
    from grownet.model import Edge
    doc = _dropout_doc()
    doc["edges"][0]["evidence"] = "direct"
    assert any("evidence" in p for p in validate_document(doc))
    assert any("evidence" in p for p in Edge("a", "b", "facilitation", study_ids=("S1",), evidence="direct").validate())


def test_community_must_be_a_list_of_ids():
    doc = _dropout_doc()
    doc["edges"][0]["community"] = "a b c"
    assert any("community" in p for p in validate_document(doc))


def test_document_without_the_new_fields_still_valid():
    from grownet.model import InteractionNetwork
    doc = _good_doc()
    for edge in doc["edges"]:
        del edge["evidence"], edge["community"]
    assert validate_document(doc) == []
    edge = InteractionNetwork.from_dict(doc).edges[0]
    assert edge.evidence == () and edge.community == ()


# ---- cautions and experiments of origin (#47) -----------------------------------------------------

def test_cautions_and_experiments_round_trip_and_validate():
    from grownet.model import InteractionNetwork
    recs = [{"source": "a", "target": "b", "effect": "facilitation", "strength": 1.0, "study_id": "S1",
             "cautions": ["two_replicates"], "experiments": ["E1", "E2"]}]
    doc = records_to_network(recs).to_dict()
    assert validate_document(doc) == []
    edge = InteractionNetwork.from_dict(doc).edges[0]
    assert edge.cautions == ("two_replicates",) and edge.experiments == ("E1", "E2")


def test_an_unknown_caution_or_a_non_string_experiment_is_rejected():
    doc = _dropout_doc()
    doc["edges"][0]["cautions"] = ["few_replicates"]
    assert any("cautions" in p for p in validate_document(doc))
    doc = _dropout_doc()
    doc["edges"][0]["experiments"] = [7]
    assert any("experiments" in p for p in validate_document(doc))


def test_node_identity_fields_validate_and_a_wrong_identity_is_rejected():
    recs = [{"source": "ncbi:1", "target": "b", "source_taxon_id": "1", "source_species": "x y",
             "source_identity": "ncbi", "target_identity": "name", "effect": "facilitation", "study_id": "S1"}]
    doc = records_to_network(recs).to_dict()
    assert validate_document(doc) == []
    doc["nodes"][0]["identity"] = "guessed"
    assert any("identity" in p for p in validate_document(doc))


def test_a_document_from_the_previous_version_is_still_valid_and_named():
    """Karoline, 2026-10-04, taking the recommendation: the id moves to v1 because `significance` changed
    meaning. A file written by 0.1.x stays valid, since nothing about its own content changed; what it
    must not do is pass for a v1 file, which is what the id now tells a reader. It moved again to v2 with
    the optional arc fields of #118, so that an installed 0.2.0 reads the daily network as a format it
    does not know and derives live rather than failing on a field it cannot build (#121), and to v3 before
    0.3.0 shipped with the two optional fields of #155 item 1. A field addition moves the id whether or
    not the id it moves from was released; v2 never was. v4 came with 0.5.0, v5 adds the arc's
    technique (#305), v6 the collection time of a spent-medium arc's supernatant (#359), and v7
    makes `evidence` a list, so a merged arc keeps every kind it rests on (#367)."""
    from grownet.model import KNOWN_SCHEMAS, PREVIOUS_SCHEMAS, SCHEMA
    from grownet.schema import validate_document
    assert SCHEMA == "grownet.interaction_network/v7"
    assert PREVIOUS_SCHEMAS == ("grownet.interaction_network/v6", "grownet.interaction_network/v5",
                                "grownet.interaction_network/v4",
                                "grownet.interaction_network/v3", "grownet.interaction_network/v2",
                                "grownet.interaction_network/v1", "grownet.interaction_network/v0")
    assert KNOWN_SCHEMAS == (SCHEMA, *PREVIOUS_SCHEMAS)

    doc = {"schema": SCHEMA, "nodes": [], "edges": [], "studies": []}
    assert validate_document(doc) == []
    for older in PREVIOUS_SCHEMAS:
        assert validate_document({**doc, "schema": older}) == []
    problems = validate_document({**doc, "schema": "grownet.interaction_network/v9"})
    assert problems and "expected one of" in problems[0]

    # and a document from a later version is read as far as it goes rather than raising on a field this
    # reader does not know, which is how a 0.3.0 network reached an installed 0.2.0
    from grownet.model import InteractionNetwork
    net = InteractionNetwork.from_dict({
        "schema": SCHEMA, "nodes": [{"id": "a", "name": "A"}, {"id": "b", "name": "B"}],
        "edges": [{"source": "a", "target": "b", "effect": "facilitation", "study_ids": ["S1"],
                   "something_a_later_version_added": 1.0}], "studies": []})
    assert len(net.edges) == 1 and net.edges[0].effect == "facilitation"


def test_the_daily_all_network_is_used_only_when_it_speaks_this_version():
    """A published file from 0.1.x holds the old meaning of `significance`, so a 0.2.0 page derives live
    rather than showing those numbers as if they were the new ones."""
    import datetime

    from grownet import published
    from grownet.model import PREVIOUS_SCHEMAS, SCHEMA
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    payload = {"format": published.FORMAT,
               "network": {"schema": SCHEMA, "meta": {"derived_at": now}}}
    assert published.fresh(payload)
    old = {"format": published.FORMAT,
           "network": {"schema": PREVIOUS_SCHEMAS[0], "meta": {"derived_at": now}}}
    assert not published.fresh(old)


def test_every_field_the_model_carries_is_declared_in_the_shipped_schema():
    """#142 item 10: `coefficient_sd`, `coefficient_n` and `coefficient_sd_from_rate_stage` were emitted
    and not declared, and nothing asserted that the two agree, so the schema and the model drifted in
    both directions. This closes the loop for all three record kinds."""
    from dataclasses import fields

    from grownet.model import Edge, Node, Study
    from grownet.schema import declared_keys
    for kind, cls in (("edge", Edge), ("node", Node), ("study", Study)):
        carried = {f.name for f in fields(cls)}
        declared = declared_keys(kind)
        assert carried - declared == set(), f"{kind}: emitted and not declared: {sorted(carried - declared)}"
        assert declared - carried == set(), f"{kind}: declared and not emitted: {sorted(declared - carried)}"


def test_validate_names_a_misspelled_key_without_calling_the_file_invalid():
    """`from_dict` drops a key it does not know, which is what keeps an older grownet working on a newer
    file, so `grownet validate` is the only place a misspelling is caught at all (#142 item 10).

    It is a **note**, not a problem (#155 item 5). Calling it a problem contradicted the schema's own
    sentence that a network from a later version still validates, and it skipped the referential-integrity
    pass, which runs only when there are no problems: one unrecognized field turned off every other check,
    including the one that catches an edge citing a study the document does not hold.
    """
    from grownet.model import SCHEMA
    from grownet.schema import validate_document
    doc = {"schema": SCHEMA, "nodes": [{"id": "a"}, {"id": "b"}],
           "studies": [{"id": "S1", "citation": "c"}],
           "edges": [{"source": "a", "target": "b", "effect": "facilitation", "study_ids": ["S1"],
                      "coefficent": 1.0}]}                       # one letter missing
    notes = []
    assert validate_document(doc, notes) == []                    # valid: the reader drops the key
    assert any("'coefficent'" in n and "does not declare" in n for n in notes), notes
    # and the correctly spelled one is not reported at all
    doc["edges"][0] = {**doc["edges"][0], "coefficient": 1.0}
    del doc["edges"][0]["coefficent"]
    notes = []
    assert validate_document(doc, notes) == [] and notes == []
    # the integrity pass still runs beside an undeclared key, which is what the old behavior skipped
    broken = {**doc, "edges": [{**doc["edges"][0], "from_the_future": 1, "study_ids": ["S404"]}]}
    notes = []
    problems = validate_document(broken, notes)
    assert any("S404" in p for p in problems), problems
    assert any("'from_the_future'" in n for n in notes), notes


def test_validate_names_the_version_without_misstating_what_it_means():
    """The note about `significance` belongs to /v0 alone: that is where it is the corrected p-value. It
    moved to -log10 of it in /v1, which is why the id moved then, and /v2 changed no field's meaning. The
    test was `read != SCHEMA`, so the /v2 bump extended the note to /v1 files and told their readers the
    opposite of the truth, in the one command that exists to say how to read a file (found 2026-10-07)."""
    import json
    import os
    import subprocess
    import sys
    import tempfile
    from pathlib import Path

    from grownet.model import SCHEMA
    doc = {"nodes": [{"id": "a"}, {"id": "b"}], "studies": [{"id": "S1", "citation": "c"}],
           "edges": [{"source": "a", "target": "b", "effect": "facilitation", "study_ids": ["S1"],
                      "significance": 1.699, "q_value": 0.02}]}
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as tmp:
        said = {}
        for schema in (SCHEMA, "grownet.interaction_network/v1", "grownet.interaction_network/v0"):
            path = Path(tmp) / "net.json"
            path.write_text(json.dumps({**doc, "schema": schema}), encoding="utf-8")
            # the subprocess does not inherit pytest's `pythonpath` setting, which is in-process only,
            # so it finds `grownet` only where the package happens to be installed. The suite also runs
            # from an unpacked sdist, where it is not (the package job installs pytest and nothing else),
            # and this test was the only one that shells out to the tool: it failed there with "No module
            # named grownet" while every other job was green. Carrying the path makes the subprocess use
            # the same source the test imported (found 2026-10-07).
            env = {**os.environ,
                   "PYTHONPATH": os.pathsep.join([str(root / "src"), str(root),
                                                  os.environ.get("PYTHONPATH", "")]).rstrip(os.pathsep)}
            got = subprocess.run([sys.executable, "-m", "grownet", "validate", str(path)],
                                 capture_output=True, text=True, cwd=root, check=True, env=env)
            said[schema] = got.stdout
    # only a /v0 file is told that its `significance` is the corrected p-value
    assert "corrected p-value" in said["grownet.interaction_network/v0"]
    assert "corrected p-value" not in said["grownet.interaction_network/v1"]
    assert "corrected p-value" not in said[SCHEMA]
    # and a /v1 file is still told which version it is, since that is the point of the id
    assert "grownet.interaction_network/v1" in said["grownet.interaction_network/v1"]
    # The field whose meaning the id carries from /v7 on is `evidence`, one kind up to /v6 and the list
    # of every kind from /v7. The note said `significance` means what it means in the current id, which
    # is true of every id after /v0 and silent about the one field that differs: a reader of a /v6 file
    # was told the only thing worth knowing concerns `significance` and then read `evidence` expecting a
    # list (found in review, 2026-12-21). /v0 keeps its own note, which is the older and sharper one.
    assert "`evidence`" in said["grownet.interaction_network/v1"]
    assert "`evidence`" not in said[SCHEMA]
    # /v0 declares `evidence` too and holds one kind, so BOTH clauses belong to it: a `not older` guard
    # suppressed the second on the one id that already had a note, which is the reader this note exists
    # for (found in review, 2026-12-22)
    v0 = said["grownet.interaction_network/v0"]
    assert "corrected p-value" in v0 and "`evidence`" in v0, v0
    assert v0.count("schema grownet.interaction_network/v0") == 1, v0
    assert "significance" not in said["grownet.interaction_network/v1"]


def test_the_schema_and_validate_are_strict_in_the_same_direction():
    """#155 item 5. The document root carried `additionalProperties: False` while `node`, `study` and
    `edge` declared nothing of the kind, so a future **top-level** key was invalid to the schema and
    valid to `grownet validate`, and a future **record** key was the other way round: the two halves of
    one contract disagreed about the same documents, in opposite directions.

    Both are now permissive, which is what the schema's own sentence promises ("Keys not declared here
    are allowed, so a network from a later version still validates") and what the reader does. The
    standalone viewer preserves unknown top-level fields on export, so the strict root meant it could
    write a file this schema rejected.
    """
    from grownet.model import SCHEMA
    from grownet.schema import SCHEMA_DOC, validate_document
    doc = SCHEMA_DOC
    assert "additionalProperties" not in doc, doc.get("additionalProperties")
    for kind in ("node", "study", "edge"):
        assert "additionalProperties" not in doc["definitions"][kind], kind

    base = {"schema": SCHEMA, "nodes": [{"id": "a"}, {"id": "b"}],
            "studies": [{"id": "S1", "citation": "c"}],
            "edges": [{"source": "a", "target": "b", "effect": "facilitation", "study_ids": ["S1"]}]}
    # and `validate` accepts a key at either level, naming the record one
    for where, newer in (("top level", {**base, "from_the_future": 1}),
                         ("a record", {**base, "edges": [{**base["edges"][0], "from_the_future": 1}]})):
        notes = []
        assert validate_document(newer, notes) == [], where
    assert notes and "from_the_future" in notes[0]


def test_a_new_record_field_cannot_ship_under_an_unchanged_format_id():
    """Craig's agent on #154, after #121 added optional arc fields under an unchanged format id and the
    daily artifact reached installed readers that could not build them: "commit a manifest of the
    format's declared fields, and have `checks/gate.py` fail when the live `Edge`, `Node` or `Study`
    fields differ from the manifest while `SCHEMA` is unchanged ... it would have stopped #121 at the
    gate rather than four days downstream."

    The register entry asked for a convention. A convention is what #121 missed, so this is a check.
    """
    import json
    import sys
    from dataclasses import fields
    from pathlib import Path

    from grownet.model import SCHEMA, Edge, Node, Study

    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "checks"))
    from gate import check_format_fields  # noqa: E402

    # the committed manifest describes the code as it stands
    assert check_format_fields([]) == []
    manifest = json.loads((root / "schema" / "format_fields.json").read_text(encoding="utf-8"))
    assert manifest["current"] == SCHEMA
    # EVERY id the package still reads has an entry, not just the current one. This file calls itself the
    # record of what each released format carried, and the gate only reads the entry for the current
    # SCHEMA, so nothing held the others in place: the two ids releases actually shipped were missing
    # while `/v2`, which no release carried, was present (#249). Deleting the `/v0` and `/v1` entries
    # again left both the suite and the gate green (found reviewing round 10).
    from grownet.model import KNOWN_SCHEMAS
    assert set(manifest["formats"]) == set(KNOWN_SCHEMAS), (
        "format_fields.json must hold one entry per id the reader accepts: "
        f"missing {sorted(set(KNOWN_SCHEMAS) - set(manifest['formats']))}, "
        f"extra {sorted(set(manifest['formats']) - set(KNOWN_SCHEMAS))}")
    for kind, cls in (("edge", Edge), ("node", Node), ("study", Study)):
        assert sorted(manifest["formats"][SCHEMA][kind]) == sorted(f.name for f in fields(cls)), kind

    # and the check is what refuses the three ways this can go wrong, read off the manifest rather than
    # by editing the live dataclasses, which the gate reads from the running package
    # The committed file is put back byte for byte. Read and written back as text, it came back with
    # Windows line endings on Windows, which translates "\n" on the way out, so every run of the suite
    # there left a 419-line diff in the one file whose changes move the format id (Craig's agent, #330).
    path = root / "schema" / "format_fields.json"
    committed = path.read_bytes()

    def verdict(current, formats):
        try:
            path.write_text(json.dumps({"current": current, "formats": formats}), encoding="utf-8")
            return check_format_fields([])
        finally:
            path.write_bytes(committed)

    live = {k: sorted(f.name for f in fields(c))
            for k, c in (("edge", Edge), ("node", Node), ("study", Study))}

    # a field added to the code and not to the format: what #121 did
    short = {**live, "edge": [f for f in live["edge"] if f != "rate_mismatch_to_zero"]}
    problems = verdict(SCHEMA, {SCHEMA: short})
    assert any("rate_mismatch_to_zero" in p and "move SCHEMA to a new id" in p for p in problems), problems

    # a field the format records and the code dropped: breaking, and named as such
    extra = {**live, "node": [*live["node"], "a_field_that_was_removed"]}
    problems = verdict(SCHEMA, {SCHEMA: extra})
    assert any("a_field_that_was_removed" in p and "has shipped is a breaking change" in p
               for p in problems), problems

    # the id moved and the manifest was not told
    problems = verdict("grownet.interaction_network/v9", {"grownet.interaction_network/v9": live})
    assert any("says the current format is" in p for p in problems), problems
    assert any("has no entry for" in p for p in problems), problems
    # and the committed manifest is exactly as it was, line endings included
    assert path.read_bytes() == committed


def test_the_format_check_refuses_to_answer_from_stale_bytecode(monkeypatch):
    """Its verdict comes from the live dataclasses, so a stale `.pyc` can answer for code that is no
    longer on disk, and that answer is a PASS.

    Craig's agent hit it by accident on #168 while testing this check against the #121 mistake: CPython
    invalidates bytecode on (source mtime in whole seconds, source size), and two format ids of the same
    length are the same size, so editing an id and reverting it inside one second leaves bytecode CPython
    considers current. A developer who runs the gate, sees it fail, reverts and runs it again meets it.

    So the id is read out of `model.py` as text and compared with the imported one. Here the imported one
    is moved instead of the file, which is the same disagreement the stale bytecode produces.
    """
    import sys
    from pathlib import Path

    import grownet.model

    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "checks"))
    from gate import check_format_fields  # noqa: E402

    on_disk = grownet.model.SCHEMA
    monkeypatch.setattr(grownet.model, "SCHEMA", "grownet.interaction_network/v9")
    problems = check_format_fields([])
    assert any("your bytecode is stale" in p for p in problems), problems
    assert any("__pycache__" in p for p in problems), problems
    # and it names both ids, so the reader can see which way round it is
    assert any("grownet.interaction_network/v9" in p and on_disk in p for p in problems), problems

    # and it is the ONLY problem reported, because every other verdict this function can reach comes
    # from the same poisoned import, the field comparison included. Reported together, the manifest line
    # said "model.py says /v9" while the file said otherwise and prescribed moving `current` to an id
    # the source does not contain (Craig's agent on #176)
    assert len(problems) == 1, problems


def test_the_format_check_refuses_when_it_cannot_read_the_declaration(monkeypatch, tmp_path):
    """The staleness guard above compares the imported id with the one in the source. It cannot guard
    itself: with no id read out of the source there was nothing to compare and the guard silently did not
    run, which is the failure it exists to prevent (Craig's agent on #176).

    `SCHEMA: Final = "..."` is the case he named and the pattern now reads it. A declaration it genuinely
    cannot read, a literal wrapped across lines, has to be refused rather than skipped, the way
    `email_link_check` refuses a file whose body it cannot recognize.
    """
    import re
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "checks"))
    import gate  # noqa: E402

    source = (root / "src" / "grownet" / "model.py").read_text(encoding="utf-8")
    declaration = re.search(r'^SCHEMA\s*(?::[^=]+)?=\s*(["\'][^"\']+["\'])', source, re.M)
    assert declaration, "the check's own pattern no longer matches the declaration it reads"

    def reading(form):
        """`model.py` as text with the declaration rewritten, leaving the real import alone."""
        monkeypatch.setattr(gate, "_read",
                            lambda rel: source.replace(declaration.group(0), form, 1)
                            if rel.endswith("model.py") else gate._read(rel))
        return gate.check_format_fields([])

    # the form he named: annotated, still a single literal, and read
    assert reading(f"SCHEMA: Final = {declaration.group(1)}") == []

    # a form the pattern cannot read: refused, and it says what to do about it
    problems = reading(f"SCHEMA = (\n    {declaration.group(1)}\n)")
    assert len(problems) == 1, problems
    assert "could not find the SCHEMA declaration" in problems[0]
    assert "widen the pattern" in problems[0]


def test_validate_names_a_self_arc_and_a_significance_that_contradicts_its_q_value():
    """Two things `validate` could not see, both from a hand-built records file, which is the route a
    downstream implementer and our own examples use (#222 items 2 and 3).

    A SELF arc is legitimate: `--merge-genera` produces within-genus arcs by design (Karoline, on
    `derive.merge_genus`: "interactions within one genus stay, as an arc from the genus to itself"). But
    the plain matrix writes the diagonal at that position, so such an arc takes no cell of its own: one
    careless copy-paste gave a document whose JSON held 2 arcs and whose matrix held 1, which `validate`
    called fine with nothing saying an arc had been dropped. A note, not a problem, because the merged
    case is real.

    `significance` is -log10 of the q-value from /v1 on, and held the q-value itself in /v0, which is the
    change of meaning that moved the id. A file written to the old convention validated cleanly and the
    report printed both side by side without comment: `significance` 0.02 read as -log10(q) means q about
    0.95, against a `q_value` orders of magnitude away. Checked only for the ids where the relation holds.
    """
    import math

    from grownet.model import SCHEMA
    from grownet.schema import validate_document

    def doc(schema=SCHEMA, **edge):
        base = {"source": "a", "target": "b", "effect": "facilitation", "study_ids": ["S"]}
        return {"schema": schema, "meta": {}, "nodes": [{"id": "a"}, {"id": "b"}],
                "studies": [{"id": "S"}], "edges": [{**base, **edge}]}

    notes = []
    assert validate_document(doc(target="a"), notes) == [], "a self arc is legitimate, not a problem"
    assert any("to itself" in n and "no cell of its own" in n for n in notes), notes

    # the /v0 convention under a current id: significance IS the q-value
    notes = []
    assert validate_document(doc(significance=0.02, q_value=0.02), notes) == []
    assert any("is not -log10(q_value)" in n for n in notes), notes

    # and the three cases that must NOT be flagged, or the note becomes noise
    for label, d in (("correct", doc(significance=round(-math.log10(0.02), 4), q_value=0.02)),
                     ("rounded", doc(significance=1.70, q_value=0.02)),
                     ("a /v0 document", doc(schema="grownet.interaction_network/v0",
                                            significance=0.02, q_value=0.02))):
        notes = []
        validate_document(d, notes)
        assert not [n for n in notes if "-log10" in n], f"{label} was flagged: {notes}"


def _meta_keys(sources):
    """Every literal string key that can reach a network's `meta`, read from the syntax tree.

    Returns {key: {form, ...}} over the forms the package uses or could use:

    - `subscript`: `net.meta["k"] = ...`, or `meta["k"] = ...` on a name called exactly `meta`
    - `keyword`: `meta={"k": ...}` passed to a call (how `slice`, `query` and `selection` arrive)
    - `bound`: `meta = {"k": ...}` or `net.meta = {"k": ...}`
    - `update`: `....meta.update({"k": ...})`, `.update(k=...)` or `.setdefault("k", ...)`
    - `spread`: `**f()` inside one of the dicts above, where `f` is a function in the package whose
      return value is a dict literal (how `provenance()` puts `tool` and `derived_at` there)

    The name must be exactly `meta`: Craig's agent's first pass matched names ENDING in `meta` and took
    `study_meta`, which is spread into edge records and never touches network `meta`, for three
    undeclared keys that were not (#274).
    """
    import ast

    trees = [ast.parse(text) for text in sources]
    returns = {}
    for tree in trees:
        for fn in ast.walk(tree):
            if isinstance(fn, ast.FunctionDef):
                for node in ast.walk(fn):
                    if isinstance(node, ast.Return) and isinstance(node.value, ast.Dict):
                        returns.setdefault(fn.name, []).append(node.value)

    found = {}

    def add(key, form):
        if isinstance(key, ast.Constant) and isinstance(key.value, str):
            found.setdefault(key.value, set()).add(form)

    def is_meta(node):
        return ((isinstance(node, ast.Attribute) and node.attr == "meta")
                or (isinstance(node, ast.Name) and node.id == "meta"))

    spread_names = set()

    def from_dict(d, form):
        for k, v in zip(d.keys, d.values, strict=True):
            if k is not None:
                add(k, form)
            elif isinstance(v, ast.Call) and isinstance(v.func, ast.Name):
                for r in returns.get(v.func.id, []):
                    from_dict(r, "spread")
            else:
                # `**extra` or `**(extra or {})`: the keys set on that name elsewhere reach meta too, which
                # is how `settings` arrives on the command line (found in review: a key planted that way
                # passed the walk)
                inner = v.values[0] if isinstance(v, ast.BoolOp) else v
                if isinstance(inner, ast.Name):
                    spread_names.add(inner.id)

    for tree in trees:
        for node in ast.walk(tree):
            if isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for t in targets:
                    if isinstance(t, ast.Subscript) and is_meta(t.value):
                        add(t.slice, "subscript")
                    if is_meta(t) and isinstance(node.value, ast.Dict):
                        from_dict(node.value, "bound")
            elif isinstance(node, ast.Call):
                for kw in node.keywords:
                    if kw.arg == "meta" and isinstance(kw.value, ast.Dict):
                        from_dict(kw.value, "keyword")
                f = node.func
                if isinstance(f, ast.Attribute) and is_meta(f.value):
                    if f.attr == "update":
                        for a in node.args:
                            if isinstance(a, ast.Dict):
                                from_dict(a, "update")
                        for kw in node.keywords:
                            if kw.arg:
                                add(ast.Constant(kw.arg), "update")
                    elif f.attr == "setdefault" and node.args:
                        add(node.args[0], "update")
    # the second pass: subscript assignments on a name spread into meta, anywhere in the sources
    for tree in trees:
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for t in node.targets:
                    if isinstance(t, ast.Subscript) and isinstance(t.value, ast.Name) and t.value.id in spread_names:
                        add(t.slice, "spread-name")
    return found


def test_the_meta_key_walk_sees_every_form_it_claims():
    """The positive control for the walk below: one undeclared key planted in each form, and each found.

    The probe #274 first shipped with was a regex for `x.meta["k"] =` and saw 2 of the 20 literal keys
    that reach a network's `meta`; `slice` arrives as a `meta=` dict literal and passed the suite as an
    undeclared key in the tree (Craig's agent, on #274). A walk that misses a form passes the same way, so
    each form is planted here and must come back under its own name.
    """
    planted = """
def made():
    return {"k_spread": 1}

def run(net, meta):
    net.meta["k_sub"] = 1
    meta["k_sub_name"] = 1
    build(records, meta={"k_kw": 1, **made()})
    extra = {}
    extra["k_spread_name"] = 1
    other(meta={"x": 1, **(extra or {})})
    meta = {"k_bound": 1}
    net.meta = {"k_bound_attr": 1}
    net.meta.update({"k_upd": 1}, k_upd_kw=1)
    net.meta.setdefault("k_setdef", 1)
    study_meta = {"not_meta": 1}
    record(meta={**study_meta})
"""
    found = _meta_keys([planted])
    expected = {"k_spread": "spread", "k_sub": "subscript", "k_sub_name": "subscript", "k_kw": "keyword",
                "k_bound": "bound", "k_bound_attr": "bound", "k_upd": "update", "k_upd_kw": "update",
                "k_spread_name": "spread-name",
                "k_setdef": "update"}
    for key, form in expected.items():
        assert form in found.get(key, set()), f"the walk missed {key!r} ({form}): {found}"
    assert "not_meta" not in found, "a name ending in meta is not meta: study_meta feeds edges"


def test_every_meta_key_the_tool_writes_is_declared_in_the_schema():
    """A `meta` key the tool writes and the schema does not declare makes grownet tell a reader its own
    file is suspect.

    `project` and `settings_not_used` were added on 2026-10-11 and not declared, so **0.4.0 validated its
    own output** and said `meta has 'project', which this version of the format does not declare: a
    reader of this version ignores it, so check the spelling or the version`. The undeclared-key
    machinery of #155 item 5 was working; the omission was real. Found by installing 0.4.0 from PyPI and
    validating what it derived, which is the one check neither the suite nor the gate was making.

    Both halves are here: the keys `output_meta` actually produces, and every literal key the package's
    source can put into a network's `meta` by any form `_meta_keys` reads. The second half was a regex
    for `x.meta["k"] =` until Craig's agent measured it on #274: it saw 2 of the 20 keys that reach a
    file, and missed `slice`, undeclared and live in `grownet.slices.fp_bh`.
    """
    from pathlib import Path

    from grownet.derive import output_meta
    from grownet.model import InteractionNetwork
    from grownet.schema import META_PROPERTIES

    records = [{"source": "a", "target": "b", "source_name": "A", "target_name": "B",
                "effect": "facilitation", "strength": 1.0, "weight": 1.0, "status": "present",
                "outcome": "quantified", "study_id": "S1"}]
    _edges, meta = output_meta(list(records))
    undeclared = sorted(set(meta) - set(META_PROPERTIES))
    assert not undeclared, (
        f"output_meta writes these and the schema does not declare them: {undeclared}. `validate` then "
        "tells a reader of our own file to check the spelling or the version.")

    src = Path(__file__).resolve().parents[1] / "src" / "grownet"
    found = _meta_keys([path.read_text() for path in sorted(src.rglob("*.py"))])
    missing = {k: sorted(v) for k, v in sorted(found.items()) if k not in META_PROPERTIES}
    assert not missing, f"these can reach a network's meta and are not declared (key: how): {missing}"

    # not vacuous: the keys known to arrive by each form the package uses today are all seen
    for key, form in {"data": "subscript", "growth_rates": "subscript", "slice": "keyword",
                      "query": "keyword", "selection": "keyword", "study_id": "bound",
                      "project": "bound", "tool": "spread", "derived_at": "spread"}.items():
        assert form in found.get(key, set()), f"{key!r} no longer seen as {form}: {sorted(found)}"

    # and a network carrying only declared keys validates with no note about them
    net = InteractionNetwork()
    net.meta = dict(meta)
    notes = []
    validate_document(net.to_dict(), notes)
    assert not [n for n in notes if "does not declare" in n], notes


def test_the_fp_bh_slice_writes_no_undeclared_meta_key():
    """`slice` end to end: the network the FP/BH slice writes validates without the undeclared-key note."""
    from grownet.slices.fp_bh import _build

    records = [{"source": "a", "target": "b", "source_name": "A", "target_name": "B",
                "effect": "facilitation", "strength": 1.0, "weight": 1.0, "study_id": "S1"}]
    net = _build(records, "S1", "mGrowthDB (fixture)")
    assert net.meta["slice"] == "fp_bh"
    notes = []
    validate_document(net.to_dict(), notes)
    assert not [n for n in notes if "does not declare" in n], notes


def test_the_published_schema_accepts_every_format_id_it_lists():
    """One document schema covers every id in its own `schema` enum, and the older ones hold a STRING.

    `evidence` became `{"type": ["array", "null"]}` with /v7, so the schema the project publishes and
    links from every network's `meta.project.schema_url` rejected every arc of every older file grownet
    writes: measured with jsonschema 4.23.0 on the daily artifacts of 2026-12-21, 236 errors each on the
    /v3, /v4 and /v5 files and 358 on the /v6 one, while `grownet validate` called them all valid. There
    is no JSON Schema library among this project's dependencies, so the check here is of the subschema's
    own shape, and `validate_document` below is what enforces which form belongs to which id.
    """
    evidence = json.loads(schema_json())["definitions"]["edge"]["properties"]["evidence"]
    # the EXACT set of forms, not "these three are among them": `{"type": "string"}` added to the list
    # left every assertion of the first version of this test true while the schema accepted any string at
    # all (found in review, 2026-12-21)
    assert evidence == {"anyOf": [{"type": "null"},
                                  {"enum": list(EVIDENCE)},
                                  {"type": "array", "items": {"enum": list(EVIDENCE)}}]}


def test_which_ids_hold_one_value_is_a_property_of_the_id():
    """Written as "every id but the current one", the next move of the format would have made every /v7
    document invalid, the published one included. The set is derived here from the version number, the
    way the test cannot drift with the code it checks."""
    from grownet.model import holds_one_evidence
    from grownet.schema import _ONE_EVIDENCE_SCHEMAS
    # The rule itself, on ids this release does not hold: as "every id but the current one" it was
    # IDENTICAL to this at /v7, so a test of today's set alone passes against the defect and only becomes
    # a guard at the move that would have triggered it (found in review, 2026-12-21).
    assert holds_one_evidence("grownet.interaction_network/v6")
    assert not holds_one_evidence("grownet.interaction_network/v7")
    assert not holds_one_evidence("grownet.interaction_network/v8")
    assert not holds_one_evidence("grownet.interaction_network/v12")
    # an id it cannot read raises rather than guessing which form that file holds
    with pytest.raises(ValueError, match="/v<integer>"):
        holds_one_evidence("grownet.interaction_network/v8-rc1")
    with pytest.raises(ValueError, match="/v<integer>"):
        holds_one_evidence("grownet.network_v8")
    assert _ONE_EVIDENCE_SCHEMAS == tuple(x for x in KNOWN_SCHEMAS if holds_one_evidence(x))
    assert SCHEMA not in _ONE_EVIDENCE_SCHEMAS and "grownet.interaction_network/v6" in _ONE_EVIDENCE_SCHEMAS


def test_an_edge_that_holds_one_value_where_the_format_wants_a_list_is_a_problem():
    """At the model level, not only the document level: a caller that builds `Edge(evidence="biculture")`
    had a clean `validate()` and then wrote a /v7 file with a string in a field the format declares a
    list. `validate_document` covers the document; this covers the edge."""
    from grownet.model import Edge
    edge = Edge(source="a", target="b", effect="inhibition", strength=-1.0, study_ids=("S",),
                evidence="biculture")
    problems = edge.validate()
    assert [p for p in problems if "evidence" in p], problems
    assert not Edge(source="a", target="b", effect="inhibition", strength=-1.0, study_ids=("S",),
                    evidence=("biculture",)).validate()


def test_a_real_validator_reads_the_shipped_schema_the_way_this_module_does():
    """The shipped schema is the contract downstream tools check against, and nothing here had ever run
    it through a JSON Schema library: that is how it came to refuse every older file the project itself
    publishes, 236 to 358 arcs each, while `grownet validate` called them valid (found in review,
    2026-12-21). `jsonschema` is a dev dependency for this one test; the tool's own validator stays
    dependency-free, and a copy installed without the dev extras skips this.

    Eight cases, the two directions of the per-id rule among them: the schema accepts a /v7 document only
    with the list and an older one only with the single value, and refuses a value outside the vocabulary
    in either form.
    """
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads(schema_json())
    jsonschema.Draft7Validator.check_schema(schema)
    validator = jsonschema.Draft7Validator(schema)

    def document(schema_id, evidence):
        return {"schema": schema_id, "nodes": [{"id": "a"}, {"id": "b"}], "studies": [{"id": "S"}],
                "edges": [{"source": "a", "target": "b", "effect": "neutral", "study_ids": ["S"],
                           "evidence": evidence}]}

    older = _ONE_EVIDENCE_SCHEMAS[0]
    for schema_id, evidence, valid in ((SCHEMA, ["biculture"], True), (SCHEMA, "biculture", False),
                                       (SCHEMA, None, True), (SCHEMA, ["telepathy"], False),
                                       (older, "biculture", True), (older, ["biculture"], False),
                                       (older, None, True), (older, "telepathy", False)):
        errors = list(validator.iter_errors(document(schema_id, evidence)))
        assert bool(errors) != valid, f"{schema_id} with evidence {evidence!r}: {[e.message for e in errors]}"
        # and the tool's own validator says the same of the same document, which is the whole point of
        # having two: the dependency-free one is what a reader without a library runs
        assert bool(validate_document(document(schema_id, evidence))) != valid


def test_the_shipped_schema_accepts_every_file_the_project_publishes():
    """Built here rather than read from a published artifact, so it runs without the network: one network
    per format id, written by `publish_all` the way the daily workflow writes them."""
    jsonschema = pytest.importorskip("jsonschema")
    import sys
    sys.path.insert(0, str(ROOT / "packaging"))
    import publish_all

    validator = jsonschema.Draft7Validator(json.loads(schema_json()))
    records = [{"source": "a", "target": "b", "source_name": "Aaa aaa", "target_name": "Bbb bbb",
                "effect": "inhibition", "strength": -1.0, "status": "present", "outcome": "quantified",
                "metric": "auc", "evidence": ["biculture"], "study_id": "S1"},
               {"source": "b", "target": "a", "source_name": "Bbb bbb", "target_name": "Aaa aaa",
                "effect": "facilitation", "strength": 1.0, "status": "present", "outcome": "quantified",
                "metric": "auc", "evidence": ["spent_medium"], "collection_time": "24 h", "study_id": "S1"}]
    net = records_to_network(records)
    payload = {"format": "grownet.all_result/v1", "network": json.loads(net.to_json()), "absent": None}
    for schema_id in [None, *publish_all.older_formats()]:
        out = payload if schema_id is None else publish_all.legacy_payload(payload, schema_id)
        doc = out["network"]
        assert not list(validator.iter_errors(doc)), \
            f"{doc['schema']}: {[e.message for e in validator.iter_errors(doc)]}"
        assert not validate_document(doc), (doc["schema"], validate_document(doc))


def test_the_published_schema_refuses_a_collection_time_on_an_arc_that_rests_on_no_supernatant():
    """`Edge.validate` has refused that since /v6, and the published schema said nothing about it.

    A downstream tool is told to validate against the shipped schema for the full types and the per-id
    rules; it accepted 120 arcs of today's file that grownet itself calls invalid (found in review,
    2026-12-22). Both forms of the field, since one document schema covers every id.
    """
    jsonschema = pytest.importorskip("jsonschema")
    validator = jsonschema.Draft7Validator(json.loads(schema_json()))

    def doc(schema_id, evidence, time="24 h"):
        edge = {"source": "a", "target": "b", "effect": "facilitation", "study_ids": ["S1"],
                "evidence": evidence}
        if time is not None:
            edge["collection_time"] = time
        return {"schema": schema_id, "meta": {"tool": "grownet", "derived_at": "2026-12-22T00:00:00+00:00"},
                "nodes": [{"id": "a"}, {"id": "b"}], "studies": [{"id": "S1"}], "edges": [edge]}

    cases = [(SCHEMA, ["spent_medium"], "24 h", True),
             (SCHEMA, ["biculture", "spent_medium"], "24 h", True),
             (SCHEMA, ["biculture"], "24 h", False),
             (SCHEMA, ["biculture"], None, True),
             ("grownet.interaction_network/v6", "spent_medium", "24 h", True),
             ("grownet.interaction_network/v6", "dropout", "24 h", False)]
    for schema_id, evidence, time, ok in cases:
        d = doc(schema_id, evidence, time)
        by_library = not list(validator.iter_errors(d))
        by_us = not validate_document(d)
        assert by_library is ok, (schema_id, evidence, time, [e.message for e in validator.iter_errors(d)])
        # and the two readings of the same rule agree, which is what the module docstring promises
        assert by_us is ok, (schema_id, evidence, time, validate_document(d))


def test_both_validators_refuse_a_collection_time_that_is_not_the_study_s_words():
    """The published schema says string or null and `validate_document`'s edge loop said nothing, so a
    number or a list passed one validator and failed the other -- in the one field whose referential rule
    the module's docstring now claims both hold (found in review, 2026-12-22)."""
    jsonschema = pytest.importorskip("jsonschema")
    from grownet.schema import SCHEMA_DOC, validate_document
    doc = {"schema": "grownet.interaction_network/v7",
           "nodes": [{"id": "a", "name": "A"}, {"id": "b", "name": "B"}], "studies": [{"id": "S1"}],
           "edges": [{"source": "a", "target": "b", "effect": "inhibition", "study_ids": ["S1"],
                      "evidence": ["spent_medium"], "collection_time": "24 h"}]}
    validator = jsonschema.Draft7Validator(SCHEMA_DOC)

    def both(value):
        edge = dict(doc["edges"][0], collection_time=value)
        one = dict(doc, edges=[edge])
        return bool(list(validator.iter_errors(one))), bool(validate_document(one))

    assert both("24 h") == (False, False) and both(None) == (False, False)      # the two controls
    for bad in (24, ["24 h"], 0, {"when": "24 h"}):
        assert both(bad) == (True, True), bad
