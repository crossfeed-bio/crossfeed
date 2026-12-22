"""Tests for the interaction strength helper (synthetic replicate curves, hand-computed values)."""
import math

import pytest

from grownet import interaction
from grownet.growth import GrowthCurve, Replicate
from grownet.interaction import dropout_interaction_strengths, grew, interaction_strength, rule_meta
from grownet.stats import welch


@pytest.fixture(autouse=True)
def _no_growth_rule_off(monkeypatch):
    """These examples predate the no-growth rule (#37) and check the ratio math, the windows, the spike
    guard and the outcomes on hand-computed curves. The rule is switched off here so each test keeps
    checking what it says it checks; `TestNoGrowthRule` covers the rule itself."""
    monkeypatch.setattr(interaction, "NO_GROWTH_ALPHA", 0.0)
    monkeypatch.setattr(interaction, "NO_GROWTH_FACTOR", 0.0)

A = "Faecalibacterium prausnitzii"
B = "Blautia hydrogenotrophica"


def _curve(species, values, times=(0, 10)):
    return GrowthCurve(species, times, values, "h", "16S copies/mL")


def _example():
    # Two-point curves over 10 h, so the area under the curve is 5 * (v0 + v1).
    mono_a = [Replicate([_curve(A, (1, 1))], "a1"),              # auc 10, max 1
              Replicate([_curve(A, (1, 3))], "a2")]              # auc 20, max 3
    mono_b = [Replicate([_curve(B, (1, 1))], "b1"),              # auc 10, max 1
              Replicate([_curve(B, (3, 5))], "b2")]              # auc 40, max 5
    co = [Replicate([_curve(A, (1, 3)), _curve(B, (1, 1))], "c1"),      # A auc 20; B auc 10
          Replicate([_curve(A, (3, 5)), _curve(B, (1, 0))], "c2")]      # A auc 40; B auc 5
    return mono_a, mono_b, co


def test_auc_default_matches_hand_computed_values():
    r = interaction_strength(*_example(), A, B)
    assert r["method"] == "auc" and r["log"] == "log2" and r["window"] == (0.0, 10.0)
    # A: log2 co = log2 20, log2 40 (mean log2 20 + 0.5, sd sqrt(0.5));
    #    log2 mono = log2 10, log2 20 (mean log2 10 + 0.5, sd sqrt(0.5))
    #    strength = 1, sd = sqrt(0.5 + 0.5) = 1, se = sqrt(0.5 / 2 + 0.5 / 2) = sqrt(0.5)
    a = r["species_a"]
    assert a["species"] == A and a["outcome"] == "quantified"
    assert a["mean"] == pytest.approx(1.0)
    assert a["sd"] == pytest.approx(1.0)
    assert a["se"] == pytest.approx(math.sqrt(0.5))
    assert (a["n_co"], a["n_mono"]) == (2, 2)
    assert a["co_log2"] == pytest.approx([math.log2(20), math.log2(40)])
    assert a["mono_log2"] == pytest.approx([math.log2(10), math.log2(20)])
    # B: log2 co = log2 10, log2 5 (mean log2 10 - 0.5, sd sqrt(0.5));
    #    log2 mono = log2 10, log2 40 (mean log2 10 + 1, sd sqrt(2))
    #    strength = -1.5, sd = sqrt(0.5 + 2) = sqrt(2.5), se = sqrt(0.5 / 2 + 2 / 2) = sqrt(1.25)
    b = r["species_b"]
    assert b["mean"] == pytest.approx(-1.5)
    assert b["sd"] == pytest.approx(math.sqrt(2.5))
    assert b["se"] == pytest.approx(math.sqrt(1.25))
    assert r["skipped"] == []


def test_max_method():
    r = interaction_strength(*_example(), A, B, method="max")
    # A: co maxima 3 and 5, mono maxima 1 and 3 -> (log2 3 + log2 5) / 2 - (0 + log2 3) / 2 = log2(5) / 2
    assert r["species_a"]["mean"] == pytest.approx(math.log2(5) / 2)
    # B: co maxima 1 and 1, mono maxima 1 and 5 -> 0 - log2(5) / 2
    assert r["species_b"]["mean"] == pytest.approx(-math.log2(5) / 2)


def test_single_replicate_per_set_has_no_sd_or_se():
    mono_a, mono_b, co = _example()
    r = interaction_strength(mono_a[:1], mono_b[:1], co[:1], A, B)
    # A: log2(20) - log2(10) = 1
    assert r["species_a"]["mean"] == pytest.approx(1.0)
    assert r["species_a"]["sd"] is None and r["species_a"]["se"] is None


def test_one_replicate_in_a_set_still_gives_no_sd():
    mono_a, mono_b, co = _example()
    r = interaction_strength(mono_a, mono_b, co[:1], A, B)
    # A: log2(20) - mean(log2 10, log2 20) = 0.5; the co-culture set has no spread to estimate
    assert r["species_a"]["mean"] == pytest.approx(0.5)
    assert r["species_a"]["sd"] is None


def test_non_positive_replicate_is_skipped():
    mono_a, mono_b, co = _example()
    co = co + [Replicate([_curve(A, (1, 1)), _curve(B, (0, 0))], "c3")]
    r = interaction_strength(mono_a, mono_b, co, A, B)
    # B's c3 area is 0: dropped from B's co-culture set only; A keeps all three co-culture replicates
    assert r["species_b"]["n_co"] == 2
    assert r["species_b"]["mean"] == pytest.approx(-1.5)
    assert r["species_a"]["n_co"] == 3
    assert r["skipped"] == [(f"{B}: co-culture replicate c3", "non-positive auc (0)")]


def test_growth_only_with_partner_is_obligate_not_an_error():
    mono_a, _, co = _example()
    mono_b = [Replicate([_curve(B, (0, 0))], "b0")]      # B does not grow alone, but grows in co-culture
    r = interaction_strength(mono_a, mono_b, co, A, B)
    b = r["species_b"]
    assert b["outcome"] == "obligate"
    assert (b["mean"], b["sd"], b["se"]) == (None, None, None)
    # the monoculture set shows no growth by definition, so its one replicate is counted (#47)
    assert (b["n_co"], b["n_mono"]) == (2, 1)
    assert r["species_a"]["outcome"] == "quantified" and r["species_a"]["mean"] == pytest.approx(1.0)
    assert r["skipped"] == [(f"{B}: monoculture replicate b0", "non-positive auc (0)")]


def test_growth_only_alone_is_abolished_and_neither_is_no_growth():
    mono_a, mono_b, _ = _example()
    co = [Replicate([_curve(A, (1, 3)), _curve(B, (0, 0))], "c1")]    # B grows alone, not with A
    assert interaction_strength(mono_a, mono_b, co, A, B)["species_b"]["outcome"] == "abolished"
    none = [Replicate([_curve(B, (0, 0))], "b0")]
    b = interaction_strength(mono_a, none, co, A, B)["species_b"]
    assert b["outcome"] == "no_growth" and b["mean"] is None


def test_curves_are_cut_to_the_shared_window():
    mono_a, mono_b, co = _example()
    # a longer co-culture curve for A: over 0 to 10 h it is identical to c1's (1, 3)
    co[0] = Replicate([_curve(A, (1, 3, 9), times=(0, 10, 20)), _curve(B, (1, 1))], "c1")
    r = interaction_strength(mono_a, mono_b, co, A, B)
    assert r["window"] == (0.0, 10.0)
    assert r["species_a"]["mean"] == pytest.approx(1.0)


def test_errors_for_method_start_time_and_units():
    mono_a, mono_b, co = _example()
    with pytest.raises(ValueError, match="unknown method 'rate'"):
        interaction_strength(mono_a, mono_b, co, A, B, method="rate")
    # B's monoculture starting later leaves out B's own arc only (code review of 2026-09-28: it refused
    # the pair); A is still compared
    late = [Replicate([_curve(B, (1, 1), times=(2, 10))], "b1")]
    r = interaction_strength(mono_a, late, co, A, B)
    assert r["species_b"]["outcome"] == "unusable" and "start at different time points" in r["species_b"]["reason"]
    assert r["species_a"]["outcome"] == "quantified"
    days = [Replicate([GrowthCurve(B, (0, 10), (1, 1), "d", "16S copies/mL")], "b1")]
    with pytest.raises(ValueError, match="mixed time units"):
        interaction_strength(mono_a, days, co, A, B)


# ---- drop-out communities (#10) ----------------------------------------------------------------------

C = "Bacteroides thetaiotaomicron"


def _community(name, areas):
    """A replicate with one two-point curve per species; `areas` maps species to (v0, v1) over 10 h."""
    return Replicate([_curve(sp, v) for sp, v in areas.items()], name)


def _dropout_example():
    # Areas are 5 * (v0 + v1).
    full = [_community("f1", {A: (1, 3), B: (1, 1), C: (1, 1)}),      # A 20, B 10, C 10
            _community("f2", {A: (3, 5), B: (1, 1), C: (1, 3)})]      # A 40, B 10, C 20
    without_c = [_community("xc1", {A: (1, 1), B: (1, 1)}),           # A 10, B 10
                 _community("xc2", {A: (1, 3), B: (1, 1)})]           # A 20, B 10
    without_b = [_community("xb1", {A: (1, 3), C: (3, 5)}),           # A 20, C 40
                 _community("xb2", {A: (3, 5), C: (7, 9)})]           # A 40, C 80
    return full, {C: without_c, B: without_b}


def _arc(result, source, target):
    return next(a for a in result["arcs"] if a["source"] == source and a["target"] == target)


def test_dropout_arcs_match_hand_computed_values():
    full, dropouts = _dropout_example()
    r = dropout_interaction_strengths(full, dropouts)
    assert r["method"] == "auc" and r["log"] == "log2" and r["window"] == (0.0, 10.0)
    assert len(r["arcs"]) == 4 and r["skipped"] == []
    # C -> A: full A log2 20, log2 40; without C log2 10, log2 20 -> mean 1, sd sqrt(0.5 + 0.5), se sqrt(0.5)
    ca = _arc(r, C, A)
    assert ca["mean"] == pytest.approx(1.0)
    assert ca["sd"] == pytest.approx(1.0)
    assert ca["se"] == pytest.approx(math.sqrt(0.5))
    assert (ca["n_with"], ca["n_without"]) == (2, 2)
    assert ca["with_log2"] == pytest.approx([math.log2(20), math.log2(40)])
    assert ca["without_log2"] == pytest.approx([math.log2(10), math.log2(20)])
    # C -> B: 10, 10 in both -> mean 0, sd 0
    cb = _arc(r, C, B)
    assert cb["mean"] == pytest.approx(0.0) and cb["sd"] == pytest.approx(0.0)
    # B -> A: A is 20, 40 with and without B -> mean 0, sd 1
    ba = _arc(r, B, A)
    assert ba["mean"] == pytest.approx(0.0) and ba["sd"] == pytest.approx(1.0)
    # B -> C: full C log2 10, log2 20; without B log2 40, log2 80 -> mean -2
    assert _arc(r, B, C)["mean"] == pytest.approx(-2.0)
    for arc in r["arcs"]:
        assert arc["evidence"] == "dropout"
        assert arc["community"] == sorted([A, B, C])


def test_two_member_community_equals_mono_versus_biculture():
    mono_a, mono_b, co = _example()
    pair = interaction_strength(mono_a, mono_b, co, A, B)
    r = dropout_interaction_strengths(co, {B: mono_a, A: mono_b})
    ba, ab = _arc(r, B, A), _arc(r, A, B)
    for arc, side in ((ba, pair["species_a"]), (ab, pair["species_b"])):
        assert arc["evidence"] == "biculture"
        assert arc["mean"] == pytest.approx(side["mean"])
        assert arc["sd"] == pytest.approx(side["sd"])
        assert arc["se"] == pytest.approx(side["se"])


def test_dropout_set_errors():
    full, dropouts = _dropout_example()
    still_has_c = {C: [_community("x", {A: (1, 1), B: (1, 1), C: (1, 1)})]}
    with pytest.raises(ValueError, match=r"community without .* holds species"):
        dropout_interaction_strengths(full, still_has_c)
    lacks_b = {C: [_community("x", {A: (1, 1)})]}
    with pytest.raises(ValueError, match=r"community without .* holds species"):
        dropout_interaction_strengths(full, lacks_b)
    outsider = {"Escherichia coli": [_community("x", {A: (1, 1), B: (1, 1), C: (1, 1)})]}
    with pytest.raises(ValueError, match="not a member of the full community"):
        dropout_interaction_strengths(full, outsider)
    uneven = full + [_community("f3", {A: (1, 1), B: (1, 1)})]
    with pytest.raises(ValueError, match="full community replicate f3 holds species"):
        dropout_interaction_strengths(uneven, dropouts)
    with pytest.raises(ValueError, match="no drop-out sets"):
        dropout_interaction_strengths(full, {})
    with pytest.raises(ValueError, match="unknown method"):
        dropout_interaction_strengths(full, dropouts, method="rate")


def test_dropout_zero_growth_gives_obligate_and_abolished_arcs():
    full, dropouts = _dropout_example()
    # C does not grow without B: B is required for C's growth (obligate), and the arc is kept
    dropouts[B] = [_community("xb1", {A: (1, 3), C: (0, 0)}), _community("xb2", {A: (3, 5), C: (0, 0)})]
    r = dropout_interaction_strengths(full, dropouts)
    bc = _arc(r, B, C)
    assert bc["outcome"] == "obligate" and bc["mean"] is None
    assert (bc["n_with"], bc["n_without"]) == (2, 2)    # both replicates without B show no growth
    assert _arc(r, C, A)["outcome"] == "quantified"
    assert len(r["arcs"]) == 4
    # C grows only without B: B abolishes C's growth
    full, dropouts = _dropout_example()
    full = [_community("f1", {A: (1, 3), B: (1, 1), C: (0, 0)}), _community("f2", {A: (3, 5), B: (1, 1), C: (0, 0)})]
    r = dropout_interaction_strengths(full, {B: dropouts[B]})
    assert _arc(r, B, C)["outcome"] == "abolished"


def test_dropout_arc_without_growth_in_either_set_is_skipped():
    full, dropouts = _dropout_example()
    full = [_community("f1", {A: (1, 3), B: (1, 1), C: (0, 0)}), _community("f2", {A: (3, 5), B: (1, 1), C: (0, 0)})]
    dropouts[B] = [_community("xb1", {A: (1, 3), C: (0, 0)}), _community("xb2", {A: (3, 5), C: (0, 0)})]
    r = dropout_interaction_strengths(full, dropouts)
    assert {(a["source"], a["target"]) for a in r["arcs"]} == {(C, A), (C, B), (B, A)}
    reason = dict(r["skipped"])[f"arc {B} -> {C}"]
    assert reason == f"no growth (auc) in the full community or the community without {B}"


def test_dropout_full_community_skip_is_reported_once():
    full, dropouts = _dropout_example()
    # B does not grow in full community replicate f2: its arcs from C use f1 only, reported once
    full[1] = _community("f2", {A: (3, 5), B: (0, 0), C: (1, 3)})
    r = dropout_interaction_strengths(full, dropouts)
    assert r["skipped"] == [(f"{B}: full community replicate f2", "non-positive auc (0)")]
    cb = _arc(r, C, B)
    assert (cb["n_with"], cb["mean"], cb["sd"]) == (1, 0.0, None)


# ---- implausible spikes (#39) --------------------------------------------------------------------

def _spiked(species, base):
    """A two-point-like curve with one absurd point in the middle; its area is dominated by the spike."""
    return GrowthCurve(species, (0, 5, 10), (base, base * 1e5, base), "h", "16S copies/mL")


def test_a_spiked_monoculture_replicate_is_left_out_and_reported():
    mono_a, mono_b, co = _example()
    mono_b = mono_b + [Replicate([_spiked(B, 1.0)], "b_spike")]
    # the co-culture and monoculture curves must share the time window: extend the others to 10 h is
    # already true (two-point curves over 0 to 10 h)
    r = interaction_strength(mono_a, mono_b, co, A, B)
    assert r["species_b"]["n_mono"] == 2                     # the spiked replicate did not count
    assert r["species_b"]["mean"] == pytest.approx(-1.5)     # the same as without it
    label, reason = next(s for s in r["skipped"] if "b_spike" in s[0])
    assert label == f"{B}: monoculture replicate b_spike"
    assert "implausible spike" in reason and "at 5 h" in reason
    assert r["flagged"] == [{"species": B, "role": "monoculture", "replicate": "b_spike",
                             "ratio": pytest.approx(1e5), "times": [5.0]}]


def test_a_spiked_curve_is_left_out_for_its_species_only():
    mono_a, mono_b, co = _example()
    co = co + [Replicate([_curve(A, (2, 2)), _spiked(B, 1.0)], "c_spike")]
    r = interaction_strength(mono_a, mono_b, co, A, B)
    assert r["species_a"]["n_co"] == 3       # A's curve in that replicate still counts
    assert r["species_b"]["n_co"] == 2       # B's spiked curve does not


def test_spike_factor_zero_keeps_everything():
    mono_a, mono_b, co = _example()
    mono_b = mono_b + [Replicate([_spiked(B, 1.0)], "b_spike")]
    r = interaction_strength(mono_a, mono_b, co, A, B, spike_factor=0)
    assert r["species_b"]["n_mono"] == 3 and r["flagged"] == []


def test_the_note_about_alternatives_is_carried_into_the_report():
    mono_a, mono_b, co = _example()
    note = "other measurements ...: community fc clean"
    flagged = Replicate([_spiked(B, 1.0)], "b_spike", {B: note})
    r = interaction_strength(mono_a, mono_b + [flagged], co, A, B)
    reason = dict(r["skipped"])[f"{B}: monoculture replicate b_spike"]
    assert reason.endswith("community fc clean")


def test_abolished_counts_the_replicates_without_growth():
    mono_a, mono_b, _ = _example()
    co = [Replicate([_curve(A, (1, 3)), _curve(B, (0, 0))], "c1"),
          Replicate([_curve(A, (1, 3)), _curve(B, (0, 0))], "c2")]
    b = interaction_strength(mono_a, mono_b, co, A, B)["species_b"]
    assert b["outcome"] == "abolished" and (b["n_co"], b["n_mono"]) == (2, 2)


def test_each_dropout_arc_has_its_own_window():
    full, dropouts = _dropout_example()
    # C's curves in the drop-out without B end at 5 h; only the arc B -> C is cut there
    dropouts[B] = [Replicate([_curve(A, (1, 3)), _curve(C, (3, 4), times=(0, 5))], "xb1"),
                   Replicate([_curve(A, (3, 5)), _curve(C, (7, 8), times=(0, 5))], "xb2")]
    r = dropout_interaction_strengths(full, dropouts)
    assert r["window"] == (0.0, 5.0)                       # the design as a whole
    assert _arc(r, C, A)["window"] == (0.0, 10.0) and _arc(r, B, A)["window"] == (0.0, 10.0)
    bc = _arc(r, B, C)
    assert bc["window"] == (0.0, 5.0)
    # full C cut at 5 h: f1 (1, 1) has area 5, f2 (1, 3) is 1 then 2 at 5 h, area 7.5;
    # without B: xb1 (3, 4) area 17.5, xb2 (7, 8) area 37.5
    expected = (math.log2(5) + math.log2(7.5)) / 2 - (math.log2(17.5) + math.log2(37.5)) / 2
    assert bc["mean"] == pytest.approx(expected)
    # C -> A keeps the full 10 h: unchanged from the hand-computed value
    assert _arc(r, C, A)["mean"] == pytest.approx(1.0)


def test_a_set_emptied_by_exclusions_is_not_read_as_no_growth():
    # SMGDB00000013: every monoculture replicate was left out by the spike guard, and the empty set was
    # read as "no growth", which made the edge look obligate
    mono_a, _, co = _example()
    spiked = [Replicate([_curve(B, (1, 1000, 1, 1, 1), times=(0, 1, 2, 3, 4))], f"b{i}") for i in (0, 1)]
    co4 = [Replicate([_curve(A, (1, 3, 3, 3, 3), times=(0, 1, 2, 3, 4)),
                      _curve(B, (1, 3, 3, 3, 3), times=(0, 1, 2, 3, 4))], "c1")]
    mono_a4 = [Replicate([_curve(A, (1, 1, 1, 1, 1), times=(0, 1, 2, 3, 4))], "a1")]
    b = interaction_strength(mono_a4, spiked, co4, A, B)["species_b"]
    assert b["outcome"] == "unusable" and b["mean"] is None


# ---- the no-growth rule (#37, Karoline's register item 5) ----------------------------------------

class TestNoGrowthRule:
    """The rule itself, with the autouse switch-off lifted."""

    @pytest.fixture(autouse=True)
    def _rule_on(self, monkeypatch):
        monkeypatch.setattr(interaction, "NO_GROWTH_ALPHA", 0.05)
        monkeypatch.setattr(interaction, "NO_GROWTH_FACTOR", 1.5)

    @staticmethod
    def _set(species, series):
        return [Replicate([_curve(species, values)], f"r{i}") for i, values in enumerate(series)]

    def test_a_clearly_growing_set_has_grown(self):
        # every replicate rises a hundredfold: the maxima are far above the starts
        reps = self._set(A, [(1, 100), (1, 120), (1, 90)])
        assert grew(reps, A, 10.0)["grew"]

    def test_a_flat_set_has_not_grown_and_the_reason_says_why(self):
        reps = self._set(A, [(1, 1), (1, 1.05), (1, 0.95)])
        verdict = grew(reps, A, 10.0)
        assert not verdict["grew"] and verdict["n"] == 3
        assert "not significantly above" in verdict["reason"] and "1.5 times" in verdict["reason"]

    def test_a_declining_set_has_not_grown(self):
        # the maximum is the inoculum, as in the SMGDB00000013 monocultures
        assert not grew(self._set(A, [(100, 1), (120, 2), (90, 1)]), A, 10.0)["grew"]

    def test_a_rise_that_misses_significance_but_reaches_the_factor_counts_as_growth(self):
        # rises log2(1/1) = 0 and log2(8/1) = 3: mean 1.5, at least log2(1.5) = 0.585 (geometric mean of the
        # ratios sqrt(8) = 2.83, above 1.5). The paired test on 0, 3 has t = 1.5 / (2.12 / sqrt(2)) = 1 with
        # df 1, p = 0.5. Without the factor, an ordinary comparison would be called obligate (#37)
        reps = self._set(A, [(1, 1), (1, 8)])
        verdict = grew(reps, A, 10.0)
        assert verdict["grew"] and verdict["p"] == pytest.approx(0.5) and verdict["log2_rise"] == pytest.approx(1.5)

    def test_each_replicate_peaks_at_its_own_time(self):
        # replicate 1 peaks at 5 h, replicate 2 at 10 h (Karoline, on #68: the time of maximum abundance
        # varies across replicates). Each rise is log2(8 / 1) = 3, so the differences do not vary and the
        # test gives p = 0. At one shared time point the rises would be 3 and 1 at 5 h, or 1 and 3 at 10 h.
        times = (0, 5, 10)
        reps = [Replicate([_curve(A, (1, 8, 2), times)], "r1"), Replicate([_curve(A, (1, 2, 8), times)], "r2")]
        verdict = grew(reps, A, 10.0, factor=0.0)                       # the test alone decides here
        assert verdict["grew"] and verdict["log2_rise"] == pytest.approx(3.0) and verdict["p"] == 0.0

    def test_pairing_removes_the_spread_between_inocula(self):
        # inocula 1, 10, 100 each rise 1.5 times: every log2 rise is log2(1.5) = 0.585, so the paired test
        # gives p = 0. Comparing the maxima (1.5, 15, 150) with the starts (1, 10, 100) as unrelated samples,
        # Welch's test gives t = 18.5 / sqrt((6743.25 + 2997) / 3) = 0.325 with df 3.48, p = 0.76, because
        # the inocula differ far more than each replicate rose.
        reps = self._set(A, [(1, 1.5), (10, 15), (100, 150)])
        verdict = grew(reps, A, 10.0, factor=0.0)
        assert verdict["grew"] and verdict["p"] == 0.0
        assert welch([1.5, 15, 150], [1, 10, 100])["p"] == pytest.approx(0.764, abs=0.005)

    def test_one_replicate_cannot_carry_the_factor_for_the_set(self):
        # ratios 1, 1, 3: their arithmetic mean is 1.67, but the geometric mean is 3 ** (1/3) = 1.44, below
        # 1.5 (mean log2 rise 1.585 / 3 = 0.528 < 0.585). The paired test on 0, 0, 1.585 gives t = 1, p = 0.42.
        verdict = grew(self._set(A, [(1, 1), (1, 1), (1, 3)]), A, 10.0)
        assert not verdict["grew"] and verdict["log2_rise"] == pytest.approx(math.log2(3) / 3)
        assert verdict["p"] == pytest.approx(1 - 1 / math.sqrt(3), abs=1e-3)

    def test_the_default_factor_is_medium_and_a_user_can_make_it_stringent(self):
        # the SMGDB00000013 shape (Comamonas in co-culture): ratios 1.35, 2.50, 2.25, geometric mean
        # 7.594 ** (1/3) = 1.97, which the paired test cannot resolve at three replicates. It has grown at the
        # default 1.5 and not at a factor of 2 (Karoline chose 1.5 on #68 so that this edge stays quantified)
        reps = self._set(A, [(1, 1.35), (1, 2.5), (1, 2.25)])
        default = grew(reps, A, 10.0)
        assert default["grew"] and default["p"] > 0.05
        assert 2 ** default["log2_rise"] == pytest.approx(1.966, abs=1e-3)
        assert not grew(reps, A, 10.0, factor=2.0)["grew"]

    def test_factor_zero_leaves_the_test_alone(self):
        # the rise of 0 and 3 from before, which only the factor called growth
        assert not grew(self._set(A, [(1, 1), (1, 8)]), A, 10.0, factor=0.0)["grew"]

    def test_a_start_without_a_ratio_is_left_out_of_the_rule(self):
        # a start of 0 has no log2 rise, so the rule cannot run on these replicates and the set falls back
        # to its growth property, as before the rule existed
        verdict = grew(self._set(A, [(0, 5), (0, 6)]), A, 10.0)
        assert verdict["grew"] and verdict["n"] == 0

    def test_one_replicate_cannot_establish_an_absence_of_growth(self):
        # the test needs two per side, so the rule falls back to the values themselves
        assert grew(self._set(A, [(1, 5)]), A, 10.0)["grew"]
        assert not grew(self._set(A, [(5, 5)]), A, 10.0)["grew"]

    def test_alpha_zero_switches_the_rule_off(self):
        assert grew(self._set(A, [(1, 1), (1, 1)]), A, 10.0, alpha=0.0)["grew"]

    def test_a_species_growing_only_in_co_culture_is_obligate(self):
        mono = self._set(B, [(1, 1), (1, 1.02), (1, 0.98)])       # flat alone
        mono_a = self._set(A, [(1, 40), (1, 45), (1, 50)])
        co = [Replicate([_curve(A, (1, 40)), _curve(B, (1, 60))], "c1"),
              Replicate([_curve(A, (1, 45)), _curve(B, (1, 70))], "c2"),
              Replicate([_curve(A, (1, 50)), _curve(B, (1, 65))], "c3")]
        side = interaction_strength(mono_a, mono, co, A, B)["species_b"]
        assert side["outcome"] == "obligate" and side["mean"] is None
        assert (side["n_co"], side["n_mono"]) == (3, 3)           # the flat replicates are counted

    def test_a_set_that_only_drifts_never_reaches_a_ratio(self):
        flat = self._set(A, [(1, 1), (1, 1.01), (1, 0.99)])
        r = interaction_strength(flat, self._set(B, [(1, 1), (1, 1.01), (1, 0.99)]),
                                 [Replicate([_curve(A, (1, 1)), _curve(B, (1, 1))], "c1"),
                                  Replicate([_curve(A, (1, 1.01)), _curve(B, (1, 0.99))], "c2"),
                                  Replicate([_curve(A, (1, 0.99)), _curve(B, (1, 1.01))], "c3")], A, B)
        assert r["species_a"]["outcome"] == "no_growth" and r["species_b"]["outcome"] == "no_growth"
        assert any("not significantly above" in reason for _, reason in r["skipped"])


def test_the_rule_as_it_ran_is_recorded():
    meta = rule_meta(0.01, 4.0)
    assert (meta["alpha"], meta["factor"], meta["applied"]) == (0.01, 4.0, True)
    assert "paired" in meta["test"] and "its own time" in meta["test"]
    assert rule_meta(0.0, 2.0)["applied"] is False


def _measured(species, values, technique):
    return GrowthCurve(species, (0, 10), values, "h", "Cells/mL", technique)


def test_a_monoculture_is_compared_only_with_a_co_culture_measured_the_same_way():
    # Karoline, 2026-09-27: flow cytometry alone against qPCR in co-culture, both in Cells/mL, is not
    # compared: an effect could be the change of technique rather than the partner
    mono_a = [Replicate([_measured(A, (1, 1.4), "fc")], f"a{i}") for i in range(2)]
    mono_b = [Replicate([_measured(B, (1, 1.4), "qpcr")], f"b{i}") for i in range(2)]
    co = [Replicate([_measured(A, (1, 3), "qpcr"), _measured(B, (1, 1.4), "qpcr")], f"c{i}") for i in range(2)]
    # only A's arc is refused, with the reason; B is measured by qPCR on both sides and still compared
    # (code review of 2026-09-28: the mismatch of one species refused the whole pair)
    r = interaction_strength(mono_a, mono_b, co, A, B)
    reason = r["species_a"]["reason"]
    assert r["species_a"]["outcome"] == "unusable" and "measured by different techniques" in reason
    assert "fc: " in reason and "qpcr: " in reason and A in reason
    assert r["species_b"]["outcome"] == "quantified"


def test_different_species_may_be_measured_by_different_techniques():
    # A by qPCR on both sides, B by plating on both sides: each species is compared with itself
    mono_a = [Replicate([_measured(A, (1, 1.4), "qpcr")], f"a{i}") for i in range(2)]
    mono_b = [Replicate([_measured(B, (1, 1.4), "plates")], f"b{i}") for i in range(2)]
    co = [Replicate([_measured(A, (1, 3), "qpcr"), _measured(B, (1, 1.4), "plates")], f"c{i}") for i in range(2)]
    r = interaction_strength(mono_a, mono_b, co, A, B)
    assert r["species_a"]["outcome"] == "quantified"


def test_each_species_of_a_pair_is_compared_over_its_own_window():
    # Karoline (2026-09-28, register item 26): the partner's monoculture is not part of the comparison, so
    # it does not shorten the window. B alone is followed to 5 h only; A (alone and together) to 10 h.
    # A: co areas 5*(1+3)=20 and 5*(3+5)=40, mono 10 and 20 over 0-10 h -> +1, as over the full curves.
    # Under the old design-wide window (0-5 h) A's co areas were 2.5*(1+2)=7.5 and 2.5*(3+4)=17.5 against
    # mono 5 and 2.5*(1+2)=7.5, giving (log2(7.5/5) + log2(17.5/7.5)) / 2 = +0.90 instead.
    mono_a, _, co = _example()
    short_b = [Replicate([_curve(B, (1, 2), times=(0, 5))], "b1"), Replicate([_curve(B, (2, 3), times=(0, 5))], "b2")]
    r = interaction_strength(mono_a, short_b, co, A, B)
    assert r["species_a"]["window"] == (0.0, 10.0) and r["species_b"]["window"] == (0.0, 5.0)
    assert r["species_a"]["mean"] == pytest.approx(1.0)


# ---- stationary phase, with max as the measure (Karoline 2026-09-28, register item 27) ----------------

from grownet.derive import stationary_cautions  # noqa: E402
from grownet.growth import reached_stationary  # noqa: E402
from grownet.interaction import stationary_verdict  # noqa: E402

T = (0, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20)                 # 11 points over 20 h; the last fifth is 16 to 20 h


def test_a_plateau_is_stationary_and_a_curve_still_rising_is_not():
    plateau = _curve(A, (1, 2, 5, 9, 10, 10, 10, 10, 10, 10.2, 10.3), T)   # rise 9.3; 16 to 20 h adds 0.3
    rising = _curve(A, (1, 1.5, 2, 3, 4, 5, 6, 7, 8, 9, 10), T)             # 16 to 20 h adds 2 of a rise of 9
    declining = _curve(A, (1, 4, 9, 10, 9, 8, 7, 6, 5, 4, 3), T)           # a decline has stopped growing
    assert reached_stationary(plateau, 20) is True and reached_stationary(declining, 20) is True
    assert reached_stationary(rising, 20) is False


def test_a_diauxic_pause_is_not_stationary_when_a_second_rise_follows():
    # growth to 5 by 4 h, a pause from 4 to 10 h, a second rise to 10 by 14 h, then flat to 20 h
    diauxic = _curve(A, (1, 3, 5, 5, 5, 5, 8, 10, 10, 10, 10), T)
    # judged at 10 h, inside the pause (six points, 0 to 10 h): the last fifth, 8 to 10 h, is flat, but the
    # curve later reaches 10, above 5 + 10% of its rise of 4, so the pause is not stationary
    assert reached_stationary(diauxic, 10) is False
    # judged at 20 h, both phases inside the window: 16 to 20 h is flat and nothing follows, so stationary
    assert reached_stationary(diauxic, 20) is True


def test_a_sparse_curve_is_not_judged():
    four_points = _curve(A, (1, 100, 120, 118), (0, 10, 20, 30))  # study 8's shape: 0, 10, 20 and 30 h
    assert reached_stationary(four_points, 30) is None


def test_a_set_follows_the_majority_and_the_caution_needs_max_and_a_disagreement():
    flat, rising = (1, 2, 5, 9, 10, 10, 10, 10, 10, 10, 10), (1, 1.5, 2, 3, 4, 5, 6, 7, 8, 9, 10)
    two_of_three = [Replicate([_curve(A, flat, T)], "r1"), Replicate([_curve(A, flat, T)], "r2"),
                    Replicate([_curve(A, rising, T)], "r3")]
    assert stationary_verdict(two_of_three, A, 20) is True
    assert stationary_cautions({"with": True, "without": False}, "max", "quantified") == ["stationary_phase_differs"]
    assert stationary_cautions({"with": True, "without": None}, "max", "quantified") == ["stationary_unchecked"]
    assert stationary_cautions({"with": True, "without": True}, "max", "quantified") == []
    assert stationary_cautions({"with": True, "without": False}, "auc", "quantified") == []      # max only


def test_an_obligate_arc_whose_monoculture_is_zero_from_the_start_is_cautioned():
    # SMGDB00000006's STneg (Karoline, 2026-09-28: "Obligate, with a caution"): the monoculture reads 0 at
    # every point, the first included, so no growth cannot be told from no inoculum or counts below detection
    from grownet.derive import zero_start_cautions
    from grownet.interaction import starts_at_zero
    zero = [Replicate([_curve(A, (0, 0))], "m1"), Replicate([_curve(A, (0, 0))], "m2")]
    grown = [Replicate([_curve(A, (0.1, 0.3))], "c1"), Replicate([_curve(A, (0.1, 0.4))], "c2")]
    assert starts_at_zero(zero, A) is True and starts_at_zero(grown, A) is False
    assert zero_start_cautions({"with": False, "without": True}, "obligate") == ["zero_at_start"]
    assert zero_start_cautions({"with": True, "without": False}, "abolished") == ["zero_at_start"]
    assert zero_start_cautions({"with": False, "without": True}, "quantified") == []      # a ratio was taken
    # a monoculture that starts above zero and does not grow is an ordinary obligate arc, without the caution
    assert zero_start_cautions({"with": False, "without": False}, "obligate") == []


def test_units_are_checked_per_species_not_across_them():
    # code review of 2026-09-28: A counted as 16S copies/mL on both sides and B as CFU/mL on both sides
    # was refused as "mixed abundance units", though each species is compared only with itself
    def c(species, values, unit):
        return GrowthCurve(species, (0, 10), values, "h", unit)
    mono_a = [Replicate([c(A, (1, 1), "16S copies/mL")], "a1"), Replicate([c(A, (1, 3), "16S copies/mL")], "a2")]
    mono_b = [Replicate([c(B, (1, 1), "CFU/mL")], "b1"), Replicate([c(B, (3, 5), "CFU/mL")], "b2")]
    co = [Replicate([c(A, (1, 3), "16S copies/mL"), c(B, (1, 1), "CFU/mL")], "c1"),
          Replicate([c(A, (3, 5), "16S copies/mL"), c(B, (1, 0), "CFU/mL")], "c2")]
    r = interaction_strength(mono_a, mono_b, co, A, B)
    assert r["species_a"]["mean"] == pytest.approx(1.0)       # as in the hand-computed example above
    # a species whose own curves mix units is still refused, alone
    mixed = [Replicate([c(A, (1, 1), "CFU/mL")], "a1"), Replicate([c(A, (1, 3), "16S copies/mL")], "a2")]
    r = interaction_strength(mixed, mono_b, co, A, B)
    assert r["species_a"]["outcome"] == "unusable" and "mixed abundance units" in r["species_a"]["reason"]


def test_a_spiked_replicate_cannot_make_a_set_count_as_grown():
    # code review of 2026-09-28: two replicates stay flat and a third carries a spike; the no-growth rule
    # once saw the spike's rise and called the set grown, then the spike was left out and a ratio was taken
    # between replicates that did not grow. Judged without the spiked replicate, the set did not grow.
    from grownet.interaction import _grown_values
    flat = (1, 1, 1, 1, 1)
    reps = [Replicate([_curve(A, flat, times=(0, 1, 2, 3, 4))], "r1"),
            Replicate([_curve(A, flat, times=(0, 1, 2, 3, 4))], "r2"),
            Replicate([_curve(A, (1, 1, 1e5, 1, 1), times=(0, 1, 2, 3, 4))], "spiked")]
    skipped, zero = [], []
    values = _grown_values(reps, A, "monoculture", lambda rep, sp: 1.0, "auc", skipped, 100.0, [], zero, 4.0,
                           0.05, 1.5)
    assert values == [] and any("did not reach" in r or "does not exceed" in r for _, r in skipped)



def test_one_members_technique_mismatch_leaves_out_its_own_arcs_only():
    # code review of 2026-09-28: B measured by qPCR in the full community and by plating without C refused
    # the whole community. Now only the arcs to B are left out, with the reason; C -> A is +1 as above.
    full, dropouts = _dropout_example()
    dropouts[C] = [Replicate([c if c.species != B else GrowthCurve(B, c.times, c.values, "h", "16S copies/mL",
                                                                  "plates") for c in rep.curves], rep.name)
                   for rep in dropouts[C]]
    r = dropout_interaction_strengths(full, dropouts)
    assert _arc(r, C, A)["mean"] == pytest.approx(1.0)
    assert not any(a["target"] == B for a in r["arcs"])
    assert any(label.endswith(f"-> {B}") and "measured by different techniques" in reason
               for label, reason in r["skipped"])


def test_a_monoculture_that_never_rises_has_no_rate_and_still_makes_the_arc_obligate():
    """Karoline, 2026-10-14, #293: "No rate, still no growth". B's monocultures fall (exp(-0.1 t), so every
    window's slope is -0.1 and none rises), and B grows with A (exp(0.3 t)). B's monocultures have no growth
    rate, and are read as not grown, so the arc is obligate as it was when they returned the slope -0.1;
    left out as curves without a rate (#41), the comparison would have had no monoculture set and no arc
    (live: three obligate arcs of SMGDB00000014)."""
    times = tuple(float(t) for t in range(10))

    def curve(species, rate, start=1e6):
        return GrowthCurve(species, times, tuple(start * math.exp(rate * t) for t in times), "h", "Cells/mL")
    mono_a = [Replicate([curve(A, 0.3)], f"a{i}") for i in range(3)]
    mono_b = [Replicate([curve(B, -0.1)], f"b{i}") for i in range(3)]
    co = [Replicate([curve(A, 0.3), curve(B, 0.3)], f"c{i}") for i in range(3)]
    r = interaction_strength(mono_a, mono_b, co, A, B, method="growth_rate:easylinear:5")
    assert r["species_b"]["outcome"] == "obligate"
    reasons = [why for label, why in r["skipped"] if label.startswith(f"{B}: monoculture")]
    assert len(reasons) == 3 and all(why.startswith("no growth rate: no window rises") for why in reasons)


def test_a_censored_bound_and_its_reason_rest_on_the_same_replicates():
    """`_grown_values` judges the no-growth rule on the replicates WITHOUT an implausible spike, "so an
    artifact cannot make a set count as grown", and then measured the bound over the whole set, artifact
    included. The published `strength_bound` and `bound_rule` -- the only number a reader has for a
    censored arc -- then came from a different set than the reason printed beside it: a spike at a start a
    thousand times higher gave a bound of 60 where the set the rule judged gives 6, and the reason said
    "2 replicates" (found in review, 2026-12-22; no live set has this shape today).

    The spiked replicate is also reported now, and counted as missing data rather than as a replicate
    without growth: this path returns before `_log_values`, which is the only place that reports a spike,
    so the arc said 3 replicates on a side the rule judged on 2 and carried no `flagged` entry at all.
    """
    times = (0.0, 1.0, 2.0, 4.0)
    flat = GrowthCurve("X", times, (1.0, 1.0, 1.0, 1.0), "h", "OD600")
    spiked = GrowthCurve("X", times, (1000.0, 1.0, 500.0, 1.0), "h", "OD600")
    reps = [Replicate([flat], "r1"), Replicate([flat], "r2"), Replicate([spiked], "r3")]
    skipped, flagged, no_growth = [], [], []
    values = interaction._grown_values(reps, "X", "the set", "max", "max", skipped,
                                       interaction.SPIKE_FACTOR, flagged, no_growth, 4.0, 0.05, 1.5)
    assert values == []
    # the two the rule judged, not the three in the set
    assert len(no_growth) == 2, no_growth
    # and the third is reported, with its ratio
    assert any("implausible spike" in reason for _, reason in skipped), skipped
    assert [f["replicate"] for f in flagged] == ["r3"], flagged
    # the bound rests on the judged set: its start is 1, not the spike's 1000
    bound = interaction.no_growth_bound(interaction._unspiked(reps, "X", interaction.SPIKE_FACTOR), "X",
                                       4.0, "max", 1.5)
    assert bound["start"] == 1.0, bound
    whole = interaction.no_growth_bound(reps, "X", 4.0, "max", 1.5)
    assert whole["start"] > 1.0, whole
