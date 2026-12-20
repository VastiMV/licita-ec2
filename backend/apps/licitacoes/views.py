"""Endpoints do app de licitações.

**Busca** (`OportunidadesView`, `CompraDetalheView`): consulta ao vivo, não
persiste (ver docs/DOMINIO.md). Parâmetros batem 1:1 com
`OportunidadeBuscaParams` no frontend
(`frontend/src/app/contracts/licitacoes/oportunidade.contracts.ts`).

**Oportunidades salvas** (`OportunidadesSalvasView` e as demais no fim do
arquivo): a lista que a equipe monta a partir da busca — persiste, com
histórico. Ver `models.py` para as duas decisões que moldam essas views (a
lista é compartilhada por todos os usuários; remover é lógico, para o log
sobreviver).
"""

from __future__ import annotations

import datetime as dt

from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.capag.lookup import nota_para
from apps.catalogo.search import buscar_pdms
from apps.integracoes.clients.compras_gov import ComprasGovClientError
from apps.integracoes.clients.pncp import PncpClient, PncpClientError
from apps.integracoes.plataformas import identificar_plataforma, plataforma_padrao

from .encerradas import MOTIVOS, MOTIVOS_DESCARTE, descartadas, encerradas, montar_processo
from .models import (
    DocumentoFinanceiro,
    Entrega,
    Fonte,
    OportunidadeSalva,
    normalizar_busca,
    registrar_prazos_vencidos,
)
from .salvas import garantir_salva
from .serializers import (
    CompraDetalheSerializer,
    DescartadaSerializer,
    DocumentoFinanceiroSerializer,
    EmCotacaoSerializer,
    EncerradaSerializer,
    EntregaSerializer,
    EventoOportunidadeSalvaSerializer,
    OportunidadeSalvaSerializer,
    OportunidadeSerializer,
    SugestaoRadarSerializer,
)
from .services import (
    BuscaSemCorrespondenciaNoCatalogo,
    buscar_oportunidades,
    detalhar_compra_cacheada,
)
from .relatorio import relatorio_da_compra
from .mercado import relatorio_de_mercado
from .relatorio_mensal import relatorio_mensal
from .torre import ids_na_etapa, montar_torre

# Mesma janela padrão do protótipo (`app/routers/licitacoes.py`) para o modo
# interativo — diferente do lookback de 2 dias usado pelo scanner de
# `Filtro`/`Alerta` (que roda com muito mais frequência).
JANELA_PADRAO_DIAS = 30


class OportunidadesView(APIView):
    def get(self, request: Request) -> Response:
        params = request.query_params

        hoje = dt.date.today()
        data_final = params.get("data_final") or hoje.isoformat()
        data_inicial = (
            params.get("data_inicial") or (hoje - dt.timedelta(days=JANELA_PADRAO_DIAS)).isoformat()
        )
        palavra_chave = (params.get("palavra_chave") or "").strip()
        uf = params.get("uf") or None
        codigo_unidade = params.get("codigo_unidade") or None
        modalidade = params.get("modalidade") or ""

        # Resolvido ANTES de chamar a orquestração — camadas 1+2 da busca
        # textual (ver apps/catalogo/search.py e docs/DOMINIO.md). Só entra
        # em jogo se o PNCP (camada preferida, dentro de services.py) falhar
        # ou não achar nada.
        codigos_pdm = [p.codigo_pdm for p in buscar_pdms(palavra_chave)] if palavra_chave else None

        try:
            # O client de navegação/fallback vem do registro de plataformas
            # (`apps/integracoes/plataformas.py`) — é lá que uma plataforma
            # nova entra, não aqui.
            with plataforma_padrao().criar_client() as client:
                resultados = buscar_oportunidades(
                    client,
                    data_inicial=data_inicial,
                    data_final=data_final,
                    codigo_modalidade=modalidade,
                    palavra_chave=palavra_chave,
                    codigos_pdm=codigos_pdm,
                    uf=uf,
                    codigo_unidade=codigo_unidade,
                )
        except BuscaSemCorrespondenciaNoCatalogo:
            # Não é erro — nem PNCP nem catálogo acharam nada para o termo.
            # Frontend trata lista vazia como "sem resultados", não como falha.
            resultados = []
        except ComprasGovClientError as exc:
            return Response({"detail": str(exc)}, status=502)

        _resolver_capag(resultados)
        serializer = OportunidadeSerializer(resultados, many=True)
        return Response(serializer.data)


def _resolver_capag(resultados: list[dict]) -> None:
    """Preenche `capag` nas oportunidades cujos insumos (esfera + IBGE) a
    busca já trouxe — o caminho da busca textual os pega do mesmo detalhe
    que filtra a plataforma, de graça. Importa porque o `/api/consulta/` do
    PNCP tem rate limit por IP (ver docs/DOMINIO.md, 28/08/2026): a chamada
    de detalhe do card, disparada logo após a busca, leva 429 — se o selo
    dependesse só dela, sumiria. Nos caminhos sem insumos (navegação/PDM),
    `capag` fica nulo e o detalhe do card continua sendo quem resolve.

    Resolve aqui, e não em services, porque a nota vem do banco
    (`apps.capag`) e a orquestração de busca é deliberadamente sem banco.
    """

    memo: dict[tuple, dict | None] = {}
    for op in resultados:
        chave = (op.get("capag_esfera_id"), op.get("capag_codigo_ibge"), op.get("contratacao_uf"))
        if chave not in memo:
            memo[chave] = nota_para(esfera_id=chave[0], codigo_ibge=chave[1], uf=chave[2])
        op["capag"] = memo[chave]


class CompraDetalheView(APIView):
    """`GET /api/licitacoes/compras/<cnpj>/<ano>/<sequencial>/detalhe/` —
    documentos do edital (com link de download direto), selo CAPAG e a
    plataforma de origem de uma compra específica.

    Uma chamada por card, disparada pelo frontend quando o resultado da busca
    chega — nunca N chamadas dentro da própria busca (não queremos voltar à
    lentidão já corrigida, ver docs/DOMINIO.md).
    """

    def get(self, request: Request, cnpj: str, ano: int, sequencial: int) -> Response:
        capag = None
        documentos: list[dict] = []
        plataforma = None

        with PncpClient() as client:
            try:
                # Cacheado: a busca que gerou este card provavelmente acabou
                # de detalhar esta mesma compra — e o /api/consulta/ tem rate
                # limit por IP que a rajada dela consome (ver services).
                detalhe = detalhar_compra_cacheada(
                    client, cnpj=cnpj, ano=ano, sequencial=sequencial
                )
            except PncpClientError:
                detalhe = None
            if detalhe:
                capag = nota_para(
                    esfera_id=detalhe.get("esfera_id"),
                    codigo_ibge=detalhe.get("codigo_ibge"),
                    uf=detalhe.get("uf"),
                )
                # O link de origem é a resposta definitiva de "em qual
                # plataforma essa compra acontece" — corrige o palpite da
                # busca (ver `services._montar_oportunidade`). Plataforma não
                # registrada ainda assim tem link e nome (os que o PNCP deu);
                # só fica sem `id` (logo, sem ícone próprio no frontend).
                link_plataforma = detalhe.get("link_plataforma")
                if link_plataforma:
                    conhecida = identificar_plataforma(link_plataforma)
                    plataforma = {
                        "id": conhecida.id if conhecida else None,
                        "nome": conhecida.nome if conhecida else detalhe.get("plataforma_nome"),
                        "link": link_plataforma,
                    }

            try:
                documentos = client.listar_arquivos(cnpj=cnpj, ano=ano, sequencial=sequencial)
            except PncpClientError:
                documentos = []

        serializer = CompraDetalheSerializer(
            {"documentos": documentos, "capag": capag, "plataforma": plataforma}
        )
        return Response(serializer.data)


class OportunidadesSalvasPaginacao(PageNumberPagination):
    """Paginação só desta lista (o resto da API não é paginado). Página
    pequena porque a tabela do frontend é o consumidor — quem quiser mais
    pede `page_size`."""

    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 100


# Colunas ordenáveis da tabela do frontend -> campo real. Whitelist, não
# `OrderingFilter` aberto: o nome da coluna é contrato de tela, e ordenar por
# um campo interno (`texto_busca`, `itens`) não faz sentido nenhum. O objeto
# do edital não está aqui porque saiu da tabela — continua sendo o texto que
# a busca varre (`texto_busca`), só não é coluna.
ORDENACOES = {
    "uasg": "uasg",
    "modalidade": "modalidade",
    "cidade": "municipio",
    "data_publicacao": "data_publicacao",
    "prazo": "data_encerramento_proposta",
    "valor": "valor_total_estimado",
    "criada_em": "criada_em",
}
ORDENACAO_PADRAO = "-criada_em"


def _ordenacao(pedida: str | None) -> str:
    """Traduz `ordering=-prazo` (nome de coluna) para o campo do model.
    Coluna desconhecida cai no padrão em vez de estourar 400 — ordenação é
    preferência de exibição, não parâmetro crítico."""

    pedida = (pedida or "").strip()
    descendente = pedida.startswith("-")
    campo = ORDENACOES.get(pedida.lstrip("-"))
    if not campo:
        return ORDENACAO_PADRAO
    return f"-{campo}" if descendente else campo


class OportunidadesSalvasView(APIView):
    """`GET/POST /api/licitacoes/salvas/`.

    A lista é da equipe inteira, não do usuário logado (decisão de produto —
    ver docstring de `models.py`): não há filtro por dono nem no GET nem no
    DELETE.
    """

    def get(self, request: Request) -> Response:
        # O log ganha a linha "prazo encerrado" no momento em que alguém
        # abre a lista — ver `registrar_prazos_vencidos` para o porquê de
        # não haver task periódica.
        registrar_prazos_vencidos()

        # Só a etapa Oportunidade, pela regra da Torre (GEN-87, 14/11/2026):
        # prazo aberto, mais as suspensas e sem data que voltaram a Preparar.
        salvas = (
            OportunidadeSalva.objects.ativas()
            .filter(pk__in=ids_na_etapa("oportunidade"))
            .buscar(request.query_params.get("busca", ""))
            .order_by(_ordenacao(request.query_params.get("ordering")))
        )

        paginacao = OportunidadesSalvasPaginacao()
        pagina = paginacao.paginate_queryset(salvas, request, view=self)
        return paginacao.get_paginated_response(
            OportunidadeSalvaSerializer(pagina, many=True).data
        )

    def post(self, request: Request) -> Response:
        # Idempotente (salvar de novo devolve o registro existente, sem
        # evento novo) — a regra mora em `salvas.garantir_salva`, porque o
        # Cotador também salva a oportunidade por esse mesmo caminho.
        salva, criada = garantir_salva(request.data, request=request)
        return Response(
            OportunidadeSalvaSerializer(salva).data, status=201 if criada else 200
        )


class OportunidadeSalvaView(APIView):
    """`DELETE /api/licitacoes/salvas/<id>/` — tira da lista. Remoção lógica:
    o histórico continua existindo (ver `models.OportunidadeSalva.remover`)."""

    def delete(self, request: Request, pk: int) -> Response:
        salva = get_object_or_404(OportunidadeSalva.objects.ativas(), pk=pk)
        salva.remover(por=request.user)
        return Response(status=204)


class OportunidadesSalvasChavesView(APIView):
    """`GET /api/licitacoes/salvas/chaves/` — só as chaves (`cnpj-ano-seq`)
    das que estão na lista.

    Existe para a tela de busca saber quais cards já estão salvos sem baixar
    a lista inteira (e sem lidar com a paginação dela) — salvar não é mais um
    toggle: o que já está salvo só sai pelo módulo de salvas.
    """

    def get(self, request: Request) -> Response:
        chaves = [
            f"{cnpj}-{ano}-{seq}"
            for cnpj, ano, seq in OportunidadeSalva.objects.ativas().values_list(
                "cnpj_orgao", "ano_compra", "sequencial_compra"
            )
        ]
        return Response({"chaves": chaves})


class OportunidadeSalvaEventosView(APIView):
    """`GET /api/licitacoes/salvas/<id>/eventos/` — o histórico de uma
    oportunidade salva: o registro principal (o que foi salvo, por quem,
    quando) e a lista do que aconteceu depois, em ordem.

    O módulo de tela que lê isso ainda não existe (ver docs/DOMINIO.md,
    "Histórico da oportunidade salva"); o endpoint existe porque o log já é
    escrito — inclusive para oportunidades removidas, que continuam
    consultáveis por aqui.
    """

    def get(self, request: Request, pk: int) -> Response:
        salva = get_object_or_404(OportunidadeSalva, pk=pk)
        eventos = salva.eventos.all()
        return Response(
            {
                "id": salva.id,
                "chave": salva.chave,
                "resumo": salva.resumo,
                "salva_por": salva.salva_por_nome or None,
                "criada_em": salva.criada_em,
                "removida_em": salva.removida_em,
                "eventos": EventoOportunidadeSalvaSerializer(eventos, many=True).data,
            }
        )


# O Cotador ordena pelas mesmas colunas da Salvas, mais as da cotação.
ORDENACOES_COTADOR = {
    **ORDENACOES,
    "atualizada_em": "cotacao__atualizada_em",
    "valor_cotado": "cotacao__valor_cotado",
}


class EmCotacaoView(APIView):
    """`GET /api/licitacoes/cotacoes/` — a lista do Cotador: as salvas que a
    Torre põe em Preparar › Cotação (GEN-87, 14/11/2026). Inclui a compra
    com preço só no Compras.gov e sem cotação no Licita (`cotacao_id` nulo):
    "Abrir cotação" cria a cotação."""

    def get(self, request: Request) -> Response:
        registrar_prazos_vencidos()
        params = request.query_params

        pedida = (params.get("ordering") or "").strip()
        campo = ORDENACOES_COTADOR.get(pedida.lstrip("-"))
        ordem = (f"-{campo}" if pedida.startswith("-") else campo) if campo else "data_encerramento_proposta"

        lista = (
            OportunidadeSalva.objects.ativas()
            .filter(pk__in=ids_na_etapa("cotacao"))
            .buscar(params.get("busca", ""))
            .select_related("cotacao")
            .prefetch_related("cotacao__itens__ofertas")
            .order_by(ordem, "id")
        )

        paginacao = OportunidadesSalvasPaginacao()
        pagina = paginacao.paginate_queryset(lista, request, view=self)
        return paginacao.get_paginated_response(EmCotacaoSerializer(pagina, many=True).data)


class TorreView(APIView):
    """`GET /api/licitacoes/torre/` — a Torre de Controle: os 4 estágios com
    as etapas e os cartões, a etapa calculada por item (ver `torre.py`)."""

    def get(self, request: Request) -> Response:
        return Response(montar_torre())


ORDENACOES_ENCERRADAS = {
    "uasg": "uasg",
    "cidade": "municipio",
    "encerrada_em": "encerrada_em",
    "motivo": "motivo",
    "valor": "valor_total_estimado",
}


def _data(valor: str | None) -> dt.date | None:
    try:
        return dt.date.fromisoformat(valor) if valor else None
    except ValueError:
        return None


class EncerradasView(APIView):
    """`GET /api/licitacoes/encerradas/` — as licitações que saíram do ciclo
    (ver `encerradas.py`), com os filtros da tela: período de encerramento
    (`data_inicial`/`data_final`), `motivo`, `uasg` (parte do código basta),
    `uf` e `busca` textual — os mesmos de Descartadas (GEN-55).

    GEN-48 (14/11/2026): o menu mostrava 10 e a tela 1 — a tela abre em
    "últimos 90 dias" e as 9 sem data nunca passavam no filtro. Agora a linha
    sem data sempre aparece, e `total_geral` (o número do menu) deixa a tela
    avisar "Mostrando X de N — ver todas"."""

    def get(self, request: Request) -> Response:
        registrar_prazos_vencidos()
        params = request.query_params

        todas = encerradas().select_related("cotacao")
        lista = todas.buscar(params.get("busca", ""))
        # Sem data sempre aparece: o filtro de período não pode esconder o
        # que não tem data (GEN-48, 14/11/2026).
        if inicio := _data(params.get("data_inicial")):
            lista = lista.filter(Q(encerrada_em__gte=inicio) | Q(encerrada_em__isnull=True))
        if fim := _data(params.get("data_final")):
            lista = lista.filter(Q(encerrada_em__lte=fim) | Q(encerrada_em__isnull=True))
        if (motivo := params.get("motivo")) in MOTIVOS:
            lista = lista.filter(motivo=motivo)
        if uasg := (params.get("uasg") or "").strip():
            lista = lista.filter(uasg__icontains=uasg)
        if uf := (params.get("uf") or "").strip().upper():
            lista = lista.filter(uf=uf)

        pedida = (params.get("ordering") or "").strip()
        campo = ORDENACOES_ENCERRADAS.get(pedida.lstrip("-"))
        ordem = (f"-{campo}" if pedida.startswith("-") else campo) if campo else "-encerrada_em"
        lista = lista.order_by(ordem, "-id")

        paginacao = OportunidadesSalvasPaginacao()
        pagina = paginacao.paginate_queryset(lista, request, view=self)
        resposta = paginacao.get_paginated_response(EncerradaSerializer(pagina, many=True).data)
        resposta.data["total_geral"] = todas.count()  # o número do menu
        return resposta


ORDENACOES_DESCARTADAS = {
    "uasg": "uasg",
    "cidade": "municipio",
    "descartada_em": "descartada_em",
    "motivo": "motivo",
    "valor": "valor_total_estimado",
}


class DescartadasView(APIView):
    """`GET /api/licitacoes/descartadas/` — tiradas da lista antes do prazo
    e vencidas sem cotação (ver `encerradas.descartadas`), com os filtros da
    tela: período do descarte (`data_inicial`/`data_final`), `motivo`,
    `uasg` (parte do código basta), `uf` e `busca` textual. Sem data e
    `total_geral`: como em Encerradas (GEN-48)."""

    def get(self, request: Request) -> Response:
        registrar_prazos_vencidos()
        params = request.query_params

        todas = descartadas().select_related("cotacao")
        lista = todas.buscar(params.get("busca", ""))
        # Sem data sempre aparece: o filtro de período não pode esconder o
        # que não tem data (GEN-48, 14/11/2026).
        if inicio := _data(params.get("data_inicial")):
            lista = lista.filter(Q(descartada_em__gte=inicio) | Q(descartada_em__isnull=True))
        if fim := _data(params.get("data_final")):
            lista = lista.filter(Q(descartada_em__lte=fim) | Q(descartada_em__isnull=True))
        if (motivo := params.get("motivo")) in MOTIVOS_DESCARTE:
            lista = lista.filter(motivo=motivo)
        if uasg := (params.get("uasg") or "").strip():
            lista = lista.filter(uasg__icontains=uasg)
        if uf := (params.get("uf") or "").strip().upper():
            lista = lista.filter(uf=uf)

        pedida = (params.get("ordering") or "").strip()
        campo = ORDENACOES_DESCARTADAS.get(pedida.lstrip("-"))
        ordem = (f"-{campo}" if pedida.startswith("-") else campo) if campo else "-descartada_em"
        lista = lista.order_by(ordem, "-id")

        paginacao = OportunidadesSalvasPaginacao()
        pagina = paginacao.paginate_queryset(lista, request, view=self)
        resposta = paginacao.get_paginated_response(DescartadaSerializer(pagina, many=True).data)
        resposta.data["total_geral"] = todas.count()  # o número do menu
        return resposta


class ProcessoView(APIView):
    """`GET /api/licitacoes/salvas/<id>/processo/` — a história da salva no
    formato do modal do processo (ver `encerradas.montar_processo`). Vale
    também para removidas: rastreabilidade é o motivo de a remoção ser
    lógica."""

    def get(self, request: Request, pk: int) -> Response:
        return Response(montar_processo(get_object_or_404(OportunidadeSalva, pk=pk)))


class RelatorioMensalView(APIView):
    """`GET /api/licitacoes/relatorios/mensal/?meses=12` — o relatório do mês
    (ver `relatorio_mensal.py`)."""

    def get(self, request: Request) -> Response:
        try:
            meses = max(1, min(int(request.query_params.get("meses", 12)), 36))
        except ValueError:
            meses = 12
        return Response(relatorio_mensal(meses))


class RelatorioMercadoView(APIView):
    """`GET /api/licitacoes/relatorios/mercado/` — o mercado de cada item em
    que ele participou (ver `mercado.py`)."""

    def get(self, request: Request) -> Response:
        return Response(relatorio_de_mercado())


class RelatorioView(APIView):
    """`GET /api/licitacoes/salvas/<id>/relatorio/` — o relatório da licitação,
    item a item: vencedor, marca, modelo, valor e a diferença para o valor da
    empresa (ver `relatorio.py`)."""

    def get(self, request: Request, pk: int) -> Response:
        return Response(relatorio_da_compra(get_object_or_404(OportunidadeSalva, pk=pk)))


class _LancamentosDaSalvaView(APIView):
    """Base de `GET/POST /api/licitacoes/salvas/<id>/<lançamentos>/`."""

    serializer_class: type
    relacao: str

    def get(self, request: Request, pk: int) -> Response:
        salva = get_object_or_404(OportunidadeSalva, pk=pk)
        registros = getattr(salva, self.relacao).select_related("item").order_by(*self.ordem)
        return Response(self.serializer_class(registros, many=True).data)

    def post(self, request: Request, pk: int) -> Response:
        salva = get_object_or_404(OportunidadeSalva, pk=pk)
        serializer = self.serializer_class(data=request.data, context={"oportunidade": salva})
        serializer.is_valid(raise_exception=True)
        registro = serializer.save()
        return Response(self.serializer_class(registro).data, status=status.HTTP_201_CREATED)


class DocumentosFinanceirosView(_LancamentosDaSalvaView):
    """`GET/POST /api/licitacoes/salvas/<id>/documentos-financeiros/` — contrato,
    ata, empenho, ordem de fornecimento, liquidação e pagamento da licitação.
    O que vem do PNCP e do Portal da Transparência aparece aqui também; o
    que se lança por aqui é sempre "manual"."""

    serializer_class = DocumentoFinanceiroSerializer
    relacao = "documentos_financeiros"
    ordem = ("data", "id")


class EntregasView(_LancamentosDaSalvaView):
    """`GET/POST /api/licitacoes/salvas/<id>/entregas/` — as entregas feitas ao
    órgão. Só manual: nenhum sistema público informa a entrega."""

    serializer_class = EntregaSerializer
    relacao = "entregas"
    ordem = ("data", "id")


class DocumentoFinanceiroView(APIView):
    """`DELETE /api/licitacoes/documentos-financeiros/<id>/` — apaga um
    lançamento manual. O que veio de um sistema não se apaga daqui: a
    próxima sincronia o traria de volta."""

    def delete(self, request: Request, pk: int) -> Response:
        documento = get_object_or_404(DocumentoFinanceiro, pk=pk)
        if documento.fonte != Fonte.MANUAL:
            return Response(
                {"detail": f"Só lançamento manual pode ser apagado (este veio de: {documento.get_fonte_display()})."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        conta = getattr(documento, "conta_financeira", None)
        if conta is not None:
            # GEN-110: o empenho virou conta a receber. Com entrega lançada
            # não sai (nada se apaga no financeiro); sem entrega, sai junto.
            if conta.entregas.exists():
                return Response(
                    {"detail": "Este empenho tem entregas no financeiro e não pode ser apagado."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            conta.delete()
        documento.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class EntregaView(APIView):
    """`DELETE /api/licitacoes/entregas/<id>/`."""

    def delete(self, request: Request, pk: int) -> Response:
        get_object_or_404(Entrega, pk=pk).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class DocumentosSemLicitacaoView(APIView):
    """`GET /api/licitacoes/documentos-financeiros/sem-licitacao/` — o que a
    sincronia trouxe e não conseguiu ligar a uma licitação sozinha."""

    def get(self, request: Request) -> Response:
        soltos = list(DocumentoFinanceiro.objects.filter(oportunidade__isnull=True).order_by("-data", "-id"))
        lista = DocumentoFinanceiroSerializer(soltos, many=True).data
        # GEN-98 (20/12/2026): o que ajuda a achar a licitação à mão — o
        # processo, a observação e a UG que empenhou (compara com a UASG).
        for doc, dados in zip(soltos, lista):
            dados["processo"] = doc.dados.get("numero_processo") or ""
            dados["observacao"] = doc.dados.get("observacao") or ""
            dados["codigo_ug"] = str(doc.dados.get("codigo_ug") or "")
        return Response(lista)


class LicitacoesParaLigarView(APIView):
    """`GET /api/licitacoes/documentos-financeiros/licitacoes/` — as
    licitações a que um documento solto pode ser ligado (GEN-98): as ativas
    em que a empresa participou de algum item. As ganhas vêm primeiro."""

    def get(self, request: Request) -> Response:
        from .torre import rotulo_da_compra

        salvas = (
            OportunidadeSalva.objects.ativas()
            .filter(itens_participados__isnull=False)
            .distinct()
            .prefetch_related("itens_participados")
        )
        lista = []
        for salva in salvas:
            itens = sorted(salva.itens_participados.all(), key=lambda i: _ordem_do_item(i.numero_item))
            lista.append(
                {
                    "id": salva.pk,
                    "rotulo": rotulo_da_compra(salva),
                    "orgao": salva.orgao_nome,
                    "uasg": salva.uasg,
                    "ganhou": any(i.vencedor_e_a_empresa for i in itens),
                    "itens": [{"numero": i.numero_item, "ganhou": bool(i.vencedor_e_a_empresa)} for i in itens],
                }
            )
        lista.sort(key=lambda x: (not x["ganhou"], x["rotulo"]))
        return Response(lista)


def _ordem_do_item(numero: str) -> tuple:
    """"2" antes de "10"; número que não é número vai para o fim."""

    return (0, int(numero), "") if numero.isdigit() else (1, 0, numero)


class LigarDocumentoView(APIView):
    """`POST /api/licitacoes/documentos-financeiros/<id>/ligar/` —
    `{"oportunidade_id": 12, "item_numero": "49"}`. A sincronia nunca desfaz
    uma ligação feita aqui."""

    def post(self, request: Request, pk: int) -> Response:
        documento = get_object_or_404(DocumentoFinanceiro, pk=pk)
        salva = OportunidadeSalva.objects.ativas().filter(pk=request.data.get("oportunidade_id")).first()
        if salva is None:
            return Response({"oportunidade_id": "Licitação não encontrada."}, status=status.HTTP_400_BAD_REQUEST)
        item = None
        if numero := str(request.data.get("item_numero") or "").strip():
            item = salva.itens_participados.filter(numero_item=numero).first()
            if item is None:
                return Response(
                    {"item_numero": f"O item {numero} não é desta licitação."}, status=status.HTTP_400_BAD_REQUEST
                )
        documento.oportunidade = salva
        documento.item = item
        documento.dados = {**documento.dados, "ligado_por": "manual"}
        documento.save(update_fields=["oportunidade", "item", "dados"])
        return Response(DocumentoFinanceiroSerializer(documento).data)



class DescartarView(APIView):
    """A lixeira da Torre (`lixeira.py`).

    `GET  /api/licitacoes/salvas/<id>/descartar/` — a pergunta: etapa, itens
    com preço lançado (se a Sentinela já leu) e o texto pronto.
    `POST /api/licitacoes/salvas/<id>/descartar/` — descarta: vai para
    Descartadas com o motivo completo e a Sentinela tira o favorito.
    """

    def get(self, request: Request, pk: int) -> Response:
        from .lixeira import resumo

        salva = get_object_or_404(OportunidadeSalva.objects.ativas(), pk=pk)
        return Response(resumo(salva))

    def post(self, request: Request, pk: int) -> Response:
        from .lixeira import descartar

        salva = get_object_or_404(OportunidadeSalva.objects.ativas(), pk=pk)
        evento = descartar(salva, por=request.user)
        return Response({"descricao": evento.descricao})


ORDENACOES_RADAR = {
    "uasg": "uasg",
    "cidade": "municipio",
    "data_publicacao": "data_publicacao",
    "prazo": "data_encerramento_proposta",
    "valor": "valor_total_estimado",
    "encontrada_em": "encontrada_em",
}


class RadarView(APIView):
    """`GET /api/licitacoes/radar/` — as compras que o Radar achou (GEN-68):
    `uf`, `busca` e `ordering`. Sem ordem pedida: as puxadas por item ganho
    primeiro, depois as mais novas."""

    def get(self, request: Request) -> Response:
        from .radar import visiveis

        params = request.query_params
        lista = visiveis()
        if termo := (params.get("busca") or "").strip():
            lista = lista.filter(texto_busca__contains=normalizar_busca(termo))
        if uf := (params.get("uf") or "").strip().upper():
            lista = lista.filter(uf=uf)
        pedida = (params.get("ordering") or "").strip()
        campo = ORDENACOES_RADAR.get(pedida.lstrip("-"))
        if campo:
            lista = lista.order_by(f"-{campo}" if pedida.startswith("-") else campo, "-id")
        else:
            lista = lista.order_by("-por_ganho", "-encontrada_em", "-id")

        paginacao = OportunidadesSalvasPaginacao()
        pagina = paginacao.paginate_queryset(lista, request, view=self)
        return paginacao.get_paginated_response(SugestaoRadarSerializer(pagina, many=True).data)


class RadarTotalView(APIView):
    """`GET /api/licitacoes/radar/total/` — o número do botão Radar no topo."""

    def get(self, request: Request) -> Response:
        from .radar import visiveis

        return Response({"total": visiveis().count()})


class RadarRemoverView(APIView):
    """`POST /api/licitacoes/radar/<id>/remover/` — "Remover do Radar"
    (GEN-93, 17/11/2026): sai da lista e não volta. Fica guardada como
    exemplo do que ele não quer (para a IA do Radar)."""

    def post(self, request: Request, pk: int) -> Response:
        from django.utils import timezone

        from .models import SugestaoRadar

        sugestao = get_object_or_404(SugestaoRadar, pk=pk, removida_em__isnull=True)
        sugestao.removida_em = timezone.now()
        sugestao.removida_por = request.user
        sugestao.save(update_fields=["removida_em", "removida_por"])
        return Response(status=204)
