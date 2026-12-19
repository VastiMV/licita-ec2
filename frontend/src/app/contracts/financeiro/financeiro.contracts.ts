/** Contratos de `/api/financeiro/` — espelham `apps/financeiro/views.py`.
 * Dinheiro trafega como texto ("1234.56") para não perder centavos. */

export type Natureza = 'pagar' | 'receber';
export type Situacao = 'aberta' | 'vencida' | 'paga_em_parte' | 'paga' | 'cancelada';
export type Frequencia = 'semanal' | 'mensal' | 'anual';
export type Escopo = 'esta' | 'proximas' | 'nao_pagas';

export interface Pagina<T> {
  readonly count: number;
  readonly next: string | null;
  readonly previous: string | null;
  readonly results: readonly T[];
}

export interface ContaBancaria {
  readonly id: number;
  readonly nome: string;
  readonly saldo_inicial: string;
  readonly data_saldo_inicial: string;
  readonly saldo_atual: string;
  readonly ativa: boolean;
  readonly tem_movimento: boolean;
  /** O pagamento dos órgãos (Portal) baixa nesta conta (GEN-110). Só uma. */
  readonly recebe_dos_orgaos: boolean;
}

export interface ContaBancariaRequest {
  readonly nome: string;
  readonly saldo_inicial: string;
  readonly data_saldo_inicial: string;
  readonly recebe_dos_orgaos?: boolean;
}

export interface Transferencia {
  readonly id: number;
  readonly origem: { readonly id: number; readonly nome: string };
  readonly destino: { readonly id: number; readonly nome: string };
  readonly valor: string;
  readonly data: string;
  readonly descricao: string;
  readonly desfeita_em: string | null;
  readonly motivo_desfazer: string;
}

export interface TransferenciaRequest {
  readonly origem: number;
  readonly destino: number;
  readonly valor: string;
  readonly data: string;
  readonly descricao: string;
}

export interface Baixa {
  readonly id: number;
  readonly conta_bancaria: { readonly id: number; readonly nome: string };
  readonly data: string;
  readonly valor: string;
  readonly juros: string;
  readonly multa: string;
  readonly desconto: string;
  readonly movimento: string;
  readonly desfeita_em: string | null;
  readonly motivo_desfazer: string;
}

export interface Anexo {
  readonly id: number;
  readonly nome: string;
  readonly tamanho: number;
  readonly enviado_em: string;
}

export interface Conta {
  readonly id: number;
  readonly natureza: Natureza;
  readonly descricao: string;
  readonly valor: string;
  readonly valor_pago: string;
  readonly em_aberto: string;
  readonly vencimento: string | null;
  readonly situacao: Situacao;
  readonly situacao_rotulo: string;
  readonly parcela: number;
  readonly parcelas: number;
  readonly repete: { readonly frequencia: Frequencia; readonly sequencia: number } | null;
  readonly observacao: string;
  readonly cancelada_em: string | null;
  readonly motivo_cancelamento: string;
  readonly baixas?: readonly Baixa[];
  readonly anexos?: readonly Anexo[];
}

export interface ContaRequest {
  readonly natureza: Natureza;
  readonly descricao: string;
  readonly valor: string;
  readonly vencimento: string | null;
  readonly parcelas: number;
  readonly observacao: string;
  readonly repeticao: {
    readonly frequencia: Frequencia;
    readonly termina_em: string | null;
    readonly ocorrencias: number | null;
  } | null;
}

export interface ContaEdicao {
  readonly descricao: string;
  readonly valor: string;
  readonly vencimento: string | null;
  readonly observacao: string;
  readonly escopo: Escopo;
}

export interface BaixaRequest {
  readonly conta_bancaria: number | null;
  readonly data: string;
  readonly valor: string;
  readonly juros: string;
  readonly multa: string;
  readonly desconto: string;
}

export interface EventoConta {
  readonly id: number;
  readonly acao: string;
  readonly acao_rotulo: string;
  readonly quem: string;
  readonly quando: string;
  readonly motivo: string;
  readonly dados: Record<string, unknown>;
}

export interface ContasParams {
  readonly page?: number;
  readonly tamanho?: number;
  readonly natureza?: Natureza | '';
  readonly situacao?: string;
  readonly q?: string;
  readonly de?: string;
  readonly ate?: string;
}

export interface ContaResumo {
  /** Nulo na linha "A entregar" (saldo do empenho, ainda não é conta). */
  readonly id: number | null;
  readonly descricao: string;
  readonly natureza: Natureza;
  readonly valor: string;
  readonly em_aberto: string;
  readonly vencimento: string | null;
  readonly situacao: Situacao | 'a_entregar';
  readonly situacao_rotulo: string;
  /** Só na linha "A entregar": o empenho e a licitação. */
  readonly empenho?: number;
  readonly oportunidade?: number;
}

export interface DiaCalendario {
  readonly data: string;
  readonly entradas: string;
  readonly saidas: string;
  readonly saldo: string;
  readonly negativo: boolean;
  readonly realizado: boolean;
  readonly contas: readonly ContaResumo[];
}

export interface Calendario {
  readonly mes: string;
  readonly hoje: string;
  readonly saldo_atual: string;
  readonly dias: readonly DiaCalendario[];
  readonly sem_data: readonly ContaResumo[];
  readonly vencidas: readonly ContaResumo[];
}

export const SITUACOES: readonly { readonly value: Situacao; readonly label: string }[] = [
  { value: 'aberta', label: 'Em aberto' },
  { value: 'vencida', label: 'Vencida' },
  { value: 'paga_em_parte', label: 'Paga em parte' },
  { value: 'paga', label: 'Paga' },
  { value: 'cancelada', label: 'Cancelada' },
];

const REAL = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' });

/** "1234.5" → "R$ 1.234,50". */
export function reais(valor: string | number | null | undefined): string {
  const numero = typeof valor === 'number' ? valor : Number(valor ?? 0);
  return REAL.format(Number.isFinite(numero) ? numero : 0);
}

/** "2026-03-15" → "15/03/2026"; vazio → "Data a confirmar". */
export function dataBr(iso: string | null | undefined): string {
  if (!iso) return 'Data a confirmar';
  const [ano, mes, dia] = iso.slice(0, 10).split('-');
  return `${dia}/${mes}/${ano}`;
}

/** Número do formulário (1234.5) → texto da API ("1234.50"). */
export function paraApi(valor: number | null | undefined): string {
  return (valor ?? 0).toFixed(2);
}
