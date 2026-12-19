from django.urls import path

from . import views, views_gestao as vg, views_licitacao as vl, views_relatorios as vr

urlpatterns = [
    path("contas-bancarias/", views.ContasBancariasView.as_view()),
    path("contas-bancarias/<int:pk>/", views.ContaBancariaView.as_view()),
    path("transferencias/", views.TransferenciasView.as_view()),
    path("transferencias/<int:pk>/desfazer/", views.DesfazerTransferenciaView.as_view()),
    path("contas/", views.ContasView.as_view()),
    path("contas/<int:pk>/", views.ContaView.as_view()),
    path("contas/<int:pk>/baixas/", views.BaixasView.as_view()),
    path("contas/<int:pk>/cancelar/", views.CancelarView.as_view()),
    path("contas/<int:pk>/historico/", views.HistoricoView.as_view()),
    path("contas/<int:pk>/anexos/", views.AnexosView.as_view()),
    path("baixas/<int:pk>/desfazer/", views.DesfazerBaixaView.as_view()),
    path("anexos/<int:pk>/", views.AnexoView.as_view()),
    path("anexos/<int:pk>/download/", views.AnexoDownloadView.as_view()),
    path("calendario/", views.CalendarioView.as_view()),
    # Segurança (GEN-111): ler o boleto e conferir antes de pagar.
    path("boletos/ler/", views.LerBoletoView.as_view()),
    path("contas/<int:pk>/conferencias/", views.ConferenciasView.as_view()),
    # Financeiro — licitação (GEN-110)
    path("licitacoes/<int:pk>/", vl.LicitacaoView.as_view()),
    path("empenhos/<int:pk>/entregas/", vl.EntregasView.as_view()),
    path("empenhos/<int:pk>/notas/", vl.NotasView.as_view()),
    path("entregas/<int:pk>/entregue/", vl.EntregueView.as_view()),
    path("entregas/<int:pk>/previsao/", vl.PrevisaoView.as_view()),
    path("entregas/<int:pk>/confirmar-banco/", vl.ConfirmarBancoView.as_view()),
    path("a-ligar/", vl.ALigarView.as_view()),
    path("a-ligar/<int:pk>/", vl.LigarView.as_view()),
    # Gestão (GEN-112)
    path("categorias/", vg.CategoriasView.as_view()),
    path("categorias/<int:pk>/", vg.CategoriaView.as_view()),
    path("categorias/<int:pk>/mover/", vg.MoverCategoriaView.as_view()),
    path("centros-custo/", vg.CentrosView.as_view()),
    path("centros-custo/<int:pk>/", vg.CentroView.as_view()),
    path("centros-custo/<int:pk>/mover/", vg.MoverCentroView.as_view()),
    path("fornecedores/<int:pk>/", vg.FornecedorFinanceiroView.as_view()),
    path("licitacoes/<int:pk>/lucro/", vg.LucroView.as_view()),
    # Relatórios (GEN-113)
    path("conciliacao/importar/", vr.ImportarOfxView.as_view()),
    path("conciliacao/<int:pk>/", vr.ConciliacaoView.as_view()),
    path("conciliacao/movimentos/<int:pk>/casar/", vr.CasarView.as_view()),
    path("conciliacao/movimentos/<int:pk>/baixar/", vr.BaixarView.as_view()),
    path("conciliacao/movimentos/<int:pk>/criar-conta/", vr.CriarContaView.as_view()),
    path("conciliacao/movimentos/<int:pk>/desfazer/", vr.DesfazerConciliacaoView.as_view()),
    path("resultado/", vr.ResultadoView.as_view()),
    path("exportar/", vr.ExportarView.as_view()),
]
