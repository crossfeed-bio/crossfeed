"""CLI behavior: an empty result is explained, not silent; validate reports problems."""
import inspect
import json
import os

import pytest

from grownet.__main__ import main


def test_empty_network_is_explained(tmp_path, capsys):
    # a study that yields no records (here, an empty record set) must say so, not print a silent empty JSON
    fixture = tmp_path / "empty.json"
    fixture.write_text("[]", encoding="utf-8")
    rc = main(["derive", "SMGDB00000008", "--fixture", str(fixture)])
    out = capsys.readouterr()
    assert rc == 0
    assert json.loads(out.out)["edges"] == []          # still a valid, empty network on stdout
    assert "NO interactions were derived" in out.err
    assert "METHOD_NOTES" in out.err                    # points to the method choice


def test_validate_reports_problems(tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({
        "schema": "grownet.interaction_network/v1", "nodes": [], "studies": [],
        "edges": [{"source": "a", "target": "b", "effect": "facilitation"}],  # no study_ids
    }), encoding="utf-8")
    rc = main(["validate", str(bad)])
    out = capsys.readouterr()
    assert rc == 1
    assert "study_ids" in out.err


def test_a_file_that_cannot_be_read_or_written_is_one_line_not_a_traceback(tmp_path, capsys, monkeypatch):
    # Karoline (2026-09-28), after a pip install from git: the README's fixture path, run outside a clone,
    # ended in a FileNotFoundError traceback
    monkeypatch.chdir(tmp_path)
    assert main(["derive", "SMGDB00000004", "--fixture", "tests/fixtures/example_interactions.json"]) == 2
    err = capsys.readouterr().err
    assert err.startswith("grownet: tests/fixtures/example_interactions.json (relative to ")
    assert "No such file or directory" in err and "Traceback" not in err
    bad = tmp_path / "bad.json"
    bad.write_text("not json", encoding="utf-8")
    assert main(["validate", str(bad)]) == 2
    assert "not valid JSON" in capsys.readouterr().err
    fixture = tmp_path / "empty.json"
    fixture.write_text("[]", encoding="utf-8")
    missing = str(tmp_path / "no_such_folder" / "out.json")
    assert main(["derive", "SMGDB00000008", "--fixture", str(fixture), "--out", missing]) == 2
    assert capsys.readouterr().err.startswith(f"grownet: {missing}: No such file or directory")


def test_the_command_line_refuses_the_numbers_the_page_clamps():
    """The page coerces every numeric setting (`gui.parse_settings`) and the command line took them as
    typed, so the two disagreed about what is legal and a nonsense value reached `meta.settings`
    as the provenance of the run: `--rate-window -3` gave 0 edges and recorded -3, `--absence-threshold
    -1` gave 18 edges reported as "|log2 mean| < -1 * sd", `--no-growth-factor -2` gave 10 edges over 3
    nodes, each exiting 0 (#221 item 4).

    `--min-studies 2` is the other shape: a legal number that silently removes every arc, because without
    merging an arc carries no `studies` key and counts as 1 (#220).
    """
    from grownet.__main__ import _bad_settings, build_parser

    parser = build_parser()

    def why(extra):
        return _bad_settings(parser.parse_args(["derive", "S", "--live", *extra, "--out", os.devnull]))

    assert "at least 2 points" in why(["--rate-window", "-3"])
    assert "at least 1" in why(["--min-studies", "0"])
    assert "every arc counts as 1" in why(["--min-studies", "2"])
    # the significance level, which the sibling --max-adjusted-p refuses above 1: an alpha of 5 switches
    # the no-growth rule off while `meta.no_growth` records it as the level the test ran at
    assert "at most 1" in why(["--no-growth-alpha", "5"])

    # EVERY flag in the negative-value loop, listed here rather than read from the function's own
    # tuple, which is the point: the first version asserted three of the five, so dropping two from the
    # loop left it green and the page and the command line disagreed again about what is legal (found
    # reviewing this change). A loop over the function's tuple would shrink with it and notice nothing.
    negatives = ["--spike-factor", "--capacity-max-fall", "--absence-threshold",
                 "--no-growth-alpha", "--no-growth-factor"]
    for flag in negatives:
        assert "cannot be negative" in why([flag, "-1"]), f"{flag} is not refused when negative"

    # the same five again, non-finite. `nan < 0` and `inf < 0` are both False, so the bound above does
    # not catch either, and `float()` accepts all three of these spellings. Unrefused, the value reaches
    # `meta.settings` and `json.dumps` writes `NaN` or `Infinity`, which RFC 8259 section 6 forbids: R
    # refuses the whole network while grownet's own `validate` accepts it (#258)
    for flag in negatives:
        for text in ("nan", "inf", "1e999"):
            assert "must be a finite number" in why([flag, text]), f"{flag} {text} is not refused"
    # --max-adjusted-p needs no entry above: its own argparse type refuses anything outside
    # `0 < value <= 1`, and `nan` and `inf` both fail that, so the parser stops before _bad_settings runs
    for text in ("nan", "inf"):
        with pytest.raises(SystemExit):
            why(["--max-adjusted-p", text])

    # the same value with merging on is legitimate and is not refused
    assert why(["--min-studies", "2", "--merge-arcs", "--all"]) == ""
    # but --merge-genera is NOT a merge this filter can see: `output_meta` runs the min-studies filter
    # before the genus merge, so --all --merge-genera --min-studies 2 came out empty with all 356 arcs
    # recorded as below the minimum, while this guard, whose whole job is that case, let it through
    # (found in review, 2026-12-22)
    assert "minimum-studies filter runs before the genus merge" in \
        why(["--min-studies", "2", "--merge-genera"])
    assert why(["--min-studies", "2", "--merge-genera", "--merge-arcs", "--all"]) == ""
    # and one study can never rest on two, whatever is merged: the run would fetch the study and write an
    # empty network, which is what the guard above exists to prevent (found in review, 2026-12-22)
    assert "this run derives from one study" in why(["--min-studies", "2", "--merge-arcs"])
    # and nothing is refused at the defaults, or this would stop every run
    assert why([]) == ""
    assert why(["--rate-window", "5", "--absence-threshold", "1", "--spike-factor", "0"]) == ""


def test_a_setting_that_can_empty_the_network_is_named_when_it_does():
    """The page's notes blamed the species filter, then said "the species do not affect each other by that
    rule", then blamed mGrowthDB's replicate structure, while a control the reader had changed was
    discarding measured arcs and was never named (#220). This does not guess which setting did it; it says
    which ones could and what to try."""
    from grownet.gui import DEFAULTS, _settings_to_try

    assert _settings_to_try(dict(DEFAULTS)) == "", "nothing to say when every setting is a default"

    # EVERY entry, looped out of `_EMPTYING` itself rather than listed here. The first version asserted
    # three of the seven, so deleting the other four left it green and #220 returned for four real
    # controls; and the seventh entry, `min_replicates`, was DEAD, because the key is not in `DEFAULTS`
    # and the loop skipped it on every call, which no test could see (found reviewing this change).
    from grownet.gui import _EMPTYING

    # The membership is asserted EXPLICITLY, because looping over `_EMPTYING` cannot notice `_EMPTYING`
    # shrinking: deleting an entry just makes the loop check one thing fewer, which is what the first
    # version of this fix got wrong. The loop below then checks the behavior of whatever is there.
    assert {key for key, _, _ in _EMPTYING} == {
        "min_studies", "spike_factor", "rate_window", "absence_threshold", "max_adjusted_p",
        "no_growth_factor"}, "a control was added to or removed from _EMPTYING without a decision"

    for key, label, _hint in _EMPTYING:
        assert key in DEFAULTS, f"{key} is not a page setting, so this entry can never fire"
        moved = 2 if isinstance(DEFAULTS[key], int) and not isinstance(DEFAULTS[key], bool) else 9.0
        if DEFAULTS[key] == moved:
            moved = moved + 1
        said = _settings_to_try({**DEFAULTS, key: moved})
        assert label in said, f"{label} is in _EMPTYING and _settings_to_try does not name it"

    said = _settings_to_try({**DEFAULTS, "min_studies": 2})
    assert "Arcs from at least N studies is 2" in said and "Merge arcs" in said

    said = _settings_to_try({**DEFAULTS, "spike_factor": 1.0})
    assert "Spike limit is 1.0" in said and "set it to 0" in said

    # two at once are both named, since either could be the cause
    said = _settings_to_try({**DEFAULTS, "min_studies": 2, "absence_threshold": 9.0})
    assert "Arcs from at least N studies" in said and "Absence threshold" in said


def test_an_incomplete_run_does_not_exit_zero_and_an_advisory_note_does_not_fail_one(monkeypatch):
    """`derive <a bad id> --live` exits 1 while the species and All paths collected the identical 404 into
    `errors` and exited 0, so a script could not tell a complete run from an incomplete one (#247).

    Keying the exit code on `errors` is safe only because that list is fetch failures and nothing else:
    the advisory messages (a setting that could not act, a check asked for and not run) travel in
    `notes`. Both halves are asserted, because keying on a list holding both would fail a COMPLETE run,
    which is how this nearly went onto the wrong branch.

    This drives `_derive_species` itself with a stubbed `run_query`, rather than restating the rule: the
    first version of this test recomputed the condition in a loop and would have passed against any
    implementation.
    """
    from grownet import __main__ as cli
    from grownet import gui
    from grownet.model import InteractionNetwork

    def answer(errors, notes):
        net = InteractionNetwork()
        return {"network": net, "skipped": [], "errors": list(errors), "notes": list(notes),
                "absence": {"absent": 0, "k": 1.0},
                "hidden": {"low_quality": 0, "absent": 0}, "studies": ["SMGDB00000001"],
                "unresolved": [], "suggestions": {}, "reasons": {}, "resolved": [], "settings": {},
                "entries": [], "taxon_ids": [], "rates": {}, "steady": None, "genera": {},
                "excluded": [], "all": False, "partners_only": 0}

    cases = [((), (), 0),
             ((), ("not used in Exclude these studies: SMGDB0000002",), 0),
             (("SMGDB0000002: mGrowthDB returned HTTP 404",), (), 1),
             (("SMGDB0000002: HTTP 404",), ("a note as well",), 1)]
    for errors, notes, wanted in cases:
        # bound now, not captured: ruff's B023 is right that a loop variable in a lambda is a trap
        monkeypatch.setattr(gui, "run_query",
                            lambda *a, _e=errors, _n=notes, **k: answer(_e, _n))
        monkeypatch.setattr(cli, "MGrowthDBClient", lambda *a, **k: object(), raising=False)
        args = cli.build_parser().parse_args(
            ["derive", "--live", "--species", "A", "--out", os.devnull])
        got = cli._derive_species(args)
        assert got == wanted, f"errors={errors} notes={notes} gave {got}, wanted {wanted}"


def _parsed(extra_args):
    """A complete argument namespace, from the real parser, so every attribute `_emit` reads exists."""
    from grownet.__main__ import build_parser
    return build_parser().parse_args(["derive", "S", "--fixture", os.devnull, *extra_args])


def _one_arc_network():
    from grownet.mgrowthdb import records_to_network
    return records_to_network(
        [{"source": "A organism", "target": "B organism", "effect": "facilitation", "study_id": "S1",
          "log2_mean": 1.0, "strength": 1.0, "q_value": 0.01, "significance": 2.0}],
        meta={"tool_version": "9.9.9", "source_db": "mGrowthDB (fixture)"})


def test_asking_for_a_rates_file_that_could_not_be_written_does_not_exit_zero(tmp_path, capsys):
    """`--rates`, `--glv` and `--to-r` with no computable rate print the cause and exit 1.

    The exit code is carried to the END of `_emit`, after the skipped pairs, the absence note and the
    "NO interactions were derived" explanation, because the diagnosis is what the person needs: the
    earlier `return 1` printed 7 lines of stderr where asking for less printed 74 (#221 item 3). Carrying
    it that far is the part that can be lost without anything noticing, and nothing tested it: replacing
    the final `return 1 if no_rates else 0` with `return 0` left all 718 tests green (found reviewing
    round 10).
    """
    from grownet.__main__ import _emit

    a = _parsed(["--rates", str(tmp_path / "r.csv"), "--out", os.devnull])
    result = {"rates": {}, "skipped": [], "errors": [], "settings": {}}
    code = _emit(a, _one_arc_network(), [], None, "S", result)
    assert code == 1, "asking for a file the run could not write exited 0"
    err = capsys.readouterr().err
    assert "--rates" in err and "wrote nothing" in err
    # and the flag that was NOT asked for is not blamed
    assert "--glv" not in err and "--to-r" not in err
    # with a rate to write, the same call exits 0
    rates = {nid: {"name": nid, "rate": 0.5, "unit": "1/h", "n": 3, "studies": ["S1"],
                   "method": "easylinear", "lag": None, "lag_method": "", "per_study": {"S1": 0.5}}
             for nid in _one_arc_network().nodes}
    assert _emit(_parsed(["--rates", str(tmp_path / "r2.csv"), "--out", os.devnull]),
                 _one_arc_network(), [], None, "S", {"rates": rates, "skipped": [], "errors": [],
                                                     "settings": {}}) == 0


def test_the_skipped_count_counts_pairs_and_names_the_notes_separately(capsys):
    """The heading counts pairs and notes apart, because counting them together answered a question
    nobody asked.

    On the live corpus 97 of 186 entries were average-replicate notes keyed by experiment and 31 named
    conditions that DID produce reported arcs, so the report called a condition a pair that gave no edge
    254 lines after reporting an interaction derived from it (#232). `tests/test_derive.py` tests
    `about_a_pair` as a predicate and nothing asserted that any OUTPUT used it: reverting this heading to
    one count over everything left the suite green.
    """
    from grownet.__main__ import _emit
    from grownet.adapter import AVERAGE

    skipped = [("A organism with B organism [EXP_1]", "no monoculture replicates"),
               ("C organism with D organism [EXP_2]", "one side did not grow"),
               ("EXP_3: rep1", AVERAGE)]
    code = _emit(_parsed(["--out", os.devnull]), _one_arc_network(), skipped, None, "S",
                 {"rates": {}, "skipped": skipped, "errors": [], "settings": {}})
    err = capsys.readouterr().err
    assert code == 0
    assert "skipped 2 pair(s)" in err, err          # the two that are pairs, not all three
    assert "1 note(s) on the data read" in err      # and the average row named as what it is


def test_a_single_study_run_refuses_a_flag_that_narrows_several(tmp_path, capsys):
    """`--exclude-studies` and `--all-partners` narrow a search over several studies, so a run of one
    study refuses them rather than recording them as applied.

    #242 made the record truthful, which left the contradiction: the report would say the study was
    excluded while every arc comes from it. Nothing tested the refusal, so replacing the comprehension
    with an empty list left the suite green and `derive <STUDY> --exclude-studies <that study>` derived
    the study again (found reviewing round 10).
    """
    from grownet.__main__ import main

    fixture = tmp_path / "records.json"
    fixture.write_text("[]", encoding="utf-8")
    for flag, value in (("--exclude-studies", "SMGDB00000004"), ("--all-partners", None)):
        args = ["derive", "SMGDB00000004", "--fixture", str(fixture), "--out", os.devnull, flag]
        if value is not None:
            args.append(value)
        assert main(args) == 2, f"{flag} was not refused on a single-study run"
        err = capsys.readouterr().err
        assert flag in err and "would be recorded and not applied" in err


def test_the_fixture_route_refuses_a_setting_it_cannot_apply(tmp_path, capsys):
    """`--fixture` holds records someone already derived, and NO setting changes its arcs.

    Measured rather than reasoned, with a fixture built so each setting had something to act on (the same
    pair from two studies for merging, a q-value of 0.40 for the filter, a tiny effect with a spread for
    the threshold, a single_replicate arc for the quality filter): every one of fourteen left the arcs
    byte-identical. The mechanism is that `output_meta` runs only on the live path, so this route has no
    output stage at all. Ten or more settings were accepted and discarded in silence (#222 item 1).

    Refusing is the half of "refuse or announce" a command can do, which is what #221 settled for every
    other setting, and `--deriver` already does it here in almost these words.
    """
    import json as _json

    from grownet.__main__ import main

    fixture = tmp_path / "records.json"
    fixture.write_text(_json.dumps([
        {"source": "a", "target": "b", "source_name": "A", "target_name": "B", "effect": "facilitation",
         "strength": 1.0, "q_value": 0.01, "significance": 2.0, "study_id": "S1"}]), encoding="utf-8")
    base = ["derive", "SMGDB00000004", "--fixture", str(fixture), "--out", os.devnull]

    # a plain fixture run is untouched
    assert main(base) == 0
    capsys.readouterr()

    for flag, value in (("--absence-threshold", "9"), ("--metric", "max"), ("--merge-arcs", None),
                        ("--max-adjusted-p", "0.01"), ("--correction", "by"),
                        ("--include-absent", None), ("--rate-window", "9")):
        args = base + [flag] + ([value] if value else [])
        assert main(args) == 2, f"{flag} was accepted on the fixture route"
        err = capsys.readouterr().err
        assert flag in err, err
        assert "already derived" in err


def test_a_route_that_applied_no_threshold_does_not_print_an_empty_one():
    """The report printed `(k = )` and an empty `settings:` heading on the fixture route, because it has
    no output stage: a count of arcs below a threshold that was never applied, and a heading that said
    the run had no settings rather than that it records none (#222 item 1)."""
    from grownet.mgrowthdb import records_to_network
    from grownet.report import report_text

    net = records_to_network([
        {"source": "a", "target": "b", "source_name": "A", "target_name": "B", "effect": "facilitation",
         "strength": 1.0, "q_value": 0.01, "significance": 2.0, "study_id": "S1"}])
    text = report_text({"network": net, "entries": [], "settings": {}, "resolved": [], "studies": [],
                        "skipped": [], "errors": [], "unresolved": [], "taxon_ids": {},
                        "suggestions": {}, "reasons": {}, "hidden": {}, "absence": {}})
    assert "(k = )" not in text, "a threshold that was never applied is printed as an empty number"
    assert "No absence threshold was applied" in text
    assert "settings: none recorded" in text
    assert "already derived" in text


def test_the_matrix_format_says_include_absent_cannot_apply_to_it(capsys):
    """`--format matrix --include-absent` gave a file byte-identical to the default and said nothing: this
    format's convention is that an empty or absent cell is 0 (Karoline, 2026-10-03), so an arc below the
    threshold has no cell of its own to be kept in, and the matrix records no settings either, so nothing
    in the file said the flag was asked for and dropped (#218 item 2).

    Announced rather than refused, because the run is legitimate and nothing false is written: what is
    wrong is only the reader's expectation. The suggestion one step upstream is format-aware for the same
    reason, since it used to send a reader to a flag that does nothing here.
    """
    from grownet.__main__ import _emit, build_parser
    from grownet.mgrowthdb import records_to_network

    # the network a --include-absent run produces: the arcs below the threshold are IN it, with status
    # absent, which is the case whose count the message reports
    net = records_to_network([
        {"source": "a", "target": "b", "source_name": "A", "target_name": "B", "effect": "facilitation",
         "strength": 1.0, "weight": 1.0, "status": "present", "outcome": "quantified", "study_id": "S1"},
        {"source": "c", "target": "d", "source_name": "C", "target_name": "D", "effect": "facilitation",
         "strength": 0.01, "weight": 0.01, "status": "absent", "outcome": "quantified",
         "study_id": "S1"},
        {"source": "e", "target": "f", "source_name": "E", "target_name": "F", "effect": "inhibition",
         "strength": -0.01, "weight": 0.01, "status": "absent", "outcome": "quantified",
         "study_id": "S1"}])
    extra = {"absence": {"absent": 2, "k": 1.0}, "hidden": {"absent": 2, "low_quality": 0}}

    def run(fmt, absent):
        args = ["derive", "S", "--fixture", os.devnull, "--format", fmt, "--out", os.devnull]
        if absent:
            args.append("--include-absent")
        a = build_parser().parse_args(args)
        _emit(a, net, [], extra, "S", {"rates": {}, "skipped": [], "errors": [], "settings": {}})
        return capsys.readouterr().err

    told = run("matrix", True)
    assert "no effect with --format matrix" in told
    assert "an empty or absent cell is 0" in told
    assert "(2 in this network)" in told, told

    # and the upstream suggestion does not point at the flag for this format
    assert "keep them with --include-absent" not in told
    assert "--format matrix cannot carry them" in told

    # the JSON format is untouched: the flag works there, so it is still suggested
    as_json = run("json", False)
    assert "keep them with --include-absent" in as_json
    assert "no effect with --format matrix" not in as_json


def test_the_single_study_path_exits_one_on_an_incomplete_run_as_the_others_do(monkeypatch, tmp_path, capsys):
    """#247: the species and All paths exit 1 when something could not be read (#243); `derive <study>
    --live` exited 0 when curves could not be read, so the paths still disagreed about the same failure.
    The file it writes records the failure too."""
    import json as _json

    from test_gui import FakeClient

    import grownet.mgrowthdb as mgrowthdb
    from grownet.mgrowthdb import MGrowthDBError

    class Flaky(FakeClient):
        def get_measurement_series(self, context_id):
            if context_id.startswith("co/0/"):
                raise MGrowthDBError("mGrowthDB returned HTTP 500 for a series (server error)", status=500)
            return super().get_measurement_series(context_id)

    for client, wanted in ((FakeClient, 0), (Flaky, 1)):
        monkeypatch.setattr(mgrowthdb, "MGrowthDBClient", lambda *a, _c=client, **k: _c())
        out = tmp_path / f"{client.__name__}.json"
        assert main(["derive", "SMGDB00000001", "--live", "--out", str(out)]) == wanted, client.__name__
        meta = _json.loads(out.read_text(encoding="utf-8"))["meta"]
        assert meta["complete"] is (wanted == 0) and bool(meta["errors"]) is (wanted == 1), meta
    assert "INCOMPLETE" in capsys.readouterr().err


def test_validate_reads_the_networks_inside_a_daily_artifact(tmp_path, capsys):
    """Found in review: `grownet validate all_result.v4.json` said "INVALID: schema is None" about a good
    file, because it is a search result carrying networks rather than a network."""
    import json as _json

    from test_gui import FakeClient

    from grownet.gui import run_query
    from grownet.published import to_payload
    payload = to_payload(run_query(FakeClient(), [], {}, all_studies=True, published=False))
    path = tmp_path / "all_result.v4.json"
    path.write_text(_json.dumps(payload))
    assert main(["validate", str(path)]) == 0
    out = capsys.readouterr().out
    assert "artifact" in out and "valid:" in out and "[network]" in out
    payload["network"]["edges"] = "not a list"
    path.write_text(_json.dumps(payload))
    assert main(["validate", str(path)]) == 1, "a broken network inside is still refused"



def test_the_single_study_path_marks_a_rate_stage_failure_incomplete(monkeypatch, tmp_path):
    """Round 2 of the review: the CLI's own rate-stage block had no test that failed without it."""
    import json as _json

    from test_gui import FakeClient

    import grownet.__main__ as cli
    import grownet.mgrowthdb as mgrowthdb
    from grownet.adapter import UNREAD
    monkeypatch.setattr(mgrowthdb, "MGrowthDBClient", lambda *a, **k: FakeClient())
    real = cli._rates_of

    def failing(a, client, study_ids, net, skipped, records=None):
        rates, skips = real(a, client, study_ids, net, skipped, records)
        return rates, skips + [("mono B: rep 1", f"{UNREAD} its series: HTTP 500")]
    monkeypatch.setattr(cli, "_rates_of", failing)
    out = tmp_path / "n.json"
    code = main(["derive", "SMGDB00000001", "--live", "--report-rates", "--out", str(out)])
    meta = _json.loads(out.read_text(encoding="utf-8"))["meta"]
    assert code == 1 and meta["complete"] is False
    assert any(e.startswith("1 study(ies), replicate(s) or growth curve(s)") and "growth rates" in e
               for e in meta["errors"]), meta["errors"]


def test_validate_reads_the_absent_network_of_an_artifact_too(tmp_path):
    """Round 2 of the review: leaving out `absent`, or keeping the first code instead of the worst, survived."""
    import json as _json

    from test_gui import FakeClient

    from grownet.gui import run_query
    from grownet.published import to_payload
    payload = to_payload(run_query(FakeClient(), [], {}, all_studies=True, published=False))
    payload["absent"] = {**payload["network"], "edges": "not a list"}
    path = tmp_path / "all_result.v4.json"
    path.write_text(_json.dumps(payload))
    assert main(["validate", str(path)]) == 1, "a broken absent network is refused even after a good one"


def test_validate_says_why_an_artifact_with_no_network_fails(tmp_path, capsys):
    """Round 3 of the review: an artifact whose `network` and `absent` were both null exited 1 after its
    header line alone."""
    import json as _json
    path = tmp_path / "all_result.v4.json"
    path.write_text(_json.dumps({"format": "grownet.all_result/v1", "network": None, "absent": None}))
    assert main(["validate", str(path)]) == 1
    assert "carries no network" in capsys.readouterr().out


def test_the_command_line_says_when_the_steady_state_check_could_not_run(capsys):
    """Round 24 of the review: the command line's steady-state line comes from `steady.summary_line`, which
    says the check did not run and why; a mutant that put back the count alone ("0 chemostat(s) scored, 0
    not") passed every test, since none ran `_emit` with --steady-check."""
    from test_coculture_diagonal import _arc, _rate

    from grownet.__main__ import _emit
    from grownet.mgrowthdb import records_to_network

    class Failing:
        def search(self, **_):
            raise OSError("HTTP 503")
    net = records_to_network([{**_arc("b", "a", 0.6, 0.4), "source_taxon_id": "1", "target_taxon_id": "2"}])
    rates = {"a": _rate("A", 0.4, 1e9), "b": _rate("B", 0.2, 5e8)}
    result = {"rates": rates, "skipped": [], "errors": [], "settings": {}, "client": Failing()}
    _emit(_parsed(["--steady-check", "--report-rates", "--out", os.devnull]), net, [], None, "S", result)
    err = capsys.readouterr().err
    assert ("steady-state check: not checked, because the search for chemostats of these organisms failed "
            "(HTTP 503)") in err
    assert "0 chemostat(s) scored" not in err


def test_to_r_carries_the_steady_state_check_as_the_zip_does(monkeypatch):
    """Round 24 of the review: --to-r sent the payload without its steady_state_check.txt, which the page's
    Send to R and the command line's own --glv zip both carry, against glv_payload's promise that neither
    route loses what the other carries."""
    from test_coculture_diagonal import _arc, _rate

    from grownet import rbridge
    from grownet.__main__ import _emit
    from grownet.mgrowthdb import records_to_network

    class Failing:
        def search(self, **_):
            raise OSError("HTTP 503")
    sent = {}
    monkeypatch.setattr(rbridge, "send", lambda payload, **_: sent.update(payload) or {"organisms": 2})
    net = records_to_network([{**_arc("b", "a", 0.6, 0.4), "source_taxon_id": "1", "target_taxon_id": "2"}])
    result = {"rates": {"a": _rate("A", 0.4, 1e9), "b": _rate("B", 0.2, 5e8)}, "skipped": [], "errors": [],
              "settings": {}, "client": Failing()}
    _emit(_parsed(["--steady-check", "--report-rates", "--to-r", "--out", os.devnull]), net, [], None, "S", result)
    assert sent["files"]["steady_state_check.txt"].startswith("steady-state check: not checked, because")


def test_the_matrix_run_says_what_the_file_holds_and_not_what_the_network_holds(tmp_path, capsys):
    """`derive SMGDB00000024 --live --format matrix` printed "10 nodes, 120 edges" over a 10x10 grid of
    zeros: a spent-medium arc has no cell, since a cell multiplies the actor's abundance and the actor was
    never in the vessel. The sidecar said so and the page said so; the command line, the one surface a
    reader sees first, said the file holds every arc (found in review, 2026-12-22)."""
    from grownet.__main__ import _emit, build_parser
    from grownet.mgrowthdb import records_to_network

    def record(**over):
        return {"source": "a", "target": "b", "source_name": "A", "target_name": "B",
                "effect": "facilitation", "strength": 1.0, "weight": 1.0, "status": "present",
                "outcome": "quantified", "study_id": "S1", **over}

    net = records_to_network([record(), record(source="c", target="d", source_name="C", target_name="D",
                                             evidence=["spent_medium"], medium="WC on lactose")])
    out = tmp_path / "m.csv"

    def run(fmt):
        a = build_parser().parse_args(["derive", "S", "--fixture", os.devnull, "--format", fmt,
                                       "--out", str(out)])
        _emit(a, net, [], {}, "S", {"rates": {}, "skipped": [], "errors": [], "settings": {}})
        return capsys.readouterr().out

    told = run("matrix")
    assert "4 organism(s), 1 cell(s) from 1 arc(s)" in told, told
    assert "1 arc(s) rest on a spent medium and have no cell" in told
    assert "m.about.txt" in told, "and where the reader can see which"
    assert "2 edges" not in told, "the network's arc count is not this file's"
    # the control: every other format writes the whole network, and says so as it always did
    assert "4 nodes, 2 edges" in run("json")
    # and the OTHER kind of arc with no cell, an organism with itself, which --merge-genera produces:
    # the clause naming it reverted with the suite green, since no fixture here held such an arc (found
    # in review, 2026-12-22)
    net = records_to_network([record(), record(source="a", target="a", target_name="A")])
    told = run("matrix")
    assert ("1 arc(s) are an organism with itself, which the diagonal of a plain adjacency matrix does "
            "not carry") in told, told
    assert "m.about.txt" in told


def test_the_empty_network_sentence_names_the_filter_that_emptied_it_and_speaks_the_command_line_s_words():
    """The chain of reasons never read the minimum-studies filter, which runs last, so a run it emptied
    was told "All 104 comparison(s) came out below the absence threshold" while 356 arcs were above it
    and the merge block recorded all 356 as below the minimum. And the command line printed the page's
    controls verbatim, tags and all: "<strong>Settings you changed ...</strong>" and "tick Merge arcs",
    which it has no checkbox for (both found in review, 2026-12-22)."""
    from grownet.gui import _empty_reason
    from grownet.model import InteractionNetwork
    net = InteractionNetwork(meta={"merge": {"merge_arcs": True, "min_studies": 5, "merged": 322,
                                             "below_min_studies": 322}})
    result = {"network": net, "edges": [], "studies": ["S1"], "resolved": ["S1"], "all": True,
              "skipped": [], "errors": [], "hidden": {"absent": 104},
              "settings": {"min_studies": 5, "merge_arcs": True}}
    page = _empty_reason(result)
    assert "minimum-studies filter left out the 322 interaction(s) that reached it" in page
    assert "absence threshold" not in page, "the filter that did it, not the one that did not"
    cli = _empty_reason(result, command_line=True)
    assert "<strong>" not in cli and "</strong>" not in cli
    assert "Use --min-studies 1 to see them." in cli and "tick Merge arcs" not in cli
    # ... and merging is ON in this run, so the hint does NOT say to add it: the fixed string asserted
    # "with nothing merged every arc counts as 1" and prescribed a flag the reader had already given, two
    # clauses after the correct lead sentence said the opposite (found in review, 2026-12-22)
    assert "add --merge-arcs" not in cli and "with nothing merged" not in cli
    assert "no merged arc rests on that many studies" in cli, cli
    # with merging off it is the other hint, in the command line's own words
    off = _empty_reason(dict(result, settings={"min_studies": 5}), command_line=True)
    assert "add --merge-arcs" in off and "with nothing merged" in off
    # the control: with that filter idle the absence sentence is the right one, and the page keeps its tags
    idle = dict(result, network=InteractionNetwork(meta={"merge": {"below_min_studies": 0}}),
                settings={"min_studies": 1})
    assert "came out below the absence threshold" in _empty_reason(idle)
    assert "<strong>" in _empty_reason(dict(result, settings={"min_studies": 5, "merge_arcs": True}))


def test_the_single_study_path_says_why_there_was_no_steady_state_check(tmp_path, capsys, monkeypatch):
    """--steady-check asked for, no rate to score: the chain of arms had none for that case, so the run
    printed nothing and the report said "on" as the only trace, while the same settings through the page
    say why (found in review, 2026-12-22). The sentence is one constant both paths print."""
    import inspect

    from grownet import __main__ as entry
    from grownet.gui import STEADY_NO_RATES_TO_CHECK

    args = entry.build_parser().parse_args(
        ["derive", "S", "--fixture", os.devnull, "--report-rates", "--steady-check",
         "--out", str(tmp_path / "n.json")])
    assert STEADY_NO_RATES_TO_CHECK in entry._report_notes(args, {})      # the report carries it
    assert STEADY_NO_RATES_TO_CHECK not in entry._report_notes(args, {"a": {"rate": 1.0}})
    # the run itself prints it from the arm that was missing, which is the one this constant is for
    source = inspect.getsource(entry)
    assert "elif a.steady_check and not organism_rates:" in source
    assert source.count("STEADY_NO_RATES_TO_CHECK") >= 2, "the run line and the report's note"
    # and the steady-state derivation keeps its own sentence, which is a different one
    circular = entry.build_parser().parse_args(
        ["derive", "S", "--fixture", os.devnull, "--report-rates", "--steady-check",
         "--derivation", "steady", "--out", str(tmp_path / "n.json")])
    from grownet.gui import STEADY_CHECK_CIRCULAR
    assert STEADY_CHECK_CIRCULAR in entry._report_notes(circular, {})


def test_an_empty_network_from_a_plugged_in_deriver_does_not_claim_grownet_s_three_designs():
    """--deriver runs someone else's method, and the empty-network sentence told its author that their
    own method derives from pairwise co-cultures, drop-out designs and spent-medium runs, which is what
    the DEFAULT derivation reads (found in review, 2026-12-22). What a plugged-in method reads is its
    own, so the sentence names the method and stops."""
    source = inspect.getsource(entry_module())
    where = source.index('elif getattr(a, "deriver", None):')
    theirs = "\n".join(line for line in source[where:source.index("\n        else:", where)].splitlines()
                       if not line.strip().startswith("#"))      # the comment names what it must not say
    assert "derived nothing from these experiments" in theirs
    assert "pairwise" not in theirs and "drop-out" not in theirs and "spent-medium" not in theirs
    # and the default path keeps the three designs, which are the ones it does read
    default = source[source.index("else:", where):]
    assert "pairwise (two-member) co-cultures" in default


def entry_module():
    from grownet import __main__ as entry
    return entry


def test_every_setting_the_fixture_route_cannot_apply_is_in_the_list_that_refuses_it():
    """The seven flags the test above runs live are a sample, and the list they are checked against was
    hand-written: four settings were added to the command line and left out of it, and the live
    `--no-spent-medium` they include removes every arc of SMGDB00000024. Deleting any of the four leaves
    the suite green, which is what this closes (found in review, 2026-12-22).

    The question is asked of the settings themselves, from the one place that builds them: every setting
    of a run either cannot apply to records someone else derived, and is in `FIXTURE_IGNORES`, or is one
    of the four named here that act outside the derivation.
    """
    from grownet import gui
    from grownet.__main__ import FIXTURE_IGNORES, _settings_of, build_parser

    a = build_parser().parse_args(["derive", "SMGDB00000004", "--fixture", "x", "--out", "y"])
    settings = {k for k in _settings_of(a) if k in gui.DEFAULTS}
    # the four that are not about deriving: which studies to fetch and which partners to keep are refused
    # a step earlier, by the single-study guard, and the last two only add sections to the report
    acts_elsewhere = {"exclude_studies", "only_entered", "report_rates", "steady_check"}
    assert settings - acts_elsewhere == set(FIXTURE_IGNORES), (
        "a setting of a run is neither refused on the fixture route nor named as acting outside the "
        "derivation")
    # and the two settings about fetching, which this route does none of: it builds no client, so both
    # were accepted and did nothing (found in review, 2026-12-22)
    from grownet.__main__ import _fixture_flags
    from grownet.__main__ import build_parser as parser

    for flag in ("--no-cache", "--no-published"):
        a = parser().parse_args(["derive", "SMGDB00000004", "--fixture", "x", "--out", "y", flag])
        assert flag in _fixture_flags(a), flag
    # and they are not refused on a live run, which is what they are for
    live = parser().parse_args(["derive", "SMGDB00000004", "--live", "--out", "y", "--no-cache"])
    assert _fixture_flags(live) == ""
    # and each entry names a flag the parser has, so the message cannot quote one that does not exist
    flags = {f for sub in build_parser()._subparsers._group_actions for p in sub.choices.values()
             for action in p._actions for f in action.option_strings}
    assert set(FIXTURE_IGNORES.values()) <= flags, set(FIXTURE_IGNORES.values()) - flags


def test_glv_mode_says_which_settings_it_overrode_and_only_those(capsys):
    """gLV mode overrides the metric, the derivation and the spent-media setting, and a run must be told
    which. The metric announcement fired whenever the flag held its default, so `--metric growth_rate`
    was told it had been overridden when nothing was, `--metric auc` was overridden in silence, and the
    spent-media setting was never mentioned at all (found in review, 2026-12-22). Deleting the
    announcement left the suite green."""
    from grownet.__main__ import _resolve, build_parser

    def said(extra):
        a = build_parser().parse_args(["derive", "SMGDB00000004", "--glv-mode", "--fixture", "x",
                                       "--out", "y", *extra])
        _resolve(a)
        return capsys.readouterr().err

    assert "--metric auc" in said(["--metric", "auc"]), "an override of a chosen metric went unannounced"
    assert "--metric max" in said(["--metric", "max"])
    assert "--metric" not in said(["--metric", "growth_rate"]), "nothing was overridden here"
    assert "--metric" not in said([]), "the default is not a choice to override"
    # and the spent-media setting, which gLV mode also turns off
    assert "spent-media experiments off" in said([])


def test_two_outputs_of_one_run_cannot_name_one_file(tmp_path):
    """`--out m.csv --report m.csv` wrote the matrix, wrote the report over it, and said it had written
    both: the run reported two files and left one (found in review, 2026-12-22). Refused before anything
    is derived, as the growth-rate flags are, so a run never derives and then refuses to write.
    """
    from grownet.__main__ import _same_file, build_parser

    def parsed(*argv):
        return build_parser().parse_args(["derive", "--live", "SMGDB00000001", *argv])

    said = _same_file(parsed("--out", "m.csv", "--report", "m.csv"))
    assert "--out and --report name the same file, m.csv" in said and "over the first" in said
    # the same path spelled two ways is the same file
    assert _same_file(parsed("--out", str(tmp_path / "m.csv"),
                             "--report", str(tmp_path / "x" / ".." / "m.csv")))
    # a matrix writes a sidecar beside --out, and that path is taken too, named as the sidecar
    sidecar = _same_file(parsed("--out", "m.csv", "--format", "matrix", "--report", "m.about.txt"))
    assert "which is where the matrix writes the sidecar that explains it" in sidecar
    assert "--report names m.about.txt" in sidecar, sidecar
    # ... and only for a matrix: another format writes no sidecar, so the name is free
    assert _same_file(parsed("--out", "m.json", "--report", "m.about.txt")) == ""
    # the controls: different names, /dev/null twice (it takes everything), and nothing named at all
    assert _same_file(parsed("--out", "a.json", "--report", "b.txt")) == ""
    assert _same_file(parsed("--out", os.devnull, "--report", os.devnull)) == ""
    assert _same_file(parsed()) == ""


def test_the_run_itself_refuses_two_outputs_of_one_name(tmp_path, capsys):
    """... and the run consults that check: taking `_same_file` out of the chain the flags are checked in
    left every test above green while the file was still overwritten, so this one drives `main` and reads
    what it printed and what it wrote (found in the mutation pass, 2026-12-22).
    """
    from grownet.__main__ import main

    out = tmp_path / "m.csv"
    code = main(["derive", "--live", "SMGDB00000001", "--out", str(out), "--report", str(out)])
    assert code == 2
    said = capsys.readouterr().err
    assert "--out and --report name the same file" in said, said
    # refused BEFORE anything is derived: nothing was read and no file was written
    assert not out.exists()
    assert "wrote" not in said


def test_no_cache_also_leaves_the_daily_network_out(monkeypatch):
    """`--all --no-cache` read the network derived once a day, which is up to 36 hours old, so a run
    asking to read everything from mGrowthDB again served a file from the repository and looked identical
    to one without the flag (found in review, 2026-12-22). The daily network is a kept derivation, so the
    flag that drops kept answers drops it too.
    """
    from grownet import __main__ as cli
    from grownet import gui

    seen = {}

    def fake_run_query(client, species, settings, all_studies=False, published=True, **kw):
        seen["published"] = published
        raise SystemExit(7)

    monkeypatch.setattr(gui, "run_query", fake_run_query)
    for argv, expected in ((["--all"], True), (["--all", "--no-published"], False),
                           (["--all", "--no-cache"], False),
                           (["--all", "--no-cache", "--no-published"], False)):
        seen.clear()
        try:
            cli.main(["derive", "--live", *argv, "--out", os.devnull])
        except SystemExit:
            pass
        assert seen.get("published") is expected, (argv, seen)
