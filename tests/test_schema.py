from pathlib import Path

import pandas as pd
import pytest

from backend.ingest.schema import SchemaError, validate_school_csv


def test_schema_validation_fails_on_renamed_column(tmp_path: Path):
    source = Path("02_Primary_PBL_Data/csv_exports/PBL_School_Response_Data_July_2025.csv")
    frame = pd.read_csv(source)
    frame = frame.rename(columns={"Block Details": "Block"})
    bad = tmp_path / "bad.csv"
    frame.to_csv(bad, index=False)
    with pytest.raises(SchemaError, match="schema mismatch"):
        validate_school_csv(bad)
