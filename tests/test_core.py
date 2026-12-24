"""The package must never change results, break code, or report library internals."""
import subprocess
import sys
import textwrap
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.linear_model import LogisticRegression

import unsilent
from unsilent import core

SRC = str(Path(__file__).parents[1] / "src")


@pytest.fixture(autouse=True)
def clean():
    unsilent.clear()
    yield
    unsilent.stop()
    unsilent.clear()


def run(code):
    code = f"import sys; sys.path.insert(0, {SRC!r})\n" + textwrap.dedent(code)
    return subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)


def test_stop_restores_everything():
    before = (pd.DataFrame.groupby, pd.merge, "value_counts" in vars(pd.Series), LogisticRegression.fit)
    unsilent.start()
    assert pd.DataFrame.groupby is not before[0]
    unsilent.start()  # twice is harmless
    unsilent.stop()
    assert (pd.DataFrame.groupby, pd.merge, "value_counts" in vars(pd.Series), LogisticRegression.fit) == before


def test_results_and_random_state_unchanged():
    df = pd.DataFrame({"k": ["a", None, "b", "a"], "v": [1.0, 2, 3, 4]})
    rng = np.random.default_rng(0)
    X = rng.normal(size=(80, 2))
    y = (X[:, 0] + rng.normal(size=80) > 0).astype(int)

    def work():
        np.random.seed(0)
        out = [df.groupby("k").v.sum(), df.merge(df, on="k"), df.pivot_table(index="k", values="v")]
        coef = LogisticRegression(solver="liblinear").fit(X, y).coef_
        return out, coef, np.random.random()

    plain = work()
    unsilent.start()
    watched = work()
    assert unsilent.findings()
    for a, b in zip(plain[0], watched[0]):
        assert a.equals(b)
    assert np.array_equal(plain[1], watched[1])
    assert plain[2] == watched[2]


def test_library_internal_calls_are_ignored():
    unsilent.start()
    pd.DataFrame({"k": ["a", None]}).describe(include="all")
    assert unsilent.findings() == []


def test_same_line_reported_once():
    unsilent.start()
    s = pd.Series(["a", None])
    for _ in range(3):
        s.value_counts()
    assert len(unsilent.findings()) == 1


def test_original_errors_pass_through():
    unsilent.start()
    with pytest.raises(KeyError):
        pd.DataFrame({"a": [1]}).groupby("nope")


def test_broken_check_never_breaks_user_code():
    class Lib:
        def f(self):
            return 42

    def bad(call):
        raise RuntimeError("boom")

    core.patch(Lib, "f", "bad", bad)
    unsilent.start()
    assert Lib().f() == 42
    assert "boom" in unsilent.failures()[0]
    assert "1 check failed" in unsilent.report()


def test_auto_works_before_libraries_are_imported():
    out = run("""
        import unsilent.auto
        import pandas as pd
        from scipy.stats import chi2_contingency
        pd.Series(["a", None]).value_counts()
        chi2_contingency([[12, 5], [6, 12]])
    """)
    assert out.returncode == 0, out.stderr
    assert "value_counts_nulls" in out.stderr and "chi2_yates" in out.stderr
    assert out.stdout == ""


def test_call_site_is_user_code_with_forward_slash_path():
    code = f"import sys; sys.path.insert(0, {SRC.replace(chr(92), '/')!r})\n"
    code += "import unsilent.auto, pandas as pd\npd.Series(['a', None]).value_counts()"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
    assert "notebook cell:3" not in out.stderr
    assert "<string>:3  value_counts_nulls" in out.stderr


def test_nothing_printed_when_nothing_happened():
    out = run("import unsilent.auto\nimport pandas as pd\npd.Series([1]).value_counts()")
    assert (out.returncode, out.stdout, out.stderr) == (0, "", "")


def test_does_not_import_heavy_libraries_itself():
    out = run("import unsilent.auto\nprint([m for m in ('pandas','scipy','sklearn','statsmodels') if m in sys.modules])")
    assert out.stdout.strip() == "[]"


def test_notebook_reports_after_each_cell():
    out = run("""
        from IPython.core.interactiveshell import InteractiveShell
        sh = InteractiveShell.instance()
        sh.run_cell("import unsilent.auto, pandas as pd; s = pd.Series(['a', None])")
        sh.run_cell("_ = s.value_counts()")
        print("BETWEEN", file=sys.stderr)
        sh.run_cell("_ = s.value_counts()")
        sh.run_cell("1")
    """)
    first, second = out.stderr.split("BETWEEN")
    assert first.count("value_counts_nulls") == 1
    assert second.count("value_counts_nulls") == 1


def test_notebook_traceback_shows_the_explanation():
    out = run("""
        from IPython.core.interactiveshell import InteractiveShell
        sh = InteractiveShell.instance()
        sh.run_cell("import unsilent.auto, pandas as pd")
        sh.run_cell("pd.DataFrame({'price ': [1]})['price']")
    """)
    assert "the difference is a space" in out.stdout + out.stderr


def test_estimators_are_explained_when_sklearn_comes_later():
    out = run("""
        import unsilent.auto
        import pandas as pd
        from sklearn.svm import SVC
        SVC().fit(pd.DataFrame({"age": [1, None]}), [0, 1])
    """)
    assert "'age': 1 of 2 rows" in out.stderr


def test_libraries_are_recognised_in_any_folder():
    out = run("""
        import unsilent, unsilent.auto
        import pandas as pd
        code = "pd.Series([1, None]).value_counts()"
        for module, file, expected in [
            ("pandas.core.x", "/opt/python/pandas/core/x.py", 0),
            ("other", "/usr/lib/python3/dist-packages/other.py", 0),
            ("app", "/opt/python/app.py", 1),
            ("app", "/home/me/my-site-packages/app.py", 1),
        ]:
            unsilent.clear()
            exec(compile(code, file, "exec"), {"__name__": module, "pd": pd})
            assert len(unsilent.findings()) == expected, (module, unsilent.findings())
        print("all good")
    """)
    assert "all good" in out.stdout, out.stderr
