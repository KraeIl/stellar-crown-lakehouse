import json
from datetime import date, datetime, timezone
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from tcg_lake.analytics import collection_index, concentration, rankings, read_prices, risk_return, sealed_vs_cards
from tcg_lake.collect import CDI, PTAX, collect
from tcg_lake.gold import PORTFOLIO_KEY, load_gold, rebuild_gold
from tcg_lake.history import import_archive
from tcg_lake.portfolio import calculate_portfolios, portfolio_schema
from tcg_lake.silver import rebuild_silver
from tcg_lake.storage import LocalLake, PARTITION

FIRST = date(2026, 10, 9)


def fixture_data(lake, *, end=13):
    for day in (9, 10, 11, 12, 13):
        if day > end:
            break
        now = datetime(2026, 10, day, 21, tzinfo=timezone.utc)

        def get(url, params):
            if url == CDI:
                payload = [] if day == 9 else [{"data": "09/10/2026", "valor": "0.05"}]
            elif url == PTAX:
                stamp = datetime.strptime(params["@dataCotacao"].strip("'"), "%m-%d-%Y")
                payload = {"value": [] if stamp.day not in (9, 13) else [
                    {"tipoBoletim": "Fechamento", "cotacaoCompra": 4.99, "cotacaoVenda": 5.0,
                     "dataHoraCotacao": f"{stamp:%Y-%m-%d} 13:00:00"}]}
            elif url.endswith("/prices"):
                payload = {"results": [
                    {"productId": 1, "subTypeName": "Normal", "marketPrice": None if day == 12 else day},
                    {"productId": 2, "subTypeName": "Normal", "marketPrice": 100 + day},
                    {"productId": 3, "subTypeName": "Holofoil", "marketPrice": 500 if day > 9 else 5},
                    {"productId": 4, "subTypeName": "Normal", "marketPrice": 14 - day},
                    {"productId": 99, "subTypeName": "Normal", "marketPrice": -1},
                ]}
            elif url.endswith("/products"):
                payload = {"results": [
                    {"productId": 1, "name": "Carta A", "extendedData": [{"name": "Rarity", "value": "Double Rare"}]},
                    {"productId": 2, "name": "Stellar Crown Booster Box", "extendedData": []},
                    {"productId": 3, "name": "Carta B", "extendedData": [{"name": "Number", "value": "1"}]},
                    {"productId": 4, "name": "Carta C", "extendedData": [{"name": "Rarity", "value": "Ultra Rare"}]},
                ]}
            else:
                payload = {"results": [{"groupId": 23537}]}
            return json.dumps(payload).encode()

        collect(lake, now, get)


def test_local_pipeline(tmp_path, monkeypatch):
    lake = LocalLake(tmp_path)
    fixture_data(lake, end=9)
    rebuild_silver(lake)
    rebuild_gold(lake, 0.15)

    def portfolio():
        with duckdb.connect() as conn:
            load_gold(lake, conn)
            return calculate_portfolios(conn, 23537, 0.15).to_pylist()

    holdings = {r["carteira"]: r["composicao"] for r in portfolio()}
    fixture_data(lake)
    rebuild_silver(lake)
    rebuild_gold(lake, 0.15)
    records = portfolio()
    assert {r["carteira"]: r["composicao"] for r in records} == holdings
    assert {r["carteira"] for r in records} == {"selado", "cesta_raras", "propria", "dolar", "cdi"}
    carried = next(r for r in records if r["carteira"] == "cesta_raras" and r["data"] == date(2026, 10, 12))
    assert carried["preco_carregado"]
    assert carried["valor_sem_taxa"] > carried["valor_brl"]
    assert pq.read_table(pa.BufferReader(lake.read(PORTFOLIO_KEY))).schema == portfolio_schema
    assert lake.keys(f"quarentena/tcgplayer/{PARTITION}")
    with duckdb.connect() as conn:
        load_gold(lake, conn)
        cal = conn.table("fato_cambio_diario").df()
        prices = read_prices(conn)
        dates = conn.execute("SELECT data_ptax FROM fato_cambio_diario ORDER BY data").fetchall()
        assert dates == [(FIRST,)] * 4 + [(date(2026, 10, 13),)]
        assert conn.execute("SELECT count(*) FROM fato_preco_diario WHERE market_price IS NULL").fetchone() == (1,)
        currency = "market_price_brl"
        assert not rankings(prices, currency).empty
        assert not sealed_vs_cards(prices, currency).empty
        assert not collection_index(prices, cal, currency).empty
        assert not concentration(prices, currency)[0].empty
        assert not risk_return(prices, currency).empty

    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("TCG_LAKE_DIR", str(tmp_path))
    dashboard = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run()
    assert not dashboard.exception
    assert len(dashboard.tabs) == 6
    dashboard.radio[0].set_value("USD").run()
    assert not dashboard.exception


def test_repeated_collect_is_offline(tmp_path):
    lake = LocalLake(tmp_path)
    fixture_data(lake, end=9)
    collect(lake, datetime(2026, 10, 9, 21, tzinfo=timezone.utc), lambda *_: pytest.fail("Coleta repetida"))
    with pytest.raises(ValueError, match="20:15"):
        collect(lake, datetime(2026, 10, 10, 10, tzinfo=timezone.utc), lambda *_: pytest.fail("Coleta antecipada"))


def test_archive_keeps_day_and_original(tmp_path):
    lake = LocalLake(tmp_path / "lake")
    root = tmp_path / "archive"
    source = root / "2026-10-08/3/23537/prices"
    source.parent.mkdir(parents=True)
    snapshot = b'{ "results": [{"productId": 1, "subTypeName": "Normal", "marketPrice": 8}]}\n'
    source.write_bytes(snapshot)
    import_archive(lake, root)
    source.write_bytes(b'{"results":[{"productId":2}]}')
    import_archive(lake, root)
    key = f"raw/tcgplayer/{PARTITION}/data=2026-10-08/prices.json"
    assert lake.read(key) == snapshot
    fixture_data(lake, end=9)
    rebuild_silver(lake)
    prices = f"silver/preco_diario/{PARTITION}/data=2026-10-08/preco.parquet"
    assert pq.read_table(pa.BufferReader(lake.read(prices))).column("data").to_pylist() == [date(2026, 10, 8)]


def test_macro_backfill_keeps_its_own_window(tmp_path):
    from tcg_lake.collect import collect_macro

    lake = LocalLake(tmp_path)
    queried = []

    def get(url, params):
        queried.append((url, params))
        return b'{"value":[]}' if url == PTAX else b"[]"

    end = date(2026, 10, 10)
    collect_macro(lake, get, FIRST, end)
    assert queried[0][1]["@dataCotacao"] == "'10-02-2026'"
    assert queried[-1][1]["dataFinal"] == "10/10/2026"
    assert lake.keys(f"raw/bcb_cdi/{PARTITION}") == [
        f"raw/bcb_cdi/{PARTITION}/data=2026-10-10/cdi_2026-10-09_2026-10-10.json"
    ]
    collect_macro(lake, lambda *_: pytest.fail("Janela já armazenada"), FIRST, end)
