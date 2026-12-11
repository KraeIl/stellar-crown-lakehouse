from __future__ import annotations

import json
import logging
import os
from datetime import date, datetime
from typing import Annotated, Literal

import pyarrow as pa
from pydantic import BaseModel, Field, ValidationError

from .storage import GROUP_ID, PARTITION, Lake, write_parquet

LOG = logging.getLogger(__name__)
Money = Annotated[float, Field(ge=0, allow_inf_nan=False)]
Rate = Annotated[float, Field(allow_inf_nan=False, gt=-100)]
Positive = Annotated[float, Field(gt=0, allow_inf_nan=False)]


class Collection(BaseModel):
    group_id: int
    nome: str
    sigla: str
    data_lancamento: date
    responsavel: str
    serie: str = "Scarlet & Violet"


class Product(BaseModel):
    product_id: int = Field(gt=0)
    group_id: int
    nome: str = Field(min_length=1)
    tipo_produto: Literal["carta", "selado"]
    raridade: str | None
    numero: str | None
    image_url: str | None
    url: str | None
    categoria_selado: str | None


class Price(BaseModel):
    data: date
    product_id: int = Field(gt=0)
    group_id: int
    acabamento: str = Field(min_length=1)
    market_price: Money | None
    low_price: Money | None
    mid_price: Money | None
    high_price: Money | None
    moeda: Literal["USD"] = "USD"
    fonte: str = "TCGplayer/TCGCSV"
    chave_raw: str


class Exchange(BaseModel):
    data: date
    cotacao_compra: Positive
    cotacao_venda: Positive
    data_hora_cotacao: datetime
    boletim: Literal["Fechamento"] = "Fechamento"
    chave_raw: str


class Interest(BaseModel):
    data: date
    taxa_dia: Rate
    chave_raw: str


D, I, S, F, TS = pa.date32(), pa.int32(), pa.string(), pa.float64(), pa.timestamp("us")
SCHEMAS = {
    "colecao": pa.schema([
        ("group_id", I), ("nome", S), ("sigla", S), ("data_lancamento", D),
        ("responsavel", S), ("serie", S),
    ]),
    "produto": pa.schema([
        ("product_id", I), ("group_id", I), ("nome", S), ("tipo_produto", S), ("raridade", S),
        ("numero", S), ("image_url", S), ("url", S), ("categoria_selado", S),
    ]),
    "preco_diario": pa.schema([
        ("data", D), ("product_id", I), ("group_id", I), ("acabamento", S),
        ("market_price", F), ("low_price", F), ("mid_price", F), ("high_price", F),
        ("moeda", S), ("fonte", S), ("chave_raw", S),
    ]),
    "cambio_diario": pa.schema([
        ("data", D), ("cotacao_compra", F), ("cotacao_venda", F), ("data_hora_cotacao", TS),
        ("boletim", S), ("chave_raw", S),
    ]),
    "cdi_diario": pa.schema([("data", D), ("taxa_dia", F), ("chave_raw", S)]),
}

SEALED = {
    "booster box": "Booster Box", "booster display": "Booster Box",
    "elite trainer box": "Elite Trainer Box", "booster bundle": "Booster Bundle",
    "blister": "Blister", "booster pack": "Booster Pack", "case": "Case", "build & battle": "Build & Battle",
    "sleeved booster": "Booster Pack", "collection": "Collection", "premium checklane": "Blister",
}


def product(row: dict) -> Product:
    details = {field["name"].casefold(): str(field["value"]).strip() for field in row.get("extendedData", [])
               if field.get("value") is not None}
    name = row["name"].strip()
    rarity = details.get("rarity") or None
    number = details.get("number") or None
    kind = "carta" if rarity or number or details.get("card type") or details.get("cardtype") else "selado"
    category = next((label for text, label in SEALED.items() if text in name.casefold()), "Outro")
    if kind == "selado" and "case" in name.casefold():
        category = "Case"
    return Product(product_id=row["productId"], group_id=GROUP_ID, nome=name, tipo_produto=kind,
                   raridade=rarity, numero=number, image_url=row.get("imageUrl"), url=row.get("url"),
                   categoria_selado=category if kind == "selado" else None)


def price(row: dict, day: date, key: str, *, historical=False) -> Price:
    return Price(data=day, product_id=row["productId"], group_id=GROUP_ID,
                 acabamento=row["subTypeName"].strip(), market_price=row.get("marketPrice"),
                 low_price=row.get("lowPrice"), mid_price=row.get("midPrice"),
                 high_price=row.get("highPrice"), chave_raw=key,
                 fonte="TCGplayer/TCGCSV (histórico)" if historical else "TCGplayer/TCGCSV")


def day_from_key(key: str) -> date:
    return date.fromisoformat(key.split("/")[-2].removeprefix("data="))


def rebuild_silver(lake: Lake) -> None:
    rejects: dict[str, list[dict]] = {}

    def parse(key, rows, transform):
        rejects[key] = []
        for index, row in enumerate(rows):
            try:
                yield transform(row).model_dump()
            except (ValidationError, TypeError, ValueError, AttributeError, KeyError) as error:
                rejects[key].append({"linha": index, "motivo": str(error), "registro": row})

    def table(name, filename, rows, *, day=None):
        partition = f"/data={day}" if day else ""
        path = f"silver/{name}/{PARTITION}{partition}/{filename}.parquet"
        write_parquet(lake, path, pa.Table.from_pylist(rows, schema=SCHEMAS[name]),
                      contract=SCHEMAS[name])

    products, prices, exchange, interest = {}, {}, {}, {}
    raw_prices = False
    raw_keys = set(lake.keys(f"raw/tcgplayer/{PARTITION}"))
    for key in sorted(raw_keys):
        if key.endswith("/products.json"):
            rows = json.loads(lake.read(key))["results"]
            products.update((row["product_id"], row) for row in parse(key, rows, product))
        elif key.endswith("/prices.json"):
            day = day_from_key(key)
            rows = json.loads(lake.read(key))["results"]
            raw_prices = True
            historical = key.removesuffix("prices.json") + "origem_historico.json" in raw_keys
            prices[day] = {(row["product_id"], row["acabamento"]): row
                           for row in parse(key, rows, lambda item: price(item, day, key, historical=historical))}
    if not raw_prices or not products:
        raise ValueError("A reconstrução exige produtos e preços na camada raw da coleção.")

    for day, rows in prices.items():
        for identity in list(rows):
            if identity[0] not in products:
                row = rows.pop(identity)
                rejects[row["chave_raw"]].append({
                    "motivo": "product_id sem catálogo observado",
                    "registro": {**row, "data": str(row["data"])},
                })

    for key in lake.keys(f"raw/bcb_ptax/{PARTITION}"):
        if not key.endswith("/cotacao.json"):
            continue
        day = day_from_key(key)
        rows = json.loads(lake.read(key))["value"]
        closes = [row for row in rows if not isinstance(row, dict) or row.get("tipoBoletim") in {"Fechamento", "Fechamento PTAX"}]

        def closing(row):
            stamp = datetime.fromisoformat(row["dataHoraCotacao"])
            if stamp.date() != day:
                raise ValueError("Dia do boletim diverge da partição raw")
            return Exchange(data=day, cotacao_compra=row["cotacaoCompra"], cotacao_venda=row["cotacaoVenda"],
                            data_hora_cotacao=stamp.replace(tzinfo=None), chave_raw=key)

        for row in sorted(parse(key, closes, closing), key=lambda item: item["data_hora_cotacao"]):
            exchange[day] = row

    for key in lake.keys(f"raw/bcb_cdi/{PARTITION}"):
        if not (key.endswith("/cdi.json") or key.rsplit("/", 1)[-1].startswith("cdi_")):
            continue
        rows = json.loads(lake.read(key))
        if isinstance(rows, dict) and any("nenhum valor encontrado" in str(v).lower() for v in rows.values()):
            rows = []
        for row in parse(key, rows, lambda item: Interest(
            data=datetime.strptime(item["data"], "%d/%m/%Y").date(),
            taxa_dia=item["valor"], chave_raw=key,
        )):
            interest[row["data"]] = row

    collection = Collection(group_id=GROUP_ID, nome="SV07: Stellar Crown", sigla="SCR",
                            data_lancamento=date(2024, 9, 13),
                            responsavel=os.getenv("TCG_RESPONSAVEL", "Cesar Costa"))
    table("colecao", "colecao", [collection.model_dump()])
    table("produto", "produto", list(products.values()))
    for day, rows in sorted(prices.items()):
        table("preco_diario", "preco", list(rows.values()), day=day)
    table("cambio_diario", "cambio", [exchange[day] for day in sorted(exchange)])
    table("cdi_diario", "cdi", [interest[day] for day in sorted(interest)])
    for key, errors in rejects.items():
        quarantine = "quarentena/" + key.removeprefix("raw/")
        if errors or quarantine in lake.keys(quarantine.rsplit("/", 1)[0]):
            lake.put(quarantine, json.dumps(errors, ensure_ascii=False).encode())
        if errors:
            LOG.warning("%s: %d registros rejeitados", key, len(errors))
    LOG.info("Registros em quarentena: %d", sum(map(len, rejects.values())))
