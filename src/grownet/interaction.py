"""Interaction strength from replicate growth curves.

An interaction strength compares a target species' growth with a source species present against its
growth with the source absent. The growth property is a growth curve feature chosen by the caller
(`method`, default "auc", the area under the curve; see grownet.growth.FEATURES).

Each replicate set is summarized on the log2 scale first, so no replicate is used twice:

  strength = mean(log2 property with the source) - mean(log2 property without the source)
  sd       = sqrt(sd_with^2 + sd_without^2)                     (spread of a single comparison)
  se       = sqrt(sd_with^2 / n_with + sd_without^2 / n_without) (standard error of the strength)

where sd_with and sd_without are sample standard deviations (n - 1) of the log2 values. The two sets are
independent replicates, so these are exact for the difference of the two means, and the per-replicate log2
values are returned for follow-up tests (for example a Welch t-test). The strength is the log2 ratio of
geometric means: 1 means the property doubled with the source present, -1 means it halved.

Three designs share this comparison:

  * mono versus bi-culture (`interaction_strength`): the target alone against the target with one partner.
    The arc is a direct interaction (evidence "biculture").
  * drop-out communities (`dropout_interaction_strengths`): the full community against the community
    without the source. The source can act on the target through a third species, so the arc is not
    necessarily direct (evidence "dropout"); strictly it is a hyper-arc, kept as an arc with the community
    recorded. A two-member community is the bi-culture design.
  * spent medium (`spent_medium_strength`): the target grown in the cell-free supernatant of the source
    against the target grown in the plain medium on the same carbon source. The source is not in the
    vessel, so nothing it does during the comparison reaches the target: the arc is the effect of what it
    left behind (evidence "spent_medium"). Karoline, 2026-12-20: "the idea is to report on the effect of
    media coming from one organism on another organism grown in it".

A set that did not grow is decided by the no-growth rule before any ratio: `grew` tests each replicate's
maximum against its abundance at the first time point (Karoline, register item 5). Zero growth is a
result, not an error. When the target has a positive property only with the source present
(for example it grows in bi-culture but not in monoculture), the source is required for its growth IN
THAT COMPARISON: outcome "obligate", which Karoline's decision on #16 calls an obligate commensal or
mutualist relationship. The scope is the comparison and not the organism, since the rule is evaluated per
condition and no stage asks whether the target grows without the source anywhere else.
When it has a positive property only
without the source, the source abolishes its growth, outcome "abolished". A log2 ratio is undefined in both
cases, so mean, sd, and se are None and the outcome carries the information. The integrated form reaches
"abolished" by its own route, where a fitted effect at or below -1 cancels the organism's own growth rate
and the ratio is undefined for that reason rather than because a set did not grow; `bound_rule` says
which, and only the comparison's censored arcs carry a measured bound (#201). Without growth in either set
the outcome is "no_growth". A comparison with a log2 value is "quantified". Individual replicates with a zero
or negative property within a set that also has positive replicates are left out and reported.

Comparisons that share replicates are not independent: the two values of a bi-culture pair share the
co-culture replicates, drop-out arcs to the same target share the full community replicates, and every
spent-medium arc into one recipient on one carbon source shares that recipient's control set.

Metadata matching of the replicates (condition, medium, and so on) is assumed to have happened upstream.
"""
from __future__ import annotations

import math
import statistics
from collections import Counter

from . import rates
from .growth import (
    FEATURES,
    SPIKE_FACTOR,
    check_replicate_sets,
    check_sets,
    cut,
    reached_stationary,
    shared_window,
    spike,
)
from .stats import paired

LOG = "log2"
BICULTURE = "biculture"
DROPOUT = "dropout"
SPENT_MEDIUM = "spent_medium"
QUANTIFIED, OBLIGATE, ABOLISHED, NO_GROWTH = "quantified", "obligate", "abolished", "no_growth"
# a set left empty by exclusions (for example every replicate spiked): not a growth result, never exported
UNUSABLE = "unusable"

# The no-growth rule (Karoline, register item 5, settled on #68): a species has not grown in a set when
# its maximum is not significantly above its abundance at the first time point, across the replicates of
# that set, and it did not rise by NO_GROWTH_FACTOR either. Each replicate is paired with itself: its own
# maximum, at whatever time that replicate peaks, against its own start, on a log2 scale. It is applied
# before any ratio, so a set that only drifts never produces a log ratio of two near-zero quantities
# (register item 11). Both numbers are settings, and `rule_meta` records them in every network.
NO_GROWTH_ALPHA = 0.05
# With two or three replicates a real rise often fails significance, and reading that as "no growth" turns
# an ordinary comparison into an obligate or abolished claim (measured on live studies, #37). So a set also
# counts as grown when the geometric mean of its rises, max / start per replicate, reaches this factor.
# The factor defines growth. Karoline set a medium default of 1.5, which a user can make more stringent
# (for example 2, one doubling) as an advanced setting (on #68).
NO_GROWTH_FACTOR = 1.5
NO_GROWTH_TEST = ("paired two-sided t-test of log2(maximum / first time point) per replicate against 0; "
                  "each replicate's maximum is taken at its own time")


def _feature(method: str):
    """The (times, values) -> number function behind a metric name: auc, max, or a growth rate
    ("growth_rate:easylinear:5", "growth_rate:baranyi"; grownet.rates)."""
    if method in FEATURES:
        return FEATURES[method]
    rate = rates.feature(method)
    if rate is None:
        raise ValueError(f"unknown method {method!r}; choose one of {sorted(FEATURES)} or a growth rate")
    return rate


def _check_method(method: str) -> None:
    _feature(method)


def _property(end: float, method: str):
    fn = _feature(method)

    def prop(rep, species):
        # only the metric asked for is computed: a Baranyi fit costs milliseconds per curve
        return fn(*cut(rep.curve(species), end))
    return prop


def _spike_reason(rep, species, found: dict, factor: float) -> str:
    curve = rep.curve(species)
    times = ", ".join(f"{t:g}" for t in found["times"])
    reason = (f"implausible spike: {found['ratio']:.0f} times both neighboring points (limit {factor:g}), "
              f"at {times} {curve.time_unit}; left out for this species only")
    note = rep.notes.get(species)
    return f"{reason}; {note}" if note else reason


def _log_values(reps, species, role, prop, method, skipped, spike_factor=SPIKE_FACTOR, flagged=None,
                no_growth=None) -> list:
    """log2 of the property for each replicate in a set.

    A replicate whose curve for `species` carries an implausible spike (`grownet.growth.spike`) is left
    out for that species and reported, never dropped silently; its other species still take part. A
    non-positive property is left out and reported as before.
    """
    values = []
    for i, rep in enumerate(reps):
        label = f"{species}: {role} replicate {rep.name or i}"
        found = spike(rep.curve(species), spike_factor)
        if found:
            skipped.append((label, _spike_reason(rep, species, found, spike_factor)))
            if flagged is not None:
                flagged.append({"species": species, "role": role, "replicate": rep.name or str(i),
                                "ratio": found["ratio"], "times": found["times"]})
            continue
        try:
            value = prop(rep, species)
        except rates.NoRise as e:
            # no window rises: no growth rate, and no growth, read as the non-positive property it used to
            # return was (Karoline, 2026-10-14, #293)
            skipped.append((label, f"no growth rate: {e}"))
            if no_growth is not None:
                no_growth.append(label)
            continue
        except rates.RateUnavailable as e:
            # no growth rate for this curve (too few points, a rejected fit): left out and reported, never
            # replaced by another number, and not read as no growth (#41)
            skipped.append((label, f"no growth rate: {e}"))
            continue
        if value <= 0:
            skipped.append((label, f"non-positive {method} ({value:g})"))
            if no_growth is not None:
                no_growth.append(label)
            continue
        values.append(math.log2(value))
    return values


def grew(reps, species: str, end: float, alpha: float = None, factor: float = None) -> dict:
    """Whether `species` grew in a replicate set: {"grew", "n", "p", "log2_rise", "reason"}.

    Each replicate gives one rise, log2(maximum / abundance at the first time point) within the shared
    window, with the maximum taken wherever that replicate peaks (the time of maximum abundance varies
    across replicates; Karoline, on #68). The set has grown when the mean rise is above 0 and a paired
    t-test finds it different from 0 at `alpha`, or when the mean rise reaches log2(`factor`), which is
    the geometric mean of the ratios reaching the factor. One replicate cannot be tested, so it counts as
    grown when its maximum exceeds its start; such an edge is flagged `single_replicate` anyway. A
    replicate whose start is not positive has no ratio and is left out of the rule, and a set with no
    replicate left falls back to the property itself, as before this rule existed. `alpha` of 0 switches
    the rule off; `factor` of 0 leaves the test alone.
    """
    alpha = NO_GROWTH_ALPHA if alpha is None else alpha
    factor = NO_GROWTH_FACTOR if factor is None else factor
    starts, maxima, found = [], [], 0
    for rep_ in reps:
        curve = rep_.curve(species)
        if curve is None:
            continue
        times, values = cut(curve, end)
        if not values:
            continue
        found += 1
        if values[0] > 0:
            starts.append(values[0])
            maxima.append(max(values))
    if not found:
        return {"grew": False, "n": 0, "p": None, "log2_rise": None, "reason": "no usable curve for this species"}
    if not alpha or not starts:
        return {"grew": True, "n": len(starts), "p": None, "log2_rise": None, "reason": ""}
    rises = [math.log2(m / s) for m, s in zip(maxima, starts, strict=True)]
    rise = statistics.mean(rises)
    verdict = {"n": len(rises), "log2_rise": rise, "p": None, "reason": ""}
    if len(rises) < 2:
        grew_ = rise > 0
        return {**verdict, "grew": grew_,
                "reason": "" if grew_ else "the maximum does not exceed the abundance at the first time point"}
    test = paired(rises, [0.0] * len(rises))
    verdict["p"] = test["p"]
    if rise > 0 and test["p"] < alpha:
        return {**verdict, "grew": True}
    if factor and rise >= math.log2(factor):
        return {**verdict, "grew": True}
    also = f" and did not reach {factor:g} times it" if factor else ""
    return {**verdict, "grew": False,
            "reason": f"the maximum is not significantly above the abundance at the first time point{also} "
                      f"(mean log2 rise {rise:.3g}, paired t-test p = {test['p']:.3g}, alpha {alpha:g}, "
                      f"{len(rises)} replicates)"}


def rule_meta(alpha: float = None, factor: float = None) -> dict:
    """The no-growth rule as it ran, for a network's `meta`: a reader of any obligate or abolished edge
    can see which rule produced it (Craig's agent, on #68)."""
    alpha = NO_GROWTH_ALPHA if alpha is None else alpha
    factor = NO_GROWTH_FACTOR if factor is None else factor
    return {"rule": "grown when the mean log2 rise is significantly above 0, or reaches log2(factor)",
            "test": NO_GROWTH_TEST, "alpha": alpha, "factor": factor, "applied": bool(alpha)}


def _unspiked(reps, species, spike_factor) -> list:
    """The replicates whose curve of `species` carries no implausible spike: the ones a comparison uses."""
    return [r for r in reps if not spike(r.curve(species), spike_factor)]


def no_growth_bound(reps, species: str, end: float, method: str, factor: float = None) -> dict:
    """What the no-growth rule bounds the metric of a set that did not grow by (#129).

    {"value", "factor", "start", "window", "rule"}: the rule says the geometric mean of that set's rises,
    maximum over first point, stayed under `factor`, so the geometric mean of its maxima is at most
    `factor` times the geometric mean of its starts, both measured. In the metric's own units that gives:

      * `max`: factor * x0;
      * `auc`: that bound held over the window, factor * x0 * T, since the curve stays under it;
      * a growth rate: the rate that would produce the bounded rise over the window, ln(factor) / T.

    So a censored comparison has a measured bound rather than a stated extreme. `value` is None when the
    set has no usable start to measure from.
    """
    factor = NO_GROWTH_FACTOR if factor is None else factor
    starts, spans = [], []
    # the units, which `GrowthCurve` refuses to exist without (`growth.py` raises "time unit and
    # abundance unit are required"), so they are in hand here. The rule used to print the start and the
    # window bare, and `strength_bound` is the only number a reader has for a censored pair: on the
    # corpus one such field carried 105.8 Cells/mL and another 1.687e+07 CFUs/mL and named neither, while
    # the report's next clause on the same arc prints the partner's abundance WITH its unit (#248).
    abundance_unit, time_unit = "", ""
    for rep_ in reps:
        curve = rep_.curve(species)
        if curve is None:
            continue
        abundance_unit = abundance_unit or (curve.abundance_unit or "")
        time_unit = time_unit or (curve.time_unit or "")
        times, values = cut(curve, end)
        if values and values[0] > 0:
            starts.append(values[0])
            spans.append(times[-1] - times[0])
    in_abundance = f" {abundance_unit}" if abundance_unit else ""
    in_time = f" {time_unit}" if time_unit else " time unit(s)"
    if not starts or not factor:
        return {"value": None, "factor": factor, "start": None, "window": None,
                "rule": "the no-growth rule left no measured start to bound this set by"}
    start = math.exp(statistics.mean(math.log(s) for s in starts))
    window = statistics.mean(spans) or 1.0
    if method.startswith("growth_rate"):
        value = math.log(factor) / window
        how = (f"no growth: a rise under {factor:g} times its own start over {window:g}{in_time} is a "
               f"rate under {value:.4g}" + (f" 1/{time_unit}" if time_unit else ""))
    elif method == "auc":
        value = factor * start * window
        how = (f"no growth: at most {factor:g} times its own start ({start:.4g}{in_abundance}) over "
               f"{window:g}{in_time}")
    else:
        value = factor * start
        how = f"no growth: at most {factor:g} times its own start ({start:.4g}{in_abundance})"
    return {"value": value, "factor": factor, "start": start, "window": window, "rule": how}


def _grown_values(reps, species, role, prop, method, skipped, spike_factor, flagged, no_growth, end,
                  alpha, factor) -> list:
    """The log2 values of a set, or none when the set did not grow (the no-growth rule, #37). The rule is
    judged on the replicates that are compared, without those left out for a spike, so an artifact cannot
    make a set count as grown (code review of 2026-09-28)."""
    used = _unspiked(reps, species, spike_factor)
    if not used:
        # every replicate is left out for a spike: missing data, not a growth result (see _compare)
        return _log_values(reps, species, role, prop, method, skipped, spike_factor, flagged, no_growth)
    verdict = grew(used, species, end, alpha, factor)
    if not verdict["grew"]:
        skipped.append((f"{species}: {role}", verdict["reason"] or "no growth"))
        # a replicate left out for a spike is reported here too: this path returns before `_log_values`,
        # which is the only place that reports one, so a set the rule judged on two replicates said
        # nothing at all about the third and produced no `flagged` entry, against that function's own
        # promise that such a replicate is reported and never dropped in silence (found in review,
        # 2026-12-22; no live set has this shape today)
        for i, rep in enumerate(reps):
            found = spike(rep.curve(species), spike_factor)
            if found:
                skipped.append((f"{species}: {role} replicate {rep.name or i}",
                                _spike_reason(rep, species, found, spike_factor)))
                if flagged is not None:
                    flagged.append({"species": species, "role": role, "replicate": rep.name or str(i),
                                    "ratio": found["ratio"], "times": found["times"]})
        if no_growth is not None:
            # ... and only the replicates the rule actually judged are counted as replicates without
            # growth: a spiked one is missing data, not a growth result, which is the distinction
            # `_compare` makes two lines above for UNUSABLE, and counting it here had an arc report 3
            # replicates on a side the rule judged on 2 (found in review, 2026-12-22)
            judged = {id(r) for r in used}
            no_growth.extend(f"{species}: {role} replicate {r.name or i}"
                             for i, r in enumerate(reps) if id(r) in judged)
        return []
    return _log_values(reps, species, role, prop, method, skipped, spike_factor, flagged, no_growth)


def _compare(with_log2: list, without_log2: list, zero_with: int = 0, zero_without: int = 0) -> dict:
    """The log2 set comparison shared by both designs, including the outcomes where one set has no growth.

    n_with and n_without count the replicates behind the result: the growing ones, or for the set that
    shows no growth in an obligate or abolished comparison, the replicates without growth (`zero_with`,
    `zero_without`). That set has no log2 values by definition, so counting its log2 values would call
    every such edge a single replicate (Karoline, on #47).
    """
    n_with, n_without = len(with_log2), len(without_log2)
    result = {"outcome": QUANTIFIED, "mean": None, "sd": None, "se": None, "n_with": n_with,
              "n_without": n_without, "with_log2": with_log2, "without_log2": without_log2}
    if (not with_log2 and not zero_with) or (not without_log2 and not zero_without):
        # every replicate of a set was left out (a spike, for example): absence of data, not of growth
        result["outcome"] = UNUSABLE
        return result
    if not with_log2 or not without_log2:
        result["outcome"] = OBLIGATE if with_log2 else ABOLISHED if without_log2 else NO_GROWTH
        if result["outcome"] == OBLIGATE:
            result["n_without"] = zero_without
        elif result["outcome"] == ABOLISHED:
            result["n_with"] = zero_with
        return result
    result["mean"] = statistics.mean(with_log2) - statistics.mean(without_log2)
    if n_with > 1 and n_without > 1:   # a set with one replicate has no spread to estimate
        var_with, var_without = statistics.variance(with_log2), statistics.variance(without_log2)
        result["sd"] = math.sqrt(var_with + var_without)
        result["se"] = math.sqrt(var_with / n_with + var_without / n_without)
    return result


def starts_at_zero(reps, species: str) -> bool:
    """Whether most of a set's curves of `species` are zero at their first time point: such a set cannot
    show whether the species grows, since no growth, no inoculum and counts below detection look the same
    (Karoline, 2026-09-28; SMGDB00000006's STneg monoculture is 0 throughout)."""
    firsts = [c.values[0] for c in (rep.curve(species) for rep in reps) if c is not None]
    return bool(firsts) and sum(v <= 0 for v in firsts) * 2 > len(firsts)


def stationary_verdict(reps, species: str, end: float):
    """Whether a replicate set reached stationary phase by `end`: True or False by the majority of its
    replicates (Karoline, 2026-09-28), or None when most of them cannot be judged (too few points)."""
    calls = [reached_stationary(c, end) for c in (rep.curve(species) for rep in reps) if c is not None]
    judged = [c for c in calls if c is not None]
    if not calls or len(judged) * 2 <= len(calls):
        return None
    return sum(judged) * 2 > len(judged)


def interaction_strength(mono_a, mono_b, co, species_a: str, species_b: str, method: str = "auc",
                         spike_factor: float = SPIKE_FACTOR, no_growth_alpha: float = None,
                         no_growth_factor: float = None) -> dict:
    """Interaction strength of a species pair from mono versus bi-culture replicate sets.

    mono_a, mono_b: Replicates of species_a and species_b grown alone. co: Replicates of the co-culture,
    each with a curve for species_a and species_b. method: a name in grownet.growth.FEATURES.

    Raises ValueError when the sets are not comparable (mixed units, missing species, different start
    times) or for an unknown method. Replicates with a zero or negative property are left out of that
    species' set and reported; a set left without growth gives the outcome "obligate", "abolished", or
    "no_growth" (see the module docstring).

    Each species is compared over its own window: from the common start to the earliest last time point
    of its own curves in the co-culture and alone, so the partner's monoculture, which is not part of the
    comparison, does not shorten it (Karoline, 2026-09-28, register item 26: as for drop-outs; the area
    needs an equal window on both sides, which this is).

    Returns a dict with "method", "log", "window" (start, end) over the whole design, "species_a" and
    "species_b" (each with "species", "window", "outcome", "mean", "sd", "se", "n_co", "n_mono", "co_log2",
    "mono_log2"; "mean", "sd", and
    "se" are None unless the outcome is "quantified", and "sd" and "se" are None when a set has a single
    replicate), and "skipped" as a list of (label, reason).
    """
    _check_method(method)
    problems = check_replicate_sets(mono_a, mono_b, co, species_a, species_b, strict=False)
    every = [c for rep in [*mono_a, *mono_b, *co] for c in rep.curves]
    # the design as a whole, for the record only: each species is compared over its own window below
    design = (Counter(c.times[0] for c in every).most_common(1)[0][0], min(c.times[-1] for c in every))

    result = {"method": method, "log": LOG, "window": design, "skipped": [], "flagged": []}
    for key, species, monos in (("species_a", species_a, mono_a), ("species_b", species_b, mono_b)):
        # a problem with one species (its technique, units or start times) leaves out its own arc only
        # (code review of 2026-09-28: it refused both arcs of the pair)
        reason = problems.get(species)
        if not reason:
            try:
                window = shared_window(rep.curve(species) for rep in [*co, *monos])
            except ValueError as e:
                reason = f"{species}: {e}"
        if reason:
            result[key] = {"species": species, "outcome": UNUSABLE, "reason": reason}
            continue
        end = window[1]
        prop = _property(end, method)
        zero_co, zero_mono = [], []
        co_log2 = _grown_values(co, species, "co-culture", prop, method, result["skipped"],
                                spike_factor, result["flagged"], zero_co, end, no_growth_alpha,
                                no_growth_factor)
        mono_log2 = _grown_values(monos, species, "monoculture", prop, method, result["skipped"],
                                  spike_factor, result["flagged"], zero_mono, end, no_growth_alpha,
                                  no_growth_factor)
        c = _compare(co_log2, mono_log2, len(zero_co), len(zero_mono))
        co_used, monos_used = _unspiked(co, species, spike_factor), _unspiked(monos, species, spike_factor)
        stationary = {"with": stationary_verdict(co_used, species, end),
                      "without": stationary_verdict(monos_used, species, end)}
        bound = None
        if c["outcome"] in (OBLIGATE, ABOLISHED):
            # the side that did not grow, and what the rule that said so bounds its metric by (#129)
            which = monos if c["outcome"] == OBLIGATE else co
            bound = no_growth_bound(_unspiked(which, species, spike_factor), species, end, method, no_growth_factor)
            bound["side"] = "without" if c["outcome"] == OBLIGATE else "with"
            bound["rule"] = (f"{bound['rule']}"
                             + (f" ({species} {bound['side']} the partner)" if bound["value"] else ""))
        result[key] = {"species": species, "window": window, "stationary": stationary, "bound": bound,
                       "zero_start": {"with": starts_at_zero(co_used, species),
                                      "without": starts_at_zero(monos_used, species)},
                       "outcome": c["outcome"], "mean": c["mean"],
                       "sd": c["sd"], "se": c["se"],
                       "n_co": c["n_with"], "n_mono": c["n_without"],
                       "co_log2": c["with_log2"], "mono_log2": c["without_log2"]}
    return result


def spent_medium_strength(in_spent, in_plain, species: str, method: str = "auc",
                          spike_factor: float = SPIKE_FACTOR, no_growth_alpha: float = None,
                          no_growth_factor: float = None) -> dict:
    """One organism's growth in a donor's cell-free supernatant against its growth in the plain medium.

    in_spent: Replicates of the recipient grown in the spent medium. in_plain: Replicates of the same
    organism's monoculture in the standard medium on the same carbon source, which is the control Karoline
    chose on 2026-12-20 ("the control is organism grown in standard medium"). Both sets hold a curve for
    `species` and nothing else: the donor is not in the vessel, which is what makes this a third design
    rather than a co-culture with a missing curve.

    The same comparison as the other two designs, on one species: the log2 property of each replicate over
    the window both sets share, the difference of the means, and the outcomes where one side did not grow.
    So a positive mean means the recipient did better in what the donor left behind.

    `method` is "auc" or "max" alone (Karoline, 2026-12-20): the curves may be a culture-level proxy, from
    which no growth rate is taken. The caller enforces that; this function compares what it is given.

    Returns {"method", "log", "window", "outcome", "mean", "sd", "se", "n_with", "n_without", "with_log2",
    "without_log2", "stationary", "zero_start", "bound", "skipped", "flagged"}, as `interaction_strength`
    does for one species.
    """
    _check_method(method)
    problems = check_sets([("spent medium", in_spent, [species]), ("plain medium", in_plain, [species])],
                          strict=False)
    result = {"method": method, "log": LOG, "skipped": [], "flagged": []}
    reason = problems.get(species)
    window = None
    if not reason:
        try:
            window = shared_window(rep.curve(species) for rep in [*in_spent, *in_plain])
        except ValueError as e:
            reason = f"{species}: {e}"
    if reason:
        return {**result, "window": None, "outcome": UNUSABLE, "reason": reason}
    end = window[1]
    prop = _property(end, method)
    zero_spent, zero_plain = [], []
    spent_log2 = _grown_values(in_spent, species, "spent medium", prop, method, result["skipped"],
                               spike_factor, result["flagged"], zero_spent, end, no_growth_alpha,
                               no_growth_factor)
    plain_log2 = _grown_values(in_plain, species, "plain medium", prop, method, result["skipped"],
                               spike_factor, result["flagged"], zero_plain, end, no_growth_alpha,
                               no_growth_factor)
    c = _compare(spent_log2, plain_log2, len(zero_spent), len(zero_plain))
    spent_used = _unspiked(in_spent, species, spike_factor)
    plain_used = _unspiked(in_plain, species, spike_factor)
    bound = None
    if c["outcome"] in (OBLIGATE, ABOLISHED):
        which = in_plain if c["outcome"] == OBLIGATE else in_spent
        bound = no_growth_bound(_unspiked(which, species, spike_factor), species, end, method, no_growth_factor)
        bound["side"] = "without" if c["outcome"] == OBLIGATE else "with"
        bound["rule"] = (f"{bound['rule']}"
                         + (f" ({species} in the {'plain' if c['outcome'] == OBLIGATE else 'spent'} medium)"
                            if bound["value"] else ""))
    return {**result, "species": species, "window": window, "bound": bound,
            "stationary": {"with": stationary_verdict(spent_used, species, end),
                           "without": stationary_verdict(plain_used, species, end)},
            "zero_start": {"with": starts_at_zero(spent_used, species),
                           "without": starts_at_zero(plain_used, species)},
            "outcome": c["outcome"], "mean": c["mean"], "sd": c["sd"], "se": c["se"],
            "n_with": c["n_with"], "n_without": c["n_without"],
            "with_log2": c["with_log2"], "without_log2": c["without_log2"]}


def dropout_interaction_strengths(full, dropouts: dict, method: str = "auc",
                                  spike_factor: float = SPIKE_FACTOR,
                                  no_growth_alpha: float = None, no_growth_factor: float = None) -> dict:
    """Interaction strengths from a full community and drop-out communities.

    full: Replicates of the full community, each with a curve for every member (the same members in every
    replicate). dropouts: a mapping from a removed species R to the Replicates of the community without R,
    each with a curve for every member except R. Not every member needs a drop-out set.

    For every removed species R and every remaining member X, the arc R -> X compares X in the full
    community (with R) against X in the community without R; a positive mean means R affects X positively,
    directly or indirectly. Arcs carry evidence "dropout", or "biculture" for a two-member community, and
    the sorted community members.

    Raises ValueError for an unknown method, empty or inconsistent sets (a drop-out set that still holds R
    or lacks a member, a removed species outside the community), mixed units, or different start times. A
    replicate with a zero or negative property is left out of its set and reported. An arc whose target
    grows in only one of the two sets is kept with the outcome "obligate" or "abolished"; an arc whose
    target grows in neither is skipped and reported.

    Each arc is compared over its own window: from the common start to the earliest last time point of
    the target's curves in the two sets, so one short curve elsewhere in the design does not shorten it.

    Returns a dict with "method", "log", "window" (start, end) over the whole design, "arcs" (each with
    "source", "target", "evidence", "community", "window", "outcome", "mean", "sd", "se", "n_with",
    "n_without", "with_log2", "without_log2"), "skipped" as a list of (label, reason), and "flagged" as
    in `interaction_strength`. `spike_factor` works as there.
    """
    _check_method(method)
    if not full:
        raise ValueError("no full community replicates")
    if not dropouts:
        raise ValueError("no drop-out sets")
    members = full[0].species
    outside = [r for r in dropouts if r not in members]
    if outside:
        raise ValueError(f"drop-out species {outside} not a member of the full community {sorted(members)}")
    # a problem with one member (its technique or units) leaves out the arcs to that member only (code
    # review of 2026-09-28: it refused the whole community)
    problems = check_sets([("full community", full, members)]
                          + [(f"community without {r}", reps, [m for m in members if m != r])
                             for r, reps in dropouts.items()], strict=False)
    every = [c for rep in [*full, *(r for reps in dropouts.values() for r in reps)] for c in rep.curves]
    # the design's usual first time point; a curve that starts later leaves its replicate out of its own arcs
    # only, not out of the arcs of the other members (Karoline, 2026-09-28, with the per-arc windows)
    start = Counter(c.times[0] for c in every).most_common(1)[0][0]
    end = min(c.times[-1] for c in every)

    def on_time(replicates, species):
        return [r for r in replicates if math.isclose(r.curve(species).times[0], start, abs_tol=1e-9)]

    evidence = BICULTURE if len(members) == 2 else DROPOUT
    community = sorted(members)
    result = {"method": method, "log": LOG, "window": (start, end), "arcs": [], "skipped": [], "flagged": []}

    def once(found: list, into: list) -> None:
        # the full community set takes part in several arcs; report each of its skips once
        into.extend(x for x in found if x not in into)

    for removed, reps in dropouts.items():
        without_role = f"community without {removed}"
        for target in (m for m in members if m != removed):
            if target in problems:
                result["skipped"].append((f"arc {removed} -> {target}", problems[target]))
                continue
            full_t, reps_t = on_time(full, target), on_time(reps, target)
            if not full_t or not reps_t:
                result["skipped"].append((f"arc {removed} -> {target}", f"every curve of {target} in the "
                                          f"{'full community' if not full_t else without_role} starts after "
                                          f"{start:g}; curves are compared only from a common start"))
                continue
            # each arc has its own window: the target's curves in the two sets (Karoline, on #47)
            window = shared_window(rep.curve(target) for rep in [*full_t, *reps_t])
            prop = _property(window[1], method)
            skips, flags, zero_full, zero_without = [], [], [], []
            full_log2 = _grown_values(full_t, target, "full community", prop, method, skips, spike_factor,
                                      flags, zero_full, window[1], no_growth_alpha, no_growth_factor)
            without_log2 = _grown_values(reps_t, target, without_role, prop, method, skips, spike_factor,
                                         flags, zero_without, window[1], no_growth_alpha,
                                         no_growth_factor)
            once(skips, result["skipped"])
            once(flags, result["flagged"])
            c = _compare(full_log2, without_log2, len(zero_full), len(zero_without))
            if c["outcome"] == NO_GROWTH:
                result["skipped"].append((f"arc {removed} -> {target}",
                                          f"no growth ({method}) in the full community or the {without_role}"))
                continue
            if c["outcome"] == UNUSABLE:
                result["skipped"].append((f"arc {removed} -> {target}", "every replicate of a set was left out"))
                continue
            # the same measured bound the biculture comparison carries (#129). It was computed there and
            # not here, so a censored drop-out arc reached the matrix with nothing to hold and fell back
            # to the stated extreme the release says it removed (found 2026-10-06).
            bound = None
            if c["outcome"] in (OBLIGATE, ABOLISHED):
                which = reps_t if c["outcome"] == OBLIGATE else full_t
                bound = no_growth_bound(_unspiked(which, target, spike_factor), target, window[1],
                                        method, no_growth_factor)
                bound["side"] = "without" if c["outcome"] == OBLIGATE else "with"
                where = without_role if c["outcome"] == OBLIGATE else "full community"
                if bound["value"]:
                    bound["rule"] = f"{bound['rule']} ({target} in the {where})"
            result["arcs"].append({"source": removed, "target": target, "evidence": evidence,
                                   "community": community, "window": window, "bound": bound,
                                   "stationary": {
                                       "with": stationary_verdict(_unspiked(full_t, target, spike_factor), target,
                                                                  window[1]),
                                       "without": stationary_verdict(_unspiked(reps_t, target, spike_factor),
                                                                     target, window[1])},
                                   "zero_start": {"with": starts_at_zero(_unspiked(full_t, target, spike_factor),
                                                                         target),
                                                  "without": starts_at_zero(_unspiked(reps_t, target, spike_factor),
                                                                            target)},
                                   **c})
    return result
