/** Contratos do financeiro da licitação (GEN-110) — espelham
 * `apps/financeiro/views_licitacao.py`. Dinheiro como texto ("1234.56"). */

import { Situacao } from './financeiro.contracts';
import { ItemEntregue } from './gestao.contracts';

export type Esfera = '' | 'federal' | 'estadual' | 'municipal';
export type Caminho = 'normal' | 'triangulacao';
export type TipoNota = 'fornecedor' | 'remessa' | 'venda' | 'frete';

export const ESFERAS: readonly { readonly value: Esfera; readonly label: string }[] = [
  { value: '', label: 'A confirmar' },
  { value: 'federal', label: 'Federal' },
  { value: 'estadual', label: 'Estadual' },
  { value: 'municipal', label: 'Municipal' },
];

export const TIPOS_NOTA: readonly { readonly value: TipoNota; readonly label: string }[] = [
  { value: 'fornecedor', label: 'Do fornecedor' },
  { value: 'remessa', label: 'Remessa (triangulação)' },
  { value: 'venda', label: 'De venda (para o órgão)' },
  { value: 'frete', label: 'Frete (CT-e)' },
];

export interface DocPortal {
  readonly id: number;
  readonly tipo: string;
  readonly numero: string;
  readonly data: string | null;
  readonly valor: string | null;
}

export interface ContaDaLicitacao {
  readonly id: number;
  readonly descricao: string;
  readonly valor: string;
  readonly em_aberto: string;
  readonly vencimento: string | null;
  readonly situacao: Situacao;
  readonly situacao_rotulo: string;
}

export interface NotaFiscal {
  readonly id: number;
  readonly tipo: TipoNota;
  readonly tipo_rotulo: string;
  readonly modelo: 'nfe' | 'cte' | 'digitada';
  readonly numero: string;
  readonly serie: string;
  readonly emitente_nome: string;
  readonly valor: string;
  readonly emissao: string;
  readonly tem_arquivo: boolean;
  readonly contas: readonly ContaDaLicitacao[];
}

export interface Descasamento {
  readonly conta: number;
  readonly descricao: string;
  readonly vencimento: string;
  readonly valor: string;
  readonly previsao: string;
  readonly dias: number;
}

export interface EntregaFinanceira {
  readonly id: number;
  readonly situacao: 'prevista' | 'entregue';
  readonly situacao_rotulo: string;
  readonly caminho: Caminho;
  readonly caminho_rotulo: string;
  readonly previsto_para: string | null;
  readonly entregue_em: string | null;
  readonly nota_entregue_em: string | null;
  /** Quantidade entregue de cada item do Cotador (GEN-112). */
  readonly itens: readonly ItemEntregue[] | null;
  readonly observacao: string;
  readonly valor: string;
  readonly previsao: string | null;
  readonly previsao_origem: '' | 'estimada' | 'real' | 'liquidacao' | 'manual';
  readonly previsao_origem_rotulo: string;
  readonly conta_receber: ContaDaLicitacao | null;
  readonly liquidacao: DocPortal | null;
  readonly pagamento: DocPortal | null;
  /** O órgão pagou, mas não há conta bancária marcada "recebe dos órgãos". */
  readonly falta_banco: boolean;
  readonly notas: readonly NotaFiscal[];
  readonly notas_faltando: readonly { readonly tipo: TipoNota; readonly rotulo: string }[];
  readonly descasamentos: readonly Descasamento[];
}

export interface EmpenhoFinanceiro {
  readonly id: number;
  readonly documento: DocPortal;
  readonly valor: string;
  readonly entregue: string;
  readonly a_entregar: string;
  readonly entregas: readonly EntregaFinanceira[];
}

/** O andamento do estágio Receber pelo financeiro (também no cartão da Torre). */
export interface AndamentoFinanceiro {
  readonly etapa: 'empenho' | 'entrega' | 'liquidado' | 'recebido';
  readonly empenhos: number;
  readonly entregas: number;
  readonly entregas_pagas: number;
  readonly a_entregar: string;
  /** Nulo quando a ata não tem valor. */
  readonly saldo_ata: string | null;
  readonly ata_aberta: boolean;
  readonly todos_pagos: boolean;
}

export interface LicitacaoFinanceiro {
  readonly id: number;
  readonly compra: string;
  readonly orgao_nome: string;
  readonly uf: string;
  readonly prazo_pagamento_dias: number | null;
  readonly prazo_pagamento_uteis: boolean;
  readonly esfera: Esfera;
  readonly banco_dos_orgaos: { readonly id: number; readonly nome: string } | null;
  readonly empenhos: readonly EmpenhoFinanceiro[];
  readonly andamento: AndamentoFinanceiro | null;
  readonly a_ligar: readonly DocPortal[];
}

export interface PrazoRequest {
  readonly prazo_pagamento_dias: number | null;
  readonly prazo_pagamento_uteis: boolean;
  readonly esfera: Esfera;
}

export interface EntregaRequest {
  readonly previsto_para: string | null;
  readonly caminho: Caminho;
  readonly observacao: string;
}

export interface NotaDigitadaRequest {
  readonly numero: string;
  readonly serie: string;
  readonly emitente_cnpj: string;
  readonly emitente_nome: string;
  readonly valor: string;
  readonly emissao: string;
  readonly vencimento: string | null;
}

/** Um documento do Portal sem entrega certa (`GET a-ligar/`). */
export interface ALigar extends DocPortal {
  readonly oportunidade: number;
  readonly compra: string;
  readonly orgao_nome: string;
}
