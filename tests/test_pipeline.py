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
                    {"tipoBoletim": "Fechamento PTAX" if stamp.day == 13 else "Fechamento",
                     "cotacaoCompra": 4.99, "cotacaoVenda": 5.0,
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


def test_contract_and_reprocessing(tmp_path):
    from tcg_lake.contracts import validate_parquet
    from tcg_lake.silver import SCHEMAS

    lake = LocalLake(tmp_path)
    fixture_data(lake)
    rebuild_silver(lake)
    rebuild_gold(lake, 0.15)
    original = {key: pq.read_table(pa.BufferReader(lake.read(key)))
                for prefix in ("silver", "gold", "gold_turma") for key in lake.keys(prefix)}
    for key, table in original.items():
        if key.startswith("silver/"):
            validate_parquet(lake.read(key), SCHEMAS[key.split("/")[1]])
    rebuild_silver(lake)
    rebuild_gold(lake, 0.15)
    for key, old in original.items():
        assert old.equals(pq.read_table(pa.BufferReader(lake.read(key))))
    with duckdb.connect() as conn:
        load_gold(lake, conn)
        assert conn.execute("""
            SELECT count(*) FROM fato_preco_diario
            WHERE chave_raw IS NULL OR data_ptax > data
        """).fetchone() == (0,)
        assert conn.execute("""
            SELECT count(*) FROM (
                SELECT data, group_id, product_id, acabamento_id
                FROM fato_preco_diario GROUP BY ALL HAVING count(*) > 1
            )
        """).fetchone() == (0,)


def test_no_write_outside_collection_or_raw_overwrite(tmp_path):
    lake = LocalLake(tmp_path)
    key = f"raw/tcgplayer/{PARTITION}/data=2026-10-09/prices.json"
    assert lake.put(key, b'first', immutable=True)
    assert not lake.put(key, b'second', immutable=True)
    assert lake.read(key) == b'first'
    with pytest.raises(ValueError, match="Raw"):
        lake.put(key, b'second')
    with pytest.raises(ValueError, match="fora"):
        lake.put("raw/tcgplayer/group_id=99999/a.json", b'x', immutable=True)


def test_initial_history_sets_portfolio_start_without_lookahead(tmp_path):
    lake = LocalLake(tmp_path / "lake")
    root = tmp_path / "archive"
    source = root / "2026-10-08/3/23537/prices"
    source.parent.mkdir(parents=True)
    source.write_bytes(b'{"results":[{"productId":1,"subTypeName":"Normal","marketPrice":1}]}')
    import_archive(lake, root)
    lake.put(f"raw/bcb_ptax/{PARTITION}/data=2026-10-08/cotacao.json",
             b'{"value":[{"tipoBoletim":"Fechamento PTAX","cotacaoCompra":4.99,'
             b'"cotacaoVenda":5.0,"dataHoraCotacao":"2026-10-08 13:00:00"}]}', immutable=True)
    fixture_data(lake)
    rebuild_silver(lake)
    rebuild_gold(lake, 0.15)
    with duckdb.connect() as conn:
        load_gold(lake, conn)
        initial = date(2026, 10, 8)
        assert conn.execute("SELECT min(data) FROM fato_preco_diario").fetchone() == (initial,)
        assert conn.execute("SELECT min(data), max(data), count(*) FROM carteiras_detalhe").fetchone() == (
            initial, date(2026, 10, 13), 30)
        own = conn.execute("""
            SELECT DISTINCT composicao FROM carteiras_detalhe WHERE carteira='propria'
        """).fetchall()
        assert len(own) == 1
        assert "Carta A" in own[0][0] and "Carta B" not in own[0][0]


def test_gap_remains_visible(tmp_path):
    lake = LocalLake(tmp_path)
    fixture_data(lake)
    prices = tmp_path / f"raw/tcgplayer/{PARTITION}/data=2026-10-11/prices.json"
    prices.unlink()
    rebuild_silver(lake)
    rebuild_gold(lake, 0.15)
    with duckdb.connect() as conn:
        load_gold(lake, conn)
        frame = read_prices(conn)
        calendar = conn.table("fato_cambio_diario").df()
        missing = "2026-10-11"
        assert sealed_vs_cards(frame, "market_price_brl").loc[missing].isna().all()
        import pandas as pd
        assert pd.isna(collection_index(frame, calendar, "market_price_brl").loc[missing, "SCR"])


def test_gold_reads_class_silver(tmp_path):
    lake = LocalLake(tmp_path)
    fixture_data(lake)
    rebuild_silver(lake)
    # Simula o Parquet de um colega já publicado, exclusivamente no diretório de teste.
    for table in ("colecao", "produto", "preco_diario"):
        for key in lake.keys(f"silver/{table}/{PARTITION}"):
            data = pq.read_table(pa.BufferReader(lake.read(key)))
            index = data.schema.get_field_index("group_id")
            data = data.set_column(index, "group_id", pa.array([23473] * len(data), type=pa.int32()))
            if table == "colecao":
                for name, value in (("sigla", "TWM"), ("nome", "SV06: Twilight Masquerade")):
                    idx = data.schema.get_field_index(name)
                    data = data.set_column(idx, name, pa.array([value] * len(data), type=pa.string()))
            peer = tmp_path / key.replace(PARTITION, "group_id=23473")
            peer.parent.mkdir(parents=True, exist_ok=True)
            pq.write_table(data, peer)
    rebuild_gold(lake, 0.15)
    with duckdb.connect() as conn:
        load_gold(lake, conn)
        frame = read_prices(conn)
        assert set(frame.group_id) == {23473, 23537}
        comparison = collection_index(frame, conn.table("fato_cambio_diario").df(), "market_price_brl")
        assert {"SCR", "TWM", "PTAX"} <= set(comparison.columns)
        assert set(risk_return(frame, "market_price_brl").colecao) == {"SCR", "TWM"}
    assert not lake.keys("gold/group_id=23473")


def test_real_ptax_closing_label(tmp_path):
    lake = LocalLake(tmp_path)
    fixture_data(lake, end=9)
    day = date(2026, 12, 11)
    path = f"raw/bcb_ptax/{PARTITION}/data={day}/cotacao.json"
    response = {"value": [
        {"cotacaoCompra": 5.7338, "cotacaoVenda": 5.7344,
         "dataHoraCotacao": "2026-12-11 13:09:20.040156", "tipoBoletim": "Intermediário"},
        {"cotacaoCompra": 5.7401, "cotacaoVenda": 5.7407,
         "dataHoraCotacao": "2026-12-11 13:09:20.232493", "tipoBoletim": "Fechamento PTAX"},
    ]}
    lake.put(path, json.dumps(response).encode(), immutable=True)
    rebuild_silver(lake)
    table = pq.read_table(pa.BufferReader(lake.read(f"silver/cambio_diario/{PARTITION}/cambio.parquet")))
    closing = next(row for row in table.to_pylist() if row["data"] == day)
    assert closing["boletim"] == "Fechamento"
    assert closing["cotacao_venda"] == 5.7407
    assert closing["chave_raw"] == path


def test_class_scoreboard_excludes_one_day_and_reports_ties():
    from tcg_lake.analytics import class_portfolio_summary, drawdown_leaders, portfolio_comparison

    with duckdb.connect() as conn:
        conn.execute("""
            CREATE TABLE dim_colecao AS SELECT * FROM (VALUES
                (23537, 'SCR'), (23651, 'SSP'), (23821, 'PRE')
            ) t(group_id, sigla);
            CREATE TABLE carteiras_turma AS SELECT * FROM (VALUES
                (23537, 'selado', DATE '2026-12-11', 850.0, -0.15),
                (23651, 'selado', DATE '2026-12-09', 1000.0, 0.0),
                (23651, 'selado', DATE '2026-12-10', 900.0, -0.10),
                (23651, 'selado', DATE '2026-12-11', 1100.0, 0.10),
                (23651, 'cdi', DATE '2026-12-09', 1000.0, 0.0),
                (23651, 'cdi', DATE '2026-12-11', 1001.0, 0.001),
                (23821, 'cdi', DATE '2026-12-09', 1000.0, 0.0),
                (23821, 'cdi', DATE '2026-12-10', 1001.0, 0.001),
                (23821, 'selado', DATE '2026-12-10', 1000.0, 0.0),
                (23821, 'selado', DATE '2026-12-11', 1002.0, 0.002)
            ) t(group_id, carteira, data, valor_brl, retorno_acumulado);
        """)
        summary = class_portfolio_summary(conn)
    scr = summary[summary.colecao == "SCR"].iloc[0]
    assert scr.dias_observados == 1
    assert scr.retorno == pytest.approx(-0.15)
    assert scr.drawdown != scr.drawdown  # NaN: não há queda entre observações
    assert summary[(summary.colecao == "SSP") & (summary.carteira == "selado")].drawdown.iloc[0] == pytest.approx(-0.10)
    leaders = drawdown_leaders(summary)
    assert set(leaders.colecao) == {"SSP", "PRE"}
    assert len(leaders) == 3
    assert portfolio_comparison(summary, "selado", "cdi") == (1, 1)
    assert drawdown_leaders(summary[summary.colecao == "SCR"]).empty

def test_own_portfolio_diversifies_with_integer_units_and_budget():
    from decimal import Decimal
    from tcg_lake.portfolio import own_positions

    def row(pid, price, name):
        return (FIRST, pid, 1, price, name)

    cards = [row(1, 100, "Fora do orçamento"), row(2, 20, "A"),
             row(3, 19, "B"), row(4, 11, "C"), row(5, 10, "D"),
             row(6, 5, "E"), row(7, 2, "F")]
    sealed = [row(8, 333, "Booster Box"), row(9, 30, "Bundle"),
              row(10, 10, "Booster")]
    fx = Decimal("5")
    holdings, cash = own_positions(cards, sealed, fx)
    assert [(h.product_id, h.quantity) for h in holdings] == [
        (9, 2), (2, 1), (3, 1), (4, 1), (5, 2), (6, 4)]
    assert cash == 250
    assert own_positions(cards[:1], sealed[:1], fx) == ([], 1000.0)
