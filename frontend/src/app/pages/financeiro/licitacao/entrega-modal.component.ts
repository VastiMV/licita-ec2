import { DIALOG_DATA, DialogRef } from '@angular/cdk/dialog';
import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';

import { Caminho } from '../../../contracts/financeiro/licitacao.contracts';
import { LicitacaoFinanceiroService } from '../../../services/financeiro/licitacao-financeiro.service';
import { ModalShellComponent } from '../../../shared/overlay/modal-shell/modal-shell.component';
import { ButtonComponent } from '../../../shared/ui/button/button.component';
import { DatePickerComponent } from '../../../shared/ui/date-picker/date-picker.component';
import { InputTextComponent } from '../../../shared/ui/input-text/input-text.component';
import { RadioGroupComponent } from '../../../shared/ui/radio-group/radio-group.component';
import { mensagemDeErro } from '../modais/conta-modal.component';

export interface EntregaModalDados {
  readonly empenho: number;
  readonly numero: string;
}

/** Nova entrega prevista de um empenho. A data prevista pode ficar em
 * branco ("a confirmar"). Fecha com `true` quando salvou. */
@Component({
  selector: 'app-entrega-modal',
  imports: [
    ReactiveFormsModule,
    ModalShellComponent,
    ButtonComponent,
    DatePickerComponent,
    InputTextComponent,
    RadioGroupComponent,
  ],
  template: `
    <app-modal-shell titulo="Nova entrega" (fechar)="ref.close()">
      <form [formGroup]="form" (ngSubmit)="salvar()" novalidate>
        <p class="resumo">Empenho {{ dados.numero }}</p>
        <app-date-picker label="Entrega prevista para" formControlName="previsto_para" />
        <app-radio-group
          label="Caminho da mercadoria"
          [options]="caminhos"
          formControlName="caminho"
        />
        <p class="ajuda">
          Triangulação: o fornecedor manda direto para o órgão. Pede 4 notas: fornecedor, remessa,
          venda e frete.
        </p>
        <app-input-text label="Observação" formControlName="observacao" />
        @if (erro(); as m) {
          <p class="erro">{{ m }}</p>
        }
      </form>
      <app-button modalFooter variant="ghost" (click)="ref.close()">Cancelar</app-button>
      <app-button modalFooter [disabled]="salvando()" (click)="salvar()">Salvar</app-button>
    </app-modal-shell>
  `,
  styleUrl: '../modais/modais.scss',
})
export class EntregaModalComponent {
  protected readonly ref = inject(DialogRef<boolean>);
  protected readonly dados = inject<EntregaModalDados>(DIALOG_DATA);
  private readonly service = inject(LicitacaoFinanceiroService);
  protected readonly salvando = signal(false);
  protected readonly erro = signal<string | null>(null);
  protected readonly caminhos = [
    { value: 'normal', label: 'Normal (passa pela empresa)' },
    { value: 'triangulacao', label: 'Triangulação' },
  ];

  protected readonly form = inject(FormBuilder).nonNullable.group({
    previsto_para: ['' as string | null],
    caminho: ['normal' as Caminho],
    observacao: [''],
  });

  protected salvar(): void {
    const v = this.form.getRawValue();
    this.salvando.set(true);
    this.service
      .novaEntrega(this.dados.empenho, { ...v, previsto_para: v.previsto_para || null })
      .subscribe({
        next: () => this.ref.close(true),
        error: (e) => {
          this.salvando.set(false);
          this.erro.set(mensagemDeErro(e));
        },
      });
  }
}
