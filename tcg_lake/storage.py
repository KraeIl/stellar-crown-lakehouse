from __future__ import annotations

import logging
import os
import tempfile
from pathlib import Path
from typing import Protocol

import pyarrow as pa
import pyarrow.parquet as pq
from dotenv import load_dotenv

GROUP_ID = 23537
PARTITION = f"group_id={GROUP_ID}"
LOG = logging.getLogger(__name__)


def assert_write_scope(key: str) -> None:
    parts = key.split("/")
    if any(part in {"", ".", ".."} for part in parts) or PARTITION not in parts or any(
        part.startswith("group_id=") and part != PARTITION for part in parts
    ):
        raise ValueError(f"Gravação fora da coleção {GROUP_ID}: {key}")


class Lake(Protocol):
    def keys(self, prefix: str) -> list[str]: ...
    def read(self, key: str) -> bytes: ...
    def put(self, key: str, data: bytes, *, immutable: bool = False) -> bool: ...


class LocalLake:
    def __init__(self, root: Path):
        self.root = root

    def keys(self, prefix: str) -> list[str]:
        directory = self.root / prefix
        return sorted(p.relative_to(self.root).as_posix() for p in directory.rglob("*")
                      if p.is_file() and not p.name.startswith("."))

    def read(self, key: str) -> bytes:
        return (self.root / key).read_bytes()

    def put(self, key: str, data: bytes, *, immutable: bool = False) -> bool:
        assert_write_scope(key)
        if key.startswith("raw/") and not immutable:
            raise ValueError("Raw exige escrita condicional imutável.")
        target = self.root / key
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".", delete=False) as tmp:
            tmp.write(data)
        staged = Path(tmp.name)
        try:
            if immutable:
                os.link(staged, target)
            else:
                staged.replace(target)
        except FileExistsError:
            return False
        finally:
            staged.unlink(missing_ok=True)
        return True


class S3Lake:
    def __init__(self):
        import boto3
        from botocore.config import Config

        self.bucket = os.environ.get("S3_BUCKET", "tcg")
        self.client = boto3.client(
            "s3", endpoint_url=os.environ["S3_ENDPOINT"],
            region_name=os.environ.get("S3_REGION", "us-east-1"),
            aws_access_key_id=os.environ["S3_ACCESS_KEY"],
            aws_secret_access_key=os.environ["S3_SECRET_KEY"],
            aws_session_token=os.environ.get("S3_SESSION_TOKEN") or None,
            config=Config(
                signature_version="s3v4", s3={"addressing_style": "path"},
                connect_timeout=10, read_timeout=45, retries={"total_max_attempts": 4, "mode": "standard"},
                request_checksum_calculation="when_required",
                response_checksum_validation="when_required",
            ),
        )

    def keys(self, prefix: str) -> list[str]:
        pages = self.client.get_paginator("list_objects_v2").paginate(
            Bucket=self.bucket, Prefix=prefix.rstrip("/") + "/"
        )
        return sorted(row["Key"] for page in pages for row in page.get("Contents", [])
                      if not row["Key"].endswith("/"))

    def read(self, key: str) -> bytes:
        stream = self.client.get_object(Bucket=self.bucket, Key=key)["Body"]
        try:
            return stream.read()
        finally:
            stream.close()

    def put(self, key: str, data: bytes, *, immutable: bool = False) -> bool:
        from botocore.exceptions import ClientError

        assert_write_scope(key)
        if key.startswith("raw/") and not immutable:
            raise ValueError("Raw exige escrita condicional imutável.")
        condition = {"IfNoneMatch": "*"} if immutable else {}
        content_type = "application/json" if key.endswith(".json") else "application/octet-stream"
        try:
            self.client.put_object(Bucket=self.bucket, Key=key, Body=data,
                                   ContentType=content_type, **condition)
        except ClientError as error:
            if immutable and error.response["ResponseMetadata"]["HTTPStatusCode"] == 412:
                return False
            raise
        return True


def lake_for(target: str, directory: Path | None = None) -> Lake:
    load_dotenv()
    if target == "s3":
        return S3Lake()
    return LocalLake(directory or Path(os.environ.get("TCG_LAKE_DIR", "lake")))


def write_parquet(lake: Lake, key: str, table: pa.Table, *, contract=None) -> None:
    buffer = pa.BufferOutputStream()
    pq.write_table(table, buffer, compression="zstd")
    data = buffer.getvalue().to_pybytes()
    if contract is not None:
        from .contracts import validate_parquet
        validate_parquet(data, contract)
    lake.put(key, data)
