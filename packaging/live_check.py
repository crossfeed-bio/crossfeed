"""Properties of what grownet derives from the REAL mGrowthDB, checked on a schedule (#237).

Every other check in this project is closed over the repository: the gate reads source text, the suite is
offline by design (`tests/conftest.py`), the release check compares version strings. So nothing verified
that what the tool derives from the live corpus has the shape and the arithmetic its own documentation
promises, while every claim the artifacts make is about that corpus.

This checks PROPERTIES rather than numbers, so it does not go stale when mGrowthDB gains data: no arc
count and no rate is asserted, only what must hold of any arc the tool writes.

  1. every arc carries the fields its evidence and outcome promise;
  2. the arithmetic between fields holds, under the derivation that made the arc;
  3. the network validates against the shipped schema, with no undeclared key and no incomplete run;
  4. it is not empty, and every study an arc cites is in the network with something to cite.

Usage: python packaging/live_check.py [OUT_DIR]
  Reads the file the all-network workflow just derived and published (published.FILE), so the
  default derivation is checked on the whole corpus without a second derivation, and derives one study in
  gLV mode, which the daily file does not exercise. Exits 1 and names every violation, and exits 2
  when the gLV-mode study could not be read from mGrowthDB, which says nothing about the properties.
"""
import json
import math
import sys
from collections import Counter
from pathlib import Path

from grownet.published import FILE, from_payload

sys.path.insert(0, str(Path(__file__).resolve().parent))   # publish_all, beside this file
from grownet.schema import validate_document

# strength, weight, sd and effect_over_sd are written rounded to 4 decimals; the coefficient is not rounded.
# ROUNDED is a whole unit in the last place, the slack for an identity between two rounded values;
# HALF_UNIT is the most rounding moves one value, which the per-arc bound below propagates.
ROUNDED = 1e-4
HALF_UNIT = 5e-5
EXACT = 1e-9
CENSORED = ("obligate", "abolished")


# When a check of effect_over_sd is said to be loose: when the rounding bound reaches k, the absence
# threshold the ratio exists to be compared with, so rounding alone could carry an arc across the boundary
# it decides (Craig's agent on #281, 2026-10-13: "tie it to `k` rather than to a tenth"; a tenth of the
# value did not refer to that decision, and does not tighten when k does). Such an arc is still checked,
# since the exact bound never flags a correctly rounded arc and a gross error still shows, and the check
# says on how many arcs it was loose (applying the floor as a skip lost errors it caught, found in review).
# Without a k in the network's meta, the derivation's default is the boundary.
from grownet.derive import ABSENCE_THRESHOLD  # noqa: E402


def ratio_tolerance(strength: float, sd: float) -> float | None:
    """How far |strength| / sd recomputed from the file may sit from its effect_over_sd, or None where there
    is no ratio to recompute (sd at or below the rounding). The exact bound: rounding can push the true
    ratio to the corner (|s| + U) / (sd - U), which exceeds the first-order U/sd + |s| U/sd^2 by
    sd / (sd - U), and is short by half at sd 1e-4 (Craig's agent's correction on #281); plus the ratio's
    own half unit."""
    if sd is None or sd <= HALF_UNIT:
        return None
    return HALF_UNIT * (sd + abs(strength)) / (sd * (sd - HALF_UNIT)) + HALF_UNIT


def _k_of(net, k=None):
    """The absence threshold to judge a network's arcs by: the one given (a parent network's, for the part
    below the threshold, whose meta carries none), else the network's own, else the default."""
    if k is not None:
        return k
    own = ((net.meta or {}).get("absence") or {}).get("k")
    return own if own is not None else ABSENCE_THRESHOLD


def ratio_coverage(net, k=None) -> tuple:
    """(loose, not checked): the arcs whose effect_over_sd check allows as much as k, the absence threshold,
    and those carrying one with no sd above the rounding to recompute it from."""
    k = _k_of(net, k)
    loose = unchecked = 0
    for e in net.edges:
        if e.strength is None or e.effect_over_sd is None or e.sd is None:
            continue
        tolerance = ratio_tolerance(e.strength, e.sd)
        if tolerance is None:
            unchecked += 1
        elif tolerance >= k:
            loose += 1
    return loose, unchecked


def coverage_note(*nets, k=None) -> str:
    """What the effect_over_sd check could not hold tightly, for the summary line; empty when nothing. `k`
    is the threshold to judge them by when a network does not carry its own (the part below it)."""
    loose = unchecked = 0
    for net in nets:
        if net is not None:
            a, b = ratio_coverage(net, None if ((net.meta or {}).get("absence") or {}).get("k") is not None else k)
            loose, unchecked = loose + a, unchecked + b
    parts = ([f"effect_over_sd checked only loosely on {loose} arc(s), where rounding allows a change as large "
              "as k, the absence threshold"] if loose else []) + \
            ([f"effect_over_sd not checked on {unchecked} arc(s) with no sd above the rounding"] if unchecked else [])
    return "".join(f"; {p}" for p in parts)


def _have(e, *names):
    return [n for n in names if getattr(e, n) in (None, "", ())]


def _key(e) -> tuple:
    """One arc, as `sparse` names it: its two organisms and the experiments it was compared in."""
    return (e.source, e.target, tuple(e.experiments))


def _needs_partner_abundance(e) -> bool:
    # `in`, not `==`: from /v7 `evidence` is a LIST, so `== "biculture"` is false for every arc and this
    # check would pass everything in silence. Both sides of the merge of 2027-01-01 wrote this condition,
    # main as this helper against the old single value and the spent-medium stack inline against the list;
    # keeping main's line alone is what would have switched the check off (caught merging, 2027-01-01).
    return "biculture" in e.evidence and e.status != "absent" and e.outcome not in CENSORED


# A partner abundance is the partner's mean level over the window the target's growth rate was fitted in,
# and easylinear's window of h points needs h + 1 positive time points. A curve with fewer has no window,
# so the arc has no partner abundance and the derivation says why in its notes, not on the arc. That first
# happened on 2026-12-18, when SMGDB00000032 arrived with every curve measured at 0, 24, 48 and 72 h, and
# this check then failed on all 40 of its quantified arcs. Such an arc is allowed to lack one, but only
# after its curves are read back from mGrowthDB and the target's is too sparse in every co-culture
# replicate: the published file cannot say why a field is empty, so the check measures it.
def too_sparse_for_a_rate_window(replicates, source: str, target: str, window: int) -> bool:
    """Whether `target` has fewer than `window` + 1 positive time points in every replicate that holds both
    organisms. False when no replicate holds both, since then nothing was shown."""
    co = [r for r in replicates if r.curve(source) is not None and r.curve(target) is not None]
    return bool(co) and all(sum(v > 0 for v in r.curve(target).values) < window + 1 for r in co)


def sparse_arcs(net, load) -> tuple:
    """(keys, unread): the arcs lacking a partner abundance whose target curves are too sparse for a rate
    window, and {key: why} for those whose curves could not be read. `load(experiment_id)` gives an
    experiment's replicates. Only easylinear's window is known here, so under another rate method no arc
    is excused."""
    settings = net.meta.get("settings") or {}
    if (settings.get("rate_method") or "easylinear") != "easylinear":
        return set(), {}
    from grownet.rates import DEFAULT_WINDOW
    window = settings.get("rate_window") or DEFAULT_WINDOW
    names = {nid: node.name or nid for nid, node in net.nodes.items()}
    loaded, keys, unread = {}, set(), {}
    for e in net.edges:
        if not _needs_partner_abundance(e) or e.partner_abundance is not None:
            continue
        replicates = []
        try:
            for experiment in e.experiments:
                if experiment not in loaded:
                    loaded[experiment] = load(experiment)
                replicates += loaded[experiment]
        except Exception as err:   # noqa: BLE001 - named on the arc, which then stays a violation
            unread[_key(e)] = f"{type(err).__name__}: {err}"
            continue
        if too_sparse_for_a_rate_window(replicates, names.get(e.source, e.source),
                                        names.get(e.target, e.target), window):
            keys.add(_key(e))
    return keys, unread


def _live_loader():
    """Each experiment's replicates, read from mGrowthDB as the derivation reads them."""
    from grownet.adapter import replicates_for_experiment
    from grownet.mgrowthdb import MGrowthDBClient
    client = MGrowthDBClient(cache_dir=None)
    return lambda experiment: replicates_for_experiment(client, client.get_experiment(experiment))[0]


def arc_problems(e, derivation: str, k: float | None = None, names: dict | None = None,
                 sparse=frozenset()) -> list:
    """What is wrong with one arc, as sentences naming it; [] when nothing is. An arc in `sparse` may lack
    its partner abundance (see `too_sparse_for_a_rate_window`)."""
    names = names or {}
    where = (f"{names.get(e.source, e.source)} -> {names.get(e.target, e.target)} "
             f"({'; '.join(e.evidence)}, {e.outcome}, {e.medium or e.condition})")
    out = []
    # `technique` from /v5 on: every arc says how its target was measured, "unrecorded" where mGrowthDB
    # names nothing, so an empty one is a writer that forgot it (found in review)
    missing = _have(e, "study_ids", "metric", "experiments", "evidence", "technique")
    if not (e.medium or e.condition):
        missing.append("medium or condition")
    if e.outcome in CENSORED:
        if e.strength is not None:
            out.append(f"{where}: a {e.outcome} arc has no ratio, and carries strength {e.strength}")
        # the bound itself may be absent, when the rule bounds nothing away from zero; the rule never is
        missing += _have(e, "bound_rule")
    else:
        missing += _have(e, "strength", "metric_with", "metric_without", "n_with", "n_without")
        # an arc with no spread is undetermined (status None) and has no test; any other has one
        if e.status is not None:
            missing += _have(e, "sd", "q_value", "p_value")
    if _needs_partner_abundance(e) and _key(e) not in sparse:
        missing += _have(e, "partner_abundance")
    if missing:
        out.append(f"{where}: missing {', '.join(sorted(set(missing)))}")

    # WHAT IS SPECIFIC TO A SPENT-MEDIUM ARC (#361). The donor is not in the vessel, which is what this
    # design is, and two things follow that no general rule here states. The first acceptance check of
    # that issue, that such an arc is not asked for a partner abundance, needs no rule: the rule above
    # keys on `biculture`, which a spent arc's evidence does not hold. It needed a TEST, because it held
    # by the wording of an unrelated rule and nothing said so.
    if "spent_medium" in e.evidence:
        if e.coefficient is not None:
            # a coefficient is an effect per unit of the partner's abundance, so an arc with no partner in
            # the vessel cannot carry one. This passed before: the coefficient arm below runs only where
            # the derivation is `integrated` AND a partner abundance is present, so such an arc skipped it
            out.append(f"{where}: a spent-medium arc carries coefficient {e.coefficient:.6g}, and the "
                       "donor whose effect it would measure was never in the vessel")
        if e.source in (e.community or ()):
            # either the evidence or the community is wrong, and every number on the arc was read as a
            # comparison it is not
            out.append(f"{where}: the donor is in the vessel, so this is not a spent-medium design")

    s = e.strength
    if s is not None:
        if e.weight is not None and abs(e.weight - abs(s)) > ROUNDED:
            out.append(f"{where}: weight {e.weight} is not |strength| {abs(s)}")
        if s and e.effect != ("facilitation" if s > 0 else "inhibition"):
            out.append(f"{where}: effect {e.effect} disagrees with the sign of strength {s}")
        ratio = abs(s) / e.sd if e.sd else None
        # recomputed from two values the file already rounded, so the honest tolerance is what that
        # rounding allows for THIS arc (`ratio_tolerance`). A fixed tolerance sat three times above today's
        # worst residual (3.7e-3 at sd 0.21) and the residual grows as 1/sd^2, so a smaller sd would have
        # made it cry wolf or be loosened past use (Craig's agent, on #281). Exact, so it is applied to every
        # arc with a ratio, and the summary says where it was loose (`coverage_note`).
        tolerance = ratio_tolerance(s, e.sd) if e.sd is not None else None
        if ratio is not None and e.effect_over_sd is not None and tolerance is not None and \
                abs(e.effect_over_sd - ratio) > tolerance:
            out.append(f"{where}: effect_over_sd {e.effect_over_sd} is not |strength| / sd {ratio:.6g}")
        if k is not None and e.sd and e.status in ("present", "absent"):
            below = abs(s) < k * e.sd
            if (e.status == "absent") != below and abs(abs(s) - k * e.sd) > ROUNDED:
                out.append(f"{where}: status {e.status} with |strength| {abs(s)} against k * sd {k * e.sd:.6g}")
        mw, mwo = e.metric_with, e.metric_without
        if derivation == "replicate" and mw and mwo and mw > 0 and mwo > 0 and abs(s - math.log2(mw / mwo)) > ROUNDED:
            out.append(f"{where}: strength {s} is not log2(metric_with / metric_without) {math.log2(mw / mwo):.6g}")
    if e.q_value is not None and e.significance is not None and e.q_value > 0:
        if abs(e.significance - (-math.log10(e.q_value))) > 1e-3 * max(1, e.significance):
            out.append(f"{where}: significance {e.significance} is not -log10(q_value) {-math.log10(e.q_value):.6g}")
    if e.coefficient is not None:
        mw, mwo, x = e.metric_with, e.metric_without, e.partner_abundance
        if not e.coefficient_unit:
            out.append(f"{where}: a coefficient with no unit")
        if derivation == "integrated" and None not in (mw, mwo) and x:
            want = (mw - mwo) / x
            if abs(e.coefficient - want) > EXACT * max(abs(want), abs(e.coefficient)):
                out.append(f"{where}: coefficient {e.coefficient:.6g} is not (metric_with - metric_without) / "
                           f"partner_abundance {want:.6g}")
    return out


def network_problems(net, label: str, k=None, sparse=frozenset()) -> list:
    """Properties 3 and 4, and every arc's, for one derived network. `k` is the absence threshold to check
    its arcs' status against when its meta carries none: the published part below the threshold has
    `absence: null`, so its arcs, the ones the threshold defines, were never checked against it (Craig's
    agent on #281, 2026-10-13)."""
    meta = net.meta
    derivation = (meta.get("settings") or {}).get("derivation", "")
    k = (meta.get("absence") or {}).get("k") if k is None else k
    out = []
    if not net.edges:
        out.append(f"{label}: no arcs at all")
    names = {nid: node.name or nid for nid, node in net.nodes.items()}
    # a genus node stands for strains, and from /v5 on says which (found in review)
    out += [f"{label}: genus node {nid} lists no strain in merged_nodes" for nid, node in net.nodes.items()
            if node.identity == "genus" and not node.merged_nodes]
    for e in net.edges:
        out += [f"{label}: {p}" for p in arc_problems(e, derivation, k, names, sparse)]
        # EVERY ARC LEADS TO A NODE. Asked for by #361 about the donor of a spent-medium arc, which is the
        # one organism of that design never in the vessel and so the endpoint a writer can leave out of
        # the nodes; written for every arc because it costs nothing. Measured over the live network
        # (2027-01-01): all 460 arcs have both endpoints among the 42 nodes.
        for role, nid in (("source", e.source), ("target", e.target)):
            if nid not in net.nodes:
                out.append(f"{label}: {e.source} -> {e.target} has a {role}, {nid}, that is "
                           "not a node of this network")
        for sid in e.study_ids:
            study = net.studies.get(sid)
            if study is None:
                out.append(f"{label}: {e.source} -> {e.target} cites {sid}, which the network does not list")
            elif not (study.citation or study.url):
                out.append(f"{label}: study {sid} has nothing to cite")
    notes = []
    problems = validate_document(net.to_dict(), notes)
    out += [f"{label}: invalid: {p}" for p in problems]
    out += [f"{label}: validate says: {n}" for n in notes if "does not declare" in n or "INCOMPLETE" in n]
    if meta.get("complete") is False:
        out.append(f"{label}: the run could not read everything: {meta.get('errors')}")
    return out


def check_published(out_dir: str, load=None) -> tuple:
    """(problems, what was checked, what could not be checked) for the file the workflow just wrote.
    `load(experiment_id)` reads an experiment's replicates, from mGrowthDB unless given, and only for arcs
    that lack a partner abundance.

    The third part exists because an arc whose curves mGrowthDB would not serve is NOT a broken property.
    Those arcs went into `problems`, so an outage made this exit 1 and the workflow open an issue saying an
    arc broke a property -- the very confusion `main` already avoids for the study it reads live, and now
    on a path that runs daily, since every published All since 12-17 has had arcs with no partner
    abundance (found in review, 2026-12-29). `main` reports them as could-not-run instead.
    """
    payload = json.loads((Path(out_dir) / FILE).read_text(encoding="utf-8"))
    result = from_payload(payload)
    net = result["network"]
    sparse, unread = set(), {}
    if any(_needs_partner_abundance(e) and e.partner_abundance is None for e in net.edges):
        sparse, unread = sparse_arcs(net, load or _live_loader())
    # an arc whose curves could not be read is excused from the violation AND reported as could-not-run:
    # leaving it in `problems` was the whole bug, since an unexcused missing partner abundance is itself a
    # violation, so an outage exited 1 either way and the workflow opened an issue saying an arc broke a
    # property. This check cannot tell whether such an arc is excused, and says so rather than guessing in
    # either direction (found in review, 2026-12-29).
    problems = network_problems(net, "All", sparse=sparse | set(unread))
    could_not = [f"All: {s} -> {t}: its curves could not be read back to see whether they are too sparse "
                 f"for a rate window, so whether it may lack a partner abundance is unchecked: {why}"
                 for (s, t, _), why in unread.items()]
    # The file AS WRITTEN, not only what the model writes back from it: `network_problems` validates
    # `net.to_dict()`, and `from_dict` has already passed every arc through `as_evidence`, so a bare
    # string where the current id declares a list came back a list and nothing saw it. Only the older
    # files were read this way (`_older_part`), which is how a /v7 file could have gone out with the form
    # its own readers refuse (found in review, 2026-12-21).
    from grownet.schema import validate_document
    for part in ("network", "absent"):
        doc = payload.get(part)
        if isinstance(doc, dict):
            label = "All" if part == "network" else "All, below the threshold"
            problems += [f"{label}: {FILE} is invalid as written: {p}" for p in validate_document(doc)]
    # whether the copy that reads it would serve it: a file every copy refuses (another format, no time it
    # was derived at, another derivation) passed every check here while every copy derived All live, the
    # load the file exists to prevent (found in review)
    from grownet.gui import DEFAULTS
    from grownet.published import why_not_fresh
    refused = why_not_fresh(payload, settings=DEFAULTS)
    if refused:
        problems.append(f"All: {FILE} would not be served at the defaults: {refused}")
    absent = result.get("absent")
    if absent is not None:
        parent_k = (net.meta.get("absence") or {}).get("k")
        problems += network_problems(absent, "All, below the threshold", parent_k) if absent.edges else []
        problems += [f"All, below the threshold: {e.source} -> {e.target} has status {e.status}"
                     for e in absent.edges if e.status != "absent"]
    # the same network in every older format, for installed copies (#289): each file written for a format
    # from /v3 on, every field one that format declares, the arcs the same in number, and valid. It looped
    # over one hard-coded name, so at the next move the /v4 copy would have gone out unchecked (found in
    # review).
    import publish_all

    manifest = json.loads((Path(__file__).resolve().parents[1] / "schema" / "format_fields.json")
                          .read_text(encoding="utf-8"))
    for schema in publish_all.older_formats(manifest):
        legacy_path = Path(out_dir) / publish_all.file_for(schema)
        if not legacy_path.exists():
            problems.append(f"{legacy_path.name}: not written, so copies reading {schema} get nothing")
            continue
        try:
            legacy = json.loads(legacy_path.read_text(encoding="utf-8"))
            legacy["network"]["edges"]
        except Exception as e:     # noqa: BLE001 - named as that file, not as the current one (found in review)
            problems.append(f"{legacy_path.name}: could not be read: {type(e).__name__}: {e}")
            continue
        # the network AND the arcs below the threshold, which 0.4.0 reads too: a copy whose `absent` was
        # dropped served no arc below the threshold, and one whose `absent.edges` was null made every 0.4.0
        # copy derive All live, with nothing checked (found in review)
        # what a reader of that format checks before serving it: the result format it reads and the
        # derivation its defaults ask for, both from its own versions rather than from the current file,
        # which moves with the current defaults (found in review); and the time, the current file's
        readers = publish_all.READERS.get(schema) or {}
        meta = (legacy.get("network") or {}).get("meta") if isinstance(legacy.get("network"), dict) else None
        meta = meta if isinstance(meta, dict) else {}
        derivation = (meta.get("settings") or {}).get("derivation") if isinstance(meta.get("settings"), dict) \
            else None
        for what, got in (("format", legacy.get("format")), ("derivation", derivation)):
            # as the readers judge: they serve a file that records no derivation
            if got != readers.get(what) and (what == "format" or got is not None):
                problems.append(f"{legacy_path.name}: its {what} is {got!r}, and readers of {schema} accept "
                                f"{readers.get(what)!r}")
        if meta.get("derived_at") != payload["network"].get("meta", {}).get("derived_at"):
            problems.append(f"{legacy_path.name}: its derived_at differs from the current file's")
        parts = [("network", net)] + ([("absent", absent)] if absent is not None else [])
        for part, current in parts:
            problems += _older_part(legacy_path.name, schema, part, legacy.get(part), current, manifest,
                                    publish_all.left_out_for(current.edges, schema))
    # the two files beside them, which the release description says ARE this network and its report: this
    # printed "every property holds" over an all_network.json holding the words "this is not JSON at all"
    # and an all_report.txt holding one line, because nothing here opened either of them (found in review,
    # 2026-12-22)
    problems += _beside(out_dir, net, publish_all.NETWORK, publish_all.REPORT)
    return problems, (f"All: {len(net.edges)} arcs" + (f", {len(absent.edges)} below the threshold" if absent else "")
                      + (f"; no partner_abundance on {len(sparse)} arc(s) whose target curves are too sparse "
                         "for a rate window, read back from mGrowthDB" if sparse else "")
                      + coverage_note(net, absent, k=(net.meta.get("absence") or {}).get("k"))), could_not


def _beside(out_dir: str, net, network_name: str, report_name: str) -> list:
    """The problems of the network and the report written beside the result files.

    They are what a reader downloads on their own, and the release description says they are this
    network and its report, so they are checked to be: the same arcs, derived at the same moment, and a
    report that begins as a report does.
    """
    problems = []
    path = Path(out_dir) / network_name
    if not path.exists():
        problems.append(f"{network_name}: not written, so the release has no network file")
    else:
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
            meta = doc.get("meta") if isinstance(doc.get("meta"), dict) else {}
            if len(doc.get("edges", [])) != len(net.edges) or len(doc.get("nodes", [])) != len(net.nodes):
                problems.append(f"{network_name}: {len(doc.get('nodes', []))} nodes and "
                                f"{len(doc.get('edges', []))} arcs, where this run's network has "
                                f"{len(net.nodes)} and {len(net.edges)}")
            if meta.get("derived_at") != net.meta.get("derived_at"):
                problems.append(f"{network_name}: its derived_at is not this run's, so it is another "
                                "network than the result files beside it")
        except Exception as e:     # noqa: BLE001 - an unreadable file beside the result is a violation
            problems.append(f"{network_name}: could not be read: {type(e).__name__}: {e}")
    report = Path(out_dir) / report_name
    if not report.exists():
        problems.append(f"{report_name}: not written, so the release has no report")
    elif not report.read_text(encoding="utf-8").startswith("grownet report"):
        problems.append(f"{report_name}: does not begin as a grownet report does, so it is another file")
    return problems


def _legacy_evidence(edge, schema: str):
    """The evidence an older format's file carries for this arc: a list became one value before /v7.

    `/v7` and later hold the list itself, which is what the file says and what this must compare against.
    """
    import publish_all

    if schema in publish_all.LEGACY_EVIDENCE:
        return publish_all.legacy_evidence(edge.evidence)
    return list(edge.evidence)


def _older_part(name: str, schema: str, part: str, doc, current, manifest: dict, left_out=()) -> list:
    """The problems of one network inside an older-format file: there, valid, in that format, every field
    one the format declares, and the same arcs in number as the current file's, less the ones that format
    cannot name.

    `left_out` is `publish_all.left_out_for`: the current file's arcs whose evidence this format's readers
    would refuse the whole file over, so its file holds them as missing by design (#359). Nothing else may
    go missing, and an arc that format CAN name must still be there, which is why the count is exact
    rather than a floor.
    """
    from grownet.schema import validate_document
    label = name if part == "network" else f"{name}, below the threshold"
    if not isinstance(doc, dict):
        return [f"{label}: missing, while the current file has it"]
    invalid = [f"{label}: invalid: {p}" for p in validate_document(doc)]
    if invalid:
        # its fields are not lists of objects to walk: `"nodes": null` raised here and was reported as the
        # CURRENT file unreadable, losing its results (found in review)
        return invalid
    problems = []
    if doc.get("schema") != schema:
        problems.append(f"{label}: says {doc.get('schema')}, where the file is for {schema}")
    fields = manifest["formats"].get(schema, {})
    for kind, key in (("node", "nodes"), ("edge", "edges"), ("study", "studies")):
        extra = {k for item in doc.get(key, []) for k in item} - set(fields.get(kind, ()))
        if extra:
            problems.append(f"{label}: {key} carry fields {schema} does not declare: {sorted(extra)}")
    expected = len(current.edges) - len(left_out)
    if len(doc.get("edges", [])) != expected:
        problems.append(f"{label}: {len(doc.get('edges', []))} arcs, where the current one has "
                        f"{len(current.edges)}"
                        + (f" and {len(left_out)} of them have evidence {schema} cannot name"
                           if left_out else ""))
    # and the arcs it does hold are all nameable: one with an evidence value those readers refuse makes
    # the whole file invalid to them, whatever the count says (#359)
    import publish_all
    known = publish_all.LEGACY_EVIDENCE.get(schema) or ()
    unnameable = sorted({str(e.get("evidence")) for e in doc.get("edges", [])
                         if e.get("evidence") is not None and e.get("evidence") not in known})
    if unnameable:
        problems.append(f"{label}: holds arcs with evidence {', '.join(unnameable)}, which readers of "
                        f"{schema} refuse the whole file over")
    # ... and they are the SAME arcs, not merely as many: the count, the declared fields and the evidence
    # values were all this compared, so reversing every arc of the /v3 file and flipping its strength
    # passed, and so did relabelling all 114 inhibiting arcs as facilitation -- in the current file the
    # same tamper is caught 208 times over by `arc_problems`. These are the files every installed 0.3.x
    # and 0.4.x copy fetches (found in review, 2026-12-22).
    # ... compared as a MULTISET of whole arcs, not pair by pair: a pair may hold several arcs, and a
    # per-pair comparison skipped every file whose network has one, which is every live one.
    def spelled(source, target, evidence, strength, effect, status, outcome):
        return (source, target, str(evidence), None if strength is None else round(float(strength), 6),
                effect, status, outcome)

    was = Counter(spelled(e.get("source"), e.get("target"), e.get("evidence"), e.get("strength"),
                          e.get("effect"), e.get("status"), e.get("outcome"))
                  for e in doc.get("edges", []))
    should = Counter(spelled(e.source, e.target, _legacy_evidence(e, schema), e.strength, e.effect,
                             e.status, e.outcome)
                     for e in current.edges if e not in left_out)
    missing = sorted((was & should).keys() ^ should.keys()) or sorted((should - was).keys())
    added = sorted((was - should).keys())
    if missing or added:
        problems.append(f"{label}: its arcs are not the current file's"
                        + (f"; {len(missing)} missing, for example {missing[0]}" if missing else "")
                        + (f"; {len(added)} it does not have, for example {added[0]}" if added else ""))
    return problems


def check_glv_mode(study: str | None = None) -> tuple:
    """(problems, what was checked) for one study derived live in gLV mode, which the daily file is not."""
    from grownet.gui import DEFAULTS, GLV_EXAMPLE_STUDY, glv_mode, run_query
    from grownet.mgrowthdb import MGrowthDBClient
    study = study or GLV_EXAMPLE_STUDY
    result = run_query(MGrowthDBClient(cache_dir=None), [], {**glv_mode(dict(DEFAULTS)), "conditions": study},
                       all_studies=True, published=False)
    net = result["network"]
    if result["errors"]:
        # mGrowthDB could not be read: that is a run that could not check, not a property that broke
        raise RuntimeError(f"gLV mode, {study}: mGrowthDB could not be read: {'; '.join(result['errors'])}")
    problems = network_problems(net, f"gLV mode, {study}")
    if not any(e.coefficient is not None for e in net.edges):
        problems.append(f"gLV mode, {study}: no arc carries a coefficient, so the coefficient check ran on nothing")
    return problems, f"gLV mode, {study}: {len(net.edges)} arcs" + coverage_note(net)


def main(out_dir: str = "out") -> int:
    """0 when every property holds, 1 when one breaks, 2 when the check could not run at all.

    A crash or an mGrowthDB outage used to exit 1 and open an issue saying arcs broke a property, naming
    none (found in review). The outcome is also written to `$GITHUB_OUTPUT`, so the workflow words the
    issue by what happened.
    """
    import os
    problems, checked, could_not = [], [], []
    # the published file is local and was just written: one grownet cannot read IS a broken property (every
    # copy's fetch would refuse it), never "could not run" (found in review)
    try:
        found, what, unread = check_published(out_dir)
        problems += found
        checked.append(what)
        # an arc whose curves mGrowthDB would not serve is an outage, not a broken property
        could_not += unread
    except Exception as e:         # noqa: BLE001 - an unreadable published file is a violation
        problems.append(f"All: the published file could not be read: {type(e).__name__}: {e}")
    # the gLV-mode study is read from mGrowthDB, so a failure there is an outage or a crash: could not run
    try:
        found, what = check_glv_mode()
        problems += found
        checked.append(what)
    except Exception as e:         # noqa: BLE001 - reported as could not run, never as a violation
        could_not.append(f"{type(e).__name__}: {e}")
    print("live check: " + ("; ".join(checked) or "nothing checked"))
    for p in problems:
        print(f"  {p}", file=sys.stderr)
    for c in could_not:
        print(f"  could not run: {c}", file=sys.stderr)
    outcome = "violation" if problems else "error" if could_not else "ok"
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"outcome={outcome}\n")
    if problems:
        print(f"live check: {len(problems)} violation(s)")
        return 1
    if could_not:
        print(f"live check: could not run ({len(could_not)} part(s)); this says nothing about the properties")
        return 2
    print("live check: every property holds")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:2]))
