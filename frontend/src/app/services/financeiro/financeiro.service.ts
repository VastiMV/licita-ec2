import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import {
  Anexo,
  BaixaRequest,
  BoletoLido,
  Calendario,
  Conferencia,
  ConferenciaRequest,
  Conta,
  ContaBancaria,
  ContaBancariaRequest,
  ContaEdicao,
  ContaRequest,
  ContasParams,
  EventoConta,
  Pagina,
  Transferencia,
  TransferenciaRequest,
} from '../../contracts/financeiro/financeiro.contracts';
import { ApiClient } from '../../core/api/api-client';
import { ENDPOINTS } from '../../core/api/endpoints';

const F = ENDPOINTS.financeiro;

/** O financeiro-base. A regra mora no backend (`apps/financeiro/servicos.py`);
 * aqui só se chama o endpoint. */
@Injectable({ providedIn: 'root' })
export class FinanceiroService {
  private readonly api = inject(ApiClient);

  // Contas bancárias
  contasBancarias(soAtivas = false): Observable<readonly ContaBancaria[]> {
    return this.api.get(F.contasBancarias, soAtivas ? { ativas: 1 } : {});
  }
  criarContaBancaria(dados: ContaBancariaRequest): Observable<ContaBancaria> {
    return this.api.post(F.contasBancarias, dados);
  }
  editarContaBancaria(id: number, dados: Partial<ContaBancariaRequest>): Observable<ContaBancaria> {
    return this.api.put(F.contaBancaria(id), dados);
  }
  /** Sem movimento, apaga (`null`); com movimento, desativa e devolve a conta. */
  removerContaBancaria(id: number): Observable<ContaBancaria | null> {
    return this.api.delete<ContaBancaria | null>(F.contaBancaria(id));
  }

  // Transferências
  transferencias(page = 1): Observable<Pagina<Transferencia>> {
    return this.api.get(F.transferencias, { page });
  }
  transferir(dados: TransferenciaRequest): Observable<Transferencia> {
    return this.api.post(F.transferencias, dados);
  }
  desfazerTransferencia(id: number, motivo: string): Observable<Transferencia> {
    return this.api.post(F.desfazerTransferencia(id), { motivo });
  }

  // Contas
  contas(params: ContasParams = {}): Observable<Pagina<Conta>> {
    return this.api.get(F.contas, { ...params });
  }
  conta(id: number): Observable<Conta> {
    return this.api.get(F.conta(id));
  }
  lancar(dados: ContaRequest): Observable<readonly Conta[]> {
    return this.api.post(F.contas, dados);
  }
  editar(id: number, dados: ContaEdicao): Observable<{ conta: Conta; alteradas: number }> {
    return this.api.put(F.conta(id), dados);
  }
  baixar(id: number, dados: BaixaRequest): Observable<Conta> {
    return this.api.post(F.baixas(id), dados);
  }
  cancelar(id: number, motivo: string): Observable<Conta> {
    return this.api.post(F.cancelar(id), { motivo });
  }
  desfazerBaixa(idBaixa: number, motivo: string): Observable<Conta> {
    return this.api.post(F.desfazerBaixa(idBaixa), { motivo });
  }
  historico(id: number): Observable<readonly EventoConta[]> {
    return this.api.get(F.historico(id));
  }
  anexar(id: number, arquivo: File): Observable<Anexo> {
    const form = new FormData();
    form.append('arquivo', arquivo);
    return this.api.post(F.anexos(id), form);
  }
  linkDoAnexo(id: number): Observable<{ url: string; nome: string }> {
    return this.api.get(F.anexoDownload(id));
  }

  // Segurança (GEN-111)
  lerBoleto(linha: string): Observable<BoletoLido> {
    return this.api.post(F.lerBoleto, { linha });
  }
  conferir(id: number, dados: ConferenciaRequest): Observable<Conferencia> {
    return this.api.post(F.conferencias(id), dados);
  }

  // Calendário
  calendario(mes: string): Observable<Calendario> {
    return this.api.get(F.calendario, { mes });
  }
}
