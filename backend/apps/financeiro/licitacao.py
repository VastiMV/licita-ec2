"""Financeiro — licitação (GEN-110, `docs/specs/financeiro-licitacao`).

Liga o financeiro à licitação:

- o empenho vira conta a receber (`ContaEmpenho`, ADR-002);
- cada entrega é uma parcela (`EntregaFinanceira`): nasce prevista quando a
  nota do fornecedor é lançada e passa a entregue quando a mercadoria chega;
- as notas (XML ou digitadas) da venda do fornecedor e do frete viram contas
  a pagar; a nota de venda da Inside dá o valor da parcela;
- a previsão de recebimento segue `previsao.py`;
- liquidação e pagamento do Portal ligam à parcela de mesmo valor; sem par
  único ficam "a ligar";
- o casamento mostra a conta a pagar que vence antes do dinheiro do órgão;
- a Torre lê o estágio Receber daqui (`andamento`).

Como no resto do financeiro, toda escrita grava um `Evento`.
"""

from __future__ import annotations

import datetime as dt
import logging
from decimal import Decimal

from django.db import transaction
from django.db.models import Q

from apps.empresas.models import Empresa
from apps.fornecedores.models import Fornecedor
from apps.licitacoes.models import DocumentoFinanceiro, Entrega, OportunidadeSalva
from apps.tenants.atual import tenant_atual

from . import gestao, servicos
from .models import ZERO, Categoria, Conta, ContaBancaria, ContaEmpenho, EntregaFinanceira, Evento, NotaFiscal
from .notas import NotaLida
from .previsao import prever

logger = logging.getLogger(__name__)
from .servicos import ErroFinanceiro, hoje

TIPO = DocumentoFinanceiro.Tipo
Tipo = NotaFiscal.Tipo

# Dias depois da emissão, por condição de pagamento do cadastro do fornecedor.
DIAS_DA_CONDICAO = {
    "a_vista": [0],
    "7_dias": [7],
    "14_28_dias": [14, 28],
    "30_dias": [30],
    "30_60_90_dias": [30, 60, 90],
}

NOTAS_DO_CAMINHO = {
    EntregaFinanceira.Caminho.NORMAL: [Tipo.FORNECEDOR, Tipo.VENDA, Tipo.FRETE],
    EntregaFinanceira.Caminho.TRIANGULACAO: [Tipo.FORNECEDOR, Tipo.REMESSA, Tipo.VENDA, Tipo.FRETE],
}


def _digitos(texto: str) -> str:
    return "".join(c for c in (texto or "") if c.isdigit())


# ---------- empenho ----------


def garantir_conta_empenho(doc: DocumentoFinanceiro) -> ContaEmpenho | None:
    """Empenho ligado a uma licitação e com valor ganha a conta a receber.
    Chamado pelo sinal de `DocumentoFinanceiro` (Portal, lançamento à mão,
    ligação manual) e pela tarefa diária."""

    if doc.tipo != TIPO.EMPENHO or not doc.oportunidade_id or not doc.valor or doc.valor <= 0:
        return None
    conta = ContaEmpenho.objects.filter(documento=doc).first()
    if conta is None:
        conta = ContaEmpenho.objects.create(
            tenant=tenant_atual(), documento=doc, oportunidade_id=doc.oportunidade_id, valor=doc.valor
        )
        # GEN-112, critério 2: a licitação ganha o centro de custo já aqui.
        gestao.centro_da_licitacao(conta.oportunidade, conta.tenant)
        return conta
    if conta.valor != doc.valor and doc.valor >= entregue(conta):
        conta.valor = doc.valor
        conta.save(update_fields=["valor"])
    return conta


def entregue(conta: ContaEmpenho) -> Decimal:
    """Soma das notas de venda das entregas (parcelas não canceladas)."""

    return sum(
        (
            e.conta_receber.valor
            for e in conta.entregas.select_related("conta_receber")
            if e.conta_receber_id and not e.conta_receber.cancelada_em
        ),
        ZERO,
    )


def a_entregar(conta: ContaEmpenho) -> Decimal:
    return max(conta.valor - entregue(conta), ZERO)


# ---------- entrega e previsão ----------


def _registrar(entrega: EntregaFinanceira, acao: str, usuario, *, motivo: str = "", **dados) -> None:
    servicos.registrar(
        entrega.tenant, acao, usuario, motivo=motivo, conta=entrega.conta_receber,
        dados={"entrega": entrega.pk, "empenho": entrega.conta_empenho.documento.numero, **dados},
    )


def nova_entrega(conta: ContaEmpenho, usuario, *, previsto_para: dt.date | None = None,
                 caminho: str = EntregaFinanceira.Caminho.NORMAL, observacao: str = "",
                 prazo_fornecedor: int | None = None) -> EntregaFinanceira:
    """Entrega prevista. Sem data de chegada: hoje + prazo de entrega do
    fornecedor (critério 13)."""

    if caminho not in EntregaFinanceira.Caminho.values:
        raise ErroFinanceiro("Caminho das notas inválido.")
    if a_entregar(conta) <= 0:
        raise ErroFinanceiro("Este empenho já foi todo entregue.")
    if previsto_para is None:
        previsto_para = hoje() + dt.timedelta(days=prazo_fornecedor or 0)
    entrega = EntregaFinanceira.objects.create(
        tenant=conta.tenant, conta_empenho=conta, previsto_para=previsto_para, caminho=caminho,
        observacao=observacao,
    )
    recalcular_previsao(entrega, usuario)
    _registrar(entrega, Evento.Acao.LANCOU, usuario, situacao="prevista", previsto_para=str(previsto_para))
    return entrega


def marcar_entregue(entrega: EntregaFinanceira, usuario, *, entregue_em: dt.date,
                    nota_entregue_em: dt.date | None = None, itens: list | None = None) -> EntregaFinanceira:
    """A mercadoria chegou. "Nota entregue ao órgão em" vem com a data da
    entrega. Cria também a `Entrega` da licitação (a lista que já existia)."""

    with transaction.atomic():
        entrega.situacao = EntregaFinanceira.Situacao.ENTREGUE
        entrega.entregue_em = entregue_em
        entrega.nota_entregue_em = nota_entregue_em or entregue_em
        if itens is not None:
            # GEN-112: quantidade de cada item do Cotador (tributos do lucro real).
            from .lucro import validar_itens

            entrega.itens = validar_itens(entrega.conta_empenho.oportunidade, itens)
        if entrega.entrega_id is None:
            venda = entrega.notas.filter(tipo=Tipo.VENDA).first()
            entrega.entrega = Entrega.objects.create(
                oportunidade_id=entrega.conta_empenho.oportunidade_id, data=entregue_em,
                nota_fiscal=venda.numero if venda else "", observacao="Lançada pelo financeiro.",
            )
        else:
            Entrega.objects.filter(pk=entrega.entrega_id).update(data=entregue_em)
        entrega.save()
        recalcular_previsao(entrega, usuario)
        _registrar(entrega, Evento.Acao.EDITOU, usuario, situacao="entregue", entregue_em=str(entregue_em),
                   nota_entregue_em=str(entrega.nota_entregue_em))
    return entrega


def _previsao_calculada(entrega: EntregaFinanceira) -> tuple[dt.date | None, str]:
    salva = entrega.conta_empenho.oportunidade
    Origem = EntregaFinanceira.Origem
    if entrega.liquidacao_id and entrega.liquidacao.data:
        return prever(salva, entrega.liquidacao.data, liquidada=True), Origem.LIQUIDACAO
    if entrega.situacao == EntregaFinanceira.Situacao.ENTREGUE:
        return prever(salva, entrega.nota_entregue_em), Origem.REAL
    return prever(salva, entrega.previsto_para), Origem.ESTIMADA


def recalcular_previsao(entrega: EntregaFinanceira, usuario=None) -> None:
    """A liquidação manda sempre (é o fato do órgão); fora isso, a data
    digitada à mão é mantida."""

    if entrega.previsao_origem == EntregaFinanceira.Origem.MANUAL and not entrega.liquidacao_id:
        _vencimento_da_parcela(entrega, usuario)
        _avisar_descasamentos(entrega)
        return
    data, origem = _previsao_calculada(entrega)
    if (data, origem) != (entrega.previsao, entrega.previsao_origem):
        entrega.previsao, entrega.previsao_origem = data, origem
        entrega.save(update_fields=["previsao", "previsao_origem"])
    _vencimento_da_parcela(entrega, usuario)
    _avisar_descasamentos(entrega)


def editar_previsao(entrega: EntregaFinanceira, usuario, data: dt.date | None, motivo: str = "") -> None:
    antes = entrega.previsao
    entrega.previsao, entrega.previsao_origem = data, EntregaFinanceira.Origem.MANUAL
    entrega.save(update_fields=["previsao", "previsao_origem"])
    _vencimento_da_parcela(entrega, usuario)
    _avisar_descasamentos(entrega)
    _registrar(entrega, Evento.Acao.EDITOU, usuario, motivo=motivo, previsao_antes=str(antes) if antes else None,
               previsao_depois=str(data) if data else None)


def _vencimento_da_parcela(entrega: EntregaFinanceira, usuario) -> None:
    """O vencimento da parcela é a previsão. Parcela paga não muda."""

    conta = entrega.conta_receber
    if conta is None or conta.vencimento == entrega.previsao or servicos.baixas_validas(conta).exists():
        return
    antes = conta.vencimento
    conta.vencimento = entrega.previsao
    conta.save(update_fields=["vencimento", "atualizada_em"])
    servicos.registrar(conta.tenant, Evento.Acao.EDITOU, usuario, conta=conta,
                       dados={"vencimento_antes": str(antes) if antes else None,
                              "vencimento_depois": str(conta.vencimento) if conta.vencimento else None,
                              "por": "previsão de recebimento"})


def recalcular_da_licitacao(salva: OportunidadeSalva, usuario=None) -> None:
    for entrega in EntregaFinanceira.objects.filter(conta_empenho__oportunidade=salva):
        recalcular_previsao(entrega, usuario)


# ---------- notas fiscais ----------


def _cnpjs_da_empresa(tenant) -> set[str]:
    return {_digitos(c) for c in Empresa.objects.filter(tenant=tenant).values_list("cnpj", flat=True) if c}


def _fornecedor_do_cnpj(cnpj: str) -> Fornecedor | None:
    return Fornecedor.objects.filter(cnpj=cnpj).first() if cnpj else None


def _rotulo(entrega: EntregaFinanceira) -> str:
    from apps.licitacoes.torre import rotulo_da_compra

    return rotulo_da_compra(entrega.conta_empenho.oportunidade)


def lancar_nota(conta: ContaEmpenho, usuario, *, tipo: str, nota: NotaLida,
                entrega: EntregaFinanceira | None = None, arquivo: str = "", nome_arquivo: str = "",
                fornecedor: Fornecedor | None = None) -> NotaFiscal:
    """Lança uma nota numa entrega do empenho. A do fornecedor sem entrega
    escolhida cria a entrega prevista (critério 13)."""

    if tipo not in Tipo.values:
        raise ErroFinanceiro("Tipo de nota inválido.")
    if tipo == Tipo.FRETE and nota.modelo == "nfe":
        raise ErroFinanceiro("A nota do frete é um CT-e, não uma NF-e.")
    if tipo != Tipo.FRETE and nota.modelo == "cte":
        raise ErroFinanceiro("CT-e é a nota do frete: escolha o tipo \"Frete\".")
    if not nota.numero or not nota.emitente_cnpj:
        raise ErroFinanceiro("Falta o número da nota ou o CNPJ do emitente.")
    if entrega is not None and entrega.conta_empenho_id != conta.pk:
        raise ErroFinanceiro("Esta entrega é de outro empenho.")
    if entrega is None and tipo != Tipo.FORNECEDOR:
        raise ErroFinanceiro("Escolha a entrega desta nota.")

    tenant = conta.tenant
    # Critério 5: a chave (XML) ou número + série + emitente (digitada).
    mesma = Q(emitente_cnpj=nota.emitente_cnpj, numero=nota.numero, serie=nota.serie)
    if nota.chave:
        mesma |= Q(chave=nota.chave)
    if NotaFiscal.objects.filter(tenant=tenant).filter(mesma).exists():
        raise ErroFinanceiro(f"A nota {nota.numero} deste emitente já foi lançada.")

    da_empresa = _cnpjs_da_empresa(tenant)
    if da_empresa and nota.modelo == "nfe":
        if tipo == Tipo.VENDA and nota.emitente_cnpj not in da_empresa:
            raise ErroFinanceiro("A nota de venda precisa ser emitida pela empresa (o CNPJ do emitente não é dela).")
        if tipo == Tipo.FORNECEDOR and nota.destinatario_cnpj not in da_empresa:
            raise ErroFinanceiro("Esta nota é de outra empresa: o destinatário não é a empresa.")

    fornecedor = fornecedor or (_fornecedor_do_cnpj(nota.emitente_cnpj) if tipo == Tipo.FORNECEDOR else None)

    with transaction.atomic():
        if entrega is None:
            entrega = nova_entrega(conta, usuario, prazo_fornecedor=fornecedor.prazo_entrega_dias if fornecedor else None)
        if tipo == Tipo.VENDA:
            if entrega.conta_receber_id:
                raise ErroFinanceiro("Esta entrega já tem a nota de venda.")
            saldo = a_entregar(conta)
            if nota.valor > saldo:
                raise ErroFinanceiro(f"A nota passa do saldo a entregar do empenho (R$ {saldo}).")

        registro = NotaFiscal.objects.create(
            tenant=tenant, entrega=entrega, tipo=tipo, modelo=nota.modelo if nota.chave else "digitada",
            chave=nota.chave, numero=nota.numero, serie=nota.serie, emitente_cnpj=nota.emitente_cnpj,
            emitente_nome=nota.emitente_nome, destinatario_cnpj=nota.destinatario_cnpj, valor=nota.valor,
            emissao=nota.emissao, fornecedor=fornecedor, arquivo=arquivo, nome_arquivo=nome_arquivo,
            criada_por=servicos._usuario_valido(usuario),
        )
        if tipo in (Tipo.FORNECEDOR, Tipo.FRETE):
            _contas_a_pagar(registro, entrega, usuario, nota)
        elif tipo == Tipo.VENDA:
            entrega.conta_receber = Conta.objects.create(
                tenant=tenant, natureza=Conta.Natureza.RECEBER, valor=nota.valor, vencimento=entrega.previsao,
                categoria=gestao.categoria_do_papel(tenant, Categoria.Papel.VENDA),
                centro_custo=gestao.centro_da_licitacao(conta.oportunidade, tenant),
                descricao=f"Empenho {conta.documento.numero} · NF {nota.numero} · {_rotulo(entrega)}"[:255],
                criada_por=servicos._usuario_valido(usuario),
            )
            entrega.save(update_fields=["conta_receber"])
            servicos.registrar(tenant, Evento.Acao.LANCOU, usuario, conta=entrega.conta_receber,
                               dados={**servicos._retrato(entrega.conta_receber), "nota": registro.pk})
            if entrega.entrega_id:
                Entrega.objects.filter(pk=entrega.entrega_id, nota_fiscal="").update(nota_fiscal=nota.numero)
            recalcular_previsao(entrega, usuario)
    if registro.entrega_id:
        _avisar_descasamentos(registro.entrega)
    return registro


def _avisar_descasamentos(entrega: EntregaFinanceira) -> None:
    """GEN-111, critério 9: o descasamento vai ao sino e ao Telegram quando
    surge ou muda (a chave do aviso leva as duas datas)."""

    from . import avisos

    try:
        avisos.descasamentos(entrega)
    except Exception:  # o aviso nunca derruba o lançamento
        logger.exception("Financeiro: falha ao avisar descasamento da entrega %s", entrega.pk)


def _vencimentos(nota: NotaLida, fornecedor: Fornecedor | None) -> list[tuple[dt.date | None, Decimal]]:
    """Da nota (duplicatas); senão da condição do cadastro do fornecedor;
    senão "data a confirmar" (critério 4)."""

    if nota.vencimentos:
        return nota.vencimentos
    dias = DIAS_DA_CONDICAO.get(fornecedor.condicao_pagamento) if fornecedor else None
    if not dias:
        return [(None, nota.valor)]
    partes = servicos._dividir(nota.valor, len(dias))
    return [(nota.emissao + dt.timedelta(days=d), v) for d, v in zip(dias, partes)]


def _contas_a_pagar(registro: NotaFiscal, entrega: EntregaFinanceira, usuario, nota: NotaLida) -> list[Conta]:
    vencimentos = _vencimentos(nota, registro.fornecedor)
    rotulo = "Frete" if registro.tipo == Tipo.FRETE else "NF"
    base = f"{rotulo} {nota.numero} · {nota.emitente_nome or nota.emitente_cnpj} · {_rotulo(entrega)}"
    papel = Categoria.Papel.FRETE if registro.tipo == Tipo.FRETE else Categoria.Papel.PRODUTO
    categoria = gestao.categoria_do_papel(registro.tenant, papel)
    centro = gestao.centro_da_licitacao(entrega.conta_empenho.oportunidade, registro.tenant)
    contas, grupo = [], None
    for numero, (vencimento, valor) in enumerate(vencimentos, start=1):
        conta = Conta(
            tenant=registro.tenant, natureza=Conta.Natureza.PAGAR, valor=valor, vencimento=vencimento, nota=registro,
            fornecedor=registro.fornecedor, categoria=categoria, centro_custo=centro,
            descricao=(base if len(vencimentos) == 1 else f"{base} ({numero}/{len(vencimentos)})")[:255],
            parcela=numero, parcelas=len(vencimentos), criada_por=servicos._usuario_valido(usuario),
        )
        if grupo:
            conta.grupo = grupo
        conta.save()
        grupo = conta.grupo
        servicos.registrar(registro.tenant, Evento.Acao.LANCOU, usuario, conta=conta,
                           dados={**servicos._retrato(conta), "nota": registro.pk})
        contas.append(conta)
    return contas


def notas_que_faltam(entrega: EntregaFinanceira) -> list[str]:
    """Critério 6: quais notas do caminho ainda não foram lançadas."""

    tem = set(entrega.notas.values_list("tipo", flat=True))
    return [t for t in NOTAS_DO_CAMINHO[entrega.caminho] if t not in tem]


# ---------- casamento pagar × receber ----------


def descasamentos(entrega: EntregaFinanceira) -> list[dict]:
    """Critério 10: conta a pagar desta entrega que vence antes da previsão
    de recebimento, com os dias de diferença. Calculado na hora: muda
    sozinho quando qualquer data muda."""

    if entrega.previsao is None:
        return []
    alertas = []
    for conta in Conta.objects.filter(nota__entrega=entrega, cancelada_em__isnull=True).order_by("vencimento"):
        if conta.vencimento and conta.vencimento < entrega.previsao and servicos.em_aberto(conta) > 0:
            alertas.append({
                "conta": conta.pk,
                "descricao": conta.descricao,
                "vencimento": str(conta.vencimento),
                "valor": str(conta.valor),
                "previsao": str(entrega.previsao),
                "dias": (entrega.previsao - conta.vencimento).days,
            })
    return alertas


# ---------- Portal da Transparência ----------


def _campo(doc: DocumentoFinanceiro) -> str | None:
    return {TIPO.LIQUIDACAO: "liquidacao", TIPO.PAGAMENTO: "pagamento"}.get(doc.tipo)


def ja_ligado(doc: DocumentoFinanceiro) -> bool:
    campo = _campo(doc)
    return bool(campo) and EntregaFinanceira.objects.filter(**{campo: doc}).exists()


def ligar_documento(doc: DocumentoFinanceiro) -> EntregaFinanceira | None:
    """Liquidação ou pagamento ligado à parcela de mesmo valor na mesma
    licitação (critérios 8 e 9). Sem par único: fica "a ligar"."""

    campo = _campo(doc)
    if not campo or not doc.oportunidade_id or not doc.valor or ja_ligado(doc):
        return None
    candidatas = [
        e
        for e in EntregaFinanceira.objects.filter(
            conta_empenho__oportunidade_id=doc.oportunidade_id, **{f"{campo}__isnull": True}
        ).select_related("conta_receber")
        if e.conta_receber_id and e.conta_receber.valor == doc.valor and not e.conta_receber.cancelada_em
    ]
    if len(candidatas) != 1:
        return None
    return aplicar_documento(candidatas[0], doc, None)


def aplicar_documento(entrega: EntregaFinanceira, doc: DocumentoFinanceiro, usuario) -> EntregaFinanceira:
    campo = _campo(doc)
    if campo is None:
        raise ErroFinanceiro("Só liquidação e pagamento são ligados a uma entrega.")
    if doc.oportunidade_id != entrega.conta_empenho.oportunidade_id:
        raise ErroFinanceiro("Este documento é de outra licitação.")
    if getattr(entrega, f"{campo}_id"):
        raise ErroFinanceiro("Esta entrega já tem este documento ligado.")
    with transaction.atomic():
        setattr(entrega, campo, doc)
        entrega.save(update_fields=[campo])
        _registrar(entrega, Evento.Acao.EDITOU, usuario, ligado=campo, documento=doc.numero,
                   valor=str(doc.valor) if doc.valor is not None else None)
        if campo == "liquidacao":
            recalcular_previsao(entrega, usuario)
        else:
            baixar_pagamento_do_orgao(entrega, usuario)
    return entrega


def banco_dos_orgaos(tenant) -> ContaBancaria | None:
    return ContaBancaria.objects.do_tenant(tenant).filter(recebe_dos_orgaos=True, ativa=True).first()


def baixar_pagamento_do_orgao(entrega: EntregaFinanceira, usuario, banco: ContaBancaria | None = None):
    """Baixa a parcela paga pelo órgão na conta padrão (decisão de
    19/12/2026). Sem conta padrão: fica "falta confirmar o banco"."""

    conta = entrega.conta_receber
    banco = banco or banco_dos_orgaos(entrega.tenant)
    if conta is None or banco is None or not entrega.pagamento_id:
        return None
    aberto = servicos.em_aberto(conta)
    if aberto <= 0:
        return None
    valor = min(aberto, entrega.pagamento.valor or aberto)
    # GEN-112: o órgão pagou menos que a nota → a diferença é o retido. Não
    # abate: fica em aberto, e o sino avisa (decisão de 19/12/2026).
    return servicos.baixar(conta, usuario, conta_bancaria=banco, data=entrega.pagamento.data or hoje(), valor=valor,
                           valor_retido=aberto - valor)


def falta_banco(entrega: EntregaFinanceira) -> bool:
    return bool(entrega.pagamento_id and entrega.conta_receber_id and servicos.em_aberto(entrega.conta_receber) > 0)


def a_ligar():
    """Liquidações e pagamentos de licitações com empenho no financeiro que
    não acharam a parcela sozinhos."""

    ligados = set(
        EntregaFinanceira.objects.exclude(liquidacao=None).values_list("liquidacao_id", flat=True)
    ) | set(EntregaFinanceira.objects.exclude(pagamento=None).values_list("pagamento_id", flat=True))
    return (
        DocumentoFinanceiro.objects.filter(
            tipo__in=[TIPO.LIQUIDACAO, TIPO.PAGAMENTO], oportunidade__contas_empenho__isnull=False
        )
        .exclude(pk__in=ligados)
        .distinct()
        .select_related("oportunidade")
        .order_by("-data", "-pk")
    )


def manter(referencia: dt.date | None = None) -> dict:
    """Parte da tarefa diária: empenho sem conta ganha a conta, documento do
    Portal solto tenta achar a parcela, e as previsões são recalculadas."""

    resumo = {"contas": 0, "ligados": 0}
    for doc in DocumentoFinanceiro.objects.filter(tipo=TIPO.EMPENHO, oportunidade__isnull=False,
                                                   conta_financeira__isnull=True):
        resumo["contas"] += int(garantir_conta_empenho(doc) is not None)
    for doc in list(a_ligar()):
        resumo["ligados"] += int(ligar_documento(doc) is not None)
    for entrega in EntregaFinanceira.objects.filter(pagamento__isnull=False):
        if falta_banco(entrega):
            baixar_pagamento_do_orgao(entrega, None)
    # Entregas migradas (sem previsão calculada ainda).
    for entrega in EntregaFinanceira.objects.filter(previsao_origem=""):
        recalcular_previsao(entrega)
    return resumo


# ---------- Torre ----------


def andamento(salva: OportunidadeSalva, referencia: dt.date | None = None) -> dict | None:
    """O estágio Receber pela régua do financeiro (critério 11, ADR-007).

    Recebido só com todos os empenhos entregues e pagos **e** a ata vencida
    ou sem saldo. Ata sem data de vigência e sem valor não segura.
    `None` = licitação sem empenho no financeiro (a Torre usa a regra antiga).
    """

    referencia = referencia or hoje()
    contas = list(salva.contas_empenho.all())
    if not contas:
        return None
    entregas = [e for c in contas for e in c.entregas.all()]
    entregues = [e for e in entregas if e.situacao == EntregaFinanceira.Situacao.ENTREGUE]
    pagas = [e for e in entregues if e.pagamento_id]
    liquidadas = [e for e in entregues if e.liquidacao_id or e.pagamento_id]
    falta_entregar = sum((a_entregar(c) for c in contas), ZERO)

    atas = [d for d in salva.documentos_financeiros.all() if d.tipo == TIPO.ATA]
    valores_ata = [d.valor for d in atas if d.valor is not None]
    saldo_ata = (sum(valores_ata, ZERO) - sum((c.valor for c in contas), ZERO)) if valores_ata else None
    vigentes = [d for d in atas if d.vigente_ate and d.vigente_ate >= referencia]
    ata_aberta = bool(vigentes) and (saldo_ata is None or saldo_ata > 0)
    if saldo_ata is not None and saldo_ata > 0 and not any(d.vigente_ate for d in atas):
        ata_aberta = True

    todos_pagos = bool(entregues) and falta_entregar == 0 and len(pagas) == len(entregas)
    if todos_pagos and not ata_aberta:
        etapa = "recebido"
    elif liquidadas:
        etapa = "liquidado"
    elif entregues:
        etapa = "entrega"
    else:
        etapa = "empenho"
    return {
        "etapa": etapa,
        "empenhos": len(contas),
        "entregas": len(entregas),
        "entregas_pagas": len(pagas),
        "a_entregar": str(falta_entregar),
        "saldo_ata": str(saldo_ata) if saldo_ata is not None else None,
        "ata_aberta": ata_aberta,
        "todos_pagos": todos_pagos,
    }


# ---------- calendário: o que falta entregar ----------


def a_entregar_sem_data(tenant) -> list[dict]:
    """Decisão de 19/12/2026: o saldo a entregar dos empenhos aparece em
    "Data a confirmar" no calendário, fora do saldo previsto."""

    linhas = []
    for conta in ContaEmpenho.objects.do_tenant(tenant).select_related("documento", "oportunidade"):
        saldo = a_entregar(conta)
        if saldo > 0:
            linhas.append({
                "id": None,
                "empenho": conta.pk,
                "oportunidade": conta.oportunidade_id,
                "descricao": f"A entregar · empenho {conta.documento.numero} · {conta.oportunidade.orgao_nome}"[:255],
                "natureza": Conta.Natureza.RECEBER,
                "valor": str(saldo),
                "em_aberto": str(saldo),
                "vencimento": None,
                "situacao": "a_entregar",
                "situacao_rotulo": "A entregar",
            })
    return linhas
