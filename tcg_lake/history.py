"""Importa snapshots diários originais já extraídos de um arquivo TCGCSV."""
import json
import logging
from datetime import date
from pathlib import Path

from .collect import partition
from .storage import GROUP_ID, Lake

LOG = logging.getLogger(__name__)


def import_archive(lake: Lake, directory: Path):
    if not directory.is_dir():
        raise ValueError(f"Diretório do histórico inexistente: {directory}")
    files = sorted(directory.glob(f"*/3/{GROUP_ID}/prices"))
    if not files:
        raise ValueError("Nenhum arquivo AAAA-MM-DD/3/23537/prices no diretório.")
    for file in files:
        day = date.fromisoformat(file.relative_to(directory).parts[0])
        if not date(2024, 9, 13) <= day <= date.today():
            raise ValueError(f"Snapshot fora do período observado da coleção: {day}")
        key = f"{partition('tcgplayer', day)}/prices.json"
        metadata_key = f"{partition('tcgplayer', day)}/origem_historico.json"
        raw = file.read_bytes()
        payload = json.loads(raw)
        if not isinstance(payload, dict) or not isinstance(payload.get("results"), list) or not payload["results"]:
            raise ValueError(f"Formato ou conteúdo inválido: {file}")
        if lake.put(key, raw, immutable=True):
            provenance = {"fonte": "arquivo diário TCGCSV", "data": day.isoformat(),
                          "caminho_no_arquivo": file.relative_to(directory).as_posix()}
            lake.put(metadata_key, json.dumps(provenance, ensure_ascii=False).encode(), immutable=True)
            LOG.info("Histórico importado: %s", key)
        else:
            LOG.info("Snapshot existente: %s", key)
