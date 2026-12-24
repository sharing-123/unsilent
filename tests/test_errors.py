"""Errors keep their type and message, and gain a note that points at the data."""
import numpy as np
import pandas as pd
import pytest
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import unsilent


@pytest.fixture(autouse=True)
def active():
    unsilent.start()
    unsilent.clear()
    yield
    broken = unsilent.failures()
    unsilent.stop()
    unsilent.clear()
    assert broken == []


def note(call, kind=Exception):
    with pytest.raises(kind) as caught:
        call()
    notes = getattr(caught.value, "__notes__", [])
    assert len(notes) <= 1
    return notes[0] if notes else ""


def fixed(text, **names):
    """Run the suggested fix, to prove that it works."""
    code = text.split("Fix, tested on this data:")[1].strip()
    return eval(code, {"pd": pd, **names})


PRICE = pd.Series(["10", "1,200", "n/a", "$15", None], name="price")


def test_astype_shows_every_bad_value_and_a_working_fix():
    text = note(lambda: PRICE.astype(float), ValueError)
    assert "3 of 5 values in 'price'" in text
    for part in ("row 1", "'1,200'", "row 2", "'n/a'", "row 3", "'$15'"):
        assert part in text
    assert fixed(text, s=PRICE).tolist()[:2] == [10, 1200]
    assert fixed(text, s=PRICE).isna().sum() == 2


@pytest.mark.parametrize("texts, values, code", [
    (["1", "1,200"], [1, 1200], '","'),
    (["1", "$15"], [1, 15], '"[$]"'),
    (["1", "5%"], [1, 5], '"%"'),
    (["1", "10,5"], [1, 10.5], '(",", ".")'),
    (["1", "Rp 1,500,000"], [1, 1500000], "Rp"),
    (["1", "€ 1,200.50"], [1, 1200.5], "€"),
])
def test_suggested_fix_is_short_and_right(texts, values, code):
    s = pd.Series(texts)
    text = note(lambda: s.astype(float), ValueError)
    assert fixed(text, s=s).tolist() == values
    assert code in text and len(text.splitlines()[-1]) < 130


def test_to_numeric_and_mean():
    assert "3 of 5 values" in note(lambda: pd.to_numeric(PRICE), ValueError)
    assert "values in 'price'" in note(lambda: PRICE.dropna().mean(), TypeError)


def test_unknown_text_gets_no_invented_fix():
    text = note(lambda: pd.Series(["1", "abc"]).astype(float), ValueError)
    assert "'abc'" in text and "tested" not in text


def test_long_lists_are_cut():
    text = note(lambda: pd.Series(["x"] * 1000).astype(float), ValueError)
    assert "995 more" in text and len(text) < 800


def test_frame_astype_names_the_column():
    df = pd.DataFrame({"ok": ["1", "2"], "bad": ["3", "z"]})
    text = note(lambda: df.astype(float), ValueError)
    assert "'bad'" in text and "'ok'" not in text
    assert "'bad'" in note(lambda: df.astype({"bad": int}), ValueError)


def test_missing_to_int():
    text = note(lambda: pd.Series([1, None, 3.0], name="n").astype(int), ValueError)
    assert "row 1" in text and "Int64" in text
    assert fixed(text, s=pd.Series([1, None, 3.0])).tolist()[0] == 1


def test_to_datetime():
    s = pd.Series(["2024-01-02", "03/25/2024", "2024-02-30"], name="d")
    text = note(lambda: pd.to_datetime(s), ValueError)
    assert "row 1" in text and "row 2" in text


def test_missing_column():
    df = pd.DataFrame({"price ": [1], "City": [2], "qty": [3]})
    assert "'price '" in note(lambda: df["price"], KeyError)
    assert "space" in note(lambda: df["price"], KeyError)
    assert "'City'" in note(lambda: df.groupby("city"), KeyError)
    assert "'qty'" in note(lambda: df[["qyt", "City"]], KeyError)
    assert "'qty'" in note(lambda: df.sort_values("qtty"), KeyError)
    assert "'qty'" in note(lambda: df.drop(columns=["qtyy"]), KeyError)
    assert "Columns are" in note(lambda: df["zzzzzz"], KeyError)


def test_missing_merge_column_names_the_side():
    a, b = pd.DataFrame({"id": [1]}), pd.DataFrame({"ID": [1]})
    text = note(lambda: a.merge(b, on="id"), KeyError)
    assert "right" in text and "'ID'" in text


def test_merge_dtype_mismatch():
    a = pd.DataFrame({"id": [1, 2, 3]})
    b = pd.DataFrame({"id": ["1", "2", "9"]})
    text = note(lambda: a.merge(b, on="id"), ValueError)
    assert "2 of 3" in text
    b["id"] = b["id"].astype("int64")
    assert 'right["id"] = right["id"].astype("int64")'.replace('"id"', "'id'") in text
    assert len(a.merge(b, on="id")) == 2


def test_merge_validate_shows_duplicates():
    a, b = pd.DataFrame({"id": [1, 2]}), pd.DataFrame({"id": [7, 7, 2]})
    text = note(lambda: a.merge(b, on="id", validate="one_to_one"))
    assert "right" in text and "7" in text and "2 rows" in text


def test_merge_without_common_columns():
    text = note(lambda: pd.DataFrame({"id": [1]}).merge(pd.DataFrame({"code": [1]})))
    assert "'id'" in text and "'code'" in text and "left_on" in text


def test_sklearn_missing_and_text():
    X = pd.DataFrame({"age": [1, None, 3.0], "job": ["a", "b", "c"], "ok": [1, 2, 3]})
    y = [0, 1, 0]
    text = note(lambda: LinearRegression().fit(X[["age", "ok"]], y), ValueError)
    assert "'age'" in text and "1 of 3" in text and "'ok'" not in text
    text = note(lambda: RandomForestClassifier().fit(X[["job", "ok"]], y), ValueError)
    assert "'job'" in text and "'ok'" not in text
    text = note(lambda: make_pipeline(StandardScaler(), LinearRegression()).fit(X[["age"]], y), ValueError)
    assert "'age'" in text
    model = LinearRegression().fit(X[["ok"]], y)
    assert "'ok'" in note(lambda: model.predict(pd.DataFrame({"ok": [np.nan]})), ValueError)


def test_read_csv_bad_line(tmp_path):
    path = tmp_path / "a.csv"
    path.write_text("name,city\nAna,Bandung\nBudi,Medan, Sumut\nCici,Solo\n")
    text = note(lambda: pd.read_csv(path))
    assert "line 3" in text and "Budi,Medan, Sumut" in text


def test_read_csv_encoding(tmp_path):
    path = tmp_path / "a.csv"
    path.write_bytes("name\nAna\nJosé\n".encode("cp1252"))
    text = note(lambda: pd.read_csv(path), UnicodeDecodeError)
    assert "line 3" in text and "José" in text and 'encoding="cp1252"' in text


def test_unrelated_errors_get_no_note():
    assert note(lambda: pd.Series([1]).astype("nonsense"), TypeError) == ""
    assert note(lambda: pd.read_csv("no-such-file.csv"), FileNotFoundError) == ""
    assert note(lambda: LinearRegression().fit([[1], [2]], [1]), ValueError) == ""


def test_can_be_switched_off():
    unsilent.stop()
    unsilent.start(errors=False)
    assert note(lambda: PRICE.astype(float), ValueError) == ""
