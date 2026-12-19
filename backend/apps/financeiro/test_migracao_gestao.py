"""GEN-112: a migração de dados classifica as contas que já existiam
(nenhuma conta fica sem categoria nem centro de custo)."""

from __future__ import annotations

import datetime as dt

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase

ANTES = [("financeiro", "0006_agenda_avisos")]
DEPOIS = [("financeiro", "0009_gestao_obrigatorias")]


class MigracaoGestaoTests(TransactionTestCase):
    def migrar(self, alvo):
        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate(alvo)
        return executor.loader.project_state(alvo).apps

    def tearDown(self):
        self.migrar(executor_final())

    def test_contas_antigas_ganham_categoria_e_centro(self):
        apps = self.migrar(ANTES)
        Tenant = apps.get_model("tenants", "Tenant")
        Conta = apps.get_model("financeiro", "Conta")
        Regra = apps.get_model("financeiro", "RegraRepeticao")
        tenant = Tenant.objects.first() or Tenant.objects.create(nome="Exemplo")
        Conta.objects.create(tenant=tenant, natureza="pagar", descricao="Energia", valor="300")
        Conta.objects.create(tenant=tenant, natureza="receber", descricao="Aluguel da sala", valor="500")
        Regra.objects.create(tenant=tenant, frequencia="mensal", data_inicio=dt.date(2026, 1, 1), natureza="pagar",
                             descricao="Internet", valor="100")

        apps = self.migrar(DEPOIS)
        Conta = apps.get_model("financeiro", "Conta")
        papeis = dict(Conta.objects.values_list("descricao", "categoria__papel"))
        self.assertEqual(papeis, {"Energia": "outras_despesas", "Aluguel da sala": "outras_receitas"})
        self.assertEqual(set(Conta.objects.values_list("centro_custo__geral", flat=True)), {True})
        Regra = apps.get_model("financeiro", "RegraRepeticao")
        self.assertEqual(Regra.objects.get().categoria.papel, "outras_despesas")


def executor_final():
    executor = MigrationExecutor(connection)
    return executor.loader.graph.leaf_nodes()
