import { Injectable, inject } from '@angular/core';
import { Observable, map } from 'rxjs';

import {
  ChaveResultado,
  CriarDoMovimentoRequest,
  ImportacaoOfx,
  ResultadoMes,
  TelaConciliacao,
} from '../../contracts/financeiro/relatorios.contracts';
import { ApiClient } from '../../core/api/api-client';
import { ENDPOINTS } from '../../core/api/endpoints';
import { PlanilhaBaixada, nomeDoArquivo } from '../cotador/cotador.service';

const F = ENDPOINTS.financeiro;

/** Os relatórios do financeiro (GEN-113). A regra mora no backend
 * (`apps/financeiro/conciliacao.py` e `relatorios.py`). */
@Injectable({ providedIn: 'root' })
export class RelatoriosFinanceiroService {
  private readonly api = inject(ApiClient);

  importarOfx(arquivo: File): Observable<ImportacaoOfx> {
    const form = new FormData();
    form.append('arquivo', arquivo);
    return this.api.post(F.importarOfx, form);
  }
  conciliacao(contaBancaria: number): Observable<TelaConciliacao> {
    return this.api.get(F.conciliacao(contaBancaria));
  }
  casar(
    movimento: number,
    alvo: { baixa: number } | { transferencia: number },
  ): Observable<TelaConciliacao> {
    return this.api.post(F.casar(movimento), alvo);
  }
  baixar(movimento: number, conta: number): Observable<TelaConciliacao> {
    return this.api.post(F.baixarMovimento(movimento), { conta });
  }
  criarConta(movimento: number, dados: CriarDoMovimentoRequest): Observable<TelaConciliacao> {
    return this.api.post(F.criarDoMovimento(movimento), dados);
  }
  desfazer(movimento: number, motivo: string): Observable<TelaConciliacao> {
    return this.api.post(F.desfazerConciliacao(movimento), { motivo });
  }

  resultado(mes: string, chave: ChaveResultado): Observable<ResultadoMes> {
    return this.api.get(F.resultado, { mes, chave });
  }
  exportar(inicio: string, fim: string, chave: ChaveResultado): Observable<PlanilhaBaixada> {
    const consulta = new URLSearchParams({ inicio, fim, chave }).toString();
    return this.api
      .getArquivo(`${F.exportar}?${consulta}`)
      .pipe(map((resposta) => ({ conteudo: resposta.body!, nome: nomeDoArquivo(resposta) })));
  }
}
