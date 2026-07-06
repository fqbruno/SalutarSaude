"""
Orquestrador do pipeline — RAW -> Bronze -> Silver -> Gold (pandas, sem Java).

    python -m pipeline.run_pipeline
    python -m pipeline.run_pipeline --canais log email slack

Roda o gate de qualidade antes da Bronze; se um teste critico falha, o pipeline
para e nada e materializado. Buckets em datalake/{bronze,silver,gold} (parquet se
houver pyarrow; senao CSV).
"""
from __future__ import annotations
import sys
import logging

from . import pandas_engine
from .alerts import Notifier

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("salutar.pipeline")


def main(argv=None):
    argv = argv or sys.argv[1:]
    canais = ["log"]
    if "--canais" in argv:
        canais = argv[argv.index("--canais") + 1:] or ["log"]

    log.info("== Pipeline RAW -> Bronze -> Silver -> Gold ==")
    resumo = pandas_engine.run(Notifier(canais=canais))
    if not resumo.get("gate_aprovado"):
        log.error("Pipeline interrompido: gate de qualidade reprovado.")
        return 1
    log.info("Concluido: %s", resumo)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
