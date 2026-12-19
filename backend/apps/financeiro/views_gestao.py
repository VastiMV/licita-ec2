"""API da gestão do financeiro (GEN-112): categorias, centros de custo,
resumo do fornecedor e lucro da licitação. A regra mora em `gestao.py` e
`lucro.py`."""

from __future__ import annotations

import datetime as dt
from decimal import Decimal

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.fornecedores.models import Fornecedor
from apps.licitacoes.models import OportunidadeSalva
from apps.tenants.atual import tenant_atual

from . import gestao
from .lucro import lucro
from .models import Categoria, CentroCusto, Conta
from .servicos import ErroFinanceiro


def _erro(erro: Exception) -> Response:
    if isinstance(erro, gestao.EmUso):
        return Response({"detail": str(erro), "contas": erro.contas}, status=409)
    return Response({"detail": str(erro)}, status=400)


def _texto(valor):
    """Dinheiro e data como texto, igual ao resto da API do financeiro
    ("100.00", "2026-03-02")."""

    if isinstance(valor, Decimal):
        return str(valor)
    if isinstance(valor, dt.date):
        return valor.isoformat()
    if isinstance(valor, dict):
        return {k: _texto(v) for k, v in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [_texto(v) for v in valor]
    return valor


def _dados(cls, request: Request) -> dict:
    s = cls(data=request.data)
    s.is_valid(raise_exception=True)
    return dict(s.validated_data)


# ---------- categorias ----------


def _categorias(request: Request):
    tenant = tenant_atual(request)
    gestao.garantir_plano(tenant)
    return Categoria.objects.do_tenant(tenant)


def _categoria_json(c: Categoria, usadas: dict) -> dict:
    return {
        "id": c.pk, "nome": c.nome, "tipo": c.tipo, "grupo": c.grupo_id, "papel": c.papel, "ativa": c.ativa,
        "do_sistema": bool(c.papel), "contas": usadas.get(c.pk, 0),
    }


def _arvore(request: Request) -> list[dict]:
    todas = list(_categorias(request).order_by("ordem", "nome"))
    usadas = {}
    for categoria_id in Conta.objects.do_tenant(tenant_atual(request)).values_list("categoria_id", flat=True):
        usadas[categoria_id] = usadas.get(categoria_id, 0) + 1
    grupos = []
    for g in (c for c in todas if c.grupo_id is None):
        dados = _categoria_json(g, usadas)
        dados["categorias"] = [_categoria_json(c, usadas) for c in todas if c.grupo_id == g.pk]
        grupos.append(dados)
    return grupos


class CategoriaEntrada(serializers.Serializer):
    nome = serializers.CharField(max_length=120)
    grupo = serializers.IntegerField(required=False, allow_null=True, default=None)
    tipo = serializers.ChoiceField(choices=Categoria.Tipo.choices, required=False, allow_blank=True, default="")


class CategoriaEdicao(serializers.Serializer):
    nome = serializers.CharField(max_length=120, required=False)
    grupo = serializers.IntegerField(required=False)
    ativa = serializers.BooleanField(required=False)


class DestinoEntrada(serializers.Serializer):
    destino = serializers.IntegerField()


class CategoriasView(APIView):
    def get(self, request: Request) -> Response:
        return Response(_arvore(request))

    def post(self, request: Request) -> Response:
        dados = _dados(CategoriaEntrada, request)
        grupo = get_object_or_404(_categorias(request), pk=dados["grupo"]) if dados["grupo"] else None
        try:
            gestao.criar_categoria(tenant_atual(request), nome=dados["nome"], grupo=grupo, tipo=dados["tipo"])
        except ErroFinanceiro as erro:
            return _erro(erro)
        return Response(_arvore(request), status=201)


class CategoriaView(APIView):
    def patch(self, request: Request, pk: int) -> Response:
        categoria = get_object_or_404(_categorias(request), pk=pk)
        dados = _dados(CategoriaEdicao, request)
        grupo = get_object_or_404(_categorias(request), pk=dados["grupo"]) if "grupo" in dados else None
        try:
            gestao.editar_categoria(categoria, nome=dados.get("nome"), ativa=dados.get("ativa"), grupo=grupo,
                                    mover_grupo="grupo" in dados)
        except ErroFinanceiro as erro:
            return _erro(erro)
        return Response(_arvore(request))

    def delete(self, request: Request, pk: int) -> Response:
        """Sem contas: apaga (critério 9). Com contas: 409 com o número, e a
        tela oferece "mover e apagar" ou "desativar" (critério 8)."""

        categoria = get_object_or_404(_categorias(request), pk=pk)
        try:
            gestao.apagar_categoria(categoria)
        except ErroFinanceiro as erro:
            return _erro(erro)
        return Response(_arvore(request))


class MoverCategoriaView(APIView):
    def post(self, request: Request, pk: int) -> Response:
        categoria = get_object_or_404(_categorias(request), pk=pk)
        destino = get_object_or_404(_categorias(request), pk=_dados(DestinoEntrada, request)["destino"])
        try:
            movidas = gestao.mover_e_apagar_categoria(categoria, destino, request.user)
        except ErroFinanceiro as erro:
            return _erro(erro)
        return Response({"movidas": movidas, "categorias": _arvore(request)})


# ---------- centros de custo ----------


def _centros(request: Request):
    tenant = tenant_atual(request)
    gestao.centro_geral(tenant)
    return CentroCusto.objects.do_tenant(tenant)


def _centros_json(request: Request) -> list[dict]:
    usadas = {}
    for centro_id in Conta.objects.do_tenant(tenant_atual(request)).values_list("centro_custo_id", flat=True):
        usadas[centro_id] = usadas.get(centro_id, 0) + 1
    return [
        {"id": c.pk, "nome": c.nome, "geral": c.geral, "licitacao": c.oportunidade_id, "ativo": c.ativo,
         "contas": usadas.get(c.pk, 0)}
        for c in _centros(request).order_by("-geral", "oportunidade_id", "nome")
    ]


class CentroEntrada(serializers.Serializer):
    nome = serializers.CharField(max_length=255)


class CentroEdicao(serializers.Serializer):
    nome = serializers.CharField(max_length=255, required=False)
    ativo = serializers.BooleanField(required=False)


class CentrosView(APIView):
    def get(self, request: Request) -> Response:
        return Response(_centros_json(request))

    def post(self, request: Request) -> Response:
        try:
            gestao.criar_centro(tenant_atual(request), nome=_dados(CentroEntrada, request)["nome"])
        except ErroFinanceiro as erro:
            return _erro(erro)
        return Response(_centros_json(request), status=201)


class CentroView(APIView):
    def patch(self, request: Request, pk: int) -> Response:
        centro = get_object_or_404(_centros(request), pk=pk)
        try:
            gestao.editar_centro(centro, **_dados(CentroEdicao, request))
        except ErroFinanceiro as erro:
            return _erro(erro)
        return Response(_centros_json(request))

    def delete(self, request: Request, pk: int) -> Response:
        centro = get_object_or_404(_centros(request), pk=pk)
        try:
            gestao.apagar_centro(centro)
        except ErroFinanceiro as erro:
            return _erro(erro)
        return Response(_centros_json(request))


class MoverCentroView(APIView):
    def post(self, request: Request, pk: int) -> Response:
        centro = get_object_or_404(_centros(request), pk=pk)
        destino = get_object_or_404(_centros(request), pk=_dados(DestinoEntrada, request)["destino"])
        try:
            movidas = gestao.mover_e_apagar_centro(centro, destino, request.user)
        except ErroFinanceiro as erro:
            return _erro(erro)
        return Response({"movidas": movidas, "centros": _centros_json(request)})


# ---------- fornecedor e lucro ----------


class FornecedorFinanceiroView(APIView):
    def get(self, request: Request, pk: int) -> Response:
        fornecedor = get_object_or_404(Fornecedor, pk=pk)
        return Response(_texto(gestao.resumo_fornecedor(fornecedor, tenant_atual(request))))


class LucroView(APIView):
    def get(self, request: Request, pk: int) -> Response:
        return Response(_texto(lucro(get_object_or_404(OportunidadeSalva, pk=pk))))
