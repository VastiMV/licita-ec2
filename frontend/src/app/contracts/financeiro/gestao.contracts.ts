/** Contratos da gestão do financeiro (GEN-112): plano de contas, centros de
 * custo, resumo do fornecedor e lucro da licitação. Espelham
 * `backend/apps/financeiro/views_gestao.py`. Dinheiro e datas vêm como texto. */

import { SelectOption } from '../../shared/ui/select/select.component';
import { Natureza } from './financeiro.contracts';

export type TipoCategoria = 'receita' | 'custo' | 'despesa';

export const TIPOS_CATEGORIA: readonly { readonly value: TipoCategoria; readonly label: string }[] =
  [
    { value: 'receita', label: 'Receita' },
    { value: 'custo', label: 'Custo da licitação' },
    { value: 'despesa', label: 'Despesa da empresa' },
  ];

export interface Categoria {
  readonly id: number;
  readonly nome: string;
  readonly tipo: TipoCategoria;
  /** Nulo = é um grupo. */
  readonly grupo: number | null;
  readonly papel: string;
  readonly ativa: boolean;
  /** Usada pelo sistema (notas, lucro): renomeia, não apaga nem desativa. */
  readonly do_sistema: boolean;
  readonly contas: number;
}

export interface GrupoCategorias extends Categoria {
  readonly categorias: readonly Categoria[];
}

export interface CentroCusto {
  readonly id: number;
  readonly nome: string;
  readonly geral: boolean;
  /** A licitação dona do centro (criado sozinho). */
  readonly licitacao: number | null;
  readonly ativo: boolean;
  readonly contas: number;
}

export interface Classificacao {
  readonly id: number;
  readonly nome: string;
}

/** Categorias que servem para a natureza da conta, agrupadas ("Grupo ›
 * Categoria"). Desativadas ficam fora, menos a que a conta já usa. */
export function opcoesDeCategoria(
  grupos: readonly GrupoCategorias[],
  natureza: Natureza,
  atual: number | null = null,
): SelectOption[] {
  const tipos: readonly TipoCategoria[] =
    natureza === 'receber' ? ['receita'] : ['custo', 'despesa'];
  return grupos
    .filter((g) => tipos.includes(g.tipo))
    .flatMap((g) =>
      g.categorias
        .filter((c) => c.ativa || c.id === atual)
        .map((c) => ({ value: String(c.id), label: `${g.nome} › ${c.nome}` })),
    );
}

export function opcoesDeCentro(
  centros: readonly CentroCusto[],
  atual: number | null = null,
): SelectOption[] {
  return centros
    .filter((c) => c.ativo || c.id === atual)
    .map((c) => ({ value: String(c.id), label: c.nome }));
}

// ---------- fornecedor ----------

export interface FaixaVencimento {
  readonly chave: 'vencido' | 'ate_7' | 'ate_30' | 'depois' | 'sem_data';
  readonly rotulo: string;
  readonly total: string;
  readonly contas: number;
}

export interface HistoricoFornecedor {
  readonly licitacao: number | null;
  readonly rotulo: string;
  readonly comprado: string;
  readonly pago: string;
  readonly compras: readonly {
    readonly id: number;
    readonly numero: string;
    readonly tipo: string;
    readonly emissao: string;
    readonly valor: string;
  }[];
  readonly pagamentos: readonly {
    readonly id: number;
    readonly conta: number;
    readonly descricao: string;
    readonly data: string;
    readonly valor: string;
    readonly forma: string;
  }[];
}

export interface ResumoFornecedor {
  readonly fornecedor: { readonly id: number; readonly nome: string };
  readonly em_aberto: string;
  readonly faixas: readonly FaixaVencimento[];
  readonly abertas: readonly {
    readonly id: number;
    readonly descricao: string;
    readonly vencimento: string | null;
    readonly em_aberto: string;
    readonly faixa: FaixaVencimento['chave'];
  }[];
  readonly historico: readonly HistoricoFornecedor[];
}

// ---------- lucro ----------

export interface LinhaLucro {
  readonly parte: 'venda' | 'produto' | 'frete' | 'outros' | 'tributos' | 'lucro';
  readonly rotulo: string;
  readonly previsto: string;
  readonly real: string;
  readonly diferenca: string;
  /** Nulo quando o previsto é zero. */
  readonly percentual: string | null;
}

export interface ItemDaCotacao {
  readonly id: number;
  readonly descricao: string;
  readonly quantidade: string;
}

export interface LucroLicitacao {
  readonly licitacao: number;
  readonly tem_cotacao: boolean;
  readonly centro_custo: Classificacao | null;
  /** Há conta em aberto no centro de custo: o real ainda vai mudar. */
  readonly parcial: boolean;
  readonly linhas: readonly LinhaLucro[];
  readonly itens: readonly ItemDaCotacao[];
}

/** A quantidade entregue de um item do Cotador (tributos item a item). */
export interface ItemEntregue {
  readonly item: number;
  readonly quantidade: string;
}
