"""The report of one search (#76): what was asked, how, and everything the search found or skipped.

Karoline's words (#72): "a last one with the detailed comments of the search, which can also be downloaded
as a text file that will also include all the settings". The same text is shown on the page and served as
a download, so the two cannot differ. It names the tool and its version (Karoline, on #78), every setting
with its value, and every reason a pair gave no edge.
"""
from __future__ import annotations

import math
import textwrap

from . import interaction
from .adapter import about_a_pair, condensed
from .derive import CULTURE_NONE
from .help import SETTINGS
from .mgrowthdb import MGROWTHDB_API, NO_DATABASE_VERSION
from .model import SPENT_MEDIUM
from .rates import doubling_time, time_unit


def setting_value(key: str, value) -> str:
    """A setting as the report AND the page write it ("on", "off", a list joined by "; "): public because both
    render through it, so its output is a contract between them, not a private detail (Craig's agent)."""
    if value is None and key == "max_adjusted_p":
        return "off"
    if value is None and key.startswith("no_growth_"):
        value = getattr(interaction, key.upper())      # None: the rule's own default
    if value is True:
        return "on"
    if value is False:
        return "off"
    if isinstance(value, str) and "\n" in value:
        # a multi-line setting (the second box's one entry per line) on one report line: its second entry
        # stood alone at the start of the next line (found in review)
        # "; " as an arc's media are joined: a medium's name can hold a comma (found in review)
        return "; ".join(line.strip() for line in value.splitlines() if line.strip()) or "none"
    return "none" if value == "" else str(value)


def _bound_line(e) -> str:
    """How the report writes a censored arc's bound, with the rule that produced it (#129).

    The cell of such a pair is `NA`, because a matrix cell cannot say that a number is a floor, so this
    report is where the bound is stated (Karoline, 2026-10-08).
    """
    size = getattr(e, "strength_bound", None)
    rule = f" [{e.bound_rule}]" if getattr(e, "bound_rule", "") else ""
    if size is None:
        return rule.strip()
    direction = "at least" if size > 0 else "at most"
    return f"{direction} log2 {size:+.4g}" + rule


def _mean_sd(e) -> str:
    if e.strength is None:
        bound = _bound_line(e)
        # "the cell is NA" is a claim about the adjacency matrix, and an arc resting on a supernatant has
        # NO cell there at all: `matrix.cells` leaves it out before anything asks whether it is censored,
        # so the file holds 0 and the sidecar reads that 0 as "no arc for the pair". All 10 censored
        # spent-medium arcs of SMGDB00000024, the very arcs this work is about, sent a reader to an NA
        # cell that is not in the file (found in review, 2026-12-22).
        # "and reads 0" said more than it knows: a pair with an in-vessel arc beside this one has that
        # arc's number in the cell, so the sentence named a 0 that is not there. Every live supernatant
        # arc sits in an all-supernatant pair today, so this is what the mixed pair would have met
        # (found in review, 2026-12-22)
        where = ("so this arc is in no cell of the matrix, the actor never having been in the vessel"
                 if SPENT_MEDIUM in e.evidence else "so the cell is NA")
        if bound and getattr(e, "strength_bound", None) is not None:
            return f"no ratio (one side did not grow), {where} and the arc carries the bound: {bound}"
        # a ratio is also undefined when both sides grew and the fitted effect at least cancels the
        # organism's own rate, which is not "one side did not grow" (found 2026-10-06)
        if e.outcome not in ("obligate", "abolished"):
            return "no log2 ratio: the fitted effect at least cancels this organism's own growth rate"
        # no bound either: the rule says why, and the cell is NA rather than 0, which would read as no
        # interaction about the strongest effect in the set (#129)
        return f"no ratio (one side did not grow), {where}" + (f": {bound}" if bound else "")
    return f"log2 mean {e.strength:+.2f}" + ("" if e.sd is None else f" +/- {e.sd:.2f}")


def shared_references(edges) -> list:
    """[(target id, study ids, medium, how many arcs)]: drop-out arcs computed against ONE full-community
    measurement of their target, where there are two or more (#209).

    Every drop-out arc to a target compares the community without one member with the same full
    community, so each such arc is (how the target fared in the full community) + (what this removal
    did), and the first term is identical across all of them. On the live corpus the target explained
    61.6 per cent of the variance of study 8's drop-out arcs and the removed member 11.1 (#209). Grouped by
    the measurement itself, `metric_with`, within one study, medium and metric.
    """
    from collections import Counter
    groups = Counter((e.target, tuple(e.study_ids), e.medium, e.metric, e.metric_with) for e in edges
                     if "dropout" in e.evidence and e.metric_with is not None)
    return sorted(((t, ids, medium, n) for (t, ids, medium, _m, _w), n in groups.items() if n >= 2),
                  key=lambda g: (-g[3], g[0]))


def opposed_designs(edges) -> list:
    """[(source, target, [arcs])]: ordered pairs with a biculture arc and a drop-out arc of opposite effect.

    Karoline, 2026-10-10: "concerning the conflict of arc signs between drop-out and pairs: it's of
    interest - and just shows that higher order interactions matter." So this is a result to name, not a
    disagreement to resolve: the pair alone and the pair inside a community pull opposite ways. Merging
    is off by default, so each arc stood alone and a reader meeting either had no sign of the other (#207).
    """
    by_pair = {}
    for e in edges:
        if e.evidence in (("biculture",), ("dropout",)) and e.effect in ("facilitation", "inhibition"):
            by_pair.setdefault((e.source, e.target), []).append(e)
    out = []
    for (source, target), arcs in sorted(by_pair.items()):
        alone = {a.effect for a in arcs if a.evidence == ("biculture",)}
        inside = {a.effect for a in arcs if a.evidence == ("dropout",)}
        if any(x != y for x in alone for y in inside):
            out.append((source, target, sorted(arcs, key=lambda a: (a.evidence, a.medium))))
    return out


def _design_lines(net, shown) -> list:
    """The two things about drop-out arcs a reader cannot see one arc at a time (#207, #209)."""
    name = {nid: node.name or nid for nid, node in net.nodes.items()}
    lines = []
    opposed = opposed_designs(shown)
    if opposed:
        lines.append("measured as a pair and inside a community, with opposite effects. A result, not an error: "
                     "the pair alone and the pair among others pull opposite ways, which is what a "
                     "higher-order interaction looks like, and gLV has no term for it:")
        for source, target, arcs in opposed:
            each = "; ".join(f"{a.effect} {a.strength:+.2f} ({'; '.join(a.evidence)}"
                             + (f", q {a.q_value:.2g}" if a.q_value is not None else "")
                             + (f", {a.medium}" if a.medium else "") + ")"
                             for a in arcs if a.strength is not None)
            lines.append(f"  {name.get(source, source)} -> {name.get(target, target)}: {each}")
        lines.append("")
    shared = shared_references(shown)
    if shared:
        lines.append(f"drop-out arcs sharing one reference: {sum(g[3] for g in shared)} arcs in {len(shared)} "
                     "group(s). Every drop-out arc to one target is computed against the same full-community "
                     "measurement, so part of each is how the target fared in the full community and not "
                     "what removing that member did. Compare the arcs of a group with each other before "
                     "reading one alone:")
        for target, ids, medium, n in shared:
            lines.append(f"  {name.get(target, target)}: {n} arcs, {', '.join(ids)}"
                         + (f", in {medium}" if medium else ""))
        lines.append("")
    return lines


def _edge_line(net, e) -> str:
    # an arc left out of the network is listed from its own network, so its nodes are looked up there
    name = {nid: node.name or nid for nid, node in net.nodes.items()}
    name.update({nid: nid for nid in (e.source, e.target) if nid not in name})
    direction = e.effect if e.outcome in (None, "quantified") else f"{e.effect} ({e.outcome})"
    parts = [f"{name[e.source]} -> {name[e.target]}: {direction}", _mean_sd(e)]
    if e.merged_arcs:
        low_high = f", range {e.strength_range[0]:+.2f} to {e.strength_range[1]:+.2f}" if e.strength_range else ""
        parts.append(f"median of {e.merged_arcs} merged arcs{low_high}")
    if e.supporting_pairs:
        parts.append(f"{e.supporting_pairs} supporting pair(s): {'; '.join(e.merged_pairs)}")
    else:
        # "with / without" is the partner present or absent; on a spent-medium arc both sides hold the
        # same one organism and what differs is the medium, so the sides are named for what they are.
        # Membership, not equality: a merged arc can rest on a spent medium AND a co-culture, and equality
        # described it as a partner comparison and dropped every word about the supernatant (found in
        # review, 2026-12-21). A mixed arc is named for both, since its counts are of both.
        sides = ("in the spent medium", "in the plain medium") if e.evidence == (SPENT_MEDIUM,) \
            else ("with or in the spent medium", "without or in the plain medium") \
            if SPENT_MEDIUM in e.evidence else ("with", "without")
        parts.append(f"replicates {e.n_with if e.n_with is not None else '?'} {sides[0]} / "
                     f"{e.n_without if e.n_without is not None else '?'} {sides[1]}")
    # the q-value under its own name, and `significance` under its own. This printed `significance`,
    # which is -log10(q), labelled "adjusted p": a reader screening the report for "adjusted p < 0.05"
    # therefore discarded every strongly supported arc and kept the ones with q near 1, since the label
    # ran the opposite way to the number (found 2026-10-07; the line predates 0.3.0)
    if e.q_value is not None:
        parts.append(f"adjusted p (q) {e.q_value:.3g}")
    if e.significance is not None:
        parts.append(f"significance -log10(q) {e.significance:.3g}")
    # beside the test, what the test assumed. For a derivation that holds the monoculture rate, the
    # fractional error in that rate which would move this arc's coefficient to zero is the number a
    # reader can act on, where a q-value is conditional on the rate being right (Karoline, 2026-10-08:
    # "if p-val computation is indefensible, we do not report p-values and comment on the weakness").
    # It is printed next to the q-value rather than at the end of the line for that reason.
    if getattr(e, "rate_mismatch_to_zero", None) is not None:
        parts.append(f"a {abs(e.rate_mismatch_to_zero) * 100:.3g} per cent error in the held rate "
                     f"({e.rate_mismatch_to_zero:+.3g}) would explain this arc away")
    if "rate_unchecked" in (e.cautions or ()):
        parts.append("and nothing in this study checks that rate against another matched condition")
    elif getattr(e, "se_rate_selection", None) is not None:
        parts.append(f"se carries {e.se_rate_selection:.3g} from which monoculture set was matched "
                     f"(their rates spread {e.rate_selection_spread:.3g}), a lower bound on that gap")
    if getattr(e, "coefficient", None) is not None:
        parts.append(f"fitted coefficient {e.coefficient:.4g} {e.coefficient_unit}".strip())
        if e.fit_r2 is not None and e.fit_condition is not None:
            # the same row with no interactions at all beside it, so a reader sees how much the partners
            # bought rather than taking the fit's own R2 as evidence of an interaction (#142 item 9)
            null = getattr(e, "fit_null_r2", None)
            beside = f" (no interactions at all: {null:.3f})" if null is not None else ""
            parts.append(f"fit r2 {e.fit_r2:.3f}{beside}, condition {e.fit_condition:.3g}")
        # the two halves of the standard error, on their own designs, so a reader can see which stage the
        # uncertainty comes from and that the rate stage reached the test at all (#142 item 2)
        if getattr(e, "se_rate_stage", None) is not None:
            parts.append(f"se {e.se_replicates:.3g} from the co-culture replicates and "
                         f"{e.se_rate_stage:.3g} from the rate stage"
                         + (f" ({e.rate_stage_method})" if e.rate_stage_method else ""))
    if getattr(e, "metric_with", None) is not None and getattr(e, "metric_without", None) is not None:
        # Under the comparison these two ARE the pair whose log2 ratio is the strength printed above, so
        # a reader who divides them gets it back. Under the integrated form they are the fitted row with
        # and without the partner's term, and dividing them gives a different number from the printed
        # log2 mean: two averages of one fit, differing by up to 0.42 in log2 on the corpus. The line
        # used to print both quantities with nothing to say which was which, so a reader checking the
        # arithmetic in front of them found it wrong (found reviewing 2026-10-11). It now says "fitted"
        # where the pair is fitted, and gives the ratio it does imply rather than leaving it to be
        # computed and doubted.
        fitted = e.method and "integrated" in e.method
        # "with / without" is the partner present or absent, which a spent-medium arc does not compare:
        # there the two sides are the spent medium and the plain one, and the partner is in neither (#360)
        line = (f"{name[e.target]} at {e.metric_with:.4g} in the spent medium / {e.metric_without:.4g} "
                f"in the plain medium ({e.metric})" if SPENT_MEDIUM in e.evidence else
                f"{name[e.target]} at {e.metric_with:.4g} with / {e.metric_without:.4g} without "
                f"({e.metric})")
        if fitted:
            implied = (math.log2(e.metric_with / e.metric_without)
                       if e.metric_with > 0 and e.metric_without > 0 else None)
            line = (f"{name[e.target]} fitted at {e.metric_with:.4g} with / {e.metric_without:.4g} "
                    f"without the partner's term ({e.metric}), a log2 ratio of "
                    + (f"{implied:.4g}" if implied is not None else "no ratio")
                    + ", which is the median coefficient's effect and not the log2 mean above")
        parts.append(line)
    if getattr(e, "partner_abundance", None) is not None:
        parts.append(f"{name[e.source]} at {e.partner_abundance:.4g} "
                     f"{e.partner_abundance_unit} over the window")
    parts.append(f"condition {e.condition}")
    if e.medium:
        parts.append(f"medium {e.medium}")
    parts.append("study " + " ".join(e.study_ids))
    if "dropout" in e.evidence:
        parts.append("drop-out community, possibly indirect")
    if SPENT_MEDIUM in e.evidence:
        # the design in words, so a reader of the report knows what was compared with what without
        # opening the network file: the donor, the recipient, the carbon source (in the medium above) and
        # the control, which is the second experiment listed (#360)
        # and "the same carbon source" is one source, which a merge does not have: it unions members
        # from several, so all 10 merged spent arcs of SMGDB00000024 asserted one carbon source while
        # their own `medium` field listed five (lactose, 2'-fucosyllactose, lacto-N-tetraose,
        # lacto-N-neotetraose, 3'-sialyllactose). The sentence says which it is (found in review,
        # 2026-12-22, the one clause of this block the earlier pass left asserting a single comparison).
        on_what = ("on that comparison's own carbon source" if e.merged_arcs
                   else "on the same carbon source")
        parts.append(f"spent medium: {name[e.target]} in the cell-free supernatant of {name[e.source]}, "
                     f"against {name[e.target]} in the plain medium {on_what}")
        # Only an unmerged arc has one run and its control: a merge unions the experiments of its
        # members, so naming the first as the run and the rest as controls listed other spent runs as
        # controls of this one. Found twice: on 2026-12-21, where the fix asked whether the arc holds
        # evidence of several KINDS, which left every merge of spent-medium arcs alone with the defect
        # (a merge of five in SMGDB00000024 named four other spent runs as controls of the first), and
        # on 2026-12-22, which is this shape: what the sentence turns on is whether the arc was merged.
        if e.merged_arcs:
            if len(e.evidence) > 1:
                # a merge mixed this with another design, and then it is no longer a spent-medium arc
                # (docs/METHOD_NOTES.md); saying which kinds it rests on is the only honest line here
                parts.append("merged with evidence of another kind, so this arc rests on "
                             + " and ".join(e.evidence) + " and not on a supernatant alone")
            if e.experiments:
                parts.append(f"experiments {', '.join(e.experiments)}, over "
                             f"{e.merged_arcs} merged comparisons, each with its own control")
        elif e.experiments:
            parts.append("experiment " + e.experiments[0]
                         + (", control " + ", ".join(e.experiments[1:]) if len(e.experiments) > 1
                            else ", no control experiment recorded"))
        else:
            parts.append("no control experiment recorded")
        # what the curves were, which was a caution of its own until 2026-12-21 and is this field now
        if e.technique:
            parts.append(f"both sides measured by {e.technique}")
        # A merged arc of several kinds carries no collection time by design (see `_merged`), so saying
        # none was read of the study claimed that of a merge whose spent-medium member recorded one
        # (found in review, 2026-12-22). And the sentence says what the field means: the study's words
        # were not readable as a time, which is not the same as the study stating none.
        if e.collection_time and e.collection_time != "unrecorded":
            parts.append(f"supernatant collected {e.collection_time}")
        elif e.merged_arcs and len(e.evidence) > 1:
            parts.append("no collection time travels on an arc merged from several kinds of comparison")
        else:
            parts.append("no collection time for the supernatant could be read from the study")
    parts += [f"low quality: {q}" for q in e.quality] + [f"caution: {c}" for c in e.cautions]
    parts += list(e.notes)
    return "  - " + "; ".join(parts)


def report_text(result: dict) -> str:
    """The report as plain text, from a `gui.run_query` result."""
    net = result["network"]
    meta = net.meta
    settings = meta.get("settings", {})
    data = meta.get("data", {})
    when = meta.get("derived_at", meta.get("derived_on", "")).replace("T", " ")
    lines = [f"{meta.get('tool', 'grownet')} report",
             f"run: {when}",
             f"tool: {meta.get('tool', 'grownet')} {meta.get('tool_version', '')}",
             f"data: {meta.get('source_db', 'mGrowthDB')}, {data.get('api', MGROWTHDB_API)}, read at "
             f"{data.get('retrieved_at', when).replace('T', ' ')}",
             f"data version: {data.get('database_version', NO_DATABASE_VERSION)}"]
    # what was read and what was reused, since a reader should be able to see that a network rests on
    # measurements kept from an earlier run, and which studies were read again because mGrowthDB has a
    # newer version of them (#182)
    # The page's search carries its own counts in `reads`, since the page's client lives for an hour and
    # its counters hold every search; the command line's run owns its client, so the client's totals are
    # that run's. The page printed no line at all before (#187).
    client = result.get("client")
    reads = result.get("reads")
    if reads is None and client is not None and getattr(client, "cache_dir", None):
        reads = {"fetched": getattr(client, "fetched", 0), "reused": getattr(client, "reused", 0),
                 "remembered": getattr(client, "remembered", 0),
                 "refreshed": getattr(client, "refreshed", []) or [], "shared": False}
    if reads and reads.get("shared"):
        lines.append("reads: not counted for this search alone, because another search ran at the same time "
                     "on the same connection to mGrowthDB")
    elif reads:
        line = (f"reads: {reads['fetched']} from mGrowthDB, {reads['reused']} reused from an earlier run "
                f"(kept while a study's uploadedAt is unchanged)")
        if reads.get("remembered"):
            line += f", {reads['remembered']} answered from what this session had already read"
        if reads.get("refreshed"):
            line += f"; read again because their uploadedAt moved: {', '.join(sorted(reads['refreshed']))}"
        lines.append(line)
    lines.append("")

    if result.get("study"):
        lines.append(f"study derived: {result['study']} (every species in it)")
    elif result.get("all"):
        # the same two controls the page's heading names. This said "all of mGrowthDB" unconditionally,
        # so the report embedded in a page headed "All, narrowed by the second box" contradicted it three
        # lines above its own "Media, experiments or studies (--conditions): ..." line, and the test that
        # was meant to catch the heading missed this on letter case alone (found reviewing #242).
        s_here = result.get("settings", {})
        narrowed = [x for x in (s_here.get("conditions") or "").splitlines() if x.strip()]
        excluded = [x.strip() for x in (s_here.get("exclude_studies") or "").split(",") if x.strip()]
        # The Technique setting narrows a run as surely as the second box does: it keeps curves measured
        # by one technique and drops every replicate with none, and the line still read "all of
        # mGrowthDB (every study, with every partner)" (found in review, 2026-12-22).
        technique = (s_here.get("technique") or "").strip()
        if narrowed or excluded or technique:
            which = []
            if technique:
                which.append(f"measured by {technique}, the Technique setting")
            if narrowed:
                # "; " as the settings line joins them: a medium's name can hold a comma (found in review)
                which.append("matching " + "; ".join(x.strip() for x in narrowed))
            if excluded:
                which.append("excluding " + ", ".join(excluded))
            lines.append(f"query: All, narrowed: every study {' and '.join(which)}, with every partner")
        else:
            lines.append("query: all of mGrowthDB (every study, with every partner)")
        if result.get("published"):
            lines.append(f"  from the network derived once a day in the grownet repository, at {result['published']}")
    else:
        lines.append("species entered: " + (", ".join(result.get("entries", [])) or "none"))
    genera = result.get("genera", {})
    for entry, matches in result["resolved"]:
        if entry in genera:
            lines.append(f"  {entry} (genus): {', '.join(genera[entry])}")
        lines.append(f"  {entry}: " + ", ".join(f"{n} (taxon {t})" for t, n in sorted(matches.items())))
    for entry in result["unresolved"]:
        hints = result.get("suggestions", {}).get(entry)
        lines.append(f"  not used: {entry}: {result.get('reasons', {}).get(entry, 'not in mGrowthDB')}"
                     + (f" (did you mean: {', '.join(hints)}?)" if hints else ""))
    lines.append("studies searched: " + (", ".join(result["studies"]) or "none"))
    for sid, dates in data.get("studies", {}).items():
        lines.append(f"  {sid}: uploaded {dates.get('uploaded_at', '')[:10] or '?'}, published "
                     f"{dates.get('published_at', '')[:10] or '?'}")
    if result.get("excluded"):
        lines.append("left out by Exclude these studies: " + ", ".join(result["excluded"]))
    lines.append("")

    # an empty `settings:` heading said a run had no settings, where the truth is that this route records
    # none because it applies none (#222 item 1)
    if not settings:
        lines.append("settings: none recorded. This run read records that were already derived, so no "
                     "derivation or output setting applied to them.")
    else:
        lines.append("settings:")
    # a setting the derivation does not read is marked, rather than printed as if it had been used: under
    # the integrated form a reader saw "Include drop-out communities: on" where it derives none, and
    # changing --metric gave byte-identical networks while this line changed (#215 item 3)
    unused = set(meta.get("settings_not_used") or ())
    for key, (label, flag, _) in SETTINGS.items():
        if key in settings:
            # the factor at alpha 0 is unread in this run, not by the derivation (found in review)
            note = ("" if key not in unused
                    else "   <- not read in this run: alpha 0 switches the test off and nothing was censored"
                    if key == "no_growth_factor" and settings.get("no_growth_alpha") == 0
                    else "   <- not read by this derivation")
            # with no species entered every partner is kept, whatever the box says: All, and the species box
            # left empty under the second box, said "Only interactions between the species entered: on"
            # beside "with every partner" (found in review)
            if key == "only_entered" and (result.get("all") or result.get("study")) and settings[key]:
                note = "   <- not read in this run: no species was entered, so every partner is kept"
            lines.append(f"  {label} ({flag.split()[0]}): {setting_value(key, settings[key])}{note}")
    lines.append("")

    shown = [e for e in net.edges if e.status != "absent"]
    # the arcs the threshold marked absent are left out of the file by default, so the report says both
    # what the file holds and what was left out, and the two numbers always add up (Karoline, 2026-10-03)
    in_file = [e for e in net.edges if e.status == "absent"]
    left_out = meta.get("hidden", {}).get("absent", 0)
    absent_net = net if in_file else result.get("absent")
    absent = in_file or (list(absent_net.edges) if absent_net else [])
    hidden = meta.get("hidden", {}).get("low_quality", 0)
    rule = meta.get("no_growth", {})
    k = meta.get("absence", {}).get("k", "")
    # A route that ran no output stage has no threshold and no count, and this printed the count anyway
    # with a literal `(k = )`: the --fixture route holds records someone already derived, so no absence
    # threshold was applied to them (#222 item 1). Say that instead of printing an empty number.
    if k == "":
        lines.append(f"result: {len(shown)} interaction(s) written. No absence threshold was applied: "
                     "these records were already derived, so this run classified nothing"
                     + (f", and {hidden} low-quality edge(s) are hidden" if hidden else ""))
    else:
        lines.append(f"result: {len(shown)} interaction(s) written, {len(in_file) + left_out} below the "
                     f"absence threshold (k = {k})"
                     + (", left out of the network" if left_out else ", kept in the network")
                     + f", {hidden} low-quality edge(s) hidden")
    applied = meta.get("statistics", {}).get("filter", {})
    if applied.get("max_adjusted_p") is not None:
        lines.append(f"q-value filter (q is the adjusted p-value): interactions above "
                     f"{applied['max_adjusted_p']:g} left out: "
                     f"{applied.get('left_out', 0)}; kept untested (no p-value): {applied.get('untested', 0)}")
    if rule and rule.get("applied") is False and rule.get("why"):
        # a derivation without the rule says so, rather than a count of nothing (found in review: the
        # integrated report printed "alpha None, factor None; 0 obligate, 0 abolished")
        lines.append(f"no-growth rule: not applied; {rule['why']}")
    elif rule:
        # alpha 0 is the documented way to switch the check off: it ran as configured, and says so (found
        # in review: it printed "not applied; " with nothing after it)
        # alpha 0 switches the test off; a comparison whose set had a metric that was not positive is still
        # censored, and its bound uses the factor, so the factor is named while such a comparison exists
        # (found in review, twice)
        censored = rule.get("obligate", 0) + rule.get("abolished", 0)
        how = (f"alpha {rule.get('alpha')}, factor {rule.get('factor')}" if rule.get("applied") is not False
               else "alpha 0 switches the test off, and the factor with it" if not censored
               else (f"alpha 0 switches the test off; a comparison whose set's metric was not positive is still "
                     f"censored, and its bound uses factor {rule.get('factor')}"))
        lines.append(f"no-growth rule: {rule.get('test', '')}; {how}; {rule.get('obligate', 0)} obligate, "
                     f"{rule.get('abolished', 0)} abolished")
    merge = meta.get("merge", {})
    if merge.get("merge_arcs") or merge.get("min_studies", 1) > 1:
        lines.append(f"merged arcs: {merge.get('rule', '')}; {merge.get('merged', 0)} merged, "
                     f"{merge.get('left_apart_for_disagreeing_signs', 0)} pair(s) left apart for disagreeing signs, "
                     f"{merge.get('below_min_studies', 0)} arc(s) below {merge.get('min_studies', 1)} studies")
    stats = meta.get("statistics", {})
    if stats:
        lines.append(f"statistics: {stats.get('test', '')}; {stats.get('correction', '')}; "
                     f"{stats.get('tests', 0)} test(s); {stats.get('role', '')}")
    # What the derivation says about itself, including what it cannot do. It is in the JSON, in GraphML
    # and on the page, and it was in neither the report nor the matrix: the report is what a methods
    # section is written from, which `docs/LIMITATIONS.md` says is the artifact that travels with the
    # output, so a reader could quote a derivation's limits only from a file they were not reading
    # (2026-10-10). Wrapped, because it is a paragraph and the rest of this is lines.
    if meta.get("provisional"):
        lines.append("")
        lines.append("about this derivation:")
        lines += ["  " + line for line in textwrap.wrap(meta["provisional"], 110)]
    # from the network's meta when it carries them, so the report and the file cannot disagree; a result
    # from before #247 has them only in the result
    for error in meta.get("errors", result.get("errors", ())):
        lines.append(f"error: {error}")
    # the advisory messages of a search, which reached the page and neither this report nor the command
    # line: a value in Exclude these studies that excluded nothing, a check asked for and not run, the
    # reason the daily network was not used (found working on #187 and #157)
    for note in result.get("notes", ()):
        lines.append(f"note: {note}")
    lines.append("")

    lines.append("interactions:" if shown else "interactions: none")
    lines += [_edge_line(net, e) for e in shown]
    if absent:
        lines.append("below the absence threshold (no interaction found"
                     + (", left out of the network):" if left_out else "):"))
        lines += [_edge_line(absent_net, e) for e in absent]
    lines.append("")
    lines += _design_lines(net, shown)

    rates = meta.get("growth_rates") or {}
    if rates:
        organisms = rates.get("organisms", {})
        lines.append(f"growth rates ({rates.get('rule', '')}):" if organisms
                     else "growth rates: asked for, none could be computed")
        for nid, rate in sorted(organisms.items(), key=lambda kv: str(kv[1].get("name", kv[0])).lower()):
            per_study = "; ".join(f"{sid} {value:.4g}" for sid, value in sorted(rate.get("per_study", {}).items()))
            extra = []
            # a genus of several strains is the median of the strains' own rates and capacities, which rest
            # on these counts between them: "median of 7 replicate(s)" named a median that was not taken
            # (found in review)
            strains = rate.get("merged_from") or []
            # ln(2) / rate, so a rate no stage judges for plausibility is at least stated in the form a
            # reader judges (#173): 0.0147 /h says nothing, 47 h says it at a glance
            double = doubling_time(rate.get("rate"), rate.get("unit", "1/h"))
            if double is not None:
                extra.append(f"doubling {double:.4g} {time_unit(rate.get('unit', '1/h'))}")
            if rate.get("lag") is not None:
                extra.append(f"lag {rate['lag']:.3g} {rate.get('unit', '1/h').removeprefix('1/')}")
            # a rate from a monoculture measured only as a whole culture says which trace it came from (#140)
            culture = {k: n for k, n in (rate.get("rate_sources") or {}).items() if k != "per-strain"}
            if culture:
                extra.append("rate from " + ", ".join(f"{k} ({n} replicate(s))" for k, n in sorted(culture.items()))
                             + (" and per-strain series" if (rate.get("rate_sources") or {}).get("per-strain")
                                else "") + "; no capacity is taken from a culture-level trace")
            if rate.get("capacity") is not None:
                behind = rate.get("capacity_from") or []
                extra.append(f"carrying capacity {rate['capacity']:.4g} {rate.get('capacity_unit', '')}"
                             + (f", the median of the {len(behind)} strains' capacities ({', '.join(behind)}), "
                                "resting on " if len(strains) > 1 and len(behind) > 1
                                else f", {behind[0]}'s alone, from " if len(strains) > 1 and behind
                                else " from ")
                             + f"{rate.get('capacity_n', 0)} "
                             + ("row(s)" if rate.get("n_label") else "curve(s)"))
                # a certified curve that grew, peaked and then declined has its peak recorded as the
                # plateau, so what it held at the last measurement is published beside it (Karoline,
                # 2026-10-07, closing open decision 4 of #141)
                fall = rate.get("capacity_fall")
                if fall is not None and fall > 1.01:
                    extra.append(f"those curves ended at 1/{fall:.3g} of their peak (median)")
            # the help promises that every curve giving no capacity is named here with its reason, and
            # nothing rendered them: an empty carrying capacity read as absence (found 2026-10-06)
            # a capacity comes from one medium and is never pooled across them, since it sits beside
            # off-diagonals measured in one of them (Karoline, 2026-10-07). The medium it came from is
            # said, and so is every other medium this organism has a plateau in, which the second box
            # can ask for.
            # where the self-limitation behind the diagonal came from: fitted with the partners, or
            # -r/K at a measured plateau because the fit implied none (#142 item 7)
            # the culture-level clause above already says why there is no capacity, which this sentence
            # repeated (found in review)
            if rate.get("capacity_source") and not (culture and rate["capacity_source"].startswith(CULTURE_NONE)):
                extra.append(rate["capacity_source"])
            if rate.get("capacity_medium"):
                extra.append(f"capacity measured in {rate['capacity_medium']}"
                             + (f" by {rate['capacity_technique']}" if rate.get("capacity_technique") else ""))
                # more than one spelling means the alias table merged names that disagree, which is said
                # nor any medium the capacity rests on: a genus whose strains plateaued in different media
                # printed each of them as a spelling the alias table merged (found in review)
                spellings = [name for name in (rate.get("capacity_medium_spellings") or [])
                             if name != rate["capacity_medium"] and name not in (rate.get("capacity_media") or [])]
                if spellings:
                    extra.append("also recorded as " + ", ".join(spellings)
                                 + ", read as one medium by the alias table")
            # plateaus in units or techniques that were not chosen, and a tie that chose none (#292)
            if rate.get("capacity") is not None and rate.get("other_capacity_units") and not rate.get("merged_from"):
                extra.append("plateaus also in " + ", ".join(rate["other_capacity_units"])
                             + ", not compared with it; the one with more time points is used")
            if rate.get("capacity_tie"):
                extra.append(rate["capacity_tie"])
            # a genus whose strains plateaued in different units has no capacity, and says why: nothing is
            # converted between abundance units (found in review)
            units = rate.get("other_capacity_units") or []
            if rate.get("capacity") is None and len(units) > 1:
                extra.append("no capacity: its strains' plateaus are in different units or techniques ("
                             + ", ".join(units) + "), which are not compared")
            # rates in another time unit are not converted, and said so: only the JSON carried them
            # (found in review)
            if rate.get("other_units"):
                extra.append("rates in another time unit left out: " + ", ".join(rate["other_units"]))
            others = rate.get("capacity_other_media") or []
            if others:
                extra.append(f"{len(others)} other medium(s) hold a plateau of this organism, named below")
            left = rate.get("capacity_left_out") or []
            if left:
                extra.append(f"{len(left)} {'row(s)' if rate.get('n_label') else 'curve(s)'} gave no capacity")
            # a derivation that fits each row has fitted rows rather than monoculture replicates, and
            # says so, so the count is not read as a number of cultures (#142 item 4)
            of = (f"median of the {len(strains)} strains' rates ({', '.join(strains)}), resting on "
                  if len(strains) > 1 else "median of ")
            lines.append(f"  - {rate.get('name', nid)}: {rate['rate']:.4g} {rate.get('unit', '')}, {of}"
                         f"{rate.get('n', 0)} {rate.get('n_label', 'monoculture replicate(s)')}"
                         + (f" ({per_study})" if per_study else "")
                         + ("; " + ", ".join(extra) if extra else ""))
            for label in others:
                lines.append(f"      a plateau in {label} is not pooled into the capacity above")
            for label, why in left:
                lines.append(f"      no capacity from {label}: {why}")
        missing = rates.get("without_a_rate") or []
        if missing:
            lines.append("  no growth rate (a gLV simulation needs one from elsewhere): " + ", ".join(missing))
            why = rates.get("why_without_a_rate") or {}
            lines += [f"      {name}: {why[name]}" for name in missing if name in why]
        # the study-level tripwire of #173: a flag, never a refusal, so it says what to check
        for slow in rates.get("slow_studies") or []:
            lines.append(f"  slow as a block: every rate from {slow['study']} ({slow['rates']}, the fastest "
                         f"{slow['fastest']:.4g}) is {slow['factor']:.1f} times slower than the median of the other "
                         f"studies here ({slow['others_median']:.4g}). That can be the organisms, or the study's "
                         "medium, temperature or measurement: worth checking against it before these rates are "
                         "used together")
        lines.append("")

    if result.get("steady") is not None:
        from .steady import as_text
        lines += as_text(result["steady"]).splitlines()
        lines.append("")

    skips = condensed(result["skipped"])
    pairs = [(label, reason) for label, reason in skips if about_a_pair(label, reason)]
    notes = [(label, reason) for label, reason in skips if not about_a_pair(label, reason)]
    # each line points at rows of one study, so it names the organisms as that study does, not by the
    # current name the interactions above use (#24): said, so an old name here is not read as a slip
    lines.append(f"pairs the data did not support ({len(pairs)}), named as their study names them:" if pairs
                 else "pairs the data did not support: none")
    lines += [f"  - {label}: {reason}" for label, reason in pairs]
    lines.append("")
    if notes:
        # these are notes about the INPUT, not pairs: counting them under the heading above said a
        # condition was a pair that gave no edge while an arc derived from it was reported above (#232)
        lines.append(f"notes on the data read ({len(notes)}), which are not pairs, named as their study names "
                     "them:")
        lines += [f"  - {label}: {reason}" for label, reason in notes]
        lines.append("")

    lines.append("sources (cite the studies behind the edges you use):")
    for sid, study in sorted(net.studies.items()):
        lines.append(f"  - {sid}: {study.citation or sid} "
                     f"[{study.license or 'no license stated by mGrowthDB; see the study'}]"
                     + (f" {study.url}" if study.url else ""))
    if not net.studies:
        lines.append("  none")
    return "\n".join(lines) + "\n"
