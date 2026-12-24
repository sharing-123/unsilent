"""Wraps library functions, runs them unchanged, then checks what they did.

The original function always runs first with the caller's own arguments, and its
result is returned untouched. A check that fails is recorded, never raised.
"""
import atexit
import functools
import importlib.util
import inspect
import os
import sys
import sysconfig
import threading
from dataclasses import dataclass
from importlib.machinery import SourceFileLoader

_PACKAGE = __name__.rpartition(".")[0]
_LIBRARY_DIRS = tuple({os.path.normcase(sysconfig.get_path(k)) + os.sep
                       for k in ("stdlib", "platstdlib", "purelib", "platlib")})
# Known by name too, because `pip install --target` can put them in any folder.
_LIBRARIES = {"pandas", "numpy", "scipy", "statsmodels", "sklearn", "joblib", "patsy", "seaborn"}

_findings = []
_failures = []
_seen = set()
_patches = []  # (owner, name, original, was defined on owner itself)
_local = threading.local()
_state = {"on": False, "exit_hook": False, "printed": 0, "printed_failures": 0}


@dataclass(frozen=True)
class Finding:
    rule: str
    message: str
    fix: str
    file: str
    line: int


class Call:
    """One finished library call, as seen by a check."""

    def __init__(self, original, signature, args, kwargs, result):
        bound = signature.bind(*args, **kwargs)
        self.given = set(bound.arguments) | set(kwargs)
        bound.apply_defaults()
        self.args = bound.arguments
        self.result = result
        self._original, self._args, self._kwargs = original, args, kwargs

    def again(self, **changes):
        """Run the original again with changed options, to compare results."""
        return self._original(*self._args, **{**self._kwargs, **changes})


# ---------------------------------------------------------------- call sites

def _is_library(frame):
    filename = frame.f_code.co_filename
    if filename.startswith("<frozen") or frame.f_globals.get("__name__", "").split(".")[0] in _LIBRARIES:
        return True
    path = os.path.normcase(filename)
    folders = path.replace("\\", "/").split("/")
    return "site-packages" in folders or "dist-packages" in folders or path.startswith(_LIBRARY_DIRS)


def _call_site(through):
    """(file, line) of the user code that made the call, or None.

    Calls a library makes internally are ignored, unless the library is named
    in `through` (a scikit-learn Pipeline fitting the user's model, say).
    """
    frame = sys._getframe(1)
    while frame and frame.f_globals.get("__name__", "").split(".")[0] == _PACKAGE:
        frame = frame.f_back
    while frame and _is_library(frame):
        name = frame.f_globals.get("__name__", "")
        if not through or name.split(".")[0] not in through or name.endswith("._search"):
            return None
        frame = frame.f_back
    return frame and (frame.f_code.co_filename, frame.f_lineno)


# ------------------------------------------------------------------ patching

def _install(owner, name, original, wrapper):
    _patches.append((owner, name, original, name in vars(owner)))
    setattr(owner, name, wrapper)


def _record_failure(rule, error):
    text = f"{rule}: {type(error).__name__}: {error}"
    if text not in _failures:
        _failures.append(text)


def _ready():
    return _state["on"] and not getattr(_local, "busy", False)


def patch(owner, name, rule, check, through=()):
    """Replace owner.name with a wrapper that runs `check` after each call."""
    original = getattr(owner, name)
    signature = inspect.signature(original)

    @functools.wraps(original)
    def wrapper(*args, **kwargs):
        result = original(*args, **kwargs)
        if _ready():
            _local.busy = True
            try:
                site = _call_site(through)
                if site and (rule, *site) not in _seen:
                    found = check(Call(original, signature, args, kwargs, result))
                    if found:
                        _seen.add((rule, *site))
                        _findings.append(Finding(rule, *found, *site))
            except Exception as error:
                _record_failure(rule, error)
            finally:
                _local.busy = False
        return result

    _install(owner, name, original, wrapper)


def patch_error(owner, name, explain, through=()):
    """Let `explain` add a note to exceptions. Calls that succeed cost almost nothing."""
    original = getattr(owner, name)

    @functools.wraps(original)
    def wrapper(*args, **kwargs):
        try:
            return original(*args, **kwargs)
        except Exception as error:
            if _ready() and not any(n.startswith("unsilent:") for n in getattr(error, "__notes__", ())):
                _local.busy = True
                try:
                    if _call_site(through):
                        text = explain(Call(original, inspect.signature(original), args, kwargs, None), error)
                        if text:
                            error.add_note(f"unsilent: {text}")
                except Exception as problem:
                    _record_failure(explain.__name__, problem)
                finally:
                    _local.busy = False
            raise

    _install(owner, name, original, wrapper)


def patch_guard(owner, name, guard):
    """Run `guard` before each call. It may raise MemoryError to stop the call."""
    original = getattr(owner, name)
    signature = inspect.signature(original)

    @functools.wraps(original)
    def wrapper(*args, **kwargs):
        problem = None
        if _ready():
            _local.busy = True
            try:
                if _call_site(()):
                    guard(Call(original, signature, args, kwargs, None))
            except MemoryError as stop:
                raise stop.with_traceback(None)  # hide the guard's own frames
            except Exception as error:
                problem = error
            finally:
                _local.busy = False
        result = original(*args, **kwargs)
        if problem:  # the call itself was fine, so the guard was at fault
            _record_failure(guard.__name__, problem)
        return result

    _install(owner, name, original, wrapper)


class _AfterImport:
    """Import hook: patches a library right after the user imports it."""

    def __init__(self, installers):
        self.installers = installers  # function: module name -> list of installers
        self.busy = set()

    def find_spec(self, fullname, path=None, target=None):
        if fullname in self.busy or not self.installers(fullname):
            return None
        self.busy.add(fullname)
        try:
            spec = importlib.util.find_spec(fullname)
        finally:
            self.busy.discard(fullname)
        if spec and isinstance(spec.loader, SourceFileLoader):
            load = spec.loader.exec_module

            def exec_module(module):
                load(module)
                if _state["on"]:
                    for install in self.installers(fullname):
                        install(module)

            spec.loader.exec_module = exec_module
        return spec


_hook = None


def start(errors=True, memory=True):
    """Switch unsilent on. Works before or after the libraries are imported.

    errors=False leaves exceptions alone; memory=False never stops a call.
    """
    global _hook
    if _state["on"]:
        return
    from . import errors as _errors, memory as _memory, rules as _rules

    # Order matters: the guard runs first, then the explained call, then the checks.
    parts = [_rules] + [_errors] * errors + [_memory] * memory

    def installers(name):
        found = [part.INSTALLERS[name] for part in parts if name in part.INSTALLERS]
        if errors and name.startswith("sklearn."):
            found.append(_errors.install_sklearn)
        return found

    _state["on"] = True
    for name, module in list(sys.modules.items()):
        for install in installers(name):
            install(module)
    _hook = _AfterImport(installers)
    sys.meta_path.insert(0, _hook)

    shell = _shell()
    if shell:
        shell.events.register("pre_run_cell", _before_cell)
        shell.events.register("post_run_cell", _print_new)
    if not _state["exit_hook"]:
        atexit.register(_print_new)
        _state["exit_hook"] = True


def stop():
    """Switch reporting off and put every original function back."""
    global _hook
    if not _state["on"]:
        return
    _state["on"] = False
    sys.meta_path.remove(_hook)
    while _patches:
        owner, name, original, own = _patches.pop()
        if own:
            setattr(owner, name, original)
        else:
            delattr(owner, name)
    shell = _shell()
    if shell:
        shell.events.unregister("pre_run_cell", _before_cell)
        shell.events.unregister("post_run_cell", _print_new)


# ----------------------------------------------------------------- reporting

def findings():
    return list(_findings)


def failures():
    """Checks that crashed. They never affect your code, but are not hidden."""
    return list(_failures)


def clear():
    _findings.clear()
    _failures.clear()
    _seen.clear()
    _state["printed"] = _state["printed_failures"] = 0


def report():
    """Everything found so far, as text."""
    return _format(_findings, _failures)


def _format(found, failed):
    if not found and not failed:
        return "unsilent: nothing to report"
    things = "1 thing" if len(found) == 1 else f"{len(found)} things"
    lines = [f"unsilent: {things} your libraries did without telling you"]
    for f in found:
        where = "notebook cell" if "ipykernel" in f.file or f.file.startswith("<ipython") else os.path.basename(f.file)
        lines += ["", f"  {where}:{f.line}  {f.rule}", f"    {f.message}", f"    Fix: {f.fix}"]
    if failed:
        checks = "1 check" if len(failed) == 1 else f"{len(failed)} checks"
        lines += ["", f"  {checks} failed and could not tell: {'; '.join(failed)}"]
    return "\n".join(lines)


def _print_new(*_):
    found = _findings[_state["printed"]:]
    failed = _failures[_state["printed_failures"]:]
    _state["printed"], _state["printed_failures"] = len(_findings), len(_failures)
    if found or failed:
        print(_format(found, failed), file=sys.stderr)


def _before_cell(*_):
    _seen.clear()  # a cell that runs again should report again


def _shell():
    ipython = sys.modules.get("IPython")
    return ipython.get_ipython() if ipython else None
