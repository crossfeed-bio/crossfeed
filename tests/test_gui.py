"""The local page: rendering, the query behind it, and the server routes (a fake client, no live calls)."""
import html
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from xml.etree import ElementTree as ET

import pytest

from grownet import __version__, gui, interaction
from grownet.gui import DEFAULTS, parse_settings, render_form, render_result, run_query, serve
from grownet.mgrowthdb import MGrowthDBError


@pytest.fixture(autouse=True)
def _no_growth_rule_off(monkeypatch):
    """The fake study here predates the no-growth rule (#37): its curves check the page, not the rule."""
    monkeypatch.setattr(interaction, "NO_GROWTH_ALPHA", 0.0)
    monkeypatch.setattr(interaction, "NO_GROWTH_FACTOR", 0.0)

A = "Faecalibacterium prausnitzii A2-165"
B = "Blautia hydrogenotrophica DSM 10507"


# Two-point curves over 10 h, so the area under the curve is 5 * (v0 + v1).
CURVES = {
    ("mono A", A): [(1, 1), (1, 1.4)],     # areas 10 and 12
    ("mono B", B): [(1, 1), (1, 1.4)],
    ("co", A): [(1, 3), (1, 3.8)],         # areas 20 and 24: B doubles A, 1.0 +/- 0.26 -> facilitation
    ("co", B): [(1, 1), (1, 1.4)],         # unchanged: mean 0 -> an edge with status absent
}
TAXA = {A: 853, B: 53443}


def _experiment(name, species):
    """One experiment with two bioreplicates, each carrying a per-strain context per species."""
    return {
        "id": "E_" + name, "name": name, "cultivationMode": "batch",
        "communityStrains": [{"name": sp, "NCBId": TAXA[sp]} for sp in species],
        "bioreplicates": [{"id": f"{name}/{i}", "name": f"{name}_{i}"} for i in (0, 1)],
    }


EXPERIMENTS = [_experiment("mono A", [A]), _experiment("mono B", [B]), _experiment("co", [A, B])]


class FakeClient:
    """One study whose experiments carry measured series, the way mGrowthDB serves them."""

    study_id = "SMGDB00000001"

    def _experiment_of(self, name):
        return next(e for e in EXPERIMENTS if e["name"] == name)

    def study_experiments(self, study_id):
        if study_id != self.study_id:
            raise MGrowthDBError(f"mGrowthDB returned HTTP 404 for {study_id}", status=404)
        return EXPERIMENTS

    def get_study(self, study_id):
        if study_id != self.study_id:
            raise MGrowthDBError(f"mGrowthDB returned HTTP 404 for {study_id}", status=404)
        return {"id": study_id, "name": "fake study", "url": "http://example/study",
                "uploadedAt": "2025-06-26T13:03:03+00:00", "publishedAt": "2025-06-29T10:25:52+00:00",
                "experiments": [{"id": e["id"]} for e in EXPERIMENTS]}

    def get_experiment(self, experiment_id):
        return next(e for e in EXPERIMENTS if e["id"] == experiment_id)

    def get_bioreplicate(self, bioreplicate_id):
        name, _, index = str(bioreplicate_id).partition("/")
        experiment = self._experiment_of(name)
        return {
            "id": bioreplicate_id, "name": f"{name}_{index}", "isAverage": False,
            "measurementTimeUnits": "h",
            "measurementContexts": [
                {"id": f"{name}/{index}/{strain['name']}", "techniqueType": "qpcr",
                 "techniqueUnits": "Cells/mL", "subject": {"type": "strain", "name": strain["name"]}}
                for strain in experiment["communityStrains"]
            ],
        }

    def get_measurement_series(self, context_id):
        name, index, species = str(context_id).split("/")
        v0, v1 = CURVES[(name, species)][int(index)]
        return [(0.0, float(v0), None), (10.0, float(v1), None)]

    def search(self, strain_ncbi_ids=None, metabolite_chebi_ids=None):
        return {"studies": [self.study_id]}


def _query(entries=("Faecalibacterium prausnitzii", "Blautia hydrogenotrophica"), **settings):
    # the fake study's second arc is absent, and a file holds absences only when asked (Karoline,
    # 2026-10-03). Tests about everything else keep both arcs in view; the default is checked in
    # test_the_file_holds_what_the_page_counts.
    #
    # `derivation` is the specified comparison here, which is no longer the shipped default (Karoline,
    # 2026-10-06). This double's curves are two measurements per set, which is all that comparison
    # needs and far too few to fit a row from a time course, so the integrated default would make every
    # test in this file assert an empty network. The shipped default is exercised end to end in
    # tests/test_integrated_wiring.py against simulated curves, and the page's own setting is checked
    # there too.
    settings = {"include_absent": True, "derivation": "replicate", **settings}
    return run_query(FakeClient(), list(entries), settings)


def test_species_names_reach_a_network():
    r = _query()
    assert r["taxon_ids"] == [853, 53443]
    assert r["studies"] == ["SMGDB00000001"]
    assert r["unresolved"] == [] and r["errors"] == []
    # B facilitates A (mean log2 1.0 +/- 0.26); A leaves B unchanged (mean 0: absent at any threshold)
    status = {(e.source, e.target): (e.effect, e.status) for e in r["network"].edges}
    # nodes are strains keyed by taxon id (#23): 853 is F. prausnitzii, 53443 B. hydrogenotrophica here
    assert status == {("ncbi:53443", "ncbi:853"): ("facilitation", "present"),
                      ("ncbi:853", "ncbi:53443"): ("neutral", "absent")}


def test_taxon_ids_work_as_input():
    assert _query(entries=("853", "53443"))["taxon_ids"] == [853, 53443]


def test_unknown_species_is_reported_without_results():
    r = _query(entries=("Escherichia coli",))
    assert r["unresolved"] == ["Escherichia coli"]
    assert r["studies"] == [] and r["network"].edges == []
    page = render_result("tok", r)
    assert "Not used:" in page and "no species or strain of this name in mGrowthDB" in page
    assert "No interactions" in page


def test_absent_edges_are_kept_and_shown_apart():
    r = _query()
    assert len(r["network"].edges) == 2 and r["absence"]["absent"] == 1
    page = render_result("tok", r)
    assert "1 interaction(s)" in page
    assert "1 edge(s) below the absence threshold (k = 1)" in page and "|mean| / sd" in page


def test_only_entered_species_filters_other_pairs():
    both = _query()
    one = _query(entries=("Faecalibacterium prausnitzii",))
    assert len(both["network"].edges) == 2
    assert one["network"].edges == []                   # the partner was not entered
    rest = _query(entries=("Faecalibacterium prausnitzii",), only_entered=False)
    assert len(rest["network"].edges) == 2


def test_a_study_that_fails_is_reported_not_raised():
    r = run_query(FakeClient(), ["853"], {"conditions": "SMGDB99999999", "derivation": "replicate"})
    assert r["errors"] and "SMGDB99999999" in r["errors"][0]
    assert r["network"].edges == []


def test_form_hides_every_setting_behind_one_button():
    page = render_form("tok")
    # "<details" and not "<details>": the block renders `<details open>` when a setting is off its
    # default, so a reader is told (#250). The count is of the settings block, which is still one.
    assert page.count("<details") == 1 and "Advanced settings" in page
    head, _, tail = page.partition("<details")
    # only the two boxes and the four buttons are visible; every setting sits behind the button
    # (Karoline, 2026-10-04, after a first attempt put two of them in the bar: "this is now quite complex.
    # So how about moving both options back to advanced parameters ... and instead introduce a button
    # 'gLV mode' next to 'All'")
    assert "<select" not in head
    assert not re.findall(r'<input[^>]*name="([^"]+)"', head)
    assert 'name="metric"' in tail and 'name="spike_factor"' in tail
    # the no-growth rule's two numbers are advanced settings, shown with the rule's own defaults (#37)
    assert 'name="no_growth_alpha"' in tail and 'name="no_growth_factor"' in tail
    assert 'name="include_low_quality"' in tail and 'name="include_neutral"' not in page
    # drop-out communities are included by default, and both gLV settings are advanced settings again
    assert 'name="include_dropout" value="1" checked' in tail
    assert 'name="report_rates" value="1">' in tail            # off by default
    assert "gLV mode" in head                                   # the button that sets them both


@pytest.mark.parametrize("form, expected", [
    # an unticked checkbox is simply absent from a post
    ({}, {**DEFAULTS, "only_entered": False, "include_dropout": False, "include_spent_medium": False}),
    ({"metric": ["growth_rate"], "rate_method": ["baranyi"], "rate_window": ["7"], "spike_factor": ["50"],
      "conditions": [" S1 "], "only_entered": ["1"],
      "include_low_quality": ["1"], "include_dropout": ["1"], "no_growth_alpha": ["0.01"],
      "no_growth_factor": ["4"], "exclude_studies": [" SMGDB00000008 "], "merge_arcs": ["1"], "min_studies": ["2"],
      "merge_genera": ["1"], "technique": [" FC "]},
     {"metric": "growth_rate", "rate_method": "baranyi", "rate_window": 7, "spike_factor": 50.0, "conditions": "S1",
      "only_entered": True, "include_low_quality": True, "include_absent": False,
      "correction": "bh", "absence_threshold": 1.0, "include_dropout": True, "include_non_batch": False,
      "include_spent_medium": False,
      "no_growth_alpha": 0.01, "no_growth_factor": 4.0, "exclude_studies": "SMGDB00000008", "merge_arcs": True,
      "min_studies": 2, "merge_genera": True, "max_adjusted_p": None, "report_rates": False,
          "steady_check": False, "derivation": "replicate",
          "capacity_max_fall": DEFAULTS["capacity_max_fall"], "technique": "fc"}),
    ({"metric": ["nonsense"], "spike_factor": ["not a number"]},
     {**DEFAULTS, "only_entered": False, "include_dropout": False, "include_spent_medium": False}),
])
def test_settings_fall_back_to_defaults(form, expected):
    assert parse_settings(form) == expected


@pytest.mark.parametrize("form, expected", [
    ({"max_adjusted_p": ["0.1"]}, None),                          # a value without the tick: still off
    ({"filter_adjusted_p": ["1"], "max_adjusted_p": ["0.1"]}, 0.1),
    ({"filter_adjusted_p": ["1"], "max_adjusted_p": ["nonsense"]}, 0.05),
    ({"filter_adjusted_p": ["1"], "max_adjusted_p": ["5"]}, 0.05),  # not a probability
    ({"filter_adjusted_p": ["1"], "max_adjusted_p": ["0"]}, 0.05),
])
def test_the_adjusted_p_filter_is_off_unless_ticked_and_takes_a_probability(form, expected):
    # Karoline (2026-09-30): "an advanced option, by default off"; "Settable, 0.05 default"
    assert DEFAULTS["max_adjusted_p"] is None
    assert parse_settings(form)["max_adjusted_p"] == expected


def test_result_page_lists_arcs_and_download_links():
    page = render_result("tok", _query())
    assert "<table>" in page and "Faecalibacterium prausnitzii" in page
    # one download button with a format menu (#76)
    assert 'action="/download"' in page and '<option value="json">' in page and '<option value="graphml">' in page


def test_result_page_cites_every_study_with_its_license():
    page = render_result("tok", _query())
    assert "Sources" in page and "SMGDB00000001" in page and "fake study" in page
    assert "license: see study" in page and "supports 2 interaction(s)" in page


def test_result_page_says_the_method_is_provisional():
    page = render_result("tok", _query())
    assert "standard deviation" in page and "multiple testing" in page and "does not decide" in page
    # the replicate comparison refuses to compare across techniques, so nothing is flagged here
    assert "different techniques" not in page


# ---- the server itself ---------------------------------------------------------------------------

@pytest.fixture
def server():
    """The real handler on a free port, with the fake client; yields (url, token)."""
    import http.server

    import grownet.gui as gui

    holder = {}
    original = gui._Server

    class Capture(original):
        def __init__(self, *a, **kw):
            super().__init__(*a, **kw)
            holder["server"] = self

    gui._Server = Capture
    thread = threading.Thread(target=serve, kwargs={"open_browser": False, "client_factory": FakeClient},
                              daemon=True)
    thread.start()
    while "server" not in holder:
        time.sleep(0.01)
    gui._Server = original
    httpd = holder["server"]
    handler = httpd.RequestHandlerClass
    assert issubclass(handler, http.server.BaseHTTPRequestHandler)
    # `serve` builds a SUBCLASS of `_Handler` with its own `state`, so a test that plants a job on
    # `gui._Handler.state` never reaches the running server. The real class is here, so it is handed over
    # as an attribute of the url string's tuple rather than by guessing (found reviewing #246's test).
    gui._handler_under_test = handler
    yield f"http://127.0.0.1:{httpd.server_address[1]}", handler.token
    httpd.shutdown()


def visible(page: str) -> str:
    """The page as a reader sees it: the name carries markup in prose, so assertions on sentences use this."""
    return re.sub(r"<[^>]+>", "", page)


def _get(url):
    with urllib.request.urlopen(url, timeout=10) as r:
        return r.read().decode("utf-8")


def test_server_serves_the_form_and_runs_a_search(server):
    base, token = server
    assert "Advanced settings" in _get(f"{base}/?token={token}")
    data = urllib.parse.urlencode({"species": "Faecalibacterium prausnitzii\nBlautia hydrogenotrophica",
                                   "metric": "growthRate", "deadband": "0.25", "only_entered": "1",
                                   "derivation": "replicate"})
    with urllib.request.urlopen(f"{base}/run?token={token}", data=data.encode(), timeout=10) as r:
        page = r.read().decode("utf-8")
    assert "interaction(s)" in page and "facilitation" in page
    doc = json.loads(_get(f"{base}/download.json?token={token}"))
    # the file holds what the page counts: the absent arc is left out and reported (Karoline, 2026-10-03)
    assert [e["status"] for e in doc["edges"]] == ["present"]
    assert doc["meta"]["absence"]["k"] == 1.0 and doc["meta"]["statistics"]["tests"] == 2
    assert ET.fromstring(_get(f"{base}/download.graphml?token={token}")) is not None


def test_server_refuses_a_request_without_the_token(server):
    base, _ = server
    for url in (f"{base}/", f"{base}/download.json?token=wrong"):
        with pytest.raises(urllib.error.HTTPError) as e:
            _get(url)
        assert e.value.code == 403


def test_server_runs_all_when_both_boxes_are_empty(server):
    # it used to answer "Type at least one species"; since #300 both boxes empty is All (Karoline,
    # 2026-11-04: "perhaps the All network could be delivered when both input fields are empty")
    base, token = server
    data = urllib.parse.urlencode({"species": "  ", "derivation": "replicate"}).encode()
    with urllib.request.urlopen(f"{base}/run?token={token}", data=data, timeout=10) as r:
        page = r.read().decode("utf-8")
    assert "Type at least one species" not in page
    assert "All of mGrowthDB" in page or "Searching" in page             # a quick fake search, or its progress


def test_a_port_in_use_gives_a_plain_message_not_a_traceback():
    import socket

    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        port = taken.getsockname()[1]
        with pytest.raises(SystemExit, match=f"cannot use port {port}"):
            serve(port=port, open_browser=False)


def test_the_legend_is_reachable_from_the_page_and_needs_the_token(server):
    base, token = server
    assert 'href="/legend?token=tok"' in render_form("tok")
    assert 'href="/legend?token=tok"' in render_result("tok", _query())
    assert "Interaction network legend" in _get(f"{base}/legend?token={token}")
    with pytest.raises(urllib.error.HTTPError) as bad:
        _get(f"{base}/legend?token=wrong")
    assert bad.value.code == 403


def test_the_example_button_fills_the_box_with_species_that_work(server):
    base, token = server
    data = urllib.parse.urlencode({"species": "", "example": "1"}).encode()
    with urllib.request.urlopen(f"{base}/run?token={token}", data=data, timeout=10) as r:
        page = r.read().decode("utf-8")
    for name in gui.EXAMPLE:
        assert name in page
    assert "<textarea" in page and "interaction(s)" not in page      # the form, not a search

    # and what the button fills in is what a search takes: the fake study holds A and B under other
    # names, so the mechanism is checked with those (the real pair is checked live, see the description)
    filled = urllib.parse.urlencode({"species": f"{A}\n{B}", "only_entered": "1"}).encode()
    with urllib.request.urlopen(f"{base}/run?token={token}", data=filled, timeout=10) as r:
        assert "interaction(s)" in r.read().decode("utf-8")


def test_the_example_puts_every_setting_back_to_its_default(server):
    """The Example shows what the tool does with nothing changed, so it cannot inherit a mode.

    It used to carry the posted settings through, and the two buttons beside it set some: after gLV mode
    the example ran with drop-out communities off, and after the gLV example with that example's study
    still in the second box. Either gave an empty network and the page said nothing about why
    (Karoline, 2026-10-09).
    """
    base, token = server
    pressed = urllib.parse.urlencode({
        "species": "", "example": "1",
        # what gLV mode leaves behind, and what the gLV example leaves in the second box
        "report_rates": "1", "metric": "growth_rate", "conditions": "SMGDB00000002",
        # and an ordinary setting a user may have changed
        "absence_threshold": "3",
    }).encode()
    with urllib.request.urlopen(f"{base}/run?token={token}", data=pressed, timeout=10) as r:
        page = r.read().decode("utf-8")

    assert 'aria-pressed="false"' in page                      # gLV mode off
    assert "SMGDB00000002" not in page                         # the second box is empty again
    assert 'name="absence_threshold" type="text" size="6" value="1.0"' in page   # not the 3 posted
    assert '<option value="auc" selected' in page              # the default growth property
    assert "checked" in page.split('name="include_dropout"')[1][:90]   # drop-out communities back on
    for name in gui.EXAMPLE:
        assert name in page


def test_a_download_for_a_search_the_server_lost_is_refused_not_substituted(server):
    """It used to answer with the most recently viewed result instead: HTTP 200, the ordinary filename,
    and another search's network inside, while the page for the same job id said the search was gone.
    `KEPT_JOBS` prunes after twenty searches, so a tab left open meets it without typing anything odd
    (2026-10-10).

    Every output a reader can take away goes through the same lookup, so each is checked here.
    """
    base, token = server
    # one real search, so there IS a most recent result to be substituted
    data = urllib.parse.urlencode({"species": f"{A}\n{B}", "only_entered": "1"}).encode()
    with urllib.request.urlopen(f"{base}/run?token={token}", data=data, timeout=10) as r:
        assert "interaction(s)" in r.read().decode("utf-8")

    gone = "That search is no longer here"
    # the page already refused it; these are the routes that did not
    assert gone in _get(f"{base}/?token={token}&job=deadbeef")
    for route in ("/download?format=matrix", "/download?format=matrix_about", "/download?format=json",
                  "/download?format=graphml", "/report.txt"):
        sep = "&" if "?" in route else "?"
        page = _get(f"{base}{route}{sep}token={token}&job=deadbeef")
        assert gone in page, f"{route} answered with something for a search it does not have"
        assert "," not in page.split("\n")[0] or "<" in page, f"{route} looks like a network, not a refusal"

    # and naming no job at all still means the latest search, which is what the fallback is for
    assert gone not in _get(f"{base}/download?token={token}&format=matrix")


def test_a_search_still_running_is_not_told_to_run_again():
    """Refusing is right either way, since there is nothing to hand over, but "no longer here; run it
    again" sends a reader to repeat work already under way. `status` takes two values in `gui.py`,
    `running` and `done` (found reviewing #205, 2026-10-10)."""
    from grownet.gui import GONE, RUNNING, _Handler

    class _Probe:
        state = {"jobs": {"run1": {"status": "running"}, "done1": {"status": "done"}}}
        _gone = _Handler._gone

    probe = _Probe()
    assert probe._gone({"job": ["run1"]}, "nothing yet") == RUNNING
    assert "run it again" not in RUNNING and "still running" in RUNNING
    assert probe._gone({"job": ["done1"]}, "nothing yet") == GONE   # finished, but not the one served
    assert probe._gone({"job": ["never heard of it"]}, "nothing yet") == GONE
    assert probe._gone({}, "nothing yet") == "nothing yet"          # no job named: the plain case


def test_the_about_button_names_the_builders_as_agreed_and_links_the_repository(server):
    base, token = server
    assert f'href="/about?token={token}"' in _get(f"{base}/help?token={token}")    # on every page
    page = _get(f"{base}/about?token={token}")
    # Craig's agreed wording on #80, word for word
    # the name carries its own markup in prose (brand.in_prose), so the sentence is read as a reader sees it
    assert ("grownet was built by Karoline Faust (KU Leuven) and Craig Heilmann (Syntropa), working through "
            "their AI coding agents (Claude).") in visible(page)
    assert '<a href="https://github.com/crossfeed-bio/crossfeed">' in page and f"Version {__version__}" in page
    with pytest.raises(urllib.error.HTTPError) as bad:
        _get(f"{base}/about?token=wrong")
    assert bad.value.code == 403


def test_the_help_button_opens_a_help_page_behind_the_token(server):
    base, token = server
    assert f'href="/help?token={token}"' in _get(f"{base}/?token={token}")
    page = _get(f"{base}/help?token={token}")
    assert '<h2 class="page">Help ' in page and "Advanced settings" in page
    assert f'href="/legend?token={token}"' in page                   # the legend is reachable from help
    for name in gui.EXAMPLE:
        assert name in page
    with pytest.raises(urllib.error.HTTPError) as bad:
        _get(f"{base}/help?token=wrong")
    assert bad.value.code == 403


def test_a_species_entered_under_its_new_name_still_matches_the_study_that_uses_the_old_one():
    # taxon 411483 is "Faecalibacterium prausnitzii A2-165" in SMGDB00000004 and "Faecalibacterium
    # duncaniae A2-165" in others. Matching the entered name against the study's name dropped every edge
    # (#73); the taxon id is what holds across the renaming.
    index = {"faecalibacterium duncaniae": {853: "Faecalibacterium duncaniae A2-165"},
             "blautia hydrogenotrophica": {53443: B}}
    r = run_query(FakeClient(), ["Faecalibacterium duncaniae", "Blautia hydrogenotrophica"],
                  {"only_entered": True, "include_absent": True, "derivation": "replicate"}, index=index)
    assert r["taxon_ids"] == [853, 53443]
    assert len(r["network"].edges) == 2          # the study names the strain prausnitzii, the ids agree


def test_the_send_to_cytoscape_button_uses_the_network_already_computed(server, monkeypatch):
    base, token = server
    data = urllib.parse.urlencode({"species": "Faecalibacterium prausnitzii\nBlautia hydrogenotrophica",
                                   "only_entered": "1", "derivation": "replicate"}).encode()
    with urllib.request.urlopen(f"{base}/run?token={token}", data=data, timeout=10) as r:
        assert "Send to Cytoscape" in r.read().decode("utf-8")

    sent = {}

    def fake_send(net, **kwargs):
        sent["edges"] = len(net.edges)
        return {"suid": 7, "style": "grownet", "url": "http://127.0.0.1:1234/v1/networks/7"}

    monkeypatch.setattr(gui, "send", fake_send)
    with urllib.request.urlopen(f"{base}/cytoscape?token={token}", data=b"", timeout=10) as r:
        page = r.read().decode("utf-8")
    # one arc: the page counts one interaction, and Cytoscape gets exactly that (Karoline, 2026-10-03)
    assert "Sent to Cytoscape: network 7" in page and sent["edges"] == 1


def test_cytoscape_not_running_is_explained_on_the_page(server, monkeypatch):
    base, token = server
    data = urllib.parse.urlencode({"species": "Faecalibacterium prausnitzii", "only_entered": ""}).encode()
    urllib.request.urlopen(f"{base}/run?token={token}", data=data, timeout=10).read()

    def refuse(net, **kwargs):
        raise gui.CytoscapeError("could not reach Cytoscape on port 1234 (Connection refused). Start it")

    monkeypatch.setattr(gui, "send", refuse)
    with urllib.request.urlopen(f"{base}/cytoscape?token={token}", data=b"", timeout=10) as r:
        page = r.read().decode("utf-8")
    assert "could not reach Cytoscape on port 1234" in page and "Traceback" not in page


def test_the_page_carries_the_mark_and_a_favicon(server):
    base, token = server
    page = _get(f"{base}/?token={token}")
    assert 'rel="icon" href="data:image/svg+xml;utf8,' in page      # no extra request, no packaged file
    assert page.count("<svg") >= 1 and "aria-label=\"grownet\"" in page


def test_the_species_list_is_built_once_per_session(server, monkeypatch):
    # building the index reads every study in mGrowthDB (about 40 s live); a second search reuses it
    calls = []
    original = gui.species_index
    monkeypatch.setattr(gui, "species_index", lambda client, **kw: calls.append(1) or original(client, **kw))
    base, token = server
    for _ in range(2):
        data = urllib.parse.urlencode({"species": f"{A}\n{B}", "only_entered": "1"}).encode()
        with urllib.request.urlopen(f"{base}/run?token={token}", data=data, timeout=10) as r:
            assert "interaction(s)" in r.read().decode("utf-8")
    assert len(calls) == 1


def test_an_empty_result_names_the_step_that_found_nothing():
    # a name mGrowthDB does not hold: the page says so, instead of the explanation about study designs
    unknown = render_result("tok", _query(entries=("Escherichia coli",)))
    assert "None of the entries could be used" in unknown and "drop-out designs" not in unknown
    assert "Download network" not in unknown and "Send to Cytoscape" not in unknown   # nothing to send
    assert ">Report</summary>" in unknown and "#empty" in unknown                     # but the why is there
    r = _query()
    r["studies"], r["network"].edges = [], []
    # "no study grows them" was a negative the tool's own All run disproved, mGrowthDB's strain search
    # naming SMGDB00000024 for not one of its ten taxa (found in review, 2026-12-22)
    said = render_result("tok", r)
    assert "no study it lists for them grows them" in said
    assert "All, over every study, may still hold arcs for them" in said


def test_an_excluded_study_is_never_searched():
    # the fake search finds SMGDB00000001; excluding it leaves nothing to derive, found or named
    assert _query()["studies"] == ["SMGDB00000001"]
    assert _query(exclude_studies="smgdb00000001")["studies"] == []
    named = _query(studies="SMGDB00000001", exclude_studies="SMGDB00000001, SMGDB00000009")
    assert named["studies"] == [] and named["network"].edges == []
    assert 'name="exclude_studies"' in render_form("tok") and 'value=""' in render_form("tok")


def test_the_settings_say_what_is_absent_and_what_the_replicates_are():
    # Karoline, 2026-09-27: "absence of what?", and "a set" was not explained
    page = render_form("tok")
    assert "an interaction counts as absent (the species do not affect each other)" in page
    assert "the replicate\n  growth curves of that species in one culture condition" in page
    assert "a set " not in page


def test_an_empty_result_caused_by_a_setting_names_the_setting():
    excluded = render_result("tok", _query(exclude_studies="SMGDB00000001"))
    assert "The only studies holding these species are in Exclude these studies (SMGDB00000001)" in excluded
    partners = render_result("tok", _query(entries=("Faecalibacterium prausnitzii",)))
    assert "involves a species you did not enter" in partners and "untick Only interactions" in partners
    typo = render_result("tok", _query(entries=("Blautia hydrogenotrophca",)))
    assert "Did you mean: Blautia hydrogenotrophica?" in typo


def test_a_strain_is_named_by_its_current_name():
    # taxon 853 is "Faecalibacterium prausnitzii A2-165" in the fake study; a later study calls it duncaniae,
    # so the node and the resolved list use that name, while the old name still finds it (#24)
    from grownet.taxonomy import SpeciesIndex
    index = SpeciesIndex({"faecalibacterium prausnitzii": {853: A}, "blautia hydrogenotrophica": {53443: B}},
                         current={853: "Faecalibacterium duncaniae A2-165"})
    r = run_query(FakeClient(), ["Faecalibacterium prausnitzii", "Blautia hydrogenotrophica"],
                  {"include_absent": True, "derivation": "replicate"}, index=index)
    node = r["network"].nodes["ncbi:853"]
    assert (node.name, node.species) == ("Faecalibacterium duncaniae A2-165", "faecalibacterium duncaniae")
    assert r["resolved"][0] == ("Faecalibacterium prausnitzii", {853: "Faecalibacterium duncaniae A2-165"})
    assert len(r["network"].edges) == 2
    # merged to the genus, the pairs behind each arc name it by that name too (round 3 of the review)
    merged = run_query(FakeClient(), ["Faecalibacterium prausnitzii", "Blautia hydrogenotrophica"],
                       {"include_absent": True, "derivation": "replicate", "merge_genera": True}, index=index)
    pairs = [p for e in merged["network"].edges for p in (e.merged_pairs or ())]
    assert pairs and all("prausnitzii" not in p for p in pairs), pairs
    assert any("Faecalibacterium duncaniae" in p for p in pairs), pairs


def test_a_renamed_strain_s_rate_is_listed_by_its_current_name_on_its_genus(monkeypatch):
    """Round 4 of the review (#24): the page passes the current names to the rates too, so a genus row's
    `merged_from` names the strain as the arcs do. The double's monocultures are too short for a rate, so
    the rate stage is served as it reads them: by taxon id, under the study's name."""
    from grownet import gui
    from grownet.taxonomy import SpeciesIndex
    index = SpeciesIndex({"faecalibacterium prausnitzii": {853: A}, "blautia hydrogenotrophica": {53443: B}},
                         current={853: "Faecalibacterium duncaniae A2-165"})
    monkeypatch.setattr(gui, "growth_rates", lambda *a, **k: ({"ncbi:853": {
        "name": A, "rate": 0.4, "unit": "1/h", "n": 2, "studies": ["S1"]}}, []))
    r = run_query(FakeClient(), ["Faecalibacterium prausnitzii", "Blautia hydrogenotrophica"],
                  {"include_absent": True, "derivation": "replicate", "merge_genera": True, "report_rates": True},
                  index=index)
    organisms = r["network"].meta["growth_rates"]["organisms"]
    assert organisms["Faecalibacterium"]["merged_from"] == ["Faecalibacterium duncaniae A2-165"], organisms



def test_a_node_keyed_by_name_keeps_its_own_name_when_its_taxon_id_is_shared():
    # Audit 2026-09-28: SMGDB00000008 gives Lachnoclostridium clostridioforme 2_1_49FAA and L. symbiosum
    # WAL-14673 the same taxon id, 1506553. The derivation keys both nodes by name; renaming by the id's
    # latest name turned the symbiosum node into a second "clostridioforme", name and species key alike.
    from grownet.gui import _current_names
    from grownet.model import InteractionNetwork, Node
    net = InteractionNetwork()
    net.add_node(Node("lachnoclostridium symbiosum", name="Lachnoclostridium symbiosum WAL-14673",
                      taxon_id="1506553", species="lachnoclostridium symbiosum", identity="name"))
    net.add_node(Node("ncbi:853", name=A, taxon_id="853", species="faecalibacterium prausnitzii", identity="ncbi"))
    _current_names(net, {1506553: "Lachnoclostridium clostridioforme 2_1_49FAA",
                         853: "Faecalibacterium duncaniae A2-165"})
    kept = net.nodes["lachnoclostridium symbiosum"]
    assert (kept.name, kept.species) == ("Lachnoclostridium symbiosum WAL-14673", "lachnoclostridium symbiosum")
    assert net.nodes["ncbi:853"].name == "Faecalibacterium duncaniae A2-165"      # a taxon-keyed node still is

# ---- All, a genus entered, and the level genus arcs count at (Karoline 2026-09-28) ------------------

def test_all_ignores_the_box_and_derives_every_study_with_every_partner():
    r = run_query(FakeClient(), ["whatever is typed"],
                  {"derivation": "replicate", "only_entered": True}, all_studies=True)
    assert r["all"] and r["studies"] == ["SMGDB00000001"] and r["resolved"] == [] and r["unresolved"] == []
    assert r["network"].meta["query"] == "all" and r["network"].edges        # the study's arcs, every partner
    page = render_result("tok", r)
    assert "<h2>All of mGrowthDB</h2>" in page and "1 study" in page


def test_all_still_leaves_out_the_excluded_studies_and_says_so():
    r = run_query(FakeClient(), [], {"derivation": "replicate", "exclude_studies": "SMGDB00000001"}, all_studies=True)
    assert r["studies"] == [] and "Exclude these studies" in render_result("tok", r)


def test_the_species_box_says_what_leaving_it_empty_does_and_there_is_no_all_button(server):
    # the All button and its caption are gone since #300 (Karoline, 2026-11-04: "Remove it"): the species
    # box left empty runs All, under the second box, so the second box's warning "All reads this box"
    # (#193) has nothing left to warn about
    base, token = server
    form = _get(f"{base}/?token={token}")
    assert 'name="all"' not in form and "All derives every study" not in form and "All reads this box" not in form
    assert "Left empty,\nevery species in the media or studies of the second box is searched" in form
    # Example and the gLV example button beside it, which fills the boxes and the settings for a package
    # that simulates and runs the search (Karoline, 2026-10-07)
    assert ('<button type="submit" name="example" value="1">Example</button>\n'
            '<button type="submit" name="glv_example"') in form
    assert "gLV example fills" in form


def test_all_narrowed_by_the_second_box_does_not_claim_the_whole_database(server):
    """Pressing All with a study id left in the second box narrowed the search and still headed the result
    "All of mGrowthDB". The gLV example button fills that box and leaves it filled, so gLV example then
    All reported a network of one study as the whole database (#193). The narrowing is deliberate; the
    heading was the defect.
    Since #300 there is no All button: the species box left empty with a study in the second box is
    exactly this search, and it is what Karoline asked for."""
    base, token = server
    data = b"species=&conditions=SMGDB00000002"
    with urllib.request.urlopen(f"{base}/run?token={token}", data=data, timeout=10) as r:
        page = r.read().decode("utf-8")
    assert "Searching" not in page, "this needs the result page, not the progress page, or it proves nothing"
    assert "All of mGrowthDB" not in page
    assert "All, narrowed by the second box" in page
    assert "SMGDB00000002" in page and "Clear them to derive" in page
    # case-INSENSITIVE, and over the whole page including the report embedded in it: the first version
    # asserted "All of mGrowthDB" with a capital A, and `report.py` writes "all of mGrowthDB (every
    # study, with every partner)" in lower case, so the report contradicted the heading three lines above
    # its own conditions line and this test passed (found reviewing #242)
    assert "all of mgrowthdb" not in page.lower(), "the page or its report still claims the whole database"
    assert "All, narrowed by the second box" in page
    # the CONTAINING phrase, not the bare id: that id reaches this page from the re-rendered form field,
    # from "Studies searched:", and twice from the embedded report's settings block, so asserting the id
    # alone passed however the heading was worded
    assert "matching SMGDB00000002" in page and "Clear them to derive" in page
    # the number beside it is of the studies searched, which the second box narrows afterwards: it read as
    # the number of studies matching (found in review)
    assert re.search(r"matching SMGDB00000002, with every partner: \d+ stud(y|ies) searched", page), page
    # two entries, one holding a comma, are joined with "; " (round 22)
    data = b"species=&conditions=SMGDB00000002%0D%0AWilkins-Chalgren%2C+anaerobic"
    with urllib.request.urlopen(f"{base}/run?token={token}", data=data, timeout=10) as r:
        page = r.read().decode("utf-8")
    # in the page's own list, not only in the report embedded below it, which says the same
    assert "<li>every study matching SMGDB00000002; Wilkins-Chalgren, anaerobic" in page

    # and the OTHER control that narrows All, which the first version of this test did not cover and the
    # fix therefore did not either: Exclude these studies, which the code comment named all along
    data = b"species=&exclude_studies=SMGDB00000002"
    with urllib.request.urlopen(f"{base}/run?token={token}", data=data, timeout=10) as r:
        page = r.read().decode("utf-8")
    assert "Searching" not in page, "this needs the result page, or it proves nothing"
    assert "All of mGrowthDB" not in page
    assert "all of mgrowthdb" not in page.lower()
    assert "All, narrowed by Exclude these studies" in page
    assert "excluding SMGDB00000002" in page


def test_a_genus_entered_brings_in_all_its_species_and_is_shown_as_a_genus():
    r = _query(entries=("Faecalibacterium", "Blautia"))
    assert r["genera"] == {"Faecalibacterium": ["Faecalibacterium prausnitzii"],
                           "Blautia": ["Blautia hydrogenotrophica"]}
    assert r["taxon_ids"] == [853, 53443] and r["network"].edges             # both genera entered: the arc stays
    assert "Blautia (genus): Blautia hydrogenotrophica" in render_result("tok", r)


def test_genus_arcs_count_strain_pairs_only_when_every_entry_is_a_taxon_id():
    assert gui.support_level(["853", " txid53443 "]) == "strain"
    assert gui.support_level(["853", "Blautia hydrogenotrophica"]) == "species"
    assert gui.support_level(["Faecalibacterium prausnitzii A2-165"]) == "species"   # a name: the whole species
    assert gui.support_level([]) == "species"                                        # All


def test_merge_to_genus_from_the_page_gives_genus_nodes():
    r = _query(merge_genera=True)
    assert set(r["network"].nodes) == {"Faecalibacterium", "Blautia"}
    assert all(e.supporting_pairs == 1 for e in r["network"].edges)


def test_average_replicates_are_one_line_per_experiment_in_what_a_reader_sees():
    # Karoline (2026-09-28): 555 of all of mGrowthDB's 1972 skip lines were average replicates, one each
    from grownet.adapter import AVERAGE, condensed
    skipped = [("E1: Average(E1)", AVERAGE), ("E1: r1", "a spike"), ("E1: Average 2", AVERAGE), ("E2: avg", AVERAGE)]
    assert condensed(skipped) == [("E1", f"2 average replicate(s) left out ({AVERAGE})"), ("E1: r1", "a spike"),
                                  ("E2", f"1 average replicate(s) left out ({AVERAGE})")]


def test_only_the_latest_searches_are_kept_and_a_running_one_never_goes():
    # code review of 2026-09-28: every search stayed in memory for the life of the page
    jobs = {f"j{i}": {"status": "done"} for i in range(25)}
    jobs["j0"]["status"] = "running"
    gui.prune_jobs(jobs, keep=20)
    assert "j0" in jobs and "j1" not in jobs and "j24" in jobs and len(jobs) == 21
def test_an_unreachable_mgrowthdb_is_reported_not_read_as_an_empty_database():
    # audit step 7 (2026-09-28): with nothing listening, the species list came back empty and the page
    # said "no species or strain of this name in mGrowthDB"; a missing study (404) still ends the crawl
    from grownet.mgrowthdb import MGrowthDBClient
    from grownet.taxonomy import species_index
    down = MGrowthDBClient(base_url="http://127.0.0.1:9/api/v1", retries=1, timeout=2)
    with pytest.raises(MGrowthDBError, match="mGrowthDB could not be read"):
        species_index(down)
    assert species_index(FakeClient()).studies == ["SMGDB00000001"]     # 404s after it end the crawl


def test_a_growth_curve_that_fails_to_download_makes_the_result_incomplete():
    # audit step 7: a series that mGrowthDB fails to deliver after the retries was only one line among the
    # pairs the data did not support; the search now says at the top that its result is incomplete
    class Flaky(FakeClient):
        def get_measurement_series(self, context_id):
            if context_id.startswith("co/0/"):
                raise MGrowthDBError("mGrowthDB returned HTTP 500 for a series (server error)", status=500)
            return super().get_measurement_series(context_id)
    r = run_query(Flaky(), ["Faecalibacterium prausnitzii", "Blautia hydrogenotrophica"], {})
    assert any("could not be read from mGrowthDB" in e and "incomplete" in e for e in r["errors"])


# ---- the All network derived once a day in the grownet repository (#96) ------------------------------

def test_the_daily_all_network_is_used_when_fresh_and_the_settings_are_the_defaults(monkeypatch):
    # Karoline (2026-09-28): "For the All network, could we build it, save it in grownet's github, serve from
    # there if less than a day old", and "let's serve the All network from the grownet repository"
    import datetime
    import io

    from grownet import published
    # the defaults on both sides, which is what `published.usable` asks: the double's curves give the
    # default derivation nothing, so this network is empty, and what the test checks is the serving rule
    live = run_query(FakeClient(), [], {}, all_studies=True, published=False)
    payload = json.loads(json.dumps(published.to_payload(live)))          # as the release asset holds it
    derived = datetime.datetime.fromisoformat(payload["network"]["meta"]["derived_at"])

    def opener(url, timeout):
        assert url == published.URL
        return io.BytesIO(json.dumps(payload).encode())
    in_23_hours = published.fetch_from(opener, now=derived + datetime.timedelta(hours=23))
    assert in_23_hours["network"].edges == live["network"].edges and in_23_hours["skipped"] == live["skipped"]
    # 36 hours since 2026-10-12 (#196): a run GitHub starts late is still served, which at one day it was
    # not, on 7 of 12 measured nights; past 36 hours it derives live
    late = published.fetch_from(opener, now=derived + datetime.timedelta(hours=27, minutes=20))
    assert late is not None, "the longest measured gap between two runs must still be served"
    assert published.fetch_from(opener, now=derived + datetime.timedelta(hours=35, minutes=59)) is not None
    assert published.fetch_from(opener, now=derived + datetime.timedelta(hours=36)) is None
    assert published.MAX_AGE == datetime.timedelta(hours=36)
    # `fetch` takes the search's settings now, so the artifact's own derivation can be compared with
    # the one the reader asked for (2026-10-10)
    monkeypatch.setattr(published, "fetch",
                        lambda settings=None, why=None: published.fetch_from(
                            opener, now=derived + datetime.timedelta(hours=1), settings=settings))
    r = run_query(FakeClient(), [], {}, all_studies=True)
    assert r["published"] == payload["network"]["meta"]["derived_at"] and r["all"]
    assert "derived once a day" in render_result("tok", r)

    # the published file says how to read it, as the page does (Craig's agent, #96), in JSON and GraphML.
    # This half is read from a served network that has arcs, which the double's two-point curves give the
    # specified comparison: `usable` only serves a query at the defaults, and the default derivation fits
    # a time course, so the two halves of this rule are checked on their own terms (2026-10-06).
    from grownet.derive import PROVISIONAL
    from grownet.export import to_graphml
    with_arcs = run_query(FakeClient(), [], {"derivation": "replicate"}, all_studies=True, published=False)
    served = published.fetch_from(
        lambda url, timeout: io.BytesIO(json.dumps(published.to_payload(with_arcs)).encode()),
        now=datetime.datetime.fromisoformat(
            published.to_payload(with_arcs)["network"]["meta"]["derived_at"]) + datetime.timedelta(hours=1))
    assert served["network"].edges
    # escaped on the page: the text comes from a file downloaded from GitHub
    assert served["network"].meta["provisional"] == PROVISIONAL
    # the sentence names the tool, which carries markup in prose, so it is read as a reader sees it
    served["all"] = True
    assert PROVISIONAL in html.unescape(visible(render_result("tok", {**with_arcs, **served})))
    assert "g_provisional" in to_graphml(served["network"])
    assert "few replicates" in to_graphml(served["network"])
    # any other setting derives it live, and so does the command line's --no-published
    assert "published" not in run_query(FakeClient(), [],
                                        {"derivation": "replicate", "absence_threshold": 2.0},
                                        all_studies=True)
    assert "published" not in run_query(FakeClient(), [], {"derivation": "replicate"},
                                        all_studies=True, published=False)


def test_a_published_file_of_another_format_or_schema_is_not_used():
    import datetime

    from grownet import published
    from grownet.model import SCHEMA
    now = datetime.datetime(2026, 9, 28, 12, tzinfo=datetime.timezone.utc)
    good = {"format": published.FORMAT, "network": {"schema": SCHEMA,
                                                     "meta": {"derived_at": "2026-09-28T10:00:00+00:00"}}}
    assert published.fresh(good, now)
    assert not published.fresh({**good, "format": "grownet.all_result/v0"}, now)
    assert not published.fresh({**good, "network": {**good["network"], "schema": "other/v1"}}, now)
    # a file published before the schema id became grownet's (#102) is derived again, not read
    assert not published.fresh({**good, "network": {**good["network"],
                                                    "schema": "crossfeed.interaction_network/v0"}}, now)
    assert not published.fresh({**good, "network": {**good["network"], "meta": {}}}, now)
    # the id moved to v2 with the optional arc fields of #118, and this is the half of that which this
    # copy can test: a daily network written by 0.2.x is read as a format it does not know, so the page
    # derives live. The other half is an installed 0.2.0 doing the same with a v2 artifact, which is why
    # the id had to move at all (Craig's agent, on #121)
    assert not published.fresh({**good, "network": {**good["network"],
                                                    "schema": "grownet.interaction_network/v1"}}, now)


def test_an_unreadable_published_network_derives_live_rather_than_raising():
    """Craig's agent, on #121: `from_payload` sat outside `fetch_from`'s guard, and nothing above it had a
    handler, so a document this copy cannot build left the All button by exception instead of falling back
    to a live derivation. Any failure to read the artifact now means None, which is "derive live"."""
    import contextlib
    import datetime
    import io
    import json

    from grownet import published
    from grownet.model import SCHEMA
    now = datetime.datetime(2026, 9, 28, 12, tzinfo=datetime.timezone.utc)
    payload = {"format": published.FORMAT,
               "network": {"schema": SCHEMA, "meta": {"derived_at": "2026-09-28T10:00:00+00:00"},
                           "nodes": [], "studies": [], "edges": []},
               "skipped": [], "resolved": [], "unresolved": [], "studies": [], "errors": []}

    def opener(url, timeout=None):
        return contextlib.closing(io.BytesIO(json.dumps(payload).encode("utf-8")))

    assert published.fetch_from(opener, now=now) is not None       # a readable one is still read

    def raising(*_args, **_kwargs):
        raise TypeError("Edge.__init__() got an unexpected keyword argument 'from_the_future'")

    saved = published.from_payload
    try:
        published.from_payload = raising
        assert published.fetch_from(opener, now=now) is None
    finally:
        published.from_payload = saved


def test_the_page_offers_the_adjusted_p_filter_off_and_says_what_it_left_out():
    # Karoline (2026-09-30): the filter is "by default off", and "the help should motivate why"
    form = render_form("tok", job="j1")
    assert 'name="filter_adjusted_p" value="1">' in form
    assert 'name="max_adjusted_p" type="text" size="6" value="0.05"' in form
    assert 'href="/help?token=tok&amp;job=j1#statistics"' in form        # the why, keeping the search
    # and across which data the p-values are corrected (Karoline, 2026-09-30)
    assert ("across every comparison of this search together: all arcs of all the studies it reads"
            in " ".join(form.split()))
    live = run_query(FakeClient(), [], {"derivation": "replicate"}, all_studies=True, published=False)
    tested = [e for e in live["network"].edges if e.status == "present" and e.significance is not None]
    assert tested, "the fake studies need a tested interaction for this test"
    r = run_query(FakeClient(), [], {"derivation": "replicate", "max_adjusted_p": 1e-12},
                  all_studies=True, published=False)
    assert r["hidden"]["not_significant"] == len(tested) and r["settings"]["max_adjusted_p"] == 1e-12
    assert r["network"].meta["statistics"]["filter"]["left_out"] == len(tested)
    from grownet.report import report_text
    page = render_result("tok", r)
    assert f"Left out by the q-value filter: {len(tested)} interaction(s)" in page
    assert "With the q-value filter on" in page                           # the caution says it decides too
    assert "interactions above 1e-12 left out" in report_text(r) and "q-value filter" in report_text(r)


def test_a_result_the_filter_emptied_says_so_rather_than_blaming_the_threshold():
    from grownet.model import InteractionNetwork
    result = _query()
    result["hidden"] = {"low_quality": 0, "not_significant": 3}
    doc = result["network"].to_dict()
    absent_only = InteractionNetwork.from_dict({**doc, "edges": [{**e, "status": "absent"} for e in doc["edges"]]})
    page = render_result("tok", {**result, "network": absent_only})
    assert "<h2>No interactions pass the q-value filter</h2>" in page
    empty = render_result("tok", {**result, "network": InteractionNetwork.from_dict({**doc, "edges": []})})
    assert "The q-value filter left out the 3 interaction(s)" in empty


def test_an_empty_result_says_what_the_second_box_left_out():
    """With a medium that only some studies carry, the page says the box's part before the rest, so a
    user is not sent looking for a data problem that is really a filter (#113)."""
    from grownet.gui import _empty_reason
    result = {"settings": {**DEFAULTS, "conditions": "mucin"}, "studies": ["S1", "S2", "S3"],
              "resolved": [("x", {1: "x"})], "errors": [], "network": None, "hidden": {},
              "skipped": [("study S2", "no experiment of this study matches the media, experiments or "
                           "studies entered"),
                          ("study S3", "no experiment of this study matches the media, experiments or "
                           "studies entered"),
                          ("a pair", "no usable per-strain series")]}
    reason = _empty_reason(result)
    assert reason.startswith("The second box left out 2 of the 3 study(ies) searched")
    assert "mucin" in reason
    # with the box empty, nothing is said about it
    result["settings"] = {**DEFAULTS}
    assert "second box" not in _empty_reason(result)


def test_an_empty_all_result_speaks_of_the_studies_searched_not_of_species_typed():
    """Since #300 an empty species box runs All, so an empty network there came back as "The studies
    holding these species gave no usable comparison" with no species typed (Karoline, 2026-11-04: "please
    update the wording"). Each reason that named "these species" is checked on both kinds of search."""
    from grownet.gui import _empty_reason
    unmatched = "no experiment of this study matches the media, experiments or studies entered"

    def reason(all_search, skipped, conditions=""):
        return _empty_reason({"settings": {**DEFAULTS, "conditions": conditions}, "studies": ["S1", "S2"],
                              "resolved": [] if all_search else [("x", {1: "x"})], "all": all_search,
                              "errors": [], "network": None, "hidden": {}, "skipped": skipped})

    cases = [  # (skipped, conditions, the start of the sentence for a species search, and for All)
        ([("study S1", unmatched), ("study S2", unmatched)], "mucin",
         "No experiment of the studies holding these species matches the second box",
         "No experiment of the studies searched matches the second box"),
        ([("study S1", "only monocultures here"), ("study S2", "only monocultures here")], "",
         "The studies holding these species grew them only alone",
         "The studies searched grew their species only alone"),
        ([("a pair", "no usable per-strain series")], "",
         "The studies holding these species gave no usable comparison",
         "The studies searched gave no usable comparison"),
    ]
    for skipped, conditions, species_search, all_search in cases:
        assert species_search in reason(False, skipped, conditions)        # a species search: as before
        said = reason(True, skipped, conditions)
        assert all_search in said and "these species" not in said, said


def test_opening_the_page_without_the_token_explains_itself(server):
    """Karoline, 2026-10-04: "localhost:8791 shows an error". Opening the port by hand, or an old tab from
    a previous run, used to give a bare server error page. It still refuses, in grownet's own words."""
    import urllib.error
    import urllib.request

    from grownet.gui import render_token_page
    page = visible(render_token_page(had_token=False, port=8791))
    assert "grownet is running on this machine" in page
    assert "http://127.0.0.1:8791/?token=" in page          # where to find the real link
    assert "grownet gui" in page
    assert "from an earlier run" in visible(render_token_page(had_token=True, port=8791))

    base, token = server
    try:
        urllib.request.urlopen(f"{base}/", timeout=5)
        raise AssertionError("the page opened without a token")
    except urllib.error.HTTPError as refused:
        assert refused.code == 403                           # still refused, just not bare
        body = refused.read().decode("utf-8")
    assert "grownet is running on this machine" in visible(body)
    assert token not in body                                 # never the token itself


def _form_fields(page: str) -> dict:
    """What the page's form sends when Find interactions is pressed: each input's value, a checkbox only
    when checked, each select's selected option, each textarea's text. Buttons send nothing."""
    from html.parser import HTMLParser

    class Form(HTMLParser):
        def __init__(self):
            super().__init__()
            self.fields, self.select, self.textarea = {}, None, None

        def handle_starttag(self, tag, attrs):
            a = dict(attrs)
            if tag == "input" and a.get("name") and (a.get("type") != "checkbox" or "checked" in a):
                self.fields[a["name"]] = a.get("value", "on")
            elif tag == "select":
                self.select = a.get("name")
            elif tag == "option" and self.select and ("selected" in a or self.select not in self.fields):
                self.fields[self.select] = a.get("value", "")
            elif tag == "textarea":
                self.textarea = a.get("name")
                self.fields[self.textarea] = ""

        def handle_endtag(self, tag):
            self.select = None if tag == "select" else self.select
            self.textarea = None if tag == "textarea" else self.textarea

        def handle_data(self, data):
            if self.textarea:
                self.fields[self.textarea] += data

    form = Form()
    form.feed(page[page.index("<form"):page.index("</form>")])
    return form.fields


def test_the_glv_example_button_fills_everything_and_find_interactions_runs_it(server):
    """Karoline, 2026-11-06: "The Example button fills the input fields, but gLV example fills the fields
    and launches the search. Please change the gLV example behavior to be in line with 'Example'." So it
    fills and waits, as Example does, and Find interactions runs what it filled.

    What it fills is still everything a working package needs (Karoline, 2026-10-07: "include a gLV
    example button in the GUI that configures everything for a working gLV example"): the example's
    species in the first box, its study in the second, and every setting gLV mode sets.

    **It asserted `derivation == DEFAULTS["derivation"]` until 2026-10-10**, which is true whatever the
    default is, so it passed while the button quietly stopped being able to build a package: the default
    went back to the comparison, the button inherited it, and a comparison gives no gLV coefficient. The
    assertion is what the button has to achieve rather than what it happens to equal.

    The double here serves the fake study, not SMGDB00000002, so what this pins is the configuring; the
    package the real study gives is what the help's steps walk through.
    """
    import grownet.gui as gui
    base, token = server
    with urllib.request.urlopen(f"{base}/run?token={token}",
                                data=urllib.parse.urlencode({"glv_example": "1"}).encode(), timeout=30) as r:
        page, landed = r.read().decode("utf-8"), r.geturl()
    # filled, not searched: no job, no progress, no result, and a note saying what to press, as Example's
    assert "job=" not in landed and "Searching" not in page and 'id="result"' not in page
    assert "Press Find interactions" in page and gui.GLV_EXAMPLE_MESSAGE.split(".")[0] in page
    fields = _form_fields(page)
    assert fields["species"].split("\n") == list(gui.GLV_EXAMPLE)
    assert fields["conditions"] == gui.GLV_EXAMPLE_STUDY
    filled = gui.parse_settings({k: [v] for k, v in fields.items()})
    # every setting the mode sets, because a package needs all of them: a rate per organism, no arc that
    # may act through a third species, the comparison on a growth rate, and the form that fits the row
    for key, value in gui.glv_mode(dict(gui.DEFAULTS)).items():
        if gui.DEFAULTS[key] != value:
            assert filled[key] == value, f"the gLV example left {key} at {filled[key]!r}"
    assert filled["derivation"] == "integrated" and gui.glv_mode_on(filled) and 'aria-pressed="true"' in page

    # then Find interactions, the form as the page holds it, runs exactly that
    with urllib.request.urlopen(f"{base}/run?token={token}", data=urllib.parse.urlencode(fields).encode(),
                                timeout=30) as r:
        assert "Advanced settings" in r.read().decode("utf-8")
    said = json.loads(_get(f"{base}/download.json?token={token}"))["meta"]["settings"]
    assert said["conditions"] == gui.GLV_EXAMPLE_STUDY and gui.glv_mode_on(said)
    assert said["derivation"] == "integrated"
    report = _get(f"{base}/report.txt?token={token}")
    for name in gui.GLV_EXAMPLE:
        assert name in report


def test_the_glv_example_with_its_species_cleared_searches_every_species_of_its_study(server):
    """The gLV example fills the species and the study and waits; clear the species box and Find interactions
    searches every species in the example's study under gLV mode, the empty-species route. Each of the two
    changes was tested against a page without the other (raised in review of the set)."""
    import grownet.gui as gui
    base, token = server
    with urllib.request.urlopen(f"{base}/run?token={token}",
                                data=urllib.parse.urlencode({"glv_example": "1"}).encode(), timeout=30) as r:
        fields = _form_fields(r.read().decode("utf-8"))
    fields["species"] = ""
    with urllib.request.urlopen(f"{base}/run?token={token}", data=urllib.parse.urlencode(fields).encode(),
                                timeout=30) as r:
        page = r.read().decode("utf-8")
    assert "every study matching" in page and gui.GLV_EXAMPLE_STUDY in page
    said = json.loads(_get(f"{base}/download.json?token={token}"))["meta"]["settings"]
    assert said["conditions"] == gui.GLV_EXAMPLE_STUDY and gui.glv_mode_on(said)


def test_a_non_finite_advanced_setting_falls_back_to_its_default():
    """`nan`, `inf` and `1e999` in a settings box fall back to the default, so no output carries a token
    that is not JSON.

    `float()` accepts all three. A non-finite setting was echoed back to the form as the value in force
    and copied into `meta.settings`, where `json.dumps` writes the bare `NaN` and `Infinity`. RFC 8259
    section 6 forbids both, so R refuses the whole file, including the `/glv.json` the help page tells
    people to paste into `grownet_glv(...)`, while grownet's own `validate` accepts it, because Python's
    json module reads the specials by default. Nothing between the two caught it (#195).

    Every field that reaches `meta.settings` through `float()` is listed here, so a new one added without
    the check shows up as a missing key rather than passing quietly.
    """
    posted = {"spike_factor": ["nan"], "absence_threshold": ["inf"], "capacity_max_fall": ["1e999"],
              "no_growth_factor": ["-inf"], "no_growth_alpha": ["nan"],
              "filter_adjusted_p": ["on"], "max_adjusted_p": ["nan"]}
    assert set(posted) - {"filter_adjusted_p"} == {
        key for key in gui.DEFAULTS
        if key in ("spike_factor", "absence_threshold", "capacity_max_fall", "no_growth_factor",
                   "no_growth_alpha", "max_adjusted_p")}, "a float setting was added without this check"

    settings = gui.parse_settings(posted)
    for key in ("spike_factor", "absence_threshold", "capacity_max_fall", "no_growth_factor",
                "no_growth_alpha"):
        assert settings[key] == gui.DEFAULTS[key], key
    # `max_adjusted_p` keeps its value only when `0 < value <= 1`, which is False for nan and for inf, so
    # it already fell back before this check existed: it lands on the box's own default, not on None
    assert settings["max_adjusted_p"] == gui.ADJUSTED_P_DEFAULT

    blob = json.dumps(settings)
    assert not [token for token in ("NaN", "Infinity", "-Infinity") if token in blob]
    assert json.loads(blob, parse_constant=_no_constants) == settings     # strict: no specials at all


def _no_constants(token):
    raise AssertionError(f"meta.settings carries {token}, which is not JSON")
def test_a_token_with_a_non_ascii_character_is_refused_rather_than_dropping_the_connection(server):
    """`secrets.compare_digest` raises `TypeError` on a str holding non-ASCII, and the exception escaped
    `_authorized`, so the connection closed with no status line and the browser showed its own "site
    can't be reached" (#246). `secrets.token_urlsafe` emits "-" and "_", so any tool that autocorrects a
    double hyphen to an en dash on the way to a reader produces exactly that, and it failed worse than
    the case `_authorized` was written for (Karoline, 2026-10-04: "localhost:8791 shows an error")."""
    base, token = server
    mangled = token.replace("-", "–", 1) if "-" in token else token + "–"
    assert mangled != token, "this needs a token the substitution changes, or it proves nothing"
    for label, given in (("non-ASCII", mangled), ("wrong but ASCII", "abcdefgh")):
        try:
            with urllib.request.urlopen(f"{base}/?token={urllib.parse.quote(given)}", timeout=10) as r:
                raise AssertionError(f"{label}: expected 403, got {r.status}")
        except urllib.error.HTTPError as e:
            assert e.code == 403, label
            assert "token" in e.read().decode("utf-8", "replace").lower(), label


def test_the_rate_and_glv_routes_say_a_search_is_gone_rather_than_blaming_a_setting(server):
    """`/rates.csv`, `/glv.zip`, `/glv.json` and POST `/glv` went straight from "no rates" to "tick
    Report growth rates and run the search again", for a search that was pruned or still running with
    that box already ticked. `_gone`'s docstring states the rule: a running search "must not be told to
    run again: it is running". `/download` and `/report.txt` already called it; these four are the slow
    routes, and a gLV run with rates is the search a reader least wants to start twice (#246)."""
    base, token = server
    routes = ("/rates.csv", "/glv.zip", "/glv.json", "/download", "/report.txt")

    # A PRUNED search: every route must say it is gone
    for path in routes:
        with urllib.request.urlopen(f"{base}{path}?token={token}&job=deadbeef", timeout=10) as r:
            body = r.read().decode("utf-8", "replace")
        assert "no longer here" in body, f"{path} did not say the search is gone: {body[:120]}"
        assert "tick Report growth rates" not in body, f"{path} still blames a setting"

    # POST /glv, the FOURTH route the docstring names and which the first version never requested, so
    # removing its `_gone` call left this test green (found reviewing this change)
    post = urllib.request.Request(f"{base}/glv?token={token}&job=deadbeef",
                                  data=b"shape=zip", method="POST")
    with urllib.request.urlopen(post, timeout=10) as r:
        body = r.read().decode("utf-8", "replace")
    assert "no longer here" in body, f"POST /glv did not say the search is gone: {body[:140]}"
    assert "tick Report growth rates" not in body, "POST /glv still blames a setting"

    # And a search STILL RUNNING, which is the case `_gone`'s docstring is about and which an unknown
    # job id never reaches: it must not be told to run again, because it is running.
    import grownet.gui as gui

    jobs = gui._handler_under_test.state.setdefault("jobs", {})
    jobs["busy01"] = {"status": "running"}
    try:
        for path in routes:
            with urllib.request.urlopen(f"{base}{path}?token={token}&job=busy01", timeout=10) as r:
                body = r.read().decode("utf-8", "replace")
            assert "still running" in body, f"{path} did not say the search is running: {body[:140]}"
            assert "run it again" not in body and "run the search again" not in body, (
                f"{path} told a running search to run again")
    finally:
        jobs.pop("busy01", None)


def test_a_setting_off_its_default_is_marked_on_a_result_that_has_arcs():
    """Advanced settings was always collapsed, and the result section named a changed setting only when
    the network came out EMPTY, because `_settings_to_try` runs from `_empty_reason` alone. So the one
    case where numbers leave the page under a changed threshold was the case the page did not mark
    (#250)."""
    from grownet.gui import DEFAULTS, _result_section, render_form

    plain = render_form("tok", settings=dict(DEFAULTS))
    assert "<details open>" not in plain and "not at its default" not in plain

    one = render_form("tok", settings={**DEFAULTS, "absence_threshold": 3.0})
    assert "<details open>" in one and "1 not at its default" in one
    two = render_form("tok", settings={**DEFAULTS, "absence_threshold": 3.0, "min_studies": 2})
    assert "2 not at their default" in two

    result = _query(absence_threshold=3.0)
    assert result["network"].edges, "this needs a result WITH arcs, or it proves nothing"
    # the threshold ALONE off its default, and the threshold NAMED. `_query` forces `include_absent`,
    # which is itself off its default, so asserting the bare phrase held for `_query()` with no keyword
    # at all and said nothing about the threshold (found reviewing this change).
    result["settings"] = {**DEFAULTS, "absence_threshold": 3.0}
    section = _result_section("tok", result)
    assert "1 setting(s) are not at their default" in section
    assert "Absence threshold k = 3.0" in section, section[section.find("setting(s)"):][:140]

    result["settings"] = dict(DEFAULTS)
    assert "not at their default" not in _result_section("tok", result)


def test_the_changed_settings_line_says_on_and_off_as_the_report_does():
    """The line read "Merge parallel arcs = True", Python's word, where the report says "on" (found checking
    Merge parallel arcs on the live page, 2026-11-06; Karoline: "Yes, fix both"). It now writes each value as
    the report does: on and off, and the second box's lines joined by "; "."""
    from grownet.gui import DEFAULTS, _result_section

    result = _query()
    result["settings"] = {**DEFAULTS, "merge_arcs": True, "conditions": "SMGDB00000002\nmucin"}
    section = _result_section("tok", result)
    assert "Merge parallel arcs = on" in section and "= True" not in section
    assert "Media, experiments or studies = SMGDB00000002; mucin" in section


def test_a_merged_arc_shows_in_the_table_that_it_is_a_median_of_several():
    """The table showed a merged arc's median alone, as "-1.49", where an arc as derived shows a log2 mean
    with its sd, so nothing on the page said it was merged or over what range (found checking Merge parallel
    arcs on the live page, 2026-11-06; Karoline: "Yes, fix both"). The numbers are the live arc
    B. thetaiotaomicron -> R. intestinalis: three arcs of -1.4901, -1.3027 and -2.5939, median -1.4901."""
    from grownet.gui import _arc_rows
    from grownet.model import Edge, InteractionNetwork, Node
    net = InteractionNetwork()
    for node in ("a", "b"):
        net.add_node(Node(node, name=node.upper()))
    merged = Edge("a", "b", "inhibition", strength=-1.4901, merged_arcs=3, strength_range=(-2.5939, -1.3027))
    row = _arc_rows(net, [merged])
    # "3 merged arcs: median", not "median of 3": an obligate arc counts among them without entering it
    assert "-1.49" in row and "3 merged arcs: median, range -2.59 to -1.30" in row
    # an arc as derived is shown as before, with no word about merging
    plain = _arc_rows(net, [Edge("a", "b", "inhibition", strength=-1.49, sd=0.2)])
    assert "-1.49 &plusmn; 0.20" in plain and "merged" not in plain
    # obligate arcs count in merged_arcs and have no log2 mean: two of them merged have no ratio, no range,
    # and the count still shows (help, "What a merged arc carries")
    censored = _arc_rows(net, [Edge("a", "b", "facilitation", strength=None, outcome="obligate", merged_arcs=2)])
    assert "no ratio" in censored and "2 merged arcs" in censored and "range" not in censored


def test_the_glv_example_button_ignores_a_setting_left_in_the_form(server):
    """The button configures everything, which means it does not inherit what is already in the boxes.

    It took the posted form and applied gLV mode on top, so pressing it with an absence threshold of 9
    still in Advanced settings filled the boxes, ran, and produced no network and no package, against a
    caption promising a package that simulates (#253). The fix reads `DEFAULTS` instead. Since the button
    fills rather than runs (2026-11-06), what it filled is read off the page it returns.
    """
    import grownet.gui as gui
    base, token = server

    data = urllib.parse.urlencode({"glv_example": "1", "absence_threshold": "9",
                                   "spike_factor": "3"}).encode()
    with urllib.request.urlopen(f"{base}/run?token={token}", data=data, timeout=30) as r:
        filled = gui.parse_settings({k: [v] for k, v in _form_fields(r.read().decode("utf-8")).items()})
    assert filled["absence_threshold"] == gui.DEFAULTS["absence_threshold"], filled["absence_threshold"]
    assert filled["spike_factor"] == gui.DEFAULTS["spike_factor"], filled["spike_factor"]
    # and the settings gLV mode does set are still set, so this did not simply ignore the press
    assert filled["conditions"] == gui.GLV_EXAMPLE_STUDY
    assert filled["report_rates"] is True


def test_the_page_offers_what_the_matrix_is_beside_it(server):
    """#212, Karoline 2026-10-12: a sidecar. The page serves one file per request, so the description is
    its own entry in the format menu, and it describes the search the CSV came from."""
    import urllib.request as request
    base, token = server
    data = urllib.parse.urlencode({"species": f"{A}\n{B}", "only_entered": "1",
                                   "derivation": "replicate"}).encode()
    with request.urlopen(f"{base}/run?token={token}", data=data, timeout=10) as r:
        page = r.read().decode("utf-8")
    assert '<option value="matrix_about">' in page
    with request.urlopen(f"{base}/download?token={token}&format=matrix_about", timeout=10) as r:
        about = r.read().decode("utf-8")
        assert r.headers["Content-Type"].startswith("text/plain")
        assert "grownet_matrix.about.txt" in r.headers.get("Content-Disposition", "")
    assert "describes grownet_matrix.csv" in about and "Derivation: replicate" in about
    assert "Rows are the affected organism" in about and "SMGDB00000001" in about


def test_a_study_that_could_not_be_read_is_not_written_as_a_source_and_the_file_says_it_failed():
    """#247: a study that answered 404 went into `meta.studies`, which the schema describes as "the studies
    the search read", the run exited 0, and the file carried no trace of the failure, so `validate` passed
    it and a reader of the file alone could not tell a complete run from an incomplete one."""
    from grownet.schema import validate_document

    class OneGone(FakeClient):
        def search(self, strain_ncbi_ids=None, metabolite_chebi_ids=None):
            return {"studies": [self.study_id, "SMGDB0000002"]}       # the second answers 404
    r = run_query(OneGone(), ["Faecalibacterium prausnitzii", "Blautia hydrogenotrophica"], {})
    meta = r["network"].meta
    assert r["network"].edges, "the readable study still derives"
    assert meta["studies"] == ["SMGDB00000001"], meta["studies"]
    assert meta["complete"] is False and any("SMGDB0000002" in e for e in meta["errors"])
    notes = []
    assert validate_document(r["network"].to_dict(), notes) == []
    assert any("INCOMPLETE" in n and f"{len(meta['errors'])} error(s)" in n for n in notes), notes

    # the positive control: a complete run says so, and validate says nothing about it
    ok = run_query(FakeClient(), ["Faecalibacterium prausnitzii", "Blautia hydrogenotrophica"], {})
    assert ok["network"].meta["complete"] is True and ok["network"].meta["errors"] == []
    notes = []
    validate_document(ok["network"].to_dict(), notes)
    assert not [n for n in notes if "INCOMPLETE" in n], notes


def test_a_curve_that_could_not_be_read_marks_the_file_incomplete():
    class Flaky(FakeClient):
        def get_measurement_series(self, context_id):
            if context_id.startswith("co/0/"):
                raise MGrowthDBError("mGrowthDB returned HTTP 500 for a series (server error)", status=500)
            return super().get_measurement_series(context_id)
    r = run_query(Flaky(), ["Faecalibacterium prausnitzii", "Blautia hydrogenotrophica"], {})
    assert r["network"].meta["complete"] is False and r["network"].meta["errors"] == r["errors"]
    # the report reads them from the file, so the two cannot disagree: with the result's own list emptied,
    # the file's errors still reach the report (the input had both equal, found in review)
    from grownet.report import report_text
    errors = list(r["errors"])
    r["errors"] = []
    assert errors and all(f"error: {e}" in report_text(r) for e in errors)


def test_a_boolean_meta_key_is_checked_as_one():
    from grownet.schema import _meta_problems
    assert _meta_problems({"complete": True}) == [] and _meta_problems({"complete": False}) == []
    assert _meta_problems({"complete": "no"}) == ["meta.complete must be boolean, not str"]
    # and a boolean is still refused where it is not declared one
    assert _meta_problems({"query": True}) == ["meta.query must be string, not bool"]


def test_every_declared_meta_type_is_one_validate_can_check():
    """Craig's agent, on #276: `{"type": "integer"}` made validate raise KeyError. The module refuses to
    import with such a declaration; shown by loading the module's own source with one planted (the first
    version of this test only re-checked its own assertion, found in review)."""
    import types
    from pathlib import Path

    import pytest

    import grownet.schema as schema
    source = Path(schema.__file__).read_text()
    planted = source.replace("META_PROPERTIES = {",
                             'META_PROPERTIES = {"arcs": {"type": "integer", "description": ""},', 1)
    assert planted != source
    def load(text):
        module = types.ModuleType("grownet._schema_probe")
        module.__package__, module.__file__ = "grownet", schema.__file__
        exec(compile(text, schema.__file__, "exec"), module.__dict__)
    with pytest.raises(AssertionError, match="integer"):
        load(planted)
    load(source)                       # the control: the module as shipped imports


def test_a_read_that_fails_while_reading_growth_rates_marks_the_file_incomplete(monkeypatch):
    """#247's gap, found in review: the file was marked complete before the rate stage ran, so a read that
    failed there left `complete` true, exit 0, and organisms that looked as if they had no measurable rate."""
    from grownet import gui
    from grownet.adapter import UNREAD
    monkeypatch.setattr(gui, "growth_rates",
                        lambda *a, **k: ({}, [("mono B: rep 1", f"{UNREAD} its series: HTTP 500")]))
    r = run_query(FakeClient(), [A, B], {"report_rates": True})
    meta = r["network"].meta
    assert meta["complete"] is False and any("while reading growth rates" in e for e in meta["errors"])
    assert any("while reading growth rates" in e for e in r["errors"]), "the page and the exit code read these"
    assert any(e.startswith("1 study(ies), replicate(s) or growth curve(s)") for e in meta["errors"]), \
        "a failed study is counted with the replicates and curves (round 3 of the review)"
    # and a rate stage that read everything leaves the run complete
    monkeypatch.setattr(gui, "growth_rates", lambda *a, **k: ({}, []))
    assert run_query(FakeClient(), [A, B], {"report_rates": True})["network"].meta["complete"] is True


def test_a_study_unreadable_while_reading_rates_marks_the_run_incomplete(monkeypatch):
    """Round 2 of the review: the rate stage worded a whole study it could not read as "could not be read",
    which `adapter.unread` does not see, so the run stayed complete with exit 0."""
    from grownet import derive
    from grownet.mgrowthdb import MGrowthDBError

    class Unreadable(FakeClient):
        reading_rates = False

        def get_study(self, study_id):
            if self.reading_rates:
                raise MGrowthDBError("mGrowthDB returned HTTP 503", status=503)
            return super().get_study(study_id)
    client = Unreadable()
    real = derive.growth_rates

    def rates_with_outage(*a, **k):
        client.reading_rates = True
        return real(*a, **k)
    monkeypatch.setattr(gui_module(), "growth_rates", rates_with_outage)
    r = run_query(client, [A, B], {"report_rates": True})
    assert r["network"].meta["complete"] is False and r["errors"], r["errors"]


def gui_module():
    from grownet import gui
    return gui


def test_the_arcs_below_the_threshold_carry_the_current_names(monkeypatch):
    """Round 2 of the review: the absent network was not renamed to the current names, so one organism had
    two names in one report (#24); nothing tested it."""
    from grownet import gui
    real = gui._current_names

    def marking(net, current):
        real(net, current)
        for nid, node in list(net.nodes.items()):
            net.nodes[nid] = __import__("dataclasses").replace(node, name=f"{node.name} (current)")
    monkeypatch.setattr(gui, "_current_names", marking)
    r = run_query(FakeClient(), [A, B], {})
    assert r["absent"] is not None and r["absent"].nodes
    assert all(n.name.endswith("(current)") for n in r["absent"].nodes.values())


def test_the_report_reads_errors_from_a_result_saved_before_247():
    """A result from before #247 carries its errors only in the result; the report still prints them."""
    from grownet.report import report_text
    r = run_query(FakeClient(), [A, B], {})
    r["network"].meta.pop("errors", None)
    r["errors"] = ["S9: HTTP 404"]
    assert "error: S9: HTTP 404" in report_text(r)


def test_the_page_gives_a_known_reason_for_no_rate():
    """Round 12 of the review: a genus left without a rate because its strains' rates are in different time
    units was said to have no monoculture read and no rate from its curves, both false."""
    from grownet import gui
    from grownet.model import InteractionNetwork
    net = InteractionNetwork()
    net.meta["growth_rates"] = {"without_a_rate": ["Blautia", "Roseburia"],
                                "why_without_a_rate": {"Blautia": "its strains' growth rates are in different "
                                                                  "time units (Blautia a 1/h; Blautia b 1/d)"}}
    import html as html_module
    html = html_module.unescape(gui._without_a_rate({"network": net}))
    assert "No growth rate for Blautia: its strains' growth rates are in different time units" in html
    assert "No monoculture growth rate for Roseburia:" in html and "for Blautia, " not in html
    # every organism with its reason known: the page still says it (round 13 of the review)
    net.meta["growth_rates"]["without_a_rate"] = ["Blautia"]
    alone = html_module.unescape(gui._without_a_rate({"network": net}))
    assert alone.startswith("<p class=\"hint\">No growth rate for Blautia:") and "monoculture" not in alone
    # and the reason is escaped as page text
    net.meta["growth_rates"]["why_without_a_rate"] = {"Blautia": "rates in <1/h> and <1/d>"}
    assert "&lt;1/h&gt;" in gui._without_a_rate({"network": net})
    # and so is the name, which can hold anything a study wrote
    net.meta["growth_rates"].update(without_a_rate=["B & <c>"], why_without_a_rate={"B & <c>": "why"})
    assert "No growth rate for B &amp; &lt;c&gt;: why" in gui._without_a_rate({"network": net})


def test_the_factor_unread_at_alpha_0_is_not_blamed_on_the_derivation():
    """Round 24 of the review: at alpha 0 with nothing censored, the page said the no-growth factor is NOT
    read by the replicate derivation, which does read it at any other alpha. It now says this run did not
    read it, and why."""
    from grownet.gui import render_result
    page = render_result("tok", _query(no_growth_alpha=0.0))
    assert "NOT read by the replicate derivation" not in page
    assert "No-growth factor is not read in this run: alpha 0 switches the no-growth test off" in page
    assert "not read in this run" not in render_result("tok", _query(no_growth_alpha=0.05))


def test_an_untouched_form_leaves_the_no_growth_rule_at_its_default():
    """Round 24 of the review: the form shows the no-growth rule's defaults, 0.05 and 1.5, and an untouched
    form sent them back as chosen values, so every search said they were not at their default, opened
    Advanced settings, and recorded 0.05 and 1.5 where the command line records the default (None)."""
    from grownet import interaction
    from grownet.gui import parse_settings
    form = {"no_growth_alpha": [str(interaction.NO_GROWTH_ALPHA)],
            "no_growth_factor": [str(interaction.NO_GROWTH_FACTOR)]}
    settings = parse_settings(form)
    assert settings.get("no_growth_alpha") is None and settings.get("no_growth_factor") is None
    # a value other than the default is kept
    changed = parse_settings({"no_growth_alpha": ["0.01"], "no_growth_factor": ["2"]})
    assert changed["no_growth_alpha"] == 0.01 and changed["no_growth_factor"] == 2.0


def test_the_table_says_which_replicate_count_is_which_set():
    """The header carried "with / without", which is a co-culture's design and false of a supernatant.

    Naming the pair "the two sets" instead left the page with an ordered pair and nothing anywhere saying
    which number is which, while the report names them per design (found in review, 2026-12-22). What
    replaced it, "with the source / without", then asserted of all 120 spent-medium rows under it what
    each row denies (found in review the same day), so the header points at the row and claims nothing.
    """
    from grownet.gui import HEADER, _arc_rows
    from grownet.model import Edge, InteractionNetwork, Node
    net = InteractionNetwork()
    for node in ("a", "b"):
        net.add_node(Node(node, name=node.upper()))

    def row(**kw):
        return _arc_rows(net, [Edge("a", "b", "inhibition", strength=-1.0, n_with=1, n_without=3, **kw)])

    assert "the two sets (each row names them)" in HEADER
    assert "with the source / without" not in HEADER, "false of every spent-medium row under it"
    assert "1 in the spent medium / 3 in the plain medium" in row(evidence=("spent_medium",))
    assert "1 with the source / 3 without it" in row(evidence=("biculture",))
    assert "1 with the source / 3 without it" in row(evidence=("dropout",))
    mixed = row(evidence=("biculture", "spent_medium"), merged_arcs=2)
    assert "1 with or in the spent medium / 3 without or in the plain medium" in mixed
    # A count that was never computed reads as missing, not as zero and not as a blank cell, which is
    # how every other column of the row does it: 10 of SMGDB00000024's 89 merged rows read " in the
    # spent medium /  in the plain medium" (found in review, 2026-12-22)
    from grownet.gui import MISSING
    none = _arc_rows(net, [Edge("a", "b", "inhibition", strength=-1.0, evidence=("biculture",))])
    assert none.count("with the source") == 1
    assert none.count(MISSING) == 4, "the two counts too, where a blank read as an oversight"
    assert "<td> with the source" not in none, "no blank where a number belongs"


def test_a_spent_medium_arc_carries_its_own_pill_in_the_table():
    """The row says which design made the number, as the report's line does: without it the page's two
    replicate counts and its strength read as a co-culture's (found in review, 2026-12-22)."""
    from grownet.gui import _arc_rows
    from grownet.model import Edge, InteractionNetwork, Node
    net = InteractionNetwork()
    for node in ("a", "b"):
        net.add_node(Node(node, name=node.upper()))
    spent = _arc_rows(net, [Edge("a", "b", "inhibition", strength=-1.0, evidence=("spent_medium",))])
    assert "spent medium: the source was not in the vessel" in spent
    mixed = _arc_rows(net, [Edge("a", "b", "inhibition", strength=-1.0,
                                 evidence=("biculture", "spent_medium"), merged_arcs=2)])
    assert "spent medium: the source was not in the vessel" in mixed
    plain = _arc_rows(net, [Edge("a", "b", "inhibition", strength=-1.0, evidence=("biculture",))])
    assert "not in the vessel" not in plain


def test_the_all_heading_says_when_the_technique_setting_narrowed_the_run():
    """The page's heading is "All of mGrowthDB" only when nothing narrowed the run, and Technique does
    narrow it: `--technique plates` keeps curves measured by plates and drops every replicate with none,
    taking the live All network from 42 organisms and 356 arcs to 4 and 15, under a heading claiming the
    whole database (found in review, 2026-12-22). The second box and Exclude these studies were already
    named there; this is the third control with the same effect."""
    from grownet.gui import _result_section
    from grownet.model import InteractionNetwork
    result = {"network": InteractionNetwork(), "all": True, "studies": ["S1", "S2"], "resolved": [],
              "unresolved": [], "skipped": [], "errors": [], "edges": [],
              "settings": {"technique": "plates"}}
    page = _result_section("t", result)
    assert "All, narrowed by Technique" in page and "All of mGrowthDB" not in page
    assert "every study measured by plates, with every partner" in page
    # with two controls both are named, in the page's own order
    both = _result_section("t", dict(result, settings={"technique": "plates", "conditions": "mucin"}))
    assert "All, narrowed by the second box and Technique" in both
    assert "measured by plates and matching mucin" in both
    # and with none the plain heading stands, or this test would pass on a page that never says it
    assert "All of mGrowthDB" in _result_section("t", dict(result, settings={}))


def test_the_page_names_the_arcs_a_sign_conflict_kept_out_of_a_cell():
    """The sentence beside the download explained the whole gap between arcs and cells as arcs of one pair
    merging by their median. Of the live 17-arc gap, 3 merged and 14 are in sign-conflict pairs, which the
    grid refuses to merge and leaves at 0 -- the opposite of the reason given (found in review,
    2026-12-22)."""
    from grownet.mgrowthdb import records_to_network

    net = records_to_network([
        {"source": "a", "target": "b", "source_name": "Aaa aaa", "target_name": "Bbb bbb",
         "effect": "inhibition", "strength": -1.0, "weight": 1.0, "status": "present",
         "outcome": "quantified", "metric": "auc", "evidence": ["biculture"], "study_id": "S1"},
        {"source": "a", "target": "b", "source_name": "Aaa aaa", "target_name": "Bbb bbb",
         "effect": "facilitation", "strength": 2.0, "weight": 2.0, "status": "present",
         "outcome": "quantified", "metric": "auc", "evidence": ["biculture"], "study_id": "S2"}])
    page = render_result("tok", {"network": net, "entries": [], "settings": {}, "resolved": [],
                                 "studies": [], "skipped": [], "errors": [], "unresolved": [],
                                 "taxon_ids": {}, "suggestions": {}, "reasons": {}, "hidden": {},
                                 "absence": {}})
    assert "2 arc(s) are in 1 pair(s) whose arcs disagree in sign, so they were not merged and the cell "\
           "holds 0" in " ".join(page.split())


def test_the_min_studies_hint_depends_on_whether_anything_is_merged():
    """It was a fixed string: with Merge arcs already on it asserted "with nothing merged every arc counts
    as 1" and prescribed ticking Merge arcs, a remedy the reader had applied, two clauses after the
    correct lead sentence said the opposite (found in review, 2026-12-22)."""
    off = gui._settings_to_try({**gui.DEFAULTS, "min_studies": 40})
    assert "tick Merge arcs" in off and "with nothing merged" in off
    on = gui._settings_to_try({**gui.DEFAULTS, "min_studies": 40, "merge_arcs": True})
    assert "tick Merge arcs" not in on and "with nothing merged" not in on
    assert "no merged arc rests on that many studies" in on, on
    # and the command line says the same thing without a checkbox in it
    said = gui._settings_to_try({**gui.DEFAULTS, "min_studies": 40}, command_line=True)
    assert "add --merge-arcs" in said and "<strong>" not in said


def test_the_page_refuses_a_no_growth_alpha_above_one_as_the_command_line_does():
    """An alpha is a significance level, so at most 1, which the command line refuses by name. The page
    took 5, ran the t-test at it (354 arcs against 356, 67 censored against 76) and recorded 5.0 as the
    level it ran at, while `max_adjusted_p` three lines below is bounded in exactly that way -- the defect
    of #250, fixed on one route and live on the other (found in review, 2026-12-22)."""
    def alpha(entered):
        return gui.parse_settings({"entries": ["x"], "no_growth_alpha": [entered]})["no_growth_alpha"]

    unchanged = gui.parse_settings({"entries": ["x"]})["no_growth_alpha"]
    assert alpha("5") == unchanged, "an alpha above 1 falls back to the rule's own level"
    assert alpha("0.01") == 0.01
    assert alpha("1") == 1.0
    # 0 switches the rule off, which is the documented way, and is not above 1
    assert alpha("0") in (0.0, unchanged)
