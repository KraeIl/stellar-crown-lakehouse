"""Gera dados fictícios em lake/demo, separados da raiz padrão."""
from pathlib import Path

from tcg_lake.gold import rebuild_gold
from tcg_lake.silver import rebuild_silver
from tcg_lake.storage import LocalLake

from .test_pipeline import fixture_data


if __name__ == "__main__":
    lake = LocalLake(Path("lake/demo"))
    fixture_data(lake)
    rebuild_silver(lake)
    rebuild_gold(lake, 0.15)
