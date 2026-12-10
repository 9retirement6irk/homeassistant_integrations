"""Lets the tests import the integration's parser and client without Home Assistant installed."""

from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "custom_components" / "parfumo"

try:
    import homeassistant  # noqa: F401

    HAS_HA = True
    sys.path.insert(0, str(ROOT))
except ImportError:
    HAS_HA = False
    # A bare package, so `from .const import …` works but __init__.py (which needs HA) is not run.
    ZR = ROOT / "custom_components" / "zero_remote"
    for name, path in (
        ("custom_components", ROOT / "custom_components"),
        ("custom_components.parfumo", PKG),
        ("custom_components.zero_remote", ZR),
    ):
        mod = types.ModuleType(name)
        mod.__path__ = [str(path)]
        sys.modules[name] = mod
    for pkg, path, subs in (
        ("parfumo", PKG, ("const", "parser", "client")),
        ("zero_remote", ZR, ("const", "protocol", "actions")),
    ):
        for sub in subs:
            spec = importlib.util.spec_from_file_location(f"custom_components.{pkg}.{sub}", path / f"{sub}.py")
            mod = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = mod
            spec.loader.exec_module(mod)
