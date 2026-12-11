"""Validação dos tipos físicos de um arquivo Parquet antes de publicá-lo."""
import tempfile
from pathlib import Path

import duckdb
import pyarrow as pa

TYPES = {
    pa.int32(): "INTEGER", pa.string(): "VARCHAR", pa.date32(): "DATE",
    pa.float64(): "DOUBLE", pa.timestamp("us"): "TIMESTAMP",
}


def validate_parquet(data: bytes, schema: pa.Schema) -> None:
    expected = [(field.name, TYPES[field.type]) for field in schema]
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "contract.parquet"
        path.write_bytes(data)
        with duckdb.connect() as conn:
            rows = conn.execute("DESCRIBE SELECT * FROM read_parquet(?)", [str(path)]).fetchall()
    actual = [(row[0], row[1]) for row in rows]
    if actual != expected:
        raise ValueError(f"Contrato Parquet divergente. Esperado: {expected}; recebido: {actual}")
