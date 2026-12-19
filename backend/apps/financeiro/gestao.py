"""Financeiro — gestão (GEN-112, spec `docs/specs/financeiro-gestao/`).

Plano de contas (categorias), centros de custo, valor retido e o resumo do
fornecedor. O lucro da licitação mora em `lucro.py`.

Regras:

- Toda conta tem categoria e centro de custo. A lista inicial nasce sozinha
  por tenant (`garantir_plano`), na migração ou no primeiro uso.
- Categoria ou centro **com contas**: "mover e apagar" (as contas vão para
  outro, cada uma com o seu `Evento`) ou "desativar" (some das escolhas
  novas, continua nas contas antigas). **Sem contas**: apagado direto.
- Categoria com `papel` (produto, frete, venda…) e o centro "Geral" não são
  apagados: o sistema e o lucro dependem deles. Podem ser renomeados.
- Centro de uma licitação não é apagado enquanto a licitação existir.
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal

from django.db import transaction

from .models import Baixa, Categoria, CentroCusto, Conta, Evento, NotaFiscal, RegraRepeticao
from .servicos import ErroFinanceiro, em_aberto, hoje, registrar

ZERO = Decimal("0.00")
Papel = Categoria.Papel
Tipo = Categoria.Tipo

# Lista inicial (spec, "Plano de contas"). (grupo, tipo, [(nome, papel)]).
PLANO_INICIAL = [
    ("Receitas", Tipo.RECEITA, [
        ("Venda a órgão público", Papel.VENDA),
        ("Outras receitas", Papel.OUTRAS_RECEITAS),
    ]),
    ("Custos da licitação", Tipo.CUSTO, [
        ("Produto", Papel.PRODUTO),
        ("Frete", Papel.FRETE),
        ("Garantia contratual", Papel.GARANTIA),
        ("Outros custos da licitação", Papel.OUTROS_CUSTOS),
    ]),
    ("Despesas da empresa", Tipo.DESPESA, [
        ("Aluguel", ""),
        ("Internet e telefone", ""),
        ("Contador", ""),
        ("Salários e encargos", ""),
        ("Impostos (DAS)", ""),
        ("Tarifas bancárias", ""),
        ("Outras despesas", Papel.OUTRAS_DESPESAS),
    ]),
]


# ---------- lista inicial ----------


def garantir_plano(tenant) -> None:
    """Cria a lista inicial e o "Geral" se o tenant ainda não tem. Rodar de
    novo não duplica (procura pelo papel e pelo nome do grupo)."""

    if Categoria.objects.filter(tenant=tenant).exists():
        _garantir_papeis(tenant)
    else:
        with transaction.atomic():
            for ordem_grupo, (nome_grupo, tipo, filhas) in enumerate(PLANO_INICIAL):
                grupo = Categoria.objects.create(tenant=tenant, nome=nome_grupo, tipo=tipo, ordem=ordem_grupo)
                for ordem, (nome, papel) in enumerate(filhas):
                    Categoria.objects.create(
                        tenant=tenant, nome=nome, tipo=tipo, papel=papel, grupo=grupo, ordem=ordem
                    )
    centro_geral(tenant)


def _garantir_papeis(tenant) -> None:
    existentes = set(Categoria.objects.filter(tenant=tenant).exclude(papel="").values_list("papel", flat=True))
    for nome_grupo, tipo, filhas in PLANO_INICIAL:
        for nome, papel in filhas:
            if papel and papel not in existentes:
                grupo = Categoria.objects.filter(tenant=tenant, grupo=None, tipo=tipo).first()
                if grupo is None:
                    grupo = Categoria.objects.create(tenant=tenant, nome=nome_grupo, tipo=tipo)
                Categoria.objects.create(tenant=tenant, nome=nome, tipo=tipo, papel=papel, grupo=grupo)


def categoria_do_papel(tenant, papel: str) -> Categoria:
    categoria = Categoria.objects.filter(tenant=tenant, papel=papel).first()
    if categoria is None:
        garantir_plano(tenant)
        categoria = Categoria.objects.get(tenant=tenant, papel=papel)
    return categoria


def centro_geral(tenant) -> CentroCusto:
    centro = CentroCusto.objects.filter(tenant=tenant, geral=True).first()
    if centro is None:
        centro, _ = CentroCusto.objects.get_or_create(tenant=tenant, geral=True, defaults={"nome": "Geral"})
    return centro


def centro_da_licitacao(salva, tenant) -> CentroCusto:
    """O centro de custo da licitação, criado na primeira conta ligada a ela
    (critério 2)."""

    centro = CentroCusto.objects.filter(oportunidade=salva).first()
    if centro is None:
        from apps.licitacoes.torre import rotulo_da_compra

        centro, _ = CentroCusto.objects.get_or_create(
            oportunidade=salva, defaults={"tenant": tenant, "nome": rotulo_da_compra(salva)[:255]}
        )
    return centro


# ---------- categorias ----------


def _tipo_da_natureza(natureza: str) -> set[str]:
    return {Tipo.RECEITA} if natureza == Conta.Natureza.RECEBER else {Tipo.CUSTO, Tipo.DESPESA}


def validar_categoria(categoria: Categoria | None, natureza: str, *, nova: bool = True) -> Categoria:
    """Critério 1: sem categoria, recusa. Desativada só fica nas contas
    antigas (critério 8)."""

    if categoria is None:
        raise ErroFinanceiro("Escolha a categoria da conta.")
    if categoria.grupo_id is None:
        raise ErroFinanceiro("Escolha uma categoria, não um grupo.")
    if categoria.tipo not in _tipo_da_natureza(natureza):
        raise ErroFinanceiro(
            "Conta a receber usa categoria de receita."
            if natureza == Conta.Natureza.RECEBER
            else "Conta a pagar usa categoria de custo ou de despesa."
        )
    if nova and not categoria.ativa:
        raise ErroFinanceiro("Esta categoria está desativada. Escolha outra.")
    return categoria


def validar_centro(centro: CentroCusto | None, tenant, *, nova: bool = True) -> CentroCusto:
    """Critério 3: sem centro, vai para o "Geral"."""

    if centro is None:
        return centro_geral(tenant)
    if nova and not centro.ativo:
        raise ErroFinanceiro("Este centro de custo está desativado. Escolha outro.")
    return centro


def criar_categoria(tenant, *, nome: str, grupo: Categoria | None = None, tipo: str = "") -> Categoria:
    nome = (nome or "").strip()
    if not nome:
        raise ErroFinanceiro("Escreva o nome da categoria.")
    if grupo is not None:
        if grupo.grupo_id is not None:
            raise ErroFinanceiro("Só há um nível de grupo: escolha um grupo, não uma categoria.")
        tipo = grupo.tipo
    elif tipo not in Tipo.values:
        raise ErroFinanceiro("Escolha o tipo do grupo: receita, custo ou despesa.")
    garantir_plano(tenant)
    return Categoria.objects.create(tenant=tenant, nome=nome, grupo=grupo, tipo=tipo)


def editar_categoria(categoria: Categoria, *, nome: str | None = None, grupo: Categoria | None = None,
                     ativa: bool | None = None, mover_grupo: bool = False) -> Categoria:
    """Renomear, reorganizar em outro grupo (do mesmo tipo) e ativar ou
    desativar."""

    if nome is not None:
        nome = nome.strip()
        if not nome:
            raise ErroFinanceiro("Escreva o nome da categoria.")
        categoria.nome = nome
    if mover_grupo:
        if categoria.grupo_id is None:
            raise ErroFinanceiro("Um grupo não fica dentro de outro.")
        if grupo is None or grupo.grupo_id is not None:
            raise ErroFinanceiro("Escolha um grupo.")
        if grupo.tipo != categoria.tipo:
            raise ErroFinanceiro("O grupo novo precisa ser do mesmo tipo (receita, custo ou despesa).")
        categoria.grupo = grupo
    if ativa is not None:
        if not ativa and categoria.papel:
            raise ErroFinanceiro("Esta categoria é usada pelo sistema (notas e lucro): renomeie, não desative.")
        categoria.ativa = ativa
    categoria.save()
    return categoria


def _em_uso_categoria(categoria: Categoria) -> int:
    return Conta.objects.filter(categoria=categoria).count() + RegraRepeticao.objects.filter(
        categoria=categoria
    ).count()


def apagar_categoria(categoria: Categoria) -> None:
    """Critério 9: sem contas, apagada direto. Com contas, a pessoa escolhe
    mover ou desativar (critério 8)."""

    if categoria.papel:
        raise ErroFinanceiro("Esta categoria é usada pelo sistema (notas e lucro): pode ser renomeada, não apagada.")
    if categoria.filhas.exists():
        raise ErroFinanceiro("Este grupo tem categorias: mova ou apague as categorias antes.")
    usadas = _em_uso_categoria(categoria)
    if usadas:
        raise EmUso(usadas)
    categoria.delete()


class EmUso(ErroFinanceiro):
    def __init__(self, contas: int):
        self.contas = contas
        super().__init__(
            f"Tem {contas} conta(s) nesta escolha. Mova as contas para outra e apague, ou desative."
        )


def mover_e_apagar_categoria(categoria: Categoria, destino: Categoria, usuario) -> int:
    if categoria.papel:
        raise ErroFinanceiro("Esta categoria é usada pelo sistema (notas e lucro): pode ser renomeada, não apagada.")
    if destino.pk == categoria.pk:
        raise ErroFinanceiro("Escolha outra categoria para receber as contas.")
    if destino.grupo_id is None or not destino.ativa:
        raise ErroFinanceiro("O destino precisa ser uma categoria ativa.")
    if destino.tipo != categoria.tipo and {destino.tipo, categoria.tipo} != {Tipo.CUSTO, Tipo.DESPESA}:
        raise ErroFinanceiro("Receita só vai para outra categoria de receita.")
    with transaction.atomic():
        contas = list(Conta.objects.select_for_update().filter(categoria=categoria))
        for conta in contas:
            conta.categoria = destino
            conta.save(update_fields=["categoria", "atualizada_em"])
            registrar(conta.tenant, Evento.Acao.CLASSIFICOU, usuario, conta=conta,
                      motivo=f"Categoria \"{categoria.nome}\" apagada.",
                      dados={"categoria": {"antes": categoria.nome, "depois": destino.nome}})
        RegraRepeticao.objects.filter(categoria=categoria).update(categoria=destino)
        categoria.delete()
    return len(contas)


# ---------- centros de custo ----------


def criar_centro(tenant, *, nome: str) -> CentroCusto:
    nome = (nome or "").strip()
    if not nome:
        raise ErroFinanceiro("Escreva o nome do centro de custo.")
    centro_geral(tenant)
    return CentroCusto.objects.create(tenant=tenant, nome=nome)


def editar_centro(centro: CentroCusto, *, nome: str | None = None, ativo: bool | None = None) -> CentroCusto:
    if nome is not None:
        nome = nome.strip()
        if not nome:
            raise ErroFinanceiro("Escreva o nome do centro de custo.")
        centro.nome = nome
    if ativo is not None:
        if not ativo and centro.geral:
            raise ErroFinanceiro("O \"Geral\" recebe as despesas sem licitação: não é desativado.")
        centro.ativo = ativo
    centro.save()
    return centro


def _protegido(centro: CentroCusto) -> None:
    if centro.geral:
        raise ErroFinanceiro("O \"Geral\" recebe as despesas sem licitação: não é apagado.")
    if centro.oportunidade_id:
        raise ErroFinanceiro("Este é o centro de uma licitação: não é apagado enquanto a licitação existir.")


def apagar_centro(centro: CentroCusto) -> None:
    _protegido(centro)
    usadas = Conta.objects.filter(centro_custo=centro).count() + RegraRepeticao.objects.filter(
        centro_custo=centro
    ).count()
    if usadas:
        raise EmUso(usadas)
    centro.delete()


def mover_e_apagar_centro(centro: CentroCusto, destino: CentroCusto, usuario) -> int:
    _protegido(centro)
    if destino.pk == centro.pk:
        raise ErroFinanceiro("Escolha outro centro para receber as contas.")
    if not destino.ativo:
        raise ErroFinanceiro("O destino precisa ser um centro ativo.")
    with transaction.atomic():
        contas = list(Conta.objects.select_for_update().filter(centro_custo=centro))
        for conta in contas:
            conta.centro_custo = destino
            conta.save(update_fields=["centro_custo", "atualizada_em"])
            registrar(conta.tenant, Evento.Acao.CLASSIFICOU, usuario, conta=conta,
                      motivo=f"Centro de custo \"{centro.nome}\" apagado.",
                      dados={"centro_custo": {"antes": centro.nome, "depois": destino.nome}})
        RegraRepeticao.objects.filter(centro_custo=centro).update(centro_custo=destino)
        centro.delete()
    return len(contas)


# ---------- valor retido (critério 4) ----------


def avisar_retencao(conta: Conta, baixa: Baixa) -> bool:
    """Recebimento menor que a nota de venda: aviso de retenção indevida,
    só no sino. A diferença fica em aberto (decisão da operação,
    19/12/2026)."""

    if conta.natureza != Conta.Natureza.RECEBER:
        return False
    entrega = getattr(conta, "entrega_empenho", None)
    if entrega is None:
        return False
    falta = em_aberto(conta)
    if falta <= 0:
        return False
    from apps.notificacoes.servico import avisar

    from .avisos import _limpo

    nota = entrega.notas.filter(tipo=NotaFiscal.Tipo.VENDA).first()
    retido = baixa.valor_retido or falta
    return avisar(
        "fin_retencao",
        _limpo(f"Retenção indevida: R$ {_br(falta)} a menos na NF {nota.numero if nota else ''}".strip()),
        chave=f"fin:retencao:{conta.pk}:{baixa.pk}",
        texto=_limpo(
            f"O órgão pagou R$ {_br(baixa.valor)} de uma nota de R$ {_br(conta.valor)}"
            f" (retido: R$ {_br(retido)}). A Inside é do Simples: a retenção não deveria acontecer."
            " A diferença continua a receber."
        ),
        oportunidade=entrega.conta_empenho.oportunidade,
        nivel="aviso",
    )


def _br(valor: Decimal) -> str:
    return f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


# ---------- fornecedor (critério 5) ----------

FAIXAS = [
    ("vencido", "Vencido"),
    ("ate_7", "Vence em até 7 dias"),
    ("ate_30", "De 8 a 30 dias"),
    ("depois", "Depois de 30 dias"),
    ("sem_data", "Data a confirmar"),
]


def _faixa(vencimento: dt.date | None, referencia: dt.date) -> str:
    if vencimento is None:
        return "sem_data"
    dias = (vencimento - referencia).days
    if dias < 0:
        return "vencido"
    if dias <= 7:
        return "ate_7"
    if dias <= 30:
        return "ate_30"
    return "depois"


def _licitacao_da_conta(conta: Conta):
    if conta.nota_id and conta.nota.entrega_id:
        return conta.nota.entrega.conta_empenho.oportunidade
    if conta.centro_custo_id and conta.centro_custo.oportunidade_id:
        return conta.centro_custo.oportunidade
    return None


def resumo_fornecedor(fornecedor, tenant, referencia: dt.date | None = None) -> dict:
    """Total em aberto por vencimento e o histórico de compras e pagamentos
    por licitação."""

    from apps.licitacoes.torre import rotulo_da_compra

    referencia = referencia or hoje()
    contas = list(
        Conta.objects.do_tenant(tenant)
        .filter(fornecedor=fornecedor, natureza=Conta.Natureza.PAGAR, cancelada_em__isnull=True)
        .select_related("nota__entrega__conta_empenho__oportunidade", "centro_custo__oportunidade")
        .order_by("vencimento", "pk")
    )
    faixas = {chave: {"chave": chave, "rotulo": rotulo, "total": ZERO, "contas": 0} for chave, rotulo in FAIXAS}
    abertas = []
    for conta in contas:
        aberto = em_aberto(conta)
        if aberto <= 0:
            continue
        faixa = faixas[_faixa(conta.vencimento, referencia)]
        faixa["total"] += aberto
        faixa["contas"] += 1
        abertas.append({"id": conta.pk, "descricao": conta.descricao, "vencimento": conta.vencimento,
                        "em_aberto": aberto, "faixa": _faixa(conta.vencimento, referencia)})

    grupos: dict = {}

    def grupo(salva) -> dict:
        chave = salva.pk if salva else None
        if chave not in grupos:
            grupos[chave] = {"licitacao": chave, "rotulo": rotulo_da_compra(salva) if salva else "Sem licitação",
                             "comprado": ZERO, "pago": ZERO, "compras": [], "pagamentos": []}
        return grupos[chave]

    notas = (
        NotaFiscal.objects.do_tenant(tenant)
        .filter(fornecedor=fornecedor, tipo__in=[NotaFiscal.Tipo.FORNECEDOR, NotaFiscal.Tipo.FRETE])
        .select_related("entrega__conta_empenho__oportunidade")
        .order_by("emissao", "pk")
    )
    for nota in notas:
        g = grupo(nota.entrega.conta_empenho.oportunidade)
        g["comprado"] += nota.valor
        g["compras"].append({"id": nota.pk, "numero": nota.numero, "tipo": nota.tipo, "emissao": nota.emissao,
                             "valor": nota.valor})
    baixas = (
        Baixa.objects.filter(conta__in=[c.pk for c in contas], desfeita_em__isnull=True)
        .select_related("conta")
        .order_by("data", "pk")
    )
    por_conta = {c.pk: c for c in contas}
    for baixa in baixas:
        conta = por_conta[baixa.conta_id]
        g = grupo(_licitacao_da_conta(conta))
        g["pago"] += baixa.movimento
        g["pagamentos"].append({"id": baixa.pk, "conta": conta.pk, "descricao": conta.descricao,
                                "data": baixa.data, "valor": baixa.movimento, "forma": baixa.forma})
    return {
        "fornecedor": {"id": fornecedor.pk, "nome": fornecedor.nome},
        "em_aberto": sum((f["total"] for f in faixas.values()), ZERO),
        "faixas": list(faixas.values()),
        "abertas": abertas,
        "historico": sorted(grupos.values(), key=lambda g: (g["licitacao"] is None, g["rotulo"])),
    }

