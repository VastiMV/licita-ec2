"""Empenho, liquidação e pagamento entram no financeiro sozinhos (GEN-110).

O `DocumentoFinanceiro` é gravado por três caminhos (sincronia do Portal,
lançamento à mão e ligação manual de documento solto). O sinal cobre os três
sem que cada um precise lembrar do financeiro.
"""

from __future__ import annotations

import logging

from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.licitacoes.models import DocumentoFinanceiro

logger = logging.getLogger(__name__)


@receiver(post_save, sender=DocumentoFinanceiro, dispatch_uid="financeiro_documento_salvo")
def documento_salvo(sender, instance: DocumentoFinanceiro, raw: bool = False, **kwargs) -> None:
    if raw or not instance.oportunidade_id:
        return

    def depois():
        from . import licitacao

        try:
            if instance.tipo == DocumentoFinanceiro.Tipo.EMPENHO:
                licitacao.garantir_conta_empenho(instance)
            else:
                licitacao.ligar_documento(instance)
        except Exception:  # noqa: BLE001 — o financeiro nunca derruba a sincronia
            logger.exception("Financeiro: falha ao processar o documento %s", instance.pk)

    transaction.on_commit(depois)
