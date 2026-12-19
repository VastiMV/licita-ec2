from django.urls import path

from . import views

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
]
