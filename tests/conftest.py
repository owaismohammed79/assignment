from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.config import db_path
from backend.ingest.pipeline import import_all


@pytest.fixture(scope="session", autouse=True)
def imported_db():
    if not db_path().exists():
        import_all()
    return db_path()
