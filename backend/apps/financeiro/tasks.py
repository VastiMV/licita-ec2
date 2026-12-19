"""Tasks Celery do financeiro — ver docs/ARQUITETURA.md, seção "Assíncrono"."""

from __future__ import annotations

import logging

from celery import shared_task

from . import servicos

logger = logging.getLogger(__name__)


@shared_task(name="financeiro.manter_repeticoes")
def manter_repeticoes() -> int:
    """Agendada no Celery Beat todo dia às 6h (migration `0002_agenda_repeticoes`).
    Mantém toda conta que se repete com 12 meses lançados à frente."""

    criadas = servicos.manter_repeticoes()
    logger.info("Financeiro: %s ocorrências novas", criadas)
    return criadas
