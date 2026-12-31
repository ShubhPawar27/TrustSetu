"""
Bridge to authoritative ml.explanation module so deterministic rules, citation validators,
and prompt guards live in a single source of truth.
"""
from __future__ import annotations

import importlib
import sys
from pathlib import Path
from typing import Any


def _ensure_ml_on_path() -> None:
    # services/api/src/trustsetu/modules/explainmyalert/ml_bridge.py -> repo root -> ml/src
    ml_src = Path(__file__).resolve().parents[6] / "ml" / "src"
    if ml_src.exists():
        ml_src_str = str(ml_src)
        if ml_src_str not in sys.path:
            sys.path.insert(0, ml_src_str)


def get_explanation_ml_module() -> Any:
    _ensure_ml_on_path()
    return importlib.import_module("ml.explanation")
