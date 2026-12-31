"""Derive the All network of mGrowthDB with the default settings, for the daily release asset (#96).

Run by .github/workflows/all-network.yml, which uploads the files it writes to the `all-network` release.
Usage: python packaging/publish_all.py OUT_DIR [NOTES_FILE]
Writes all_result.<format>.json (what the page and `grownet derive --all` read), all_result.json (the same as
the older format installed copies read), all_network.json and all_report.txt,
and, when given NOTES_FILE, the release description for this run, which the workflow sets on every run.
"""
import http.client
import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from grownet import model
from grownet.gui import DEFAULTS, run_query
from grownet.mgrowthdb import MGrowthDBClient
from grownet.published import FILE, MAX_AGE, RELEASE_TAG, TIMEOUT, URL, _identity, to_payload
from grownet.report import report_text

ROOT = Path(__file__).resolve().parents[1]

# What installed 0.3.x and 0.4.x copies fetch and accept: `published.fresh` there requires the network's
# schema id to equal their own, /v3, so the /v4 artifact would send every one of them to derive All live
# from mGrowthDB until upgraded, which is the load the daily file exists to prevent (Craig's agent, on
# #289). /v4 only ADDED fields, so the same artifact with those fields removed IS a /v3 document, and it is
# written under the name those copies already fetch (Karoline, 2026-10-12: "Publish both").
LEGACY = {"file": "all_result.json", "schema": "grownet.interaction_network/v3"}
LEGACY_URL = f"https://github.com/crossfeed-bio/crossfeed/releases/download/{RELEASE_TAG}/{LEGACY['file']}"
# The first format whose readers fetch a file of their own name; every one from it on is written below.
FIRST_PUBLISHED = "grownet.interaction_network/v3"


def file_for(schema: str) -> str:
    """The file a reader of `schema` fetches: the bare name for the copies before /v4, which read it, and
    `all_result.<format>.json` from /v4 on, as `published.FILE` names its own."""
    return LEGACY["file"] if schema == LEGACY["schema"] else f"all_result.{schema.rsplit('/', 1)[-1]}.json"


def older_formats(manifest: dict | None = None) -> list:
    """Every format id from `FIRST_PUBLISHED` to the one before the current, in order (the manifest lists
    them in order). A format move must not strand the copies that read the last one: at /v5 the /v4
    readers still need `all_result.v4.json`, which a single hard-coded legacy entry would have stopped
    writing (found in review)."""
    declared = manifest or json.loads((ROOT / "schema" / "format_fields.json").read_text(encoding="utf-8"))
    ids = list(declared["formats"])
    return ids[ids.index(FIRST_PUBLISHED):ids.index(declared["current"])]
# The meta keys the /v3 readers declare, 0.4.0's `schema.META_PROPERTIES` (git show v0.4.0:src/grownet/
# schema.py): a key outside it makes an installed 0.4.0's `validate` call the file suspect.
LEGACY_META = {"grownet.interaction_network/v3": {
    "tool", "tool_version", "derived_on", "derived_at", "source_db", "provisional", "absence", "statistics",
    "query", "species", "studies", "study_id", "settings", "selection", "no_growth", "filters", "hidden",
    "merge", "genus", "data", "growth_rates"},
    # this version's, for the copies that will read /v4 once the format moves on (found in review: only /v3
    # was listed, so the next move would have left /v4 copies noting the newer meta keys as suspect)
    "grownet.interaction_network/v4": {
    "tool", "tool_version", "project", "settings_not_used", "derived_on", "derived_at", "source_db",
    "provisional", "absence", "statistics", "query", "species", "studies", "errors", "complete", "study_id",
    "settings", "build", "slice", "selection", "no_growth", "filters", "hidden", "merge", "genus", "data",
    "growth_rates"},
    # /v5 (#305) adds an edge field and no meta key: the same set, for when the format moves on again
    "grownet.interaction_network/v5": {
    "tool", "tool_version", "project", "settings_not_used", "derived_on", "derived_at", "source_db",
    "provisional", "absence", "statistics", "query", "species", "studies", "errors", "complete", "study_id",
    "settings", "build", "slice", "selection", "no_growth", "filters", "hidden", "merge", "genus", "data",
    "growth_rates"},
    # /v6 (#359) adds one edge field, the collection time, and no meta key: the same set again
    "grownet.interaction_network/v6": {
    "tool", "tool_version", "project", "settings_not_used", "derived_on", "derived_at", "source_db",
    "provisional", "absence", "statistics", "query", "species", "studies", "errors", "complete", "study_id",
    "settings", "build", "slice", "selection", "no_growth", "filters", "hidden", "merge", "genus", "data",
    "growth_rates"},
    # /v7 (#367) changes what one edge field holds and adds no meta key: the same set again, this
    # version's, for when the format moves on past it
    "grownet.interaction_network/v7": {
    "tool", "tool_version", "project", "settings_not_used", "derived_on", "derived_at", "source_db",
    "provisional", "absence", "statistics", "query", "species", "studies", "errors", "complete", "study_id",
    "settings", "build", "slice", "selection", "no_growth", "filters", "hidden", "merge", "genus", "data",
    "growth_rates"}}

# The `evidence` values each format's READERS accept, from their own `model.EVIDENCE`. A reader validates
# this field against its own list and reports a value outside it as a PROBLEM, not a note, so one
# spent-medium arc in the file an installed copy fetches makes that whole file invalid to it and sends it
# to derive All live, which is the load the daily file exists to prevent. Removing a field cannot help: the
# value is in a field every one of these formats declares. So the arcs an older format cannot name are left
# out of its file, and `legacy_payload` says how many below (#359).
LEGACY_EVIDENCE = {"grownet.interaction_network/v3": ("biculture", "dropout"),
                   "grownet.interaction_network/v4": ("biculture", "dropout"),
                   # 0.6.0 reads /v5 and added steady_state in the same release (#305)
                   "grownet.interaction_network/v5": ("biculture", "dropout", "steady_state"),
                   "grownet.interaction_network/v6": ("biculture", "dropout", "steady_state",
                                                      "spent_medium"),
                   # this version's, for when the format moves on past /v7
                   "grownet.interaction_network/v7": ("biculture", "dropout", "steady_state",
                                                      "spent_medium")}


# What each older format's readers accept before they serve the file: the result format (`published.FORMAT`
# of the versions that read it: 0.3.0 and 0.4.0 both read grownet.all_result/v1) and the derivation their
# default settings ask for (0.4.0's DEFAULTS say replicate; 0.3.x checks none). A copy refuses any other
# and derives All live, so an older file that followed a move of the current format or the current default
# derivation would strand every installed copy while every check passed (found in review). 0.5.0 reads
# /v4 and asks for the same; the /v5 entry is this version's, for when the format moves on.
READERS = {"grownet.interaction_network/v3": {"format": "grownet.all_result/v1", "derivation": "replicate"},
           "grownet.interaction_network/v4": {"format": "grownet.all_result/v1", "derivation": "replicate"},
           "grownet.interaction_network/v5": {"format": "grownet.all_result/v1", "derivation": "replicate"},
           "grownet.interaction_network/v6": {"format": "grownet.all_result/v1", "derivation": "replicate"},
           # the /v7 entry is this version's, for when the format moves on again
           "grownet.interaction_network/v7": {"format": "grownet.all_result/v1", "derivation": "replicate"}}


def _drop_dangling(network: dict) -> None:
    """Drop what the left-out arcs leave behind: a node no arc reaches, a study no arc cites.

    A reader of an older format is served a network, not a record of this one. Leaving the rest in place
    gave the /v3, /v4 and /v5 files of 2026-12-21 a study declared with zero citing arcs and seven nodes
    with no edge, because every arc of SMGDB00000024 rests on a kind of evidence those readers do not
    know: in Cytoscape that is seven floating nodes, and in the file's own counts a study that contributed
    nothing a reader can see. The current format's file holds no such node and no such study, so this
    keeps the older ones in the shape their readers already expect (found in review, 2026-12-21).

    A node named by a surviving arc's `community` stays even with no edge of its own: that field holds
    node ids, and a reader that resolves them would otherwise find them gone. This runs after the fields
    that format does not declare are stripped, so a field it has no column for cannot keep a node alive:
    by then nothing in the file names it.
    """
    reached, cited = set(), set()
    for e in network.get("edges", []):
        reached |= {e.get("source"), e.get("target")}
        reached |= set(e.get("community") or ())
        # `study_ids` is the field every format from /v3 declares; a record's own `study_id` is gone by
        # here, stripped with every other field the format has no column for
        cited |= set(e.get("study_ids") or ())
    network["nodes"] = [n for n in network.get("nodes", []) if n.get("id") in reached]
    network["studies"] = [s for s in network.get("studies", []) if s.get("id") in cited]


def _nameable(edge: dict, known) -> bool:
    """Whether a format whose readers know `known` evidence values can name this arc.

    EVERY kind the arc rests on has to be one they know, not just the one `legacy_evidence` would write
    down: an arc both compared in co-culture and measured in a supernatant collapses to "biculture" for
    them, and serving it that way would tell a reader of the older file that it rests on a co-culture
    alone (#367).
    """
    values = model.as_evidence(edge.get("evidence"))
    # A kind they do not know, not a kind they would lose: an arc resting on several kinds they DO know
    # is written as the one value the pre-/v7 merge rule wrote, which is what a reader of that id saw
    # before the field became a list, and that is the compatibility this whole module is for. A review of
    # 2026-12-21 proposed leaving every multi-kind arc out instead; it would take arcs those readers have
    # always been served out of their files, so it is question 5 of the open decisions and not a change
    # made here.
    return all(v in known for v in values)


def legacy_evidence(values) -> str | None:
    """The one value a format before /v7 holds, from the list /v7 holds: the rule those files were written
    by, which is `dropout` where the arc rests on a drop-out comparison and otherwise the first kind.

    Its merge rule, read back: a merged arc took DROPOUT if any arc merged into it was a drop-out arc,
    else the first arc's value. So an older file says exactly what it said before /v7 (#367).
    """
    values = model.as_evidence(values)
    if not values:
        return None
    return "dropout" if "dropout" in values else values[0]


def left_out_for(edges, legacy_schema: str) -> list:
    """The arcs of `edges` that `legacy_schema` cannot name, so its file holds fewer than the current one.

    The publish prints the count, and the live check subtracts it before comparing the arc counts: both
    read this one rule, so a format that stops leaving arcs out, or starts, cannot pass one and fail the
    other (#359).
    """
    known = LEGACY_EVIDENCE.get(legacy_schema)
    if known is None:
        return []
    return [e for e in edges if not _nameable(e if isinstance(e, dict) else {"evidence": e.evidence}, known)]


def legacy_payload(payload: dict, legacy_schema: str = LEGACY["schema"]) -> dict:
    """`payload` as a `legacy_schema` document: every node, edge and study field that format does not
    declare is removed, read from `schema/format_fields.json`, and the identity is recomputed for it.

    Only a format that was ADDED to can be written down this way; a changed meaning cannot be removed by
    dropping a field, so the manifest's entry for the legacy id is the whole contract.

    An arc whose `evidence` that format's readers do not know is LEFT OUT, not stripped: the value sits in
    a field they all declare and they refuse the whole file over it, so there is nothing to remove but the
    arc (#359). How many is not recorded in the file: a meta key those readers do not declare is exactly
    what they note as suspect (#274), and `LEGACY_META` would strip it anyway. `left_out_for` is where the
    publish and the live check read the same number instead.
    """
    declared = json.loads((ROOT / "schema" / "format_fields.json").read_text(encoding="utf-8"))
    fields = declared["formats"][legacy_schema]
    current = declared["formats"][declared["current"]]
    for kind in ("node", "edge", "study"):
        removed = set(fields[kind]) - set(current[kind])
        if removed:
            raise ValueError(f"{legacy_schema} declares {kind} fields the current format no longer has "
                             f"({sorted(removed)}): a reader of it cannot be served by removing fields, "
                             "which is a decision about that format, not something to publish silently")
    readers = READERS.get(legacy_schema) or {}
    derivation = ((payload.get("network") or {}).get("meta") or {}).get("settings", {}) or {}
    # as the readers judge: a format other than theirs, or a derivation recorded and not theirs (they serve
    # a file that records none)
    for what, got in (("format", payload.get("format")), ("derivation", derivation.get("derivation"))):
        if got != readers.get(what) and (what == "format" or got is not None):
            raise ValueError(f"the result's {what} is {got!r} and readers of {legacy_schema} accept "
                             f"{readers.get(what)!r}: moving it is a decision about those readers, not "
                             "something to publish silently, since they would refuse the file and derive "
                             "All live")
    out = json.loads(json.dumps(payload))

    known = LEGACY_EVIDENCE.get(legacy_schema)

    def strip(network):
        if not isinstance(network, dict):
            return
        network["schema"] = legacy_schema
        for key, kind in (("nodes", "node"), ("edges", "edge"), ("studies", "study")):
            network[key] = [{k: v for k, v in item.items() if k in set(fields[kind])}
                            for item in network.get(key, [])]
        if known is not None:
            network["edges"] = [e for e in network["edges"] if _nameable(e, known)]
            _drop_dangling(network)
        # and the field itself goes back to the one value those readers' schema declares: a list where
        # they expect a string is refused by every one of them, whatever its values (#367). Only for the
        # ids that declare one value: this ran for every id in `older_formats()`, which is every id
        # before the current one, so the next move of the format would have written `all_result.v7.json`
        # with a bare string and every /v7 copy, which declares a list, would have refused it and derived
        # All live, the load this file exists to prevent (found in review, 2026-12-21).
        if model.holds_one_evidence(legacy_schema):
            for e in network["edges"]:
                if "evidence" in e:
                    e["evidence"] = legacy_evidence(e.get("evidence"))
        else:
            for e in network["edges"]:
                if e.get("evidence") is not None:
                    e["evidence"] = list(model.as_evidence(e["evidence"]))
    strip(out.get("network"))
    strip(out.get("absent"))
    # and the meta keys that format does not declare, which an installed copy's `validate` would otherwise
    # note as suspect, the very note #274 removed: read from that version's own schema module when it is
    # known, else left as they are (an undeclared meta key is a note, never a problem)
    legacy_meta = LEGACY_META.get(legacy_schema)
    for network in (out.get("network"), out.get("absent")):
        if isinstance(network, dict) and legacy_meta is not None:
            network["meta"] = {k: v for k, v in (network.get("meta") or {}).items() if k in legacy_meta}
    out.pop("identity", None)
    out["identity"] = _identity(out)
    return out

NETWORK, REPORT = "all_network.json", "all_report.txt"

# A run that keeps less than this share of the previous artifact's arcs is refused unless the run says
# the drop is meant (#236). Half is far below anything a data update has done, and far above zero. A
# derivation can collapse to nothing (the three settings #220 lists do it, and a code or API change could
# do it at the defaults), and a collapsed one published, passed `fresh`, and was served to every reader
# at the defaults until the next run.
MIN_SHARE_OF_PREVIOUS = 0.5

# GitHub serves a release asset through a redirect to its CDN, and a gateway answer from there clears on
# its own. Run 42471472131 refused a whole day's publish on ONE HTTP 504, and the floor's own advice,
# "run the workflow again", had to be carried out by hand six hours later, with every 0.3.x and 0.4.x
# copy already deriving All live. So an answer that waiting fixes is read again before it is believed.
# This takes nothing off the fail-closed floor (#275): every read failing still refuses, and a code that
# waiting does not fix, or a body that is not the artifact, still refuses on the first read. What stops
# is one unlucky read costing every installed copy a day of freshness.
WAITS_OUT = frozenset({408, 425, 429, 500, 502, 503, 504})
READS = 4
BACKOFF = 2.0


def previous_arcs(opener=urllib.request.urlopen, sleep=time.sleep) -> int | str | None:
    """How many arcs the artifact being replaced carries; None when there is none (GitHub answers 404,
    which is the first run); or, as a string, why it could not be read.

    The floor fails CLOSED on the last (Craig's agent, on #275): a timeout, a 503 or a truncated body is
    not "no previous artifact" but "cannot tell whether this run collapsed", and it used to switch the
    half check off on exactly the night it might be needed.

    An answer that waiting fixes is read up to READS times before that refusal stands. Everything else
    is answered on the FIRST read, so the retry is the transient case alone and not a blanket: a 404,
    a code that waiting does not fix, a body that parses but is not a network, a body that arrived WHOLE
    (a length was sent) and is not JSON, and a certificate that does not verify.

    A body cut short is read again in all three of the forms it arrives in, which took two reviews to
    enumerate: with a length, where `read()` raises IncompleteRead; without one, where the short bytes
    reach `json.loads`; and without one and cut inside a multi-byte character, where they reach
    `decode` instead and raise UnicodeDecodeError. The clauses below say which is which and why.
    """
    # the first run under a new format id has no file of its own yet, so it compares with the legacy file;
    # and with both deleted, which is the emergency procedure, it compares with `all_network.json`, which
    # that procedure leaves in place, rather than treating the night as a first run (found in review)
    base = URL.rsplit("/", 1)[0]
    for url in (URL, LEGACY_URL, f"{base}/{NETWORK}"):
        absent, reason = False, ""
        for read in range(1, READS + 1):
            # the length this read was promised, or None where the server sent none. Set INSIDE the `with`
            # and reset each read, because the parse clause below decides on it and a value left over from
            # a previous read would decide the wrong way.
            length = None
            try:
                with opener(url, timeout=TIMEOUT) as response:
                    raw = response.read()
                    length = (getattr(response, "headers", None) or {}).get("Content-Length")
                    doc = json.loads(raw.decode("utf-8"))
                    return len((doc.get("network") or doc)["edges"])
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    absent = True
                    break
                reason = f"GitHub answered HTTP {e.code}"
                if e.code not in WAITS_OUT:
                    return reason
            except (json.JSONDecodeError, UnicodeDecodeError) as e:
                # A PARSE FAILURE IS A SHORT READ ONLY WHERE NO LENGTH WAS SENT, and both of these are
                # parse failures (Karoline's agent, reviewing, findings 2 and 3). Two things were wrong
                # before. UnicodeDecodeError was not retried at all, so a body cut INSIDE a multi-byte
                # character refused on the first read: `all_network.json` is written with
                # `ensure_ascii=False`, so non-ASCII bytes are possible, and that error derives from
                # ValueError rather than OSError, which is how it fell through. Reproduced: one read, no
                # wait. And JSONDecodeError was retried unconditionally, so a COMPLETE 200 whose body is
                # an HTML error page was read four times over fourteen seconds before refusing anyway.
                # Reproduced: four reads, waits of 2.0, 4.0 and 8.0 seconds.
                #
                # The length tells the two apart, and it is the only thing that can. Where a length was
                # sent, a body that falls short makes `read()` itself raise IncompleteRead, which is
                # handled below; so a parse failure WITH a length means the body arrived whole and
                # simply is not the artifact, which is a format defect and waiting does not fix it.
                # Where no length was sent (chunked or close-delimited) the short bytes reach the parser,
                # and that is the transient case this retry exists for.
                reason = f"{type(e).__name__}: {e}"
                if length is not None:
                    return reason
            except (TimeoutError, http.client.IncompleteRead, OSError) as e:
                # URLError and ConnectionError are OSError. A BODY CUT SHORT TAKES TWO FORMS, and the
                # first version of this named only the second one (Karoline's agent, reviewing, who
                # reproduced it against a local socket promising 100 bytes and sending 10). When the
                # server sent a Content-Length, `read()` notices the shortfall itself and raises
                # http.client.IncompleteRead, which derives from HTTPException and NOT from OSError, so
                # it fell through to the blanket clause below and refused on the FIRST read: the one
                # transient case this function exists for. JSONDecodeError is the other form, where
                # there was no length (chunked or close-delimited) and the short bytes reach
                # json.loads. A release asset from the CDN normally carries a length, so IncompleteRead
                # is the likely one. Each of these is the network between here and the asset, so each
                # is read again.
                #
                # NARROWER THAN HTTPException ON PURPOSE, which was offered and is the author's call.
                # HTTPException would also retry a malformed status line or malformed headers. Those are
                # a broken response rather than a short one, waiting does not obviously fix them, and
                # retrying them would turn a server defect into four slow server defects behind a delay.
                # The rule this function keeps is that only an answer waiting fixes is read again.
                reason = f"{type(e).__name__}: {e}"
                # AND A CERTIFICATE THAT DOES NOT VERIFY IS NOT AN ANSWER WAITING FIXES (same review,
                # finding 3). It arrives here because URLError is an OSError, and it was read four times
                # over fourteen seconds before refusing anyway; reproduced. Retrying the same chain gives
                # the same verdict, so it answers on the first read like any other case waiting cannot
                # fix. BOTH SHAPES ARE CHECKED, which is where the first attempt at this would have gone
                # wrong: urlopen wraps it, so `URLError.reason` holds the SSLCertVerificationError, while
                # a directly raised one IS the exception and its own `.reason` is a plain string.
                wrapped = e.reason if isinstance(getattr(e, "reason", None), BaseException) else e
                if isinstance(wrapped, ssl.SSLCertVerificationError):
                    return reason
            except Exception as e:     # noqa: BLE001 - every other failure is reported, and refuses below
                return f"{type(e).__name__}: {e}"
            if read < READS:
                sleep(BACKOFF ** read)
        if not absent:
            return f"{reason}, on every one of {READS} reads"
    return None


def floor(arcs: int, previous: int | None, allow_drop: bool = False) -> list:
    """Why this run must not be published, or [] when it may (#236).

    The workflow gated on `result["errors"]` alone, so a derivation that collapsed to zero arcs published
    successfully and its release text, "Every arc cites the studies it comes from", was vacuously true.
    """
    if arcs == 0:
        return ["the derivation produced no arcs at all, which no data update explains"]
    if isinstance(previous, str) and not allow_drop:
        return [f"the artifact this run would replace could not be read ({previous}), so a collapse cannot "
                "be ruled out. If GitHub was only unreachable, run the workflow again, or by hand with "
                "allow_drop set"]
    if isinstance(previous, int) and previous and arcs < MIN_SHARE_OF_PREVIOUS * previous and not allow_drop:
        return [f"the derivation produced {arcs} arcs where the artifact it would replace has {previous}, "
                f"less than {MIN_SHARE_OF_PREVIOUS:.0%} of them. If that is meant, run the workflow by hand "
                "with allow_drop set"]
    return []


def _age(max_age) -> str:
    hours = max_age.total_seconds() / 3600
    return "less than a day old" if hours == 24 else f"less than {hours:g} hours old"


def release_notes(result: dict) -> str:
    """The release description for this run.

    It used to be written once, by `gh release create`, on the first run (2026-09-29), so editing it in the
    workflow changed nothing, and it promised "the default settings" for two files nothing checks (#236).
    Now every run sets it, it says what this run produced, and which file the freshness rule governs.
    """
    net = result["network"]
    meta = net.meta
    derivation = (meta.get("settings") or {}).get("derivation", "unknown")
    # the daily file is built from main, ahead of the version it names: say which commit, so "by grownet
    # 0.4.0" is not read as the released 0.4.0, which refuses the current file (found in review)
    commit = (meta.get("build") or {}).get("commit", "")
    # the branch the run built, which is main on a schedule and whatever was chosen on a hand run
    branch = os.environ.get("GITHUB_REF_NAME") or "main"
    built = f" as of commit {commit[:7]} of {branch}" if commit else ""
    # one line per older format, as one file is written for each: naming LEGACY alone would leave the
    # /v4 file out of the description from the move to /v5 on (found in review)
    older = "\n".join(
        f"- `{file_for(schema)}` is the same network for copies that read the older `{schema}`: the fields "
        "added since are removed and nothing else differs, so an installed copy keeps reading the daily file "
        "until it is upgraded." for schema in older_formats())
    return f"""The All network of mGrowthDB, derived with grownet's default settings by \
`.github/workflows/all-network.yml` and replaced by each run. Every run rewrites this description, so it \
describes the files below as they are now.

**This run:** {len(result['studies'])} studies, {len(net.nodes)} organisms, {len(net.edges)} arcs, derived \
at {meta.get('derived_at')} by grownet {meta.get('tool_version')}{built}, derivation `{derivation}`.

- `{FILE}` is the file grownet reads. A copy of grownet uses it only when it is {_age(MAX_AGE)}, written \
in the format and schema that copy reads, and derived by the derivation the copy's settings ask for; \
otherwise that copy derives All live from mGrowthDB.
{older}
- `{NETWORK}` and `{REPORT}` are the same network and its report, for reading. **Nothing checks these two \
against the grownet you have**: a file downloaded by hand is whatever the last run produced, so read \
`meta.tool_version`, `meta.build` (the commit), `meta.derived_at` and `meta.settings.derivation` inside \
`{NETWORK}` before comparing it with your own derivation.

Every arc cites the studies it comes from, and the report lists them with their titles and DOIs.
"""


def main(out: str, notes: str | None = None, previous=previous_arcs) -> int:
    result = run_query(MGrowthDBClient(), [], dict(DEFAULTS), all_studies=True, published=False)
    if result["errors"]:
        print("not published, the derivation had errors:", *result["errors"], sep="\n  ", file=sys.stderr)
        return 1
    net = result["network"]
    refused = floor(len(net.edges), previous(), allow_drop=os.environ.get("ALLOW_DROP") == "true")
    if refused:
        print("not published:", *refused, sep="\n  ", file=sys.stderr)
        return 1
    # which code made this file, beside `tool_version`: the daily artifact is built from main's HEAD while
    # `__version__` stays at the last release, so two artifacts a week apart can carry one version and
    # different content, and only the commit says whether the tool or mGrowthDB changed (Craig's agent,
    # on #285). `all_result.json` had it in its `identity` block; `all_network.json`, the file a reader
    # downloads by hand, had nothing.
    if os.environ.get("GITHUB_SHA"):
        net.meta["build"] = {"commit": os.environ["GITHUB_SHA"], "run": os.environ.get("GITHUB_RUN_ID", "")}
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    payload = to_payload(result)
    (folder / FILE).write_text(json.dumps(payload) + "\n", encoding="utf-8")
    older = []
    for schema in older_formats():
        (folder / file_for(schema)).write_text(json.dumps(legacy_payload(payload, schema)) + "\n",
                                               encoding="utf-8")
        # said out loud per format: a copy reading an older one is served fewer arcs than the current
        # file holds, and the run log is where that is seen on the day it starts happening (#359)
        dropped = left_out_for(payload["network"]["edges"], schema)
        if dropped:
            kinds = ", ".join(sorted({v for e in dropped for v in model.as_evidence(e["evidence"])}))
            older.append(f"{file_for(schema)}: {len(dropped)} arc(s) left out, evidence {kinds}, "
                         f"which readers of {schema} do not know")
    (folder / NETWORK).write_text(net.to_json() + "\n", encoding="utf-8")
    (folder / REPORT).write_text(report_text(result), encoding="utf-8")
    if notes:
        Path(notes).write_text(release_notes(result), encoding="utf-8")
    print(f"All: {len(result['studies'])} studies, {len(net.nodes)} nodes, {len(net.edges)} arcs, "
          f"derived at {net.meta['derived_at']}")
    if older:
        print(*older, sep="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
