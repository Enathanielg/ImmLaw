"""Utilities for tracking immigration law updates."""

from .cli import main
from . import web as _web

__all__ = ["__version__", "main"]

__version__ = "0.1.0"

create_app = getattr(_web, "create_app", None)  # type: ignore[assignment]
if create_app is not None:
    __all__.append("create_app")

if hasattr(_web, "serve"):
    serve = _web.serve  # type: ignore[attr-defined]
    __all__.append("serve")
