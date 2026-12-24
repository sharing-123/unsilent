"""Collects every number shown in the README by running the real libraries.

    python showcase/evidence.py     # writes docs/evidence.json

The data is synthetic and seeded. `silent` is what the default call gives,
`explicit` is what the fix suggested by unsilent gives.
"""
import json
import os
import platform
import statistics
import subprocess
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
import sklearn
import statsmodels
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy import stats
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "src"))
import unsilent  # noqa: E402
from unsilent import memory  # noqa: E402

warnings.simplefilter("ignore")
unsilent.start()
rng = np.random.default_rng(7)
n = 1000

orders = pd.DataFrame({
    "city": rng.choice(["Bandung", "Jakarta", "Medan"], n),
    "customer": rng.integers(0, 400, n).astype(float),
    "revenue": rng.gamma(4, 25, n).round(2),
})
orders.loc[rng.choice(n, 130, replace=False), "city"] = None
rules = []


def show(rule, code, unit, silent, explicit, call):
    """Run `call`, keep the finding it causes, and store both outcomes."""
    unsilent.clear()
    call()
    found = [f for f in unsilent.findings() if f.rule == rule]
    assert found, (rule, unsilent.findings())
    rules.append(dict(rule=rule, code=code, unit=unit, silent=silent, explicit=explicit,
                      message=found[0].message, fix=found[0].fix))


def money(x):
    return f"{x:,.0f}"


# ---------------------------------------------------------------- the sixteen rules
show("groupby_null_keys", 'orders.groupby("city").revenue.sum()', "total revenue",
     money(orders.groupby("city").revenue.sum().sum()),
     money(orders.groupby("city", dropna=False).revenue.sum().sum()),
     lambda: orders.groupby("city").revenue.sum())

show("value_counts_nulls", "orders.city.value_counts()", "orders counted",
     money(orders.city.value_counts().sum()), money(orders.city.value_counts(dropna=False).sum()),
     lambda: orders.city.value_counts())

left = orders[["customer", "revenue"]].copy()
left.loc[:59, "customer"] = np.nan
crm = pd.DataFrame({"customer": [*range(400), None, None, None], "segment": "a"})
show("merge_null_keys", 'orders.merge(crm, on="customer")', "rows after the merge",
     money(len(left.merge(crm, on="customer"))),
     money(len(left.dropna(subset="customer").merge(crm.dropna(subset="customer"), on="customer"))),
     lambda: left.merge(crm, on="customer"))

contacts = pd.DataFrame({"customer": np.r_[np.arange(400.0), np.arange(200.0)], "phone": "x"})
show("merge_many_to_many", 'orders.merge(contacts, on="customer")', "total revenue",
     money(orders.merge(contacts, on="customer").revenue.sum()),
     money(orders.merge(contacts.drop_duplicates("customer"), on="customer").revenue.sum()),
     lambda: orders.merge(contacts, on="customer"))

empty = pd.Series([np.nan] * 30, name="rainfall")
show("all_missing_sum", "rainfall.sum()", "sum of 30 missing readings",
     str(empty.sum()), str(empty.sum(min_count=1)), lambda: empty.sum())

x = rng.normal(size=300)
wide = pd.DataFrame({"dose": x, "response": 0.4 * x + rng.normal(size=300), "age": rng.normal(size=300)})
wide.loc[wide.response < -0.4, "age"] = np.nan
show("corr_pairwise", "df.corr()", "r of dose and response",
     f"{wide.corr().loc['dose', 'response']:.2f}", f"{wide.dropna().corr().loc['dose', 'response']:.2f}",
     lambda: wide.corr())

show("pivot_table_mean", 'orders.pivot_table("revenue", "city")', "revenue, Bandung",
     money(orders.pivot_table("revenue", "city").revenue["Bandung"]),
     money(orders.pivot_table("revenue", "city", aggfunc="sum").revenue["Bandung"]),
     lambda: orders.pivot_table("revenue", "city"))

text = pd.Series([f"{v:,.0f}" for v in rng.gamma(2, 500, n)])
show("coerced_to_missing", 'pd.to_numeric(price, errors="coerce")', "sum of the prices",
     money(pd.to_numeric(text, errors="coerce").sum()), money(pd.to_numeric(text.str.replace(",", "")).sum()),
     lambda: pd.to_numeric(text, errors="coerce"))

day = pd.Series(["03/04/2024", "05/04/2024", "07/04/2024"])
show("ambiguous_dates", "pd.to_datetime(day)", "'03/04/2024' means",
     f"{pd.to_datetime(day)[0]:%d %b}", f"{pd.to_datetime(day, format='%d/%m/%Y')[0]:%d %b}",
     lambda: pd.to_datetime(day))

a = pd.Series(1.0, index=range(0, 1000))
b = pd.Series(1.0, index=range(250, 1250))
show("arithmetic_alignment", "(this_year - last_year)", "usable rows of 1,000",
     money((a - b).notna().sum()), money((a - b.set_axis(a.index)).notna().sum()), lambda: a - b)

for seed in range(500):
    g = np.random.default_rng(seed)
    u, v = g.normal(0, 1, 40), g.normal(1.1, 3.2, 14)
    student, welch = stats.ttest_ind(u, v).pvalue, stats.ttest_ind(u, v, equal_var=False).pvalue
    if student < 0.03 and welch > 0.1:
        break
show("ttest_equal_var", "stats.ttest_ind(a, b)", "p value",
     f"{student:.3f}", f"{welch:.3f}", lambda: stats.ttest_ind(u, v))

table = [[12, 5], [6, 13]]
show("chi2_yates", "stats.chi2_contingency(table)", "p value",
     f"{stats.chi2_contingency(table)[1]:.3f}", f"{stats.chi2_contingency(table, correction=False)[1]:.3f}",
     lambda: stats.chi2_contingency(table))

panel = pd.DataFrame({"y": rng.normal(size=500), "x1": rng.normal(size=500), "x2": rng.normal(size=500)})
panel.loc[rng.choice(500, 180, replace=False), "x2"] = np.nan
show("statsmodels_missing", 'smf.ols("y ~ x1 + x2", df).fit()', "rows in the model, of 500",
     money(smf.ols("y ~ x1 + x2", panel).fit().nobs), "error", lambda: smf.ols("y ~ x1 + x2", panel).fit())

sqm = rng.uniform(40, 120, 200)
price = 300 + 2 * sqm + rng.normal(0, 15, 200)
show("ols_no_intercept", "sm.OLS(price, sqm).fit()", "price per extra m²",
     f"{sm.OLS(price, sqm).fit().params[0]:.2f}", f"{sm.OLS(price, sm.add_constant(sqm)).fit().params[1]:.2f}",
     lambda: sm.OLS(price, sqm).fit())

X = rng.normal(0, 0.3, (120, 2))
y = (X[:, 0] * 6 + rng.logistic(size=120) > 0).astype(int)
loose = {"alpha": 1e-10} if "alpha" in LogisticRegression().get_params() else {"C": 1e10}
show("logistic_l2", "LogisticRegression().fit(X, y)", "coefficient (true value 6)",
     f"{LogisticRegression().fit(X, y).coef_[0, 0]:.2f}", f"{LogisticRegression(**loose).fit(X, y).coef_[0, 0]:.2f}",
     lambda: LogisticRegression().fit(X, y))

XX = rng.normal(size=(12_000, 3))
yy = (XX[:, 0] + rng.normal(size=12_000) > 0).astype(int)
show("hgb_holdout", "HistGradientBoostingClassifier().fit(X, y)", "rows used for training",
     money(12_000 - 1_200), money(12_000), lambda: HistGradientBoostingClassifier(max_iter=20).fit(XX, yy))

# ---------------------------------------------------------------- the memory guard: predicted against real rows
predicted = []
real_available, real_stop = memory.available_bytes, memory.stop_if_too_big
memory.available_bytes = lambda: 0
memory.stop_if_too_big = lambda size, what, rows, *rest: predicted.append(int(rows.split()[0].replace(",", "")))
merges = []
for i in range(400):
    g = np.random.default_rng(i)
    keys = int(g.integers(1, 400))
    l = pd.DataFrame({"k": g.integers(0, keys, int(10 ** g.uniform(0.3, 3.3))), "x": 1})
    r = pd.DataFrame({"k": g.integers(0, keys, int(10 ** g.uniform(0.3, 3.3))), "z": 1})
    how = str(g.choice(["inner", "left", "right", "outer"]))
    predicted.clear()
    out = l.merge(r, on="k", how=how)
    merges.append([how, predicted[0], len(out)])
memory.available_bytes, memory.stop_if_too_big = real_available, real_stop

# ---------------------------------------------------------------- cost, on and off taken in turns
N = 1_000_000
big = pd.DataFrame({"k": rng.integers(0, 1000, N), "v": rng.random(N)})
dim = big.drop_duplicates("k")[["k"]].assign(w=1.0)
half = pd.DataFrame({"k": rng.permutation(N), "w": 1.0})


def columns():
    for _ in range(5000):
        dim["k"]


cost = []
for name, f in {"df[col] x 5,000": columns, "groupby, 1M rows": lambda: big.groupby("k").v.sum(),
                "merge, 1M x 1k": lambda: big.merge(dim, on="k"),
                "merge, 1M x 1M": lambda: big.merge(half, on="k")}.items():
    times = {True: [], False: []}
    f()
    for i in range(18):
        on = i % 2 == 0
        unsilent.start() if on else unsilent.stop()
        t = time.perf_counter()
        f()
        times[on].append((time.perf_counter() - t) * 1000)
    cost.append(dict(name=name, off=round(statistics.median(times[False]), 1), on=round(statistics.median(times[True]), 1)))
unsilent.stop()



def example(name):
    """What the example really prints, from its last traceback line on."""
    env = {**os.environ, "PYTHONPATH": str(HERE.parent / "src"), "PYTHONIOENCODING": "utf8"}
    out = subprocess.run([sys.executable, name], cwd=HERE.parent / "examples", env=env,
                         capture_output=True, text=True, encoding="utf8").stderr
    start = max(out.rfind("\nValueError:"), out.rfind("\nunsilent.memory.MemoryGuardError:"))
    return out[start + 1:].strip()


assert "held out 1200 of 12000" in rules[-1]["message"]
result = dict(
    cities=orders.city.fillna("missing").value_counts().to_dict(),
    output={k: example(f"{k}.py") for k in ("sales", "errors", "memory")},
    versions=dict(python=platform.python_version(), pandas=pd.__version__, scipy=scipy.__version__,
                  statsmodels=statsmodels.__version__, sklearn=sklearn.__version__, system=platform.system()),
    rules=rules, merges=merges, exact=sum(p == a for _, p, a in merges), cost=cost)
(HERE.parent / "docs" / "evidence.json").write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf8", newline="\n")
print(result["versions"], "exact", result["exact"], "of", len(merges))
for r in rules:
    print(f"{r['rule']:21} {r['unit']:28} {r['silent']:>9} -> {r['explicit']:>9} | {r['message'][:110]}")
print(cost)
