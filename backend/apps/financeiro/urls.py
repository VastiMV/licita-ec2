from django.urls import path

from . import views, views_licitacao as vl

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
]
