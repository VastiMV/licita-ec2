import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import {
  DocumentoFinanceiro,
  DocumentoFinanceiroRequest,
  DocumentoSemLicitacao,
  LicitacaoParaLigar,
  LigarDocumentoRequest,
} from '../../contracts/licitacoes/documento-financeiro.contracts';
import { ApiClient } from '../../core/api/api-client';
import { ENDPOINTS } from '../../core/api/endpoints';

const L = ENDPOINTS.licitacoes;

/** Os documentos financeiros (GEN-98). A regra mora no backend
 * (`apps/licitacoes/views.py`); aqui só se chama o endpoint. */
@Injectable({ providedIn: 'root' })
export class DocumentosFinanceirosService {
  private readonly api = inject(ApiClient);

  daLicitacao(salva: number): Observable<readonly DocumentoFinanceiro[]> {
    return this.api.get(L.documentosFinanceiros(salva));
  }
  lancar(salva: number, dados: DocumentoFinanceiroRequest): Observable<DocumentoFinanceiro> {
    return this.api.post(L.documentosFinanceiros(salva), dados);
  }
  apagar(id: number): Observable<void> {
    return this.api.delete(L.documentoFinanceiro(id));
  }
  semLicitacao(): Observable<readonly DocumentoSemLicitacao[]> {
    return this.api.get(L.documentosSemLicitacao);
  }
  licitacoesParaLigar(): Observable<readonly LicitacaoParaLigar[]> {
    return this.api.get(L.documentosLicitacoes);
  }
  ligar(id: number, dados: LigarDocumentoRequest): Observable<DocumentoFinanceiro> {
    return this.api.post(L.ligarDocumento(id), dados);
  }
}
