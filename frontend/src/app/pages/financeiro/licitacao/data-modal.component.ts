import { DIALOG_DATA, DialogRef } from '@angular/cdk/dialog';
import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { ModalShellComponent } from '../../../shared/overlay/modal-shell/modal-shell.component';
import { ButtonComponent } from '../../../shared/ui/button/button.component';
import { DatePickerComponent } from '../../../shared/ui/date-picker/date-picker.component';

export interface DataModalDados {
  readonly titulo: string;
  readonly mensagem: string;
  readonly rotulo: string;
  readonly valor: string | null;
  /** Segunda data opcional (ex.: quando a nota foi entregue ao órgão). */
  readonly rotulo2?: string;
  readonly ajuda2?: string;
  /** Pede motivo (fica no histórico). */
  readonly comMotivo?: boolean;
  /** A data pode ficar vazia ("a confirmar"). */
  readonly podeVazia?: boolean;
}

export interface DataModalResultado {
  readonly data: string | null;
  readonly data2: string | null;
  readonly motivo: string;
}

/** Pede uma data (e, se for o caso, outra data ou o motivo). Fecha com as
 * respostas, ou `undefined` se a pessoa desistiu. */
@Component({
  selector: 'app-data-modal',
  imports: [FormsModule, ModalShellComponent, ButtonComponent, DatePickerComponent],
  template: `
    <app-modal-shell [titulo]="dados.titulo" (fechar)="ref.close()">
      <div class="form">
        <p class="resumo">{{ dados.mensagem }}</p>
        <app-date-picker [label]="dados.rotulo" [(ngModel)]="data" />
        @if (dados.rotulo2) {
          <app-date-picker [label]="dados.rotulo2" [(ngModel)]="data2" />
          @if (dados.ajuda2) {
            <p class="ajuda">{{ dados.ajuda2 }}</p>
          }
        }
        @if (dados.comMotivo) {
          <label class="campo">
            Motivo *
            <textarea
              (input)="motivo = $any($event.target).value"
              placeholder="Por que a data mudou?"
            ></textarea>
          </label>
        }
        @if (faltou(); as m) {
          <p class="erro">{{ m }}</p>
        }
      </div>
      <app-button modalFooter variant="ghost" (click)="ref.close()">Voltar</app-button>
      <app-button modalFooter (click)="confirmar()">Salvar</app-button>
    </app-modal-shell>
  `,
  styleUrl: '../modais/modais.scss',
})
export class DataModalComponent {
  protected readonly ref = inject(DialogRef<DataModalResultado>);
  protected readonly dados = inject<DataModalDados>(DIALOG_DATA);
  protected data: string | null = this.dados.valor;
  protected data2: string | null = null;
  protected motivo = '';
  protected readonly faltou = signal<string | null>(null);

  protected confirmar(): void {
    if (!this.data && !this.dados.podeVazia) {
      this.faltou.set('Escolha a data.');
      return;
    }
    if (this.dados.comMotivo && !this.motivo.trim()) {
      this.faltou.set('Escreva o motivo.');
      return;
    }
    this.ref.close({
      data: this.data || null,
      data2: this.data2 || null,
      motivo: this.motivo.trim(),
    });
  }
}
