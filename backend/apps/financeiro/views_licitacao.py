"""Endpoints do financeiro da licitação (GEN-110), sob `/api/financeiro/`.

- `GET/PATCH licitacoes/<id>/` — o resumo da aba Financeiro (prazo do
  edital, esfera, empenhos, entregas, notas, previsões, alertas) e a edição
  do prazo e da esfera (recalcula as previsões).
- `POST empenhos/<id>/entregas/` — entrega prevista.
- `POST entregas/<id>/entregue/` — a mercadoria chegou.
- `PUT entregas/<id>/previsao/` — previsão à mão (fica no histórico).
- `POST empenhos/<id>/notas/` — nota por XML (`arquivo` .xml) ou digitada
  (campos + `arquivo` PDF opcional).
- `POST entregas/<id>/confirmar-banco/` — baixa o pagamento do órgão num banco.
- `GET a-ligar/`; `POST a-ligar/<documento>/` — liga liquidação/pagamento
  do Portal à entrega.
"""

from __future__ import annotations

from decimal import Decimal

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.armazenamento.base import ErroArmazenamento
from apps.armazenamento.caminhos import caminho
from apps.armazenamento.servico import armazenamento_do_tenant
from apps.documentos.upload import ErroUpload, validar
from apps.licitacoes.models import DocumentoFinanceiro, OportunidadeSalva
from apps.licitacoes.torre import rotulo_da_compra
from apps.tenants.atual import tenant_atual

from . import licitacao, servicos
from .models import ContaBancaria, ContaEmpenho, EntregaFinanceira, NotaFiscal
from .notas import NotaInvalida, NotaLida, ler_xml
from .servicos import ErroFinanceiro


def _erro(erro: Exception, status: int = 400) -> Response:
    return Response({"detail": str(erro)}, status=status)


def _dados(cls, request: Request) -> dict:
    s = cls(data=request.data)
    s.is_valid(raise_exception=True)
    return s.validated_data


def _doc(doc: DocumentoFinanceiro | None) -> dict | None:
    if doc is None:
        return None
    return {"id": doc.pk, "tipo": doc.tipo, "numero": doc.numero, "data": doc.data,
            "valor": str(doc.valor) if doc.valor is not None else None}


def _conta(conta) -> dict | None:
    if conta is None:
        return None
    sit = servicos.situacao(conta)
    return {"id": conta.pk, "descricao": conta.descricao, "valor": str(conta.valor),
            "em_aberto": str(servicos.em_aberto(conta)), "vencimento": conta.vencimento,
            "situacao": sit, "situacao_rotulo": servicos.ROTULOS_SITUACAO[sit]}


def _nota(nota: NotaFiscal) -> dict:
    return {
        "id": nota.pk, "tipo": nota.tipo, "tipo_rotulo": nota.get_tipo_display(), "modelo": nota.modelo,
        "numero": nota.numero, "serie": nota.serie, "emitente_nome": nota.emitente_nome,
        "valor": str(nota.valor), "emissao": nota.emissao, "tem_arquivo": bool(nota.arquivo),
        "contas": [_conta(c) for c in nota.contas.all()],
    }


def _entrega(e: EntregaFinanceira) -> dict:
    return {
        "id": e.pk, "situacao": e.situacao, "situacao_rotulo": e.get_situacao_display(),
        "caminho": e.caminho, "caminho_rotulo": e.get_caminho_display(),
        "previsto_para": e.previsto_para, "entregue_em": e.entregue_em, "nota_entregue_em": e.nota_entregue_em,
        "itens": e.itens, "observacao": e.observacao, "valor": str(e.valor),
        "previsao": e.previsao, "previsao_origem": e.previsao_origem,
        "previsao_origem_rotulo": e.get_previsao_origem_display() if e.previsao_origem else "",
        "conta_receber": _conta(e.conta_receber),
        "liquidacao": _doc(e.liquidacao), "pagamento": _doc(e.pagamento),
        "falta_banco": licitacao.falta_banco(e),
        "notas": [_nota(n) for n in e.notas.all()],
        "notas_faltando": [
            {"tipo": t, "rotulo": NotaFiscal.Tipo(t).label} for t in licitacao.notas_que_faltam(e)
        ],
        "descasamentos": licitacao.descasamentos(e),
    }


def _resumo(salva: OportunidadeSalva) -> dict:
    contas = ContaEmpenho.objects.filter(oportunidade=salva).select_related("documento")
    return {
        "id": salva.pk,
        "compra": rotulo_da_compra(salva),
        "orgao_nome": salva.orgao_nome,
        "uf": salva.uf,
        "prazo_pagamento_dias": salva.prazo_pagamento_dias,
        "prazo_pagamento_uteis": salva.prazo_pagamento_uteis,
        "esfera": salva.esfera,
        "banco_dos_orgaos": (lambda b: {"id": b.pk, "nome": b.nome} if b else None)(
            licitacao.banco_dos_orgaos(tenant_atual())
        ),
        "empenhos": [
            {
                "id": c.pk, "documento": _doc(c.documento), "valor": str(c.valor),
                "entregue": str(licitacao.entregue(c)), "a_entregar": str(licitacao.a_entregar(c)),
                "entregas": [_entrega(e) for e in c.entregas.select_related(
                    "conta_receber", "liquidacao", "pagamento").prefetch_related("notas__contas")],
            }
            for c in contas
        ],
        "andamento": licitacao.andamento(salva),
        "a_ligar": [_doc(d) for d in licitacao.a_ligar().filter(oportunidade=salva)],
    }


class PrazoEntrada(serializers.Serializer):
    prazo_pagamento_dias = serializers.IntegerField(min_value=0, max_value=365, allow_null=True, required=False)
    prazo_pagamento_uteis = serializers.BooleanField(required=False)
    esfera = serializers.ChoiceField(choices=["", "federal", "estadual", "municipal"], required=False)


class LicitacaoView(APIView):
    def get(self, request: Request, pk: int) -> Response:
        return Response(_resumo(get_object_or_404(OportunidadeSalva, pk=pk)))

    def patch(self, request: Request, pk: int) -> Response:
        salva = get_object_or_404(OportunidadeSalva, pk=pk)
        dados = _dados(PrazoEntrada, request)
        for campo, valor in dados.items():
            setattr(salva, campo, valor)
        salva.save(update_fields=list(dados) or None)
        licitacao.recalcular_da_licitacao(salva, request.user)
        return Response(_resumo(salva))


class EntregaEntrada(serializers.Serializer):
    previsto_para = serializers.DateField(required=False, allow_null=True, default=None)
    caminho = serializers.ChoiceField(choices=EntregaFinanceira.Caminho.choices, required=False, default="normal")
    observacao = serializers.CharField(required=False, allow_blank=True, default="")


class EntregasView(APIView):
    def post(self, request: Request, pk: int) -> Response:
        conta = get_object_or_404(ContaEmpenho.objects.do_tenant(tenant_atual(request)), pk=pk)
        try:
            entrega = licitacao.nova_entrega(conta, request.user, **_dados(EntregaEntrada, request))
        except ErroFinanceiro as erro:
            return _erro(erro)
        return Response(_entrega(entrega), status=201)


def _entrega_do_tenant(request: Request, pk: int) -> EntregaFinanceira:
    return get_object_or_404(EntregaFinanceira.objects.do_tenant(tenant_atual(request)), pk=pk)


class EntregueEntrada(serializers.Serializer):
    entregue_em = serializers.DateField()
    nota_entregue_em = serializers.DateField(required=False, allow_null=True, default=None)
    itens = serializers.ListField(required=False, allow_null=True, default=None)


class EntregueView(APIView):
    def post(self, request: Request, pk: int) -> Response:
        entrega = _entrega_do_tenant(request, pk)
        try:
            licitacao.marcar_entregue(entrega, request.user, **_dados(EntregueEntrada, request))
        except ErroFinanceiro as erro:
            return _erro(erro)
        return Response(_entrega(entrega))


class PrevisaoEntrada(serializers.Serializer):
    previsao = serializers.DateField(allow_null=True)
    motivo = serializers.CharField(required=False, allow_blank=True, default="")


class PrevisaoView(APIView):
    def put(self, request: Request, pk: int) -> Response:
        entrega = _entrega_do_tenant(request, pk)
        dados = _dados(PrevisaoEntrada, request)
        licitacao.editar_previsao(entrega, request.user, dados["previsao"], dados["motivo"])
        return Response(_entrega(entrega))


class NotaDigitada(serializers.Serializer):
    numero = serializers.CharField(max_length=20)
    serie = serializers.CharField(max_length=5, required=False, allow_blank=True, default="")
    emitente_cnpj = serializers.CharField(max_length=18)
    emitente_nome = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    valor = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=Decimal("0.01"))
    emissao = serializers.DateField()
    vencimento = serializers.DateField(required=False, allow_null=True, default=None)


class NotasView(APIView):
    def post(self, request: Request, pk: int) -> Response:
        tenant = tenant_atual(request)
        conta = get_object_or_404(ContaEmpenho.objects.do_tenant(tenant), pk=pk)
        tipo = request.data.get("tipo", "")
        entrega = None
        if request.data.get("entrega"):
            entrega = get_object_or_404(EntregaFinanceira.objects.do_tenant(tenant), pk=request.data["entrega"])
        arquivo = request.FILES.get("arquivo")
        try:
            if arquivo is not None and arquivo.name.lower().endswith(".xml"):
                nota = ler_xml(arquivo.read())
                arquivo.seek(0)
            else:
                d = _dados(NotaDigitada, request)
                nota = NotaLida(
                    modelo="digitada", chave="", numero=d["numero"].strip(), serie=d["serie"].strip(),
                    emitente_cnpj=licitacao._digitos(d["emitente_cnpj"]), emitente_nome=d["emitente_nome"],
                    destinatario_cnpj="", valor=d["valor"], emissao=d["emissao"],
                    vencimentos=[(d["vencimento"], d["valor"])] if d["vencimento"] else [],
                )
            chave_arquivo = ""
            if arquivo is not None:
                ext = "xml" if arquivo.name.lower().endswith(".xml") else validar(arquivo)
                armazenamento = armazenamento_do_tenant(tenant)
                destino = caminho(tenant, "financeiro", "notas", str(conta.pk), f"{nota.emitente_cnpj}-{nota.numero}.{ext}")
                chave_arquivo = armazenamento.salvar(destino, arquivo, content_type=arquivo.content_type or "")
            registro = licitacao.lancar_nota(
                conta, request.user, tipo=tipo, nota=nota, entrega=entrega,
                arquivo=chave_arquivo, nome_arquivo=arquivo.name if arquivo else "",
            )
        except (ErroFinanceiro, NotaInvalida, ErroUpload) as erro:
            return _erro(erro)
        except ErroArmazenamento as erro:
            return _erro(erro, 503)
        return Response(_entrega(registro.entrega), status=201)


class ConfirmarBancoView(APIView):
    def post(self, request: Request, pk: int) -> Response:
        entrega = _entrega_do_tenant(request, pk)
        banco = get_object_or_404(ContaBancaria.objects.do_tenant(tenant_atual(request)),
                                  pk=request.data.get("conta_bancaria"))
        try:
            if licitacao.baixar_pagamento_do_orgao(entrega, request.user, banco) is None:
                return _erro(ErroFinanceiro("Nada a baixar: sem pagamento do órgão ou já baixado."))
        except ErroFinanceiro as erro:
            return _erro(erro)
        return Response(_entrega(entrega))


class ALigarView(APIView):
    def get(self, request: Request) -> Response:
        return Response([
            {**_doc(d), "oportunidade": d.oportunidade_id, "compra": rotulo_da_compra(d.oportunidade),
             "orgao_nome": d.oportunidade.orgao_nome}
            for d in licitacao.a_ligar()
        ])


class LigarView(APIView):
    def post(self, request: Request, pk: int) -> Response:
        doc = get_object_or_404(DocumentoFinanceiro, pk=pk)
        entrega = _entrega_do_tenant(request, request.data.get("entrega"))
        try:
            licitacao.aplicar_documento(entrega, doc, request.user)
        except ErroFinanceiro as erro:
            return _erro(erro)
        return Response(_entrega(entrega))
