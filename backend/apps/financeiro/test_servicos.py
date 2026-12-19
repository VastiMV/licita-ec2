"""Regras do financeiro-base. Cada teste "Critério N" corresponde ao critério
de aceite N de `docs/specs/financeiro-base/spec.md`."""

from __future__ import annotations

import datetime as dt
from decimal import Decimal as D

from django.test import TestCase

from apps.accounts.models import User
from apps.tenants.atual import tenant_atual

from . import servicos as s
from .gestao import categoria_do_papel


def _categoria(tenant, natureza):
    return categoria_do_papel(tenant, "outras_receitas" if natureza == "receber" else "outras_despesas")
from .models import Conta, Evento, RegraRepeticao

HOJE = dt.date(2026, 3, 15)


class Base(TestCase):
    def setUp(self):
        self.tenant = tenant_atual()
        self.user = User.objects.create_user(email="operador@empresa.com", password="x")
        self.banco = s.criar_conta_bancaria(self.tenant, self.user, nome="Banco PJ", saldo_inicial=D("1000"),
                                            data_saldo_inicial=dt.date(2026, 1, 1))
        self.caixa = s.criar_conta_bancaria(self.tenant, self.user, nome="Caixa", saldo_inicial=D("0"),
                                            data_saldo_inicial=dt.date(2026, 1, 1))

    def conta(self, valor="300", natureza=Conta.Natureza.PAGAR, vencimento=HOJE, **kw):
        return s.lancar_conta(self.tenant, self.user, natureza=natureza, descricao="Conta", valor=D(valor),
                              vencimento=vencimento, **{"categoria": _categoria(self.tenant, natureza), **kw})[0]

    def pagar(self, conta, valor, **kw):
        return s.baixar(conta, self.user, conta_bancaria=self.banco, data=HOJE, valor=D(valor), **kw)


class SaldoTests(Base):
    def test_criterio_1_baixa_tira_do_saldo(self):
        self.pagar(self.conta("300"), "300")
        self.assertEqual(s.saldo(self.banco), D("700"))

    def test_recebimento_soma_e_juros_contam_no_movimento(self):
        self.pagar(self.conta("100", Conta.Natureza.RECEBER), "100")
        self.pagar(self.conta("50"), "50", juros=D("2"), multa=D("1"), desconto=D("0.50"))
        self.assertEqual(s.saldo(self.banco), D("1047.50"))

    def test_criterio_2_transferencia_nao_muda_o_total(self):
        s.transferir(self.tenant, self.user, origem=self.banco, destino=self.caixa, valor=D("200"), data=HOJE)
        self.assertEqual(s.saldo(self.banco), D("800"))
        self.assertEqual(s.saldo(self.caixa), D("200"))
        self.assertEqual(s.saldo(self.banco) + s.saldo(self.caixa), D("1000"))

    def test_transferencia_desfeita_devolve(self):
        t = s.transferir(self.tenant, self.user, origem=self.banco, destino=self.caixa, valor=D("200"), data=HOJE)
        with self.assertRaises(s.ErroFinanceiro):
            s.desfazer_transferencia(t, self.user, "")
        s.desfazer_transferencia(t, self.user, "lancei errado")
        self.assertEqual(s.saldo(self.banco), D("1000"))

    def test_transferencia_para_a_mesma_conta_e_recusada(self):
        with self.assertRaises(s.ErroFinanceiro):
            s.transferir(self.tenant, self.user, origem=self.banco, destino=self.banco, valor=D("1"), data=HOJE)

    def test_saldo_em_uma_data(self):
        s.baixar(self.conta("300"), self.user, conta_bancaria=self.banco, data=dt.date(2026, 2, 10), valor=D("300"))
        self.assertEqual(s.saldo(self.banco, dt.date(2026, 2, 9)), D("1000"))
        self.assertEqual(s.saldo(self.banco, dt.date(2026, 2, 10)), D("700"))

    def test_conta_bancaria_com_movimento_e_desativada_nao_apagada(self):
        self.pagar(self.conta("10"), "10")
        self.assertEqual(s.remover_conta_bancaria(self.banco, self.user), "desativada")
        self.banco.refresh_from_db()
        self.assertFalse(self.banco.ativa)
        self.assertEqual(s.remover_conta_bancaria(self.caixa, self.user), "removida")


class SituacaoTests(Base):
    def test_criterio_3_paga_em_parte(self):
        conta = self.conta("1000")
        self.pagar(conta, "400")
        self.assertEqual(s.situacao(conta, HOJE), s.Situacao.PAGA_EM_PARTE)
        self.assertEqual(s.em_aberto(conta), D("600"))

    def test_criterio_4_vencida(self):
        conta = self.conta("100", vencimento=HOJE - dt.timedelta(days=1))
        self.assertEqual(s.situacao(conta, HOJE), s.Situacao.VENCIDA)
        self.assertEqual(s.situacao(self.conta("100"), HOJE), s.Situacao.ABERTA)

    def test_paga(self):
        conta = self.conta("100")
        self.pagar(conta, "100")
        self.assertEqual(s.situacao(conta, HOJE), s.Situacao.PAGA)

    def test_baixa_acima_do_aberto_e_sem_banco_sao_recusadas(self):
        conta = self.conta("100")
        with self.assertRaises(s.ErroFinanceiro):
            self.pagar(conta, "100.01")
        with self.assertRaises(s.ErroFinanceiro):
            s.baixar(conta, self.user, conta_bancaria=None, data=HOJE, valor=D("10"))

    def test_conta_paga_nao_e_editada(self):
        conta = self.conta("100")
        self.pagar(conta, "100")
        with self.assertRaises(s.ErroFinanceiro):
            s.editar_conta(conta, self.user, valor=D("90"))

    def test_parcelas_somam_o_total(self):
        contas = s.lancar_conta(self.tenant, self.user, natureza="pagar", descricao="Notebook", valor=D("100"),
                                vencimento=dt.date(2026, 1, 31), parcelas=3,
                                categoria=_categoria(self.tenant, "pagar"))
        self.assertEqual([c.valor for c in contas], [D("33.33"), D("33.33"), D("33.34")])
        self.assertEqual([c.vencimento for c in contas],
                         [dt.date(2026, 1, 31), dt.date(2026, 2, 28), dt.date(2026, 3, 31)])
        self.assertEqual(len({c.grupo for c in contas}), 1)


class CancelarTests(Base):
    def test_criterio_7_cancelada_sai_do_fluxo_e_fica_no_historico(self):
        conta = self.conta("500", vencimento=HOJE + dt.timedelta(days=2))
        s.cancelar_conta(conta, self.user, "duplicada")
        self.assertEqual(s.situacao(conta), s.Situacao.CANCELADA)
        self.assertEqual(s.em_aberto(conta), D("0"))
        dia = next(d for d in s.calendario(self.tenant, 2026, 3, HOJE)["dias"] if d["data"] == "2026-03-17")
        self.assertEqual(dia["saidas"], "0.00")
        evento = conta.eventos.get(acao=Evento.Acao.CANCELOU)
        self.assertEqual((evento.usuario, evento.motivo), (self.user, "duplicada"))
        self.assertIsNotNone(evento.quando)

    def test_cancelar_pede_motivo_e_recusa_conta_com_baixa(self):
        conta = self.conta("100")
        with self.assertRaises(s.ErroFinanceiro):
            s.cancelar_conta(conta, self.user, "  ")
        self.pagar(conta, "10")
        with self.assertRaises(s.ErroFinanceiro):
            s.cancelar_conta(conta, self.user, "motivo")


class DesfazerTests(Base):
    def test_criterio_10_desfazer_pagamento(self):
        conta = self.conta("300")
        baixa = self.pagar(conta, "300")
        with self.assertRaises(s.ErroFinanceiro):
            s.desfazer_baixa(baixa, self.user, "")
        s.desfazer_baixa(baixa, self.user, "paguei a conta errada")
        self.assertEqual(s.situacao(conta, HOJE), s.Situacao.ABERTA)
        self.assertEqual(s.saldo(self.banco), D("1000"))
        evento = conta.eventos.get(acao=Evento.Acao.DESFEZ_BAIXA)
        self.assertEqual((evento.usuario, evento.motivo), (self.user, "paguei a conta errada"))
        with self.assertRaises(s.ErroFinanceiro):
            s.desfazer_baixa(baixa, self.user, "de novo")


class CalendarioTests(Base):
    def test_criterio_8_entradas_saidas_saldo_e_negativo(self):
        self.conta("1500", vencimento=dt.date(2026, 3, 20))
        self.conta("800", Conta.Natureza.RECEBER, vencimento=dt.date(2026, 3, 25))
        cal = s.calendario(self.tenant, 2026, 3, HOJE)
        dias = {d["data"]: d for d in cal["dias"]}
        self.assertEqual(dias["2026-03-20"]["saidas"], "1500.00")
        self.assertEqual(dias["2026-03-20"]["saldo"], "-500.00")
        self.assertTrue(dias["2026-03-20"]["negativo"])
        self.assertEqual(dias["2026-03-25"]["entradas"], "800.00")
        self.assertEqual(dias["2026-03-25"]["saldo"], "300.00")
        self.assertFalse(dias["2026-03-25"]["negativo"])
        self.assertEqual(dias["2026-03-19"]["saldo"], "1000.00")

    def test_dias_passados_mostram_o_realizado(self):
        conta = self.conta("200", vencimento=dt.date(2026, 3, 5))
        s.baixar(conta, self.user, conta_bancaria=self.banco, data=dt.date(2026, 3, 5), valor=D("200"))
        dias = {d["data"]: d for d in s.calendario(self.tenant, 2026, 3, HOJE)["dias"]}
        self.assertTrue(dias["2026-03-05"]["realizado"])
        self.assertEqual(dias["2026-03-05"]["saidas"], "200.00")
        self.assertEqual(dias["2026-03-04"]["saldo"], "1000.00")
        self.assertEqual(dias["2026-03-05"]["saldo"], "800.00")

    def test_vencidas_pesam_sobre_hoje(self):
        self.conta("100", vencimento=dt.date(2026, 3, 1))
        cal = s.calendario(self.tenant, 2026, 3, HOJE)
        hoje = next(d for d in cal["dias"] if d["data"] == "2026-03-15")
        self.assertEqual(hoje["saidas"], "100.00")
        self.assertEqual(len(cal["vencidas"]), 1)

    def test_mes_futuro_parte_do_saldo_previsto(self):
        self.conta("300", vencimento=dt.date(2026, 3, 28))
        dia1 = s.calendario(self.tenant, 2026, 4, HOJE)["dias"][0]
        self.assertEqual(dia1["saldo"], "700.00")

    def test_criterio_9_data_a_confirmar_em_lista_a_parte(self):
        self.conta("90", vencimento=None)
        cal = s.calendario(self.tenant, 2026, 3, HOJE)
        self.assertEqual([c["valor"] for c in cal["sem_data"]], ["90.00"])
        self.assertTrue(all(d["saidas"] in ("0", "0.00") for d in cal["dias"]))
