"""Financeiro — gestão (GEN-112). Cada "Critério N" é o critério de aceite N
de `docs/specs/financeiro-gestao/spec.md`.

CNPJs e notas são de exemplo (sem dado real de terceiros)."""

from __future__ import annotations

import datetime as dt
from decimal import Decimal as D

from django.test import TestCase
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.cotador.models import Cotacao, ItemCotacao, OfertaFornecedor
from apps.fornecedores.models import Fornecedor
from apps.notificacoes.models import PRECISA_DE_VOCE, Notificacao
from apps.tenants.atual import tenant_atual

from . import gestao as G
from . import licitacao as L
from . import servicos as s
from .lucro import lucro
from .models import Categoria, CentroCusto, Conta, Evento
from .test_licitacao import EMPRESA, FORNECEDOR, HOJE, ORGAO, LicitacaoBase, cte, nfe

P = Categoria.Papel


class GestaoBase(TestCase):
    def setUp(self):
        self.tenant = tenant_atual()
        self.user = User.objects.create_user(email="operador@empresa.com", password="x")
        self.banco = s.criar_conta_bancaria(self.tenant, self.user, nome="Banco PJ", saldo_inicial=D("1000"),
                                            data_saldo_inicial=dt.date(2026, 1, 1))

    def cat(self, papel) -> Categoria:
        return G.categoria_do_papel(self.tenant, papel)

    def lancar(self, categoria=None, natureza="pagar", **kw) -> Conta:
        return s.lancar_conta(self.tenant, self.user, natureza=natureza, descricao="Conta", valor=D("100"),
                              vencimento=HOJE, categoria=categoria or self.cat(P.OUTRAS_DESPESAS), **kw)[0]


class PlanoDeContasTests(GestaoBase):
    def test_lista_inicial_criada_uma_vez(self):
        G.garantir_plano(self.tenant)
        G.garantir_plano(self.tenant)
        grupos = Categoria.objects.do_tenant(self.tenant).filter(grupo=None)
        self.assertEqual([g.nome for g in grupos], ["Receitas", "Custos da licitação", "Despesas da empresa"])
        self.assertEqual(Categoria.objects.do_tenant(self.tenant).exclude(grupo=None).count(), 13)
        self.assertEqual(CentroCusto.objects.do_tenant(self.tenant).filter(geral=True).count(), 1)

    def test_criterio_1_conta_sem_categoria_e_recusada(self):
        with self.assertRaisesMessage(s.ErroFinanceiro, "Escolha a categoria"):
            s.lancar_conta(self.tenant, self.user, natureza="pagar", descricao="X", valor=D("10"), vencimento=HOJE)
        with self.assertRaisesMessage(s.ErroFinanceiro, "receita"):
            self.lancar(categoria=self.cat(P.OUTRAS_DESPESAS), natureza="receber")
        grupo = Categoria.objects.do_tenant(self.tenant).get(nome="Despesas da empresa")
        with self.assertRaisesMessage(s.ErroFinanceiro, "não um grupo"):
            self.lancar(categoria=grupo)

    def test_criterio_3_sem_centro_vai_para_o_geral_ou_outro_escolhido(self):
        self.assertTrue(self.lancar().centro_custo.geral)
        obra = G.criar_centro(self.tenant, nome="Mudança do escritório")
        self.assertEqual(self.lancar(centro_custo=obra).centro_custo, obra)

    def test_criterio_9_categoria_sem_contas_e_apagada_direto(self):
        grupo = Categoria.objects.do_tenant(self.tenant).get(nome="Despesas da empresa")
        nova = G.criar_categoria(self.tenant, nome="Cursos", grupo=grupo)
        self.assertEqual(nova.tipo, Categoria.Tipo.DESPESA)
        G.apagar_categoria(nova)
        self.assertFalse(Categoria.objects.filter(pk=nova.pk).exists())

    def test_criterio_8_com_contas_move_e_apaga_ou_desativa(self):
        grupo = Categoria.objects.do_tenant(self.tenant).get(nome="Despesas da empresa")
        cursos = G.criar_categoria(self.tenant, nome="Cursos", grupo=grupo)
        conta = self.lancar(categoria=cursos)
        with self.assertRaises(G.EmUso) as erro:
            G.apagar_categoria(cursos)
        self.assertEqual(erro.exception.contas, 1)

        # Desativar: some das escolhas novas, continua na conta antiga.
        G.editar_categoria(cursos, ativa=False)
        with self.assertRaisesMessage(s.ErroFinanceiro, "desativada"):
            self.lancar(categoria=cursos)
        conta.refresh_from_db()
        self.assertEqual(conta.categoria, cursos)
        s.editar_conta(conta, self.user, descricao="Curso de licitação", categoria=cursos)  # a mesma: aceita

        # Mover e apagar: a conta vai para o destino e o histórico registra.
        G.editar_categoria(cursos, ativa=True)
        destino = Categoria.objects.do_tenant(self.tenant).get(nome="Contador")
        self.assertEqual(G.mover_e_apagar_categoria(cursos, destino, self.user), 1)
        conta.refresh_from_db()
        self.assertEqual(conta.categoria, destino)
        self.assertFalse(Categoria.objects.filter(pk=cursos.pk).exists())
        evento = conta.eventos.get(acao=Evento.Acao.CLASSIFICOU)
        self.assertEqual(evento.dados["categoria"], {"antes": "Cursos", "depois": "Contador"})

    def test_categoria_do_sistema_renomeia_mas_nao_apaga(self):
        produto = self.cat(P.PRODUTO)
        G.editar_categoria(produto, nome="Mercadoria")
        with self.assertRaisesMessage(s.ErroFinanceiro, "não apagada"):
            G.apagar_categoria(produto)
        with self.assertRaisesMessage(s.ErroFinanceiro, "não desative"):
            G.editar_categoria(produto, ativa=False)

    def test_reorganizar_so_no_grupo_do_mesmo_tipo(self):
        aluguel = Categoria.objects.do_tenant(self.tenant).get(nome="Aluguel")
        custos = Categoria.objects.do_tenant(self.tenant).get(nome="Custos da licitação")
        with self.assertRaisesMessage(s.ErroFinanceiro, "mesmo tipo"):
            G.editar_categoria(aluguel, grupo=custos, mover_grupo=True)
        novo = G.criar_categoria(self.tenant, nome="Despesas fixas", tipo=Categoria.Tipo.DESPESA)
        G.editar_categoria(aluguel, grupo=novo, mover_grupo=True)
        self.assertEqual(aluguel.grupo, novo)

    def test_conta_paga_pode_mudar_de_categoria_mas_nao_de_valor(self):
        conta = self.lancar()
        s.baixar(conta, self.user, conta_bancaria=self.banco, data=HOJE, valor=D("100"))
        contador = Categoria.objects.do_tenant(self.tenant).get(nome="Contador")
        s.editar_conta(conta, self.user, categoria=contador)
        conta.refresh_from_db()
        self.assertEqual(conta.categoria, contador)
        with self.assertRaisesMessage(s.ErroFinanceiro, "Conta com pagamento"):
            s.editar_conta(conta, self.user, valor=D("90"), categoria=contador)

    def test_criterio_10_centros_mesmas_regras(self):
        obra = G.criar_centro(self.tenant, nome="Mudança")
        G.apagar_centro(G.criar_centro(self.tenant, nome="Vazio"))  # sem contas: direto
        conta = self.lancar(centro_custo=obra)
        with self.assertRaises(G.EmUso):
            G.apagar_centro(obra)
        geral = G.centro_geral(self.tenant)
        self.assertEqual(G.mover_e_apagar_centro(obra, geral, self.user), 1)
        conta.refresh_from_db()
        self.assertEqual(conta.centro_custo, geral)
        with self.assertRaisesMessage(s.ErroFinanceiro, "não é apagado"):
            G.apagar_centro(geral)

    def test_serie_herda_categoria_e_centro(self):
        aluguel = Categoria.objects.do_tenant(self.tenant).get(nome="Aluguel")
        contas = s.lancar_conta(self.tenant, self.user, natureza="pagar", descricao="Aluguel", valor=D("2000"),
                                vencimento=HOJE, categoria=aluguel, repeticao=s.Repeticao(frequencia="mensal",
                                                                                          ocorrencias=3))
        self.assertEqual({c.categoria for c in contas}, {aluguel})
        self.assertEqual(contas[0].regra.categoria, aluguel)


class LicitacaoGestaoTests(LicitacaoBase):
    def setUp(self):
        super().setUp()
        self.fornecedor = Fornecedor.objects.create(nome="Fornecedor Exemplo", cnpj=FORNECEDOR)
        self.banco = s.criar_conta_bancaria(self.tenant, self.user, nome="Banco PJ", saldo_inicial=D("0"),
                                            data_saldo_inicial=dt.date(2026, 1, 1))

    def cotacao(self, quantidade="10", custo="100"):
        cotacao = Cotacao.objects.create(oportunidade=self.salva, transporte=D("8"), garantia=D("0"),
                                         lucro_minimo=D("12"), lucro_maximo=D("35"), impostos=D("10"))
        item = ItemCotacao.objects.create(cotacao=cotacao, descricao="Ração 15 kg", quantidade=D(quantidade))
        OfertaFornecedor.objects.create(item=item, nome="Fornecedor Exemplo", custo_produto=D(custo), escolhida=True)
        cotacao.recalcular()
        return cotacao, item

    def test_criterio_2_conta_da_licitacao_vem_com_o_centro_dela(self):
        centro = CentroCusto.objects.get(oportunidade=self.salva)  # criado com o empenho
        self.nota(nfe("101", valor="1000.00"), "fornecedor")
        entrega = L.EntregaFinanceira.objects.get()
        self.nota(cte("77", valor="100.00"), "frete", entrega)
        self.nota(nfe("500", emit=EMPRESA, dest=ORGAO, valor="1588.89"), "venda", entrega)
        papeis = {c.categoria.papel: c for c in Conta.objects.all()}
        self.assertEqual(set(papeis), {P.PRODUTO, P.FRETE, P.VENDA})
        self.assertEqual({c.centro_custo for c in papeis.values()}, {centro})
        self.assertEqual(papeis[P.PRODUTO].fornecedor, self.fornecedor)
        with self.assertRaisesMessage(s.ErroFinanceiro, "licitação existir"):
            G.apagar_centro(centro)

    def test_criterio_4_pagamento_menor_que_a_nota_avisa_retencao_e_fica_em_aberto(self):
        self.banco.recebe_dos_orgaos = True
        self.banco.save()
        entrega = self.entregue("4000.00")
        pagamento = self.documento("pagamento", "2026OB000001", "3880.00")  # valor diferente: fica "a ligar"
        self.assertIsNone(entrega.pagamento)
        with self.captureOnCommitCallbacks(execute=True):
            L.aplicar_documento(entrega, pagamento, self.user)
        conta = entrega.conta_receber
        baixa = conta.baixas.get()
        self.assertEqual((baixa.valor, baixa.valor_retido), (D("3880.00"), D("120.00")))
        self.assertEqual(s.em_aberto(conta), D("120.00"))  # decisão: a diferença fica em aberto
        aviso = Notificacao.objects.get(tipo="fin_retencao")
        self.assertIn("R$ 120,00", aviso.titulo)
        self.assertNotIn("fin_retencao", PRECISA_DE_VOCE)  # só sino

    def test_recebimento_cheio_nao_avisa(self):
        entrega = self.entregue("4000.00")
        with self.captureOnCommitCallbacks(execute=True):
            s.baixar(entrega.conta_receber, self.user, conta_bancaria=self.banco, data=HOJE, valor=D("4000.00"))
        self.assertFalse(Notificacao.objects.filter(tipo="fin_retencao").exists())
        with self.assertRaisesMessage(s.ErroFinanceiro, "só existe no recebimento"):
            conta = s.lancar_conta(self.tenant, self.user, natureza="pagar", descricao="X", valor=D("1"),
                                   vencimento=HOJE, categoria=G.categoria_do_papel(self.tenant, P.FRETE))[0]
            s.baixar(conta, self.user, conta_bancaria=self.banco, data=HOJE, valor=D("1"), valor_retido=D("1"))

    def test_criterio_5_fornecedor_em_aberto_por_vencimento_e_historico(self):
        self.nota(nfe("101", valor="1000.00", dups=[("2026-03-01", "400.00"), ("2026-03-20", "600.00")]),
                  "fornecedor")
        conta = Conta.objects.get(descricao__contains="(1/2)")
        s.baixar(conta, self.user, conta_bancaria=self.banco, data=HOJE, valor=D("400.00"))
        avulsa = s.lancar_conta(self.tenant, self.user, natureza="pagar", descricao="Amostras", valor=D("50"),
                                vencimento=None, fornecedor=self.fornecedor,
                                categoria=G.categoria_do_papel(self.tenant, P.OUTRAS_DESPESAS))[0]
        s.baixar(avulsa, self.user, conta_bancaria=self.banco, data=HOJE, valor=D("20"))
        r = G.resumo_fornecedor(self.fornecedor, self.tenant, referencia=HOJE)
        faixas = {f["chave"]: f for f in r["faixas"]}
        self.assertEqual(r["em_aberto"], D("630.00"))
        self.assertEqual(faixas["ate_30"]["total"], D("600.00"))
        self.assertEqual(faixas["sem_data"]["total"], D("30.00"))
        self.assertEqual(faixas["vencido"]["total"], D("0.00"))
        licitacao = r["historico"][0]
        self.assertEqual(licitacao["licitacao"], self.salva.pk)
        self.assertEqual((licitacao["comprado"], licitacao["pago"]), (D("1000.00"), D("400.00")))
        self.assertEqual((r["historico"][1]["rotulo"], r["historico"][1]["pago"]), ("Sem licitação", D("20")))
        self.assertEqual(avulsa.fornecedor, self.fornecedor)

    def montar_licitacao(self, itens=True):
        cotacao, item = self.cotacao()
        self.nota(nfe("101", valor="1000.00"), "fornecedor")
        entrega = L.EntregaFinanceira.objects.get()
        self.nota(cte("77", valor="100.00"), "frete", entrega)
        self.nota(nfe("500", emit=EMPRESA, dest=ORGAO, valor="1588.89"), "venda", entrega)
        L.marcar_entregue(entrega, self.user, entregue_em=HOJE,
                          itens=[{"item": item.pk, "quantidade": "10"}] if itens else None)
        entrega.refresh_from_db()
        s.baixar(entrega.conta_receber, self.user, conta_bancaria=self.banco, data=HOJE, valor=D("1588.89"))
        return cotacao, item, entrega

    def linhas(self):
        return {linha["parte"]: linha for linha in lucro(self.salva)["linhas"]}

    def test_criterio_6_lucro_previsto_bate_com_o_cotador_e_real_lado_a_lado(self):
        self.montar_licitacao()
        linhas = self.linhas()
        # O exemplo que ancora o Cotador: R$ 100 + 8% + 10% + 35% = R$ 158,89 (× 10).
        self.assertEqual(linhas["venda"]["previsto"], D("1588.89"))
        self.assertEqual(linhas["produto"]["previsto"], D("1000.00"))
        self.assertEqual(linhas["frete"]["previsto"], D("80.00"))
        self.assertEqual(linhas["tributos"]["previsto"], D("158.89"))
        self.assertEqual(linhas["lucro"]["previsto"], D("350.00"))
        self.assertEqual(linhas["lucro"]["previsto"], Cotacao.objects.get().lucro_total)
        # Real: o que o órgão pagou e as contas do centro de custo.
        self.assertEqual(linhas["venda"]["real"], D("1588.89"))
        self.assertEqual(linhas["frete"]["real"], D("100.00"))
        self.assertEqual(linhas["frete"]["diferenca"], D("20.00"))
        self.assertEqual(linhas["frete"]["percentual"], D("25.0"))
        self.assertEqual(linhas["tributos"]["real"], D("158.89"))
        self.assertEqual(linhas["lucro"]["real"], D("330.00"))
        self.assertEqual(linhas["lucro"]["percentual"], D("-5.7"))

    def test_criterio_7_parcial_enquanto_ha_conta_em_aberto(self):
        self.montar_licitacao()
        self.assertTrue(lucro(self.salva)["parcial"])
        for conta in Conta.objects.filter(natureza="pagar"):
            s.baixar(conta, self.user, conta_bancaria=self.banco, data=HOJE, valor=conta.valor)
        self.assertFalse(lucro(self.salva)["parcial"])

    def test_tributos_item_a_item_com_aliquotas_diferentes(self):
        cotacao, item = self.cotacao()
        isento = ItemCotacao.objects.create(cotacao=cotacao, descricao="Item isento", quantidade=D("10"),
                                            impostos=D("0"))
        OfertaFornecedor.objects.create(item=isento, nome="F", custo_produto=D("100"), escolhida=True)
        cotacao.recalcular()
        self.nota(nfe("101", valor="1000.00"), "fornecedor")
        entrega = L.EntregaFinanceira.objects.get()
        self.nota(nfe("500", emit=EMPRESA, dest=ORGAO, valor="1430.00"), "venda", entrega)
        # Só o item isento foi entregue: tributo real zero, não o % médio.
        L.marcar_entregue(entrega, self.user, entregue_em=HOJE, itens=[{"item": isento.pk, "quantidade": "10"}])
        s.baixar(entrega.conta_receber, self.user, conta_bancaria=self.banco, data=HOJE, valor=D("1430.00"))
        self.assertEqual(self.linhas()["tributos"]["real"], D("0.00"))

    def test_entrega_antiga_sem_itens_usa_o_percentual_medio(self):
        self.montar_licitacao(itens=False)
        self.assertEqual(self.linhas()["tributos"]["real"], D("158.89"))

    def test_itens_da_entrega_so_da_cotacao_desta_licitacao(self):
        _, item = self.cotacao()
        entrega = L.nova_entrega(self.conta, self.user)
        with self.assertRaisesMessage(s.ErroFinanceiro, "não é da cotação"):
            L.marcar_entregue(entrega, self.user, entregue_em=HOJE, itens=[{"item": 999999, "quantidade": "1"}])
        with self.assertRaisesMessage(s.ErroFinanceiro, "maior que zero"):
            L.marcar_entregue(entrega, self.user, entregue_em=HOJE, itens=[{"item": item.pk, "quantidade": "0"}])

    def test_sem_cotacao_previsto_zero(self):
        r = lucro(self.salva)
        self.assertFalse(r["tem_cotacao"])
        self.assertEqual({linha["previsto"] for linha in r["linhas"]}, {D("0.00")})


class GestaoApiTests(APITestCase):
    URL = "/api/financeiro/"

    def setUp(self):
        self.user = User.objects.create_user(email="operador@empresa.com", password="x")
        self.client.force_authenticate(self.user)
        self.tenant = tenant_atual()

    def test_arvore_criar_e_apagar_categoria(self):
        r = self.client.get(self.URL + "categorias/")
        self.assertEqual(r.status_code, 200)
        despesas = next(g for g in r.data if g["nome"] == "Despesas da empresa")
        r = self.client.post(self.URL + "categorias/", {"nome": "Cursos", "grupo": despesas["id"]}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        cursos = Categoria.objects.get(nome="Cursos")
        r = self.client.post(self.URL + "contas/", {"natureza": "pagar", "descricao": "Curso", "valor": "300.00",
                                                     "categoria": cursos.pk}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data[0]["categoria"], {"id": cursos.pk, "nome": "Cursos"})
        self.assertEqual(r.data[0]["centro_custo"]["nome"], "Geral")
        r = self.client.delete(f"{self.URL}categorias/{cursos.pk}/")
        self.assertEqual((r.status_code, r.data["contas"]), (409, 1))
        contador = Categoria.objects.get(nome="Contador")
        r = self.client.post(f"{self.URL}categorias/{cursos.pk}/mover/", {"destino": contador.pk}, format="json")
        self.assertEqual((r.status_code, r.data["movidas"]), (200, 1))

    def test_conta_sem_categoria_400(self):
        r = self.client.post(self.URL + "contas/", {"natureza": "pagar", "descricao": "X", "valor": "1.00"},
                             format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("categoria", r.data["detail"])

    def test_centros_fornecedor_e_lucro(self):
        r = self.client.post(self.URL + "centros-custo/", {"nome": "Mudança"}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual([c["nome"] for c in r.data], ["Geral", "Mudança"])
        geral = r.data[0]["id"]
        self.assertEqual(self.client.delete(f"{self.URL}centros-custo/{geral}/").status_code, 400)
        fornecedor = Fornecedor.objects.create(nome="Fornecedor Exemplo", cnpj=FORNECEDOR)
        r = self.client.get(f"{self.URL}fornecedores/{fornecedor.pk}/")
        self.assertEqual((r.status_code, r.data["em_aberto"]), (200, D("0.00")))
        self.assertEqual(self.client.get(f"{self.URL}licitacoes/999999/lucro/").status_code, 404)

    def test_baixa_com_valor_retido(self):
        categoria = G.categoria_do_papel(self.tenant, P.OUTRAS_RECEITAS)
        banco = s.criar_conta_bancaria(self.tenant, self.user, nome="Banco", saldo_inicial=D("0"),
                                       data_saldo_inicial=dt.date(2026, 1, 1))
        conta = s.lancar_conta(self.tenant, self.user, natureza="receber", descricao="Venda", valor=D("100"),
                               vencimento=HOJE, categoria=categoria)[0]
        r = self.client.post(f"{self.URL}contas/{conta.pk}/baixas/", {"conta_bancaria": banco.pk, "data": "2026-03-02",
                                                                       "valor": "95.00", "valor_retido": "5.00"},
                             format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["baixas"][0]["valor_retido"], "5.00")
        self.assertEqual(r.data["em_aberto"], "5.00")
