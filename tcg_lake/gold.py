from __future__ import annotations

import gzip
import os
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
import requests

from .silver import SCHEMAS
from .storage import GROUP_ID, PARTITION, Lake, S3Lake, write_parquet

GOLD_PREFIX = f"gold/{PARTITION}"
TABLES = ("dim_colecao", "dim_produto", "dim_data", "dim_acabamento", "fato_cambio_diario",
          "fato_preco_diario")
ORDER_BY = {
    "dim_colecao": "group_id",
    "dim_produto": "group_id, product_id",
    "dim_data": "data",
    "dim_acabamento": "acabamento_id",
    "fato_cambio_diario": "data",
    "fato_preco_diario": "data, group_id, product_id, acabamento_id",
}
PORTFOLIO_KEY = f"gold_turma/carteira/{PARTITION}/carteira.parquet"
STAR_SQL = """
CREATE TABLE dim_colecao AS
SELECT * REPLACE (
    coalesce(serie, CASE WHEN starts_with(upper(nome), 'ME') THEN 'Mega Evolution'
                         WHEN starts_with(upper(nome), 'SV') THEN 'Scarlet & Violet' END) AS serie
) FROM colecao
QUALIFY row_number() OVER (PARTITION BY group_id ORDER BY nome, sigla) = 1;

CREATE TABLE dim_produto AS SELECT * FROM produto
QUALIFY row_number() OVER (PARTITION BY group_id, product_id ORDER BY nome, numero) = 1;

CREATE TABLE dim_data AS
SELECT CAST(d AS DATE) AS data, isodow(d) AS dia_semana, week(d) AS semana,
       month(d) AS mes, year(d) AS ano
FROM generate_series((SELECT min(data) FROM preco_diario),
                     (SELECT max(data) FROM preco_diario), INTERVAL 1 DAY) t(d);

CREATE TABLE dim_acabamento AS
SELECT row_number() OVER (ORDER BY acabamento)::INTEGER AS acabamento_id, acabamento
FROM (SELECT DISTINCT acabamento FROM preco_diario);

CREATE TABLE fato_cambio_diario AS
WITH ptax AS (
    SELECT * FROM cambio_diario
    QUALIFY row_number() OVER (PARTITION BY data ORDER BY data_hora_cotacao DESC, chave_raw) = 1
), cdi AS (
    SELECT * FROM cdi_diario
    QUALIFY row_number() OVER (PARTITION BY data ORDER BY chave_raw DESC) = 1
)
SELECT d.data, ptax.data AS data_ptax, ptax.cotacao_compra, ptax.cotacao_venda,
       coalesce(cdi.taxa_dia, 0)::DOUBLE AS taxa_cdi_pct, cdi.data IS NOT NULL AS cdi_publicado
FROM dim_data d
ASOF LEFT JOIN ptax ON d.data >= ptax.data
LEFT JOIN cdi ON d.data = cdi.data;

CREATE TABLE fato_preco_diario AS
SELECT p.data, p.group_id, p.product_id, a.acabamento_id, p.market_price, p.low_price,
       p.mid_price, p.high_price, c.data_ptax, c.cotacao_venda AS ptax_venda,
       p.market_price * c.cotacao_venda AS market_price_brl, p.chave_raw, p.fonte
FROM preco_diario p
JOIN dim_acabamento a USING (acabamento)
LEFT JOIN fato_cambio_diario c USING (data)
QUALIFY row_number() OVER (
   PARTITION BY p.data, p.group_id, p.product_id, a.acabamento_id ORDER BY p.chave_raw
) = 1;
"""


def _load_httpfs(conn) -> None:
    # DuckDB valida a assinatura da extensão oficial ao carregar.
    conn.execute("SET autoinstall_known_extensions=false")
    try:
        conn.execute("LOAD httpfs")
    except duckdb.Error:
        version = conn.execute("SELECT version()").fetchone()[0]
        platform = conn.execute("PRAGMA platform").fetchone()[0]
        url = f"https://extensions.duckdb.org/{version}/{platform}/httpfs.duckdb_extension.gz"
        response = requests.get(url, timeout=(10, 60))
        response.raise_for_status()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "httpfs.duckdb_extension"
            path.write_bytes(gzip.decompress(response.content))
            quoted = path.as_posix().replace("'", "''")
            conn.execute(f"INSTALL '{quoted}'")
        conn.execute("LOAD httpfs")


def _configure_remote(conn, lake: S3Lake) -> None:
    url = urlsplit(os.environ["S3_ENDPOINT"])
    _load_httpfs(conn)
    conn.execute("SET allow_persistent_secrets = false")
    settings = {
        "KEY_ID": os.environ["S3_ACCESS_KEY"], "SECRET": os.environ["S3_SECRET_KEY"],
        "REGION": os.getenv("S3_REGION", "us-east-1"), "ENDPOINT": url.netloc,
        "URL_STYLE": "path", "USE_SSL": url.scheme == "https", "SCOPE": f"s3://{lake.bucket}/",
    }
    if token := os.getenv("S3_SESSION_TOKEN"):
        settings["SESSION_TOKEN"] = token
    options = ", ".join(f"{key} ?" for key in settings)
    conn.execute(f"CREATE TEMPORARY SECRET tcg_storage (TYPE s3, {options})", list(settings.values()))


def _remote_silver(conn, lake, name, keys, schema, optional):
    paths = [f"s3://{lake.bucket}/{key}" for key in keys]
    columns = set(conn.execute(
        "SELECT * FROM read_parquet(?, union_by_name=true, hive_partitioning=false) LIMIT 0", [paths]
    ).to_arrow_table().column_names)
    expressions = []
    for field in schema:
        typ = conn.from_arrow(pa.table({field.name: pa.array([], type=field.type)})).types[0]
        if field.name not in columns and field.name not in optional:
            raise ValueError(f"Coluna obrigatória ausente na Silver remota: {name}.{field.name}")
        value = field.name if field.name in columns else "NULL"
        expressions.append(f"CAST({value} AS {typ}) AS {field.name}")
    conn.execute(f"CREATE TABLE {name} AS SELECT {', '.join(expressions)} "
                 "FROM read_parquet(?, union_by_name=true, hive_partitioning=false)", [paths])


def build_star(lake: Lake, conn: duckdb.DuckDBPyConnection) -> None:
    if isinstance(lake, S3Lake):
        _configure_remote(conn, lake)
    for name, schema in SCHEMAS.items():
        keys = [key for key in lake.keys(f"silver/{name}") if key.endswith(".parquet")]
        optional = {"serie", "categoria_selado"}
        if isinstance(lake, S3Lake) and keys:
            _remote_silver(conn, lake, name, keys, schema, optional)
            continue
        batches = []
        for key in keys:
            file = pq.read_table(pa.BufferReader(lake.read(key)))
            arrays = []
            for field in schema:
                if field.name in file.column_names:
                    arrays.append(file[field.name].cast(field.type))
                elif field.name in optional:
                    arrays.append(pa.nulls(file.num_rows, type=field.type))
                else:
                    raise ValueError(f"Coluna obrigatória ausente: {key} → {field.name}")
            batches.append(pa.Table.from_arrays(arrays, schema=schema))
        arrow = pa.concat_tables(batches) if batches else schema.empty_table()
        conn.register("silver_input", arrow)
        conn.execute(f"CREATE TABLE {name} AS SELECT * FROM silver_input")
        conn.unregister("silver_input")
    if not conn.execute("SELECT count(*) FROM preco_diario WHERE group_id = ?", [GROUP_ID]).fetchone()[0]:
        raise ValueError("A coleção Stellar Crown não tem preços válidos na Silver.")
    conn.execute(STAR_SQL)


def rebuild_gold(lake: Lake, fee: float) -> None:
    from .portfolio import calculate_portfolios, portfolio_schema

    with duckdb.connect() as conn:
        build_star(lake, conn)
        result = calculate_portfolios(conn, GROUP_ID, fee)
        for name in TABLES:
            table = conn.execute(f"SELECT * FROM {name} ORDER BY {ORDER_BY[name]}").to_arrow_table()
            write_parquet(lake, f"{GOLD_PREFIX}/{name}.parquet", table)
        write_parquet(lake, PORTFOLIO_KEY, result.select(portfolio_schema.names).cast(portfolio_schema),
                      contract=portfolio_schema)
        write_parquet(lake, f"{GOLD_PREFIX}/carteiras_detalhe.parquet", result)


def load_gold(lake: Lake, conn: duckdb.DuckDBPyConnection) -> None:
    for name in (*TABLES, "carteiras_detalhe"):
        data = pq.read_table(pa.BufferReader(lake.read(f"{GOLD_PREFIX}/{name}.parquet")))
        conn.register("gold_input", data)
        conn.execute(f"CREATE TABLE {name} AS SELECT * FROM gold_input")
        conn.unregister("gold_input")


def load_class_portfolios(lake: Lake, conn: duckdb.DuckDBPyConnection) -> None:
    from .portfolio import portfolio_schema

    keys = [key for key in lake.keys("gold_turma/carteira") if key.endswith(".parquet")]
    tables = [pq.read_table(pa.BufferReader(lake.read(key))).select(portfolio_schema.names).cast(portfolio_schema)
              for key in keys]
    data = pa.concat_tables(tables) if tables else portfolio_schema.empty_table()
    conn.register("class_portfolio_input", data)
    conn.execute("CREATE TABLE carteiras_turma AS SELECT * FROM class_portfolio_input")
    conn.unregister("class_portfolio_input")
