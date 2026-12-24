"""Every rule has a case that must be reported and a case that must stay quiet."""
import numpy as np
import pandas as pd
import pytest
import scipy.stats as st
import statsmodels.api as sm
import statsmodels.formula.api as smf
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV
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


def rules():
    return [f.rule for f in unsilent.findings()]


def message():
    (finding,) = unsilent.findings()
    return finding.message


CITY = pd.DataFrame({"city": ["A", "A", None, "B", None], "x": [1, 2, 100, 4, 200.0]})


@pytest.mark.parametrize("by", ["city", ["city"], CITY["city"]])
def test_groupby_null_keys(by):
    assert CITY.groupby(by)["x"].sum().sum() == 7
    assert rules() == ["groupby_null_keys"]
    assert "2 of 5 rows" in message()


def test_series_groupby_null_keys():
    CITY["x"].groupby(CITY["city"]).sum()
    assert rules() == ["groupby_null_keys"]


def test_groupby_quiet():
    CITY.groupby("city", dropna=False)["x"].sum()
    CITY.dropna().groupby("city")["x"].sum()
    CITY.groupby(lambda i: i % 2)["x"].sum()
    assert rules() == []


def test_value_counts_nulls():
    CITY["city"].value_counts(normalize=True)
    CITY.value_counts()
    assert rules() == ["value_counts_nulls"] * 2


def test_value_counts_quiet():
    CITY["city"].value_counts(dropna=False)
    CITY["x"].value_counts()
    assert rules() == []


@pytest.mark.parametrize("call", [lambda a, b: a.merge(b, on="k"), lambda a, b: pd.merge(a, b)])
def test_merge_null_keys(call):
    a = pd.DataFrame({"k": [None, None, "a"], "l": [1, 2, 3]})
    b = pd.DataFrame({"k": [None, None, "a"], "r": [1, 2, 3]})
    assert len(call(a, b)) == 5
    assert rules() == ["merge_null_keys"]
    assert "4 " in message()


def test_merge_many_to_many():
    a = pd.DataFrame({"k": [1, 1, 2], "l": [1, 2, 3]})
    b = pd.DataFrame({"k": [1, 1, 1, 2], "r": [1, 2, 3, 4]})
    assert len(a.merge(b, on="k")) == 7
    assert rules() == ["merge_many_to_many"]
    assert "6 " in message()


def test_merge_quiet():
    a = pd.DataFrame({"k": [1, 1, 2, None], "l": [1, 2, 3, 4]})
    b = pd.DataFrame({"k": [1, 2, 3, 3], "r": [1, 2, 3, 4]})
    a.merge(b, on="k", how="left")
    a.merge(b, how="cross")
    a.merge(b, left_index=True, right_index=True)
    a.merge(b, left_on="l", right_on="r")
    assert rules() == []


def test_all_missing_sum():
    assert pd.Series([np.nan, np.nan]).sum() == 0
    pd.DataFrame({"a": [np.nan, np.nan], "b": [1, 2]}).sum()
    assert rules() == ["all_missing_sum"] * 2


def test_all_missing_sum_quiet():
    pd.Series([np.nan, 1]).sum()
    pd.Series([np.nan]).sum(min_count=1)
    pd.Series([], dtype=float).sum()
    assert rules() == []


def test_corr_pairwise():
    df = pd.DataFrame({"a": [1, 2, 3, 4.0], "b": [1, None, 3, 5], "c": [None, 1, 0, 2]})
    df.corr()
    assert rules() == ["corr_pairwise"]
    assert "2 to 3 of 4" in message()
    unsilent.clear()
    df.dropna().corr()
    assert rules() == []


def test_pivot_table_mean():
    df = pd.DataFrame({"d": [1, 1, 2], "p": ["x", "x", "x"], "v": [10, 20, 5]})
    df.pivot_table(index="d", columns="p", values="v")
    pd.pivot_table(df, index="d", values="v")
    assert rules() == ["pivot_table_mean"] * 2
    unsilent.clear()
    df.pivot_table(index="d", values="v", aggfunc="sum")
    df.iloc[1:].pivot_table(index="d", values="v")
    assert rules() == []


def test_coerced_to_missing():
    pd.to_numeric(pd.Series(["1", "1,200", None, "n/a"]), errors="coerce")
    assert rules() == ["coerced_to_missing"]
    assert "2 values" in message() and "1,200" in message()
    unsilent.clear()
    pd.to_datetime(["2024-01-01", "soon"], errors="coerce")
    assert rules() == ["coerced_to_missing"]
    unsilent.clear()
    pd.to_numeric(pd.Series(["1", None]), errors="coerce")
    pd.to_numeric("5", errors="coerce")
    assert rules() == []


def test_ambiguous_dates():
    assert pd.to_datetime(["03/04/2024", "05/06/2024"])[0].month == 3
    assert rules() == ["ambiguous_dates"]


def test_ambiguous_dates_quiet():
    pd.to_datetime(["03/04/2024"], format="%d/%m/%Y")
    pd.to_datetime(["03/04/2024"], dayfirst=True)
    pd.to_datetime(["03/04/2024", "03/25/2024"])
    pd.to_datetime(["2024-03-04", "04/04/2024"], format="mixed")
    pd.to_datetime(["04/04/2024"])
    assert rules() == []


def test_arithmetic_alignment():
    a, b = pd.Series([1, 2, 3]), pd.Series([1, 2, 3], index=[1, 2, 3])
    assert (a + b).isna().sum() == 2
    assert rules() == ["arithmetic_alignment"]
    unsilent.clear()
    a + a * 2 - 1
    assert rules() == []


def test_ttest_equal_var():
    rng = np.random.default_rng(1)
    a, b = rng.normal(0, 1, 60), rng.normal(1, 6, 8)
    st.ttest_ind(a, b)
    assert rules() == ["ttest_equal_var"]
    unsilent.clear()
    st.ttest_ind(a, b, equal_var=True)
    st.ttest_ind(a, a + 0.1)
    assert rules() == []


def test_chi2_yates():
    st.chi2_contingency([[12, 5], [6, 12]])
    assert rules() == ["chi2_yates"]
    unsilent.clear()
    st.chi2_contingency([[12, 5], [6, 12]], correction=True)
    st.chi2_contingency([[12, 5, 9], [6, 12, 9]])
    assert rules() == []


def test_statsmodels_missing():
    df = pd.DataFrame({"y": [1, 2, 3.5, 4, None, 6], "x": [1, None, 3, 4, 5, 6]})
    smf.ols("y ~ x", df).fit()
    assert rules() == ["statsmodels_missing"]
    assert "4 of 6" in message()
    unsilent.clear()
    smf.ols("y ~ x", df.dropna()).fit()
    smf.ols("y ~ x", df, missing="drop").fit()
    assert rules() == []


def test_ols_no_intercept():
    x, y = np.arange(10.0), np.arange(10.0) + 5
    sm.OLS(y, x).fit()
    assert rules() == ["ols_no_intercept"]
    unsilent.clear()
    sm.OLS(y, sm.add_constant(x)).fit()
    smf.ols("y ~ x - 1", pd.DataFrame({"x": x, "y": y})).fit()
    assert rules() == []


def classification(n=100):
    rng = np.random.default_rng(0)
    X = rng.normal(size=(n, 2))
    return X, (X[:, 0] + rng.normal(size=n) > 0).astype(int)


def test_logistic_l2():
    X, y = classification()
    LogisticRegression().fit(X, y)
    make_pipeline(StandardScaler(), LogisticRegression()).fit(X, y)
    assert rules() == ["logistic_l2"] * 2


def test_logistic_l2_quiet():
    X, y = classification()
    LogisticRegression(C=0.5).fit(X, y)
    GridSearchCV(LogisticRegression(), {"C": [0.1, 1.0]}, refit=False).fit(X, y)
    assert rules() == []


def test_hgb_holdout():
    X = np.random.default_rng(0).normal(size=(10_500, 1))
    HistGradientBoostingRegressor(max_iter=3).fit(X, X[:, 0])
    assert rules() == ["hgb_holdout"]
    assert "1050 of 10500" in message()
    unsilent.clear()
    HistGradientBoostingRegressor(max_iter=3, early_stopping=False).fit(X, X[:, 0])
    HistGradientBoostingRegressor(max_iter=3).fit(X[:500], X[:500, 0])
    assert rules() == []
