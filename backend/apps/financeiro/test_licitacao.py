"""Financeiro — licitação. Cada "Critério N" é o critério de aceite N de
`docs/specs/financeiro-licitacao/spec.md`.

CNPJs e notas são de exemplo (dígito verificador válido, sem dado real de
terceiros).
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal as D
from unittest import mock

from django.test import TestCase
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.empresas.models import Empresa
from apps.fornecedores.models import Fornecedor
from apps.licitacoes.models import DocumentoFinanceiro, Fonte, ItemParticipado, OportunidadeSalva
from apps.tenants.atual import tenant_atual

from . import licitacao as L
from . import servicos as s
from .models import Conta, ContaEmpenho, EntregaFinanceira, NotaFiscal
from .notas import NotaInvalida, NotaLida, ler_xml
from .previsao import prever, somar_dias_uteis

EMPRESA = "11222333000181"
FORNECEDOR = "45723174000110"
TRANSPORTADORA = "11444777000161"
ORGAO = "10662072000158"
HOJE = dt.date(2026, 3, 2)  # segunda-feira


def nfe(numero="100", *, emit=FORNECEDOR, dest=EMPRESA, valor="4000.00", emissao="2026-03-02",
        dups=(), chave_fim=None) -> bytes:
    chave = ("3526031234567800019055001" + numero.zfill(9) + (chave_fim or "1234567890"))[:44].ljust(44, "0")
    cobr = "".join(f"<dup><nDup>{i}</nDup><dVenc>{v}</dVenc><vDup>{x}</vDup></dup>" for i, (v, x) in enumerate(dups, 1))
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe"><NFe><infNFe Id="NFe{chave}" versao="4.00">
<ide><serie>1</serie><nNF>{numero}</nNF><dhEmi>{emissao}T10:00:00-03:00</dhEmi></ide>
<emit><CNPJ>{emit}</CNPJ><xNome>Emitente Exemplo Ltda</xNome></emit>
<dest><CNPJ>{dest}</CNPJ><xNome>Destinatario Exemplo</xNome></dest>
<total><ICMSTot><vNF>{valor}</vNF></ICMSTot></total>
{"<cobr>" + cobr + "</cobr>" if cobr else ""}
</infNFe></NFe></nfeProc>""".encode()


def cte(numero="55", valor="350.00") -> bytes:
    chave = ("3526031144477700016157001" + numero.zfill(9) + "1234567890")[:44].ljust(44, "0")
    return f"""<cteProc xmlns="http://www.portalfiscal.inf.br/cte"><CTe><infCte Id="CTe{chave}">
<ide><serie>1</serie><nCT>{numero}</nCT><dhEmi>2026-03-02T09:00:00-03:00</dhEmi></ide>
<emit><CNPJ>{TRANSPORTADORA}</CNPJ><xNome>Transportes Exemplo</xNome></emit>
<rem><CNPJ>{EMPRESA}</CNPJ></rem>
<vPrest><vTPrest>{valor}</vTPrest></vPrest>
</infCte></CTe></cteProc>""".encode()


def digitada(numero="900", *, emit=FORNECEDOR, valor="1000.00", emissao=HOJE, venc=None) -> NotaLida:
    return NotaLida(modelo="digitada", chave="", numero=numero, serie="1", emitente_cnpj=emit,
                    emitente_nome="Emitente", destinatario_cnpj="", valor=D(valor), emissao=emissao,
                    vencimentos=[(venc, D(valor))] if venc else [])


class LicitacaoBase(TestCase):
    def setUp(self):
        for alvo in ("apps.financeiro.servicos.hoje", "apps.financeiro.licitacao.hoje"):
            patcher = mock.patch(alvo, return_value=HOJE)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.tenant = tenant_atual()
        self.user = User.objects.create_user(email="operador@empresa.com", password="x")
        Empresa.objects.create(tenant=self.tenant, nome="Empresa Exemplo Ltda", cnpj=EMPRESA)
        self.salva = OportunidadeSalva.objects.create(
            cnpj_orgao=ORGAO, ano_compra="2026", sequencial_compra="1", objeto="Ração", uf="DF",
            esfera="federal", prazo_pagamento_dias=30,
        )
        ItemParticipado.objects.create(oportunidade=self.salva, numero_item="1", vencedor_e_a_empresa=True)
        self.empenho = self.documento("empenho", "2026NE000001", "10000.00")
        self.conta = ContaEmpenho.objects.get(documento=self.empenho)

    def documento(self, tipo, numero, valor, data=HOJE, **extra) -> DocumentoFinanceiro:
        with self.captureOnCommitCallbacks(execute=True):
            return DocumentoFinanceiro.objects.create(
                oportunidade=self.salva, tipo=tipo, numero=numero, valor=D(valor), data=data,
                fonte=Fonte.TRANSPARENCIA, **extra,
            )

    def nota(self, conteudo: bytes | NotaLida, tipo, entrega=None):
        lida = conteudo if isinstance(conteudo, NotaLida) else ler_xml(conteudo)
        return L.lancar_nota(self.conta, self.user, tipo=tipo, nota=lida, entrega=entrega)

    def entregue(self, valor="4000.00", numero="500", nota_em=HOJE) -> EntregaFinanceira:
        entrega = L.nova_entrega(self.conta, self.user)
        self.nota(nfe(numero, emit=EMPRESA, dest=ORGAO, valor=valor), "venda", entrega)
        L.marcar_entregue(entrega, self.user, entregue_em=nota_em)
        entrega.refresh_from_db()
        return entrega


class PrevisaoTests(TestCase):
    def test_feriado_estadual_conta_e_municipal_nao(self):
        # 09/07 é feriado em SP (estado); 25/01 é feriado da capital (município).
        self.assertEqual(somar_dias_uteis(dt.date(2026, 7, 8), 1, "SP"), dt.date(2026, 7, 10))
        self.assertEqual(somar_dias_uteis(dt.date(2026, 7, 8), 1, "RJ"), dt.date(2026, 7, 9))
        self.assertEqual(somar_dias_uteis(dt.date(2027, 1, 22), 1, "SP"), dt.date(2027, 1, 25))

    def test_sem_prazo_e_data_a_confirmar(self):
        salva = OportunidadeSalva(prazo_pagamento_dias=None, esfera="federal", uf="DF")
        self.assertIsNone(prever(salva, HOJE))

    def test_prazo_em_dias_uteis(self):
        salva = OportunidadeSalva(prazo_pagamento_dias=5, prazo_pagamento_uteis=True, esfera="municipal", uf="SP")
        self.assertEqual(prever(salva, HOJE), dt.date(2026, 3, 9))


class EmpenhoEntregaTests(LicitacaoBase):
    def test_criterio_1_empenho_vira_conta_a_receber(self):
        self.assertEqual(self.conta.valor, D("10000.00"))
        self.assertEqual(L.a_entregar(self.conta), D("10000.00"))

    def test_criterio_2_entrega_com_nota_de_venda_vira_parcela(self):
        entrega = self.entregue("4000.00")
        self.assertEqual(entrega.conta_receber.valor, D("4000.00"))
        self.assertEqual(entrega.conta_receber.natureza, Conta.Natureza.RECEBER)
        self.assertEqual(L.a_entregar(self.conta), D("6000.00"))

    def test_criterio_3_entregar_mais_que_o_empenho_e_recusado(self):
        entrega = L.nova_entrega(self.conta, self.user)
        with self.assertRaises(s.ErroFinanceiro):
            self.nota(nfe("501", emit=EMPRESA, dest=ORGAO, valor="10000.01"), "venda", entrega)

    def test_entregue_cria_a_entrega_da_licitacao(self):
        entrega = self.entregue()
        self.assertEqual(entrega.entrega.data, HOJE)
        self.assertEqual(entrega.entrega.nota_fiscal, "500")
        self.assertEqual(entrega.nota_entregue_em, HOJE)


class NotasTests(LicitacaoBase):
    def test_criterio_4_vencimento_da_nota_do_cadastro_ou_a_confirmar(self):
        n1 = self.nota(nfe("101", dups=[("2026-04-01", "4000.00")]), "fornecedor")
        self.assertEqual(n1.contas.get().vencimento, dt.date(2026, 4, 1))

        Fornecedor.objects.create(nome="Fornecedor Exemplo", cnpj=FORNECEDOR, condicao_pagamento="30_60_90_dias")
        n2 = self.nota(nfe("102", valor="900.00"), "fornecedor")
        self.assertEqual([c.vencimento for c in n2.contas.order_by("parcela")],
                         [dt.date(2026, 4, 1), dt.date(2026, 5, 1), dt.date(2026, 5, 31)])
        self.assertEqual(sum(c.valor for c in n2.contas.all()), D("900.00"))

        n3 = self.nota(digitada("103", emit="11444777000161"), "fornecedor")
        self.assertIsNone(n3.contas.get().vencimento)

    def test_criterio_5_nota_duplicada_e_recusada(self):
        self.nota(nfe("104"), "fornecedor")
        with self.assertRaises(s.ErroFinanceiro):
            self.nota(nfe("104"), "fornecedor")
        self.nota(digitada("105"), "fornecedor")
        with self.assertRaises(s.ErroFinanceiro):
            self.nota(digitada("105"), "fornecedor")

    def test_xml_invalido_ou_de_outra_empresa_e_recusado(self):
        with self.assertRaises(NotaInvalida):
            ler_xml(b"<nada>")
        with self.assertRaises(NotaInvalida):
            ler_xml(b"<?xml version='1.0'?><!DOCTYPE x [<!ENTITY a 'b'>]><x>&a;</x>")
        with self.assertRaises(s.ErroFinanceiro):
            self.nota(nfe("106", dest="11444777000161"), "fornecedor")

    def test_cte_cria_a_conta_do_frete(self):
        entrega = L.nova_entrega(self.conta, self.user)
        nota = self.nota(cte(), "frete", entrega)
        conta = nota.contas.get()
        self.assertEqual((conta.natureza, conta.valor), (Conta.Natureza.PAGAR, D("350.00")))
        with self.assertRaises(s.ErroFinanceiro):
            self.nota(nfe("107"), "frete", entrega)

    def test_criterio_6_triangulacao_mostra_as_notas_que_faltam(self):
        entrega = L.nova_entrega(self.conta, self.user, caminho="triangulacao")
        self.assertEqual(L.notas_que_faltam(entrega), ["fornecedor", "remessa", "venda", "frete"])
        self.nota(nfe("108"), "fornecedor", entrega)
        self.nota(cte("56"), "frete", entrega)
        self.assertEqual(L.notas_que_faltam(entrega), ["remessa", "venda"])


class PrevisaoDaEntregaTests(LicitacaoBase):
    def test_criterio_7_federal_soma_10_dias_uteis_e_o_prazo(self):
        # 02/03/2026 + 10 dias úteis = 16/03; + 30 corridos = 15/04.
        entrega = self.entregue()
        self.assertEqual(entrega.previsao, dt.date(2026, 4, 15))
        self.assertEqual(entrega.previsao_origem, "real")
        self.assertEqual(entrega.conta_receber.vencimento, dt.date(2026, 4, 15))

    def test_criterio_14_estadual_so_o_prazo(self):
        self.salva.esfera = "estadual"
        self.salva.save()
        entrega = self.entregue()
        self.assertEqual(entrega.previsao, dt.date(2026, 4, 1))

    def test_criterio_8_liquidacao_do_portal_recalcula(self):
        entrega = self.entregue("4000.00")
        self.documento("liquidacao", "2026NS000001", "4000.00", data=dt.date(2026, 3, 20))
        entrega.refresh_from_db()
        self.assertEqual(entrega.previsao, dt.date(2026, 4, 19))
        self.assertEqual(entrega.previsao_origem, "liquidacao")

    def test_previsao_manual_fica_no_historico(self):
        entrega = self.entregue()
        L.editar_previsao(entrega, self.user, dt.date(2026, 5, 5), "o órgão avisou")
        entrega.refresh_from_db()
        self.assertEqual((entrega.previsao, entrega.previsao_origem), (dt.date(2026, 5, 5), "manual"))
        self.assertTrue(entrega.conta_receber.eventos.filter(dados__previsao_depois="2026-05-05").exists())
        L.marcar_entregue(entrega, self.user, entregue_em=HOJE)  # recalcular não apaga a manual
        entrega.refresh_from_db()
        self.assertEqual(entrega.previsao, dt.date(2026, 5, 5))

    def test_mudar_o_prazo_do_edital_recalcula(self):
        entrega = self.entregue()
        self.salva.prazo_pagamento_dias = None
        self.salva.save()
        L.recalcular_da_licitacao(self.salva)
        entrega.refresh_from_db()
        self.assertIsNone(entrega.previsao)


class PortalTests(LicitacaoBase):
    def test_criterio_9_pagamento_baixa_na_conta_dos_orgaos(self):
        banco = s.criar_conta_bancaria(self.tenant, self.user, nome="Banco PJ", saldo_inicial=D("0"),
                                       data_saldo_inicial=dt.date(2026, 1, 1))
        s.editar_conta_bancaria(banco, self.user, recebe_dos_orgaos=True)
        entrega = self.entregue("4000.00")
        self.documento("pagamento", "2026OB000001", "4000.00", data=dt.date(2026, 4, 10))
        entrega.refresh_from_db()
        self.assertEqual(s.situacao(entrega.conta_receber), s.Situacao.PAGA)
        self.assertEqual(s.saldo(banco), D("4000.00"))

    def test_sem_conta_padrao_fica_faltando_o_banco(self):
        entrega = self.entregue("4000.00")
        self.documento("pagamento", "2026OB000002", "4000.00")
        entrega.refresh_from_db()
        self.assertEqual(entrega.pagamento.numero, "2026OB000002")
        self.assertTrue(L.falta_banco(entrega))

    def test_dois_pares_possiveis_ficam_a_ligar(self):
        e1 = self.entregue("3000.00", "601")
        self.entregue("3000.00", "602")
        doc = self.documento("pagamento", "2026OB000003", "3000.00")
        self.assertIn(doc, list(L.a_ligar()))
        L.aplicar_documento(e1, doc, self.user)
        self.assertNotIn(doc, list(L.a_ligar()))


class CasamentoTests(LicitacaoBase):
    def test_criterio_10_fornecedor_vence_antes_do_orgao_pagar(self):
        # Caso SupraPet × IBAMA: a nota do fornecedor vence em 30 dias, o órgão paga depois.
        entrega = self.entregue()
        self.nota(nfe("110", dups=[("2026-04-01", "3000.00")], valor="3000.00"), "fornecedor", entrega)
        alertas = L.descasamentos(entrega)
        self.assertEqual(len(alertas), 1)
        self.assertEqual(alertas[0]["dias"], 14)  # 01/04 → 15/04

    def test_criterio_13_nota_do_fornecedor_cria_a_entrega_prevista_com_alerta(self):
        Fornecedor.objects.create(nome="Fornecedor Exemplo", cnpj=FORNECEDOR, prazo_entrega_dias=10,
                                  condicao_pagamento="30_dias")
        nota = self.nota(nfe("111", valor="3000.00"), "fornecedor")
        entrega = nota.entrega
        self.assertEqual(entrega.situacao, "prevista")
        self.assertEqual(entrega.previsto_para, dt.date(2026, 3, 12))
        # 12/03 + 10 dias úteis = 26/03; + 30 = 25/04. O fornecedor vence em 01/04.
        self.assertEqual(entrega.previsao, dt.date(2026, 4, 25))
        self.assertEqual(L.descasamentos(entrega)[0]["dias"], 24)


class TorreTests(LicitacaoBase):
    def test_criterio_11_recebido_so_com_tudo_pago_e_ata_fechada(self):
        ata = self.documento("ata", "ATA-1", "20000.00", vigente_ate=dt.date(2026, 12, 31))
        self.assertEqual(L.andamento(self.salva, HOJE)["etapa"], "empenho")
        entrega = self.entregue("10000.00")
        self.assertEqual(L.andamento(self.salva, HOJE)["etapa"], "entrega")
        self.documento("pagamento", "2026OB000009", "10000.00")
        andamento = L.andamento(self.salva, HOJE)
        self.assertEqual((andamento["entregas_pagas"], andamento["entregas"]), (1, 1))
        self.assertEqual(andamento["saldo_ata"], "10000.00")
        self.assertEqual(andamento["etapa"], "liquidado")  # a ata ainda tem saldo e vale
        ata.vigente_ate = dt.date(2026, 3, 1)
        ata.save()
        self.assertEqual(L.andamento(self.salva, HOJE)["etapa"], "recebido")
        self.assertIsNotNone(entrega.pk)

    def test_torre_usa_o_financeiro(self):
        from apps.licitacoes.torre import avaliar

        self.entregue("4000.00")
        self.documento("pagamento", "2026OB000010", "4000.00")
        cartao, _ = avaliar(OportunidadeSalva.objects.get(pk=self.salva.pk), HOJE)
        # Pago um pedaço, ainda há R$ 6.000 a entregar: não é Recebido.
        self.assertEqual(cartao["etapa"], "liquidado")
        self.assertEqual(cartao["financeiro"]["a_entregar"], "6000.00")


class MigracaoTests(TestCase):
    def test_criterio_12_migracao_cria_conta_e_parcela(self):
        from importlib import import_module

        from django.apps import apps as global_apps

        from apps.licitacoes.models import Entrega

        salva = OportunidadeSalva.objects.create(cnpj_orgao=ORGAO, ano_compra="2026", sequencial_compra="9")
        # Documento gravado sem passar pelo sinal (como os que já existiam).
        DocumentoFinanceiro.objects.bulk_create([
            DocumentoFinanceiro(oportunidade=salva, tipo="empenho", numero="2026NE9", valor=D("500.00"), data=HOJE),
            DocumentoFinanceiro(oportunidade=salva, tipo="pagamento", numero="2026OB9", valor=D("500.00"), data=HOJE),
        ])
        Entrega.objects.create(oportunidade=salva, data=HOJE)

        import_module("apps.financeiro.migrations.0004_migrar_empenhos").migrar(global_apps, None)

        conta = ContaEmpenho.objects.get(oportunidade=salva)
        entrega = conta.entregas.get()
        self.assertEqual(entrega.situacao, "entregue")
        self.assertEqual(entrega.conta_receber.valor, D("500.00"))
        self.assertEqual(entrega.pagamento.numero, "2026OB9")


class CalendarioTests(LicitacaoBase):
    def test_saldo_a_entregar_aparece_sem_data(self):
        self.entregue("4000.00")
        cal = s.calendario(self.tenant, 2026, 3, HOJE)
        a_entregar = [c for c in cal["sem_data"] if c["situacao"] == "a_entregar"]
        self.assertEqual([c["valor"] for c in a_entregar], ["6000.00"])


class ApiTests(LicitacaoBase, APITestCase):
    URL = "/api/financeiro/"

    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.user)

    def test_banco_criado_ja_marcado_desmarca_o_outro(self):
        def criar(nome, marca):
            r = self.client.post(self.URL + "contas-bancarias/", {
                "nome": nome, "data_saldo_inicial": "2026-01-01", "recebe_dos_orgaos": marca}, format="json")
            self.assertEqual(r.status_code, 201, r.data)
            return r.data
        a = criar("Banco A", True)
        b = criar("Banco B", True)
        self.assertTrue(b["recebe_dos_orgaos"])
        self.assertFalse(self.client.get(f"{self.URL}contas-bancarias/{a['id']}/").data["recebe_dos_orgaos"])

    def test_fluxo_pela_api(self):
        base = f"{self.URL}licitacoes/{self.salva.pk}/"
        r = self.client.patch(base, {"prazo_pagamento_dias": 15, "esfera": "estadual"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        empenho = r.data["empenhos"][0]
        self.assertEqual(empenho["a_entregar"], "10000.00")

        r = self.client.post(f"{self.URL}empenhos/{empenho['id']}/entregas/", {"caminho": "triangulacao"},
                             format="json")
        self.assertEqual(r.status_code, 201, r.data)
        entrega = r.data["id"]
        self.assertEqual(len(r.data["notas_faltando"]), 4)

        r = self.client.post(f"{self.URL}empenhos/{empenho['id']}/notas/", {
            "tipo": "venda", "entrega": entrega, "numero": "77", "emitente_cnpj": "11.222.333/0001-81",
            "valor": "2500.00", "emissao": "2026-03-02"}, format="multipart")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["conta_receber"]["valor"], "2500.00")

        r = self.client.post(f"{self.URL}entregas/{entrega}/entregue/", {"entregue_em": "2026-03-02"},
                             format="json")
        self.assertEqual(str(r.data["previsao"]), "2026-03-17")  # estadual: só os 15 dias

        r = self.client.put(f"{self.URL}entregas/{entrega}/previsao/", {"previsao": "2026-04-01",
                            "motivo": "o órgão avisou"}, format="json")
        self.assertEqual((str(r.data["previsao"]), r.data["previsao_origem"]), ("2026-04-01", "manual"))

        r = self.client.get(base)
        self.assertEqual(r.data["empenhos"][0]["a_entregar"], "7500.00")
        self.assertEqual(r.data["andamento"]["etapa"], "entrega")

    def test_nota_repetida_volta_400_com_mensagem(self):
        url = f"{self.URL}empenhos/{self.conta.pk}/notas/"
        dados = {"tipo": "fornecedor", "numero": "5", "emitente_cnpj": FORNECEDOR, "valor": "10.00",
                 "emissao": "2026-03-02"}
        self.assertEqual(self.client.post(url, dados, format="multipart").status_code, 201)
        r = self.client.post(url, dados, format="multipart")
        self.assertEqual(r.status_code, 400)
        self.assertIn("detail", r.data)
