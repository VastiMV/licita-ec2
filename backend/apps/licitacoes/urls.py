from django.urls import path

from .views import (
    RadarRemoverView,
    RadarTotalView,
    RadarView,
    DescartarView,
    CompraDetalheView,
    DocumentoFinanceiroView,
    DocumentosFinanceirosView,
    DocumentosSemLicitacaoView,
    EmCotacaoView,
    DescartadasView,
    EncerradasView,
    EntregasView,
    EntregaView,
    LicitacoesParaLigarView,
    LigarDocumentoView,
    OportunidadeSalvaEventosView,
    OportunidadeSalvaView,
    OportunidadesSalvasChavesView,
    OportunidadesSalvasView,
    OportunidadesView,
    ProcessoView,
    RelatorioMensalView,
    RelatorioMercadoView,
    RelatorioView,
    TorreView,
)

urlpatterns = [
    path("oportunidades/", OportunidadesView.as_view(), name="licitacoes-oportunidades"),
    path("torre/", TorreView.as_view(), name="licitacoes-torre"),
    path("radar/", RadarView.as_view(), name="licitacoes-radar"),
    path("radar/total/", RadarTotalView.as_view(), name="licitacoes-radar-total"),
    path("radar/<int:pk>/remover/", RadarRemoverView.as_view(), name="licitacoes-radar-remover"),
    path("cotacoes/", EmCotacaoView.as_view(), name="licitacoes-cotacoes"),
    path("encerradas/", EncerradasView.as_view(), name="licitacoes-encerradas"),
    path("relatorios/mensal/", RelatorioMensalView.as_view(), name="licitacoes-relatorio-mensal"),
    path("relatorios/mercado/", RelatorioMercadoView.as_view(), name="licitacoes-relatorio-mercado"),
    path("descartadas/", DescartadasView.as_view(), name="licitacoes-descartadas"),
    path(
        "compras/<str:cnpj>/<int:ano>/<int:sequencial>/detalhe/",
        CompraDetalheView.as_view(),
        name="licitacoes-compra-detalhe",
    ),
    # Salvas — as rotas de nome fixo vêm antes da de <int:pk> por clareza
    # (não conflitam: "chaves" não casa com <int:pk>).
    path("salvas/", OportunidadesSalvasView.as_view(), name="licitacoes-salvas"),
    path("salvas/chaves/", OportunidadesSalvasChavesView.as_view(), name="licitacoes-salvas-chaves"),
    path("salvas/<int:pk>/", OportunidadeSalvaView.as_view(), name="licitacoes-salva"),
    path(
        "salvas/<int:pk>/eventos/",
        OportunidadeSalvaEventosView.as_view(),
        name="licitacoes-salva-eventos",
    ),
    path("salvas/<int:pk>/processo/", ProcessoView.as_view(), name="licitacoes-salva-processo"),
    path("salvas/<int:pk>/descartar/", DescartarView.as_view(), name="licitacoes-salva-descartar"),
    path("salvas/<int:pk>/relatorio/", RelatorioView.as_view(), name="licitacoes-salva-relatorio"),
    # Torre de Controle — lançamento manual do que nenhum sistema informa.
    path(
        "salvas/<int:pk>/documentos-financeiros/",
        DocumentosFinanceirosView.as_view(),
        name="licitacoes-salva-documentos-financeiros",
    ),
    path("salvas/<int:pk>/entregas/", EntregasView.as_view(), name="licitacoes-salva-entregas"),
    # Rota de nome fixo antes da de <int:pk>, como em "salvas/".
    path(
        "documentos-financeiros/sem-licitacao/",
        DocumentosSemLicitacaoView.as_view(),
        name="licitacoes-documentos-sem-licitacao",
    ),
    path(
        "documentos-financeiros/licitacoes/",
        LicitacoesParaLigarView.as_view(),
        name="licitacoes-documentos-licitacoes-para-ligar",
    ),
    path(
        "documentos-financeiros/<int:pk>/ligar/",
        LigarDocumentoView.as_view(),
        name="licitacoes-documento-financeiro-ligar",
    ),
    path(
        "documentos-financeiros/<int:pk>/",
        DocumentoFinanceiroView.as_view(),
        name="licitacoes-documento-financeiro",
    ),
    path("entregas/<int:pk>/", EntregaView.as_view(), name="licitacoes-entrega"),
]
