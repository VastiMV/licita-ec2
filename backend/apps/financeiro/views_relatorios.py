"""API dos relatórios do financeiro (GEN-113): conciliação OFX, resultado do
mês e planilha para o contador. A regra mora em `conciliacao.py` e
`relatorios.py`."""

from __future__ import annotations

from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.fornecedores.models import Fornecedor
from apps.licitacoes.models import nome_de_usuario
from apps.tenants.atual import tenant_atual

from . import conciliacao, relatorios
from .models import Baixa, Categoria, CentroCusto, Conta, ContaBancaria, MovimentoBanco, Transferencia
from .servicos import ErroFinanceiro, em_aberto
from .views_gestao import _dados, _texto

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
CONCILIADOS_NA_TELA = 100


def _erro(erro: Exception) -> Response:
    return Response({"detail": str(erro)}, status=400)


# ---------- JSON ----------


def _baixa_json(b: Baixa) -> dict:
    return {
        "id": b.pk, "conta": b.conta_id, "descricao": b.conta.descricao, "data": b.data,
        "valor": b.movimento, "natureza": b.conta.natureza,
    }


def _transferencia_json(t: Transferencia) -> dict:
    return {
        "id": t.pk, "data": t.data, "valor": t.valor, "origem": t.origem.nome, "destino": t.destino.nome,
        "descricao": t.descricao,
    }


def _conta_json(c: Conta) -> dict:
    return {"id": c.pk, "descricao": c.descricao, "vencimento": c.vencimento, "em_aberto": em_aberto(c),
            "natureza": c.natureza}


def _movimento_json(m: MovimentoBanco, com_opcoes: bool = False) -> dict:
    dados = {
        "id": m.pk,
        "data": m.data,
        "valor": m.valor,
        "descricao": m.descricao,
        "tipo": m.tipo,
        "conciliado": m.conciliado,
        "automatico": m.automatico,
        "casado_em": m.casado_em.isoformat() if m.casado_em else None,
        "casado_por": nome_de_usuario(m.casado_por) if m.casado_por else ("sistema" if m.automatico else None),
        "baixa": _baixa_json(m.baixa) if m.baixa_id else None,
        "transferencia": _transferencia_json(m.transferencia) if m.transferencia_id else None,
    }
    if com_opcoes:
        o = conciliacao.opcoes(m)
        dados["opcoes"] = {
            "baixas": [_baixa_json(b) for b in o["baixas"]],
            "transferencias": [_transferencia_json(t) for t in o["transferencias"]],
            "contas_em_aberto": [_conta_json(c) for c in o["contas_em_aberto"]],
        }
    return _texto(dados)


def _contas_bancarias(request: Request):
    return ContaBancaria.objects.do_tenant(tenant_atual(request))


def _movimentos(request: Request):
    return MovimentoBanco.objects.do_tenant(tenant_atual(request)).select_related(
        "baixa__conta", "transferencia__origem", "transferencia__destino", "casado_por", "conta_bancaria"
    )


def _tela(conta_bancaria: ContaBancaria, request: Request) -> dict:
    movimentos = _movimentos(request).filter(conta_bancaria=conta_bancaria)
    pendentes = movimentos.filter(baixa__isnull=True, transferencia__isnull=True).order_by("data", "id")
    conciliados = movimentos.exclude(baixa__isnull=True, transferencia__isnull=True).order_by("-data", "-id")
    return {
        "resumo": _texto(conciliacao.resumo(conta_bancaria)),
        "pendentes": [_movimento_json(m, com_opcoes=True) for m in pendentes],
        "conciliados": [_movimento_json(m) for m in conciliados[:CONCILIADOS_NA_TELA]],
    }


# ---------- conciliação ----------


class ImportarOfxView(APIView):
    """`POST /api/financeiro/conciliacao/importar/` — arquivo no campo `arquivo`."""

    def post(self, request: Request) -> Response:
        arquivo = request.FILES.get("arquivo")
        if arquivo is None:
            return Response({"detail": "Envie o arquivo OFX no campo `arquivo`."}, status=400)
        if arquivo.size > conciliacao.TAMANHO_MAXIMO:
            return Response({"detail": "O arquivo passa de 5 MB. Exporte um período menor do banco."}, status=400)
        try:
            importacao = conciliacao.importar(tenant_atual(request), request.user, arquivo.read(), arquivo.name)
        except ErroFinanceiro as erro:
            return _erro(erro)
        return Response(
            {
                "importacao": _texto({
                    "id": importacao.pk, "conta_bancaria": importacao.conta_bancaria_id,
                    "novos": importacao.novos, "repetidos": importacao.repetidos,
                    "inicio": importacao.inicio, "fim": importacao.fim,
                }),
                **_tela(importacao.conta_bancaria, request),
            },
            status=201,
        )


class ConciliacaoView(APIView):
    """`GET /api/financeiro/conciliacao/<conta bancária>/` — resumo, pendentes
    (com as opções de cada um) e os últimos conciliados."""

    def get(self, request: Request, pk: int) -> Response:
        return Response(_tela(get_object_or_404(_contas_bancarias(request), pk=pk), request))


class CasarEntrada(serializers.Serializer):
    baixa = serializers.IntegerField(required=False, allow_null=True)
    transferencia = serializers.IntegerField(required=False, allow_null=True)


class CasarView(APIView):
    def post(self, request: Request, pk: int) -> Response:
        movimento = get_object_or_404(_movimentos(request), pk=pk)
        dados = _dados(CasarEntrada, request)
        tenant = tenant_atual(request)
        baixa = transferencia = None
        if dados.get("baixa"):
            baixa = get_object_or_404(Baixa.objects.filter(conta__tenant=tenant), pk=dados["baixa"])
        if dados.get("transferencia"):
            transferencia = get_object_or_404(Transferencia.objects.do_tenant(tenant), pk=dados["transferencia"])
        try:
            conciliacao.casar(movimento, request.user, baixa=baixa, transferencia=transferencia)
        except ErroFinanceiro as erro:
            return _erro(erro)
        return Response(_tela(movimento.conta_bancaria, request))


class BaixarEntrada(serializers.Serializer):
    conta = serializers.IntegerField()


class BaixarView(APIView):
    """Aceita a sugestão: dá baixa na conta em aberto e concilia."""

    def post(self, request: Request, pk: int) -> Response:
        movimento = get_object_or_404(_movimentos(request), pk=pk)
        dados = _dados(BaixarEntrada, request)
        conta = get_object_or_404(Conta.objects.do_tenant(tenant_atual(request)), pk=dados["conta"])
        try:
            conciliacao.baixar_e_casar(movimento, request.user, conta)
        except ErroFinanceiro as erro:
            return _erro(erro)
        return Response(_tela(movimento.conta_bancaria, request))


class CriarContaEntrada(serializers.Serializer):
    descricao = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    categoria = serializers.IntegerField()
    centro_custo = serializers.IntegerField(required=False, allow_null=True)
    fornecedor = serializers.IntegerField(required=False, allow_null=True)


class CriarContaView(APIView):
    def post(self, request: Request, pk: int) -> Response:
        movimento = get_object_or_404(_movimentos(request), pk=pk)
        dados = _dados(CriarContaEntrada, request)
        tenant = tenant_atual(request)
        categoria = get_object_or_404(Categoria.objects.do_tenant(tenant), pk=dados["categoria"])
        centro = (
            get_object_or_404(CentroCusto.objects.do_tenant(tenant), pk=dados["centro_custo"])
            if dados.get("centro_custo") else None
        )
        fornecedor = get_object_or_404(Fornecedor.objects, pk=dados["fornecedor"]) if dados.get("fornecedor") else None
        try:
            conciliacao.criar_conta(movimento, request.user, descricao=dados["descricao"], categoria=categoria,
                                    centro_custo=centro, fornecedor=fornecedor)
        except ErroFinanceiro as erro:
            return _erro(erro)
        return Response(_tela(movimento.conta_bancaria, request), status=201)


class DesfazerEntrada(serializers.Serializer):
    motivo = serializers.CharField(allow_blank=True, default="")


class DesfazerConciliacaoView(APIView):
    def post(self, request: Request, pk: int) -> Response:
        movimento = get_object_or_404(_movimentos(request), pk=pk)
        dados = _dados(DesfazerEntrada, request)
        try:
            conciliacao.desfazer(movimento, request.user, dados["motivo"])
        except ErroFinanceiro as erro:
            return _erro(erro)
        return Response(_tela(movimento.conta_bancaria, request))


# ---------- resultado e planilha ----------


class ResultadoView(APIView):
    """`GET /api/financeiro/resultado/?mes=2026-03&chave=caixa`"""

    def get(self, request: Request) -> Response:
        try:
            ano, numero = relatorios.mes(request.query_params.get("mes", ""))
            dados = relatorios.resultado(
                tenant_atual(request), ano, numero, request.query_params.get("chave", relatorios.Chave.CAIXA)
            )
        except ErroFinanceiro as erro:
            return _erro(erro)
        return Response(_texto(dados))


class ExportarView(APIView):
    """`GET /api/financeiro/exportar/?inicio=2026-01&fim=2026-03&chave=caixa` — .xlsx"""

    def get(self, request: Request) -> Response:
        chave = request.query_params.get("chave", relatorios.Chave.CAIXA)
        try:
            inicio = relatorios.mes(request.query_params.get("inicio", ""))
            fim = relatorios.mes(request.query_params.get("fim", "") or request.query_params.get("inicio", ""))
            conteudo = relatorios.gerar_planilha(tenant_atual(request), inicio, fim, chave)
        except ErroFinanceiro as erro:
            return _erro(erro)
        resposta = HttpResponse(conteudo, content_type=XLSX)
        resposta["Content-Disposition"] = f'attachment; filename="{relatorios.nome_da_planilha(inicio, fim, chave)}"'
        resposta["Access-Control-Expose-Headers"] = "Content-Disposition"
        return resposta
