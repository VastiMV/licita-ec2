"""Conferência antes de pagar por boleto ou PIX (GEN-111, spec
financeiro-seguranca).

Caso que motiva: o PDF do boleto mostrava o nome do fornecedor, mas um vírus
trocou o código de barras; o banco mostrou outra empresa como favorecida
(prejuízo de R$ 3.800,00). **O PDF não prova nada: só o favorecido que o
banco mostra prova.**

Decisões da operação (19/12/2026):
- A conta a pagar tem o campo "fornecedor" (vem da nota). Boleto bancário e
  PIX sem fornecedor não pagam: a pessoa escolhe o fornecedor antes.
  Boleto de concessionária (água, luz) dispensa a comparação.
- A conferência do favorecido vale para **boleto e PIX**. Outras formas
  (transferência, dinheiro, débito) pagam como antes.

Resultado de uma conferência:
- **bloqueada**: o favorecido não é o fornecedor. Nenhum motivo libera.
- **divergente**: valor, vencimento ou banco do boleto diferentes. Só segue
  com motivo escrito, que vai para o histórico.
- **liberada**: pode pagar (uma vez).
"""

from __future__ import annotations

import datetime as dt
import re
import unicodedata

from django.db import transaction
from django.db.models import Q

from . import avisos, servicos
from .boleto import Boleto, BoletoInvalido, ler
from .models import Baixa, ConferenciaPagamento, Conta, Evento
from .servicos import ErroFinanceiro

SUFIXOS = {"LTDA", "ME", "EPP"}
MINIMO_VISIVEL = 4  # dígitos do CNPJ que o banco precisa mostrar
MINIMO_TRUNCADO = 10  # letras para aceitar nome cortado pelo banco


def normalizar_nome(nome: str) -> str:
    """Sem acento, sem pontuação, sem LTDA, ME, EPP; maiúsculas."""

    sem_acento = unicodedata.normalize("NFKD", nome or "").encode("ascii", "ignore").decode()
    palavras = re.sub(r"[^A-Za-z0-9]+", " ", sem_acento).upper().split()
    return " ".join(p for p in palavras if p not in SUFIXOS)


def nome_confere(digitado: str, fornecedor) -> bool:
    """Igual à razão social ou ao nome fantasia. O banco às vezes corta o
    nome: vale o começo da razão social, com pelo menos 10 letras."""

    nome = normalizar_nome(digitado)
    if not nome:
        return False
    cadastro = [normalizar_nome(fornecedor.nome), normalizar_nome(fornecedor.fantasia)]
    if nome in cadastro:
        return True
    razao = cadastro[0]
    return len(nome.replace(" ", "")) >= MINIMO_TRUNCADO and razao.startswith(nome)


def documento_confere(digitado: str, cadastro: str) -> bool:
    """CNPJ (ou CPF) com `*` nos dígitos que o banco esconde. Os visíveis
    precisam bater, na mesma posição."""

    mostrado = re.sub(r"[^0-9*]", "", digitado or "")
    certo = re.sub(r"\D", "", cadastro or "")
    if not certo:
        raise ErroFinanceiro("O fornecedor está sem CNPJ no cadastro. Complete o cadastro antes de pagar.")
    visiveis = [i for i, c in enumerate(mostrado) if c != "*"]
    if len(visiveis) < MINIMO_VISIVEL:
        raise ErroFinanceiro("Digite o CNPJ como o banco mostra: os números que aparecem precisam estar lá.")
    if len(mostrado) != len(certo):
        return False
    return all(mostrado[i] == certo[i] for i in visiveis)


def fornecedor_da_conta(conta: Conta):
    if conta.fornecedor_id:
        return conta.fornecedor
    if conta.nota_id and conta.nota.fornecedor_id:
        return conta.nota.fornecedor
    return None


def sugestao_pix(conta: Conta) -> dict | None:
    """Critério 6: fornecedor com chave PIX no cadastro → sugere pagar por
    PIX com essa chave (a que o Licita já conhece, não a do boleto)."""

    fornecedor = fornecedor_da_conta(conta)
    if fornecedor and fornecedor.chave_pix:
        return {"chave": fornecedor.chave_pix, "fornecedor": fornecedor.nome}
    return None


def bancos_ja_pagos(conta: Conta, fornecedor) -> set[str]:
    return set(
        ConferenciaPagamento.objects.filter(
            tenant=conta.tenant, forma=Baixa.Forma.BOLETO, tipo_boleto="bancario",
            resultado=ConferenciaPagamento.Resultado.LIBERADA,
            baixa__isnull=False, baixa__desfeita_em__isnull=True,
        )
        .filter(Q(conta__fornecedor=fornecedor) | Q(conta__nota__fornecedor=fornecedor))
        .exclude(conta=conta)
        .values_list("banco", flat=True)
    )


def divergencias_do_boleto(conta: Conta, boleto: Boleto, fornecedor) -> list[str]:
    """Critérios 3 e 4. Concessionária não é comparada."""

    if boleto.tipo != "bancario":
        return []
    achadas = []
    aberto = servicos.em_aberto(conta)
    if boleto.valor is not None and boleto.valor != aberto:
        achadas.append(f"o boleto é de R$ {boleto.valor}, a conta tem R$ {aberto} em aberto")
    if boleto.vencimento and conta.vencimento and boleto.vencimento != conta.vencimento:
        achadas.append(
            f"o boleto vence em {boleto.vencimento:%d/%m/%Y}, a conta em {conta.vencimento:%d/%m/%Y}"
        )
    if fornecedor is not None:
        bancos = bancos_ja_pagos(conta, fornecedor)
        if bancos and boleto.banco not in bancos:
            achadas.append(f"o banco ({boleto.banco_nome}) não é o dos boletos já pagos a este fornecedor")
    return achadas


def conferir(conta: Conta, usuario, *, forma: str, linha: str = "", favorecido_nome: str = "",
             favorecido_documento: str = "", motivo: str = "", referencia: dt.date | None = None,
             ) -> ConferenciaPagamento:
    """Registra a conferência e devolve o resultado. Toda tentativa fica
    guardada, inclusive as bloqueadas."""

    if conta.natureza != Conta.Natureza.PAGAR:
        raise ErroFinanceiro("A conferência é para contas a pagar.")
    if conta.cancelada_em:
        raise ErroFinanceiro("Conta cancelada não é paga.")
    if servicos.em_aberto(conta) <= 0:
        raise ErroFinanceiro("Esta conta já está paga.")
    if forma not in servicos.FORMAS_CONFERIDAS:
        raise ErroFinanceiro("A conferência é para boleto ou PIX.")

    boleto = None
    if forma == Baixa.Forma.BOLETO:
        try:
            boleto = ler(linha, referencia or servicos.hoje())
        except BoletoInvalido as erro:
            raise ErroFinanceiro(str(erro)) from erro
    concessionaria = boleto is not None and boleto.tipo == "concessionaria"

    fornecedor = fornecedor_da_conta(conta)
    if fornecedor is None and not concessionaria:
        raise ErroFinanceiro(
            "Escolha o fornecedor desta conta antes de pagar: o favorecido é comparado com o cadastro."
        )

    bloqueada = False
    if not concessionaria:
        if not favorecido_nome.strip() or not favorecido_documento.strip():
            raise ErroFinanceiro("Digite o nome e o CNPJ do favorecido que o banco mostrou.")
        doc_ok = documento_confere(favorecido_documento, fornecedor.cnpj)
        bloqueada = not (doc_ok and nome_confere(favorecido_nome, fornecedor))

    divergencias = [] if bloqueada or boleto is None else divergencias_do_boleto(conta, boleto, fornecedor)
    motivo = (motivo or "").strip()
    if bloqueada:
        resultado = ConferenciaPagamento.Resultado.BLOQUEADA
    elif divergencias and not motivo:
        resultado = ConferenciaPagamento.Resultado.DIVERGENTE
    else:
        resultado = ConferenciaPagamento.Resultado.LIBERADA

    with transaction.atomic():
        conferencia = ConferenciaPagamento.objects.create(
            tenant=conta.tenant, conta=conta, forma=forma,
            linha=boleto.linha if boleto else "",
            tipo_boleto=boleto.tipo if boleto else "",
            banco=boleto.banco if boleto else "",
            valor_lido=boleto.valor if boleto else None,
            vencimento_lido=boleto.vencimento if boleto else None,
            favorecido_nome=favorecido_nome.strip()[:255],
            favorecido_documento=favorecido_documento.strip()[:20],
            divergencias=divergencias, resultado=resultado,
            motivo=motivo if divergencias else "",
            criada_por=servicos._usuario_valido(usuario),
        )
        acao = Evento.Acao.BLOQUEOU if bloqueada else Evento.Acao.CONFERIU
        servicos.registrar(
            conta.tenant, acao, usuario, motivo=conferencia.motivo, conta=conta,
            dados={"conferencia": conferencia.pk, "forma": forma, "resultado": resultado,
                   "banco": boleto.banco_nome if boleto else "", "divergencias": divergencias,
                   "favorecido": conferencia.favorecido_nome},
        )
        identificador = (boleto.linha if boleto else "pix") + ":" + re.sub(r"\D", "", favorecido_documento)
        if bloqueada:
            transaction.on_commit(lambda: avisos.favorecido_diferente(conta, identificador))
        elif divergencias:
            transaction.on_commit(lambda: avisos.boleto_divergente(conta, boleto.linha, divergencias))
    return conferencia
