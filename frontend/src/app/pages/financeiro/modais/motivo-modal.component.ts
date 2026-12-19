import { DIALOG_DATA, DialogRef } from '@angular/cdk/dialog';
import { Component, inject, signal } from '@angular/core';

import { ModalShellComponent } from '../../../shared/overlay/modal-shell/modal-shell.component';
import { ButtonComponent } from '../../../shared/ui/button/button.component';

export interface MotivoModalDados {
  readonly titulo: string;
  readonly mensagem: string;
  readonly confirmar: string;
}

/** Pede o motivo antes de cancelar ou desfazer. Sem motivo, não confirma:
 * o histórico precisa dizer por quê (spec financeiro-base). Fecha com o
 * texto, ou `undefined` se a pessoa desistiu. */
@Component({
  selector: 'app-motivo-modal',
  imports: [ModalShellComponent, ButtonComponent],
  template: `
    <app-modal-shell [titulo]="dados.titulo" (fechar)="ref.close()">
      <div class="form">
        <p class="resumo">{{ dados.mensagem }}</p>
        <label class="campo">
          Motivo *
          <textarea
            (input)="motivo = $any($event.target).value"
            placeholder="Por que você está fazendo isso?"
          ></textarea>
        </label>
        @if (faltou()) {
          <p class="erro">Escreva o motivo.</p>
        }
      </div>
      <app-button modalFooter variant="ghost" (click)="ref.close()">Voltar</app-button>
      <app-button modalFooter variant="danger" (click)="confirmar()">{{
        dados.confirmar
      }}</app-button>
    </app-modal-shell>
  `,
  styleUrl: './modais.scss',
})
export class MotivoModalComponent {
  protected readonly ref = inject(DialogRef<string>);
  protected readonly dados = inject<MotivoModalDados>(DIALOG_DATA);
  protected motivo = '';
  protected readonly faltou = signal(false);

  protected confirmar(): void {
    const motivo = this.motivo.trim();
    if (!motivo) {
      this.faltou.set(true);
      return;
    }
    this.ref.close(motivo);
  }
}
