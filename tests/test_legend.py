"""The legend: it stays in step with the vocabulary it explains, and with the file the docs link to."""
import os
import re
from xml.etree import ElementTree as ET

import pytest

from grownet.legend import ARCS, LEFT, NOTES, TEXT_X, WIDTH, legend_page, legend_svg
from grownet.model import CAUTIONS, EFFECTS, EVIDENCE, OUTCOMES, QUALITY_FLAGS, STATUSES

SVG_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "legend.svg")
CHAR = 0.56 * 13        # a generous width per character at the 13px meaning size


def _words(svg: str) -> str:
    return " ".join(re.findall(r">([^<]*)</text>", svg))


def test_the_legend_is_well_formed_svg():
    root = ET.fromstring(legend_svg())
    assert root.tag.endswith("svg") and root.get("viewBox").startswith("0 0 ")
    assert root.get("aria-label") == "interaction network legend"
    # the name of the tool is not in the picture: species interact for many reasons, not only cross-feeding
    # (Karoline, 2026-09-27), and the tool is being renamed
    assert "grownet" not in legend_svg()


@pytest.mark.parametrize("value", [*EFFECTS, *OUTCOMES, *QUALITY_FLAGS, *CAUTIONS, *EVIDENCE, *STATUSES])
def test_every_value_a_reader_can_meet_is_explained(value):
    # a value the legend does not name is a value a reader cannot look up (as in the viewer's guard, #57)
    assert value.replace("_", " ") in _words(legend_svg()) or value in _words(legend_svg())


def test_the_legend_explains_no_caution_the_tool_cannot_emit():
    """The other direction of the test above, which checks only that every value is explained.

    `culture_level_proxy` was removed from `CAUTIONS` on 2026-12-21 and its paragraph stayed in the
    legend, and in the shipped `docs/legend.svg` the README links to, so a reader was told an arc might
    carry a caution no arc can carry and could not tell an unflagged arc from a missing flag. The names
    are read out of the legend's own note rather than listed here, so the guard cannot go stale.
    """
    note = dict(NOTES)["Shown, with a caution"]
    named = set()
    for phrase in re.findall(r"([a-z][a-z_ ()]*?): ", note):
        # the note writes "a and b (max only): ..." as well as "a: ...", and spells a name with spaces
        # where the arc spells it with underscores
        bare = re.sub(r"\([^)]*\)", " ", phrase)
        named |= {part.strip().replace(" ", "_") for part in bare.split(" and ") if part.strip()}
    assert named, "the caution note no longer names its cautions in the form this reads"
    # and any other snake_case token in the note, which is how a caution reads wherever the tool writes
    # one: the shape above sees "name: meaning" alone, and a reviewer re-introduced the removed caution
    # as one sentence of prose and passed (found in review, 2026-12-21)
    named |= {t for t in re.findall(r"\b[a-z]+(?:_[a-z]+)+\b", note)}
    # the note is about cautions, so a quality flag or an outcome named in it as one is also wrong; the
    # wider vocabulary is here only because the note names the kinds of evidence a caution refers to
    vocabulary = set(CAUTIONS) | set(QUALITY_FLAGS) | set(EVIDENCE) | set(OUTCOMES) | set(STATUSES)
    assert named <= vocabulary, sorted(named - vocabulary)
    # and it does name the cautions: every one of them, which the parametrized test covers value by value
    assert set(CAUTIONS) <= named


def test_the_legend_says_how_every_kind_of_evidence_is_drawn():
    """A reader of the legend has only its dash sentence to tell one design from another.

    It enumerated biculture and steady_state as the solid arcs and left out spent_medium, which
    `cytoscape.line_style` also draws solid: 122 of the 358 arcs of the daily network read, by the
    legend, as a direct co-culture (found in review, 2026-12-21). The kinds are taken from the style
    itself, so a kind that changes its line, or a new kind, fails here.
    """
    from grownet.cytoscape import line_style
    from grownet.model import Edge
    dashed = {kind for kind in EVIDENCE
              if line_style(Edge(source="a", target="b", effect="inhibition", strength=-1.0,
                                 evidence=(kind,), study_ids=("S",))) != "SOLID"}
    solid = set(EVIDENCE) - dashed
    sentence = next(text for pattern, _, _, _, label, text in ARCS if label == "dropout evidence")
    # WHERE in the sentence, not only that the word is in it: the sentence names the solid arcs first and
    # the dashed ones after, and a reviewer showed it could say "a spent_medium arc is drawn with the long
    # dashes above" and pass (found in review, 2026-12-21). A reader of the daily network would then read
    # 122 of its 358 arcs as the other design.
    dashes, marker, solid_half = sentence.partition("A solid arc")
    assert marker and dashes, f"the sentence no longer separates the two line styles: {sentence}"
    assert "dash" not in solid_half, ("the clause about the solid arcs talks about dashes: "
                                     f"{solid_half}")
    for kind in solid:
        assert kind in solid_half, f"{kind} is drawn solid and the legend's sentence does not say so"
        assert kind not in dashes, f"{kind} is drawn solid and the legend puts it among the dashed arcs"
    for kind in dashed:
        assert kind not in solid_half, f"{kind} is dashed and the legend calls it solid"
        assert kind in _words(legend_svg()), f"{kind} is not explained anywhere in the legend"


def test_nothing_is_drawn_outside_the_canvas():
    svg = legend_svg()
    height = int(re.search(r'viewBox="0 0 \d+ (\d+)"', svg).group(1))
    texts = [(float(x), float(y), len(t))
             for x, y, t in re.findall(r'<text x="([\d.]+)" y="([\d.]+)"[^>]*>([^<]*)</text>', svg)]
    assert texts and max(x + CHAR * n for x, _, n in texts) <= WIDTH
    assert max(y for _, y, _ in texts) <= height - 10
    assert LEFT < TEXT_X < WIDTH


def test_the_shipped_file_is_what_the_code_draws():
    # docs/legend.svg is linked from the README, so it cannot drift: regenerate it with `make legend`
    with open(SVG_FILE, encoding="utf-8") as f:
        assert f.read() == legend_svg()


def test_the_page_carries_the_drawing_and_a_way_back():
    page = legend_page("tok&1")
    assert "<svg" in page and 'href="/?token=tok&amp;1"' in page
    assert "<svg" in legend_page() and "Back to grownet" not in legend_page()


def test_every_arc_ends_in_the_same_head():
    # Karoline, 2026-09-27: uniform tips, the color carries the sign. A bar head would be a line, not a
    # path, so counting the heads catches a row that goes its own way
    svg = legend_svg()
    heads = re.findall(r'<path d="M [\d.]+ [\d.]+ l -15 -7\.5 l 0 15 z" fill="(#[0-9A-Fa-f]{6})"/>', svg)
    assert len(heads) == len(ARCS)
    assert len(set(heads)) > 1                       # they differ in color, which is the whole point


def test_the_viewer_draws_the_same_vocabulary():
    # gui/index.html, the standalone viewer, uses the legend's colors, one arrowhead for every arc (no
    # T-bar), dashes only for evidence and quality, and the genus colors of grownet.brand (2026-09-27)
    import json
    import re
    from pathlib import Path

    from grownet import brand
    page = (Path(__file__).resolve().parents[1] / "gui" / "index.html").read_text(encoding="utf-8")
    assert f"--fac:{brand.GROWTH};" in page and f"--inh:{brand.INHIBITION};" in page
    assert "M10,1 L10,11" not in page                                   # the T-bar head is gone
    assert 'inhibition:{color:()=>getVar("--inh"),dash:"",head:"inh"}' in page
    colors = json.loads(re.search(r"const GENUS_COLORS=(\[.*?\]);", page).group(1))
    assert colors == list(brand.GENUS_COLORS)


def test_the_viewer_writes_the_same_graphml_as_the_command_line(tmp_path):
    # gui/index.html's toGraphML, run with Node on a real-shaped network, gives the same graph, keys and
    # values as grownet.export.to_graphml (the viewer once wrote 9 of the 34 keys)
    import json
    import re
    import shutil
    import subprocess
    from pathlib import Path
    from xml.etree import ElementTree as ET

    import pytest

    from grownet.export import _KEYS, to_graphml
    from grownet.mgrowthdb import records_to_network
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    page = (Path(__file__).resolve().parents[1] / "gui" / "index.html").read_text(encoding="utf-8")
    assert json.loads(re.search(r"const GRAPHML_KEYS=(\[.*?\]);", page).group(1)) == [list(k) for k in _KEYS]
    js = "\n".join(re.search(pattern, page, re.S).group(0) for pattern in (
        r"function esc\(s\)\{.*?\}\n", r"function xmlClean\(s\)\{.*?\}\n", r"const GRAPHML_KEYS=\[.*?\];\n",
        # the style's columns (genus, genus_color, line_style, display_weight) and what they are computed from
        r"const flagsOf=[^\n]*\n", r"const GENUS_COLORS=[^\n]*\n", r"const GENUS_QUALIFIERS=[^\n]*\n",
        r"const cap=[^\n]*\n", r"const genusOf=.*?\};\n",
        # what an arc rests on, which the line style reads: one definition for the whole viewer, so the
        # style and the panel cannot drift apart (#367)
        r"const evidenceOf=.*?;\n", r"const restsOn=[^\n]*\n", r"const isIndirect=[^\n]*\n",
        r"const lineStyleOf=.*?\};\n",
        r"const displayWeightOf=[^\n]*\n", r"const pyFloat=[^\n]*\n",
        r"function graphmlValue\(attr,v,ty\)\{.*?\n\}\n",
        # the graph-level resolver: flat key names over a nested meta (#155 item 4)
        # the parameter list is a LOCATOR, not the requirement: pinning `(meta,nm)` broke this test when
        # the resolver started needing the whole network for the schema id, which is a parity test
        # failing on a rename rather than on a disagreement (#216)
        r"const GRAPH_META=\{.*?\};\n", r"const DISPLAY_COLUMNS_NOTE=[^\n]*\n",
        r"const SCHEMA_URL=[^\n]*\n", r"const PROJECT_URL=[^\n]*\n",
        r"function graphMeta\([^)]*\)\{.*?\}\n",
        r"function toGraphML\(net\)\{.*?\n\}\n"))
    # Every key this release added has to be carried by the fixture, or the two writers agree about
    # nothing. The test used to build its network with no `meta` at all and a record holding none of the
    # fitted fields, so each new key was skipped on both sides and the equality held vacuously: that is
    # how the viewer came to write four graph-level attributes as nothing and one as "[object Object]"
    # while this test passed (#155 item 4).
    record = {"source": "ncbi:1", "target": "ncbi:2", "source_name": "Blautia a", "target_name": "Roseburia b",
              "source_taxon_id": "1", "effect": "inhibition", "strength": -1.25, "weight": 1.25, "sd": 0.5,
              "se": 0.25, "status": "present", "quality": ["single_replicate"], "notes": ["one note", "two"],
              "cautions": ["two_replicates", "window_partial"], "experiments": ["E1", "E2"],
              "study_id": "S1", "strength_range": [-2, -0.5], "merged_arcs": 2, "n_with": 3,
              # what the integrated derivation adds, including this release's own fields
              "coefficient": -4.351e-10, "coefficient_unit": "1/(h x Cells/mL)",
              "coefficient_sd": 1.2e-10, "coefficient_n": 3,
              "coefficient_sd_from_rate_stage": 3.4e-11,
              "se_replicates": 0.2, "se_rate_stage": 0.15,
              "rate_stage_method": "bootstrap of 3 monoculture replicate(s), 200 resamples",
              "rate_stage_n": 3, "fit_r2": 0.9994, "fit_null_r2": 0.9879, "fit_condition": 227.6,
              "fit_window_share": 0.2667, "rate_mismatch_to_zero": -0.1498,
              "partner_abundance": 2.4e8, "partner_abundance_unit": "Cells/mL", "partner_abundance_n": 3,
              "metric_with": 0.52, "metric_without": 0.8, "target_capacity": 9.13e8,
              "target_capacity_unit": "Cells/mL", "target_capacity_n": 3,
              "strength_bound": -1.5, "bound_rule": "no-growth rule",
              "medium": "Wilkins-Chalgren Anaerobe Broth (WC)", "cultivation_mode": "batch",
              # the fixture is a merged arc (merged_arcs 2), so its evidence holds TWO kinds from /v7:
              # with one, the two writers' joins ("; " against " ") are the same string and the parity
              # test cannot see them disagree (#367)
              "outcome": "quantified", "metric": "integrated:two_stage",
              "evidence": ["biculture", "dropout"],
              "community": ["ncbi:1", "ncbi:2"], "p_value": 0.0042, "q_value": 0.0068,
              "significance": 2.1675, "effect_over_sd": 2.5, "n_without": 3,
              "supporting_pairs": 1, "merged_pairs": ["Blautia a -> Roseburia b"],
              # the /v5 fields: an arc's techniques, and a genus node's strains, whose ids may hold spaces,
              # so a list joined by " " could not be split back (found in review)
              "technique": "fc; qpcr", "source_identity": "genus",
              "source_merged_nodes": ["blautia a", "blautia producta 2"]}
    # and the graph-level meta the viewer was reading at the wrong depth
    meta = {"absence": {"rule": "|log2 mean| < k sd", "k": 1.0, "absent": 7},
            "hidden": {"low_quality": 2, "absent": 7},
            "statistics": {"test": "two-sided t-test of the fitted log2 strength against no effect"},
            # the run's completeness, its errors and the build commit: the two writers disagreed on all
            # three while this fixture carried none of them (found in review)
            "complete": False, "errors": ["first failure", "second failure"],
            "build": {"commit": "abc1234", "run": "1"}}
    # A SECOND arc, resting on a spent medium alone, because `collection_time` is the one field /v6 added
    # and the arc above cannot carry it: `Edge.validate` forbids a time on an arc that does not rest on a
    # supernatant. With no such arc here both writers skipped the element (`export._data` returns early on
    # None) and their equality said nothing about it (found in review, 2026-12-21).
    spent_record = {"source": "ncbi:2", "target": "ncbi:1", "source_name": "Roseburia b",
                    "target_name": "Blautia a", "effect": "facilitation", "strength": 0.75, "weight": 0.75,
                    "status": "present", "outcome": "quantified", "metric": "auc",
                    "evidence": ["spent_medium"], "collection_time": "24 h", "technique": "culture-level od",
                    "experiments": ["E3", "E4"], "study_id": "S1", "n_with": 3, "n_without": 3,
                    "metric_with": 1.4, "metric_without": 0.83,
                    "medium": "WC (+supernatant of roseburia b grown on lactose, -carbon)",
                    "cultivation_mode": "batch", "community": ["ncbi:1"]}
    net = records_to_network([record, spent_record], meta)
    doc = json.loads(net.to_json())
    script = tmp_path / "run.js"
    script.write_text(js + f"\nprocess.stdout.write(toGraphML({json.dumps(doc)}));", encoding="utf-8")
    ours = subprocess.run(["node", str(script)], capture_output=True, text=True, check=True).stdout

    def content(xml):
        root = ET.fromstring(xml)
        ns = "{http://graphml.graphdrawing.org/xmlns}"
        keys = sorted((k.get("id"), k.get("for"), k.get("attr.name"), k.get("attr.type"))
                      for k in root.iter(ns + "key"))
        data = sorted((el.tag.split("}")[1], el.get("id", ""), d.get("key"), d.text)
                      for el in root.iter() if el.tag in (ns + "graph", ns + "node", ns + "edge")
                      for d in el.findall(ns + "data"))
        return keys, data
    assert content(ours) == content(to_graphml(net))


def test_the_viewer_accepts_every_network_the_tool_writes():
    """gui/index.html once rejected every file grownet writes: its guard tested the schema id against
    `crossfeed.interaction_network` after the rename, so "unexpected schema" came out of a file the tool
    had just produced (found 2026-10-06, fixed on #141). Nothing pinned the guard, so this runs the line
    itself with Node against every id a reader may meet, including the gLV payload's, which belongs to the
    other download and must still be refused."""
    import json
    import re
    import shutil
    import subprocess
    from pathlib import Path

    import pytest

    from grownet.model import KNOWN_SCHEMAS
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    page = (Path(__file__).resolve().parents[1] / "gui" / "index.html").read_text(encoding="utf-8")
    guard = re.search(r"^.*unexpected schema.*$", page, re.M).group(0).strip()
    accept = [*KNOWN_SCHEMAS, "crossfeed.interaction_network/v0"]   # the id before the rename stays valid
    refuse = ["grownet.glv/v1", "grownet.all_result/v1", "other/v1"]
    js = ("function check(s){const d={schema:s};try{" + guard + "return 'yes';}catch(e){return 'no';}}"
          "console.log(JSON.stringify(" + json.dumps(accept + refuse) + ".map(check)));")
    got = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True,
                                    check=True).stdout)
    assert got == ["yes"] * len(accept) + ["no"] * len(refuse)


def test_the_viewer_and_the_exporter_agree_on_the_constants_they_both_write():
    """Three strings are written by both GraphML writers, so they are compared BY NAME here.

    `test_the_viewer_writes_the_same_graphml_as_the_command_line` already catches a drift, but it catches
    it as a 960-line diff of every data row. This says which constant moved, which is the difference
    between a failure you can read and one you have to bisect. The schema URL and the project URL are
    properties of the format rather than of a run, which is why both writers hold them rather than
    reading them from `meta` (#216).
    """
    import re
    from pathlib import Path

    from grownet.export import DISPLAY_COLUMNS_NOTE
    from grownet.help import REPOSITORY
    from grownet.schema import SCHEMA_DOC

    page = (Path(__file__).resolve().parents[1] / "gui" / "index.html").read_text(encoding="utf-8")

    def const(name):
        m = re.search(rf'const {name}="([^"]*)";', page)
        assert m, f"the viewer no longer defines {name}"
        return m.group(1)

    assert const("SCHEMA_URL") == SCHEMA_DOC["$id"]
    assert const("PROJECT_URL") == REPOSITORY
    assert const("DISPLAY_COLUMNS_NOTE") == DISPLAY_COLUMNS_NOTE


def test_the_censored_rows_do_not_speak_of_a_with_set_or_a_without_set_either():
    """The two rows above them were reworded for a supernatant; these were left behind.

    10 of SMGDB00000024's arcs are obligate or abolished and every one rests on a supernatant, where the
    source is in neither set, so "the target's with-set did not grow" named a set the comparison has not
    (found in review, 2026-12-22).
    """
    rows = {name: said for _, _, _, _, name, said in ARCS}
    for name in ("obligate", "abolished"):
        assert "with-set" not in rows[name] and "without-set" not in rows[name], rows[name]
        assert "left behind" in rows[name], rows[name]
    # the pair still reads as opposites: one set failed in each, and they are not the same set
    assert "without the source" in rows["obligate"] and "holds the source" in rows["abolished"]
    assert "holds the source" not in rows["obligate"]


def test_the_two_color_rows_say_what_the_two_sets_are():
    """Only the shipped-SVG snapshot held these rows, so reverting them to "with the source present" and
    regenerating the file left the suite green (found in review, 2026-12-22). The color rows are where a
    reader of a network whose arcs are partly spent-medium learns what the color means."""
    rows = {name: said for _, _, _, _, name, said in ARCS}
    for name in ("facilitation", "inhibition"):
        assert "with the source present" not in rows[name], rows[name]
    assert "the set that holds the source, or what it left behind" in rows["facilitation"]
    assert "in that set" in rows["inhibition"]
    # the pair still reads as a pair: more in that set against less in it
    assert "grows more" in rows["facilitation"] and "grows less" in rows["inhibition"]
