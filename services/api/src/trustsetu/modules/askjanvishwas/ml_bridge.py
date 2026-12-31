"""
Bridge to authoritative ml.retrieval package so corpus chunking, NLP query parsing,
hybrid BM25/cosine retrieval, and grounding validators live in a single source of truth.
"""
from __future__ import annotations

import importlib
import sys
from pathlib import Path
from typing import Any


def _ensure_ml_on_path() -> None:
    ml_src = Path(__file__).resolve().parents[6] / "ml" / "src"
    if ml_src.exists():
        ml_src_str = str(ml_src)
        if ml_src_str not in sys.path:
            sys.path.insert(0, ml_src_str)


def get_retrieval_ml_module() -> Any:
    _ensure_ml_on_path()
    return importlib.import_module("ml.retrieval")


def get_explanation_providers_module() -> Any:
    _ensure_ml_on_path()
    return importlib.import_module("ml.explanation.providers")
