"""Resultado do mês e planilha para o contador (GEN-113, spec
financeiro-relatorios).

Duas chaves mudam o mês em que cada lançamento entra (critério 9):

- **Caixa:** a data em que o dinheiro entrou ou saiu (cada baixa, com juros,
  multa e desconto).
- **Competência:** a data de emissão da nota, quando a conta veio de uma nota
  (a do fornecedor ou do frete na conta a pagar; a nota de venda da entrega
  na conta a receber). Senão, o vencimento. Conta sem data fica de fora e é
  contada à parte.

Transferência entre contas não é receita nem despesa: fica de fora. Conta
cancelada também. A exportação segue a chave escolhida na tela (*decisão da
operação, 19/12/2026*).
"""

from __future__ import annotations

import datetime as dt
import io
from collections import OrderedDict
from dataclasses import dataclass
from decimal import Decimal

from django.db.models import Prefetch, Q

from .models import ZERO, Baixa, Categoria, Conta, NotaFiscal
from .servicos import ROTULOS_SITUACAO, ErroFinanceiro, situacao


class Chave:
    CAIXA = "caixa"
    COMPETENCIA = "competencia"
    TODAS = (CAIXA, COMPETENCIA)


ROTULO_CHAVE = {Chave.CAIXA: "Caixa", Chave.COMPETENCIA: "Competência"}
MAXIMO_MESES = 36

COLUNAS = (
    "Data",
    "Descrição",
    "Categoria",
    "Centro de custo",
    "Fornecedor ou órgão",
    "Número da nota",
    "Valor",
    "Situação",
    "Conta bancária",
    "Data do pagamento",
)


@dataclass
class Lancamento:
    data: dt.date
    conta: Conta
    valor: Decimal  # positivo = receita; negativo = custo ou despesa
    conta_bancaria: str = ""
    data_pagamento: dt.date | None = None


# ---------------------------------------------------------------------------
# Datas
# ---------------------------------------------------------------------------


def mes(texto: str) -> tuple[int, int]:
    """'2026-03' → (2026, 3)."""

    try:
        ano, numero = (int(p) for p in (texto or "").split("-"))
        dt.date(ano, numero, 1)
    except (TypeError, ValueError):
        raise ErroFinanceiro("Mês inválido. Use AAAA-MM.")
    return ano, numero


def _primeiro(ano: int, numero: int) -> dt.date:
    return dt.date(ano, numero, 1)


def _ultimo(ano: int, numero: int) -> dt.date:
    proximo = dt.date(ano + (numero == 12), numero % 12 + 1, 1)
    return proximo - dt.timedelta(days=1)


def meses_entre(inicio: tuple[int, int], fim: tuple[int, int]) -> list[tuple[int, int]]:
    if fim < inicio:
        raise ErroFinanceiro("O mês final vem antes do inicial.")
    meses = []
    ano, numero = inicio
    while (ano, numero) <= fim:
        meses.append((ano, numero))
        ano, numero = (ano + 1, 1) if numero == 12 else (ano, numero + 1)
        if len(meses) > MAXIMO_MESES:
            raise ErroFinanceiro(f"Escolha até {MAXIMO_MESES} meses.")
    return meses


def _validar_chave(chave: str) -> str:
    if chave not in Chave.TODAS:
        raise ErroFinanceiro("Escolha caixa ou competência.")
    return chave


# ---------------------------------------------------------------------------
# A nota de cada conta
# ---------------------------------------------------------------------------


def _contas(tenant):
    notas_venda = Prefetch(
        "entrega_empenho__notas",
        queryset=NotaFiscal.objects.filter(tipo=NotaFiscal.Tipo.VENDA).order_by("emissao", "pk"),
        to_attr="_notas_venda",
    )
    return (
        Conta.objects.filter(tenant=tenant, cancelada_em__isnull=True)
        .select_related(
            "categoria", "categoria__grupo", "centro_custo", "fornecedor", "nota",
            "entrega_empenho__conta_empenho__oportunidade",
        )
        .prefetch_related(notas_venda, Prefetch("baixas", queryset=Baixa.objects.select_related("conta_bancaria")))
    )


def nota_da_conta(conta: Conta) -> NotaFiscal | None:
    if conta.nota_id:
        return conta.nota
    entrega = getattr(conta, "entrega_empenho", None)
    if entrega is not None:
        notas = getattr(entrega, "_notas_venda", None)
        if notas is None:
            notas = list(entrega.notas.filter(tipo=NotaFiscal.Tipo.VENDA).order_by("emissao", "pk"))
        return notas[0] if notas else None
    return None


def data_competencia(conta: Conta) -> dt.date | None:
    nota = nota_da_conta(conta)
    return nota.emissao if nota else conta.vencimento


def _quem(conta: Conta) -> str:
    if conta.fornecedor_id:
        return conta.fornecedor.nome
    entrega = getattr(conta, "entrega_empenho", None)
    if entrega is not None:
        return entrega.conta_empenho.oportunidade.orgao_nome or ""
    nota = nota_da_conta(conta)
    return nota.emitente_nome if nota else ""


def _sinal(conta: Conta) -> int:
    return 1 if conta.natureza == Conta.Natureza.RECEBER else -1


# ---------------------------------------------------------------------------
# Lançamentos do período
# ---------------------------------------------------------------------------


def lancamentos(tenant, inicio: dt.date, fim: dt.date, chave: str) -> tuple[list[Lancamento], int]:
    """Os lançamentos de `inicio` a `fim` (inclusive) na chave escolhida. O
    segundo valor conta as contas sem data (só na competência)."""

    chave = _validar_chave(chave)
    if chave == Chave.CAIXA:
        baixas = (
            Baixa.objects.filter(
                conta__tenant=tenant, conta__cancelada_em__isnull=True, desfeita_em__isnull=True,
                data__range=(inicio, fim),
            )
            .select_related("conta_bancaria")
            .order_by("data", "id")
        )
        contas = {c.pk: c for c in _contas(tenant).filter(pk__in=baixas.values("conta_id"))}
        linhas = [
            Lancamento(
                data=b.data, conta=contas[b.conta_id], valor=_sinal(contas[b.conta_id]) * b.movimento,
                conta_bancaria=b.conta_bancaria.nome, data_pagamento=b.data,
            )
            for b in baixas
        ]
        return linhas, 0

    candidatas = _contas(tenant).filter(
        Q(vencimento__range=(inicio, fim))
        | Q(nota__emissao__range=(inicio, fim))
        | Q(entrega_empenho__notas__tipo=NotaFiscal.Tipo.VENDA, entrega_empenho__notas__emissao__range=(inicio, fim))
        | Q(vencimento__isnull=True)
    ).distinct()
    linhas, sem_data = [], 0
    for conta in candidatas:
        data = data_competencia(conta)
        if data is None:
            sem_data += 1
            continue
        if not inicio <= data <= fim:
            continue
        validas = [b for b in conta.baixas.all() if b.desfeita_em is None]
        bancos = sorted({b.conta_bancaria.nome for b in validas})
        linhas.append(Lancamento(
            data=data, conta=conta, valor=_sinal(conta) * conta.valor, conta_bancaria=", ".join(bancos),
            data_pagamento=max((b.data for b in validas), default=None),
        ))
    linhas.sort(key=lambda l: (l.data, l.conta.pk))
    return linhas, sem_data


# ---------------------------------------------------------------------------
# Resultado do mês (critérios 7 e 9)
# ---------------------------------------------------------------------------


def resultado(tenant, ano: int, numero: int, chave: str) -> dict:
    """Receitas − custos − despesas do mês, por grupo e categoria do plano de
    contas. É o número real do financeiro, diferente do lucro estimado de
    "Relatórios › Mês a mês"."""

    linhas, sem_data = lancamentos(tenant, _primeiro(ano, numero), _ultimo(ano, numero), chave)
    grupos: OrderedDict[int, dict] = OrderedDict()
    ordem_grupos = {g.pk: (g.ordem, g.nome) for g in Categoria.objects.filter(tenant=tenant, grupo__isnull=True)}
    for linha in linhas:
        categoria = linha.conta.categoria
        grupo = categoria.grupo or categoria
        g = grupos.setdefault(grupo.pk, {
            "id": grupo.pk, "nome": grupo.nome, "tipo": grupo.tipo, "total": ZERO, "categorias": OrderedDict(),
        })
        c = g["categorias"].setdefault(categoria.pk, {"id": categoria.pk, "nome": categoria.nome, "total": ZERO,
                                                      "lancamentos": 0})
        c["total"] += linha.valor
        c["lancamentos"] += 1
        g["total"] += linha.valor

    lista = sorted(grupos.values(), key=lambda g: ordem_grupos.get(g["id"], (999, g["nome"])))
    for g in lista:
        g["categorias"] = sorted(g["categorias"].values(), key=lambda c: (-abs(c["total"]), c["nome"]))
    receitas = sum((l.valor for l in linhas if l.valor > 0), ZERO)
    saidas = sum((l.valor for l in linhas if l.valor < 0), ZERO)
    return {
        "mes": f"{ano:04d}-{numero:02d}",
        "chave": chave,
        "chave_rotulo": ROTULO_CHAVE[chave],
        "receitas": receitas,
        "despesas": -saidas,
        "resultado": receitas + saidas,
        "grupos": lista,
        "lancamentos": len(linhas),
        "sem_data": sem_data,
    }


# ---------------------------------------------------------------------------
# Planilha para o contador (critérios 8 e 10)
# ---------------------------------------------------------------------------


def nome_da_planilha(inicio: tuple[int, int], fim: tuple[int, int], chave: str) -> str:
    de = f"{inicio[0]:04d}-{inicio[1]:02d}"
    ate = f"{fim[0]:04d}-{fim[1]:02d}"
    periodo = de if de == ate else f"{de}-a-{ate}"
    return f"financeiro-{chave}-{periodo}.xlsx"


def gerar_planilha(tenant, inicio: tuple[int, int], fim: tuple[int, int], chave: str) -> bytes:
    """Uma aba por mês do período, com as colunas combinadas. Mês sem
    lançamento sai com a aba vazia e o cabeçalho."""

    from openpyxl import Workbook
    from openpyxl.styles import Font

    chave = _validar_chave(chave)
    meses = meses_entre(inicio, fim)
    linhas, _ = lancamentos(tenant, _primeiro(*meses[0]), _ultimo(*meses[-1]), chave)
    por_mes: dict[tuple[int, int], list[Lancamento]] = {m: [] for m in meses}
    for linha in linhas:
        por_mes.setdefault((linha.data.year, linha.data.month), []).append(linha)

    livro = Workbook()
    livro.remove(livro.active)
    livro.properties.title = f"Financeiro — {ROTULO_CHAVE[chave]}"
    livro.properties.subject = f"Lançamentos por {ROTULO_CHAVE[chave].lower()}"
    for ano, numero in meses:
        aba = livro.create_sheet(f"{ano:04d}-{numero:02d}")
        aba.append(COLUNAS)
        for celula in aba[1]:
            celula.font = Font(bold=True)
        for linha in por_mes[(ano, numero)]:
            conta = linha.conta
            nota = nota_da_conta(conta)
            aba.append([
                linha.data,
                conta.descricao,
                conta.categoria.nome,
                conta.centro_custo.nome,
                _quem(conta),
                nota.numero if nota else "",
                float(linha.valor),
                ROTULOS_SITUACAO[situacao(conta)],
                linha.conta_bancaria,
                linha.data_pagamento,
            ])
        for linha_planilha in aba.iter_rows(min_row=2):
            linha_planilha[0].number_format = "DD/MM/YYYY"
            linha_planilha[6].number_format = "#,##0.00"
            linha_planilha[9].number_format = "DD/MM/YYYY"
        larguras = (12, 40, 26, 26, 34, 14, 14, 14, 24, 16)
        for indice, largura in enumerate(larguras):
            aba.column_dimensions[chr(ord("A") + indice)].width = largura
        aba.freeze_panes = "A2"

    saida = io.BytesIO()
    livro.save(saida)
    return saida.getvalue()
