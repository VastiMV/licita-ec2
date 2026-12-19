# Critério 12 da spec financeiro-licitacao (GEN-110): as licitações que já
# têm empenho ganham a conta a receber, e as entregas lançadas antes viram
# entregas do financeiro.
#
# - Empenho com licitação e valor → ContaEmpenho.
# - Entrega antiga → EntregaFinanceira "entregue" do primeiro empenho da
#   licitação (nota entregue ao órgão = data da entrega).
# - Uma entrega só, num empenho só: a parcela leva o valor do empenho e o
#   pagamento/liquidação do Portal de mesmo valor é ligado. Com mais de uma,
#   a equipe lança a nota de venda de cada uma (o valor não é conhecido).
# - A previsão é calculada pela tarefa diária (licitacao.manter).
from django.db import migrations

SLUG = "inside-solutions"


def migrar(apps, schema_editor):
    Tenant = apps.get_model("tenants", "Tenant")
    Documento = apps.get_model("licitacoes", "DocumentoFinanceiro")
    Entrega = apps.get_model("licitacoes", "Entrega")
    ContaEmpenho = apps.get_model("financeiro", "ContaEmpenho")
    EntregaFinanceira = apps.get_model("financeiro", "EntregaFinanceira")
    Conta = apps.get_model("financeiro", "Conta")
    Evento = apps.get_model("financeiro", "Evento")

    tenant = Tenant.objects.filter(slug=SLUG).first()
    if tenant is None:
        return

    empenhos = Documento.objects.filter(tipo="empenho", oportunidade__isnull=False, valor__gt=0)
    for doc in empenhos.order_by("data", "pk"):
        if not ContaEmpenho.objects.filter(documento=doc).exists():
            ContaEmpenho.objects.create(tenant=tenant, documento=doc, oportunidade_id=doc.oportunidade_id, valor=doc.valor)

    oportunidades = ContaEmpenho.objects.values_list("oportunidade_id", flat=True).distinct()
    for oportunidade_id in oportunidades:
        contas = list(ContaEmpenho.objects.filter(oportunidade_id=oportunidade_id).order_by("documento__data", "pk"))
        antigas = list(Entrega.objects.filter(oportunidade_id=oportunidade_id, financeira__isnull=True).order_by("data", "pk"))
        if not antigas:
            continue
        conta = contas[0]
        com_valor = len(contas) == 1 and len(antigas) == 1
        for antiga in antigas:
            entrega = EntregaFinanceira.objects.create(
                tenant=tenant, conta_empenho=conta, situacao="entregue", entregue_em=antiga.data,
                nota_entregue_em=antiga.data, previsto_para=antiga.data, entrega=antiga,
                observacao="Migrada da lista de entregas (GEN-110).",
            )
            if not com_valor:
                continue
            numero = conta.documento.numero
            parcela = Conta.objects.create(
                tenant=tenant, natureza="receber", valor=conta.valor,
                descricao=f"Empenho {numero} · entrega de {antiga.data:%d/%m/%Y}"[:255],
                observacao="Criada na migração do financeiro (GEN-110).",
            )
            Evento.objects.create(tenant=tenant, conta=parcela, acao="lancou", usuario_nome="sistema",
                                  dados={"migracao": "GEN-110", "empenho": numero})
            entrega.conta_receber = parcela
            for tipo, campo in (("liquidacao", "liquidacao"), ("pagamento", "pagamento")):
                pares = list(Documento.objects.filter(oportunidade_id=oportunidade_id, tipo=tipo, valor=conta.valor))
                if len(pares) == 1:
                    setattr(entrega, campo, pares[0])
            entrega.save()


class Migration(migrations.Migration):

    dependencies = [
        ("financeiro", "0003_empenho_entregas_notas"),
        ("tenants", "0001_initial"),
    ]

    operations = [migrations.RunPython(migrar, migrations.RunPython.noop)]
