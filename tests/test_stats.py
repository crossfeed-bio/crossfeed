"""The reported statistics, checked against printed tables and hand-computed values."""
import math

import pytest

from grownet.stats import (
    benjamini_hochberg,
    benjamini_yekutieli,
    incomplete_beta,
    paired,
    t_cdf,
    t_sf,
    welch,
)


@pytest.mark.parametrize("df, critical", [(1, 12.706), (2, 4.303), (4, 2.776), (10, 2.228), (30, 2.042)])
def test_t_distribution_matches_printed_two_sided_critical_values(df, critical):
    assert 2 * (1 - t_cdf(critical, df)) == pytest.approx(0.05, abs=5e-4)


def test_t_distribution_is_symmetric_and_centered():
    assert t_cdf(0.0, 5) == pytest.approx(0.5)
    assert t_cdf(-1.3, 7) == pytest.approx(1 - t_cdf(1.3, 7))


def test_incomplete_beta_edge_values():
    assert incomplete_beta(2, 3, 0) == 0 and incomplete_beta(2, 3, 1) == 1
    # I_x(1, 1) = x (the uniform distribution)
    assert incomplete_beta(1, 1, 0.37) == pytest.approx(0.37)


def test_welch_on_a_hand_computed_example():
    # x: 1, 2, 3 (mean 2, var 1); y: 4, 6 (mean 5, var 2); se^2 = 1/3 + 2/2 = 4/3
    # df = (4/3)^2 / ((1/3)^2 / 2 + 1^2 / 1) = (16/9) / (1/18 + 1) = 32/19
    result = welch([1, 2, 3], [4, 6])
    assert result["t"] == pytest.approx(-3 / math.sqrt(4 / 3))
    assert result["df"] == pytest.approx(32 / 19)
    assert 0 < result["p"] < 1


def test_welch_needs_two_values_per_side():
    assert welch([1.0], [2.0, 3.0]) is None


def test_welch_without_spread():
    assert welch([1.0, 1.0], [2.0, 2.0])["p"] == 0.0
    assert welch([1.0, 1.0], [1.0, 1.0])["p"] == 1.0


def test_paired_on_a_hand_computed_example():
    # differences 2, 3, 2: mean 7/3, sd 1/sqrt(3), so t = (7/3) / ((1/sqrt(3)) / sqrt(3)) = 7 with df 2.
    # For df 2 the two-sided p is 1 - t / sqrt(t^2 + 2) = 1 - 7 / sqrt(51) = 0.0198
    result = paired([3, 5, 4], [1, 2, 2])
    assert result["t"] == pytest.approx(7.0) and result["df"] == 2
    assert result["p"] == pytest.approx(1 - 7 / math.sqrt(51))


def test_paired_needs_two_pairs_and_equal_lengths():
    assert paired([1.0], [2.0]) is None
    with pytest.raises(ValueError):
        paired([1.0, 2.0], [1.0])


def test_paired_without_spread():
    assert paired([3.0, 4.0], [1.0, 2.0])["p"] == 0.0                   # every difference is 2
    assert paired([1.0, 2.0], [1.0, 2.0])["p"] == 1.0


def test_benjamini_hochberg_on_a_textbook_example():
    # p = 0.01, 0.04, 0.03, 0.005 (m = 4); sorted 0.005, 0.01, 0.03, 0.04 -> 0.02, 0.02, 0.04, 0.04
    assert benjamini_hochberg([0.01, 0.04, 0.03, 0.005]) == pytest.approx([0.02, 0.04, 0.04, 0.02])


def test_benjamini_hochberg_skips_untested_entries():
    adjusted = benjamini_hochberg([0.01, None, 0.04])
    assert adjusted[1] is None
    assert adjusted[0] == pytest.approx(0.02) and adjusted[2] == pytest.approx(0.04)


def test_benjamini_yekutieli_scales_by_the_harmonic_sum():
    # m = 4: c = 1 + 1/2 + 1/3 + 1/4 = 25/12; the Benjamini-Hochberg values 0.02, 0.04, 0.04, 0.02 times c
    c = 25 / 12
    assert benjamini_yekutieli([0.01, 0.04, 0.03, 0.005]) == pytest.approx([0.02 * c, 0.04 * c, 0.04 * c, 0.02 * c])
    assert benjamini_yekutieli([0.9, 0.95]) == pytest.approx([1.0, 1.0])       # capped at 1
    assert benjamini_yekutieli([0.01, None])[1] is None


def test_a_small_p_value_is_the_tail_itself_and_not_one_minus_the_rest():
    """`incomplete_beta` is accurate far into the small -- about 1e-12 relative against scipy's `betainc`
    even at 1e-296 -- and both tests threw that away by taking the tail as `1 - t_cdf(t, df)`: the round
    trip `1 - (1 - tail)` loses every tail under about 1e-16. A 5-against-5 comparison of means 0 and 8 at
    sd 0.001 reported p = 0 where the true value is near 1e-30, and at 100 degrees of freedom the collapse
    begins at |t| 10, well inside the range replicate growth curves reach. A p of 0 becomes a q of 0,
    passes any q-value filter and caps `significance` at 15 (found in review, 2026-12-22; the smallest
    p-value in today's corpus is 4.9e-08, well clear of it).

    The reference values are scipy's `2 * t.sf(t, df)`, which the tail now matches to 2e-14 relative.
    """
    reference = {(6.0, 10.0): 5.791983e-05, (10.0, 25.0): 2.399393e-10, (20.0, 25.0): 1.468627e-16,
                 (100.0, 25.0): 8.231981e-45, (100.0, 100.0): 4.862994e-102}
    for (df, t), expected in reference.items():
        got = 2.0 * t_sf(t, df)
        assert abs(got - expected) <= 1e-6 * expected, (df, t, got, expected)
        # ... and this is exactly what the round trip through the cdf cannot do
        if expected < 1e-16:
            assert 2.0 * (1.0 - t_cdf(t, df)) == 0.0, (df, t)
    # the tests themselves, on data that collapsed to 0
    tight = welch([0.0, 0.001, -0.001, 0.0005, -0.0005], [8.0, 8.001, 7.999, 8.0005, 7.9995])
    assert 0.0 < tight["p"] < 1e-25, tight
    both = paired([0.0, 0.001, -0.001, 0.0005], [8.0, 8.001, 7.999, 8.0005])
    assert 0.0 < both["p"] < 1e-25, both
    # and the ordinary case is unchanged, tail and cdf agreeing where both can be computed
    assert abs(t_sf(2.0, 10.0) - (1.0 - t_cdf(2.0, 10.0))) < 1e-15
