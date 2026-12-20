/** Os documentos financeiros de uma licitação (GEN-98, 20/12/2026): contrato,
 * ata, empenho, ordem de fornecimento, liquidação e pagamento. Moram no
 * banco (`licitacoes.DocumentoFinanceiro`), não são arquivos. Ver
 * `docs/TORRE.md`, seção "Documentos financeiros". */

export type TipoDocumentoFinanceiro =
  'contrato' | 'ata' | 'empenho' | 'ordem_fornecimento' | 'liquidacao' | 'pagamento';

export type FonteDocumentoFinanceiro = 'manual' | 'pncp' | 'transparencia' | 'sentinela';

export const TIPOS_DOCUMENTO: readonly {
  readonly value: TipoDocumentoFinanceiro;
  readonly label: string;
}[] = [
  { value: 'empenho', label: 'Empenho' },
  { value: 'contrato', label: 'Contrato' },
  { value: 'ata', label: 'Ata de registro de preços' },
  { value: 'ordem_fornecimento', label: 'Ordem de fornecimento' },
  { value: 'liquidacao', label: 'Liquidação' },
  { value: 'pagamento', label: 'Pagamento' },
];

export interface DocumentoFinanceiro {
  readonly id: number;
  readonly tipo: TipoDocumentoFinanceiro;
  readonly tipo_rotulo: string;
  readonly numero: string;
  readonly data: string | null;
  readonly valor: string | null;
  readonly vigente_ate: string | null;
  readonly item_numero: string | null;
  readonly fonte: FonteDocumentoFinanceiro;
  readonly fonte_rotulo: string;
  /** Quem empenhou ou pagou, como o Portal diz (GEN-97). Manual: `null`. */
  readonly orgao_pagador: string | null;
  readonly criado_em: string;
}

/** Um documento que a sincronia não conseguiu ligar sozinha. */
export interface DocumentoSemLicitacao extends DocumentoFinanceiro {
  readonly processo: string;
  readonly observacao: string;
  /** A UG que empenhou: igual à UASG da licitação é a pista mais forte. */
  readonly codigo_ug: string;
}

/** Uma licitação a que o documento solto pode ser ligado. */
export interface LicitacaoParaLigar {
  readonly id: number;
  readonly rotulo: string;
  readonly orgao: string;
  readonly uasg: string;
  readonly ganhou: boolean;
  readonly itens: readonly { readonly numero: string; readonly ganhou: boolean }[];
}

export interface DocumentoFinanceiroRequest {
  readonly tipo: TipoDocumentoFinanceiro;
  readonly numero: string;
  readonly data: string | null;
  readonly valor: string | null;
  readonly vigente_ate: string | null;
  /** Vazio = vale para a compra inteira. */
  readonly item_numero: string;
}

export interface LigarDocumentoRequest {
  readonly oportunidade_id: number;
  readonly item_numero: string | null;
}
