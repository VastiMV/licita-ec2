"""Contas que se repetem — critérios 5 e 6 de `docs/specs/financeiro-base/spec.md`."""

from __future__ import annotations

import datetime as dt
from decimal import Decimal as D
from unittest import mock

from django.test import TestCase

from apps.accounts.models import User
from apps.tenants.atual import tenant_atual

from . import servicos as s
from .gestao import categoria_do_papel
from .models import Conta

HOJE = dt.date(2026, 3, 15)


class SomarPeriodoTests(TestCase):
    def test_fim_de_mes_e_ano_bissexto(self):
        base = dt.date(2027, 1, 31)
        self.assertEqual(s.somar_periodo(base, "mensal", 1), dt.date(2027, 2, 28))
        self.assertEqual(s.somar_periodo(base, "mensal", 2), dt.date(2027, 3, 31))
        self.assertEqual(s.somar_periodo(dt.date(2028, 2, 29), "anual", 1), dt.date(2029, 2, 28))
        self.assertEqual(s.somar_periodo(base, "semanal", 2), dt.date(2027, 2, 14))


@mock.patch("apps.financeiro.servicos.hoje", return_value=HOJE)
class RepeticaoTests(TestCase):
    def setUp(self):
        self.tenant = tenant_atual()
        self.user = User.objects.create_user(email="operador@empresa.com", password="x")
        self.banco = s.criar_conta_bancaria(self.tenant, self.user, nome="Banco", saldo_inicial=D("0"),
                                            data_saldo_inicial=dt.date(2026, 1, 1))

    def aluguel(self, **repeticao):
        return s.lancar_conta(self.tenant, self.user, natureza="pagar", descricao="Aluguel", valor=D("2000"),
                              vencimento=dt.date(2026, 3, 10), categoria=categoria_do_papel(self.tenant, "outras_despesas"),
                              repeticao=s.Repeticao(frequencia="mensal", **repeticao))

    def test_criterio_5_sem_fim_cobre_12_meses(self, _):
        contas = self.aluguel()
        self.assertEqual(contas[0].vencimento, dt.date(2026, 3, 10))
        self.assertEqual(contas[-1].vencimento, dt.date(2027, 3, 10))
        self.assertEqual(len(contas), 13)

    def test_rodar_de_novo_nao_duplica_e_avanca_com_o_tempo(self, hoje):
        contas = self.aluguel()
        regra = contas[0].regra
        self.assertEqual(s.manter_repeticoes(), 0)
        hoje.return_value = dt.date(2026, 4, 15)
        self.assertEqual(s.manter_repeticoes(), 1)
        self.assertEqual(regra.ocorrencias_geradas.count(), 14)

    def test_termina_por_data_ou_numero_de_vezes(self, _):
        self.assertEqual(len(self.aluguel(ocorrencias=3)), 3)
        self.assertEqual(len(self.aluguel(termina_em=dt.date(2026, 5, 31))), 3)

    def test_criterio_6_esta_e_as_proximas(self, _):
        contas = self.aluguel()
        s.baixar(contas[0], self.user, conta_bancaria=self.banco, data=HOJE, valor=D("2000"))
        s.editar_conta(contas[3], self.user, escopo=s.Escopo.PROXIMAS, valor=D("2200"))
        valores = list(Conta.objects.filter(regra=contas[0].regra).order_by("sequencia").values_list("valor", flat=True))
        self.assertEqual(valores[:3], [D("2000")] * 3)
        self.assertEqual(set(valores[3:]), {D("2200")})
        contas[0].regra.refresh_from_db()
        self.assertEqual(contas[0].regra.valor, D("2200"))

    def test_todas_as_nao_pagas_poupa_as_pagas(self, _):
        contas = self.aluguel()
        s.baixar(contas[0], self.user, conta_bancaria=self.banco, data=HOJE, valor=D("2000"))
        s.editar_conta(contas[5], self.user, escopo=s.Escopo.NAO_PAGAS, descricao="Aluguel sala")
        descricoes = list(Conta.objects.filter(regra=contas[0].regra).order_by("sequencia")
                          .values_list("descricao", flat=True))
        self.assertEqual(descricoes[0], "Aluguel")
        self.assertEqual(set(descricoes[1:]), {"Aluguel sala"})

    def test_so_esta_e_mudar_o_dia_desloca_as_proximas(self, _):
        contas = self.aluguel()
        s.editar_conta(contas[1], self.user, valor=D("1"))
        self.assertEqual(Conta.objects.filter(regra=contas[0].regra, valor=D("1")).count(), 1)
        s.editar_conta(contas[2], self.user, escopo=s.Escopo.PROXIMAS, vencimento=dt.date(2026, 5, 15))
        contas[3].refresh_from_db()
        self.assertEqual(contas[3].vencimento, dt.date(2026, 6, 15))
        contas[1].refresh_from_db()
        self.assertEqual(contas[1].vencimento, dt.date(2026, 4, 10))
