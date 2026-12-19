"""Endpoints de `/api/financeiro/`."""

from __future__ import annotations

from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.tenants.atual import tenant_atual

from .gestao import categoria_do_papel
from .models import Conta

URL = "/api/financeiro/"


class FinanceiroApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="operador@empresa.com", password="x")
        self.client.force_authenticate(self.user)
        r = self.client.post(URL + "contas-bancarias/", {"nome": "Banco PJ", "saldo_inicial": "1000.00",
                                                          "data_saldo_inicial": "2026-01-01"}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.banco = r.data["id"]

    def lancar(self, **kw):
        natureza = kw.get("natureza", "pagar")
        papel = "outras_receitas" if natureza == "receber" else "outras_despesas"
        dados = {"natureza": "pagar", "descricao": "Energia", "valor": "300.00", "vencimento": "2026-03-20",
                 "categoria": categoria_do_papel(tenant_atual(), papel).pk, **kw}
        r = self.client.post(URL + "contas/", dados, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        return r.data

    def test_precisa_de_login(self):
        self.client.force_authenticate(None)
        self.assertIn(self.client.get(URL + "contas/").status_code, (401, 403))

    def test_fluxo_pagar_desfazer_e_historico(self):
        conta = self.lancar()[0]
        r = self.client.post(f"{URL}contas/{conta['id']}/baixas/",
                             {"conta_bancaria": self.banco, "data": "2026-03-20", "valor": "300.00"}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["situacao"], "paga")
        self.assertEqual(self.client.get(f"{URL}contas-bancarias/{self.banco}/").data["saldo_atual"], "700.00")

        r = self.client.put(f"{URL}contas/{conta['id']}/", {"valor": "10.00"}, format="json")
        self.assertEqual(r.status_code, 400)

        baixa = r = self.client.get(f"{URL}contas/{conta['id']}/").data["baixas"][0]["id"]
        self.assertEqual(self.client.post(f"{URL}baixas/{baixa}/desfazer/", {}, format="json").status_code, 400)
        r = self.client.post(f"{URL}baixas/{baixa}/desfazer/", {"motivo": "errei"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.client.get(f"{URL}contas-bancarias/{self.banco}/").data["saldo_atual"], "1000.00")

        historico = self.client.get(f"{URL}contas/{conta['id']}/historico/").data
        self.assertEqual([e["acao"] for e in historico], ["desfez_baixa", "baixou", "lancou"])
        self.assertEqual(historico[0]["motivo"], "errei")

    def test_baixa_sem_conta_bancaria_e_acima_do_valor(self):
        conta = self.lancar()[0]
        url = f"{URL}contas/{conta['id']}/baixas/"
        self.assertEqual(self.client.post(url, {"data": "2026-03-20", "valor": "10"}, format="json").status_code, 400)
        r = self.client.post(url, {"conta_bancaria": self.banco, "data": "2026-03-20", "valor": "301"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_cancelar_com_motivo(self):
        conta = self.lancar()[0]
        url = f"{URL}contas/{conta['id']}/cancelar/"
        self.assertEqual(self.client.post(url, {}, format="json").status_code, 400)
        r = self.client.post(url, {"motivo": "duplicada"}, format="json")
        self.assertEqual(r.data["situacao"], "cancelada")

    def test_repeticao_e_edicao_da_serie(self):
        contas = self.lancar(descricao="Aluguel", repeticao={"frequencia": "mensal", "ocorrencias": 4})
        self.assertEqual(len(contas), 4)
        r = self.client.put(f"{URL}contas/{contas[1]['id']}/", {"valor": "350.00", "escopo": "proximas"},
                            format="json")
        self.assertEqual(r.data["alteradas"], 3)
        self.assertEqual(Conta.objects.filter(valor="350.00").count(), 3)

    def test_filtros_da_lista(self):
        self.lancar()
        self.lancar(natureza="receber", descricao="IBAMA", vencimento=None)
        self.assertEqual(self.client.get(URL + "contas/?natureza=receber").data["count"], 1)
        self.assertEqual(self.client.get(URL + "contas/?q=ibama").data["count"], 1)

    def test_transferencia_e_desfazer(self):
        caixa = self.client.post(URL + "contas-bancarias/", {"nome": "Caixa", "data_saldo_inicial": "2026-01-01"},
                                 format="json").data["id"]
        r = self.client.post(URL + "transferencias/", {"origem": self.banco, "destino": caixa, "valor": "200",
                                                       "data": "2026-03-01"}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(self.client.get(f"{URL}contas-bancarias/{caixa}/").data["saldo_atual"], "200.00")
        r = self.client.post(f"{URL}transferencias/{r.data['id']}/desfazer/", {"motivo": "teste"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.client.get(f"{URL}contas-bancarias/{caixa}/").data["saldo_atual"], "0.00")

    def test_apagar_conta_bancaria(self):
        caixa = self.client.post(URL + "contas-bancarias/", {"nome": "Caixa", "data_saldo_inicial": "2026-01-01"},
                                 format="json").data["id"]
        self.assertEqual(self.client.delete(f"{URL}contas-bancarias/{caixa}/").status_code, 204)
        conta = self.lancar()[0]
        self.client.post(f"{URL}contas/{conta['id']}/baixas/",
                         {"conta_bancaria": self.banco, "data": "2026-03-20", "valor": "1"}, format="json")
        r = self.client.delete(f"{URL}contas-bancarias/{self.banco}/")
        self.assertEqual((r.status_code, r.data["ativa"]), (200, False))

    def test_calendario(self):
        self.lancar(vencimento=None)
        r = self.client.get(URL + "calendario/?mes=2026-03")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.data["dias"]), 31)
        self.assertEqual(len(r.data["sem_data"]), 1)
        self.assertEqual(self.client.get(URL + "calendario/?mes=xx").status_code, 400)
