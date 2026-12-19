"""Tasks Celery do financeiro — ver docs/ARQUITETURA.md, seção "Assíncrono"."""

from __future__ import annotations

import logging

from celery import shared_task

from . import servicos

logger = logging.getLogger(__name__)


@shared_task(name="financeiro.manter_repeticoes")
def manter_repeticoes() -> int:
    """Agendada no Celery Beat todo dia às 6h (migration `0002_agenda_repeticoes`).
    Mantém toda conta que se repete com 12 meses lançados à frente e põe em
    dia o financeiro das licitações (`licitacao.manter`)."""

    criadas = servicos.manter_repeticoes()
    # GEN-110: empenho sem conta, documento do Portal solto e pagamento do
    # órgão esperando a conta padrão. Mesma tarefa: um agendamento só.
    from . import licitacao

    resumo = licitacao.manter()
    logger.info("Financeiro: %s ocorrências novas; licitações: %s", criadas, resumo)
    return criadas


@shared_task(name="financeiro.avisos")
def avisar() -> dict:
    """Agendada todo dia às 7h50 (migration `0006_agenda_avisos`), antes da
    sincronia do Portal (8h10): vence amanhã, vencidas (a cada 3 dias),
    órgãos atrasados, contas sem data e descasamentos (GEN-111). Rodar de
    novo não repete aviso."""

    from apps.tenants.atual import tenant_atual

    from . import avisos

    resumo = avisos.rodar(tenant_atual())
    logger.info("Financeiro: avisos novos %s", resumo)
    return resumo

