import json
from datetime import date
from pathlib import Path

import pytest
import vcr

from tcg_lake.collect import TCG, SourceClient, partition, save
from tcg_lake.silver import price
from tcg_lake.storage import LocalLake

pytestmark = pytest.mark.integration


def test_tcgcsv_vcr_preserves_original(tmp_path):
    cassette = Path(__file__).parent / "cassettes" / "tcgcsv-prices.yaml"
    lake = LocalLake(tmp_path)
    folder = partition("tcgplayer", date(2026, 12, 11))
    with vcr.use_cassette(str(cassette), record_mode="none") as recorded:
        with SourceClient() as client:
            save(lake, client.get, folder, "prices", f"{TCG}/23537/prices", "results")
            save(lake, client.get, folder, "prices", f"{TCG}/23537/prices", "results")
        assert recorded.play_count == 1
        raw = lake.read(f"{folder}/prices.json")
        assert raw == recorded.responses[0]["body"]["string"]
        rows = json.loads(raw)["results"]
        assert len(rows) == 336
        assert all(price(row, date(2026, 12, 11), f"{folder}/prices.json") for row in rows)
