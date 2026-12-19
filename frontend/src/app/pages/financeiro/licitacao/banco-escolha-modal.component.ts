import { DIALOG_DATA, DialogRef } from '@angular/cdk/dialog';
import { Component, inject, signal } from '@angular/core';

import { ContaBancaria } from '../../../contracts/financeiro/financeiro.contracts';
import { ModalShellComponent } from '../../../shared/overlay/modal-shell/modal-shell.component';
import { ButtonComponent } from '../../../shared/ui/button/button.component';

export interface BancoEscolhaDados {
  readonly mensagem: string;
  readonly contas: readonly ContaBancaria[];
}

/** O órgão pagou, mas nenhuma conta bancária está marcada "recebe dos
 * órgãos": a pessoa escolhe onde o dinheiro entrou. Fecha com o id. */
@Component({
  selector: 'app-banco-escolha-modal',
  imports: [ModalShellComponent, ButtonComponent],
  template: `
    <app-modal-shell titulo="Em que banco o dinheiro entrou?" (fechar)="ref.close()">
      <div class="form">
        <p class="resumo">{{ dados.mensagem }}</p>
        <label class="campo">
          Conta bancária *
          <select (change)="escolhida = +$any($event.target).value">
            <option value="0">Escolha…</option>
            @for (c of dados.contas; track c.id) {
              <option [value]="c.id">{{ c.nome }}</option>
            }
          </select>
        </label>
        <p class="ajuda">
          Dica: em Contas bancárias, marque a conta que recebe dos órgãos. Assim os próximos
          pagamentos baixam sozinhos.
        </p>
        @if (faltou()) {
          <p class="erro">Escolha a conta bancária.</p>
        }
      </div>
      <app-button modalFooter variant="ghost" (click)="ref.close()">Voltar</app-button>
      <app-button modalFooter (click)="confirmar()">Confirmar</app-button>
    </app-modal-shell>
  `,
  styleUrl: '../modais/modais.scss',
})
export class BancoEscolhaModalComponent {
  protected readonly ref = inject(DialogRef<number>);
  protected readonly dados = inject<BancoEscolhaDados>(DIALOG_DATA);
  protected escolhida = 0;
  protected readonly faltou = signal(false);

  protected confirmar(): void {
    if (!this.escolhida) {
      this.faltou.set(true);
      return;
    }
    this.ref.close(this.escolhida);
  }
}
