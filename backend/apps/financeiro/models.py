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
    recebe_dos_orgaos = models.BooleanField(
        "recebe os pagamentos dos órgãos",
        default=False,
        help_text="O pagamento que o Portal da Transparência mostra é baixado nesta conta (GEN-110).",
    )
    numero_conta = models.CharField(
        "número da conta", max_length=40, blank=True,
        help_text="Só os dígitos, como aparece no extrato OFX (GEN-113). Identifica o arquivo do banco.",
    )
    criada_em = models.DateTimeField("criada em", auto_now_add=True)

    objects = TenantQuerySet.as_manager()

    class Meta:
        verbose_name = "conta bancária"
        verbose_name_plural = "contas bancárias"
        ordering = ["-ativa", "nome"]
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "numero_conta"], condition=~Q(numero_conta=""), name="conta_bancaria_numero_unico"
            ),
        ]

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
    fornecedor = models.ForeignKey(
        "fornecedores.Fornecedor", related_name="+", null=True, blank=True, on_delete=models.SET_NULL
    )
    categoria = models.ForeignKey("Categoria", related_name="+", on_delete=models.PROTECT)
    centro_custo = models.ForeignKey("CentroCusto", related_name="+", on_delete=models.PROTECT)
    criada_em = models.DateTimeField("criada em", auto_now_add=True)

    objects = TenantQuerySet.as_manager()

    def save(self, *args, **kwargs):
        _preencher_classificacao(self)
        super().save(*args, **kwargs)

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
    nota = models.ForeignKey(
        "NotaFiscal", related_name="contas", null=True, blank=True, on_delete=models.PROTECT,
        help_text="A nota do fornecedor ou do frete que gerou esta conta a pagar (GEN-110).",
    )
    fornecedor = models.ForeignKey(
        "fornecedores.Fornecedor", related_name="contas_financeiras", null=True, blank=True,
        on_delete=models.SET_NULL,
        help_text="Quem recebe (GEN-111). Vem da nota; boleto e PIX só pagam com ele (o favorecido é comparado).",
    )
    categoria = models.ForeignKey(
        "Categoria", related_name="contas", on_delete=models.PROTECT,
        help_text="Plano de contas (GEN-112). Obrigatória.",
    )
    centro_custo = models.ForeignKey(
        "CentroCusto", related_name="contas", on_delete=models.PROTECT,
        help_text="Licitação ou \"Geral\" (GEN-112).",
    )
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

    def save(self, *args, **kwargs):
        _preencher_classificacao(self)
        super().save(*args, **kwargs)


class Baixa(models.Model):
    """Um pagamento (conta a pagar) ou recebimento (conta a receber).
    Várias baixas quitam aos poucos. Desfeita, deixa de contar e fica no
    histórico."""

    class Forma(models.TextChoices):
        BOLETO = "boleto", "Boleto"
        PIX = "pix", "PIX"
        TRANSFERENCIA = "transferencia", "Transferência"
        DINHEIRO = "dinheiro", "Dinheiro"
        DEBITO = "debito", "Débito automático"
        OUTRO = "outro", "Outro"

    conta = models.ForeignKey(Conta, related_name="baixas", on_delete=models.PROTECT)
    conta_bancaria = models.ForeignKey(ContaBancaria, related_name="baixas", on_delete=models.PROTECT)
    forma = models.CharField("forma", max_length=16, choices=Forma.choices, blank=True,
                             help_text="Como foi pago (GEN-111). Vazio nas baixas antigas e nos recebimentos.")
    data = models.DateField("data")
    valor = _dinheiro("valor abatido")
    juros = _dinheiro("juros", default=ZERO)
    multa = _dinheiro("multa", default=ZERO)
    desconto = _dinheiro("desconto", default=ZERO)
    valor_retido = _dinheiro(
        "valor retido", default=ZERO,
        help_text="Recebimento (GEN-112): o que o órgão reteve. Não abate: a diferença fica em aberto.",
    )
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
        CONFERIU = "conferiu", "Conferiu o boleto ou PIX"
        BLOQUEOU = "bloqueou", "Bloqueou: favorecido diferente"
        CLASSIFICOU = "classificou", "Mudou a categoria ou o centro de custo"
        IMPORTOU_OFX = "importou_ofx", "Importou o extrato do banco"
        CONCILIOU = "conciliou", "Conciliou com o extrato"
        DESFEZ_CONCILIACAO = "desfez_conciliacao", "Desfez a conciliação"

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


# ---------------------------------------------------------------------------
# Financeiro — licitação (GEN-110, docs/specs/financeiro-licitacao)
# ---------------------------------------------------------------------------


class ContaEmpenho(models.Model):
    """A conta a receber de um empenho (ADR-002): o empenho é a conta e cada
    entrega com nota de venda é uma parcela (`EntregaFinanceira.conta_receber`).
    O que ainda não foi entregue é o **saldo a entregar**."""

    tenant = tenant_campo("contas_empenho")
    documento = models.OneToOneField(
        "licitacoes.DocumentoFinanceiro", related_name="conta_financeira", on_delete=models.PROTECT
    )
    oportunidade = models.ForeignKey(
        "licitacoes.OportunidadeSalva", related_name="contas_empenho", on_delete=models.PROTECT
    )
    valor = _dinheiro("valor do empenho")
    criada_em = models.DateTimeField("criada em", auto_now_add=True)

    objects = TenantQuerySet.as_manager()

    class Meta:
        verbose_name = "conta a receber do empenho"
        verbose_name_plural = "contas a receber de empenhos"
        ordering = ["documento__data", "pk"]

    def __str__(self) -> str:
        return f"Empenho {self.documento.numero}"


class EntregaFinanceira(models.Model):
    """Uma entrega de um empenho: nasce **prevista** (a nota do fornecedor foi
    lançada) e passa a **entregue** quando a mercadoria chega. A nota de venda
    dá o valor da parcela (`conta_receber`)."""

    class Situacao(models.TextChoices):
        PREVISTA = "prevista", "Prevista"
        ENTREGUE = "entregue", "Entregue"

    class Caminho(models.TextChoices):
        NORMAL = "normal", "Normal"
        TRIANGULACAO = "triangulacao", "Triangulação"

    class Origem(models.TextChoices):
        ESTIMADA = "estimada", "Estimada"
        REAL = "real", "Pela entrega"
        LIQUIDACAO = "liquidacao", "Pela liquidação"
        MANUAL = "manual", "Manual"

    tenant = tenant_campo("entregas_financeiras")
    conta_empenho = models.ForeignKey(ContaEmpenho, related_name="entregas", on_delete=models.PROTECT)
    situacao = models.CharField("situação", max_length=10, choices=Situacao.choices, default=Situacao.PREVISTA)
    previsto_para = models.DateField("chegada prevista", null=True, blank=True)
    entregue_em = models.DateField("entregue em", null=True, blank=True)
    nota_entregue_em = models.DateField("nota entregue ao órgão em", null=True, blank=True)
    caminho = models.CharField("caminho das notas", max_length=14, choices=Caminho.choices, default=Caminho.NORMAL)
    itens = models.JSONField("quantidades por item", default=list, blank=True)
    entrega = models.OneToOneField(
        "licitacoes.Entrega", related_name="financeira", null=True, blank=True, on_delete=models.SET_NULL
    )
    conta_receber = models.OneToOneField(
        "Conta", related_name="entrega_empenho", null=True, blank=True, on_delete=models.PROTECT
    )
    previsao = models.DateField("previsão de recebimento", null=True, blank=True)
    previsao_origem = models.CharField("origem da previsão", max_length=10, choices=Origem.choices, blank=True)
    liquidacao = models.ForeignKey(
        "licitacoes.DocumentoFinanceiro", related_name="+", null=True, blank=True, on_delete=models.SET_NULL
    )
    pagamento = models.ForeignKey(
        "licitacoes.DocumentoFinanceiro", related_name="+", null=True, blank=True, on_delete=models.SET_NULL
    )
    observacao = models.TextField("observação", blank=True)
    criada_em = models.DateTimeField("criada em", auto_now_add=True)

    objects = TenantQuerySet.as_manager()

    class Meta:
        verbose_name = "entrega do empenho"
        verbose_name_plural = "entregas dos empenhos"
        ordering = ["criada_em", "pk"]

    def __str__(self) -> str:
        return f"Entrega {self.pk} do {self.conta_empenho}"

    @property
    def valor(self) -> Decimal:
        return self.conta_receber.valor if self.conta_receber_id else ZERO


class NotaFiscal(models.Model):
    """Nota fiscal de uma entrega, lida do XML (NF-e, CT-e) ou digitada com o
    PDF (ADR-003). A do fornecedor e a do frete viram contas a pagar
    (`Conta.nota`); a de venda dá o valor da parcela."""

    class Tipo(models.TextChoices):
        FORNECEDOR = "fornecedor", "Venda do fornecedor"
        REMESSA = "remessa", "Remessa (fornecedor → órgão)"
        VENDA = "venda", "Venda da Inside"
        FRETE = "frete", "Frete (CT-e)"

    class Modelo(models.TextChoices):
        NFE = "nfe", "NF-e (XML)"
        CTE = "cte", "CT-e (XML)"
        DIGITADA = "digitada", "Digitada"

    tenant = tenant_campo("notas_fiscais")
    entrega = models.ForeignKey(EntregaFinanceira, related_name="notas", on_delete=models.PROTECT)
    tipo = models.CharField("tipo", max_length=10, choices=Tipo.choices)
    modelo = models.CharField("modelo", max_length=8, choices=Modelo.choices)
    chave = models.CharField("chave de acesso", max_length=44, blank=True)
    numero = models.CharField("número", max_length=20)
    serie = models.CharField("série", max_length=5, blank=True)
    emitente_cnpj = models.CharField("CNPJ do emitente", max_length=14)
    emitente_nome = models.CharField("emitente", max_length=255, blank=True)
    destinatario_cnpj = models.CharField("CNPJ do destinatário", max_length=14, blank=True)
    valor = _dinheiro("valor da nota")
    emissao = models.DateField("emissão")
    fornecedor = models.ForeignKey(
        "fornecedores.Fornecedor", related_name="+", null=True, blank=True, on_delete=models.SET_NULL
    )
    arquivo = models.CharField("arquivo (chave no armazenamento)", max_length=500, blank=True)
    nome_arquivo = models.CharField("nome do arquivo", max_length=255, blank=True)
    criada_por = _usuario()
    criada_em = models.DateTimeField("lançada em", auto_now_add=True)

    objects = TenantQuerySet.as_manager()

    class Meta:
        verbose_name = "nota fiscal"
        verbose_name_plural = "notas fiscais"
        ordering = ["emissao", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["tenant", "chave"], condition=~Q(chave=""), name="nota_chave_unica"),
            models.UniqueConstraint(
                fields=["tenant", "emitente_cnpj", "numero", "serie"], name="nota_numero_emitente_unico"
            ),
            models.CheckConstraint(condition=Q(valor__gt=0), name="nota_valor_positivo"),
        ]

    def __str__(self) -> str:
        return f"NF {self.numero} ({self.get_tipo_display()})"


class ConferenciaPagamento(models.Model):
    """A conferência antes de pagar por boleto ou PIX (GEN-111, spec
    financeiro-seguranca). Guarda o que foi lido e o favorecido que o banco
    mostrou. Toda tentativa fica registrada, inclusive as bloqueadas."""

    class Resultado(models.TextChoices):
        LIBERADA = "liberada", "Liberada"
        DIVERGENTE = "divergente", "Divergente (falta o motivo)"
        BLOQUEADA = "bloqueada", "Bloqueada: favorecido diferente"

    tenant = tenant_campo("conferencias_pagamento")
    conta = models.ForeignKey(Conta, related_name="conferencias", on_delete=models.PROTECT)
    forma = models.CharField("forma", max_length=16, choices=Baixa.Forma.choices)
    linha = models.CharField("linha digitável", max_length=60, blank=True)
    tipo_boleto = models.CharField("tipo do boleto", max_length=16, blank=True)
    banco = models.CharField("banco", max_length=3, blank=True)
    valor_lido = models.DecimalField("valor lido", max_digits=18, decimal_places=2, null=True, blank=True)
    vencimento_lido = models.DateField("vencimento lido", null=True, blank=True)
    favorecido_nome = models.CharField("favorecido (nome)", max_length=255, blank=True)
    favorecido_documento = models.CharField("favorecido (CNPJ)", max_length=20, blank=True)
    divergencias = models.JSONField("divergências", default=list, blank=True)
    resultado = models.CharField("resultado", max_length=12, choices=Resultado.choices)
    motivo = models.TextField("motivo para seguir", blank=True)
    baixa = models.OneToOneField(Baixa, related_name="conferencia", null=True, blank=True,
                                 on_delete=models.SET_NULL)
    criada_por = _usuario()
    criada_em = models.DateTimeField("conferida em", auto_now_add=True)

    objects = TenantQuerySet.as_manager()

    class Meta:
        verbose_name = "conferência de pagamento"
        verbose_name_plural = "conferências de pagamento"
        ordering = ["-criada_em", "-id"]



# ---------------------------------------------------------------------------
# Financeiro — gestão (GEN-112, docs/specs/financeiro-gestao)
# ---------------------------------------------------------------------------


class Categoria(models.Model):
    """Uma linha do plano de contas. Sem `grupo` = é um grupo (Receitas,
    Custos da licitação, Despesas da empresa); a conta usa só as de dentro
    de um grupo. O `papel` marca as que o sistema usa sozinho (nota do
    fornecedor = produto, CT-e = frete, nota de venda = venda) e o lucro da
    licitação: pode ser renomeada, nunca apagada."""

    class Tipo(models.TextChoices):
        RECEITA = "receita", "Receita"
        CUSTO = "custo", "Custo da licitação"
        DESPESA = "despesa", "Despesa da empresa"

    class Papel(models.TextChoices):
        VENDA = "venda", "Venda a órgão público"
        OUTRAS_RECEITAS = "outras_receitas", "Outras receitas"
        PRODUTO = "produto", "Produto"
        FRETE = "frete", "Frete"
        GARANTIA = "garantia", "Garantia contratual"
        OUTROS_CUSTOS = "outros_custos", "Outros custos da licitação"
        OUTRAS_DESPESAS = "outras_despesas", "Outras despesas"

    tenant = tenant_campo("categorias_financeiras")
    nome = models.CharField("nome", max_length=120)
    grupo = models.ForeignKey("self", related_name="filhas", null=True, blank=True, on_delete=models.PROTECT)
    tipo = models.CharField("tipo", max_length=8, choices=Tipo.choices)
    papel = models.CharField("papel no sistema", max_length=16, choices=Papel.choices, blank=True)
    ativa = models.BooleanField("ativa", default=True)
    ordem = models.PositiveIntegerField("ordem", default=0)

    objects = TenantQuerySet.as_manager()

    class Meta:
        verbose_name = "categoria"
        verbose_name_plural = "categorias (plano de contas)"
        ordering = ["ordem", "nome"]
        constraints = [
            models.UniqueConstraint(fields=["tenant", "papel"], condition=~Q(papel=""), name="categoria_papel_unico"),
        ]

    def __str__(self) -> str:
        return self.nome


class CentroCusto(models.Model):
    """De quem é o gasto: uma licitação (criado sozinho) ou "Geral"."""

    tenant = tenant_campo("centros_custo")
    nome = models.CharField("nome", max_length=255)
    oportunidade = models.OneToOneField(
        "licitacoes.OportunidadeSalva", related_name="centro_custo", null=True, blank=True,
        on_delete=models.SET_NULL,
    )
    geral = models.BooleanField("é o Geral", default=False)
    ativo = models.BooleanField("ativo", default=True)

    objects = TenantQuerySet.as_manager()

    class Meta:
        verbose_name = "centro de custo"
        verbose_name_plural = "centros de custo"
        ordering = ["-geral", "nome"]
        constraints = [
            models.UniqueConstraint(fields=["tenant"], condition=Q(geral=True), name="um_centro_geral_por_tenant"),
        ]

    def __str__(self) -> str:
        return self.nome


def _preencher_classificacao(obj) -> None:
    """Rede de segurança para lançamentos do sistema: sem categoria, "outras
    despesas" ou "outras receitas"; sem centro, o "Geral". A entrada da
    pessoa (API) exige a categoria antes de chegar aqui."""

    if obj.categoria_id is None or obj.centro_custo_id is None:
        from .gestao import categoria_do_papel, centro_geral

        if obj.categoria_id is None:
            papel = Categoria.Papel.OUTRAS_RECEITAS if obj.natureza == "receber" else Categoria.Papel.OUTRAS_DESPESAS
            obj.categoria = categoria_do_papel(obj.tenant, papel)
        if obj.centro_custo_id is None:
            obj.centro_custo = centro_geral(obj.tenant)


# ---------------------------------------------------------------------------
# Financeiro — relatórios (GEN-113, docs/specs/financeiro-relatorios)
# ---------------------------------------------------------------------------


class ImportacaoOfx(models.Model):
    """Um arquivo OFX importado: de que conta, por quem, quantos movimentos
    novos e repetidos, e o saldo que o banco informou nele."""

    tenant = tenant_campo("importacoes_ofx")
    conta_bancaria = models.ForeignKey(ContaBancaria, related_name="importacoes_ofx", on_delete=models.PROTECT)
    nome_arquivo = models.CharField("arquivo", max_length=255, blank=True)
    inicio = models.DateField("extrato de", null=True, blank=True)
    fim = models.DateField("extrato até", null=True, blank=True)
    saldo_banco = models.DecimalField("saldo no banco", max_digits=18, decimal_places=2, null=True, blank=True)
    data_saldo = models.DateField("saldo em", null=True, blank=True)
    novos = models.PositiveIntegerField("movimentos novos", default=0)
    repetidos = models.PositiveIntegerField("movimentos repetidos", default=0)
    importada_por = _usuario()
    importada_em = models.DateTimeField("importada em", auto_now_add=True)

    objects = TenantQuerySet.as_manager()

    class Meta:
        verbose_name = "importação de extrato OFX"
        verbose_name_plural = "importações de extrato OFX"
        ordering = ["-importada_em", "-id"]


class MovimentoBanco(models.Model):
    """Uma linha do extrato do banco. O código único do OFX (`fitid`) impede
    importar duas vezes. Casado com uma baixa ou uma transferência do Licita;
    sem casamento, fica pendente na tela de conciliação."""

    tenant = tenant_campo("movimentos_banco")
    conta_bancaria = models.ForeignKey(ContaBancaria, related_name="movimentos_banco", on_delete=models.PROTECT)
    importacao = models.ForeignKey(ImportacaoOfx, related_name="movimentos", on_delete=models.PROTECT)
    fitid = models.CharField("código no banco", max_length=255)
    data = models.DateField("data")
    valor = _dinheiro("valor", help_text="Positivo = entrou; negativo = saiu.")
    descricao = models.CharField("descrição", max_length=255, blank=True)
    tipo = models.CharField("tipo no banco", max_length=20, blank=True)
    baixa = models.OneToOneField(
        Baixa, related_name="movimento_banco", null=True, blank=True, on_delete=models.PROTECT
    )
    transferencia = models.ForeignKey(
        Transferencia, related_name="movimentos_banco", null=True, blank=True, on_delete=models.PROTECT
    )
    automatico = models.BooleanField("casado sozinho", default=False)
    casado_por = _usuario()
    casado_em = models.DateTimeField("casado em", null=True, blank=True)

    objects = TenantQuerySet.as_manager()

    class Meta:
        verbose_name = "movimento do banco"
        verbose_name_plural = "movimentos do banco"
        ordering = ["-data", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["conta_bancaria", "fitid"], name="movimento_banco_unico"),
            models.CheckConstraint(
                condition=~(Q(baixa__isnull=False) & Q(transferencia__isnull=False)),
                name="movimento_casa_com_um_so",
            ),
        ]

    @property
    def conciliado(self) -> bool:
        return self.baixa_id is not None or self.transferencia_id is not None
