"""Financeiro — a base (GEN-109; spec `docs/specs/financeiro-base/`).

Decisões que moldam estes models (ADR-001 e ADR-008 em
`docs/specs/financeiro/adr/`):

- **Saldo e situação são calculados, nunca guardados.** Um saldo gravado
  desencontra do movimento no primeiro bug; calculado, ele é sempre a soma
  do que aconteceu. Ver `servicos.py`.
- **Nada é apagado.** Conta errada é *cancelada*; pagamento errado é
  *desfeito*. Os dois pedem motivo e deixam `Evento` no histórico. A única
  exceção é a conta bancária sem nenhum movimento, que pode sair (com
  movimento ela é desativada).
- **Baixa separa o que abate do que se moveu.** `valor` é quanto abate do
  saldo em aberto da conta; o dinheiro que saiu ou entrou no banco é
  `valor + juros + multa − desconto` (`Baixa.movimento`).
- **Conta que se repete funciona como evento repetido de calendário**
  (ADR-008): a `RegraRepeticao` guarda o modelo e gera as ocorrências; uma
  tarefa diária mantém 12 meses à frente.
- **Tenant em tudo** (ver `apps/tenants/models.py`).
"""

from __future__ import annotations

import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.tenants.models import TenantQuerySet, tenant_campo

ZERO = Decimal("0.00")


def _dinheiro(nome: str, **extra) -> models.DecimalField:
    return models.DecimalField(nome, max_digits=18, decimal_places=2, **extra)


def _usuario(related_name: str = "+") -> models.ForeignKey:
    return models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name=related_name,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )


class ContaBancaria(models.Model):
    """Uma conta no banco, ou o caixa. O saldo atual é calculado:
    saldo inicial + recebimentos − pagamentos ± transferências."""

    tenant = tenant_campo("contas_bancarias")
    nome = models.CharField("nome", max_length=120, help_text="Ex.: Banco X — conta PJ, Caixa.")
    saldo_inicial = _dinheiro("saldo inicial", default=ZERO)
    data_saldo_inicial = models.DateField("saldo inicial em")
    ativa = models.BooleanField("ativa", default=True)
    criada_em = models.DateTimeField("criada em", auto_now_add=True)

    objects = TenantQuerySet.as_manager()

    class Meta:
        verbose_name = "conta bancária"
        verbose_name_plural = "contas bancárias"
        ordering = ["-ativa", "nome"]

    def __str__(self) -> str:
        return self.nome


class Transferencia(models.Model):
    """Dinheiro de uma conta bancária para outra. Não é receita nem despesa:
    o saldo total não muda. Desfeita, sai do saldo e fica no histórico."""

    tenant = tenant_campo("transferencias")
    origem = models.ForeignKey(ContaBancaria, related_name="transferencias_saida", on_delete=models.PROTECT)
    destino = models.ForeignKey(ContaBancaria, related_name="transferencias_entrada", on_delete=models.PROTECT)
    valor = _dinheiro("valor")
    data = models.DateField("data")
    descricao = models.CharField("descrição", max_length=255, blank=True)
    criada_por = _usuario()
    criada_em = models.DateTimeField("criada em", auto_now_add=True)
    desfeita_em = models.DateTimeField("desfeita em", null=True, blank=True)
    desfeita_por = _usuario()
    motivo_desfazer = models.TextField("motivo", blank=True)

    objects = TenantQuerySet.as_manager()

    class Meta:
        verbose_name = "transferência"
        verbose_name_plural = "transferências"
        ordering = ["-data", "-id"]
        constraints = [
            models.CheckConstraint(condition=Q(valor__gt=0), name="transferencia_valor_positivo"),
            models.CheckConstraint(condition=~Q(origem=models.F("destino")), name="transferencia_contas_diferentes"),
        ]


class RegraRepeticao(models.Model):
    """O modelo de uma conta que se repete (ADR-008). As ocorrências são
    `Conta` com `regra` apontando para cá e `sequencia` 1, 2, 3…"""

    class Frequencia(models.TextChoices):
        SEMANAL = "semanal", "Toda semana"
        MENSAL = "mensal", "Todo mês"
        ANUAL = "anual", "Todo ano"

    tenant = tenant_campo("regras_repeticao")
    frequencia = models.CharField("frequência", max_length=8, choices=Frequencia.choices)
    data_inicio = models.DateField("primeira ocorrência")
    termina_em = models.DateField("até", null=True, blank=True)
    ocorrencias = models.PositiveIntegerField("número de vezes", null=True, blank=True)
    # O modelo das ocorrências futuras ("esta e as próximas" muda isto).
    natureza = models.CharField("natureza", max_length=8)
    descricao = models.CharField("descrição", max_length=255)
    valor = _dinheiro("valor")
    criada_em = models.DateTimeField("criada em", auto_now_add=True)

    objects = TenantQuerySet.as_manager()

    class Meta:
        verbose_name = "regra de repetição"
        verbose_name_plural = "regras de repetição"


class Conta(models.Model):
    """Uma conta a pagar ou a receber. Vencimento vazio = "data a confirmar".
    Parcelas de um mesmo lançamento dividem o `grupo` (parcela 2 de 5)."""

    class Natureza(models.TextChoices):
        PAGAR = "pagar", "A pagar"
        RECEBER = "receber", "A receber"

    tenant = tenant_campo("contas")
    natureza = models.CharField("natureza", max_length=8, choices=Natureza.choices)
    descricao = models.CharField("descrição", max_length=255)
    valor = _dinheiro("valor")
    vencimento = models.DateField("vencimento", null=True, blank=True, help_text="Vazio = data a confirmar.")
    observacao = models.TextField("observação", blank=True)
    grupo = models.UUIDField("lançamento", default=uuid.uuid4, db_index=True)
    parcela = models.PositiveIntegerField("parcela", default=1)
    parcelas = models.PositiveIntegerField("de", default=1)
    regra = models.ForeignKey(
        RegraRepeticao, related_name="ocorrencias_geradas", null=True, blank=True, on_delete=models.PROTECT
    )
    sequencia = models.PositiveIntegerField("ocorrência", null=True, blank=True)
    criada_por = _usuario()
    criada_em = models.DateTimeField("lançada em", auto_now_add=True)
    atualizada_em = models.DateTimeField("atualizada em", auto_now=True)
    cancelada_em = models.DateTimeField("cancelada em", null=True, blank=True)
    cancelada_por = _usuario()
    motivo_cancelamento = models.TextField("motivo do cancelamento", blank=True)

    objects = TenantQuerySet.as_manager()

    class Meta:
        verbose_name = "conta"
        verbose_name_plural = "contas"
        ordering = ["vencimento", "id"]
        constraints = [
            models.CheckConstraint(condition=Q(valor__gt=0), name="conta_valor_positivo"),
            models.UniqueConstraint(fields=["regra", "sequencia"], name="ocorrencia_unica_por_regra"),
        ]

    def __str__(self) -> str:
        return self.descricao


class Baixa(models.Model):
    """Um pagamento (conta a pagar) ou recebimento (conta a receber).
    Várias baixas quitam aos poucos. Desfeita, deixa de contar e fica no
    histórico."""

    conta = models.ForeignKey(Conta, related_name="baixas", on_delete=models.PROTECT)
    conta_bancaria = models.ForeignKey(ContaBancaria, related_name="baixas", on_delete=models.PROTECT)
    data = models.DateField("data")
    valor = _dinheiro("valor abatido")
    juros = _dinheiro("juros", default=ZERO)
    multa = _dinheiro("multa", default=ZERO)
    desconto = _dinheiro("desconto", default=ZERO)
    criada_por = _usuario()
    criada_em = models.DateTimeField("lançada em", auto_now_add=True)
    desfeita_em = models.DateTimeField("desfeita em", null=True, blank=True)
    desfeita_por = _usuario()
    motivo_desfazer = models.TextField("motivo", blank=True)

    class Meta:
        verbose_name = "baixa"
        verbose_name_plural = "baixas"
        ordering = ["data", "id"]
        constraints = [models.CheckConstraint(condition=Q(valor__gt=0), name="baixa_valor_positivo")]

    @property
    def movimento(self) -> Decimal:
        """O dinheiro que de fato saiu ou entrou no banco."""

        return self.valor + self.juros + self.multa - self.desconto


class AnexoConta(models.Model):
    """Um arquivo da conta (boleto, comprovante). O arquivo mora no
    Armazenamento do tenant; aqui fica a chave."""

    tenant = tenant_campo("anexos_conta")
    conta = models.ForeignKey(Conta, related_name="anexos", on_delete=models.PROTECT)
    arquivo = models.CharField("arquivo (chave no armazenamento)", max_length=500)
    nome_original = models.CharField("nome", max_length=255)
    tamanho = models.PositiveBigIntegerField("tamanho (bytes)", default=0)
    content_type = models.CharField("tipo", max_length=120, blank=True)
    enviado_por = _usuario()
    enviado_em = models.DateTimeField("enviado em", auto_now_add=True)

    class Meta:
        verbose_name = "anexo da conta"
        verbose_name_plural = "anexos da conta"
        ordering = ["enviado_em", "id"]


class Evento(models.Model):
    """Uma linha do histórico do financeiro: quem fez o quê, quando e por
    quê. Escrito por `servicos.py`, nunca pela view."""

    class Acao(models.TextChoices):
        LANCOU = "lancou", "Lançou"
        EDITOU = "editou", "Editou"
        BAIXOU = "baixou", "Baixou"
        DESFEZ_BAIXA = "desfez_baixa", "Desfez o pagamento"
        CANCELOU = "cancelou", "Cancelou"
        ANEXOU = "anexou", "Anexou arquivo"
        TRANSFERIU = "transferiu", "Transferiu"
        DESFEZ_TRANSFERENCIA = "desfez_transferencia", "Desfez a transferência"
        CRIOU_CONTA_BANCARIA = "criou_conta_bancaria", "Criou a conta bancária"
        EDITOU_CONTA_BANCARIA = "editou_conta_bancaria", "Editou a conta bancária"
        DESATIVOU_CONTA_BANCARIA = "desativou_conta_bancaria", "Desativou a conta bancária"

    tenant = tenant_campo("eventos_financeiro")
    conta = models.ForeignKey(Conta, related_name="eventos", null=True, blank=True, on_delete=models.PROTECT)
    conta_bancaria = models.ForeignKey(
        ContaBancaria, related_name="eventos", null=True, blank=True, on_delete=models.PROTECT
    )
    transferencia = models.ForeignKey(
        Transferencia, related_name="eventos", null=True, blank=True, on_delete=models.PROTECT
    )
    acao = models.CharField("ação", max_length=32, choices=Acao.choices)
    usuario = _usuario()
    usuario_nome = models.CharField("quem", max_length=150, blank=True)
    quando = models.DateTimeField("quando", auto_now_add=True, db_index=True)
    motivo = models.TextField("motivo", blank=True)
    dados = models.JSONField("o que mudou", default=dict, blank=True)

    class Meta:
        verbose_name = "evento do financeiro"
        verbose_name_plural = "eventos do financeiro"
        ordering = ["-quando", "-id"]
