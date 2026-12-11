from __future__ import annotations

import json
import logging
import os
import time
from datetime import date, datetime, time as clock_time, timedelta, timezone
from typing import Callable

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .storage import GROUP_ID, PARTITION, Lake

LOG = logging.getLogger(__name__)
TCG = "https://tcgcsv.com/tcgplayer/3"
PTAX = ("https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata/"
        "CotacaoMoedaDia(moeda=@moeda,dataCotacao=@dataCotacao)")
CDI = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.12/dados"


class SourceClient:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers["User-Agent"] = os.getenv("TCG_USER_AGENT", "stellar-crown-23537-mackenzie/1.0")
        retry = Retry(total=3, backoff_factor=0.6, status_forcelist=(429, 500, 502, 503, 504),
                      allowed_methods={"GET"})
        self.session.mount("https://", HTTPAdapter(max_retries=retry))
        self.last_tcg_call = 0.0

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.session.close()

    def get(self, url: str, params: dict | None = None) -> bytes:
        if url.startswith(TCG + "/"):
            time.sleep(max(0.0, 0.1 - (time.monotonic() - self.last_tcg_call)))
            self.last_tcg_call = time.monotonic()
        response = self.session.get(url, params=params, timeout=(8, 45))
        if url == CDI and response.status_code == 404:
            payload = response.json()
            message = " ".join(str(item) for item in (payload.values() if isinstance(payload, dict) else []))
            if "nenhum valor encontrado" in message.lower():
                return response.content
        response.raise_for_status()
        return response.content


def partition(source: str, day: date) -> str:
    return f"raw/{source}/{PARTITION}/data={day.isoformat()}"


def save(lake: Lake, get: Callable, folder: str, name: str, url: str, field: str | None,
         params: dict | None = None):
    key = f"{folder}/{name}.json"
    if key in lake.keys(folder):
        LOG.info("raw existente: %s", key)
        return
    data = get(url, params)
    parsed = json.loads(data)
    if url == CDI and isinstance(parsed, dict) and any(
        "nenhum valor encontrado" in str(value).lower() for value in parsed.values()
    ):
        records = []
    else:
        records = parsed.get(field) if field and isinstance(parsed, dict) else parsed
    if not isinstance(records, list) or (isinstance(parsed, dict) and parsed.get("success") is False):
        raise ValueError(f"Resposta inesperada para {key}")
    if name in {"groups", "products", "prices"} and not records:
        raise ValueError(f"Lote TCGCSV vazio para {key}")
    if lake.put(key, data, immutable=True):
        LOG.info("raw gravado: %s", key)


def collect(lake: Lake, now: datetime, get: Callable) -> None:
    utc = now.astimezone(timezone.utc)
    day = utc.date()
    if utc.time() < clock_time(20, 15):
        raise ValueError("A coleta inicia às 20:15 UTC, após a atualização prevista do TCGCSV.")

    folder = partition("tcgplayer", day)
    for name, path in (("groups", "groups"), ("products", f"{GROUP_ID}/products"),
                       ("prices", f"{GROUP_ID}/prices")):
        save(lake, get, folder, name, f"{TCG}/{path}", "results")
    collect_macro(lake, get, day - timedelta(days=7), day, daily=True)


def collect_macro(lake: Lake, get: Callable, start: date, end: date, *, daily=False) -> None:
    if start > end:
        raise ValueError("O início do período precisa ser anterior ou igual ao fim.")
    ptax_start = start if daily else start - timedelta(days=7)
    for offset in range((end - ptax_start).days + 1):
        day = ptax_start + timedelta(days=offset)
        save(lake, get, partition("bcb_ptax", day), "cotacao", PTAX, "value", {
            "@moeda": "'USD'", "@dataCotacao": f"'{day:%m-%d-%Y}'", "$format": "json",
        })
    cdi_start = start - timedelta(days=7) if daily else start
    cdi_end = min(end, datetime.now(timezone.utc).date() - timedelta(days=1))
    if daily:
        cdi_end = end - timedelta(days=1)
    # Keys include the window start so a historical import cannot suppress the daily CDI window.
    while cdi_start <= cdi_end:
        window_end = min(cdi_end, cdi_start + timedelta(days=89))
        name = "cdi" if daily else f"cdi_{cdi_start}_{window_end}"
        save(lake, get, partition("bcb_cdi", end), name, CDI, None, {
            "formato": "json", "dataInicial": cdi_start.strftime("%d/%m/%Y"),
            "dataFinal": window_end.strftime("%d/%m/%Y"),
        })
        cdi_start = window_end + timedelta(days=1)
