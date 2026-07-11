from __future__ import annotations

from io import BytesIO, StringIO
from pathlib import Path
from typing import BinaryIO

import pandas as pd

from msme_cashflow_app.validation.import_validation import (
    ValidationResult,
    validate_bank_statement,
    validate_purchase_register,
    validate_sales_register,
)


SUPPORTED_FILE_TYPES = {".csv", ".xlsx", ".xls"}


def load_tabular_file(file_source: str | Path | BinaryIO) -> pd.DataFrame:
    if hasattr(file_source, "name") and hasattr(file_source, "read"):
        suffix = Path(str(file_source.name)).suffix.lower()
        if suffix not in SUPPORTED_FILE_TYPES:
            raise ValueError(f"Unsupported file type: {suffix}")
        content = file_source.read()
        if hasattr(file_source, "seek"):
            file_source.seek(0)
        if suffix == ".csv":
            return pd.read_csv(StringIO(content.decode("utf-8")))
        return pd.read_excel(BytesIO(content))

    path = Path(file_source)
    if path.suffix.lower() not in SUPPORTED_FILE_TYPES:
        raise ValueError(f"Unsupported file type: {path.suffix}")

    if path.suffix.lower() == ".csv":
        return pd.read_csv(path)
    return pd.read_excel(path)


def load_and_validate_sales_register(file_path: str | Path) -> tuple[pd.DataFrame, ValidationResult]:
    frame = load_tabular_file(file_path)
    return validate_sales_register(frame)


def load_and_validate_purchase_register(file_path: str | Path) -> tuple[pd.DataFrame, ValidationResult]:
    frame = load_tabular_file(file_path)
    return validate_purchase_register(frame)


def load_and_validate_bank_statement(file_path: str | Path) -> tuple[pd.DataFrame, ValidationResult]:
    frame = load_tabular_file(file_path)
    return validate_bank_statement(frame)
