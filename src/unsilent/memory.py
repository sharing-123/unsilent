"""Stops operations whose result cannot fit in memory, before they start.

Sizes are predicted from the data. A call is stopped only when the prediction
is larger than the memory that is free right now.
"""
import contextlib
import itertools
import os
import sys

from .core import _local, patch_guard


class MemoryGuardError(MemoryError):
    """Raised instead of running an operation that would not fit in memory."""


@contextlib.contextmanager
def allow_large():
    """Run the code inside without the memory guard."""
    before = getattr(_local, "allow_large", False)
    _local.allow_large = True
    try:
        yield
    finally:
        _local.allow_large = before


# ----------------------------------------------------------- available memory

def _windows():
    import ctypes

    class Status(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
            (name, ctypes.c_ulonglong) for name in
            ("total", "available", "total_page", "available_page", "total_virtual", "available_virtual", "extended")]

    status = Status(length=ctypes.sizeof(Status))
    return status.available if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)) else None


def _read(path):
    try:
        with open(path) as file:
            return file.read()
    except OSError:
        return ""


def _linux():
    free = next((int(line.split()[1]) * 1024 for line in _read("/proc/meminfo").splitlines()
                 if line.startswith("MemAvailable")), None)
    # Containers (Docker, Kaggle, Colab) may allow less than the machine has.
    for limit, used in (("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory.current"),
                        ("/sys/fs/cgroup/memory/memory.limit_in_bytes", "/sys/fs/cgroup/memory/memory.usage_in_bytes")):
        limit, used = _read(limit).strip(), _read(used).strip()
        if limit.isdigit() and used.isdigit() and free is not None:
            free = min(free, max(int(limit) - int(used), 0))
    return free


def available_bytes():
    """Free memory in bytes, or None if it cannot be determined."""
    if sys.platform == "win32":
        return _windows()
    if sys.platform.startswith("linux"):
        return _linux()
    try:  # macOS and others: total memory, so only the clearly impossible is stopped
        return os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
    except (ValueError, OSError, AttributeError):
        return None


def _size(n):
    for unit in ("bytes", "KB", "MB", "GB"):
        if n < 1024:
            break
        n /= 1024
    else:
        unit = "TB"
    return f"{n:,.0f} {unit}" if n >= 10 or unit == "bytes" else f"{n:.1f} {unit}"


def stop_if_too_big(size, what, shape, detail, fix):
    free = available_bytes()
    if free is None or size <= free:
        return
    lines = [f"This {what} was stopped before it ran: it would make {shape}, about {_size(size)}, "
             f"and {_size(free)} of memory is free.", *detail, f"Fix: {fix}",
             "To run it anyway: with unsilent.allow_large(): ..."]
    raise MemoryGuardError("\n".join(lines))


def _limit():
    """Free memory to compare quick upper bounds with, or None to skip the guard."""
    return None if getattr(_local, "allow_large", False) else available_bytes()


# --------------------------------------------------------------------- merge

def _row_bytes(frame):
    return frame.memory_usage(index=False).sum() / len(frame) if len(frame) else 0


def _key_counts(left, right):
    from .rules import _pairs

    names = [f"k{i}" for i in range(left.shape[1])]
    return _pairs(left.set_axis(names, axis=1), right.set_axis(names, axis=1))


def _rows(pairs, left, right, how):
    rows = sum(int(a) * int(b) for a, b in zip(pairs["n_x"], pairs["n_y"])) if len(pairs) < 1000 else int(
        (pairs["n_x"].astype("float64") * pairs["n_y"]).sum())
    if how in ("left", "outer"):
        rows += left - int(pairs["n_x"].sum())
    if how in ("right", "outer"):
        rows += right - int(pairs["n_y"].sum())
    return rows


def merged_rows(left, right, how):
    """Exact number of rows a merge on these key columns returns."""
    if how == "cross":
        return len(left) * len(right)
    return _rows(_key_counts(left, right), len(left), len(right), how)


def _guard_join(left, right, left_keys, right_keys, how, what):
    from .rules import one_side_unique

    free = _limit()
    if free is None or how not in ("inner", "left", "right", "outer", "cross"):
        return
    width = _row_bytes(left) + _row_bytes(right) + 16  # 16: the row positions pandas builds
    n, m = len(left), len(right)
    if (n * m + n + m) * width <= free:
        return
    detail = []
    if how == "cross":
        rows = n * m
        fix = "filter both tables first, or join on a key"
    else:
        if left_keys is None or right_keys is None or left_keys.shape[1] != right_keys.shape[1]:
            return
        if (n + m) * width <= free and one_side_unique(left_keys, right_keys):
            return  # the result has at most n + m rows
        pairs = _key_counts(left_keys, right_keys)
        rows = _rows(pairs, n, m, how)
        top = pairs.assign(rows=pairs["n_x"].astype("float64") * pairs["n_y"]).nlargest(3, "rows")
        top = top[top["rows"] > 1]
        if len(top):
            keys = [c for c in pairs.columns if c.startswith("k")]
            detail.append("Keys that create the most rows:")
            for _, row in top.iterrows():
                key = ", ".join(repr(row[k]) for k in keys)
                detail.append(f"  {key}: {row['n_x']:,} left x {row['n_y']:,} right = {row['rows']:,.0f} rows")
        fix = "remove repeated keys on one side (drop_duplicates or groupby), or add another key column"
    stop_if_too_big(rows * width, what, f"{rows:,} rows", detail, fix)


def _column_keys(frame, on):
    on = on if isinstance(on, list) else [on]
    try:
        return frame[on] if all(k in frame.columns for k in on) else None
    except TypeError:
        return None


def merge(call):
    a = call.args
    left, right = a.get("self", a.get("left")), a["right"]
    right = right.to_frame() if right.ndim == 1 else right
    if a["on"] is None and a["left_on"] is None and not a["left_index"]:
        a["on"] = [c for c in left.columns if c in right.columns]
    keys = [side.index.to_frame() if use_index else _column_keys(side, a["on"] if a["on"] is not None else on)
            for side, use_index, on in ((left, a["left_index"], a["left_on"]), (right, a["right_index"], a["right_on"]))]
    _guard_join(left, right, *keys, a["how"], "merge")


def join(call):
    a = call.args
    left, right = a["self"], a["other"]
    if isinstance(right, (list, tuple)):
        return
    right = right.to_frame() if right.ndim == 1 else right
    keys = left.index.to_frame() if a["on"] is None else _column_keys(left, a["on"])
    _guard_join(left, right, keys, right.index.to_frame(), a["how"], "join")


# ------------------------------------------------------------------ reshaping

def _pivot(call, what):
    a, free = call.args, _limit()
    data = a.get("data", a.get("self"))
    if free is None or not {"index", "columns"} <= call.given or a["index"] is None or a["columns"] is None:
        return
    if len(data) ** 2 * data.shape[1] * 9 <= free:
        return
    index, columns = _column_keys(data, a["index"]), _column_keys(data, a["columns"])
    if index is None or columns is None:
        return
    values = a.get("values")
    if "values" in call.given and values is not None:
        width = len(values) if isinstance(values, list) else 1
    else:
        rest = data.drop(columns=[*index.columns, *columns.columns])
        width = (rest if what == "pivot" else rest.select_dtypes("number")).shape[1]
    rows, cols = len(index.drop_duplicates()), len(columns.drop_duplicates()) * width
    # 8 bytes per value and 1 for the mask of filled cells
    stop_if_too_big(rows * cols * 9, what, f"{rows:,} rows x {cols:,} columns", [],
                    "use fewer distinct values in columns, or keep the data long with groupby")


def pivot_table(call):
    _pivot(call, "pivot_table")


def pivot(call):
    _pivot(call, "pivot")


def get_dummies(call):
    import numpy as np

    a, free = call.args, _limit()
    data = a["data"]
    if free is None or a["sparse"] or not hasattr(data, "ndim") or not hasattr(data, "nunique"):
        return
    if data.ndim == 1:
        frame = data.to_frame()
    elif a["columns"] is not None:
        frame = data[list(a["columns"])]
    else:
        frame = data.select_dtypes(["object", "string", "category"])
    if len(frame) ** 2 * frame.shape[1] * 8 <= free:
        return
    cell = np.dtype(a["dtype"] or bool).itemsize
    counts = frame.nunique()
    cols = int(counts.sum())
    size = (len(frame) * cols + int((counts.astype("int64") ** 2).max())) * cell
    stop_if_too_big(size, "get_dummies", f"{len(frame):,} rows x {cols:,} columns",
                    [f"  {name!r}: {n:,} distinct values" for name, n in counts.nlargest(3).items()],
                    "pass sparse=True, or group rare values first")


# ------------------------------------------------------------------- read_csv

_SAMPLE = 5000


def read_csv(call):
    a, free = call.args, _limit()
    path = a["filepath_or_buffer"]
    if free is None or not isinstance(path, (str, os.PathLike)) or not os.path.isfile(path):
        return
    if any(a.get(k) for k in ("nrows", "chunksize", "iterator")):
        return
    packed = str(path).lower().endswith((".gz", ".bz2", ".zip", ".xz", ".zst", ".tar"))
    size = os.path.getsize(path)
    if packed or a["compression"] not in ("infer", None) or size * 10 <= free:
        return
    with open(path, "rb") as file:
        sampled = sum(len(line) for line in itertools.islice(file, _SAMPLE + 1))
    if a.get("skipfooter") or not sampled:
        return
    head = call.again(nrows=_SAMPLE)
    needed = int(head.memory_usage(deep=True).sum() * max(size / sampled, 1))
    stop_if_too_big(needed, "read_csv", f"a table from a {_size(size)} file", [],
                    "read part of it with usecols=[...] or chunksize=..., or query the file with Polars or DuckDB")


def _pandas(pd):
    patch_guard(pd.DataFrame, "merge", merge)
    patch_guard(pd, "merge", merge)
    patch_guard(pd.DataFrame, "join", join)
    for owner in (pd.DataFrame, pd):
        patch_guard(owner, "pivot_table", pivot_table)
        patch_guard(owner, "pivot", pivot)
    patch_guard(pd, "get_dummies", get_dummies)
    patch_guard(pd, "read_csv", read_csv)


INSTALLERS = {"pandas": _pandas}
