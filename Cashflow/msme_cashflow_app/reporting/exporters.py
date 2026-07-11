from __future__ import annotations

from io import BytesIO

import pandas as pd


def projection_to_csv_bytes(projection: pd.DataFrame) -> bytes:
    export_frame = projection.copy()
    return export_frame.to_csv(index=False).encode("utf-8")


def projection_to_excel_bytes(projection: pd.DataFrame) -> bytes:
    buffer = BytesIO()
    export_frame = projection.copy()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        export_frame.to_excel(writer, sheet_name="Projection", index=False)
    buffer.seek(0)
    return buffer.read()
