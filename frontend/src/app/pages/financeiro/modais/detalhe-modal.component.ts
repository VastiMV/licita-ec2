import { DIALOG_DATA, DialogRef } from '@angular/cdk/dialog';
import { DatePipe } from '@angular/common';
import { Component, inject, signal } from '@angular/core';

import {
  Baixa,
  Conta,
  EventoConta,
  dataBr,
  reais,
} from '../../../contracts/financeiro/financeiro.contracts';
import { FinanceiroService } from '../../../services/financeiro/financeiro.service';
import { ModalService } from '../../../shared/overlay/modal.service';
import { ModalShellComponent } from '../../../shared/overlay/modal-shell/modal-shell.component';
import { ButtonComponent } from '../../../shared/ui/button/button.component';
import { ToastService } from '../../../shared/ui/toast/toast.service';
import { mensagemDeErro } from './conta-modal.component';
import { MotivoModalComponent, MotivoModalDados } from './motivo-modal.component';

export interface DetalheModalDados {
  readonly id: number;
}

/** Tudo de uma conta: valores, pagamentos (com "desfazer"), comprovantes e
 * o histórico de quem fez o quê. Fecha com `true` se algo mudou. */
@Component({
  selector: 'app-detalhe-modal',
  imports: [DatePipe, ModalShellComponent, ButtonComponent],
  templateUrl: './detalhe-modal.component.html',
  styleUrls: ['./modais.scss', './detalhe-modal.component.scss'],
})
export class DetalheModalComponent {
  private readonly ref = inject(DialogRef<boolean>);
  private readonly service = inject(FinanceiroService);
  private readonly modal = inject(ModalService);
  private readonly toast = inject(ToastService);
  private readonly id = inject<DetalheModalDados>(DIALOG_DATA).id;

  protected readonly reais = reais;
  protected readonly dataBr = dataBr;
  protected readonly conta = signal<Conta | null>(null);
  protected readonly historico = signal<readonly EventoConta[]>([]);
  protected readonly enviando = signal(false);
  private mudou = false;

  constructor() {
    this.carregar();
  }

  private carregar(): void {
    this.service.conta(this.id).subscribe((c) => this.conta.set(c));
    this.service.historico(this.id).subscribe((h) => this.historico.set(h));
  }

  protected desfazer(baixa: Baixa): void {
    this.modal
      .abrir<string, MotivoModalDados>(MotivoModalComponent, {
        titulo: 'Desfazer pagamento',
        mensagem: `O pagamento de ${reais(baixa.valor)} em ${dataBr(baixa.data)} sai do saldo de "${baixa.conta_bancaria.nome}" e a conta volta a ficar em aberto. Ele continua no histórico.`,
        confirmar: 'Desfazer pagamento',
      })
      .subscribe((motivo) => {
        if (!motivo) return;
        this.service.desfazerBaixa(baixa.id, motivo).subscribe({
          next: () => {
            this.mudou = true;
            this.toast.sucesso('Pagamento desfeito.');
            this.carregar();
          },
          error: (e) => this.toast.erro(mensagemDeErro(e)),
        });
      });
  }

  protected anexar(evento: Event): void {
    const input = evento.target as HTMLInputElement;
    const arquivo = input.files?.[0];
    if (!arquivo) return;
    this.enviando.set(true);
    this.service.anexar(this.id, arquivo).subscribe({
      next: () => {
        this.enviando.set(false);
        input.value = '';
        this.toast.sucesso('Comprovante guardado.');
        this.carregar();
      },
      error: (e) => {
        this.enviando.set(false);
        this.toast.erro(mensagemDeErro(e));
      },
    });
  }

  protected abrirAnexo(id: number): void {
    this.service.linkDoAnexo(id).subscribe({
      next: ({ url }) => window.open(url, '_blank', 'noopener'),
      error: (e) => this.toast.erro(mensagemDeErro(e)),
    });
  }

  protected fechar(): void {
    this.ref.close(this.mudou);
  }
}
