"""The rules. Each check gets a finished Call and returns (message, fix) or None.

A rule must return None whenever the silent behaviour did not affect the result.
"""
import re
import sys
import warnings

from .core import patch

_REFIT_LIMIT = 100_000  # cells; above this a second model fit costs too much


def _names(columns):
    return ", ".join(repr(c) for c in columns)


def _count(n, noun):
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"


def _is_label(frame, key):
    try:
        return key in frame.columns
    except TypeError:  # unhashable, so it cannot be a column name
        return False


# -------------------------------------------------------------------- pandas

def groupby_null_keys(call):
    pd = sys.modules["pandas"]
    obj, by = call.args["self"], call.args["by"]
    if call.args["dropna"] is False or by is None:
        return None
    missing, names = None, []
    for key in by if isinstance(by, list) else [by]:
        if isinstance(obj, pd.DataFrame) and _is_label(obj, key):
            column, name = obj[key], key
        elif isinstance(key, pd.Series) and key.index.equals(obj.index):
            column, name = key, key.name
        else:
            continue
        if column.ndim != 1:
            continue
        mask = column.isna().to_numpy()
        if mask.any():
            names.append(name)
            missing = mask if missing is None else missing | mask
    if missing is None:
        return None
    return (f"groupby left out {missing.sum()} of {len(obj)} rows because the key is missing ({_names(names)}).",
            "pass dropna=False to keep them as their own group")


def value_counts_nulls(call):
    data = call.args["self"]
    if not call.args["dropna"]:
        return None
    subset = call.args.get("subset")
    missing = (data if subset is None else data[subset]).isna()
    n = int((missing.any(axis=1) if missing.ndim == 2 else missing).sum())
    if not n:
        return None
    share = " Shares are of the remaining rows." if call.args["normalize"] else ""
    return f"value_counts left out {n} of {len(data)} rows with missing values.{share}", "pass dropna=False"


def _merge_keys(call):
    """Key columns of both sides under shared names, or None if not column keys."""
    a = call.args
    left, right = a.get("self", a.get("left")), a["right"]
    if a["how"] == "cross" or a["left_index"] or a["right_index"]:
        return None
    if right.ndim == 1:
        right = right.to_frame()
    if a["on"] is not None:
        left_on = right_on = a["on"]
    elif a["left_on"] is not None:
        left_on, right_on = a["left_on"], a["right_on"]
    else:
        left_on = right_on = [c for c in left.columns if c in right.columns]
    left_on = left_on if isinstance(left_on, list) else [left_on]
    right_on = right_on if isinstance(right_on, list) else [right_on]
    if not all(_is_label(left, c) for c in left_on) or not all(_is_label(right, c) for c in right_on):
        return None
    names = [f"k{i}" for i in range(len(left_on))]
    return left[left_on].set_axis(names, axis=1), right[right_on].set_axis(names, axis=1), left_on


def one_side_unique(left, right):
    """True if no key repeats on one of the sides. The smaller side is checked first."""
    return any(not side.duplicated().any() for side in sorted((left, right), key=len))


def _pairs(left, right):
    """One row per key present on both sides, with its row count on each side."""
    keys = list(left.columns)
    count = [side.groupby(keys, dropna=False, observed=True).size().reset_index(name="n") for side in (left, right)]
    return count[0].merge(count[1], on=keys)


def merge_null_keys(call):
    keys = _merge_keys(call)
    if not keys:
        return None
    left, right, names = keys
    left = left[left.isna().any(axis=1)]
    if left.empty:
        return None
    right = right[right.isna().any(axis=1)]
    if right.empty:
        return None
    pairs = _pairs(left, right)
    n = int((pairs["n_x"] * pairs["n_y"]).sum())
    if not n:
        return None
    return (f"merge treated missing keys as equal and made {_count(n, 'row')} from them ({_names(names)}). SQL would not match them.",
            f"drop missing keys first, e.g. right.dropna(subset=[{_names(names)}])")


def merge_many_to_many(call):
    if call.args["validate"]:
        return None
    keys = _merge_keys(call)
    if not keys:
        return None
    left, right, names = keys
    if one_side_unique(left, right):
        return None
    left, right = (side[side.duplicated(keep=False) & side.notna().all(axis=1)] for side in (left, right))
    if left.empty or right.empty:
        return None
    pairs = _pairs(left, right)
    if pairs.empty:
        return None
    n = int((pairs["n_x"] * pairs["n_y"]).sum())
    return (f"merge found keys repeated on both sides: {pairs['n_x'].sum()} left and {pairs['n_y'].sum()} right rows "
            f"became {n} rows ({_names(names)}).",
            'pass validate="one_to_many" (or similar) to make this an error')


def all_missing_sum(call):
    data = call.args["self"]
    if call.args["min_count"] or not call.args["skipna"] or not len(data):
        return None
    if data.ndim == 1:
        if not data.isna().all():
            return None
        what = "values that were all missing"
    else:
        if call.args["axis"] not in (None, 0, "index") or call.result.ndim != 1:
            return None
        empty = data.isna().all()
        columns = [c for c in empty.index[empty] if c in call.result.index]
        if not columns:
            return None
        what = f"columns that were all missing ({_names(columns)})"
    return f"sum returned 0 for {what}.", "pass min_count=1 to get a missing value instead"


def corr_pairwise(call):
    data = call.args["self"][list(call.result.columns)]
    present = data.notna()
    if present.to_numpy().all() or data.shape[1] < 2:
        return None
    present = present.to_numpy().astype("int64")
    shared = present.T @ present
    pairs = [shared[i, j] for i in range(len(shared)) for j in range(i)]
    if min(pairs) == len(data):
        return None
    used = f"{min(pairs)} to {max(pairs)}" if min(pairs) != max(pairs) else str(min(pairs))
    return (f"corr skipped missing values pair by pair, so each number uses {used} of {len(data)} rows.",
            "use df.dropna().corr() to compare every pair on the same rows")


def pivot_table_mean(call):
    a = call.args
    data = a.get("data", a.get("self"))
    if "aggfunc" in call.given:
        return None
    keys = []
    for part in (a["index"], a["columns"]):
        if part is not None:
            keys += part if isinstance(part, list) else [part]
    if not keys or not all(_is_label(data, k) for k in keys):
        return None
    n = int(data.duplicated(subset=keys, keep=False).sum())
    if not n:
        return None
    return f"pivot_table averaged {n} rows that share a cell with other rows.", 'pass aggfunc explicitly, e.g. "sum" or "mean"'


def coerced_to_missing(call):
    pd = sys.modules["pandas"]
    arg = next(iter(call.args.values()))
    if call.args["errors"] != "coerce" or pd.api.types.is_scalar(arg) or isinstance(arg, (dict, pd.DataFrame)):
        return None
    before = pd.Series(arg)
    lost = pd.isna(pd.Series(call.result)).to_numpy() & before.notna().to_numpy()
    n = int(lost.sum())
    if not n:
        return None
    examples = _names(before[lost].astype(str).unique()[:3])
    return f"errors=\"coerce\" turned {_count(n, 'value')} into missing, e.g. {examples}.", "clean these values first, or count them on purpose"


_SLASHED = re.compile(r"\s*(\d{1,2})[/.-](\d{1,2})[/.-]\d{4}")


def ambiguous_dates(call):
    pd = sys.modules["pandas"]
    arg = call.args["arg"]
    if call.args["format"] or call.args["dayfirst"] or call.args["yearfirst"]:
        return None
    if arg is None or isinstance(arg, (dict, pd.DataFrame)):
        return None
    example = None
    for text in [arg] if isinstance(arg, str) else arg:
        if not isinstance(text, str):
            if pd.isna(text):
                continue
            return None
        match = _SLASHED.match(text)
        if not match:
            return None
        first, second = int(match[1]), int(match[2])
        if first > 12 or second > 12:
            return None  # the data itself settles the order
        if first != second:
            example = example or text
    if not example:
        return None
    return (f"to_datetime read {example!r} as month first, but nothing in the data rules out day first.",
            'pass format="%d/%m/%Y" or format="%m/%d/%Y"')


def arithmetic_alignment(call):
    pd = sys.modules["pandas"]
    left, right = call.args.values()
    if not isinstance(right, pd.Series) or left.index.equals(right.index):
        return None
    n = len(left.index.symmetric_difference(right.index))
    if not n:
        return None
    return (f"Arithmetic matched two Series by index label; {_count(n, 'label')} found on one side only became missing.",
            "reset_index(drop=True) on both, or use .to_numpy(), if you meant row by row")


def _pandas(pd):
    for cls in (pd.DataFrame, pd.Series):
        patch(cls, "groupby", "groupby_null_keys", groupby_null_keys)
        patch(cls, "value_counts", "value_counts_nulls", value_counts_nulls)
        patch(cls, "sum", "all_missing_sum", all_missing_sum)
    for owner in (pd.DataFrame, pd):
        patch(owner, "merge", "merge_null_keys", merge_null_keys)
        patch(owner, "merge", "merge_many_to_many", merge_many_to_many)
        patch(owner, "pivot_table", "pivot_table_mean", pivot_table_mean)
    patch(pd.DataFrame, "corr", "corr_pairwise", corr_pairwise)
    for name in ("to_numeric", "to_datetime"):
        patch(pd, name, "coerced_to_missing", coerced_to_missing)
    patch(pd, "to_datetime", "ambiguous_dates", ambiguous_dates)
    for name in ("__add__", "__sub__", "__mul__", "__truediv__"):
        patch(pd.Series, name, "arithmetic_alignment", arithmetic_alignment)


# --------------------------------------------------------------------- SciPy

def _p_value_moved(p, other):
    """Worth telling: the p-value crosses 0.05 or moves by more than 0.005."""
    return (p < 0.05) != (other < 0.05) or abs(p - other) > 0.005


def ttest_equal_var(call):
    # Resampling options would draw random numbers again, so leave those alone.
    if call.given & {"equal_var", "permutations", "method", "random_state", "rng"} or getattr(call.result.pvalue, "ndim", 0):
        return None
    p, welch = call.result.pvalue, call.again(equal_var=False).pvalue
    if not _p_value_moved(p, welch):
        return None
    return (f"ttest_ind assumed both groups have equal variance: p = {p:.3g}. Without that assumption (Welch) p = {welch:.3g}.",
            "pass equal_var=False, or equal_var=True to state the assumption")


def chi2_yates(call):
    if call.given & {"correction", "method"} or call.result.dof != 1:
        return None
    p, plain = call.result.pvalue, call.again(correction=False).pvalue
    if not _p_value_moved(p, plain):
        return None
    return (f"chi2_contingency applied Yates' correction to this 2x2 table: p = {p:.3g}. Without it p = {plain:.3g}.",
            "pass correction=True or correction=False explicitly")


def _scipy(stats):
    patch(stats, "ttest_ind", "ttest_equal_var", ttest_equal_var)
    patch(stats, "chi2_contingency", "chi2_yates", chi2_yates)


# --------------------------------------------------------------- statsmodels

def statsmodels_missing(call):
    data, subset = call.args["data"], call.args.get("subset")
    if "missing" in call.given or not hasattr(data, "loc"):
        return None
    total = len(data if subset is None else data.loc[subset])
    used = len(call.result.endog)
    if used >= total:
        return None
    return f"The model uses {used} of {total} rows; the rest have missing values.", 'pass missing="drop" to accept this, or missing="raise"'


def ols_no_intercept(call):
    if call.args["self"].k_constant:
        return None
    return "OLS was fitted without an intercept, and its R-squared is the uncentered one.", "use sm.add_constant(X)"


def _statsmodels_formula(api):
    for name, value in list(vars(api).items()):
        if getattr(value, "__name__", "") == "from_formula":
            patch(api, name, "statsmodels_missing", statsmodels_missing)


def _statsmodels_ols(module):
    patch(module.OLS, "__init__", "ols_no_intercept", ols_no_intercept)


# -------------------------------------------------------------- scikit-learn

def logistic_l2(call):
    from sklearn.base import clone

    model, X = call.args["self"], call.args["X"]
    params = model.get_params(deep=False)
    if "alpha" in params:  # scikit-learn 1.10 replaced C with alpha = 1 / C
        is_default = params["alpha"] == 1.0 and params.get("C", "deprecated") == "deprecated"
        default, no_penalty = "alpha=1.0", {"alpha": 1e-10}
        fix = "set alpha explicitly; alpha=1e-10 is close to no penalty"
    else:
        is_default = params["C"] == 1.0
        default, no_penalty = "C=1.0", {"C": 1e10}
        fix = "set C explicitly; C=1e10 is close to no penalty"
    if not is_default or params.get("penalty", "l2") not in ("l2", "deprecated"):
        return None
    shape = getattr(X, "shape", None) or (len(X), len(X[0]))
    if shape[0] * shape[1] > _REFIT_LIMIT:
        return f"LogisticRegression shrinks coefficients by default (L2, {default}). Data is large, so the effect was not measured.", fix
    # A fixed random_state keeps the refit from using up the user's random numbers.
    free = clone(model).set_params(**no_penalty, random_state=0)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        free.fit(X, call.args["y"], call.args.get("sample_weight"))
    kept, full = abs(model.coef_).max(), abs(free.coef_).max()
    if abs(full - kept) <= 0.05 * full:
        return None
    return (f"LogisticRegression shrank the coefficients (L2, {default} by default): the largest is {kept:.3g}, "
            f"and {full:.3g} with almost no penalty.", fix)


def hgb_holdout(call):
    model = call.args["self"]
    if model.early_stopping != "auto" or not model.do_early_stopping_ or call.args.get("X_val") is not None:
        return None
    fraction, n = model.validation_fraction, len(call.args["y"])
    if fraction is None:
        return None
    held = fraction if isinstance(fraction, int) else round(fraction * n)
    return (f"{type(model).__name__} held out {held} of {n} rows for early stopping and did not train on them.",
            "pass early_stopping=False to train on everything, or early_stopping=True to state it")


def _sklearn_linear(module):
    patch(module.LogisticRegression, "fit", "logistic_l2", logistic_l2, through=("sklearn", "joblib"))


def _sklearn_ensemble(module):
    for cls in (module.HistGradientBoostingClassifier, module.HistGradientBoostingRegressor):
        patch(cls, "fit", "hgb_holdout", hgb_holdout, through=("sklearn", "joblib"))


INSTALLERS = {
    "pandas": _pandas,
    "scipy.stats": _scipy,
    "statsmodels.formula.api": _statsmodels_formula,
    "statsmodels.regression.linear_model": _statsmodels_ols,
    "sklearn.linear_model": _sklearn_linear,
    "sklearn.ensemble": _sklearn_ensemble,
}
