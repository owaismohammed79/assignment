#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.ingest.pipeline import import_all
from backend.ingest.schema import SchemaError


def main() -> int:
    try:
        summary = import_all()
    except SchemaError as exc:
        print(f"Import failed: {exc}", file=sys.stderr)
        return 1
    print("Import complete")
    for key, value in summary.items():
        if key == "validation":
            print("Validation checks:")
            for line in value:
                print(f"  - {line}")
        else:
            print(f"  {key}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
