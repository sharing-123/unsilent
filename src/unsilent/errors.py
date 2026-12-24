"""Explains exceptions with the data that caused them.

The exception keeps its type and message. The explanation is attached with
add_note(), so it shows up in tracebacks, notebooks, pytest and logs alike.
"""
import difflib
import inspect
import itertools
import os
import re
import sys
import warnings

from .core import patch_error
from .rules import _count, _is_label, _names

_SHOWN = 5


def _short(value, width=60):
    text = repr(value)
    return text if len(text) <= width else text[: width - 3] + "..."


def _listing(series, bad):
    """The first few bad values with their row labels."""
    rows = [f"  row {label}: {_short(value)}" for label, value in
            itertools.islice(series[bad].items(), _SHOWN)]
    more = int(bad.sum()) - _SHOWN
    return rows + ([f"  ... and {more} more"] if more > 0 else [])


def _title(series):
    return "the data" if series.name is None else repr(series.name)


# ------------------------------------------------------------ text to number

_PLACEHOLDERS = {"", "-", "--", ".", "?", "n/a", "na", "#n/a", "nan", "null", "none", "missing", "unknown"}
_SIGNS = "$€£¥₹%"
_CODES = (r"Rp\.?", "USD", "EUR", "GBP", "IDR")
_THOUSANDS = re.compile(r"[-+]?\d{1,3}(,\d{3})+(\.\d+)?")
_DECIMAL_COMMA = re.compile(r"[-+]?\d+,\d{1,2}")


def _symbol_pattern(texts, comma=False):
    """The shortest regex that removes the symbols found in these texts."""
    joined = "\n".join(texts)
    signs = "".join(c for c in _SIGNS if c in joined) + ("," if comma else "")
    if any(re.search(r"\s", t) for t in texts):
        signs += r"\s"
    codes = [c for c in _CODES if re.search(c, joined)]
    return "|".join(([f"[{signs}]" if signs not in (",", "%") else signs] if signs else []) + codes)


def _is_bad(value, integer, missing):
    if missing:
        return integer
    try:
        number = float(value)
        if integer:
            int(value)
            return number in (float("inf"), float("-inf"))
        return False
    except (TypeError, ValueError, OverflowError):
        return True


def _bad_numbers(series, integer):
    pd = sys.modules["pandas"]
    missing = series.isna()
    return pd.Series([_is_bad(v, integer, m) for v, m in zip(series.astype(object), missing)],
                     index=series.index, dtype=bool)


def _numeric_fix(series, bad, integer, name):
    """A cleaning expression that was run on the data and works, or None."""
    pd = sys.modules["pandas"]
    if pd.api.types.is_numeric_dtype(series):
        if ((series % 1).fillna(0) != 0).any():  # also true for infinity
            return None
        return [], f'{name}.astype("Int64")'
    texts = [v for v in series[bad] if isinstance(v, str)]
    if len(texts) != int((bad & series.notna()).sum()):
        return None
    pattern = _symbol_pattern(texts)
    bare = [re.sub(pattern, "", t) for t in texts] if pattern else texts
    commas = [t for t in bare if "," in t]
    code, comments = 's.astype("string")', []
    if commas and all(_THOUSANDS.fullmatch(t) for t in commas):
        pattern = _symbol_pattern(texts, comma=True)
        comments.append("Assumes the comma separates thousands.")
    elif commas and all(_DECIMAL_COMMA.fullmatch(t) for t in commas):
        code += '.str.replace(",", ".")'
        comments.append("Assumes the comma is a decimal comma.")
    elif commas:
        return None
    if pattern:
        code += f'.str.replace(r"{pattern}", "", regex=True)'
    if any("%" in t for t in texts):
        comments.append("Percent signs are removed; divide by 100 if you need fractions.")
    lost = sorted({t for t, b in zip(texts, bare) if b.strip().casefold() in _PLACEHOLDERS})
    if lost:
        comments.append(f"Becomes missing: {', '.join(map(repr, lost[:_SHOWN]))}.")
    code = f'pd.to_numeric({code}, errors="coerce")' if lost else f"pd.to_numeric({code})"
    if integer and (lost or series.isna().any()):
        code += '.astype("Int64")'
    try:
        result = eval(code, {"pd": pd, "s": series})  # code holds only the pieces above, never data
    except (ValueError, TypeError):
        return None
    expected = len(series) - int(series.isna().sum()) - sum(b.strip().casefold() in _PLACEHOLDERS for b in bare)
    return (comments, code.replace("s.astype", f"{name}.astype", 1)) if int(result.notna().sum()) == expected else None


def _explain_numbers(series, integer=False, name="s"):
    bad = _bad_numbers(series, integer)
    target = "whole numbers" if integer else "numbers"
    if not bad.any():
        if integer or not all(isinstance(v, str) for v in series.dropna()):
            return None
        lines = [f"{_title(series)} holds numbers stored as text."]
    else:
        lines = [f"{int(bad.sum())} of {len(series)} values in {_title(series)} "
                 f"cannot become {target}:"] + _listing(series, bad)
    fix = _numeric_fix(series, bad, integer, name)
    if fix:
        comments, code = fix
        lines += comments + [f"Fix, tested on this data: {code}"]
    return "\n".join(lines)


def _numeric_kind(dtype):
    pd = sys.modules["pandas"]
    try:
        return pd.api.types.pandas_dtype(dtype).kind
    except TypeError:
        return ""


def astype(call, error):
    pd = sys.modules["pandas"]
    data, dtype = call.args["self"], call.args["dtype"]
    if isinstance(data, pd.Series):
        kind = _numeric_kind(dtype)
        return _explain_numbers(data, kind in "iu") if kind and kind in "iuf" else None
    for position, column in enumerate(data.columns):
        wanted = dtype.get(column) if isinstance(dtype, dict) else dtype
        kind = "" if wanted is None else _numeric_kind(wanted)
        if kind and kind in "iuf":
            series = data.iloc[:, position]
            if _bad_numbers(series, kind in "iu").any():
                return _explain_numbers(series, kind in "iu", f"df[{column!r}]")
    return None


def to_numeric(call, error):
    pd = sys.modules["pandas"]
    arg = call.args["arg"]
    if pd.api.types.is_scalar(arg) or not isinstance(error, (ValueError, TypeError)):
        return None
    return _explain_numbers(arg if isinstance(arg, pd.Series) else pd.Series(arg))


def text_arithmetic(call, error):
    pd = sys.modules["pandas"]
    series = call.args["self"]
    if not isinstance(error, TypeError) or not pd.api.types.is_object_dtype(series) and not pd.api.types.is_string_dtype(series):
        return None
    return _explain_numbers(series)


# --------------------------------------------------------------------- dates

def to_datetime(call, error):
    pd = sys.modules["pandas"]
    arg = call.args["arg"]
    if not isinstance(error, ValueError) or pd.api.types.is_scalar(arg) or isinstance(arg, (dict, pd.DataFrame)):
        return None
    series = arg if isinstance(arg, pd.Series) else pd.Series(arg)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        parsed = pd.Series(call.again(errors="coerce"))
        bad = pd.Series(parsed.isna().to_numpy() & series.notna().to_numpy(), index=series.index)
        if not bad.any():
            return None
        lines = [f"{int(bad.sum())} of {len(series)} values in {_title(series)} do not fit the date format "
                 f"({'given' if call.args['format'] else 'guessed from the first value'}):"] + _listing(series, bad)
        try:
            call.again(format="mixed")
        except (ValueError, TypeError):
            lines.append('To find them all: s[pd.to_datetime(s, errors="coerce", format="mixed").isna() & s.notna()]')
        else:
            lines += ["Each value is then parsed on its own, so check that day and month are not swapped.",
                      'Fix, tested on this data: pd.to_datetime(s, format="mixed")']
    return "\n".join(lines)


# ------------------------------------------------------------ missing columns

def _plain(name):
    return re.sub(r"[\s_\-]+", "", name).casefold()


def _suggest(name, columns):
    names = [c for c in columns if isinstance(c, str)][:5000]
    if isinstance(name, str):
        for other in names:
            if other.strip() == name.strip():
                return f"There is {other!r}: the difference is a space at the start or end."
        for other in names:
            if _plain(other) == _plain(name):
                return f"Did you mean {other!r}?"
        close = difflib.get_close_matches(name, names, n=3, cutoff=0.6)
        if close:
            return f"Did you mean {' or '.join(map(repr, close))}?"
        for other in columns:
            if str(other) == name:
                return f"There is {other!r}, which is {type(other).__name__}, not text."
    shown = _names(list(columns)[:10])
    return f"Columns are: {shown}{', ...' if len(columns) > 10 else ''}." if len(columns) else "The table has no columns."


def _missing(frame, keys):
    labels = keys if isinstance(keys, list) else [keys]
    known = set(frame.index.names)
    return [k for k in labels if isinstance(k, (str, int)) and not isinstance(k, bool)
            and not _is_label(frame, k) and k not in known]


def _explain_missing(frame, keys, where="the table"):
    return [f"{k!r} is not a column of {where}. {_suggest(k, frame.columns)}" for k in _missing(frame, keys)[:_SHOWN]]


def missing_column(call, error):
    if not isinstance(error, KeyError):
        return None
    a = call.args
    if a.get("axis") in (1, "columns") and "labels" in a:
        a = {**a, "columns": a["labels"]}
    keys = next((a[n] for n in ("key", "by", "keys", "columns", "subset") if a.get(n) is not None), None)
    return "\n".join(_explain_missing(a["self"], keys)) if keys is not None else None


# --------------------------------------------------------------------- merge

def _listed(value):
    return list(value) if isinstance(value, (list, tuple)) else [value]


def merge(call, error):
    pd = sys.modules["pandas"]
    a = call.args
    left, right = a.get("self", a.get("left")), a["right"]
    if isinstance(right, pd.Series):
        right = right.to_frame()
    shared = [c for c in left.columns if c in right.columns]
    left_on = _listed(a["on"] if a["on"] is not None else a["left_on"] if a["left_on"] is not None else shared)
    right_on = _listed(a["on"] if a["on"] is not None else a["right_on"] if a["right_on"] is not None else shared)
    if isinstance(error, KeyError):
        return "\n".join(_explain_missing(left, left_on, "the left table") + _explain_missing(right, right_on, "the right table"))
    if a["left_index"] or a["right_index"] or not all(_is_label(left, c) for c in left_on) or not all(_is_label(right, c) for c in right_on):
        return None
    if isinstance(error, pd.errors.MergeError) and not left_on:
        return (f"The tables have no column name in common.\n  left:  {_short(list(left.columns), 100)}\n"
                f"  right: {_short(list(right.columns), 100)}\nName the keys with left_on=... and right_on=...")
    if isinstance(error, pd.errors.MergeError):
        return _explain_duplicates(left[left_on], right[right_on], a["validate"])
    if isinstance(error, ValueError) and "trying to merge" in str(error):
        for one, two in zip(left_on, right_on):
            text = _explain_key_types(left[one], right[two])
            if text:
                return text
    return None


def _explain_duplicates(left, right, validate):
    sides = {"one_to_one": "lr", "1:1": "lr", "one_to_many": "l", "1:m": "l", "many_to_one": "r", "m:1": "r"}.get(validate, "")
    lines = []
    for letter, side, keys in (("l", "left", left), ("r", "right", right)):
        repeated = keys[keys.duplicated(keep=False)]
        if letter in sides and len(repeated):
            sizes = repeated.groupby(list(keys.columns), dropna=False, observed=True).size().sort_values(ascending=False)
            lines.append(f"{_count(len(sizes), 'key')} repeated in the {side} table ({_names(keys.columns)}):")
            lines += [f"  {_short(key)}: {n} rows" for key, n in sizes.head(_SHOWN).items()]
    return "\n".join(lines)


def _explain_key_types(left, right):
    pd = sys.modules["pandas"]
    number = pd.api.types.is_numeric_dtype
    if number(left) == number(right):
        return None
    sides = {"left": left, "right": right}
    text_side = "right" if number(left) else "left"
    column = sides[text_side]
    converted = pd.to_numeric(column, errors="coerce")
    clean = converted.notna().equals(column.notna()) and not column.isna().any()
    if clean:
        sides[text_side], fix_side, dtype = converted, text_side, str(converted.dtype)
    else:
        fix_side, dtype = ("left" if text_side == "right" else "right"), "str"
        sides[fix_side] = sides[fix_side].astype(str)
    name = {"left": left, "right": right}[fix_side].name
    matched = int(sides["left"].isin(sides["right"]).sum())
    return (f"The key is {left.dtype} on the left (e.g. {_short(left.iloc[0])}) and {right.dtype} on the right "
            f"(e.g. {_short(right.iloc[0])}).\n"
            f"Fix: {fix_side}[{name!r}] = {fix_side}[{name!r}].astype(\"{dtype}\")\n"
            f"After that, {matched} of {len(left)} left rows find a match.") if len(left) and len(right) else None


# ------------------------------------------------------------------ read_csv

def read_csv(call, error):
    pd = sys.modules["pandas"]
    path = call.args["filepath_or_buffer"]
    if not isinstance(path, (str, os.PathLike)) or not os.path.isfile(path):
        return None
    if isinstance(error, UnicodeDecodeError):
        return _explain_encoding(path)
    counts = re.search(r"Expected (\d+) fields in line (\d+), saw (\d+)", str(error))
    if not isinstance(error, pd.errors.ParserError) or not counts:
        return None
    expected, number, saw = map(int, counts.groups())
    with open(path, encoding=call.args["encoding"] or "utf-8", errors="replace") as file:
        lines = list(itertools.islice(file, number))
    if len(lines) < number:
        return None
    hint = ("The lines above it look like a title, not data: try skiprows=" + str(number - 1) if expected == 1 else
            "Usually a separator inside unquoted text. Quote that field in the file, or skip such lines with on_bad_lines=\"warn\".")
    return (f"line {number} has {saw} fields, but {expected} were expected.\n"
            f"  line 1: {_short(lines[0].rstrip(), 100)}\n  line {number}: {_short(lines[-1].rstrip(), 100)}\n{hint}")


def _explain_encoding(path):
    with open(path, "rb") as file:
        if file.read(2) in (b"\xff\xfe", b"\xfe\xff"):
            return 'the file is UTF-16.\nFix: pass encoding="utf-16"'
        file.seek(0)
        for number, line in enumerate(file, 1):
            try:
                line.decode("utf-8")
            except UnicodeDecodeError:
                try:
                    text = line.decode("cp1252").strip()
                except UnicodeDecodeError:
                    return f"line {number} is not UTF-8: {_short(line, 100)}"
                return (f"line {number} is not UTF-8. Read as cp1252 (Windows) it says {_short(text, 100)}.\n"
                        'If that looks right, pass encoding="cp1252".')
    return None


# -------------------------------------------------------------- scikit-learn

def estimator(call, error):
    pd = sys.modules.get("pandas")
    X = call.args.get("X")
    if pd is None or not isinstance(X, pd.DataFrame) or not isinstance(error, ValueError):
        return None
    message = str(error)
    if "Input X contains" in message:
        numbers = X.select_dtypes("number")
        bad = (X.isna().sum() + numbers.isin([float("inf"), float("-inf")]).sum().reindex(X.columns, fill_value=0))
        lines = [f"  {name!r}: {n} of {len(X)} rows" for name, n in bad[bad > 0].items()]
        head = "X has missing or infinite values in:"
        fix = "Fill them with SimpleImputer, or use a model that accepts missing values, such as HistGradientBoosting."
    elif "could not convert string to float" in message:
        lines = []
        for position, name in enumerate(X.columns):
            column = X.iloc[:, position]
            if not pd.api.types.is_numeric_dtype(column):
                bad = _bad_numbers(column, False)
                if bad.any():
                    lines.append(f"  {name!r}: {column[bad].nunique()} different texts, e.g. {_short(column[bad].iloc[0])}")
        head, fix = "X has text in:", "Encode them, e.g. with OneHotEncoder inside a ColumnTransformer."
    else:
        return None
    if not lines:
        return None
    more = [f"  ... and {len(lines) - 10} more columns"] if len(lines) > 10 else []
    return "\n".join([head, *lines[:10], *more, fix])


def install_sklearn(module):
    """Explain fit, predict and transform of every class the module defines."""
    for cls in list(vars(module).values()):
        if inspect.isclass(cls) and cls.__module__ == module.__name__:
            for name in ("fit", "predict", "transform"):
                if inspect.isfunction(vars(cls).get(name)):
                    patch_error(cls, name, estimator, through=("sklearn", "joblib"))


def _pandas(pd):
    for cls in (pd.Series, pd.DataFrame):
        patch_error(cls, "astype", astype)
    for name in ("mean", "median", "__add__", "__sub__", "__mul__", "__truediv__"):
        patch_error(pd.Series, name, text_arithmetic)
    for name in ("__getitem__", "groupby", "sort_values", "set_index", "drop", "drop_duplicates", "dropna"):
        patch_error(pd.DataFrame, name, missing_column)
    patch_error(pd.DataFrame, "merge", merge)
    patch_error(pd, "merge", merge)
    patch_error(pd, "to_numeric", to_numeric)
    patch_error(pd, "to_datetime", to_datetime)
    patch_error(pd, "read_csv", read_csv)


INSTALLERS = {"pandas": _pandas}
