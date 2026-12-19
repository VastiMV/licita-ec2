"""Avisos do financeiro no sino e no Telegram (GEN-111, spec
financeiro-seguranca).

| Aviso | Telegram | Repete |
|---|---|---|
| Vence amanhã | sim | uma vez |
| Vencida e não paga | sim | no 1º dia de atraso e a cada 3 dias, até pagar |
| Descasamento | sim | quando surge ou muda |
| Boleto divergente | sim | uma vez por boleto |
| Favorecido diferente | sim | uma vez por boleto (ou PIX) e CNPJ digitado |
| Troca de dados bancários | sim | uma vez por troca |
| Órgão atrasado | não | uma vez por parcela |
| Data a confirmar | não | uma vez por conta |

O Telegram vai para fora do Licita: **nenhum aviso leva dado bancário,
CNPJ ou CPF** (critério 12). Todo texto passa por `_limpo`.
`avisar` usa a `chave` contra repetição: rodar o processo duas vezes não
repete aviso.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import logging
import re

from apps.notificacoes.servico import avisar

from . import servicos
from .models import Conta, EntregaFinanceira

logger = logging.getLogger(__name__)

# Número com pontuação (sem espaço) que tem 11 algarismos ou mais: CPF,
# CNPJ, linha do boleto. Vira "[número oculto]". Datas (8 algarismos) e
# valores ficam.
_NUMERO = re.compile(r"\d[\d.\-/]*\d")
REPETE_VENCIDA_DIAS = 3


def _limpo(texto: str) -> str:
    def trocar(m: re.Match) -> str:
        return "[número oculto]" if sum(c.isdigit() for c in m.group()) >= 11 else m.group()

    return _NUMERO.sub(trocar, texto or "")


def _reais(valor) -> str:
    texto = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"


def _data(d: dt.date | None) -> str:
    return d.strftime("%d/%m/%Y") if d else "sem data"


def _hash(texto: str) -> str:
    return hashlib.sha256(texto.encode()).hexdigest()[:16]


def _avisar(tipo: str, titulo: str, chave: str, texto: str = "", *, nivel: str = "aviso", oportunidade=None) -> bool:
    return avisar(tipo, _limpo(titulo), chave=chave, texto=_limpo(texto), nivel=nivel, oportunidade=oportunidade)


def _oportunidade(conta: Conta):
    entrega = getattr(conta, "entrega_empenho", None)
    if entrega is not None:
        return entrega.conta_empenho.oportunidade
    if conta.nota_id and conta.nota.entrega_id:
        return conta.nota.entrega.conta_empenho.oportunidade
    return None


# ---------- Na hora (conferência, cadastro, cálculo) ----------


def boleto_divergente(conta: Conta, linha: str, divergencias: list[str]) -> None:
    _avisar(
        "fin_boleto",
        f"Boleto divergente: {conta.descricao}",
        f"fin:boleto:{conta.pk}:{_hash(linha)}",
        "Confira antes de pagar: " + "; ".join(divergencias) + ".",
        nivel="alerta",
        oportunidade=_oportunidade(conta),
    )


def favorecido_diferente(conta: Conta, identificador: str) -> None:
    _avisar(
        "fin_favorecido",
        f"NÃO PAGUE: o banco vai pagar para OUTRA empresa — {conta.descricao}",
        f"fin:favorecido:{conta.pk}:{_hash(identificador)}",
        f"O favorecido que o banco mostrou não é o fornecedor do cadastro. Valor {_reais(conta.valor)}. "
        "Pode ser boleto adulterado: fale com o fornecedor por um telefone conhecido.",
        nivel="alerta",
        oportunidade=_oportunidade(conta),
    )


def dados_bancarios_trocados(fornecedor, usuario, quando: dt.datetime, campos: list[str]) -> None:
    quem = getattr(usuario, "get_full_name", lambda: "")() or getattr(usuario, "email", "") or "alguém"
    _avisar(
        "fin_banco",
        f"Dados bancários trocados: {fornecedor.nome}",
        f"fin:banco:{fornecedor.pk}:{quando.isoformat()}",
        f"{quem} mudou {' e '.join(campos)} em {quando.astimezone().strftime('%d/%m/%Y %H:%M')}. "
        "Confirme com o fornecedor por um telefone conhecido antes do próximo pagamento.",
        nivel="alerta",
    )


def descasamentos(entrega: EntregaFinanceira) -> int:
    """Critério 9: avisa cada conta a pagar que vence antes de o órgão pagar.
    A chave leva as duas datas: muda uma, avisa de novo."""

    from .licitacao import descasamentos as calcular

    novos = 0
    for alerta in calcular(entrega):
        novos += _avisar(
            "fin_descasa",
            f"Paga antes de receber: {alerta['descricao']}",
            f"fin:descasa:{alerta['conta']}:{alerta['vencimento']}:{alerta['previsao']}",
            f"Vence em {_data(dt.date.fromisoformat(alerta['vencimento']))}, "
            f"{alerta['dias']} dias antes da previsão de o órgão pagar "
            f"({_data(dt.date.fromisoformat(alerta['previsao']))}).",
            oportunidade=entrega.conta_empenho.oportunidade,
        )
    return novos


# ---------- O processo diário (7h50) ----------


def _a_pagar_em_aberto(tenant):
    return (
        Conta.objects.do_tenant(tenant)
        .filter(natureza=Conta.Natureza.PAGAR, cancelada_em__isnull=True)
        .select_related("nota__entrega__conta_empenho__oportunidade")
    )


def vence_amanha(tenant, hoje: dt.date) -> int:
    novos = 0
    amanha = hoje + dt.timedelta(days=1)
    for conta in _a_pagar_em_aberto(tenant).filter(vencimento=amanha):
        if servicos.em_aberto(conta) > 0:
            novos += _avisar(
                "fin_vence",
                f"Vence amanhã: {conta.descricao}",
                f"fin:vence:{conta.pk}:{conta.vencimento}",
                f"{_reais(servicos.em_aberto(conta))} em aberto, vence em {_data(conta.vencimento)}.",
                oportunidade=_oportunidade(conta),
            )
    return novos


def vencidas(tenant, hoje: dt.date) -> int:
    """Critérios 8 e 15: no 1º dia de atraso e de novo a cada 3 dias; paga,
    para (a conta sai da lista)."""

    novos = 0
    for conta in _a_pagar_em_aberto(tenant).filter(vencimento__lt=hoje):
        aberto = servicos.em_aberto(conta)
        if aberto <= 0:
            continue
        atraso = (hoje - conta.vencimento).days
        ciclo = (atraso - 1) // REPETE_VENCIDA_DIAS
        novos += _avisar(
            "fin_vencida",
            f"Vencida e não paga: {conta.descricao}",
            f"fin:vencida:{conta.pk}:{conta.vencimento}:{ciclo}",
            f"{_reais(aberto)} em aberto, venceu em {_data(conta.vencimento)} ({atraso} dia(s) de atraso).",
            nivel="alerta",
            oportunidade=_oportunidade(conta),
        )
    return novos


def orgaos_atrasados(tenant, hoje: dt.date) -> int:
    """Critério 10: passou a previsão e a parcela não foi paga. Só sino."""

    novos = 0
    entregas = (
        EntregaFinanceira.objects.do_tenant(tenant)
        .filter(previsao__lt=hoje, conta_receber__isnull=False, conta_receber__cancelada_em__isnull=True)
        .select_related("conta_receber", "conta_empenho__oportunidade", "conta_empenho__documento")
    )
    for entrega in entregas:
        conta = entrega.conta_receber
        if servicos.em_aberto(conta) <= 0:
            continue
        salva = entrega.conta_empenho.oportunidade
        novos += _avisar(
            "fin_orgao",
            f"Órgão atrasado: {salva.orgao_nome or 'órgão'} · empenho {entrega.conta_empenho.documento.numero}",
            f"fin:orgao:{conta.pk}",
            f"A previsão era {_data(entrega.previsao)} e {_reais(servicos.em_aberto(conta))} ainda não entrou.",
            oportunidade=salva,
        )
    return novos


def sem_data(tenant) -> int:
    """Critério 11: conta "data a confirmar". Só sino, uma vez por conta."""

    novos = 0
    contas = Conta.objects.do_tenant(tenant).filter(vencimento__isnull=True, cancelada_em__isnull=True)
    for conta in contas:
        if servicos.em_aberto(conta) > 0:
            novos += _avisar(
                "fin_sem_data",
                f"Sem data: {conta.descricao}",
                f"fin:semdata:{conta.pk}",
                f"{conta.get_natureza_display()} de {_reais(conta.valor)} sem vencimento. "
                "Ela não entra no saldo previsto até ter data.",
                nivel="info",
            )
    return novos


def rodar(tenant, hoje: dt.date | None = None) -> dict:
    hoje = hoje or servicos.hoje()
    resultado = {
        "vence_amanha": vence_amanha(tenant, hoje),
        "vencidas": vencidas(tenant, hoje),
        "orgaos_atrasados": orgaos_atrasados(tenant, hoje),
        "sem_data": sem_data(tenant),
        "descasamentos": 0,
    }
    for entrega in EntregaFinanceira.objects.do_tenant(tenant).filter(previsao__isnull=False).select_related(
        "conta_empenho__oportunidade"
    ):
        resultado["descasamentos"] += descasamentos(entrega)
    return resultado
