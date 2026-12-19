"""Financeiro — segurança e avisos (GEN-111). Cada "critério N" é o critério
de aceite N de `docs/specs/financeiro-seguranca/spec.md`.

Os boletos de teste são montados aqui com um cálculo de dígitos escrito à
parte (pesos explícitos), para não testar o leitor com ele mesmo. CNPJs de
exemplo (sem dado real de terceiros).
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal as D
from unittest import mock

from django.test import TestCase
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.fornecedores.models import Fornecedor
from apps.notificacoes.models import PRECISA_DE_VOCE, Notificacao
from apps.notificacoes.telegram import texto as texto_telegram
from apps.tenants.atual import tenant_atual

from . import avisos, seguranca
from . import servicos as s
from .boleto import BoletoInvalido, ler
from .gestao import categoria_do_papel
from .licitacao import editar_previsao
from .models import Conta, Evento
from .test_licitacao import LicitacaoBase, nfe

FORNECEDOR = "45723174000110"
OUTRA = "11444777000161"
HOJE = dt.date(2026, 3, 2)


# ---------- boletos de exemplo, com dígitos calculados à parte ----------


def _dv10(numeros: str) -> str:
    total = 0
    peso = 2
    for d in reversed(numeros):
        p = int(d) * peso
        total += sum(int(x) for x in str(p))
        peso = 1 if peso == 2 else 2
    resto = total % 10
    return "0" if resto == 0 else str(10 - resto)


def _dv11_banco(numeros: str) -> str:
    pesos = [2, 3, 4, 5, 6, 7, 8, 9]
    total = sum(int(d) * pesos[i % 8] for i, d in enumerate(reversed(numeros)))
    dv = 11 - total % 11
    return "1" if dv in (0, 10, 11) else str(dv)


def fator(data: dt.date) -> str:
    """Fator no ciclo novo (desde 22/02/2025)."""

    return str(1000 + (data - dt.date(2025, 2, 22)).days).zfill(4)


def bancario(banco="341", vencimento=dt.date(2026, 3, 20), valor="4000.00", livre="1234567890123456789012345", fator_txt=None):
    f = fator_txt or fator(vencimento)
    v = str(int(D(valor) * 100)).zfill(10)
    sem_dv = banco + "9" + f + v + livre
    dv = _dv11_banco(sem_dv)
    c1 = banco + "9" + livre[0:5]
    c2 = livre[5:15]
    c3 = livre[15:25]
    return f"{c1}{_dv10(c1)}{c2}{_dv10(c2)}{c3}{_dv10(c3)}{dv}{f}{v}"


def concessionaria(valor="187.45", segmento="3"):
    corpo = "8" + segmento + "6" + "{dv}" + str(int(D(valor) * 100)).zfill(11) + "00010234567890123456789012345"[:29]
    sem_dv = corpo.replace("{dv}", "")
    barras = corpo.replace("{dv}", _dv10(sem_dv))
    blocos = [barras[i:i + 11] for i in range(0, 44, 11)]
    return "".join(b + _dv10(b) for b in blocos)


class BoletoTests(TestCase):
    def test_criterio_2_le_banco_valor_e_vencimento_depois_de_2025(self):
        b = ler(bancario(vencimento=dt.date(2026, 3, 20), valor="4000.00"), HOJE)
        self.assertEqual((b.tipo, b.banco, b.banco_nome), ("bancario", "341", "Itaú"))
        self.assertEqual(b.valor, D("4000.00"))
        self.assertEqual(b.vencimento, dt.date(2026, 3, 20))

    def test_criterio_2_fator_antes_do_reinicio(self):
        # Fator 9999 = 21/02/2025 (último do ciclo antigo); 1000 em 2000 = 03/07/2000.
        self.assertEqual(ler(bancario(fator_txt="9999"), dt.date(2025, 2, 15)).vencimento, dt.date(2025, 2, 21))
        self.assertEqual(ler(bancario(fator_txt="1000"), dt.date(2000, 7, 1)).vencimento, dt.date(2000, 7, 3))
        self.assertEqual(ler(bancario(fator_txt="1000"), HOJE).vencimento, dt.date(2025, 2, 22))

    def test_aceita_pontos_e_espacos(self):
        linha = bancario()
        com_pontos = f"{linha[:5]}.{linha[5:10]} {linha[10:15]}.{linha[15:21]} {linha[21:26]}.{linha[26:32]} {linha[32]} {linha[33:]}"
        self.assertEqual(ler(com_pontos, HOJE).valor, D("4000.00"))

    def test_criterio_1_digito_errado_e_recusado_com_o_motivo(self):
        linha = bancario()
        errada = linha[:9] + str((int(linha[9]) + 1) % 10) + linha[10:]
        with self.assertRaisesMessage(BoletoInvalido, "campo 1"):
            ler(errada, HOJE)
        geral = linha[:32] + str((int(linha[32]) + 1) % 10) + linha[33:]
        with self.assertRaisesMessage(BoletoInvalido, "geral"):
            ler(geral, HOJE)
        with self.assertRaisesMessage(BoletoInvalido, "46 números"):
            ler(linha[:-1], HOJE)

    def test_concessionaria(self):
        b = ler(concessionaria(valor="187.45"), HOJE)
        self.assertEqual((b.tipo, b.valor, b.banco_nome), ("concessionaria", D("187.45"), "Energia elétrica e gás"))
        linha = concessionaria()
        with self.assertRaisesMessage(BoletoInvalido, "bloco 2"):
            ler(linha[:23] + str((int(linha[23]) + 1) % 10) + linha[24:], HOJE)


class FavorecidoTests(TestCase):
    def setUp(self):
        self.f = Fornecedor(nome="SupraPet Comércio de Rações Ltda", fantasia="SupraPet", cnpj=FORNECEDOR)

    def test_nome_sem_acento_pontuacao_e_ltda(self):
        self.assertTrue(seguranca.nome_confere("SUPRAPET COMERCIO DE RACOES", self.f))
        self.assertTrue(seguranca.nome_confere("Suprapet Comércio de Rações - ME", self.f))
        self.assertTrue(seguranca.nome_confere("suprapet", self.f))  # fantasia
        self.assertTrue(seguranca.nome_confere("SUPRAPET COMERCIO DE R", self.f))  # cortado pelo banco
        self.assertFalse(seguranca.nome_confere("OUTRA EMPRESA PAGAMENTOS", self.f))
        self.assertFalse(seguranca.nome_confere("SUPRA", self.f))

    def test_cnpj_com_asteriscos(self):
        self.assertTrue(seguranca.documento_confere("45.***.***/0001-10", FORNECEDOR))
        self.assertTrue(seguranca.documento_confere("45.723.174/0001-10", FORNECEDOR))
        self.assertFalse(seguranca.documento_confere("46.***.***/0001-10", FORNECEDOR))
        self.assertFalse(seguranca.documento_confere("11.444.777/0001-61", FORNECEDOR))
        with self.assertRaises(s.ErroFinanceiro):
            seguranca.documento_confere("**.***.***/****-**", FORNECEDOR)


class Base(TestCase):
    def setUp(self):
        patcher = mock.patch("apps.financeiro.servicos.hoje", return_value=HOJE)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.tenant = tenant_atual()
        self.user = User.objects.create_user(email="operador@empresa.com", password="x")
        self.fornecedor = Fornecedor.objects.create(
            nome="SupraPet Comércio de Rações Ltda", cnpj=FORNECEDOR, chave_pix="pix@fornecedor.com",
        )
        self.banco = s.criar_conta_bancaria(self.tenant, self.user, nome="Banco PJ", saldo_inicial=D("50000"),
                                            data_saldo_inicial=dt.date(2026, 1, 1))

    def conta(self, valor="4000.00", vencimento=dt.date(2026, 3, 20), fornecedor=True, descricao="NF 110 SupraPet"):
        return s.lancar_conta(self.tenant, self.user, natureza="pagar", descricao=descricao, valor=D(valor),
                              vencimento=vencimento, fornecedor=self.fornecedor if fornecedor else None,
                              categoria=categoria_do_papel(self.tenant, "outras_despesas"))[0]

    def conferir(self, conta, **kw):
        dados = {"forma": "boleto", "linha": bancario(), "favorecido_nome": "SUPRAPET COMERCIO DE RACOES",
                 "favorecido_documento": "45.***.***/0001-10", **kw}
        with self.captureOnCommitCallbacks(execute=True):
            return seguranca.conferir(conta, self.user, **dados)

    def pagar(self, conta, conferencia, forma="boleto"):
        return s.baixar(conta, self.user, conta_bancaria=self.banco, data=HOJE, valor=s.em_aberto(conta),
                        forma=forma, conferencia=conferencia)

    def avisos_de(self, tipo):
        return Notificacao.objects.filter(tipo=tipo)


class ConferenciaTests(Base):
    def test_liberada_paga_uma_vez(self):
        conta = self.conta()
        c = self.conferir(conta)
        self.assertEqual(c.resultado, "liberada")
        self.pagar(conta, c)
        self.assertEqual(s.situacao(conta), s.Situacao.PAGA)
        c.refresh_from_db()
        self.assertIsNotNone(c.baixa_id)

    def test_boleto_e_pix_nao_pagam_sem_conferencia_outras_formas_sim(self):
        conta = self.conta()
        for forma in ("boleto", "pix"):
            with self.assertRaises(s.ErroFinanceiro):
                self.pagar(conta, None, forma=forma)
        self.pagar(conta, None, forma="transferencia")
        self.assertEqual(s.situacao(conta), s.Situacao.PAGA)

    def test_criterio_5_golpe_bloqueia_sempre_e_avisa(self):
        conta = self.conta()
        c = self.conferir(conta, favorecido_nome="OUTRA EMPRESA PAGAMENTOS", favorecido_documento="11.444.777/0001-61",
                          motivo="o fornecedor disse que é assim")
        self.assertEqual(c.resultado, "bloqueada")
        with self.assertRaises(s.ErroFinanceiro):
            self.pagar(conta, c)
        aviso = self.avisos_de("fin_favorecido").get()
        self.assertIn("OUTRA empresa", aviso.titulo)
        self.assertTrue(conta.eventos.filter(acao=Evento.Acao.BLOQUEOU).exists())

    def test_cnpj_certo_e_nome_errado_tambem_bloqueia(self):
        c = self.conferir(self.conta(), favorecido_nome="OUTRA EMPRESA PAGAMENTOS")
        self.assertEqual(c.resultado, "bloqueada")

    def test_criterio_3_e_13_valor_e_vencimento_diferentes_pedem_motivo(self):
        conta = self.conta(valor="3800.00", vencimento=dt.date(2026, 3, 25))
        c = self.conferir(conta)  # o boleto diz R$ 4.000,00 em 20/03
        self.assertEqual(c.resultado, "divergente")
        self.assertEqual(len(c.divergencias), 2)
        with self.assertRaises(s.ErroFinanceiro):
            self.pagar(conta, c)
        self.assertEqual(self.avisos_de("fin_boleto").count(), 1)

        c2 = self.conferir(conta, motivo="juros combinados com o fornecedor")
        self.assertEqual(c2.resultado, "liberada")
        evento = conta.eventos.filter(acao=Evento.Acao.CONFERIU, motivo__icontains="juros").get()
        self.assertEqual(len(evento.dados["divergencias"]), 2)
        self.assertEqual(self.avisos_de("fin_boleto").count(), 1)  # mesmo boleto: não repete

    def test_criterio_4_banco_diferente_dos_ja_pagos(self):
        primeira = self.conta()
        self.pagar(primeira, self.conferir(primeira))
        segunda = self.conta()
        c = self.conferir(segunda, linha=bancario(banco="237"))
        self.assertEqual(c.resultado, "divergente")
        self.assertIn("Bradesco", c.divergencias[0])

    def test_sem_fornecedor_nao_paga_concessionaria_dispensa(self):
        conta = self.conta(fornecedor=False, valor="187.45", vencimento=None)
        with self.assertRaisesMessage(s.ErroFinanceiro, "Escolha o fornecedor"):
            self.conferir(conta)
        c = self.conferir(conta, linha=concessionaria(valor="187.45"), favorecido_nome="", favorecido_documento="")
        self.assertEqual(c.resultado, "liberada")

    def test_pix_compara_o_favorecido(self):
        conta = self.conta()
        c = self.conferir(conta, forma="pix", linha="", favorecido_documento="11.444.777/0001-61")
        self.assertEqual(c.resultado, "bloqueada")
        c = self.conferir(conta, forma="pix", linha="")
        self.pagar(conta, c, forma="pix")
        self.assertEqual(s.situacao(conta), s.Situacao.PAGA)

    def test_criterio_6_sugestao_de_pix(self):
        self.assertEqual(seguranca.sugestao_pix(self.conta())["chave"], "pix@fornecedor.com")
        self.assertIsNone(seguranca.sugestao_pix(self.conta(fornecedor=False)))

    def test_linha_invalida_vira_erro_do_financeiro(self):
        with self.assertRaises(s.ErroFinanceiro):
            self.conferir(self.conta(), linha="123")


class AvisosTests(Base):
    def test_criterio_7_vence_amanha_uma_vez(self):
        self.conta(vencimento=HOJE + dt.timedelta(days=1))
        avisos.rodar(self.tenant, HOJE)
        avisos.rodar(self.tenant, HOJE)
        self.assertEqual(self.avisos_de("fin_vence").count(), 1)

    def test_criterio_8_e_15_vencida_repete_a_cada_3_dias_e_para_quando_paga(self):
        conta = self.conta(vencimento=HOJE - dt.timedelta(days=1))
        for dias in range(0, 6):  # 1º ao 6º dia de atraso
            avisos.rodar(self.tenant, HOJE + dt.timedelta(days=dias))
        self.assertEqual(self.avisos_de("fin_vencida").count(), 2)  # 1º e 4º dia
        s.baixar(conta, self.user, conta_bancaria=self.banco, data=HOJE, valor=conta.valor, forma="transferencia")
        avisos.rodar(self.tenant, HOJE + dt.timedelta(days=6))  # seria o 7º dia
        self.assertEqual(self.avisos_de("fin_vencida").count(), 2)

    def test_criterio_11_sem_data_so_sino(self):
        self.conta(vencimento=None)
        avisos.rodar(self.tenant, HOJE)
        aviso = self.avisos_de("fin_sem_data").get()
        self.assertNotIn(aviso.tipo, PRECISA_DE_VOCE)

    def test_urgentes_vao_para_o_telegram_os_outros_nao(self):
        for tipo in ("fin_vence", "fin_vencida", "fin_descasa", "fin_boleto", "fin_favorecido", "fin_banco"):
            self.assertIn(tipo, PRECISA_DE_VOCE)
        for tipo in ("fin_orgao", "fin_sem_data"):
            self.assertNotIn(tipo, PRECISA_DE_VOCE)

    def test_criterio_12_telegram_sem_cnpj_cpf_ou_dados_bancarios(self):
        self.conta(vencimento=HOJE + dt.timedelta(days=1), descricao=f"NF 9 · {FORNECEDOR} · CPF 111.222.333-44")
        avisos.rodar(self.tenant, HOJE)
        self.conferir(self.conta(), favorecido_documento="11.444.777/0001-61")
        for n in Notificacao.objects.filter(tipo__startswith="fin_"):
            mensagem = texto_telegram(n)
            for proibido in (FORNECEDOR, "111.222.333-44", OUTRA, "11.444.777/0001-61", "pix@fornecedor.com"):
                self.assertNotIn(proibido, mensagem)
            self.assertIn("financeiro/calendario", mensagem)


class AvisosDaLicitacaoTests(LicitacaoBase):
    """Critérios 9 e 10 com o caso SupraPet × IBAMA da spec 2."""

    def test_criterio_9_descasamento_avisa_quando_surge_e_quando_muda(self):
        entrega = self.entregue()
        self.nota(nfe("110", dups=[("2026-04-01", "3000.00")], valor="3000.00"), "fornecedor", entrega)
        self.assertEqual(Notificacao.objects.filter(tipo="fin_descasa").count(), 1)
        editar_previsao(entrega, self.user, dt.date(2026, 5, 5), "o órgão avisou")
        self.assertEqual(Notificacao.objects.filter(tipo="fin_descasa").count(), 2)

    def test_criterio_10_orgao_atrasado_so_sino_uma_vez(self):
        self.entregue()  # previsão 15/04/2026
        depois = dt.date(2026, 4, 20)
        avisos.rodar(self.tenant, depois)
        avisos.rodar(self.tenant, depois + dt.timedelta(days=1))
        aviso = Notificacao.objects.get(tipo="fin_orgao")
        self.assertNotIn(aviso.tipo, PRECISA_DE_VOCE)


class ApiTests(Base, APITestCase):
    URL = "/api/financeiro/"

    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.user)

    def test_ler_boleto(self):
        r = self.client.post(self.URL + "boletos/ler/", {"linha": bancario()}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual((r.data["banco_nome"], r.data["valor"], r.data["vencimento"]), ("Itaú", "4000.00", "2026-03-20"))
        r = self.client.post(self.URL + "boletos/ler/", {"linha": "123"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_conferir_e_pagar_pela_api(self):
        conta = self.conta()
        r = self.client.get(f"{self.URL}contas/{conta.pk}/")
        self.assertEqual(r.data["fornecedor"]["nome"], self.fornecedor.nome)
        self.assertEqual(r.data["sugestao_pix"]["chave"], "pix@fornecedor.com")

        url = f"{self.URL}contas/{conta.pk}/conferencias/"
        r = self.client.post(url, {"forma": "boleto", "linha": bancario(), "favorecido_nome": "Outra",
                                   "favorecido_documento": "11.444.777/0001-61"}, format="json")
        self.assertEqual((r.status_code, r.data["resultado"]), (201, "bloqueada"))
        self.assertIn("não pague", r.data["mensagem"])
        bloqueada = r.data["id"]
        pagar = {"conta_bancaria": self.banco.pk, "data": "2026-03-02", "valor": "4000.00", "forma": "boleto"}
        self.assertEqual(self.client.post(f"{self.URL}contas/{conta.pk}/baixas/",
                                          {**pagar, "conferencia": bloqueada}, format="json").status_code, 400)

        r = self.client.post(url, {"forma": "boleto", "linha": bancario(), "favorecido_nome": "SUPRAPET COMERCIO DE RACOES",
                                   "favorecido_documento": "45.***.***/0001-10"}, format="json")
        self.assertEqual(r.data["resultado"], "liberada")
        r = self.client.post(f"{self.URL}contas/{conta.pk}/baixas/", {**pagar, "conferencia": r.data["id"]},
                             format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["baixas"][0]["forma"], "boleto")

    def test_fornecedor_na_conta_pela_api(self):
        r = self.client.post(self.URL + "contas/", {"natureza": "pagar", "descricao": "Aluguel", "valor": "900.00",
                                                     "vencimento": "2026-03-10", "fornecedor": self.fornecedor.pk,
                                                     "categoria": categoria_do_papel(self.tenant, "outras_despesas").pk},
                             format="json")
        self.assertEqual(r.status_code, 201, r.data)
        conta = Conta.objects.get(pk=r.data[0]["id"])
        self.assertEqual(conta.fornecedor, self.fornecedor)
        r = self.client.put(f"{self.URL}contas/{conta.pk}/", {"fornecedor": None}, format="json")
        self.assertIsNone(r.data["conta"]["fornecedor"])

    def test_criterio_14_troca_de_dados_bancarios_avisa_sem_os_dados(self):
        r = self.client.get(f"/api/fornecedores/{self.fornecedor.pk}/")
        dados = {**r.data, "chave_pix": "golpe@outro.com"}
        r = self.client.put(f"/api/fornecedores/{self.fornecedor.pk}/", dados, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        aviso = Notificacao.objects.get(tipo="fin_banco")
        self.assertIn("a chave PIX", aviso.texto)
        self.assertIn("operador@empresa.com", aviso.texto)
        for proibido in ("golpe@outro.com", "pix@fornecedor.com"):
            self.assertNotIn(proibido, aviso.texto + aviso.titulo)
        # Salvar sem mudar os dados bancários não avisa de novo.
        self.client.put(f"/api/fornecedores/{self.fornecedor.pk}/", {**dados, "observacoes": "ok"}, format="json")
        self.assertEqual(Notificacao.objects.filter(tipo="fin_banco").count(), 1)
