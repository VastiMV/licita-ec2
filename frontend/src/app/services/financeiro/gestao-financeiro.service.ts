import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import {
  CentroCusto,
  GrupoCategorias,
  LucroLicitacao,
  ResumoFornecedor,
  TipoCategoria,
} from '../../contracts/financeiro/gestao.contracts';
import { ApiClient } from '../../core/api/api-client';
import { ENDPOINTS } from '../../core/api/endpoints';

const F = ENDPOINTS.financeiro;

/** A gestão do financeiro (GEN-112). A regra mora no backend
 * (`apps/financeiro/gestao.py` e `lucro.py`). Apagar com contas responde 409
 * com o número de contas: a tela oferece "mover e apagar" ou "desativar". */
@Injectable({ providedIn: 'root' })
export class GestaoFinanceiroService {
  private readonly api = inject(ApiClient);

  categorias(): Observable<readonly GrupoCategorias[]> {
    return this.api.get(F.categorias);
  }
  criarCategoria(dados: {
    nome: string;
    grupo: number | null;
    tipo?: TipoCategoria | '';
  }): Observable<readonly GrupoCategorias[]> {
    return this.api.post(F.categorias, dados);
  }
  editarCategoria(
    id: number,
    dados: { nome?: string; grupo?: number; ativa?: boolean },
  ): Observable<readonly GrupoCategorias[]> {
    return this.api.patch(F.categoria(id), dados);
  }
  apagarCategoria(id: number): Observable<readonly GrupoCategorias[]> {
    return this.api.delete(F.categoria(id));
  }
  moverCategoria(id: number, destino: number): Observable<{ movidas: number }> {
    return this.api.post(F.moverCategoria(id), { destino });
  }

  centros(): Observable<readonly CentroCusto[]> {
    return this.api.get(F.centros);
  }
  criarCentro(nome: string): Observable<readonly CentroCusto[]> {
    return this.api.post(F.centros, { nome });
  }
  editarCentro(
    id: number,
    dados: { nome?: string; ativo?: boolean },
  ): Observable<readonly CentroCusto[]> {
    return this.api.patch(F.centro(id), dados);
  }
  apagarCentro(id: number): Observable<readonly CentroCusto[]> {
    return this.api.delete(F.centro(id));
  }
  moverCentro(id: number, destino: number): Observable<{ movidas: number }> {
    return this.api.post(F.moverCentro(id), { destino });
  }

  fornecedor(id: number): Observable<ResumoFornecedor> {
    return this.api.get(F.fornecedor(id));
  }
  lucro(licitacao: number): Observable<LucroLicitacao> {
    return this.api.get(F.lucro(licitacao));
  }
}
