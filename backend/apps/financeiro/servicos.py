"""As regras do financeiro-base. Toda escrita passa por aqui — a view só
traduz HTTP — para que o histórico (`Evento`) nunca dependa de quem chamou.

Critérios de aceite: `docs/specs/financeiro-base/spec.md`.
"""

from __future__ import annotations

import calendar
import datetime as dt
import logging
from dataclasses import dataclass
from decimal import ROUND_DOWN, Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.licitacoes.models import nome_de_usuario

from .models import ZERO, Baixa, Conta, ContaBancaria, Evento, RegraRepeticao, Transferencia

logger = logging.getLogger(__name__)

CENTAVO = Decimal("0.01")
MESES_A_FRENTE = 12


class ErroFinanceiro(Exception):
    """Regra de negócio recusou a operação. A mensagem vai para a tela."""


def hoje() -> dt.date:
    return timezone.localdate()


def _usuario_valido(usuario):
    return usuario if getattr(usuario, "is_authenticated", False) else None


def registrar(tenant, acao: str, usuario=None, *, motivo: str = "", dados: dict | None = None, **alvo) -> Evento:
    usuario = _usuario_valido(usuario)
    return Evento.objects.create(
        tenant=tenant,
        acao=acao,
        usuario=usuario,
        usuario_nome=nome_de_usuario(usuario) if usuario else "sistema",
        motivo=motivo,
        dados=dados or {},
        **alvo,
    )


def _motivo_obrigatorio(motivo: str) -> str:
    motivo = (motivo or "").strip()
    if not motivo:
        raise ErroFinanceiro("Escreva o motivo.")
    return motivo


# ---------- datas ----------


def somar_periodo(base: dt.date, frequencia: str, n: int) -> dt.date:
    """A n-ésima repetição a partir de `base`. Mês e ano guardam o dia
    original, encurtado no mês que não o tem (31/01 → 28/02 → 31/03)."""

    if frequencia == RegraRepeticao.Frequencia.SEMANAL:
        return base + dt.timedelta(weeks=n)
    meses = n * (12 if frequencia == RegraRepeticao.Frequencia.ANUAL else 1)
    total = base.month - 1 + meses
    ano, mes = base.year + total // 12, total % 12 + 1
    return dt.date(ano, mes, min(base.day, calendar.monthrange(ano, mes)[1]))


# ---------- conta bancária e transferência ----------


def saldo(conta_bancaria: ContaBancaria, ate: dt.date | None = None) -> Decimal:
    """Saldo inicial + recebimentos − pagamentos ± transferências, contando
    só o que não foi desfeito. `ate` inclui o dia."""

    if ate is not None and ate < conta_bancaria.data_saldo_inicial:
        return ZERO
    baixas = conta_bancaria.baixas.filter(desfeita_em__isnull=True, conta__cancelada_em__isnull=True)
    entradas = conta_bancaria.transferencias_entrada.filter(desfeita_em__isnull=True)
    saidas = conta_bancaria.transferencias_saida.filter(desfeita_em__isnull=True)
    if ate is not None:
        baixas, entradas, saidas = (q.filter(data__lte=ate) for q in (baixas, entradas, saidas))

    total = conta_bancaria.saldo_inicial
    for baixa in baixas.select_related("conta"):
        sinal = 1 if baixa.conta.natureza == Conta.Natureza.RECEBER else -1
        total += sinal * baixa.movimento
    total += entradas.aggregate(s=Sum("valor"))["s"] or ZERO
    total -= saidas.aggregate(s=Sum("valor"))["s"] or ZERO
    return total


def tem_movimento(conta_bancaria: ContaBancaria) -> bool:
    return (
        conta_bancaria.baixas.exists()
        or conta_bancaria.transferencias_entrada.exists()
        or conta_bancaria.transferencias_saida.exists()
        or conta_bancaria.importacoes_ofx.exists()
    )


def _numero_conta(tenant, numero: str | None, *, exceto=None) -> str:
    """Só os dígitos (GEN-113). Dois cadastros com o mesmo número deixariam o
    extrato sem dono."""

    numero = "".join(ch for ch in (numero or "") if ch.isdigit())
    if numero:
        repetida = ContaBancaria.objects.filter(tenant=tenant, numero_conta=numero)
        if exceto is not None:
            repetida = repetida.exclude(pk=exceto.pk)
        if repetida.exists():
            raise ErroFinanceiro("Já existe outra conta bancária com este número.")
    return numero


def criar_conta_bancaria(tenant, usuario, *, nome: str, saldo_inicial: Decimal, data_saldo_inicial: dt.date,
                         numero_conta: str = ""):
    numero_conta = _numero_conta(tenant, numero_conta)
    with transaction.atomic():
        conta = ContaBancaria.objects.create(
            tenant=tenant, nome=nome, saldo_inicial=saldo_inicial, data_saldo_inicial=data_saldo_inicial,
            numero_conta=numero_conta,
        )
        registrar(tenant, Evento.Acao.CRIOU_CONTA_BANCARIA, usuario, conta_bancaria=conta,
                  dados={"nome": nome, "saldo_inicial": str(saldo_inicial)})
    return conta


def editar_conta_bancaria(conta: ContaBancaria, usuario, **campos) -> ContaBancaria:
    if "numero_conta" in campos:
        campos["numero_conta"] = _numero_conta(conta.tenant, campos["numero_conta"], exceto=conta)
    antes = {k: str(getattr(conta, k)) for k in campos}
    if tem_movimento(conta) and ({"saldo_inicial", "data_saldo_inicial"} & campos.keys()):
        mudou = any(str(campos[k]) != antes[k] for k in ("saldo_inicial", "data_saldo_inicial") if k in campos)
        if mudou:
            raise ErroFinanceiro("Conta bancária com movimento não muda o saldo inicial.")
    with transaction.atomic():
        if campos.get("recebe_dos_orgaos"):
            # Uma conta só recebe dos órgãos (GEN-110): marcar esta desmarca a outra.
            ContaBancaria.objects.do_tenant(conta.tenant).exclude(pk=conta.pk).update(recebe_dos_orgaos=False)
        for campo, valor in campos.items():
            setattr(conta, campo, valor)
        conta.save()
        registrar(conta.tenant, Evento.Acao.EDITOU_CONTA_BANCARIA, usuario, conta_bancaria=conta,
                  dados={"antes": antes, "depois": {k: str(v) for k, v in campos.items()}})
    return conta


def remover_conta_bancaria(conta: ContaBancaria, usuario) -> str:
    """Sem movimento, sai. Com movimento, é desativada (nada é apagado)."""

    if not tem_movimento(conta) and not conta.eventos.exclude(acao=Evento.Acao.CRIOU_CONTA_BANCARIA).exists():
        conta.eventos.all().delete()
        conta.delete()
        return "removida"
    with transaction.atomic():
        conta.ativa = False
        conta.save(update_fields=["ativa"])
        registrar(conta.tenant, Evento.Acao.DESATIVOU_CONTA_BANCARIA, usuario, conta_bancaria=conta)
    return "desativada"


def transferir(tenant, usuario, *, origem: ContaBancaria, destino: ContaBancaria, valor: Decimal,
               data: dt.date, descricao: str = "") -> Transferencia:
    if origem.pk == destino.pk:
        raise ErroFinanceiro("Escolha duas contas diferentes.")
    if valor <= 0:
        raise ErroFinanceiro("O valor precisa ser maior que zero.")
    if not (origem.ativa and destino.ativa):
        raise ErroFinanceiro("Conta bancária desativada não recebe movimento.")
    with transaction.atomic():
        transferencia = Transferencia.objects.create(
            tenant=tenant, origem=origem, destino=destino, valor=valor, data=data, descricao=descricao,
            criada_por=_usuario_valido(usuario),
        )
        registrar(tenant, Evento.Acao.TRANSFERIU, usuario, transferencia=transferencia,
                  dados={"origem": origem.nome, "destino": destino.nome, "valor": str(valor), "data": str(data)})
    return transferencia


def desfazer_transferencia(transferencia: Transferencia, usuario, motivo: str) -> Transferencia:
    motivo = _motivo_obrigatorio(motivo)
    if transferencia.desfeita_em:
        raise ErroFinanceiro("Esta transferência já foi desfeita.")
    with transaction.atomic():
        transferencia.desfeita_em = timezone.now()
        transferencia.desfeita_por = _usuario_valido(usuario)
        transferencia.motivo_desfazer = motivo
        transferencia.save(update_fields=["desfeita_em", "desfeita_por", "motivo_desfazer"])
        registrar(transferencia.tenant, Evento.Acao.DESFEZ_TRANSFERENCIA, usuario, motivo=motivo,
                  transferencia=transferencia)
    return transferencia


# ---------- conta, baixa e situação ----------


def baixas_validas(conta: Conta):
    return conta.baixas.filter(desfeita_em__isnull=True)


def valor_pago(conta: Conta) -> Decimal:
    return baixas_validas(conta).aggregate(s=Sum("valor"))["s"] or ZERO


def em_aberto(conta: Conta) -> Decimal:
    if conta.cancelada_em:
        return ZERO
    return max(conta.valor - valor_pago(conta), ZERO)


class Situacao:
    ABERTA = "aberta"
    VENCIDA = "vencida"
    PAGA_EM_PARTE = "paga_em_parte"
    PAGA = "paga"
    CANCELADA = "cancelada"


ROTULOS_SITUACAO = {
    Situacao.ABERTA: "Em aberto",
    Situacao.VENCIDA: "Vencida",
    Situacao.PAGA_EM_PARTE: "Paga em parte",
    Situacao.PAGA: "Paga",
    Situacao.CANCELADA: "Cancelada",
}


def situacao(conta: Conta, referencia: dt.date | None = None) -> str:
    """Calculada, nunca digitada: cancelada > paga > paga em parte > vencida
    > em aberto. Vencida só pesa sobre o que ainda está em aberto."""

    if conta.cancelada_em:
        return Situacao.CANCELADA
    pago = valor_pago(conta)
    if pago >= conta.valor:
        return Situacao.PAGA
    if pago > 0:
        return Situacao.PAGA_EM_PARTE
    if conta.vencimento and conta.vencimento < (referencia or hoje()):
        return Situacao.VENCIDA
    return Situacao.ABERTA


def _dividir(valor: Decimal, partes: int) -> list[Decimal]:
    """Parcelas iguais; o centavo que sobra vai na última."""

    base = (valor / partes).quantize(CENTAVO, rounding=ROUND_DOWN)
    return [base] * (partes - 1) + [valor - base * (partes - 1)]


@dataclass
class Repeticao:
    frequencia: str
    termina_em: dt.date | None = None
    ocorrencias: int | None = None


def lancar_conta(tenant, usuario, *, natureza: str, descricao: str, valor: Decimal,
                 vencimento: dt.date | None, parcelas: int = 1, observacao: str = "",
                 repeticao: Repeticao | None = None, fornecedor=None, categoria=None,
                 centro_custo=None) -> list[Conta]:
    """Lança uma conta, em parcelas mensais ou como série que se repete.
    Categoria obrigatória; sem centro de custo, vai para o "Geral" (GEN-112)."""

    from . import gestao

    if natureza not in Conta.Natureza.values:
        raise ErroFinanceiro("Escolha a pagar ou a receber.")
    if valor <= 0:
        raise ErroFinanceiro("O valor precisa ser maior que zero.")
    if parcelas < 1:
        raise ErroFinanceiro("O número de parcelas precisa ser 1 ou mais.")
    if repeticao and parcelas > 1:
        raise ErroFinanceiro("Escolha parcelas ou repetição, não os dois.")
    if repeticao and vencimento is None:
        raise ErroFinanceiro("Conta que se repete precisa da data da primeira ocorrência.")
    categoria = gestao.validar_categoria(categoria, natureza)
    centro_custo = gestao.validar_centro(centro_custo, tenant)

    with transaction.atomic():
        if repeticao:
            if repeticao.frequencia not in RegraRepeticao.Frequencia.values:
                raise ErroFinanceiro("Frequência inválida.")
            regra = RegraRepeticao.objects.create(
                tenant=tenant, frequencia=repeticao.frequencia, data_inicio=vencimento,
                termina_em=repeticao.termina_em, ocorrencias=repeticao.ocorrencias,
                natureza=natureza, descricao=descricao, valor=valor, fornecedor=fornecedor,
                categoria=categoria, centro_custo=centro_custo,
            )
            gerar_ocorrencias(regra, usuario=usuario, observacao=observacao)
            return list(regra.ocorrencias_geradas.order_by("sequencia"))

        contas = []
        grupo = None
        for numero, parte in enumerate(_dividir(valor, parcelas), start=1):
            conta = Conta(
                tenant=tenant, natureza=natureza, valor=parte, observacao=observacao,
                descricao=descricao if parcelas == 1 else f"{descricao} ({numero}/{parcelas})",
                vencimento=somar_periodo(vencimento, "mensal", numero - 1) if vencimento else None,
                parcela=numero, parcelas=parcelas, criada_por=_usuario_valido(usuario), fornecedor=fornecedor,
                categoria=categoria, centro_custo=centro_custo,
            )
            if grupo:
                conta.grupo = grupo
            conta.save()
            grupo = conta.grupo
            registrar(tenant, Evento.Acao.LANCOU, usuario, conta=conta, dados=_retrato(conta))
            contas.append(conta)
        return contas


def _retrato(conta: Conta) -> dict:
    return {
        "descricao": conta.descricao,
        "valor": str(conta.valor),
        "vencimento": str(conta.vencimento) if conta.vencimento else None,
        "observacao": conta.observacao,
        "fornecedor": conta.fornecedor_id,
        "categoria": conta.categoria_id,
        "centro_custo": conta.centro_custo_id,
    }


FORMAS_CONFERIDAS = ("boleto", "pix")


def baixar(conta: Conta, usuario, *, conta_bancaria: ContaBancaria | None, data: dt.date, valor: Decimal,
           juros: Decimal = ZERO, multa: Decimal = ZERO, desconto: Decimal = ZERO, forma: str = "",
           conferencia=None, valor_retido: Decimal = ZERO) -> Baixa:
    """Paga (ou recebe) uma conta. Conta a pagar por boleto ou PIX só com a
    conferência liberada (GEN-111): o favorecido que o banco mostrou é o
    fornecedor do cadastro."""

    if forma and forma not in Baixa.Forma.values:
        raise ErroFinanceiro("Forma de pagamento inválida.")
    if conta.natureza == Conta.Natureza.PAGAR and forma in FORMAS_CONFERIDAS:
        if conferencia is None:
            raise ErroFinanceiro("Boleto e PIX só são pagos depois da conferência do favorecido.")
        if (conferencia.conta_id != conta.pk or conferencia.forma != forma
                or conferencia.resultado != "liberada" or conferencia.baixa_id):
            raise ErroFinanceiro("Esta conferência não libera este pagamento. Confira de novo.")
    if conta_bancaria is None:
        raise ErroFinanceiro("Escolha a conta bancária.")
    if not conta_bancaria.ativa:
        raise ErroFinanceiro("Conta bancária desativada não recebe movimento.")
    if conta.cancelada_em:
        raise ErroFinanceiro("Conta cancelada não recebe baixa.")
    if valor <= 0:
        raise ErroFinanceiro("O valor precisa ser maior que zero.")
    if min(juros, multa, desconto) < 0:
        raise ErroFinanceiro("Juros, multa e desconto não podem ser negativos.")
    valor_retido = valor_retido or ZERO
    if valor_retido < 0:
        raise ErroFinanceiro("O valor retido não pode ser negativo.")
    if valor_retido and conta.natureza != Conta.Natureza.RECEBER:
        raise ErroFinanceiro("Valor retido só existe no recebimento.")
    with transaction.atomic():
        conta = Conta.objects.select_for_update().get(pk=conta.pk)
        aberto = em_aberto(conta)
        if valor > aberto:
            raise ErroFinanceiro(f"O valor passa do que está em aberto (R$ {aberto}).")
        baixa = Baixa.objects.create(
            conta=conta, conta_bancaria=conta_bancaria, data=data, valor=valor, forma=forma,
            juros=juros, multa=multa, desconto=desconto, valor_retido=valor_retido,
            criada_por=_usuario_valido(usuario),
        )
        if conferencia is not None:
            # Trava: a mesma conferência não paga duas vezes.
            conferencia = type(conferencia).objects.select_for_update().get(pk=conferencia.pk)
            if conferencia.baixa_id:
                raise ErroFinanceiro("Esta conferência já foi usada. Confira de novo.")
            conferencia.baixa = baixa
            conferencia.save(update_fields=["baixa"])
        registrar(conta.tenant, Evento.Acao.BAIXOU, usuario, conta=conta, conta_bancaria=conta_bancaria,
                  dados={"baixa": baixa.pk, "data": str(data), "valor": str(valor), "juros": str(juros),
                         "multa": str(multa), "desconto": str(desconto), "forma": forma,
                         "conferencia": conferencia.pk if conferencia else None,
                         "valor_retido": str(valor_retido)})
        if conta.natureza == Conta.Natureza.RECEBER:
            transaction.on_commit(lambda: _avisar_retencao(conta, baixa))
    return baixa


def _avisar_retencao(conta: Conta, baixa: Baixa) -> None:
    from . import gestao

    try:
        gestao.avisar_retencao(conta, baixa)
    except Exception:  # o aviso nunca derruba o recebimento
        logger.exception("Financeiro: falha ao avisar retenção da conta %s", conta.pk)


def desfazer_baixa(baixa: Baixa, usuario, motivo: str) -> Baixa:
    motivo = _motivo_obrigatorio(motivo)
    if baixa.desfeita_em:
        raise ErroFinanceiro("Este pagamento já foi desfeito.")
    with transaction.atomic():
        baixa.desfeita_em = timezone.now()
        baixa.desfeita_por = _usuario_valido(usuario)
        baixa.motivo_desfazer = motivo
        baixa.save(update_fields=["desfeita_em", "desfeita_por", "motivo_desfazer"])
        registrar(baixa.conta.tenant, Evento.Acao.DESFEZ_BAIXA, usuario, motivo=motivo, conta=baixa.conta,
                  conta_bancaria=baixa.conta_bancaria, dados={"baixa": baixa.pk, "valor": str(baixa.valor)})
    return baixa


def cancelar_conta(conta: Conta, usuario, motivo: str) -> Conta:
    motivo = _motivo_obrigatorio(motivo)
    if conta.cancelada_em:
        raise ErroFinanceiro("Esta conta já foi cancelada.")
    if baixas_validas(conta).exists():
        raise ErroFinanceiro("Conta com pagamento não é cancelada: desfaça o pagamento antes.")
    with transaction.atomic():
        conta.cancelada_em = timezone.now()
        conta.cancelada_por = _usuario_valido(usuario)
        conta.motivo_cancelamento = motivo
        conta.save(update_fields=["cancelada_em", "cancelada_por", "motivo_cancelamento", "atualizada_em"])
        registrar(conta.tenant, Evento.Acao.CANCELOU, usuario, motivo=motivo, conta=conta)
    return conta


class Escopo:
    ESTA = "esta"
    PROXIMAS = "proximas"
    NAO_PAGAS = "nao_pagas"


EDITAVEIS = ("descricao", "valor", "vencimento", "observacao", "fornecedor", "categoria", "centro_custo")
# Classificar (categoria e centro) também vale para conta já paga: muda o
# relatório, não o dinheiro (GEN-112).
CLASSIFICACAO = {"categoria", "centro_custo"}


def _pode_editar(conta: Conta) -> bool:
    return not conta.cancelada_em and not baixas_validas(conta).exists()


def editar_conta(conta: Conta, usuario, *, escopo: str = Escopo.ESTA, **campos) -> list[Conta]:
    """Edita uma conta. Numa série, como no calendário: só esta, esta e as
    próximas, ou todas as não pagas. Conta paga ou cancelada nunca muda."""

    from . import gestao

    campos = {k: v for k, v in campos.items() if k in EDITAVEIS}
    if "valor" in campos and campos["valor"] <= 0:
        raise ErroFinanceiro("O valor precisa ser maior que zero.")
    if "categoria" in campos:
        mesma = campos["categoria"] is not None and campos["categoria"].pk == conta.categoria_id
        campos["categoria"] = gestao.validar_categoria(campos["categoria"], conta.natureza, nova=not mesma)
    if "centro_custo" in campos:
        mesmo = campos["centro_custo"] is not None and campos["centro_custo"].pk == conta.centro_custo_id
        campos["centro_custo"] = gestao.validar_centro(campos["centro_custo"], conta.tenant, nova=not mesmo)
    if conta.cancelada_em:
        raise ErroFinanceiro("Conta cancelada não é editada.")
    so_classifica = bool(campos) and set(campos) <= CLASSIFICACAO
    if baixas_validas(conta).exists() and not so_classifica:
        raise ErroFinanceiro("Conta com pagamento não é editada: desfaça o pagamento antes.")
    if conta.regra_id and "vencimento" in campos and campos["vencimento"] is None:
        raise ErroFinanceiro("Ocorrência de uma série precisa de data.")

    if not conta.regra_id or escopo == Escopo.ESTA:
        alvos = [conta]
    elif escopo == Escopo.PROXIMAS:
        alvos = [c for c in conta.regra.ocorrencias_geradas.filter(sequencia__gte=conta.sequencia)
                 if c.pk == conta.pk or _pode_editar(c)]
    elif escopo == Escopo.NAO_PAGAS:
        alvos = [c for c in conta.regra.ocorrencias_geradas.all() if c.pk == conta.pk or _pode_editar(c)]
    else:
        raise ErroFinanceiro("Escopo inválido: use esta, proximas ou nao_pagas.")

    deslocamento = None
    if "vencimento" in campos and conta.vencimento and campos["vencimento"]:
        deslocamento = campos["vencimento"] - conta.vencimento

    with transaction.atomic():
        for alvo in alvos:
            antes = _retrato(alvo)
            for campo, valor in campos.items():
                if campo == "vencimento" and alvo.pk != conta.pk and deslocamento is not None:
                    alvo.vencimento = alvo.vencimento + deslocamento
                else:
                    setattr(alvo, campo, valor)
            alvo.save()
            registrar(alvo.tenant, Evento.Acao.EDITOU, usuario, conta=alvo,
                      dados={"antes": antes, "depois": _retrato(alvo), "escopo": escopo})
        if conta.regra_id and escopo in (Escopo.PROXIMAS, Escopo.NAO_PAGAS):
            regra = conta.regra
            regra.descricao = campos.get("descricao", regra.descricao)
            regra.valor = campos.get("valor", regra.valor)
            regra.fornecedor = campos.get("fornecedor", regra.fornecedor)
            regra.categoria = campos.get("categoria", regra.categoria)
            regra.centro_custo = campos.get("centro_custo", regra.centro_custo)
            if deslocamento:
                regra.data_inicio = regra.data_inicio + deslocamento
            regra.save()
    return alvos


# ---------- repetição ----------


def gerar_ocorrencias(regra: RegraRepeticao, *, referencia: dt.date | None = None, usuario=None,
                      observacao: str = "") -> int:
    """Cria as ocorrências que faltam até 12 meses à frente. Rodar de novo
    não duplica (`ocorrencia_unica_por_regra`)."""

    limite = somar_periodo(referencia or hoje(), "mensal", MESES_A_FRENTE)
    feitas = set(regra.ocorrencias_geradas.values_list("sequencia", flat=True))
    criadas = 0
    sequencia = 1
    while True:
        if regra.ocorrencias and sequencia > regra.ocorrencias:
            break
        data = somar_periodo(regra.data_inicio, regra.frequencia, sequencia - 1)
        if data > limite or (regra.termina_em and data > regra.termina_em):
            break
        if sequencia not in feitas:
            conta = Conta.objects.create(
                tenant=regra.tenant, natureza=regra.natureza, descricao=regra.descricao, valor=regra.valor,
                vencimento=data, regra=regra, sequencia=sequencia, observacao=observacao,
                fornecedor=regra.fornecedor, categoria=regra.categoria, centro_custo=regra.centro_custo,
                criada_por=_usuario_valido(usuario),
            )
            registrar(regra.tenant, Evento.Acao.LANCOU, usuario, conta=conta,
                      dados={**_retrato(conta), "repeticao": regra.frequencia, "sequencia": sequencia})
            criadas += 1
        sequencia += 1
    return criadas


def manter_repeticoes(referencia: dt.date | None = None) -> int:
    """A tarefa diária: toda série com 12 meses à frente."""

    return sum(gerar_ocorrencias(regra, referencia=referencia) for regra in RegraRepeticao.objects.all())


# ---------- calendário ----------


def _resumo(conta: Conta, referencia: dt.date) -> dict:
    sit = situacao(conta, referencia)
    return {
        "id": conta.pk,
        "descricao": conta.descricao,
        "natureza": conta.natureza,
        "valor": str(conta.valor),
        "em_aberto": str(em_aberto(conta)),
        "vencimento": str(conta.vencimento) if conta.vencimento else None,
        "situacao": sit,
        "situacao_rotulo": ROTULOS_SITUACAO[sit],
    }


def calendario(tenant, ano: int, mes: int, referencia: dt.date | None = None) -> dict:
    """O mês dia a dia. Dia que já passou: o realizado (baixas daquele dia)
    e o saldo real. Hoje em diante: o previsto (o que está em aberto) e o
    saldo previsto; as vencidas e não pagas pesam sobre hoje."""

    referencia = referencia or hoje()
    contas_bancarias = list(ContaBancaria.objects.do_tenant(tenant))
    saldo_hoje = sum((saldo(cb, referencia) for cb in contas_bancarias), ZERO)

    contas = list(Conta.objects.do_tenant(tenant).filter(cancelada_em__isnull=True))
    abertas = [(c, em_aberto(c)) for c in contas]
    abertas = [(c, a) for c, a in abertas if a > 0]

    def previsto(dia: dt.date, natureza: str) -> Decimal:
        return sum(
            (a for c, a in abertas if c.natureza == natureza and c.vencimento
             and (c.vencimento == dia or (dia == referencia and c.vencimento < referencia))),
            ZERO,
        )

    baixas_mes = Baixa.objects.filter(
        conta__tenant=tenant, desfeita_em__isnull=True, conta__cancelada_em__isnull=True,
        data__year=ano, data__month=mes,
    ).select_related("conta")

    def liquido(dia: dt.date) -> Decimal:
        return previsto(dia, Conta.Natureza.RECEBER) - previsto(dia, Conta.Natureza.PAGAR)

    # Mês futuro: o saldo chega ao dia 1 já com o previsto de hoje até a véspera.
    primeiro = dt.date(ano, mes, 1)
    acumulado = saldo_hoje + sum(
        (liquido(d) for d in _dias_entre(referencia, primeiro - dt.timedelta(days=1))), ZERO
    )

    dias = []
    for numero in range(1, calendar.monthrange(ano, mes)[1] + 1):
        dia = dt.date(ano, mes, numero)
        if dia < referencia:
            do_dia = [b for b in baixas_mes if b.data == dia]
            entradas = sum((b.movimento for b in do_dia if b.conta.natureza == Conta.Natureza.RECEBER), ZERO)
            saidas = sum((b.movimento for b in do_dia if b.conta.natureza == Conta.Natureza.PAGAR), ZERO)
            saldo_dia = sum((saldo(cb, dia) for cb in contas_bancarias), ZERO)
            realizado = True
        else:
            entradas = previsto(dia, Conta.Natureza.RECEBER)
            saidas = previsto(dia, Conta.Natureza.PAGAR)
            acumulado += entradas - saidas
            saldo_dia = acumulado
            realizado = False
        dias.append({
            "data": str(dia),
            "entradas": str(entradas),
            "saidas": str(saidas),
            "saldo": str(saldo_dia),
            "negativo": saldo_dia < 0,
            "realizado": realizado,
            "contas": [_resumo(c, referencia) for c in contas if c.vencimento == dia],
        })

    return {
        "mes": f"{ano:04d}-{mes:02d}",
        "hoje": str(referencia),
        "saldo_atual": str(saldo_hoje),
        "dias": dias,
        "sem_data": [_resumo(c, referencia) for c, _ in abertas if c.vencimento is None]
        + _a_entregar(tenant),
        "vencidas": [_resumo(c, referencia) for c, _ in abertas if c.vencimento and c.vencimento < referencia],
    }


def _a_entregar(tenant) -> list[dict]:
    from .licitacao import a_entregar_sem_data

    return a_entregar_sem_data(tenant)


def _dias_entre(inicio: dt.date, fim: dt.date):
    dia = inicio
    while dia <= fim:
        yield dia
        dia += dt.timedelta(days=1)
