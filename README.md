<p align="center"><img src="assets/banner.webp" width="100%" alt="unsilent. Your data libraries make decisions without telling you. This one tells you."></p>

<h1 align="center">unsilent</h1>

<p align="center"><em>One import that makes pandas, SciPy, statsmodels and scikit-learn account for what they did to your data.</em></p>

<p align="center">
  <a href="#sixteen-defaults-worth-arguing-about"><img src="https://img.shields.io/badge/Silent_defaults-16_surfaced-e9c583?style=for-the-badge&labelColor=050813" alt="Silent defaults 16 surfaced"></a>
  <a href="#predicted-against-returned"><img src="https://img.shields.io/badge/Merge_sizing-400_of_400_exact-2446a8?style=for-the-badge&labelColor=050813" alt="Merge sizing 400 of 400 exact"></a>
  <a href="https://github.com/sharing-123/unsilent/actions/runs/51567367408"><img src="https://img.shields.io/badge/CI-2%2C248_runs_passing-1b2650?style=for-the-badge&labelColor=050813&logo=githubactions&logoColor=e9c583" alt="CI 2,248 runs passing"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/Python-3.11_to_3.14-26315c?style=for-the-badge&labelColor=050813&logo=python&logoColor=e9c583" alt="Python 3.11 to 3.14"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/Dependencies-none-7a5c2c?style=for-the-badge&labelColor=050813" alt="Dependencies none"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-1b2650?style=for-the-badge&labelColor=050813" alt="License MIT"></a>
  <a href="https://sharing-123.github.io/unsilent/"><img src="https://img.shields.io/badge/Showcase-WebGL-3a1a2c?style=for-the-badge&labelColor=050813&logo=threedotjs&logoColor=e9c583" alt="Showcase WebGL"></a>
  <a href="https://colab.research.google.com/github/sharing-123/unsilent/blob/main/examples/unsilent.ipynb"><img src="https://img.shields.io/badge/Tutorial-Open_in_Colab-e9c583?style=for-the-badge&labelColor=050813&logo=googlecolab&logoColor=e9c583" alt="Tutorial: open in Colab"></a>
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> &nbsp;·&nbsp; <a href="#how-to-use-it">How to use it</a> &nbsp;·&nbsp; <a href="#what-it-does">What it does</a> &nbsp;·&nbsp; <a href="#sixteen-defaults-worth-arguing-about">Sixteen defaults</a> &nbsp;·&nbsp; <a href="#evidence">Evidence</a> &nbsp;·&nbsp; <a href="#how-it-works">How it works</a> &nbsp;·&nbsp; <a href="#limits">Limits</a> &nbsp;·&nbsp; <a href="https://sharing-123.github.io/unsilent/">Live showcase</a>
</p>

<p align="center"><img src="assets/divider.svg" width="100%" alt=""></p>

## Quick start

```bash
pip install git+https://github.com/sharing-123/unsilent
```

```python
import unsilent.auto   # above your other imports
```

That is the entire integration. In a script, the report goes to stderr on exit. In a notebook, it follows the cell that caused it.

Prefer to try it first? The [tutorial notebook](https://colab.research.google.com/github/sharing-123/unsilent/blob/main/examples/unsilent.ipynb) runs in Google Colab with nothing to install or upload.

<p align="center"><img src="assets/stats.svg" width="100%" alt="16 silent defaults surfaced, 400 of 400 merge sizes predicted exactly, 2,248 test runs with none failing, no dependencies"></p>

<p align="center"><a href="https://sharing-123.github.io/unsilent/"><img src="assets/journey.webp" width="100%" alt="A continuous pass through every scene"></a></p>
<p align="center"><sub><em>The whole argument in one pass. Every bead, slab and column is driven by the measurements in <a href='docs/evidence.json'>evidence.json</a>.</em></sub></p>

<p align="center"><img src="assets/divider.svg" width="100%" alt=""></p>

## Why it exists

The expensive mistakes in data work seldom raise an exception. A `groupby` discards the rows whose key is missing. A merge fans out on a duplicated key. A date parser settles on American order because nothing contradicted it. Each is defensible, and each is invisible at the moment it matters.

<p align="center"><a href="https://sharing-123.github.io/unsilent/"><img src="assets/groupby.webp" width="100%" alt="1,000 orders fall through a groupby and 130 are left out"></a></p>
<p align="center"><sub><em>1,000 synthetic orders pass through <code>groupby('city')</code>. The 130 without a city never reach the table, and 13% of revenue goes with them. unsilent recovers the count.</em></sub></p>

unsilent runs the original function untouched, inspects what it did, and speaks only when a default altered the outcome. A `groupby` on a complete key says nothing.

<p align="center"><img src="assets/divider.svg" width="100%" alt=""></p>

## How to use it

### 1. Import it first, change nothing else

```python
import unsilent.auto

import pandas as pd

orders = pd.DataFrame({"city": ["Bandung", None, "Medan"], "revenue": [120, 80, 95]})
print(orders.groupby("city")["revenue"].sum())
```

### 2. Read the report

```
unsilent: 1 thing your libraries did without telling you

  orders.py:6  groupby_null_keys
    groupby left out 1 of 3 rows because the key is missing ('city').
    Fix: pass dropna=False to keep them as their own group
```

Each finding gives the line, the rule, what happened to your data, and the argument that settles it.

### 3. Make the choice explicit

```python
print(orders.groupby("city", dropna=False)["revenue"].sum())   # keep them
print(orders.groupby("city", dropna=True)["revenue"].sum())    # or leave them out, on purpose
```

Either way the report falls silent, because the decision is now yours.

### 4. Hold a pipeline to it

```python
import unsilent

def test_pipeline_makes_no_silent_decisions():
    unsilent.start()
    unsilent.clear()
    run_pipeline()   # your own code
    assert not unsilent.findings(), unsilent.report()
```

### Controls

| Call | Effect |
|---|---|
| `import unsilent.auto` | Switches everything on; the same as `unsilent.start()` |
| `unsilent.start(errors=False)` | Leaves exceptions alone, so no data values reach your logs through them |
| `unsilent.start(memory=False)` | Never stops a call |
| `unsilent.findings()` | A list of `Finding(rule, message, fix, file, line)` |
| `unsilent.report()` | The same as text |
| `unsilent.clear()` | Forgets what was found so far |
| `with unsilent.allow_large(): ...` | Lets one oversized call run anyway |
| `unsilent.stop()` | Puts every original function back |

<p align="center"><img src="assets/divider.svg" width="100%" alt=""></p>

## What it does

| | Capability | What you get |
|---|---|---|
| **I** | [A report of silent decisions](#a-report-of-silent-decisions) | One finding per line of your code, each with a fix |
| **II** | [Errors that finish the inspection](#errors-that-finish-the-inspection) | Every offending value, attached to the original exception |
| **III** | [A memory guard that counts first](#a-memory-guard-that-counts-first) | A refusal before the allocation, naming the keys responsible |

### A report of silent decisions

<p align="center"><a href="https://sharing-123.github.io/unsilent/"><img src="assets/report.webp" width="100%" alt="The report printed for examples/sales.py"></a></p>
<p align="center"><sub><em>The verbatim report for <a href='examples/sales.py'>examples/sales.py</a>, a script that finishes without a single warning.</em></sub></p>

<details>
<summary>The same report as text</summary>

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

</details>

### Errors that finish the inspection

pandas stops at the first value it cannot parse, so you repair one, rerun, and meet the next. unsilent examines the whole column and attaches what it finds to the same exception.

<p align="center"><a href="https://sharing-123.github.io/unsilent/"><img src="assets/errors.webp" width="100%" alt="Four values, of which pandas names one and unsilent finds three"></a></p>
<p align="center"><sub><em>pandas names <code>'1,200'</code> and stops. The remaining rows are inspected, and the proposed fix is executed before it is suggested.</em></sub></p>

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

The exception keeps its type and its message, so existing `except ValueError` blocks behave as before. The same treatment covers misspelled columns, merge keys of different types, failed `validate=`, dates that contradict their format, broken lines and encodings in `read_csv`, and missing or textual values handed to a scikit-learn estimator.

### A memory guard that counts first

A placeholder such as `"unknown"` on both sides of a join is enough to exhaust any machine. The row count of a merge can be known in advance from its keys, so unsilent works it out before pandas allocates anything.

<p align="center"><a href="https://sharing-123.github.io/unsilent/"><img src="assets/memory.webp" width="100%" alt="A 2.6 TB merge drawn to scale beside the memory that is free"></a></p>
<p align="center"><sub><em>Volumes are to scale, rounded to whole cells. The gold cell is the memory that was free; the lattice is what the merge would have required.</em></sub></p>

```
unsilent.memory.MemoryGuardError: This merge was stopped before it ran: it would make 90,000,000,001 rows, about 2.6 TB, and 19 GB of memory is free.
Keys that create the most rows:
  'unknown': 300,000 left x 300,000 right = 90,000,000,000 rows
Fix: remove repeated keys on one side (drop_duplicates or groupby), or add another key column
To run it anyway: with unsilent.allow_large(): ...
```

The guard covers `merge`, `join`, `pivot`, `pivot_table`, `get_dummies` and `read_csv`. It intervenes only when the result alone would exceed free memory, so a call it admits can still run out while working.

<p align="center"><img src="assets/divider.svg" width="100%" alt=""></p>

## Sixteen defaults worth arguing about

<p align="center"><a href="https://sharing-123.github.io/unsilent/"><img src="assets/sixteen.webp" width="100%" alt="Sixteen rules in orbit, each with its default and explicit result"></a></p>
<p align="center"><sub><em>Sixteen rules, each with the number you get by default and the number you get once the choice is explicit.</em></sub></p>

None of these defaults is a bug, and some are the better choice; statisticians still disagree about Yates' correction. The point is that the choice should be yours. Every figure below was measured on seeded synthetic data. In the pictures, ruby is the default and gold is the explicit alternative.

### Rows and keys

| | What happens silently | Measured | Default | Explicit |
|---|---|---|---:|---:|
| 01 | Rows with a missing key are excluded<br><sub><code>groupby_null_keys</code></sub> | Total revenue | 85,751 | **98,400** |
| 02 | Missing values go uncounted<br><sub><code>value_counts_nulls</code></sub> | Orders counted | 870 | **1,000** |
| 03 | Missing keys match each other<br><sub><code>merge_null_keys</code></sub> | Rows after the merge | 1,120 | **940** |
| 04 | Duplicate keys inflate the total<br><sub><code>merge_many_to_many</code></sub> | Total revenue | 148,866 | **98,400** |

<details>
<summary>See these four as pictures</summary>
<br>

<table>
<tr><td width="50%" valign="top"><img src="assets/stills/groupby_null_keys.jpg" alt="Rows with a missing key are excluded"><br><sub><strong>01 · Rows with a missing key are excluded</strong><br><code>groupby_null_keys</code> · total revenue: 85,751 by default, 98,400 made explicit</sub></td><td width="50%" valign="top"><img src="assets/stills/value_counts_nulls.jpg" alt="Missing values go uncounted"><br><sub><strong>02 · Missing values go uncounted</strong><br><code>value_counts_nulls</code> · orders counted: 870 by default, 1,000 made explicit</sub></td></tr>
<tr><td width="50%" valign="top"><img src="assets/stills/merge_null_keys.jpg" alt="Missing keys match each other"><br><sub><strong>03 · Missing keys match each other</strong><br><code>merge_null_keys</code> · rows after the merge: 1,120 by default, 940 made explicit</sub></td><td width="50%" valign="top"><img src="assets/stills/merge_many_to_many.jpg" alt="Duplicate keys inflate the total"><br><sub><strong>04 · Duplicate keys inflate the total</strong><br><code>merge_many_to_many</code> · total revenue: 148,866 by default, 98,400 made explicit</sub></td></tr>
</table>

</details>

### Values and dates

| | What happens silently | Measured | Default | Explicit |
|---|---|---|---:|---:|
| 05 | Nothing adds up to zero<br><sub><code>all_missing_sum</code></sub> | Sum of 30 missing readings | 0.0 | **nan** |
| 06 | Each correlation has its own sample<br><sub><code>corr_pairwise</code></sub> | r of dose and response | 0.25 | **0.22** |
| 07 | Duplicates are averaged, not summed<br><sub><code>pivot_table_mean</code></sub> | Revenue, Bandung | 98 | **27,053** |
| 08 | Valid prices become NaN<br><sub><code>coerced_to_missing</code></sub> | Sum of the prices | 309,620 | **1,019,426** |
| 09 | April is read as March<br><sub><code>ambiguous_dates</code></sub> | '03/04/2024' means | 04 Mar | **03 Apr** |
| 10 | Series align on labels, not position<br><sub><code>arithmetic_alignment</code></sub> | Usable rows of 1,000 | 750 | **1,000** |

<details>
<summary>See these six as pictures</summary>
<br>

<table>
<tr><td width="50%" valign="top"><img src="assets/stills/all_missing_sum.jpg" alt="Nothing adds up to zero"><br><sub><strong>05 · Nothing adds up to zero</strong><br><code>all_missing_sum</code> · sum of 30 missing readings: 0.0 by default, nan made explicit</sub></td><td width="50%" valign="top"><img src="assets/stills/corr_pairwise.jpg" alt="Each correlation has its own sample"><br><sub><strong>06 · Each correlation has its own sample</strong><br><code>corr_pairwise</code> · r of dose and response: 0.25 by default, 0.22 made explicit</sub></td></tr>
<tr><td width="50%" valign="top"><img src="assets/stills/pivot_table_mean.jpg" alt="Duplicates are averaged, not summed"><br><sub><strong>07 · Duplicates are averaged, not summed</strong><br><code>pivot_table_mean</code> · revenue, Bandung: 98 by default, 27,053 made explicit</sub></td><td width="50%" valign="top"><img src="assets/stills/coerced_to_missing.jpg" alt="Valid prices become NaN"><br><sub><strong>08 · Valid prices become NaN</strong><br><code>coerced_to_missing</code> · sum of the prices: 309,620 by default, 1,019,426 made explicit</sub></td></tr>
<tr><td width="50%" valign="top"><img src="assets/stills/ambiguous_dates.jpg" alt="April is read as March"><br><sub><strong>09 · April is read as March</strong><br><code>ambiguous_dates</code> · '03/04/2024' means: 04 Mar by default, 03 Apr made explicit</sub></td><td width="50%" valign="top"><img src="assets/stills/arithmetic_alignment.jpg" alt="Series align on labels, not position"><br><sub><strong>10 · Series align on labels, not position</strong><br><code>arithmetic_alignment</code> · usable rows of 1,000: 750 by default, 1,000 made explicit</sub></td></tr>
</table>

</details>

### Statistics and models

| | What happens silently | Measured | Default | Explicit |
|---|---|---|---:|---:|
| 11 | Equal variance is assumed<br><sub><code>ttest_equal_var</code></sub> | P value | 0.017 | **0.145** |
| 12 | A continuity correction is applied<br><sub><code>chi2_yates</code></sub> | P value | 0.045 | **0.019** |
| 13 | Incomplete rows leave the model<br><sub><code>statsmodels_missing</code></sub> | Rows in the model, of 500 | 320 | **error** |
| 14 | The line is forced through the origin<br><sub><code>ols_no_intercept</code></sub> | Price per extra m² | 5.47 | **1.94** |
| 15 | Coefficients are shrunk by default<br><sub><code>logistic_l2</code></sub> | Coefficient (true value 6) | 3.04 | **6.82** |
| 16 | A tenth of the data is held out<br><sub><code>hgb_holdout</code></sub> | Rows used for training | 10,800 | **12,000** |

<details>
<summary>See these six as pictures</summary>
<br>

<table>
<tr><td width="50%" valign="top"><img src="assets/stills/ttest_equal_var.jpg" alt="Equal variance is assumed"><br><sub><strong>11 · Equal variance is assumed</strong><br><code>ttest_equal_var</code> · p value: 0.017 by default, 0.145 made explicit</sub></td><td width="50%" valign="top"><img src="assets/stills/chi2_yates.jpg" alt="A continuity correction is applied"><br><sub><strong>12 · A continuity correction is applied</strong><br><code>chi2_yates</code> · p value: 0.045 by default, 0.019 made explicit</sub></td></tr>
<tr><td width="50%" valign="top"><img src="assets/stills/statsmodels_missing.jpg" alt="Incomplete rows leave the model"><br><sub><strong>13 · Incomplete rows leave the model</strong><br><code>statsmodels_missing</code> · rows in the model, of 500: 320 by default, error made explicit</sub></td><td width="50%" valign="top"><img src="assets/stills/ols_no_intercept.jpg" alt="The line is forced through the origin"><br><sub><strong>14 · The line is forced through the origin</strong><br><code>ols_no_intercept</code> · price per extra m²: 5.47 by default, 1.94 made explicit</sub></td></tr>
<tr><td width="50%" valign="top"><img src="assets/stills/logistic_l2.jpg" alt="Coefficients are shrunk by default"><br><sub><strong>15 · Coefficients are shrunk by default</strong><br><code>logistic_l2</code> · coefficient (true value 6): 3.04 by default, 6.82 made explicit</sub></td><td width="50%" valign="top"><img src="assets/stills/hgb_holdout.jpg" alt="A tenth of the data is held out"><br><sub><strong>16 · A tenth of the data is held out</strong><br><code>hgb_holdout</code> · rows used for training: 10,800 by default, 12,000 made explicit</sub></td></tr>
</table>

</details>

<p align="center"><img src="assets/divider.svg" width="100%" alt=""></p>

## Evidence

### Predicted against returned

<p align="center"><a href="https://sharing-123.github.io/unsilent/"><img src="assets/exact.webp" width="100%" alt="400 merges on the diagonal of predicted and returned rows"></a></p>
<p align="center"><sub><em>400 merges with random keys, sizes and join types, on logarithmic axes. All 400 predictions match the returned row count exactly.</em></sub></p>

### One bead per passing test

<p align="center"><a href="https://sharing-123.github.io/unsilent/"><img src="assets/proof.webp" width="100%" alt="2,248 beads in eight rings"></a></p>
<p align="center"><sub><em>281 tests across 8 environments, from <a href='https://github.com/sharing-123/unsilent/actions/runs/51567367408'>this CI run</a>.</em></sub></p>

<details>
<summary>The eight environments</summary>
<br>

| System | Python | pandas | Passed |
|---|---|---|---|
| Linux | 3.11 | 2.2 | 281 of 281 |
| Linux | 3.11 | 3 | 281 of 281 |
| Linux | 3.12 | 3 | 281 of 281 |
| Linux | 3.13 | 2.3 | 281 of 281 |
| Linux | 3.13 | 3 | 281 of 281 |
| Linux | 3.14 | 3 | 281 of 281 |
| Windows | 3.13 | 3 | 281 of 281 |
| macOS | 3.13 | 3 | 281 of 281 |

</details>

The suite also runs 99 ordinary and hostile calls with unsilent on and off, and requires the same result, or the same exception, from both.

### Cost

<p align="center"><img src="assets/cost.svg" width="100%" alt="Time with and without unsilent for four operations"></p>

| Operation | Without | With unsilent |
|---|---|---|
| df[col] x 5,000 | 11 ms | 12 ms |
| groupby, 1M rows | 73 ms | 71 ms |
| merge, 1M x 1k | 148 ms | 236 ms |
| merge, 1M x 1M | 260 ms | 426 ms |

Medians of nine runs each, alternating, on one Windows laptop with Python 3.12.10 and pandas 2.3.3. Differences of a few milliseconds are noise. Merges bear the real cost, because their keys are examined.

<p align="center"><img src="assets/divider.svg" width="100%" alt=""></p>

## How it works

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'primaryColor': '#0b1126', 'primaryTextColor': '#f7f2e8', 'primaryBorderColor': '#e9c583', 'lineColor': '#e9c583'}}}%%
flowchart LR
    A[Your call] --> B{Would it fit<br>in memory?}
    B -- no --> C[MemoryGuardError]
    B -- yes --> D[Original function,<br>your arguments]
    D -- raises --> E[Same exception,<br>with a note]
    D -- returns --> F[Same result,<br>untouched]
    F --> G{Did a default<br>change it?}
    G -- yes --> H[One finding<br>per line]
    G -- no --> I[Silence]
```

- **Results are never altered.** The guard is the sole exception: it raises `MemoryGuardError`, a subclass of `MemoryError`, in place of a call that cannot fit.
- **Library internals are ignored.** Only calls made by your own code are reported.
- **Nothing is imported on your behalf.** Patches are applied when you import pandas or scikit-learn yourself.

<p align="center"><img src="assets/divider.svg" width="100%" alt=""></p>

## Limits

**Privacy**

- **Error notes contain values from your data.** If your logs must not, use `start(errors=False)`.

**Coverage**

- The guard does not see Polars, NumPy, or merges on part of a MultiIndex. On macOS it compares with total memory, not free memory.
- Put the import first. `from scipy.stats import ttest_ind` before unsilent starts is not seen.
- The report does not cover `read_csv`: values such as `"NA"` becoming missing, or lost leading zeros, are not reported.
- NumPy's `np.std` (`ddof=0`, unlike pandas) is not covered. pandas 2 recognises `np.std` by identity, so wrapping it could change results.
- A `C=1.0` (or `alpha=1.0`) you wrote yourself in `LogisticRegression` looks the same as the default.

**Cost and side effects**

- A merge costs more time, because its keys are checked. The figures are under [Cost](#cost).
- Warnings that libraries raise from a wrapped function may point at `unsilent/core.py` instead of your line. Python hides `DeprecationWarning` outside `__main__`, so some of those may not show.
- `ttest_equal_var`, `chi2_yates` and `logistic_l2` run the calculation a second time to measure the effect. Logistic refits are skipped above 100,000 cells.

<p align="center"><img src="assets/divider.svg" width="100%" alt=""></p>

## Reproduce

The figures come from a [WebGL page](https://sharing-123.github.io/unsilent/) kept in [docs/](docs), which you can also serve locally:

```bash
python -m http.server 8000 -d docs
```

| Command | Result |
|---|---|
| `python showcase/evidence.py` | reruns every measurement into [docs/evidence.json](docs/evidence.json) |
| `python showcase/record.py` | films every clip on this page, frame by frame |
| `python showcase/figures.py` | redraws the SVG figures |
| `pip install -e ".[test]"`, then `pytest` | runs the test suite |

<details>
<summary>The showcase on a phone</summary>
<br>

<p align="center"><a href="https://sharing-123.github.io/unsilent/"><img src="assets/phone.webp" width="300" alt="The WebGL page on a phone"></a></p>
<p align="center"><sub><em>The same scenes on a narrow screen.</em></sub></p>

</details>

<p align="center"><img src="assets/divider.svg" width="100%" alt=""></p>

## Contributing

New rules are welcome. [CONTRIBUTING.md](CONTRIBUTING.md) sets the bar: no finding unless the outcome changed, and no change to the outcome. Releases are recorded in the [changelog](CHANGELOG.md).

<p align="center"><sub>Released under the <a href="LICENSE">MIT license</a>.</sub></p>
