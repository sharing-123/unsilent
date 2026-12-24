"""Predictions must equal reality, and only impossible operations are stopped."""
import tracemalloc

import numpy as np
import pandas as pd
import pytest

import unsilent
from unsilent import memory

GB = 1024**3


@pytest.fixture(autouse=True)
def active():
    unsilent.start()
    unsilent.clear()
    yield
    broken = unsilent.failures()
    unsilent.stop()
    unsilent.clear()
    assert broken == []


@pytest.fixture
def ram(monkeypatch):
    def limit(size):
        monkeypatch.setattr(memory, "available_bytes", lambda: size)
    return limit


def random_side(rng, n, name):
    keys = pd.Series(rng.integers(0, 6, n)).astype(float).where(rng.random(n) > 0.2)
    return pd.DataFrame({"k": keys, "j": rng.integers(0, 2, n), name: rng.random(n)})


@pytest.mark.parametrize("how", ["inner", "left", "right", "outer", "cross"])
@pytest.mark.parametrize("on", [["k"], ["k", "j"]])
def test_merge_row_prediction_is_exact(how, on):
    for seed in range(8):
        rng = np.random.default_rng(seed)
        a, b = random_side(rng, rng.integers(0, 30), "x"), random_side(rng, rng.integers(0, 30), "y")
        real = len(a.merge(b, how=how, on=None if how == "cross" else on))
        assert memory.merged_rows(a[on], b[on], how) == real


@pytest.mark.parametrize("build", [
    lambda a, b: a.merge(b, on="k"),
    lambda a, b: a.set_index("k").join(b.set_index("k"), rsuffix="_r"),
    lambda a, b: a.pivot_table(index="x", columns="id", values="y"),
    lambda a, b: pd.get_dummies(a["id"]),
])
def test_byte_prediction_is_close(build, monkeypatch):
    rng = np.random.default_rng(0)
    n = 3000
    a = pd.DataFrame({"k": rng.integers(0, 5, n), "x": np.arange(n), "y": rng.random(n), "id": rng.integers(0, 900, n)})
    b = pd.DataFrame({"k": rng.integers(0, 5, n), "z": rng.random(n)})
    predicted = []
    real = memory.stop_if_too_big
    monkeypatch.setattr(memory, "available_bytes", lambda: 1000)
    monkeypatch.setattr(memory, "stop_if_too_big", lambda size, *rest: predicted.append(size))
    tracemalloc.start()
    build(a, b)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    assert real and 0.4 < predicted[0] / peak < 1.3, (predicted, peak)


def test_impossible_merge_is_stopped_with_the_guilty_key():
    a = pd.DataFrame({"k": ["same"] * 300_000 + ["b"]})
    b = pd.DataFrame({"k": ["same"] * 300_000 + ["c"]})
    with pytest.raises(unsilent.MemoryGuardError) as caught:
        a.merge(b, on="k")
    text = str(caught.value)
    assert "90,000,000,000 rows" in text and "'same'" in text and "allow_large" in text
    assert isinstance(caught.value, MemoryError)


def test_pivot_and_dummies_are_stopped(ram):
    n = 5000
    df = pd.DataFrame({"a": np.arange(n), "b": np.arange(n), "v": 1.0})
    ram(20 * 1024**2)
    for call in (lambda: df.pivot_table(index="a", columns="b", values="v"),
                 lambda: df.pivot(index="a", columns="b", values="v"),
                 lambda: pd.get_dummies(df["a"])):
        with pytest.raises(unsilent.MemoryGuardError):
            call()


def test_read_csv_is_stopped(ram, tmp_path):
    path = tmp_path / "big.csv"
    pd.DataFrame({"a": np.arange(50_000), "b": "text"}).to_csv(path, index=False)
    ram(500_000)
    with pytest.raises(unsilent.MemoryGuardError, match="chunksize"):
        pd.read_csv(path)
    assert len(pd.read_csv(path, nrows=5)) == 5
    assert next(pd.read_csv(path, chunksize=10)).shape == (10, 2)


def test_allow_large_and_switch_off(ram):
    df = pd.DataFrame({"k": [1] * 200})
    ram(1000)
    with pytest.raises(unsilent.MemoryGuardError):
        df.merge(df, on="k")
    with unsilent.allow_large():
        assert len(df.merge(df, on="k")) == 40_000
    unsilent.stop()
    unsilent.start(memory=False)
    assert len(df.merge(df, on="k")) == 40_000


def test_unknown_memory_never_stops(ram):
    ram(None)
    df = pd.DataFrame({"k": [1] * 200})
    assert len(df.merge(df, on="k")) == 40_000


def test_available_memory_is_plausible():
    assert 0.05 * GB < memory.available_bytes() < 100_000 * GB
