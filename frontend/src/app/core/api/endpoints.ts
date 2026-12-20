/**
 * Caminhos da API, centralizados. Nenhum serviço de domínio escreve uma
 * string de rota solta — todos importam daqui, então mudar uma rota no
 * backend é uma mudança num só lugar no frontend.
 */
export const ENDPOINTS = {
  auth: {
    login: 'auth/login/',
    refresh: 'auth/refresh/',
    logout: 'auth/logout/',
    /** O passe do site da documentação (cookie só para /documentacao). */
    documentacao: 'auth/documentacao/',
  },
  /** O vigia da Sentinela (extensão do Chrome), para o botão do topo. */
  /** O sino: últimas notificações e "marcar como lidas". */
  notificacoes: {
    lista: 'notificacoes/',
    lidas: 'notificacoes/lidas/',
    testeTelegram: 'notificacoes/teste-telegram/',
  },
  sentinela: {
    estado: 'sentinela/estado/',
  },
  licitacoes: {
    oportunidades: 'licitacoes/oportunidades/',
    compraDetalhe: (cnpj: string, ano: string | number, sequencial: string | number) =>
      `licitacoes/compras/${cnpj}/${ano}/${sequencial}/detalhe/`,
    /** A Torre de Controle: 4 estágios, a etapa calculada por item. */
    torre: 'licitacoes/torre/',
    /** O Radar (GEN-68): compras parecidas, achadas às 8h e às 18h. */
    radar: 'licitacoes/radar/',
    radarTotal: 'licitacoes/radar/total/',
    radarRemover: (id: number) => `licitacoes/radar/${id}/remover/`,
    salvas: 'licitacoes/salvas/',
    salvasChaves: 'licitacoes/salvas/chaves/',
    /** A lista do Cotador: as salvas na etapa Cotação. */
    cotacoes: 'licitacoes/cotacoes/',
    /** Quem saiu do ciclo — encerramento calculado no backend. */
    encerradas: 'licitacoes/encerradas/',
    /** Tiradas da lista antes do prazo — tela própria, fora de Encerradas. */
    descartadas: 'licitacoes/descartadas/',
    salva: (id: number) => `licitacoes/salvas/${id}/`,
    /** A lixeira da Torre: GET a pergunta, POST descarta. */
    salvaDescartar: (id: number) => `licitacoes/salvas/${id}/descartar/`,
    /** Histórico cru de uma salva (o log). */
    salvaEventos: (id: number) => `licitacoes/salvas/${id}/eventos/`,
    /** A história no formato do modal do processo: etapa de cada evento,
     * valores e o desfecho. */
    processo: (id: number) => `licitacoes/salvas/${id}/processo/`,
    /** O relatório da licitação: vencedor, marca e diferença, item a item. */
    relatorio: (id: number) => `licitacoes/salvas/${id}/relatorio/`,
    /** O relatório do mês (participou, ganhou, perdeu, faturamento, lucro). */
    relatorioMensal: 'licitacoes/relatorios/mensal/',
    /** O mercado de cada item em que ele participou. */
    relatorioMercado: 'licitacoes/relatorios/mercado/',
    /** Documentos financeiros (GEN-98): os da licitação, os sem licitação
     * e a ligação à mão. */
    documentosFinanceiros: (id: number) => `licitacoes/salvas/${id}/documentos-financeiros/`,
    documentoFinanceiro: (id: number) => `licitacoes/documentos-financeiros/${id}/`,
    documentosSemLicitacao: 'licitacoes/documentos-financeiros/sem-licitacao/',
    documentosLicitacoes: 'licitacoes/documentos-financeiros/licitacoes/',
    ligarDocumento: (id: number) => `licitacoes/documentos-financeiros/${id}/ligar/`,
  },
  /** Fabricante › Marca › Modelo e a tabela de preços (`apps/produtos`). */
  produtos: {
    fabricantes: 'produtos/fabricantes/',
    fabricantesOpcoes: 'produtos/fabricantes/opcoes/',
    fabricante: (id: number) => `produtos/fabricantes/${id}/`,
    marcas: 'produtos/marcas/',
    marcasOpcoes: 'produtos/marcas/opcoes/',
    marca: (id: number) => `produtos/marcas/${id}/`,
    modelos: 'produtos/modelos/',
    modelosOpcoes: 'produtos/modelos/opcoes/',
    modelo: (id: number) => `produtos/modelos/${id}/`,
    precoSugerido: 'produtos/precos/sugerido/',
  },
  /** Onde os arquivos ficam (`apps/armazenamento`) — driver escolhido e
   * configurado pelo cliente, só por administrador. */
  armazenamento: {
    drivers: 'armazenamento/drivers/',
    config: 'armazenamento/config/',
    testar: 'armazenamento/testar/',
  },
  /** Quem acessa o produto (`apps/accounts`) — só o super usuário, menos
   * `perfil`. */
  usuarios: {
    lista: 'usuarios/',
    /** O próprio perfil — qualquer usuário logado. */
    perfil: 'usuarios/eu/',
    /** A própria foto: PUT `{foto: "data:image/jpeg;base64,…"}`, DELETE tira. */
    foto: 'usuarios/eu/foto/',
    detalhe: (id: number) => `usuarios/${id}/`,
  },
  /** O dossiê de habilitação da empresa (`apps/documentos`) — certidões,
   * contrato social, balanço. Não confundir com os documentos da
   * **licitação**, que são arquivo de uma fase do processo. */
  documentos: {
    lista: 'documentos/',
    tipos: 'documentos/tipos/',
    detalhe: (id: number) => `documentos/${id}/`,
    restaurar: (id: number) => `documentos/${id}/restaurar/`,
    versoes: (id: number) => `documentos/${id}/versoes/`,
    eventos: (id: number) => `documentos/${id}/eventos/`,
    download: (versaoId: number) => `documentos/versoes/${versaoId}/download/`,
  },
  /** Os CNPJs com que a equipe disputa (`apps/empresas`) — não confundir
   * com `fornecedores`, que é de quem a equipe compra. */
  empresas: {
    lista: 'empresas/',
    detalhe: (id: number) => `empresas/${id}/`,
    /** Cadastro enxuto — o seletor de "com qual CNPJ eu disputo". */
    opcoes: 'empresas/opcoes/',
  },
  /** O financeiro-base (GEN-109): contas a pagar e a receber, bancos,
   * transferências e o calendário (`apps/financeiro`). */
  financeiro: {
    contasBancarias: 'financeiro/contas-bancarias/',
    contaBancaria: (id: number) => `financeiro/contas-bancarias/${id}/`,
    transferencias: 'financeiro/transferencias/',
    desfazerTransferencia: (id: number) => `financeiro/transferencias/${id}/desfazer/`,
    contas: 'financeiro/contas/',
    conta: (id: number) => `financeiro/contas/${id}/`,
    baixas: (id: number) => `financeiro/contas/${id}/baixas/`,
    cancelar: (id: number) => `financeiro/contas/${id}/cancelar/`,
    historico: (id: number) => `financeiro/contas/${id}/historico/`,
    anexos: (id: number) => `financeiro/contas/${id}/anexos/`,
    anexo: (id: number) => `financeiro/anexos/${id}/`,
    anexoDownload: (id: number) => `financeiro/anexos/${id}/download/`,
    desfazerBaixa: (id: number) => `financeiro/baixas/${id}/desfazer/`,
    calendario: 'financeiro/calendario/',
    // Segurança (GEN-111): ler o boleto e conferir antes de pagar.
    lerBoleto: 'financeiro/boletos/ler/',
    conferencias: (id: number) => `financeiro/contas/${id}/conferencias/`,
    // O financeiro da licitação (GEN-110).
    licitacao: (id: number) => `financeiro/licitacoes/${id}/`,
    entregas: (empenho: number) => `financeiro/empenhos/${empenho}/entregas/`,
    notas: (empenho: number) => `financeiro/empenhos/${empenho}/notas/`,
    entregue: (id: number) => `financeiro/entregas/${id}/entregue/`,
    previsao: (id: number) => `financeiro/entregas/${id}/previsao/`,
    confirmarBanco: (id: number) => `financeiro/entregas/${id}/confirmar-banco/`,
    aLigar: 'financeiro/a-ligar/',
    ligar: (documento: number) => `financeiro/a-ligar/${documento}/`,
    // A gestão (GEN-112).
    categorias: 'financeiro/categorias/',
    categoria: (id: number) => `financeiro/categorias/${id}/`,
    moverCategoria: (id: number) => `financeiro/categorias/${id}/mover/`,
    centros: 'financeiro/centros-custo/',
    centro: (id: number) => `financeiro/centros-custo/${id}/`,
    moverCentro: (id: number) => `financeiro/centros-custo/${id}/mover/`,
    fornecedor: (id: number) => `financeiro/fornecedores/${id}/`,
    lucro: (licitacao: number) => `financeiro/licitacoes/${licitacao}/lucro/`,
    // Os relatórios (GEN-113).
    importarOfx: 'financeiro/conciliacao/importar/',
    conciliacao: (contaBancaria: number) => `financeiro/conciliacao/${contaBancaria}/`,
    casar: (movimento: number) => `financeiro/conciliacao/movimentos/${movimento}/casar/`,
    baixarMovimento: (movimento: number) =>
      `financeiro/conciliacao/movimentos/${movimento}/baixar/`,
    criarDoMovimento: (movimento: number) =>
      `financeiro/conciliacao/movimentos/${movimento}/criar-conta/`,
    desfazerConciliacao: (movimento: number) =>
      `financeiro/conciliacao/movimentos/${movimento}/desfazer/`,
    resultado: 'financeiro/resultado/',
    exportar: 'financeiro/exportar/',
  },
  fornecedores: {
    lista: 'fornecedores/',
    detalhe: (id: number) => `fornecedores/${id}/`,
    /** Cadastro inteiro, enxuto — o seletor de fornecedor do Cotador. */
    opcoes: 'fornecedores/opcoes/',
  },
  /** O Cotador (`apps/cotador`). */
  /** Propostas (`apps/propostas`): a lista, gerar, o Word e os arquivos. */
  propostas: {
    lista: 'propostas/',
    detalhe: (id: number) => `propostas/${id}/`,
    documento: (id: number) => `propostas/${id}/documento/`,
    pasta: (id: number) => `propostas/${id}/pasta/`,
    arquivos: (id: number) => `propostas/${id}/arquivos/`,
    arquivo: (id: number) => `propostas/arquivos/${id}/`,
    arquivoDownload: (id: number) => `propostas/arquivos/${id}/download/`,
    modelo: 'propostas/modelo/',
    modeloDownload: 'propostas/modelo/download/',
  },
  cotador: {
    cotacoes: 'cotador/cotacoes/',
    cotacao: (id: number) => `cotador/cotacoes/${id}/`,
    planilha: (id: number) => `cotador/cotacoes/${id}/planilha/`,
    /** A cotação de uma oportunidade salva — 404 quando ainda não foi
     * cotada, que é o sinal de abrir o modal em branco. */
    cotacaoDaOportunidade: (oportunidadeId: number) =>
      `cotador/oportunidades/${oportunidadeId}/cotacao/`,
  },
} as const;
