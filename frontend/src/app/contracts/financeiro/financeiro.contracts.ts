/** Contratos de `/api/financeiro/` — espelham `apps/financeiro/views.py`.
 * Dinheiro trafega como texto ("1234.56") para não perder centavos. */

export type Natureza = 'pagar' | 'receber';
export type Situacao = 'aberta' | 'vencida' | 'paga_em_parte' | 'paga' | 'cancelada';
export type Frequencia = 'semanal' | 'mensal' | 'anual';
export type Escopo = 'esta' | 'proximas' | 'nao_pagas';
export type FormaPagamento = 'boleto' | 'pix' | 'transferencia' | 'dinheiro' | 'debito' | 'outro';

export const FORMAS_PAGAMENTO: readonly {
  readonly value: FormaPagamento;
  readonly label: string;
}[] = [
  { value: 'boleto', label: 'Boleto' },
  { value: 'pix', label: 'PIX' },
  { value: 'transferencia', label: 'Transferência' },
  { value: 'dinheiro', label: 'Dinheiro' },
  { value: 'debito', label: 'Débito automático' },
  { value: 'outro', label: 'Outro' },
];

export interface FornecedorDaConta {
  readonly id: number;
  readonly nome: string;
  readonly cnpj: string;
}

/** `POST boletos/ler/` — o que a linha digitável diz (nada é gravado). */
export interface BoletoLido {
  readonly tipo: 'bancario' | 'concessionaria';
  readonly banco: string;
  readonly banco_nome: string;
  readonly valor: string | null;
  readonly vencimento: string | null;
}

export type ResultadoConferencia = 'liberada' | 'divergente' | 'bloqueada';

export interface ConferenciaRequest {
  readonly forma: 'boleto' | 'pix';
  readonly linha: string;
  readonly favorecido_nome: string;
  readonly favorecido_documento: string;
  readonly motivo: string;
}

/** `POST contas/<id>/conferencias/` (GEN-111). */
export interface Conferencia {
  readonly id: number;
  readonly resultado: ResultadoConferencia;
  readonly mensagem: string;
  readonly divergencias: readonly string[];
  readonly tipo_boleto: '' | 'bancario' | 'concessionaria';
  readonly banco: string;
  readonly valor_lido: string | null;
  readonly vencimento_lido: string | null;
}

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
  /** Só os dígitos, como no extrato OFX (GEN-113). Vazio = ainda sem número. */
  readonly numero_conta: string;
}

export interface ContaBancariaRequest {
  readonly nome: string;
  readonly saldo_inicial: string;
  readonly data_saldo_inicial: string;
  readonly recebe_dos_orgaos?: boolean;
  readonly numero_conta?: string;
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
  /** Como foi pago (GEN-111); vazio nas antigas e nos recebimentos. */
  readonly forma: FormaPagamento | '';
  /** Recebimento (GEN-112): o que o órgão reteve. Não abate. */
  readonly valor_retido: string;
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
  /** Quem recebe (GEN-111). Boleto e PIX só pagam com ele. */
  readonly fornecedor: FornecedorDaConta | null;
  /** Plano de contas e centro de custo (GEN-112). */
  readonly categoria: { readonly id: number; readonly nome: string };
  readonly centro_custo: { readonly id: number; readonly nome: string };
  /** A chave PIX do cadastro do fornecedor, quando houver. */
  readonly sugestao_pix?: { readonly chave: string; readonly fornecedor: string } | null;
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
  readonly fornecedor?: number | null;
  readonly categoria: number | null;
  /** Vazio = "Geral". */
  readonly centro_custo?: number | null;
}

export interface ContaEdicao {
  readonly descricao: string;
  readonly valor: string;
  readonly vencimento: string | null;
  readonly observacao: string;
  readonly escopo: Escopo;
  readonly fornecedor?: number | null;
  readonly categoria?: number | null;
  readonly centro_custo?: number | null;
}

export interface BaixaRequest {
  readonly conta_bancaria: number | null;
  readonly forma?: FormaPagamento | '';
  /** A conferência liberada (boleto e PIX). */
  readonly conferencia?: number | null;
  readonly data: string;
  readonly valor: string;
  readonly juros: string;
  readonly multa: string;
  readonly desconto: string;
  readonly valor_retido?: string;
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
