"""Financeiro — relatórios (GEN-113). Cada "Critério N" é o critério de aceite
N de `docs/specs/financeiro-relatorios/spec.md`.

OFX, números de conta e CNPJs são inventados (sem dado real de terceiros)."""

from __future__ import annotations

import datetime as dt
import io
from decimal import Decimal as D

from django.core.files.uploadedfile import SimpleUploadedFile
from openpyxl import load_workbook
from rest_framework.test import APITestCase

from apps.tenants.atual import tenant_atual

from . import conciliacao as C
from . import gestao as G
from . import relatorios as R
from . import servicos as s
from .models import Categoria, Conta, Evento, MovimentoBanco
from .test_gestao import GestaoBase
from .test_licitacao import LicitacaoBase, digitada

P = Categoria.Papel
NUMERO = "123456"  # conta fictícia


def ofx(movimentos, *, conta="12345-6", saldo="1000.00", data_saldo="20260320") -> bytes:
    """Um extrato OFX 1.x (SGML), como os bancos exportam."""

    linhas = "".join(
        f"<STMTTRN>\n<TRNTYPE>{'DEBIT' if v.startswith('-') else 'CREDIT'}\n<DTPOSTED>{d}\n<TRNAMT>{v}\n"
        f"<FITID>{fitid}\n<MEMO>{memo}\n</STMTTRN>\n"
        for fitid, d, v, memo in movimentos
    )
    texto = f"""OFXHEADER:100
DATA:OFXSGML
VERSION:102
SECURITY:NONE
ENCODING:USASCII
CHARSET:1252
COMPRESSION:NONE
OLDFILEUID:NONE
NEWFILEUID:NONE

<OFX>
<SIGNONMSGSRSV1>
<SONRS>
<STATUS>
<CODE>0
<SEVERITY>INFO
</STATUS>
<DTSERVER>20260320120000[-3:BRT]
<LANGUAGE>POR
</SONRS>
</SIGNONMSGSRSV1>
<BANKMSGSRSV1>
<STMTTRNRS>
<TRNUID>1
<STATUS>
<CODE>0
<SEVERITY>INFO
</STATUS>
<STMTRS>
<CURDEF>BRL
<BANKACCTFROM>
<BANKID>0001
<ACCTID>{conta}
<ACCTTYPE>CHECKING
</BANKACCTFROM>
<BANKTRANLIST>
<DTSTART>20260301
<DTEND>20260320
{linhas}</BANKTRANLIST>
<LEDGERBAL>
<BALAMT>{saldo}
<DTASOF>{data_saldo}
</LEDGERBAL>
</STMTRS>
</STMTTRNRS>
</BANKMSGSRSV1>
</OFX>
"""
    return texto.encode("cp1252")


class ConciliacaoBase(GestaoBase):
    def setUp(self):
        super().setUp()
        s.editar_conta_bancaria(self.banco, self.user, numero_conta="12345-6")
        self.banco.refresh_from_db()

    def conta_paga(self, valor="3000", data=dt.date(2026, 3, 11), natureza="pagar", **baixa):
        categoria = self.cat(P.OUTRAS_RECEITAS if natureza == "receber" else P.OUTRAS_DESPESAS)
        [conta] = s.lancar_conta(self.tenant, self.user, natureza=natureza, descricao="Conta", valor=D(valor),
                                 vencimento=data, categoria=categoria)
        s.baixar(conta, self.user, conta_bancaria=self.banco, data=data, valor=D(valor), **baixa)
        return conta

    def importar(self, *movimentos, **kw):
        return C.importar(self.tenant, self.user, ofx(movimentos, **kw), "extrato.ofx")

    def movimento(self, fitid) -> MovimentoBanco:
        return MovimentoBanco.objects.get(fitid=fitid)


class LeituraTests(ConciliacaoBase):
    def test_le_o_ofx_antigo_com_virgula_e_acento(self):
        lido = C.ler_ofx(ofx([("A1", "20260310", "4000.00", "TED RECEBIDA"),
                              ("A2", "20260311", "-3000,00", "PAGAMENTO Ç")]))
        self.assertEqual(lido["numero_conta"], NUMERO)
        self.assertEqual(lido["saldo"], D("1000.00"))
        self.assertEqual(lido["data_saldo"], dt.date(2026, 3, 20))
        self.assertEqual([m["valor"] for m in lido["movimentos"]], [D("4000.00"), D("-3000.00")])
        self.assertEqual(lido["movimentos"][1]["descricao"], "PAGAMENTO Ç")

    def test_arquivo_em_outro_formato_e_recusado_com_o_motivo(self):
        with self.assertRaisesMessage(s.ErroFinanceiro, "não é um extrato OFX"):
            C.ler_ofx(b"data;valor\n2026-03-01;10\n")
        with self.assertRaisesMessage(s.ErroFinanceiro, "fora do padrão"):
            C.ler_ofx(b"OFXHEADER:100\n\n<OFX><BANKMSGSRSV1>quebrado")
        with self.assertRaisesMessage(s.ErroFinanceiro, "vazio"):
            C.ler_ofx(b"")


class ImportacaoTests(ConciliacaoBase):
    def test_criterio_2_conta_nao_cadastrada_e_recusada_com_o_motivo(self):
        with self.assertRaisesMessage(s.ErroFinanceiro, "A conta 999999 do arquivo não está cadastrada"):
            self.importar(("A1", "20260310", "10.00", "X"), conta="99999-9")
        self.assertFalse(MovimentoBanco.objects.exists())

    def test_data_com_hora_e_fuso_vale_o_dia_em_brasilia(self):
        texto = ofx([("A1", "20260311", "1.00", "X")]).replace(b"<DTPOSTED>20260311", b"<DTPOSTED>20260311223000[-3:BRT]")
        self.assertEqual(C.ler_ofx(texto)["movimentos"][0]["data"], dt.date(2026, 3, 11))

    def test_criterio_1_importar_de_novo_nao_duplica(self):
        movimentos = [("A1", "20260310", "4000.00", "TED"), ("A2", "20260311", "-3000.00", "BOLETO")]
        primeira = self.importar(*movimentos)
        self.assertEqual((primeira.novos, primeira.repetidos), (2, 0))
        segunda = self.importar(*movimentos, ("A3", "20260312", "-50.00", "TARIFA"))
        self.assertEqual((segunda.novos, segunda.repetidos), (1, 2))
        self.assertEqual(MovimentoBanco.objects.count(), 3)
        self.assertTrue(Evento.objects.filter(acao=Evento.Acao.IMPORTOU_OFX).exists())

    def test_numero_da_conta_so_digitos_e_sem_repetir(self):
        self.assertEqual(self.banco.numero_conta, NUMERO)
        with self.assertRaisesMessage(s.ErroFinanceiro, "outra conta bancária com este número"):
            s.criar_conta_bancaria(self.tenant, self.user, nome="Outra", saldo_inicial=D("0"),
                                   data_saldo_inicial=dt.date(2026, 1, 1), numero_conta="123.456")

    def test_conta_com_extrato_importado_e_desativada_nao_apagada(self):
        self.importar(("A1", "20260310", "10.00", "X"))
        self.assertEqual(s.remover_conta_bancaria(self.banco, self.user), "desativada")


class CasamentoTests(ConciliacaoBase):
    def test_criterio_3_mesmo_valor_e_ate_2_dias_casa_sozinho(self):
        conta = self.conta_paga("3000", dt.date(2026, 3, 11))
        longe = self.conta_paga("700", dt.date(2026, 3, 1))
        self.importar(("A1", "20260313", "-3000.00", "BOLETO"), ("A2", "20260305", "-700.00", "BOLETO"))
        casado = self.movimento("A1")
        self.assertEqual(casado.baixa.conta, conta)
        self.assertTrue(casado.automatico)
        # 4 dias de diferença: fica pendente.
        self.assertFalse(self.movimento("A2").conciliado)
        self.assertFalse(hasattr(longe.baixas.get(), "movimento_banco"))

    def test_juros_contam_no_valor_do_banco(self):
        self.conta_paga("100", dt.date(2026, 3, 10), juros=D("5"))
        self.importar(("A1", "20260310", "-105.00", "BOLETO"))
        self.assertTrue(self.movimento("A1").conciliado)

    def test_sentido_diferente_nao_casa(self):
        self.conta_paga("100", dt.date(2026, 3, 10), natureza="receber")
        self.importar(("A1", "20260310", "-100.00", "BOLETO"))
        self.assertFalse(self.movimento("A1").conciliado)

    def test_criterio_4_mais_de_uma_possivel_a_equipe_escolhe(self):
        a = self.conta_paga("500", dt.date(2026, 3, 10))
        b = self.conta_paga("500", dt.date(2026, 3, 11))
        self.importar(("A1", "20260310", "-500.00", "BOLETO"))
        movimento = self.movimento("A1")
        self.assertFalse(movimento.conciliado)
        self.assertEqual({x.conta_id for x in C.opcoes(movimento)["baixas"]}, {a.pk, b.pk})
        C.casar(movimento, self.user, baixa=b.baixas.get())
        movimento.refresh_from_db()
        self.assertEqual(movimento.baixa.conta, b)
        self.assertFalse(movimento.automatico)
        with self.assertRaisesMessage(s.ErroFinanceiro, "já está conciliado"):
            C.casar(movimento, self.user, baixa=a.baixas.get())

    def test_dois_movimentos_iguais_para_um_pagamento_a_equipe_escolhe(self):
        self.conta_paga("500", dt.date(2026, 3, 10))
        self.importar(("A1", "20260310", "-500.00", "BOLETO"), ("A2", "20260310", "-500.00", "BOLETO"))
        self.assertFalse(MovimentoBanco.objects.filter(baixa__isnull=False).exists())

    def test_escolha_com_valor_diferente_e_recusada(self):
        outra = self.conta_paga("499", dt.date(2026, 3, 10))
        self.importar(("A1", "20260310", "-500.00", "BOLETO"))
        with self.assertRaisesMessage(s.ErroFinanceiro, "não bate"):
            C.casar(self.movimento("A1"), self.user, baixa=outra.baixas.get())

    def test_transferencia_casa_nas_duas_contas(self):
        poupanca = s.criar_conta_bancaria(self.tenant, self.user, nome="Poupança", saldo_inicial=D("0"),
                                          data_saldo_inicial=dt.date(2026, 1, 1), numero_conta="777")
        transferencia = s.transferir(self.tenant, self.user, origem=self.banco, destino=poupanca,
                                     valor=D("200"), data=dt.date(2026, 3, 10))
        self.importar(("A1", "20260310", "-200.00", "TRANSF"))
        C.importar(self.tenant, self.user, ofx([("B1", "20260310", "200.00", "TRANSF")], conta="777"))
        self.assertEqual(self.movimento("A1").transferencia, transferencia)
        self.assertEqual(self.movimento("B1").transferencia, transferencia)

    def test_conta_em_aberto_e_sugerida_e_nunca_baixada_sozinha(self):
        [conta] = s.lancar_conta(self.tenant, self.user, natureza="pagar", descricao="Aluguel", valor=D("1500"),
                                 vencimento=dt.date(2026, 3, 10), categoria=self.cat(P.OUTRAS_DESPESAS))
        self.importar(("A1", "20260311", "-1500.00", "ALUGUEL"))
        movimento = self.movimento("A1")
        self.assertFalse(movimento.conciliado)
        self.assertFalse(conta.baixas.exists())
        self.assertEqual([c.pk for c in C.opcoes(movimento)["contas_em_aberto"]], [conta.pk])

        C.baixar_e_casar(movimento, self.user, conta)
        movimento.refresh_from_db()
        baixa = conta.baixas.get()
        self.assertEqual((baixa.data, baixa.valor, baixa.conta_bancaria), (dt.date(2026, 3, 11), D("1500"), self.banco))
        self.assertEqual(movimento.baixa, baixa)
        self.assertEqual(s.situacao(conta), s.Situacao.PAGA)

    def test_criterio_5_sem_conta_cria_a_partir_do_movimento(self):
        self.importar(("A1", "20260312", "-35.90", "TARIFA PACOTE"))
        movimento = self.movimento("A1")
        tarifas = Categoria.objects.do_tenant(self.tenant).get(nome="Tarifas bancárias")
        C.criar_conta(movimento, self.user, descricao="", categoria=tarifas)
        movimento.refresh_from_db()
        conta = movimento.baixa.conta
        self.assertEqual((conta.descricao, conta.valor, conta.natureza), ("TARIFA PACOTE", D("35.90"), "pagar"))
        self.assertEqual(conta.categoria, tarifas)
        self.assertTrue(conta.centro_custo.geral)
        self.assertEqual(s.situacao(conta), s.Situacao.PAGA)

    def test_desfazer_fica_no_historico_e_o_pagamento_continua(self):
        conta = self.conta_paga("3000", dt.date(2026, 3, 11))
        self.importar(("A1", "20260311", "-3000.00", "BOLETO"))
        movimento = self.movimento("A1")
        with self.assertRaisesMessage(s.ErroFinanceiro, "motivo"):
            C.desfazer(movimento, self.user, "")
        C.desfazer(movimento, self.user, "Era outro boleto")
        movimento.refresh_from_db()
        self.assertFalse(movimento.conciliado)
        self.assertEqual(s.situacao(conta), s.Situacao.PAGA)
        evento = Evento.objects.get(acao=Evento.Acao.DESFEZ_CONCILIACAO)
        self.assertEqual((evento.conta, evento.motivo), (conta, "Era outro boleto"))


class SaldoTests(ConciliacaoBase):
    def test_criterio_6_conciliados_pendentes_e_diferenca_de_saldo(self):
        # Licita: 1000 inicial − 3000 + 4000 = 2000. Banco diz 1964,10 (tarifa não lançada).
        self.conta_paga("3000", dt.date(2026, 3, 11))
        self.conta_paga("4000", dt.date(2026, 3, 10), natureza="receber")
        self.conta_paga("999", dt.date(2026, 3, 25))  # depois da data do saldo: não conta
        self.importar(("A1", "20260311", "-3000.00", "BOLETO"), ("A2", "20260310", "4000.00", "TED"),
                      ("A3", "20260312", "-35.90", "TARIFA"), saldo="1964.10", data_saldo="20260320")
        r = C.resumo(self.banco)
        self.assertEqual((r["conciliados"], r["pendentes"]), (2, 1))
        self.assertEqual(r["saldo_banco"], D("1964.10"))
        self.assertEqual(r["saldo_licita"], D("2000.00"))
        self.assertEqual(r["diferenca"], D("-35.90"))


class ResultadoTests(LicitacaoBase):
    """Critérios 7 e 9 com contas que caem em meses diferentes."""

    def setUp(self):
        super().setUp()
        self.banco = s.criar_conta_bancaria(self.tenant, self.user, nome="Banco PJ", saldo_inicial=D("0"),
                                            data_saldo_inicial=dt.date(2026, 1, 1))

    def cat(self, papel):
        return G.categoria_do_papel(self.tenant, papel)

    def test_criterios_7_e_9_caixa_e_competencia_mudam_o_mes(self):
        # Nota do fornecedor emitida em 02/03, vence 01/04, paga 03/04.
        self.nota(digitada("900", valor="1000.00", emissao=dt.date(2026, 3, 2), venc=dt.date(2026, 4, 1)),
                  "fornecedor")
        produto = Conta.objects.get(nota__numero="900")
        s.baixar(produto, self.user, conta_bancaria=self.banco, data=dt.date(2026, 4, 3), valor=D("1000"),
                 juros=D("10"))
        # Venda: nota de venda emitida em 02/03, recebida em 15/04.
        entrega = self.entregue("4000.00")
        s.baixar(entrega.conta_receber, self.user, conta_bancaria=self.banco, data=dt.date(2026, 4, 15),
                 valor=D("4000"))
        # Despesa sem nota: vence em março, paga em março.
        [aluguel] = s.lancar_conta(self.tenant, self.user, natureza="pagar", descricao="Aluguel",
                                   valor=D("1500"), vencimento=dt.date(2026, 3, 10),
                                   categoria=Categoria.objects.do_tenant(self.tenant).get(nome="Aluguel"))
        s.baixar(aluguel, self.user, conta_bancaria=self.banco, data=dt.date(2026, 3, 10), valor=D("1500"))
        # Fora do resultado: transferência e conta cancelada.
        outro = s.criar_conta_bancaria(self.tenant, self.user, nome="Caixa", saldo_inicial=D("0"),
                                       data_saldo_inicial=dt.date(2026, 1, 1))
        s.transferir(self.tenant, self.user, origem=self.banco, destino=outro, valor=D("50"),
                     data=dt.date(2026, 3, 5))
        [cancelada] = s.lancar_conta(self.tenant, self.user, natureza="pagar", descricao="Erro",
                                     valor=D("70"), vencimento=dt.date(2026, 3, 5),
                                     categoria=self.cat(P.OUTRAS_DESPESAS))
        s.cancelar_conta(cancelada, self.user, "lançada errado")
        # Sem data: só conta à parte na competência.
        s.lancar_conta(self.tenant, self.user, natureza="pagar", descricao="A confirmar", valor=D("10"),
                       vencimento=None, categoria=self.cat(P.OUTRAS_DESPESAS))

        competencia = R.resultado(self.tenant, 2026, 3, R.Chave.COMPETENCIA)
        self.assertEqual(competencia["receitas"], D("4000.00"))
        self.assertEqual(competencia["despesas"], D("2500.00"))
        self.assertEqual(competencia["resultado"], D("1500.00"))
        self.assertEqual(competencia["sem_data"], 1)
        grupos = {g["nome"]: g for g in competencia["grupos"]}
        self.assertEqual(list(grupos), ["Receitas", "Custos da licitação", "Despesas da empresa"])
        self.assertEqual(grupos["Custos da licitação"]["total"], D("-1000.00"))
        self.assertEqual([(c["nome"], c["total"]) for c in grupos["Despesas da empresa"]["categorias"]],
                         [("Aluguel", D("-1500.00"))])

        caixa_marco = R.resultado(self.tenant, 2026, 3, R.Chave.CAIXA)
        self.assertEqual((caixa_marco["receitas"], caixa_marco["despesas"]), (D("0"), D("1500.00")))
        caixa_abril = R.resultado(self.tenant, 2026, 4, R.Chave.CAIXA)
        self.assertEqual(caixa_abril["receitas"], D("4000.00"))
        self.assertEqual(caixa_abril["despesas"], D("1010.00"))  # com os juros
        self.assertEqual(caixa_abril["resultado"], D("2990.00"))

    def test_criterios_8_e_10_planilha_uma_aba_por_mes(self):
        [aluguel] = s.lancar_conta(self.tenant, self.user, natureza="pagar", descricao="Aluguel",
                                   valor=D("1500"), vencimento=dt.date(2026, 3, 10),
                                   categoria=Categoria.objects.do_tenant(self.tenant).get(nome="Aluguel"))
        s.baixar(aluguel, self.user, conta_bancaria=self.banco, data=dt.date(2026, 4, 2), valor=D("1500"))

        livro = load_workbook(io.BytesIO(R.gerar_planilha(self.tenant, (2026, 2), (2026, 4), R.Chave.CAIXA)))
        self.assertEqual(livro.sheetnames, ["2026-02", "2026-03", "2026-04"])
        for aba in livro.worksheets:
            self.assertEqual(tuple(c.value for c in aba[1]), R.COLUNAS)
        self.assertEqual(livro["2026-03"].max_row, 1)  # vazia: só o cabeçalho
        linha = [c.value for c in livro["2026-04"][2]]
        self.assertEqual(linha[1:4], ["Aluguel", "Aluguel", "Geral"])
        self.assertEqual(linha[6], -1500)
        self.assertEqual(linha[7], "Paga")
        self.assertEqual(linha[8], "Banco PJ")
        self.assertEqual(linha[9].date(), dt.date(2026, 4, 2))

        # Critério 9: na competência a mesma conta vai para março.
        livro = load_workbook(io.BytesIO(R.gerar_planilha(self.tenant, (2026, 2), (2026, 4), R.Chave.COMPETENCIA)))
        self.assertEqual(livro["2026-03"].max_row, 2)
        self.assertEqual(livro["2026-04"].max_row, 1)

    def test_planilha_da_venda_tem_o_orgao_e_a_nota(self):
        entrega = self.entregue("4000.00", numero="500")
        livro = load_workbook(io.BytesIO(R.gerar_planilha(self.tenant, (2026, 3), (2026, 3), R.Chave.COMPETENCIA)))
        linha = [c.value for c in livro["2026-03"][2]]
        self.assertEqual(linha[5], "500")
        self.assertEqual(linha[6], 4000)
        self.assertEqual(linha[2], entrega.conta_receber.categoria.nome)

    def test_periodo_invalido_e_recusado(self):
        with self.assertRaisesMessage(s.ErroFinanceiro, "vem antes"):
            R.gerar_planilha(self.tenant, (2026, 4), (2026, 3), R.Chave.CAIXA)
        with self.assertRaisesMessage(s.ErroFinanceiro, "até 36 meses"):
            R.gerar_planilha(self.tenant, (2020, 1), (2026, 1), R.Chave.CAIXA)
        with self.assertRaisesMessage(s.ErroFinanceiro, "caixa ou competência"):
            R.resultado(self.tenant, 2026, 3, "outra")


class RelatoriosApiTests(APITestCase):
    def setUp(self):
        from apps.accounts.models import User

        self.tenant = tenant_atual()
        self.user = User.objects.create_user(email="operador@empresa.com", password="x")
        self.client.force_authenticate(self.user)
        self.banco = s.criar_conta_bancaria(self.tenant, self.user, nome="Banco PJ", saldo_inicial=D("1000"),
                                            data_saldo_inicial=dt.date(2026, 1, 1), numero_conta="12345-6")

    def subir(self, conteudo: bytes):
        arquivo = SimpleUploadedFile("extrato.ofx", conteudo, content_type="application/x-ofx")
        return self.client.post("/api/financeiro/conciliacao/importar/", {"arquivo": arquivo}, format="multipart")

    def test_importar_criar_conta_desfazer_pela_api(self):
        resposta = self.subir(ofx([("A1", "20260312", "-35.90", "TARIFA")], saldo="964.10"))
        self.assertEqual(resposta.status_code, 201, resposta.data)
        self.assertEqual(resposta.data["importacao"]["novos"], 1)
        self.assertEqual(resposta.data["resumo"]["diferenca"], "-35.90")
        pendente = resposta.data["pendentes"][0]
        self.assertEqual(pendente["valor"], "-35.90")
        self.assertIn("contas_em_aberto", pendente["opcoes"])

        tarifas = Categoria.objects.do_tenant(self.tenant).get(nome="Tarifas bancárias")
        url = f"/api/financeiro/conciliacao/movimentos/{pendente['id']}/"
        resposta = self.client.post(url + "criar-conta/", {"categoria": tarifas.pk}, format="json")
        self.assertEqual(resposta.status_code, 201, resposta.data)
        self.assertEqual(resposta.data["resumo"]["diferenca"], "0.00")
        self.assertEqual(resposta.data["conciliados"][0]["baixa"]["descricao"], "TARIFA")

        self.assertEqual(self.client.post(url + "desfazer/", {}, format="json").status_code, 400)
        resposta = self.client.post(url + "desfazer/", {"motivo": "teste"}, format="json")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.data["resumo"]["pendentes"], 1)
        tela = self.client.get(f"/api/financeiro/conciliacao/{self.banco.pk}/")
        self.assertEqual(len(tela.data["pendentes"]), 1)

    def test_recusas(self):
        self.assertEqual(self.client.post("/api/financeiro/conciliacao/importar/", {}).status_code, 400)
        resposta = self.subir(b"nao sou ofx")
        self.assertEqual(resposta.status_code, 400)
        self.assertIn("OFX", resposta.data["detail"])
        resposta = self.subir(ofx([("A1", "20260312", "-1.00", "X")], conta="555"))
        self.assertIn("não está cadastrada", resposta.data["detail"])
        self.assertEqual(self.client.get("/api/financeiro/resultado/?mes=2026-13").status_code, 400)
        self.assertEqual(self.client.get("/api/financeiro/exportar/?inicio=x").status_code, 400)

    def test_resultado_e_exportar(self):
        resposta = self.client.get("/api/financeiro/resultado/?mes=2026-03&chave=competencia")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual((resposta.data["chave"], resposta.data["resultado"]), ("competencia", "0.00"))
        resposta = self.client.get("/api/financeiro/exportar/?inicio=2026-01&fim=2026-03&chave=caixa")
        self.assertEqual(resposta.status_code, 200)
        self.assertIn("financeiro-caixa-2026-01-a-2026-03.xlsx", resposta["Content-Disposition"])
        livro = load_workbook(io.BytesIO(resposta.content))
        self.assertEqual(livro.sheetnames, ["2026-01", "2026-02", "2026-03"])

    def test_numero_da_conta_na_api_de_contas_bancarias(self):
        resposta = self.client.get(f"/api/financeiro/contas-bancarias/{self.banco.pk}/")
        self.assertEqual(resposta.data["numero_conta"], "123456")
        resposta = self.client.post("/api/financeiro/contas-bancarias/", {
            "nome": "Outra", "data_saldo_inicial": "2026-01-01", "numero_conta": "12345-6"}, format="json")
        self.assertEqual(resposta.status_code, 400)

