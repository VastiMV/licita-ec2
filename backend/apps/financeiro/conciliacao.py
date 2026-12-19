"""Conciliação bancária pelo extrato OFX (GEN-113, spec financeiro-relatorios,
ADR-006).

Regras:

- O movimento é identificado pelo código único do OFX (`FITID`): importar o
  mesmo arquivo de novo não duplica nada.
- A conta bancária é identificada pelo número da conta no arquivo (só os
  dígitos). Conta não cadastrada: o arquivo é recusado, com o motivo.
- Casamento automático: mesmo valor, mesmo sentido e data com até 2 dias de
  diferença de **uma única** baixa (ou transferência) da mesma conta
  bancária. Mais de uma: a equipe escolhe.
- Conta ainda em aberto com o mesmo valor e vencimento até 2 dias aparece
  como **sugestão de baixa**: um clique dá baixa com a data e o valor do
  banco e já concilia. Nunca dá baixa sozinho. *Decisão da operação,
  19/12/2026.*
- Sem nada no Licita: a equipe cria a conta a partir do movimento.
- Desfazer um casamento fica no histórico.
"""

from __future__ import annotations

import datetime as dt
import io
import re
import zoneinfo
from decimal import Decimal

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import (
    ZERO,
    Baixa,
    Conta,
    ContaBancaria,
    Evento,
    ImportacaoOfx,
    MovimentoBanco,
    Transferencia,
)
from .servicos import (
    ErroFinanceiro,
    _motivo_obrigatorio,
    _usuario_valido,
    baixar,
    em_aberto,
    lancar_conta,
    registrar,
    saldo,
)

JANELA_DIAS = 2
TAMANHO_MAXIMO = 5 * 1024 * 1024  # 5 MB: um extrato de anos cabe folgado.
_FUSO = zoneinfo.ZoneInfo("America/Sao_Paulo")


def so_digitos(texto: str | None) -> str:
    return re.sub(r"\D", "", texto or "")


# ---------------------------------------------------------------------------
# Leitura do arquivo
# ---------------------------------------------------------------------------


def _data(valor) -> dt.date | None:
    if valor is None:
        return None
    if isinstance(valor, dt.datetime):
        # Data sem hora ("20260311") chega como meia-noite UTC: é o próprio
        # dia. Com hora e fuso ("...120000[-3:BRT]"), vale o dia em Brasília.
        sem_hora = valor.time() == dt.time(0) and valor.utcoffset() in (None, dt.timedelta(0))
        if valor.tzinfo is not None and not sem_hora:
            valor = valor.astimezone(_FUSO)
        return valor.date()
    return valor


def ler_ofx(conteudo: bytes) -> dict:
    """Lê o OFX com a `ofxtools` (formato antigo SGML e o novo XML). Devolve
    número da conta, período, saldo e os movimentos. Formato errado vira
    `ErroFinanceiro` com o motivo."""

    from ofxtools.Parser import OFXTree

    if not conteudo:
        raise ErroFinanceiro("O arquivo está vazio.")
    if len(conteudo) > TAMANHO_MAXIMO:
        raise ErroFinanceiro("O arquivo passa de 5 MB. Exporte um período menor do banco.")
    if b"<OFX>" not in conteudo.upper() and b"OFXHEADER" not in conteudo.upper():
        raise ErroFinanceiro("Este arquivo não é um extrato OFX. No banco, exporte o extrato em OFX.")
    try:
        arvore = OFXTree()
        arvore.parse(io.BytesIO(conteudo))
        ofx = arvore.convert()
    except Exception as erro:  # a ofxtools levanta vários tipos
        raise ErroFinanceiro(f"Não foi possível ler o OFX: o arquivo está fora do padrão ({type(erro).__name__}).")

    extratos = [s for s in (ofx.statements or []) if hasattr(s, "account") and hasattr(s.account, "acctid")]
    if not extratos:
        raise ErroFinanceiro("O OFX não tem extrato de conta corrente.")
    if len(extratos) > 1:
        raise ErroFinanceiro("O OFX tem mais de uma conta. Exporte uma conta por arquivo.")
    extrato = extratos[0]
    lista = extrato.banktranlist
    movimentos = []
    for item in extrato.transactions or []:
        if item.trnamt is None or not item.fitid:
            continue
        descricao = " · ".join(p for p in (item.name, item.memo) if p)
        movimentos.append({
            "fitid": str(item.fitid).strip()[:255],
            "data": _data(item.dtposted),
            "valor": Decimal(item.trnamt).quantize(Decimal("0.01")),
            "descricao": descricao[:255],
            "tipo": (item.trntype or "")[:20],
        })
    saldo_info = getattr(extrato, "ledgerbal", None)
    return {
        "numero_conta": so_digitos(extrato.account.acctid),
        "inicio": _data(getattr(lista, "dtstart", None)) if lista is not None else None,
        "fim": _data(getattr(lista, "dtend", None)) if lista is not None else None,
        "saldo": Decimal(saldo_info.balamt).quantize(Decimal("0.01")) if saldo_info is not None else None,
        "data_saldo": _data(saldo_info.dtasof) if saldo_info is not None else None,
        "movimentos": movimentos,
    }


# ---------------------------------------------------------------------------
# Importar
# ---------------------------------------------------------------------------


def importar(tenant, usuario, conteudo: bytes, nome_arquivo: str = "") -> ImportacaoOfx:
    """Importa o extrato e já casa o que for automático (critérios 1 a 3)."""

    lido = ler_ofx(conteudo)
    numero = lido["numero_conta"]
    if not numero:
        raise ErroFinanceiro("O OFX não traz o número da conta.")
    conta_bancaria = ContaBancaria.objects.filter(tenant=tenant, numero_conta=numero).first()
    if conta_bancaria is None:
        raise ErroFinanceiro(
            f"A conta {numero} do arquivo não está cadastrada. Em Contas bancárias, "
            "preencha o número da conta igual ao do extrato e importe de novo."
        )
    if not conta_bancaria.ativa:
        raise ErroFinanceiro(f"A conta bancária \"{conta_bancaria.nome}\" está desativada.")

    with transaction.atomic():
        existentes = set(
            MovimentoBanco.objects.filter(conta_bancaria=conta_bancaria).values_list("fitid", flat=True)
        )
        importacao = ImportacaoOfx.objects.create(
            tenant=tenant, conta_bancaria=conta_bancaria, nome_arquivo=(nome_arquivo or "")[:255],
            inicio=lido["inicio"], fim=lido["fim"], saldo_banco=lido["saldo"], data_saldo=lido["data_saldo"],
            importada_por=_usuario_valido(usuario),
        )
        novos = []
        repetidos = 0
        for m in lido["movimentos"]:
            if m["fitid"] in existentes or m["data"] is None or not m["valor"]:
                repetidos += m["fitid"] in existentes
                continue
            existentes.add(m["fitid"])
            novos.append(MovimentoBanco.objects.create(
                tenant=tenant, conta_bancaria=conta_bancaria, importacao=importacao, **m
            ))
        importacao.novos = len(novos)
        importacao.repetidos = repetidos
        importacao.save(update_fields=["novos", "repetidos"])
        registrar(tenant, Evento.Acao.IMPORTOU_OFX, usuario, conta_bancaria=conta_bancaria,
                  dados={"importacao": importacao.pk, "novos": len(novos), "repetidos": repetidos})
        for movimento in novos:
            casar_sozinho(movimento)
    return importacao


# ---------------------------------------------------------------------------
# Candidatos e casamento
# ---------------------------------------------------------------------------


def _natureza(movimento: MovimentoBanco) -> str:
    return Conta.Natureza.RECEBER if movimento.valor > 0 else Conta.Natureza.PAGAR


def _janela(movimento: MovimentoBanco) -> tuple[dt.date, dt.date]:
    return (movimento.data - dt.timedelta(days=JANELA_DIAS), movimento.data + dt.timedelta(days=JANELA_DIAS))


def baixas_possiveis(movimento: MovimentoBanco, *, janela: bool = True) -> list[Baixa]:
    """Baixas válidas da mesma conta bancária, mesmo sentido e mesmo valor
    movimentado, ainda sem movimento do banco."""

    qs = (
        Baixa.objects.filter(
            conta_bancaria=movimento.conta_bancaria, desfeita_em__isnull=True,
            conta__cancelada_em__isnull=True, conta__natureza=_natureza(movimento),
            movimento_banco__isnull=True,
        )
        .select_related("conta")
        .order_by("data", "id")
    )
    if janela:
        inicio, fim = _janela(movimento)
        qs = qs.filter(data__range=(inicio, fim))
    alvo = abs(movimento.valor)
    return [b for b in qs if b.movimento == alvo]


def transferencias_possiveis(movimento: MovimentoBanco, *, janela: bool = True) -> list[Transferencia]:
    alvo = abs(movimento.valor)
    lado = Q(destino=movimento.conta_bancaria) if movimento.valor > 0 else Q(origem=movimento.conta_bancaria)
    qs = Transferencia.objects.filter(lado, desfeita_em__isnull=True, valor=alvo).exclude(
        movimentos_banco__conta_bancaria=movimento.conta_bancaria
    )
    if janela:
        qs = qs.filter(data__range=_janela(movimento))
    return list(qs.order_by("data", "id"))


def contas_em_aberto_possiveis(movimento: MovimentoBanco) -> list[Conta]:
    """Sugestão de baixa: conta em aberto com o mesmo valor em aberto e
    vencimento até 2 dias do movimento."""

    qs = Conta.objects.filter(
        tenant=movimento.tenant, natureza=_natureza(movimento), cancelada_em__isnull=True,
        vencimento__range=_janela(movimento),
    ).order_by("vencimento", "id")
    alvo = abs(movimento.valor)
    return [c for c in qs if em_aberto(c) == alvo]


def casar_sozinho(movimento: MovimentoBanco) -> bool:
    """Critério 3: com exatamente uma baixa ou transferência possível, casa."""

    if movimento.conciliado:
        return False
    baixas = baixas_possiveis(movimento)
    transferencias = transferencias_possiveis(movimento)
    if len(baixas) + len(transferencias) != 1:
        return False
    # Outro movimento pendente que também serve para o mesmo pagamento: a
    # equipe escolhe (dois boletos iguais no mesmo dia, por exemplo).
    rivais = MovimentoBanco.objects.filter(
        conta_bancaria=movimento.conta_bancaria, valor=movimento.valor, baixa__isnull=True,
        transferencia__isnull=True, data__range=_janela(movimento),
    ).exclude(pk=movimento.pk)
    if rivais.exists():
        return False
    _casar(movimento, None, baixa=baixas[0] if baixas else None,
           transferencia=transferencias[0] if transferencias else None, automatico=True)
    return True


def _casar(movimento: MovimentoBanco, usuario, *, baixa: Baixa | None = None,
           transferencia: Transferencia | None = None, automatico: bool = False) -> MovimentoBanco:
    movimento.baixa = baixa
    movimento.transferencia = transferencia
    movimento.automatico = automatico
    movimento.casado_por = _usuario_valido(usuario)
    movimento.casado_em = timezone.now()
    movimento.save(update_fields=["baixa", "transferencia", "automatico", "casado_por", "casado_em"])
    registrar(movimento.tenant, Evento.Acao.CONCILIOU, usuario, conta_bancaria=movimento.conta_bancaria,
              conta=baixa.conta if baixa else None, transferencia=transferencia,
              dados={"movimento": movimento.pk, "data": str(movimento.data), "valor": str(movimento.valor),
                     "baixa": baixa.pk if baixa else None, "automatico": automatico})
    return movimento


def _travar(movimento: MovimentoBanco) -> MovimentoBanco:
    movimento = MovimentoBanco.objects.select_for_update().get(pk=movimento.pk)
    if movimento.conciliado:
        raise ErroFinanceiro("Este movimento já está conciliado. Desfaça antes de casar de novo.")
    return movimento


def casar(movimento: MovimentoBanco, usuario, *, baixa: Baixa | None = None,
          transferencia: Transferencia | None = None) -> MovimentoBanco:
    """Critério 4: a equipe escolhe. Vale qualquer baixa ou transferência da
    mesma conta bancária com o mesmo valor e sentido, ainda sem movimento
    (a data pode ser diferente: quem escolhe é a pessoa)."""

    if (baixa is None) == (transferencia is None):
        raise ErroFinanceiro("Escolha um pagamento ou uma transferência.")
    with transaction.atomic():
        movimento = _travar(movimento)
        if baixa is not None and baixa.pk not in {b.pk for b in baixas_possiveis(movimento, janela=False)}:
            raise ErroFinanceiro("Este pagamento não bate com o movimento (conta bancária, valor ou sentido).")
        if transferencia is not None and transferencia.pk not in {
            t.pk for t in transferencias_possiveis(movimento, janela=False)
        }:
            raise ErroFinanceiro("Esta transferência não bate com o movimento (conta, valor ou sentido).")
        return _casar(movimento, usuario, baixa=baixa, transferencia=transferencia)


def baixar_e_casar(movimento: MovimentoBanco, usuario, conta: Conta) -> MovimentoBanco:
    """Sugestão de baixa aceita: dá baixa na conta em aberto com a data e o
    valor do banco e concilia. O dinheiro já saiu: não passa pela conferência
    de boleto e PIX (GEN-111), que protege o pagamento antes de ele ser feito."""

    if conta.tenant_id != movimento.tenant_id or conta.natureza != _natureza(movimento):
        raise ErroFinanceiro("Esta conta não bate com o sentido do movimento.")
    with transaction.atomic():
        movimento = _travar(movimento)
        valor = abs(movimento.valor)
        if em_aberto(conta) != valor:
            raise ErroFinanceiro("O valor em aberto da conta é diferente do movimento.")
        baixa = baixar(conta, usuario, conta_bancaria=movimento.conta_bancaria, data=movimento.data, valor=valor)
        return _casar(movimento, usuario, baixa=baixa)


def criar_conta(movimento: MovimentoBanco, usuario, *, descricao: str, categoria, centro_custo=None,
                fornecedor=None) -> MovimentoBanco:
    """Critério 5: movimento sem conta no Licita vira conta já paga (ou
    recebida) e conciliada."""

    descricao = (descricao or "").strip() or movimento.descricao or "Movimento do banco"
    with transaction.atomic():
        movimento = _travar(movimento)
        valor = abs(movimento.valor)
        [conta] = lancar_conta(
            movimento.tenant, usuario, natureza=_natureza(movimento), descricao=descricao[:255], valor=valor,
            vencimento=movimento.data, fornecedor=fornecedor, categoria=categoria, centro_custo=centro_custo,
            observacao="Criada a partir do extrato do banco.",
        )
        baixa = baixar(conta, usuario, conta_bancaria=movimento.conta_bancaria, data=movimento.data, valor=valor)
        return _casar(movimento, usuario, baixa=baixa)


def desfazer(movimento: MovimentoBanco, usuario, motivo: str) -> MovimentoBanco:
    """Desfaz o casamento. O pagamento continua; só deixa de estar
    conciliado. Fica no histórico."""

    motivo = _motivo_obrigatorio(motivo)
    with transaction.atomic():
        movimento = MovimentoBanco.objects.select_for_update().get(pk=movimento.pk)
        if not movimento.conciliado:
            raise ErroFinanceiro("Este movimento não está conciliado.")
        baixa, transferencia = movimento.baixa, movimento.transferencia
        movimento.baixa = None
        movimento.transferencia = None
        movimento.automatico = False
        movimento.casado_por = None
        movimento.casado_em = None
        movimento.save(update_fields=["baixa", "transferencia", "automatico", "casado_por", "casado_em"])
        registrar(movimento.tenant, Evento.Acao.DESFEZ_CONCILIACAO, usuario, motivo=motivo,
                  conta_bancaria=movimento.conta_bancaria, conta=baixa.conta if baixa else None,
                  transferencia=transferencia,
                  dados={"movimento": movimento.pk, "baixa": baixa.pk if baixa else None})
    return movimento


# ---------------------------------------------------------------------------
# Resumo da tela (critério 6)
# ---------------------------------------------------------------------------


def resumo(conta_bancaria: ContaBancaria) -> dict:
    """Conciliados, pendentes e a diferença entre o saldo do banco (último
    extrato importado) e o saldo do Licita na mesma data."""

    movimentos = MovimentoBanco.objects.filter(conta_bancaria=conta_bancaria)
    ultima = (
        ImportacaoOfx.objects.filter(conta_bancaria=conta_bancaria, saldo_banco__isnull=False,
                                     data_saldo__isnull=False)
        .order_by("-data_saldo", "-importada_em")
        .first()
    )
    saldo_banco = ultima.saldo_banco if ultima else None
    data_saldo = ultima.data_saldo if ultima else None
    saldo_licita = saldo(conta_bancaria, ate=data_saldo) if data_saldo else saldo(conta_bancaria)
    return {
        "conta_bancaria": {"id": conta_bancaria.pk, "nome": conta_bancaria.nome},
        "conciliados": movimentos.filter(Q(baixa__isnull=False) | Q(transferencia__isnull=False)).count(),
        "pendentes": movimentos.filter(baixa__isnull=True, transferencia__isnull=True).count(),
        "saldo_banco": saldo_banco,
        "data_saldo": data_saldo,
        "saldo_licita": saldo_licita,
        "diferenca": (saldo_banco - saldo_licita) if saldo_banco is not None else None,
        "ultima_importacao": ultima.importada_em if ultima else None,
    }


def opcoes(movimento: MovimentoBanco) -> dict:
    """O que a tela mostra para um movimento pendente."""

    if movimento.conciliado:
        return {"baixas": [], "transferencias": [], "contas_em_aberto": []}
    return {
        "baixas": baixas_possiveis(movimento),
        "transferencias": transferencias_possiveis(movimento),
        "contas_em_aberto": contas_em_aberto_possiveis(movimento),
    }


__all__ = [
    "ZERO", "importar", "ler_ofx", "casar", "casar_sozinho", "baixar_e_casar", "criar_conta", "desfazer",
    "resumo", "opcoes", "baixas_possiveis", "transferencias_possiveis", "contas_em_aberto_possiveis",
]
