# Changelog

## 0.2.0

First public version.

- Reports 16 silent decisions made by pandas, SciPy, statsmodels and scikit-learn.
- Adds notes to exceptions that show the rows and values behind them.
- Stops merges, joins, pivots, `get_dummies` and `read_csv` whose result cannot fit in memory.
