import os
import time

import pytest
import requests

from tcg_lake.gold import PORTFOLIO_KEY, rebuild_gold
from tcg_lake.silver import rebuild_silver
from tcg_lake.storage import PARTITION, S3Lake
from tests.test_pipeline import fixture_data

pytestmark = pytest.mark.integration


@pytest.fixture
def minio(monkeypatch):
    import docker
    from testcontainers.core.container import DockerContainer

    try:
        client = docker.from_env()
        client.ping()
    except docker.errors.DockerException as error:
        if os.getenv("TCG_REQUIRE_DOCKER") == "1":
            pytest.fail(f"Docker obrigatório no CI: {type(error).__name__}")
        pytest.skip("Docker indisponível para o MinIO descartável")
    access = "fixture-user"
    secret = "fixture-secret-password"
    # Build público mantido pelo Coollabsio, fixado pelo digest da release MinIO.
    image = "ghcr.io/coollabsio/minio@sha256:a4938f37f1be1841b8e7b627ad0207b265345fd0d063e42d7410c78af0e63e68"
    with (DockerContainer(image)
          .with_env("MINIO_ROOT_USER", access)
          .with_env("MINIO_ROOT_PASSWORD", secret)
          .with_exposed_ports(9000)
          .with_command("server /data")) as container:
        host = container.get_container_host_ip()
        port = container.get_exposed_port(9000)
        endpoint = f"http://{host}:{port}"
        for _ in range(60):
            try:
                if requests.get(f"{endpoint}/minio/health/live", timeout=2).status_code == 200:
                    break
            except requests.RequestException:
                pass
            time.sleep(1)
        else:
            pytest.fail("MinIO descartável não ficou pronto")
        monkeypatch.setenv("S3_ENDPOINT", endpoint)
        monkeypatch.setenv("S3_ACCESS_KEY", access)
        monkeypatch.setenv("S3_SECRET_KEY", secret)
        monkeypatch.setenv("S3_SESSION_TOKEN", "")
        monkeypatch.setenv("S3_BUCKET", "tcg")
        monkeypatch.setenv("S3_REGION", "us-east-1")
        lake = S3Lake()
        lake.client.create_bucket(Bucket=lake.bucket)
        yield lake


def test_minio_conditional_write_and_rebuild(minio):
    lake = minio
    key = f"raw/tcgplayer/{PARTITION}/data=2026-10-09/probe.json"
    assert lake.put(key, b'{"value":1}', immutable=True)
    assert not lake.put(key, b'{"value":2}', immutable=True)
    assert lake.read(key) == b'{"value":1}'
    with pytest.raises(ValueError, match="Raw"):
        lake.put(key, b"overwrite")
    with pytest.raises(ValueError, match="fora"):
        lake.put("raw/tcgplayer/group_id=99999/probe.json", b"x", immutable=True)
    fixture_data(lake)
    rebuild_silver(lake)
    rebuild_gold(lake, 0.15)
    first = lake.read(PORTFOLIO_KEY)
    rebuild_silver(lake)
    rebuild_gold(lake, 0.15)
    import pyarrow as pa
    import pyarrow.parquet as pq
    assert pq.read_table(pa.BufferReader(first)).equals(
        pq.read_table(pa.BufferReader(lake.read(PORTFOLIO_KEY)))
    )
