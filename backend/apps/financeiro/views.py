"""Endpoints do financeiro-base, sob `/api/financeiro/`.

- `GET/POST contas-bancarias/`; `GET/PUT/DELETE contas-bancarias/<id>/`
  (DELETE desativa quando há movimento — 200 — e apaga quando não há — 204).
- `GET/POST transferencias/`; `POST transferencias/<id>/desfazer/` (motivo).
- `GET/POST contas/` (filtros: natureza, situacao, de, ate, q, conta_bancaria);
  `GET/PUT contas/<id>/` (PUT aceita `escopo` numa série).
- `POST contas/<id>/baixas/`, `POST contas/<id>/cancelar/`,
  `POST baixas/<id>/desfazer/` — cancelar e desfazer pedem motivo.
- `GET contas/<id>/historico/`; `GET/POST contas/<id>/anexos/`,
  `DELETE anexos/<id>/`, `GET anexos/<id>/download/`.
- `GET calendario/?mes=AAAA-MM`.

A regra mora em `servicos.py`; aqui só se traduz HTTP.
"""

from __future__ import annotations

import datetime as dt

from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.pagination import PageNumberPagination
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.armazenamento.base import ErroArmazenamento
from apps.armazenamento.caminhos import caminho
from apps.armazenamento.servico import armazenamento_do_tenant
from apps.documentos.upload import ErroUpload, validar
from apps.tenants.atual import tenant_atual

from . import seguranca, servicos
from .boleto import BoletoInvalido
from .boleto import ler as ler_boleto
from .models import (
    ZERO,
    AnexoConta,
    Baixa,
    Categoria,
    CentroCusto,
    ConferenciaPagamento,
    Conta,
    ContaBancaria,
    Evento,
    RegraRepeticao,
    Transferencia,
)
from .servicos import ErroFinanceiro


class Paginacao(PageNumberPagination):
    page_size = 50
    page_size_query_param = "tamanho"
    max_page_size = 200


def _erro(erro: Exception, status: int = 400) -> Response:
    return Response({"detail": str(erro)}, status=status)


def _dados(serializer_cls, request: Request, **extra) -> dict:
    serializer = serializer_cls(data=request.data, **extra)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


Dinheiro = lambda **kw: serializers.DecimalField(max_digits=18, decimal_places=2, **kw)  # noqa: E731


# ---------- contas bancárias ----------


def _conta_bancaria_json(conta: ContaBancaria) -> dict:
    return {
        "id": conta.pk,
        "nome": conta.nome,
        "saldo_inicial": str(conta.saldo_inicial),
        "data_saldo_inicial": str(conta.data_saldo_inicial),
        "saldo_atual": str(servicos.saldo(conta)),
        "ativa": conta.ativa,
        "recebe_dos_orgaos": conta.recebe_dos_orgaos,
        "numero_conta": conta.numero_conta,
        "tem_movimento": servicos.tem_movimento(conta),
    }


class ContaBancariaEntrada(serializers.Serializer):
    nome = serializers.CharField(max_length=120)
    saldo_inicial = Dinheiro(default=ZERO)
    data_saldo_inicial = serializers.DateField()
    recebe_dos_orgaos = serializers.BooleanField(default=False)
    numero_conta = serializers.CharField(max_length=40, required=False, allow_blank=True, default="")


class ContaBancariaEdicao(serializers.Serializer):
    nome = serializers.CharField(max_length=120, required=False)
    saldo_inicial = Dinheiro(required=False)
    data_saldo_inicial = serializers.DateField(required=False)
    ativa = serializers.BooleanField(required=False)
    recebe_dos_orgaos = serializers.BooleanField(required=False)
    numero_conta = serializers.CharField(max_length=40, required=False, allow_blank=True)


def _contas_bancarias(request: Request):
    return ContaBancaria.objects.do_tenant(tenant_atual(request))


class ContasBancariasView(APIView):
    def get(self, request: Request) -> Response:
        contas = _contas_bancarias(request).order_by("-ativa", "nome")
        if request.query_params.get("ativas") == "1":
            contas = contas.filter(ativa=True)
        return Response([_conta_bancaria_json(c) for c in contas])

    def post(self, request: Request) -> Response:
        dados = _dados(ContaBancariaEntrada, request)
        recebe = dados.pop("recebe_dos_orgaos")
        try:
            conta = servicos.criar_conta_bancaria(tenant_atual(request), request.user, **dados)
        except ErroFinanceiro as erro:
            return _erro(erro)
        if recebe:  # GEN-110: desmarca as outras contas
            conta = servicos.editar_conta_bancaria(conta, request.user, recebe_dos_orgaos=True)
        return Response(_conta_bancaria_json(conta), status=201)


class ContaBancariaView(APIView):
    def get(self, request: Request, pk: int) -> Response:
        return Response(_conta_bancaria_json(get_object_or_404(_contas_bancarias(request), pk=pk)))

    def put(self, request: Request, pk: int) -> Response:
        conta = get_object_or_404(_contas_bancarias(request), pk=pk)
        dados = _dados(ContaBancariaEdicao, request)
        try:
            servicos.editar_conta_bancaria(conta, request.user, **dados)
        except ErroFinanceiro as erro:
            return _erro(erro)
        return Response(_conta_bancaria_json(conta))

    def delete(self, request: Request, pk: int) -> Response:
        conta = get_object_or_404(_contas_bancarias(request), pk=pk)
        if servicos.remover_conta_bancaria(conta, request.user) == "removida":
            return Response(status=204)
        return Response(_conta_bancaria_json(conta))


# ---------- transferências ----------


def _transferencia_json(t: Transferencia) -> dict:
    return {
        "id": t.pk,
        "origem": {"id": t.origem_id, "nome": t.origem.nome},
        "destino": {"id": t.destino_id, "nome": t.destino.nome},
        "valor": str(t.valor),
        "data": str(t.data),
        "descricao": t.descricao,
        "desfeita_em": t.desfeita_em,
        "motivo_desfazer": t.motivo_desfazer,
    }


class TransferenciaEntrada(serializers.Serializer):
    origem = serializers.IntegerField()
    destino = serializers.IntegerField()
    valor = Dinheiro()
    data = serializers.DateField()
    descricao = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class MotivoEntrada(serializers.Serializer):
    motivo = serializers.CharField(allow_blank=True, required=False, default="")


class TransferenciasView(APIView):
    def get(self, request: Request) -> Response:
        transferencias = (
            Transferencia.objects.do_tenant(tenant_atual(request))
            .select_related("origem", "destino")
            .order_by("-data", "-pk")
        )
        paginador = Paginacao()
        pagina = paginador.paginate_queryset(transferencias, request, view=self)
        return paginador.get_paginated_response([_transferencia_json(t) for t in pagina])

    def post(self, request: Request) -> Response:
        dados = _dados(TransferenciaEntrada, request)
        contas = _contas_bancarias(request)
        origem = get_object_or_404(contas, pk=dados.pop("origem"))
        destino = get_object_or_404(contas, pk=dados.pop("destino"))
        try:
            t = servicos.transferir(tenant_atual(request), request.user, origem=origem, destino=destino, **dados)
        except ErroFinanceiro as erro:
            return _erro(erro)
        return Response(_transferencia_json(t), status=201)


class DesfazerTransferenciaView(APIView):
    def post(self, request: Request, pk: int) -> Response:
        t = get_object_or_404(Transferencia.objects.do_tenant(tenant_atual(request)), pk=pk)
        try:
            servicos.desfazer_transferencia(t, request.user, _dados(MotivoEntrada, request)["motivo"])
        except ErroFinanceiro as erro:
            return _erro(erro)
        return Response(_transferencia_json(t))


# ---------- contas ----------


def _baixa_json(b: Baixa) -> dict:
    return {
        "id": b.pk,
        "conta_bancaria": {"id": b.conta_bancaria_id, "nome": b.conta_bancaria.nome},
        "data": str(b.data),
        "valor": str(b.valor),
        "juros": str(b.juros),
        "multa": str(b.multa),
        "desconto": str(b.desconto),
        "movimento": str(b.movimento),
        "forma": b.forma,
        "valor_retido": str(b.valor_retido),
        "desfeita_em": b.desfeita_em,
        "motivo_desfazer": b.motivo_desfazer,
    }


def _fornecedor_json(fornecedor) -> dict | None:
    if fornecedor is None:
        return None
    return {"id": fornecedor.pk, "nome": fornecedor.nome, "cnpj": fornecedor.cnpj}


def _conta_json(conta: Conta, completo: bool = False) -> dict:
    sit = servicos.situacao(conta)
    dados = {
        "id": conta.pk,
        "natureza": conta.natureza,
        "descricao": conta.descricao,
        "valor": str(conta.valor),
        "valor_pago": str(servicos.valor_pago(conta)),
        "em_aberto": str(servicos.em_aberto(conta)),
        "vencimento": str(conta.vencimento) if conta.vencimento else None,
        "situacao": sit,
        "situacao_rotulo": servicos.ROTULOS_SITUACAO[sit],
        "parcela": conta.parcela,
        "parcelas": conta.parcelas,
        "repete": (
            {"frequencia": conta.regra.frequencia, "sequencia": conta.sequencia} if conta.regra_id else None
        ),
        "observacao": conta.observacao,
        "cancelada_em": conta.cancelada_em,
        "motivo_cancelamento": conta.motivo_cancelamento,
        "fornecedor": _fornecedor_json(seguranca.fornecedor_da_conta(conta)),
        "sugestao_pix": seguranca.sugestao_pix(conta),
        "categoria": {"id": conta.categoria_id, "nome": conta.categoria.nome},
        "centro_custo": {"id": conta.centro_custo_id, "nome": conta.centro_custo.nome},
    }
    if completo:
        dados["baixas"] = [_baixa_json(b) for b in conta.baixas.select_related("conta_bancaria").order_by("data", "pk")]
        dados["anexos"] = [_anexo_json(a) for a in conta.anexos.order_by("-enviado_em")]
    return dados


class RepeticaoEntrada(serializers.Serializer):
    frequencia = serializers.ChoiceField(choices=RegraRepeticao.Frequencia.choices)
    termina_em = serializers.DateField(required=False, allow_null=True, default=None)
    ocorrencias = serializers.IntegerField(required=False, allow_null=True, default=None, min_value=1)


class ContaEntrada(serializers.Serializer):
    natureza = serializers.ChoiceField(choices=Conta.Natureza.choices)
    descricao = serializers.CharField(max_length=255)
    valor = Dinheiro()
    vencimento = serializers.DateField(required=False, allow_null=True, default=None)
    parcelas = serializers.IntegerField(required=False, default=1, min_value=1, max_value=120)
    observacao = serializers.CharField(required=False, allow_blank=True, default="")
    repeticao = RepeticaoEntrada(required=False, allow_null=True, default=None)
    fornecedor = serializers.IntegerField(required=False, allow_null=True, default=None)
    categoria = serializers.IntegerField(required=False, allow_null=True, default=None)
    centro_custo = serializers.IntegerField(required=False, allow_null=True, default=None)


class ContaEdicao(serializers.Serializer):
    descricao = serializers.CharField(max_length=255, required=False)
    valor = Dinheiro(required=False)
    vencimento = serializers.DateField(required=False, allow_null=True)
    observacao = serializers.CharField(required=False, allow_blank=True)
    fornecedor = serializers.IntegerField(required=False, allow_null=True)
    categoria = serializers.IntegerField(required=False, allow_null=True)
    centro_custo = serializers.IntegerField(required=False, allow_null=True)
    escopo = serializers.ChoiceField(
        choices=[servicos.Escopo.ESTA, servicos.Escopo.PROXIMAS, servicos.Escopo.NAO_PAGAS],
        required=False, default=servicos.Escopo.ESTA,
    )


def _contas(request: Request):
    return Conta.objects.do_tenant(tenant_atual(request)).select_related(
        "regra", "fornecedor", "nota__fornecedor", "categoria", "centro_custo"
    )


def _filtrar(request: Request, contas):
    p = request.query_params
    if p.get("natureza") in Conta.Natureza.values:
        contas = contas.filter(natureza=p["natureza"])
    if p.get("q"):
        contas = contas.filter(Q(descricao__icontains=p["q"]) | Q(observacao__icontains=p["q"]))
    for campo, lookup in (("de", "vencimento__gte"), ("ate", "vencimento__lte")):
        if p.get(campo):
            try:
                contas = contas.filter(**{lookup: dt.date.fromisoformat(p[campo])})
            except ValueError:
                pass
    if p.get("conta_bancaria"):
        contas = contas.filter(baixas__conta_bancaria_id=p["conta_bancaria"], baixas__desfeita_em__isnull=True)
    for campo in ("categoria", "centro_custo"):
        if p.get(campo, "").isdigit():
            contas = contas.filter(**{f"{campo}_id": int(p[campo])})
    contas = contas.distinct().order_by("vencimento", "pk")
    situacoes = set(filter(None, p.get("situacao", "").split(",")))
    if situacoes:
        hoje = servicos.hoje()
        contas = [c for c in contas if servicos.situacao(c, hoje) in situacoes]
    return contas


class ContasView(APIView):
    def get(self, request: Request) -> Response:
        paginador = Paginacao()
        pagina = paginador.paginate_queryset(_filtrar(request, _contas(request)), request, view=self)
        return paginador.get_paginated_response([_conta_json(c) for c in pagina])

    def post(self, request: Request) -> Response:
        dados = _dados(ContaEntrada, request)
        repeticao = dados.pop("repeticao")
        dados["fornecedor"] = _fornecedor(dados["fornecedor"])
        dados["categoria"] = _categoria(request, dados["categoria"])
        dados["centro_custo"] = _centro(request, dados["centro_custo"])
        try:
            contas = servicos.lancar_conta(
                tenant_atual(request), request.user,
                repeticao=servicos.Repeticao(**repeticao) if repeticao else None, **dados,
            )
        except ErroFinanceiro as erro:
            return _erro(erro)
        return Response([_conta_json(c) for c in contas], status=201)


class ContaView(APIView):
    def get(self, request: Request, pk: int) -> Response:
        return Response(_conta_json(get_object_or_404(_contas(request), pk=pk), completo=True))

    def put(self, request: Request, pk: int) -> Response:
        conta = get_object_or_404(_contas(request), pk=pk)
        dados = _dados(ContaEdicao, request)
        if "fornecedor" in dados:
            dados["fornecedor"] = _fornecedor(dados["fornecedor"])
        if "categoria" in dados:
            dados["categoria"] = _categoria(request, dados["categoria"])
        if "centro_custo" in dados:
            dados["centro_custo"] = _centro(request, dados["centro_custo"])
        try:
            alteradas = servicos.editar_conta(conta, request.user, **dados)
        except ErroFinanceiro as erro:
            return _erro(erro)
        conta.refresh_from_db()
        return Response({"conta": _conta_json(conta, completo=True), "alteradas": len(alteradas)})


class BaixaEntrada(serializers.Serializer):
    conta_bancaria = serializers.IntegerField(required=False, allow_null=True, default=None)
    forma = serializers.ChoiceField(choices=Baixa.Forma.choices, required=False, allow_blank=True, default="")
    conferencia = serializers.IntegerField(required=False, allow_null=True, default=None)
    data = serializers.DateField()
    valor = Dinheiro()
    juros = Dinheiro(required=False, default=ZERO)
    multa = Dinheiro(required=False, default=ZERO)
    desconto = Dinheiro(required=False, default=ZERO)
    valor_retido = Dinheiro(required=False, default=ZERO)


class BaixasView(APIView):
    def post(self, request: Request, pk: int) -> Response:
        conta = get_object_or_404(_contas(request), pk=pk)
        dados = _dados(BaixaEntrada, request)
        id_banco = dados.pop("conta_bancaria")
        conta_bancaria = get_object_or_404(_contas_bancarias(request), pk=id_banco) if id_banco else None
        id_conferencia = dados.pop("conferencia")
        dados["conferencia"] = (
            get_object_or_404(ConferenciaPagamento.objects.do_tenant(tenant_atual(request)), pk=id_conferencia)
            if id_conferencia else None
        )
        try:
            servicos.baixar(conta, request.user, conta_bancaria=conta_bancaria, **dados)
        except ErroFinanceiro as erro:
            return _erro(erro)
        return Response(_conta_json(conta, completo=True), status=201)


class CancelarView(APIView):
    def post(self, request: Request, pk: int) -> Response:
        conta = get_object_or_404(_contas(request), pk=pk)
        try:
            servicos.cancelar_conta(conta, request.user, _dados(MotivoEntrada, request)["motivo"])
        except ErroFinanceiro as erro:
            return _erro(erro)
        return Response(_conta_json(conta, completo=True))


class DesfazerBaixaView(APIView):
    def post(self, request: Request, pk: int) -> Response:
        baixa = get_object_or_404(
            Baixa.objects.filter(conta__tenant=tenant_atual(request)).select_related("conta"), pk=pk
        )
        try:
            servicos.desfazer_baixa(baixa, request.user, _dados(MotivoEntrada, request)["motivo"])
        except ErroFinanceiro as erro:
            return _erro(erro)
        return Response(_conta_json(baixa.conta, completo=True))


class HistoricoView(APIView):
    def get(self, request: Request, pk: int) -> Response:
        conta = get_object_or_404(_contas(request), pk=pk)
        return Response([
            {
                "id": e.pk,
                "acao": e.acao,
                "acao_rotulo": e.get_acao_display(),
                "quem": e.usuario_nome,
                "quando": e.quando,
                "motivo": e.motivo,
                "dados": e.dados,
            }
            for e in conta.eventos.order_by("-quando", "-pk")
        ])


# ---------- anexos ----------


def _anexo_json(a: AnexoConta) -> dict:
    return {"id": a.pk, "nome": a.nome_original, "tamanho": a.tamanho, "enviado_em": a.enviado_em}


class AnexosView(APIView):
    def get(self, request: Request, pk: int) -> Response:
        conta = get_object_or_404(_contas(request), pk=pk)
        return Response([_anexo_json(a) for a in conta.anexos.order_by("-enviado_em")])

    def post(self, request: Request, pk: int) -> Response:
        conta = get_object_or_404(_contas(request), pk=pk)
        arquivo = request.FILES.get("arquivo")
        if arquivo is None:
            return Response({"detail": "Envie o arquivo no campo `arquivo`."}, status=400)
        tenant = tenant_atual(request)
        try:
            ext = validar(arquivo)
            armazenamento = armazenamento_do_tenant(tenant)
        except ErroUpload as erro:
            return _erro(erro)
        except ErroArmazenamento as erro:
            return _erro(erro, 503)
        anexo = AnexoConta.objects.create(
            tenant=tenant, conta=conta, arquivo="", nome_original=arquivo.name, tamanho=arquivo.size,
            content_type=arquivo.content_type or "",
            enviado_por=request.user if request.user.is_authenticated else None,
        )
        destino = caminho(tenant, "financeiro", str(conta.pk), f"{anexo.pk}.{ext}")
        anexo.arquivo = armazenamento.salvar(destino, arquivo, content_type=arquivo.content_type or "")
        anexo.save(update_fields=["arquivo"])
        servicos.registrar(tenant, Evento.Acao.ANEXOU, request.user, conta=conta,
                           dados={"anexo": anexo.pk, "nome": anexo.nome_original})
        return Response(_anexo_json(anexo), status=201)


def _anexo(request: Request, pk: int) -> AnexoConta:
    return get_object_or_404(AnexoConta.objects.filter(tenant=tenant_atual(request)), pk=pk)


class AnexoView(APIView):
    def delete(self, request: Request, pk: int) -> Response:
        anexo = _anexo(request, pk)
        if anexo.conta.cancelada_em or servicos.situacao(anexo.conta) == servicos.Situacao.PAGA:
            return Response({"detail": "O comprovante de conta paga ou cancelada fica guardado."}, status=400)
        try:
            armazenamento_do_tenant(anexo.tenant).remover(anexo.arquivo)
        except ErroArmazenamento:
            pass  # o registro sai do mesmo jeito; o arquivo órfão não aparece em lugar nenhum
        servicos.registrar(anexo.tenant, Evento.Acao.ANEXOU, request.user, conta=anexo.conta,
                           motivo="anexo removido", dados={"anexo": anexo.pk, "nome": anexo.nome_original})
        anexo.delete()
        return Response(status=204)


class AnexoDownloadView(APIView):
    """URL assinada em JSON, como em `apps.documentos` — o bucket nunca é público."""

    def get(self, request: Request, pk: int) -> Response:
        anexo = _anexo(request, pk)
        try:
            url = armazenamento_do_tenant(anexo.tenant).url_temporaria(anexo.arquivo)
        except ErroArmazenamento as erro:
            return _erro(erro, 503)
        return Response({"url": url, "nome": anexo.nome_original})


# ---------- calendário ----------


class CalendarioView(APIView):
    def get(self, request: Request) -> Response:
        hoje = servicos.hoje()
        try:
            ano, mes = (int(x) for x in request.query_params.get("mes", f"{hoje:%Y-%m}").split("-"))
            dt.date(ano, mes, 1)
        except ValueError:
            return Response({"detail": "Use mes=AAAA-MM."}, status=400)
        return Response(servicos.calendario(tenant_atual(request), ano, mes, hoje))


# ---------- Segurança (GEN-111) ----------


def _categoria(request: Request, pk: int | None):
    return get_object_or_404(Categoria.objects.do_tenant(tenant_atual(request)), pk=pk) if pk else None


def _centro(request: Request, pk: int | None):
    return get_object_or_404(CentroCusto.objects.do_tenant(tenant_atual(request)), pk=pk) if pk else None


def _fornecedor(pk: int | None):
    from apps.fornecedores.models import Fornecedor

    return get_object_or_404(Fornecedor, pk=pk) if pk else None


def _boleto_json(b) -> dict:
    return {"tipo": b.tipo, "banco": b.banco, "banco_nome": b.banco_nome,
            "valor": str(b.valor) if b.valor is not None else None,
            "vencimento": str(b.vencimento) if b.vencimento else None}


class LerBoletoView(APIView):
    """`POST boletos/ler/` `{linha}` — só lê; nada é gravado."""

    def post(self, request: Request) -> Response:
        try:
            return Response(_boleto_json(ler_boleto(request.data.get("linha", ""), servicos.hoje())))
        except BoletoInvalido as erro:
            return _erro(erro)


class ConferenciaEntrada(serializers.Serializer):
    forma = serializers.ChoiceField(choices=["boleto", "pix"])
    linha = serializers.CharField(required=False, allow_blank=True, default="", max_length=80)
    favorecido_nome = serializers.CharField(required=False, allow_blank=True, default="", max_length=255)
    favorecido_documento = serializers.CharField(required=False, allow_blank=True, default="", max_length=30)
    motivo = serializers.CharField(required=False, allow_blank=True, default="")


MENSAGEM_DO_RESULTADO = {
    "liberada": "Conferido. Pode pagar.",
    "divergente": "O boleto tem diferenças. Para seguir, escreva o motivo.",
    "bloqueada": "O banco vai pagar para OUTRA empresa: não pague. Fale com o fornecedor por um telefone conhecido.",
}


class ConferenciasView(APIView):
    """`POST contas/<id>/conferencias/` — registra a conferência do boleto ou
    PIX. Responde 201 com o resultado (liberada, divergente ou bloqueada)."""

    def post(self, request: Request, pk: int) -> Response:
        conta = get_object_or_404(_contas(request), pk=pk)
        try:
            c = seguranca.conferir(conta, request.user, **_dados(ConferenciaEntrada, request))
        except ErroFinanceiro as erro:
            return _erro(erro)
        return Response({
            "id": c.pk, "resultado": c.resultado, "mensagem": MENSAGEM_DO_RESULTADO[c.resultado],
            "divergencias": c.divergencias, "tipo_boleto": c.tipo_boleto,
            "banco": c.banco, "valor_lido": str(c.valor_lido) if c.valor_lido is not None else None,
            "vencimento_lido": str(c.vencimento_lido) if c.vencimento_lido else None,
        }, status=201)

