import argparse
import logging
import os
from datetime import date, datetime, timezone
from pathlib import Path

from .collect import SourceClient, collect, collect_macro
from .gold import rebuild_gold
from .history import import_archive
from .silver import rebuild_silver
from .storage import lake_for


def main():
    parser = argparse.ArgumentParser(description="Lakehouse Stellar Crown")
    parser.add_argument("command", choices=["coletar", "silver", "gold", "reconstruir", "diario",
                                           "importar-historico", "coletar-macro"])
    parser.add_argument("--target", choices=["local", "s3"], default="local")
    parser.add_argument("--lake-dir", type=Path)
    parser.add_argument("--historico-dir", type=Path)
    parser.add_argument("--inicio", type=date.fromisoformat)
    parser.add_argument("--fim", type=date.fromisoformat)
    args = parser.parse_args()
    if args.command == "importar-historico" and not args.historico_dir:
        parser.error("Informe --historico-dir com o arquivo diário descompactado.")
    if args.command == "coletar-macro" and (not args.inicio or not args.fim):
        parser.error("Informe --inicio e --fim com datas AAAA-MM-DD.")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    lake = lake_for(args.target, args.lake_dir)
    if args.command in {"coletar", "diario"}:
        with SourceClient() as source:
            collect(lake, datetime.now(timezone.utc), source.get)
    if args.command == "coletar-macro":
        if args.fim > date.today():
            parser.error("--fim não pode estar no futuro.")
        with SourceClient() as source:
            collect_macro(lake, source.get, args.inicio, args.fim)
    if args.command == "importar-historico":
        import_archive(lake, args.historico_dir)
    if args.command in {"silver", "reconstruir", "diario"}:
        rebuild_silver(lake)
    if args.command in {"gold", "reconstruir", "diario"}:
        rebuild_gold(lake, float(os.getenv("TCG_TAXA_VENDA", "0.15")))


if __name__ == "__main__":
    main()
