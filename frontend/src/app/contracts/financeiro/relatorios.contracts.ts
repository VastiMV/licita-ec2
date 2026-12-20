import { Natureza } from './financeiro.contracts';

/** Os relatórios do financeiro (GEN-113, spec financeiro-relatorios).
 * Dinheiro e datas chegam como texto ("100.00", "2026-03-02"). */

// ---------- conciliação ----------

export interface BaixaCasavel {
  readonly id: number;
  readonly conta: number;
  readonly descricao: string;
  readonly data: string;
  /** O que se moveu no banco (com juros, multa e desconto). */
  readonly valor: string;
  readonly natureza: Natureza;
}

export interface TransferenciaCasavel {
  readonly id: number;
  readonly data: string;
  readonly valor: string;
  readonly origem: string;
  readonly destino: string;
  readonly descricao: string;
}

export interface ContaEmAbertoSugerida {
  readonly id: number;
  readonly descricao: string;
  readonly vencimento: string | null;
  readonly em_aberto: string;
  readonly natureza: Natureza;
}

export interface MovimentoBanco {
  readonly id: number;
  readonly data: string;
  /** Positivo = entrou; negativo = saiu. */
  readonly valor: string;
  readonly descricao: string;
  readonly tipo: string;
  readonly conciliado: boolean;
  readonly automatico: boolean;
  readonly casado_em: string | null;
  readonly casado_por: string | null;
  readonly baixa: BaixaCasavel | null;
  readonly transferencia: TransferenciaCasavel | null;
  /** Só nos pendentes. */
  readonly opcoes?: {
    readonly baixas: readonly BaixaCasavel[];
    readonly transferencias: readonly TransferenciaCasavel[];
    readonly contas_em_aberto: readonly ContaEmAbertoSugerida[];
  };
}

export interface ResumoConciliacao {
  readonly conta_bancaria: { readonly id: number; readonly nome: string };
  readonly conciliados: number;
  readonly pendentes: number;
  /** Do último extrato importado. Nulo = nenhum extrato com saldo. */
  readonly saldo_banco: string | null;
  readonly data_saldo: string | null;
  readonly saldo_licita: string;
  /** Banco − Licita. */
  readonly diferenca: string | null;
  readonly ultima_importacao: string | null;
}

export interface TelaConciliacao {
  readonly resumo: ResumoConciliacao;
  readonly pendentes: readonly MovimentoBanco[];
  readonly conciliados: readonly MovimentoBanco[];
}

export interface ImportacaoOfx extends TelaConciliacao {
  readonly importacao: {
    readonly id: number;
    readonly conta_bancaria: number;
    readonly novos: number;
    readonly repetidos: number;
    readonly inicio: string | null;
    readonly fim: string | null;
  };
}

export interface CriarDoMovimentoRequest {
  readonly descricao: string;
  readonly categoria: number;
  readonly centro_custo?: number | null;
  readonly fornecedor?: number | null;
}

// ---------- resultado do mês ----------

export type ChaveResultado = 'caixa' | 'competencia';

export const CHAVES_RESULTADO: readonly { value: ChaveResultado; label: string; ajuda: string }[] =
  [
    { value: 'caixa', label: 'Caixa', ajuda: 'Pela data em que o dinheiro entrou ou saiu.' },
    {
      value: 'competencia',
      label: 'Competência',
      ajuda: 'Pela data de emissão da nota; sem nota, pelo vencimento.',
    },
  ];

export interface CategoriaResultado {
  readonly id: number;
  readonly nome: string;
  readonly total: string;
  readonly lancamentos: number;
}

export interface GrupoResultado {
  readonly id: number;
  readonly nome: string;
  readonly tipo: 'receita' | 'custo' | 'despesa';
  readonly total: string;
  readonly categorias: readonly CategoriaResultado[];
}

export interface ResultadoMes {
  readonly mes: string;
  readonly chave: ChaveResultado;
  readonly chave_rotulo: string;
  readonly receitas: string;
  readonly despesas: string;
  readonly resultado: string;
  readonly grupos: readonly GrupoResultado[];
  readonly lancamentos: number;
  /** Contas sem data (só na competência): ficam de fora. */
  readonly sem_data: number;
}
