# anibase/web/api/_compat.py
"""Compatibility shim allowing modular API handlers to resolve patched attributes
against `anibase.web.routes_api` seamlessly."""

import importlib
import sys


def routes_api():
    """Return the facade `anibase.web.routes_api` module."""
    mod = sys.modules.get("anibase.web.routes_api")
    if mod is None:
        mod = importlib.import_module("anibase.web.routes_api")
    return mod
