import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import {
  ALigar,
  EntregaFinanceira,
  EntregaRequest,
  LicitacaoFinanceiro,
  NotaDigitadaRequest,
  PrazoRequest,
  TipoNota,
} from '../../contracts/financeiro/licitacao.contracts';
import { ItemEntregue } from '../../contracts/financeiro/gestao.contracts';
import { ApiClient } from '../../core/api/api-client';
import { ENDPOINTS } from '../../core/api/endpoints';

const F = ENDPOINTS.financeiro;

/** O financeiro da licitação (GEN-110). A regra mora no backend
 * (`apps/financeiro/licitacao.py`); aqui só se chama o endpoint. */
@Injectable({ providedIn: 'root' })
export class LicitacaoFinanceiroService {
  private readonly api = inject(ApiClient);

  resumo(id: number): Observable<LicitacaoFinanceiro> {
    return this.api.get(F.licitacao(id));
  }
  salvarPrazo(id: number, dados: PrazoRequest): Observable<LicitacaoFinanceiro> {
    return this.api.patch(F.licitacao(id), dados);
  }
  novaEntrega(empenho: number, dados: EntregaRequest): Observable<EntregaFinanceira> {
    return this.api.post(F.entregas(empenho), dados);
  }
  marcarEntregue(
    id: number,
    dados: {
      entregue_em: string;
      nota_entregue_em: string | null;
      itens?: readonly ItemEntregue[];
    },
  ): Observable<EntregaFinanceira> {
    return this.api.post(F.entregue(id), dados);
  }
  mudarPrevisao(
    id: number,
    previsao: string | null,
    motivo: string,
  ): Observable<EntregaFinanceira> {
    return this.api.put(F.previsao(id), { previsao, motivo });
  }
  /** XML (NF-e/CT-e) em `arquivo`; ou os campos digitados com o PDF opcional. */
  lancarNota(
    empenho: number,
    tipo: TipoNota,
    entrega: number | null,
    arquivo: File | null,
    digitada: NotaDigitadaRequest | null,
  ): Observable<EntregaFinanceira> {
    const form = new FormData();
    form.append('tipo', tipo);
    if (entrega !== null) form.append('entrega', String(entrega));
    if (arquivo) form.append('arquivo', arquivo);
    if (digitada) {
      for (const [campo, valor] of Object.entries(digitada)) {
        if (valor !== null && valor !== '') form.append(campo, String(valor));
      }
    }
    return this.api.post(F.notas(empenho), form);
  }
  confirmarBanco(entrega: number, contaBancaria: number): Observable<EntregaFinanceira> {
    return this.api.post(F.confirmarBanco(entrega), { conta_bancaria: contaBancaria });
  }
  aLigar(): Observable<readonly ALigar[]> {
    return this.api.get(F.aLigar);
  }
  ligar(documento: number, entrega: number): Observable<EntregaFinanceira> {
    return this.api.post(F.ligar(documento), { entrega });
  }
}
