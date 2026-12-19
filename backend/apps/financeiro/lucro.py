"""Lucro real × Cotador, por licitação (GEN-112, critérios 6 e 7).

O previsto **reaproveita** `apps/cotador/formulas.py` (a fórmula não é
copiada). O real soma as contas do centro de custo da licitação.

| Parte | Previsto (Cotador) | Real (financeiro) |
|---|---|---|
| Venda | valor cotado | recebido do órgão |
| Produto | custo do produto | contas "Produto" |
| Frete | frete do fornecedor + transporte | contas "Frete" |
| Outros | outros do fornecedor + garantia | demais contas a pagar do centro |
| Tributos | % do item × venda cotada | % do item × venda recebida |

- **Custo real de uma conta** = o que saiu do banco (com juros, multa e
  desconto) + o que ainda está em aberto.
- **Tributos reais, item a item** (decisão da operação, 19/12/2026): a
  entrega guarda a quantidade de cada item do Cotador (`EntregaFinanceira.
  itens`). A taxa da entrega é a média dos % dos itens, pesada pela venda
  cotada de cada um, e incide sobre o que o órgão pagou por ela. O que foi
  recebido sem itens (entregas antigas) usa o % médio da cotação.
- **"Parcial"** enquanto houver conta em aberto no centro de custo.
"""

from __future__ import annotations

from decimal import Decimal

from apps.cotador import formulas

from .models import Categoria, CentroCusto, Conta, EntregaFinanceira
from .servicos import em_aberto

ZERO = Decimal("0.00")
CENTAVO = Decimal("0.01")
PARTES = [
    ("venda", "Venda"),
    ("produto", "Produto"),
    ("frete", "Frete"),
    ("outros", "Outros custos"),
    ("tributos", "Tributos"),
]


def _cotacao(salva):
    try:
        return salva.cotacao
    except salva.__class__.cotacao.RelatedObjectDoesNotExist:
        return None


def _itens_calculados(cotacao) -> dict:
    """{id do ItemCotacao: ItemCalculado}, na mesma ordem de `para_calculo`."""

    itens = list(cotacao.itens.all())
    return {
        modelo.pk: formulas.calcular_item(item, cotacao.padroes)
        for modelo, item in zip(itens, cotacao.para_calculo(), strict=True)
    }


def previsto(cotacao) -> dict:
    if cotacao is None:
        return {parte: ZERO for parte, _ in PARTES}
    calculados = list(_itens_calculados(cotacao).values())
    totais = formulas.totalizar(cotacao.para_calculo(), cotacao.padroes)

    def somar(extrair) -> Decimal:
        return sum((extrair(c) for c in calculados), ZERO).quantize(CENTAVO)

    frete_fornecedor = somar(lambda c: (c.escolhida.frete if c.escolhida else ZERO) * c.quantidade)
    outros_fornecedor = somar(lambda c: (c.escolhida.outros if c.escolhida else ZERO) * c.quantidade)
    return {
        "venda": totais.valor_cotado,
        "produto": totais.custo_produtos,
        "frete": frete_fornecedor + totais.transporte,
        "outros": outros_fornecedor + totais.garantia,
        "tributos": totais.impostos,
    }


def validar_itens(salva, itens: list) -> list[dict]:
    """A entrega guarda [{"item": id do ItemCotacao, "quantidade": "10"}].
    Só itens da cotação desta licitação; quantidade maior que zero."""

    from .servicos import ErroFinanceiro

    cotacao = _cotacao(salva)
    validos = set(cotacao.itens.values_list("pk", flat=True)) if cotacao else set()
    limpos = []
    for linha in itens or []:
        try:
            item = int(linha["item"])
            quantidade = Decimal(str(linha["quantidade"]))
        except (KeyError, TypeError, ValueError, ArithmeticError):
            raise ErroFinanceiro("Cada item da entrega precisa do item e da quantidade.") from None
        if item not in validos:
            raise ErroFinanceiro("Este item não é da cotação desta licitação.")
        if quantidade <= 0:
            raise ErroFinanceiro("A quantidade entregue precisa ser maior que zero.")
        limpos.append({"item": item, "quantidade": str(quantidade)})
    return limpos


def _recebido(conta: Conta) -> Decimal:
    return sum((b.movimento for b in conta.baixas.filter(desfeita_em__isnull=True)), ZERO)


def _custo(conta: Conta) -> Decimal:
    return _recebido(conta) + em_aberto(conta)


def _taxa_da_entrega(entrega: EntregaFinanceira, calculados: dict) -> Decimal | None:
    base = impostos = ZERO
    for linha in entrega.itens or []:
        if not isinstance(linha, dict):
            return None
        calculo = calculados.get(linha.get("item"))
        if calculo is None:
            continue
        venda = Decimal(str(linha.get("quantidade") or 0)) * calculo.preco_final_unitario
        base += venda
        impostos += venda * calculo.tributos
    return impostos / base if base > 0 else None


def real(salva, cotacao, centro: CentroCusto | None) -> tuple[dict, bool]:
    valores = {parte: ZERO for parte, _ in PARTES}
    if centro is None:
        return valores, False
    contas = list(
        Conta.objects.filter(centro_custo=centro, cancelada_em__isnull=True).select_related("categoria")
    )
    parcial = any(em_aberto(c) > 0 for c in contas)
    for conta in contas:
        if conta.natureza == Conta.Natureza.RECEBER:
            valores["venda"] += _recebido(conta)
        elif conta.categoria.papel == Categoria.Papel.PRODUTO:
            valores["produto"] += _custo(conta)
        elif conta.categoria.papel == Categoria.Papel.FRETE:
            valores["frete"] += _custo(conta)
        else:
            valores["outros"] += _custo(conta)

    # Tributos: item a item onde a entrega tem as quantidades.
    calculados = _itens_calculados(cotacao) if cotacao else {}
    tributos = ZERO
    com_itens = ZERO
    entregas = EntregaFinanceira.objects.filter(
        conta_empenho__oportunidade=salva, conta_receber__isnull=False, conta_receber__cancelada_em__isnull=True,
        conta_receber__centro_custo=centro,
    ).select_related("conta_receber")
    for entrega in entregas:
        taxa = _taxa_da_entrega(entrega, calculados)
        if taxa is None:
            continue
        recebido = _recebido(entrega.conta_receber)
        tributos += recebido * taxa
        com_itens += recebido
    media = (cotacao.impostos_embutidos / cotacao.valor_cotado) if cotacao and cotacao.valor_cotado else ZERO
    tributos += (valores["venda"] - com_itens) * media
    valores["tributos"] = tributos.quantize(CENTAVO)
    return valores, parcial


def _linha(chave: str, rotulo: str, prev: Decimal, re: Decimal) -> dict:
    diferenca = re - prev
    return {
        "parte": chave,
        "rotulo": rotulo,
        "previsto": prev,
        "real": re,
        "diferenca": diferenca,
        "percentual": (diferenca / prev * 100).quantize(Decimal("0.1")) if prev else None,
    }


def lucro(salva) -> dict:
    cotacao = _cotacao(salva)
    centro = CentroCusto.objects.filter(oportunidade=salva).first()
    prev = previsto(cotacao)
    re, parcial = real(salva, cotacao, centro)
    linhas = [_linha(chave, rotulo, prev[chave], re[chave]) for chave, rotulo in PARTES]

    def resultado(v: dict) -> Decimal:
        return v["venda"] - v["produto"] - v["frete"] - v["outros"] - v["tributos"]

    linhas.append(_linha("lucro", "Lucro", resultado(prev), resultado(re)))
    return {
        "licitacao": salva.pk,
        "tem_cotacao": cotacao is not None,
        "centro_custo": {"id": centro.pk, "nome": centro.nome} if centro else None,
        "parcial": parcial,
        "linhas": linhas,
        "itens": [
            {"id": item.pk, "descricao": item.descricao, "quantidade": item.quantidade}
            for item in (cotacao.itens.all() if cotacao else [])
        ],
    }

