import { Component, OnInit, computed, inject, signal } from '@angular/core';

import {
  ContaBancaria,
  Transferencia,
  dataBr,
  reais,
} from '../../../contracts/financeiro/financeiro.contracts';
import { FinanceiroService } from '../../../services/financeiro/financeiro.service';
import { ModalService } from '../../../shared/overlay/modal.service';
import { ButtonComponent } from '../../../shared/ui/button/button.component';
import { IconComponent } from '../../../shared/ui/icon/icon.component';
import { ToastService } from '../../../shared/ui/toast/toast.service';
import { mensagemDeErro } from '../modais/conta-modal.component';
import { MotivoModalComponent, MotivoModalDados } from '../modais/motivo-modal.component';
import { BancoModalComponent } from './banco-modal.component';
import { TransferenciaModalComponent } from './transferencia-modal.component';

/** As contas bancárias (e o caixa) com o saldo de cada uma, e as
 * transferências entre elas. */
@Component({
  selector: 'app-contas-bancarias-page',
  imports: [ButtonComponent, IconComponent],
  templateUrl: './contas-bancarias.page.html',
  styleUrls: ['../financeiro.scss', './contas-bancarias.page.scss'],
})
export class ContasBancariasPage implements OnInit {
  private readonly service = inject(FinanceiroService);
  private readonly modal = inject(ModalService);
  private readonly toast = inject(ToastService);

  protected readonly reais = reais;
  protected readonly dataBr = dataBr;
  protected readonly contas = signal<readonly ContaBancaria[]>([]);
  protected readonly transferencias = signal<readonly Transferencia[]>([]);
  protected readonly total = computed(() =>
    this.contas()
      .filter((c) => c.ativa)
      .reduce((soma, c) => soma + Number(c.saldo_atual), 0),
  );

  ngOnInit(): void {
    this.carregar();
  }

  protected nova(): void {
    this.abrirBanco(null);
  }

  protected editar(conta: ContaBancaria): void {
    this.abrirBanco(conta);
  }

  protected remover(conta: ContaBancaria): void {
    const desativa = conta.tem_movimento;
    this.modal
      .confirmar({
        titulo: desativa ? 'Desativar conta bancária' : 'Apagar conta bancária',
        mensagem: desativa
          ? `"${conta.nome}" tem movimento, então não é apagada: fica desativada e o histórico continua.`
          : `"${conta.nome}" não tem movimento e será apagada.`,
        confirmarLabel: desativa ? 'Desativar' : 'Apagar',
        variantConfirmar: 'danger',
      })
      .subscribe((ok) => {
        if (!ok) return;
        this.service.removerContaBancaria(conta.id).subscribe({
          next: () => {
            this.toast.sucesso(desativa ? 'Conta desativada.' : 'Conta apagada.');
            this.carregar();
          },
          error: (e) => this.toast.erro(mensagemDeErro(e)),
        });
      });
  }

  protected transferir(): void {
    const ativas = this.contas().filter((c) => c.ativa);
    if (ativas.length < 2) {
      this.toast.erro('Cadastre pelo menos duas contas bancárias ativas.');
      return;
    }
    this.modal
      .abrir<boolean, readonly ContaBancaria[]>(TransferenciaModalComponent, ativas)
      .subscribe((ok) => {
        if (!ok) return;
        this.toast.sucesso('Transferência registrada.');
        this.carregar();
      });
  }

  protected desfazer(t: Transferencia): void {
    this.modal
      .abrir<string, MotivoModalDados>(MotivoModalComponent, {
        titulo: 'Desfazer transferência',
        mensagem: `${reais(t.valor)} volta de "${t.destino.nome}" para "${t.origem.nome}".`,
        confirmar: 'Desfazer',
      })
      .subscribe((motivo) => {
        if (!motivo) return;
        this.service.desfazerTransferencia(t.id, motivo).subscribe({
          next: () => {
            this.toast.sucesso('Transferência desfeita.');
            this.carregar();
          },
          error: (e) => this.toast.erro(mensagemDeErro(e)),
        });
      });
  }

  private abrirBanco(conta: ContaBancaria | null): void {
    this.modal.abrir<boolean, ContaBancaria | null>(BancoModalComponent, conta).subscribe((ok) => {
      if (!ok) return;
      this.toast.sucesso('Conta bancária salva.');
      this.carregar();
    });
  }

  private carregar(): void {
    this.service.contasBancarias().subscribe((c) => this.contas.set(c));
    this.service.transferencias().subscribe((p) => this.transferencias.set(p.results));
  }
}
