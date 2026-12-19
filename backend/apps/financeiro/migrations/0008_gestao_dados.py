"""GEN-112: lista inicial do plano de contas, o centro "Geral" e a
classificação das contas que já existiam.

- Nota do fornecedor → "Produto"; CT-e → "Frete"; nota de venda → "Venda a
  órgão público". O resto: "Outras despesas" ou "Outras receitas".
- Conta de uma licitação → o centro de custo dela (criado aqui); o resto →
  "Geral".
"""

from django.db import migrations

from apps.licitacoes.torre import rotulo_da_compra

# Cópia fixa da lista inicial de 19/12/2026 (a migração não muda se a lista
# de `gestao.py` mudar depois).
PLANO_INICIAL = [
    ("Receitas", "receita", [("Venda a órgão público", "venda"), ("Outras receitas", "outras_receitas")]),
    ("Custos da licitação", "custo", [
        ("Produto", "produto"), ("Frete", "frete"), ("Garantia contratual", "garantia"),
        ("Outros custos da licitação", "outros_custos"),
    ]),
    ("Despesas da empresa", "despesa", [
        ("Aluguel", ""), ("Internet e telefone", ""), ("Contador", ""), ("Salários e encargos", ""),
        ("Impostos (DAS)", ""), ("Tarifas bancárias", ""), ("Outras despesas", "outras_despesas"),
    ]),
]


def classificar(apps, schema_editor):
    Tenant = apps.get_model("tenants", "Tenant")
    Categoria = apps.get_model("financeiro", "Categoria")
    CentroCusto = apps.get_model("financeiro", "CentroCusto")
    Conta = apps.get_model("financeiro", "Conta")
    RegraRepeticao = apps.get_model("financeiro", "RegraRepeticao")
    ContaEmpenho = apps.get_model("financeiro", "ContaEmpenho")
    EntregaFinanceira = apps.get_model("financeiro", "EntregaFinanceira")

    for tenant in Tenant.objects.all():
        papeis = {}
        if not Categoria.objects.filter(tenant=tenant).exists():
            for ordem_grupo, (nome_grupo, tipo, filhas) in enumerate(PLANO_INICIAL):
                grupo = Categoria.objects.create(tenant=tenant, nome=nome_grupo, tipo=tipo, ordem=ordem_grupo)
                for ordem, (nome, papel) in enumerate(filhas):
                    c = Categoria.objects.create(tenant=tenant, nome=nome, tipo=tipo, papel=papel,
                                                 grupo=grupo, ordem=ordem)
                    if papel:
                        papeis[papel] = c
        else:
            papeis = {c.papel: c for c in Categoria.objects.filter(tenant=tenant).exclude(papel="")}
        geral, _ = CentroCusto.objects.get_or_create(tenant=tenant, geral=True, defaults={"nome": "Geral"})

        centros = {}

        def centro(salva):
            if salva.pk not in centros:
                centros[salva.pk], _ = CentroCusto.objects.get_or_create(
                    oportunidade=salva, defaults={"tenant": tenant, "nome": rotulo_da_compra(salva)[:255]}
                )
            return centros[salva.pk]

        for ce in ContaEmpenho.objects.filter(tenant=tenant).select_related("oportunidade"):
            centro(ce.oportunidade)

        vendas = {
            e.conta_receber_id: e.conta_empenho.oportunidade
            for e in EntregaFinanceira.objects.filter(tenant=tenant)
            .exclude(conta_receber=None)
            .select_related("conta_empenho__oportunidade")
        }
        for conta in Conta.objects.filter(tenant=tenant).select_related("nota__entrega__conta_empenho__oportunidade"):
            salva = None
            if conta.pk in vendas:
                conta.categoria = papeis["venda"]
                salva = vendas[conta.pk]
            elif conta.nota_id:
                conta.categoria = papeis["frete" if conta.nota.tipo == "frete" else "produto"]
                salva = conta.nota.entrega.conta_empenho.oportunidade
            else:
                conta.categoria = papeis["outras_receitas" if conta.natureza == "receber" else "outras_despesas"]
            conta.centro_custo = centro(salva) if salva else geral
            conta.save(update_fields=["categoria", "centro_custo"])

        for regra in RegraRepeticao.objects.filter(tenant=tenant):
            regra.categoria = papeis["outras_receitas" if regra.natureza == "receber" else "outras_despesas"]
            regra.centro_custo = geral
            regra.save(update_fields=["categoria", "centro_custo"])


class Migration(migrations.Migration):
    dependencies = [
        ("financeiro", "0007_gestao_categorias_centros"),
        ("tenants", "0001_initial"),
    ]

    operations = [migrations.RunPython(classificar, migrations.RunPython.noop)]
