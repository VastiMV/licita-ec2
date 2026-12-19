import { DIALOG_DATA, DialogRef } from '@angular/cdk/dialog';
import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { ModalShellComponent } from '../../../shared/overlay/modal-shell/modal-shell.component';
import { ButtonComponent } from '../../../shared/ui/button/button.component';
import { RadioGroupComponent } from '../../../shared/ui/radio-group/radio-group.component';
import { SelectComponent, SelectOption } from '../../../shared/ui/select/select.component';

export interface ApagarModalDados {
  /** "a categoria" ou "o centro de custo". */
  readonly oque: string;
  readonly nome: string;
  readonly contas: number;
  /** Para onde as contas podem ir (já sem o que vai ser apagado). */
  readonly destinos: readonly SelectOption[];
}

export type ApagarModalResultado =
  { readonly acao: 'mover'; readonly destino: number } | { readonly acao: 'desativar' };

/** Critério 8 da spec financeiro-gestao: com contas, não se apaga direto.
 * "Mover e apagar" leva as contas para outro; "Desativar" tira das escolhas
 * novas e deixa as contas antigas como estão. */
@Component({
  selector: 'app-apagar-modal',
  imports: [
    FormsModule,
    ModalShellComponent,
    ButtonComponent,
    RadioGroupComponent,
    SelectComponent,
  ],
  template: `
    <app-modal-shell [titulo]="'Apagar ' + dados.oque" (fechar)="ref.close()">
      <div class="form">
        <p class="resumo">
          "{{ dados.nome }}" tem <strong>{{ dados.contas }} conta(s)</strong>. Escolha o que fazer:
        </p>
        <app-radio-group label="O que fazer?" [options]="acoes" [(ngModel)]="acao" />
        @if (acao === 'mover') {
          <app-select
            label="Mover as contas para *"
            placeholder="Escolha"
            [options]="dados.destinos"
            [(ngModel)]="destino"
          />
          <p class="ajuda">Cada conta movida guarda no histórico de onde veio.</p>
        } @else {
          <p class="ajuda">
            Some das escolhas de contas novas. As contas antigas continuam como estão.
          </p>
        }
        @if (faltou()) {
          <p class="erro">Escolha para onde vão as contas.</p>
        }
      </div>
      <app-button modalFooter variant="ghost" (click)="ref.close()">Voltar</app-button>
      <app-button modalFooter variant="danger" (click)="confirmar()">{{
        acao === 'mover' ? 'Mover e apagar' : 'Desativar'
      }}</app-button>
    </app-modal-shell>
  `,
  styleUrl: '../modais/modais.scss',
})
export class ApagarModalComponent {
  protected readonly ref = inject(DialogRef<ApagarModalResultado>);
  protected readonly dados = inject<ApagarModalDados>(DIALOG_DATA);
  protected readonly acoes: readonly SelectOption[] = [
    { value: 'mover', label: 'Mover as contas e apagar' },
    { value: 'desativar', label: 'Desativar (não apaga)' },
  ];
  protected acao: 'mover' | 'desativar' = 'mover';
  protected destino = '';
  protected readonly faltou = signal(false);

  protected confirmar(): void {
    if (this.acao === 'desativar') {
      this.ref.close({ acao: 'desativar' });
      return;
    }
    if (!this.destino) {
      this.faltou.set(true);
      return;
    }
    this.ref.close({ acao: 'mover', destino: Number(this.destino) });
  }
}
