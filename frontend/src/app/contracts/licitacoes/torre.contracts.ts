/**
 * Contratos da Torre de Controle — ver `apps/licitacoes/torre.py` no
 * backend. A etapa é calculada lá, **por item**, a cada leitura: o cartão da
 * licitação fica na etapa do item da empresa que está mais adiante.
 */

import { AndamentoFinanceiro } from '../financeiro/licitacao.contracts';
import { OportunidadeSalvaResponse } from './oportunidade-salva.contracts';

export type EstagioTorre = 'preparar' | 'disputar' | 'contratar' | 'receber';

export type EtapaTorre =
  | 'oportunidade'
  | 'cotacao'
  | 'cadastro_proposta'
  | 'aguardando_sessao'
  | 'disputa'
  | 'aguardando_julgamento'
  | 'propostas_aceitas'
  | 'aguardando_adjudicacao'
  | 'recursos'
  | 'finalizadas'
  | 'homologado'
  | 'contrato'
  | 'empenho'
  | 'entrega'
  | 'liquidado'
  | 'recebido';

export type NivelEtiqueta = 'alerta' | 'aviso' | 'info';

export interface EtiquetaTorre {
  readonly nivel: NivelEtiqueta;
  readonly texto: string;
}

/** Um item da compra em que a empresa tem proposta. Valores chegam como
 * texto decimal ("15500.00"), como o DRF serializa `Decimal`. */
export interface ItemTorre {
  readonly numero: string;
  readonly descricao: string;
  /** Nula quando o item foi perdido (ver `perdido`). */
  readonly etapa: EtapaTorre | null;
  readonly etapa_rotulo: string;
  /** "Fornecedor habilitado", "Proposta aceita"… — vazio sem situação. */
  readonly situacao: string;
  readonly classificacao: number | null;
  /** 2º lugar em diante (cinza). Quem é o próximo de verdade: `sinal`. */
  readonly perdendo: boolean;
  /** Por que se perdeu ("proposta desclassificada"); vazio se não. */
  readonly perdido: string;
  /** 👍 1º de verdade (ou ganhou) · 🟠 o próximo a ser chamado · 👎 atrás
   * disso (ou perdeu) · vazio sem posição. Desconta quem caiu na frente. */
  readonly sinal: SinalDoItem;
  readonly quantidade: string | null;
  readonly valor_unitario: string | null;
  readonly valor_total: string | null;
}

export type SinalDoItem = 'ganhando' | 'proximo' | 'perdendo' | '';

export interface CartaoTorre {
  /** Id da oportunidade salva. */
  readonly id: number;
  readonly estagio: EstagioTorre;
  readonly etapa: EtapaTorre;
  readonly etapa_rotulo: string;
  readonly uasg: string;
  /** "Pregão 112/2026" — como a compra é chamada no dia a dia. */
  readonly compra: string;
  readonly orgao_nome: string;
  readonly municipio: string;
  readonly uf: string;
  readonly objeto: string;
  readonly data_encerramento_proposta: string | null;
  readonly valor_total_estimado: string | null;
  readonly link_plataforma: string;
  readonly cotacao_id: number | null;
  /** Total da cotação (nulo sem cotação) — cabeçalho do modal Processo. */
  readonly valor_cotado: number | null;
  /** O registro inteiro, para os modais que já existem: em Preparar, o
   * visualizador e o Cotador; dali em diante, o modal Processo. */
  readonly salva: OportunidadeSalvaResponse | null;
  readonly itens: readonly ItemTorre[];
  /** Soma dos itens ganhos ou à frente (sem os perdendo). */
  readonly valor_ganho: string | null;
  /** "ganhando 1 de 8": itens com 👍 e itens com posição conhecida. */
  readonly itens_ganhando: number;
  readonly itens_com_posicao: number;
  /** 🟠 os que são o próximo a ser chamado de verdade. */
  readonly itens_proximos: number;
  /** Já ordenadas: alerta, aviso, informação. */
  readonly etiquetas: readonly EtiquetaTorre[];
  /** Do Empenho ao Recebido pelo financeiro (GEN-110); nulo sem empenho lá. */
  readonly financeiro?: AndamentoFinanceiro | null;
}

export interface EtapaDoEstagio {
  readonly chave: EtapaTorre;
  readonly rotulo: string;
  readonly total: number;
}

export interface EstagioDaTorre {
  readonly chave: EstagioTorre;
  readonly rotulo: string;
  readonly total: number;
  readonly etapas: readonly EtapaDoEstagio[];
  /** Já em ordem de urgência: alerta, aviso, prazo mais curto. */
  readonly cartoes: readonly CartaoTorre[];
}

/** O que a lixeira mostra antes de confirmar (`GET salvas/<id>/descartar/`). */
export interface DescarteResumo {
  readonly etapa: EtapaTorre | null;
  readonly etapa_rotulo: string;
  /** A Sentinela já leu os itens desta compra? */
  readonly conferido: boolean;
  readonly itens_com_preco: readonly {
    readonly numero: string;
    readonly descricao: string;
    readonly marca: string;
    readonly valor: string | null;
    readonly classificacao: number | null;
  }[];
  /** Pronta para mostrar: "Você tem preço cadastrado no item 2 (…). Deseja prosseguir?" */
  readonly pergunta: string;
  /** Compra do Compras.gov: a Sentinela vai tirar o favorito. */
  readonly tira_favorito: boolean;
}

export interface TorreResponse {
  readonly hoje: string;
  readonly estagios: readonly EstagioDaTorre[];
  readonly saidas: { readonly encerradas: number; readonly descartadas: number };
}
