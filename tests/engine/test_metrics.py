import numpy as np
import pytest

from engine.metrics import prf, roc_auc


def test_auc_perfect_and_inverted():
    y = [0, 0, 0, 1, 1, 1]
    assert roc_auc(y, [0.1, 0.2, 0.3, 0.7, 0.8, 0.9]) == 1.0
    assert roc_auc(y, [0.9, 0.8, 0.7, 0.3, 0.2, 0.1]) == 0.0


def test_auc_ties_and_random_are_half():
    assert roc_auc([0, 1, 0, 1], [0.5, 0.5, 0.5, 0.5]) == pytest.approx(0.5)
    rng = np.random.default_rng(0)
    assert roc_auc(rng.integers(0, 2, 4000), rng.random(4000)) == pytest.approx(0.5, abs=0.03)


def test_auc_matches_pairwise_definition():
    rng = np.random.default_rng(1)
    y = rng.integers(0, 2, 200).astype(bool)
    s = rng.normal(size=200) + y
    pos, neg = s[y], s[~y]
    brute = np.mean([(p > n) + 0.5 * (p == n) for p in pos for n in neg])
    assert roc_auc(y, s) == pytest.approx(brute)


def test_auc_single_class_is_nan():
    assert np.isnan(roc_auc([1, 1], [0.1, 0.2]))


def test_prf_counts():
    r = prf([1, 1, 0, 0, 1], [1, 0, 0, 1, 1])
    assert (r["tp"], r["fp"], r["fn"], r["tn"]) == (2, 1, 1, 1)
    assert r["precision"] == pytest.approx(2 / 3) and r["recall"] == pytest.approx(2 / 3)


def test_prf_no_flags_is_zero_not_error():
    r = prf([1, 0], [0, 0])
    assert r["precision"] == 0 and r["recall"] == 0 and r["f1"] == 0
