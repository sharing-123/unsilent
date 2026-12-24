# Contributing

```
pip install -e ".[test]"
pytest
```

## Adding a rule

1. Add two cases to `tests/test_rules.py`: one that must be reported and one that must stay quiet.
2. Write the check in `src/unsilent/rules.py`. It gets a finished `Call` and returns `(message, fix)` or `None`.
3. Patch the function in the installer of its library, and add a row to the table in the README.

A rule is accepted when it

- returns `None` whenever the silent behaviour did not affect the result,
- never changes the user's result, data or random state,
- says what happened with numbers, and how to choose explicitly.

A report that is correct but annoying is a bug. Please open an issue with the code that caused it.
