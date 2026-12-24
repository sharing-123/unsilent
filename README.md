# unsilent

**Your data libraries make decisions without telling you. unsilent tells you.**

One import gives pandas, SciPy, statsmodels and scikit-learn three things they lack:

1. **Silent decisions, reported.** Dropped rows, default penalties, guessed dates.
2. **Errors that point at your data.** Which rows, which values, and a fix that was tested on them.
3. **A memory guard.** A merge that cannot fit in RAM is stopped before it takes your session down.

Add one line at the top of a script or notebook:

```python
import unsilent.auto
```

## 1. Silent decisions, reported

Running [`examples/sales.py`](https://github.com/sharing-123/unsilent/blob/main/examples/sales.py) prints:

```
unsilent: 4 things your libraries did without telling you

  sales.py:12  ambiguous_dates
    to_datetime read '03/04/2024' as month first, but nothing in the data rules out day first.
    Fix: pass format="%d/%m/%Y" or format="%m/%d/%Y"

  sales.py:13  coerced_to_missing
    errors="coerce" turned 1 value into missing, e.g. '1,200'.
    Fix: clean these values first, or count them on purpose

  sales.py:14  groupby_null_keys
    groupby left out 2 of 5 rows because the key is missing ('city').
    Fix: pass dropna=False to keep them as their own group

  sales.py:15  statsmodels_missing
    The model uses 3 of 5 rows; the rest have missing values.
    Fix: pass missing="drop" to accept this, or missing="raise"
```

No error was raised in that script. Without unsilent you would not know.

## 2. Errors that point at your data

pandas stops at the first bad value. unsilent adds the rest to the same exception
([`examples/errors.py`](https://github.com/sharing-123/unsilent/blob/main/examples/errors.py)):

```
ValueError: could not convert string to float: '1,200'
unsilent: 3 of 4 values in 'price' cannot become numbers:
  row 1: '1,200'
  row 2: 'n/a'
  row 3: '$15'
Assumes the comma separates thousands.
Becomes missing: 'n/a'.
Fix, tested on this data: pd.to_numeric(s.astype("string").str.replace(r"[$,]", "", regex=True), errors="coerce")
```

The exception keeps its type and message, so `except ValueError` still works. The note appears in
tracebacks, notebooks, pytest and logs. It also covers misspelled columns, merge keys of different
types, failed `validate=`, dates that do not fit the format, broken lines and encodings in `read_csv`,
and missing values or text passed to a scikit-learn model.

## 3. A memory guard

([`examples/memory.py`](https://github.com/sharing-123/unsilent/blob/main/examples/memory.py))

```
unsilent.memory.MemoryGuardError: This merge was stopped before it ran: it would make 90,000,000,001 rows, about 2.6 TB, and 12 GB of memory is free.
Keys that create the most rows:
  'unknown': 300,000 left x 300,000 right = 90,000,000,000 rows
Fix: remove repeated keys on one side (drop_duplicates or groupby), or add another key column
To run it anyway: with unsilent.allow_large(): ...
```

It covers `merge`, `join`, `pivot`, `pivot_table`, `get_dummies` and `read_csv`. Merge row counts are
computed exactly from the keys. A call is stopped only when the result alone is larger than the
memory that is free, so a call that is let through can still run out during its own work.

## How it behaves

- **Your results do not change.** The original function runs with your own arguments and its result is returned untouched. The one exception is the memory guard, which raises `MemoryGuardError` (a `MemoryError`) instead of starting a call that cannot fit.
- **It reports effects, not style.** `groupby` on a column with no missing keys says nothing.
- **It skips library internals.** Only calls made by your code are reported, once per line.
- **It has no dependencies** and does not import pandas or scikit-learn for you.
- In a script the report goes to stderr at exit; in a notebook it follows each cell.

## What it reports

| Rule | What happened silently |
|---|---|
| `groupby_null_keys` | rows with a missing key were left out |
| `value_counts_nulls` | missing values were not counted |
| `merge_null_keys` | missing keys matched each other, unlike in SQL |
| `merge_many_to_many` | keys repeated on both sides multiplied rows |
| `all_missing_sum` | the sum of nothing but missing values became 0 |
| `corr_pairwise` | each correlation used a different set of rows |
| `pivot_table_mean` | duplicate rows were averaged by default |
| `coerced_to_missing` | `errors="coerce"` turned real values into missing |
| `ambiguous_dates` | `03/04/2024` was read as month first |
| `arithmetic_alignment` | Series were matched by label and gained missing values |
| `ttest_equal_var` | equal variance was assumed, and it changes the p-value |
| `chi2_yates` | Yates' correction was applied, and it changes the p-value |
| `statsmodels_missing` | a formula model dropped rows with missing values |
| `ols_no_intercept` | `OLS` was fitted without an intercept |
| `logistic_l2` | default regularization shrank the coefficients |
| `hgb_holdout` | gradient boosting held out rows for early stopping |

## API

```python
import unsilent

unsilent.start()      # same as import unsilent.auto
unsilent.start(errors=False, memory=False)  # only the report
unsilent.findings()   # list of Finding(rule, message, fix, file, line)
unsilent.report()     # the same as text
unsilent.stop()       # puts every original function back

with unsilent.allow_large():   # run something big anyway
    ...
```

## Known limits

- **Error notes contain values from your data.** If your logs must not, use `start(errors=False)`.
- The guard does not see Polars, NumPy, or merges on part of a MultiIndex. On macOS it compares with total memory, not free memory.
- A merge costs more time, because its keys are checked. See the numbers below.
- Put the import first. `from scipy.stats import ttest_ind` before unsilent starts is not seen.
- `read_csv` is not covered: values such as `"NA"` becoming missing, or lost leading zeros, are not reported.
- NumPy's `np.std` (`ddof=0`, unlike pandas) is not covered. pandas 2 recognises `np.std` by identity, so wrapping it could change results.
- Warnings that libraries raise from a wrapped function may point at `unsilent/core.py` instead of your line. Python hides `DeprecationWarning` outside `__main__`, so some of those may not show.
- `ttest_equal_var`, `chi2_yates` and `logistic_l2` run the calculation a second time to measure the effect. Logistic refits are skipped above 100,000 cells.
- A `C=1.0` (or `alpha=1.0`) you wrote yourself in `LogisticRegression` looks the same as the default.

## Cost

Measured on one Windows laptop with pandas 2.3; expect some variation.

| Operation | Without | With unsilent |
|---|---|---|
| `df["col"]` | 1.9 µs | 2.2 µs |
| merge, 1M x 1k rows | 151 ms | 203 ms |
| merge, 1M x 1M rows | 266 ms | 725 ms |

## Development

```
pip install -e ".[test]"
pytest
```

CI runs Python 3.11 to 3.14 with pandas 2.2 to 3 on Linux, Windows and macOS. MIT license.
