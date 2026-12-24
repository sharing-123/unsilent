"""Reports what your data libraries did without telling you."""
from .core import Finding, clear, failures, findings, report, start, stop
from .memory import MemoryGuardError, allow_large

__version__ = "0.2.0"
__all__ = ["Finding", "MemoryGuardError", "allow_large", "clear", "failures", "findings", "report", "start", "stop"]
