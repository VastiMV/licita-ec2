import { DIALOG_DATA, DialogRef } from '@angular/cdk/dialog';
import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';

import { ContaBancaria, paraApi } from '../../../contracts/financeiro/financeiro.contracts';
import { FinanceiroService } from '../../../services/financeiro/financeiro.service';
import { ModalShellComponent } from '../../../shared/overlay/modal-shell/modal-shell.component';
import { ButtonComponent } from '../../../shared/ui/button/button.component';
import { DatePickerComponent } from '../../../shared/ui/date-picker/date-picker.component';
import { InputNumberComponent } from '../../../shared/ui/input-number/input-number.component';
import { InputTextComponent } from '../../../shared/ui/input-text/input-text.component';
import { SelectComponent, SelectOption } from '../../../shared/ui/select/select.component';
import { mensagemDeErro } from '../modais/conta-modal.component';

/** Dinheiro de uma conta bancária para outra. Não é entrada nem saída: o
 * total da empresa não muda. */
@Component({
  selector: 'app-transferencia-modal',
  imports: [
    ReactiveFormsModule,
    ModalShellComponent,
    ButtonComponent,
    InputTextComponent,
    InputNumberComponent,
    DatePickerComponent,
    SelectComponent,
  ],
  template: `
    <app-modal-shell titulo="Transferir entre contas" (fechar)="ref.close()">
      <form [formGroup]="form" (ngSubmit)="salvar()" novalidate>
        <div class="linha">
          <app-select
            label="Sai de *"
            placeholder="Escolha"
            [options]="opcoes"
            formControlName="origem"
          />
          <app-select
            label="Entra em *"
            placeholder="Escolha"
            [options]="opcoes"
            formControlName="destino"
          />
        </div>
        <div class="linha">
          <app-input-number label="Valor *" prefixo="R$" formControlName="valor" />
          <app-date-picker label="Data *" formControlName="data" />
        </div>
        <app-input-text label="Descrição" formControlName="descricao" />
        @if (erro(); as m) {
          <p class="erro">{{ m }}</p>
        }
      </form>
      <app-button modalFooter variant="ghost" (click)="ref.close()">Cancelar</app-button>
      <app-button modalFooter [disabled]="salvando()" (click)="salvar()">Transferir</app-button>
    </app-modal-shell>
  `,
  styleUrl: '../modais/modais.scss',
})
export class TransferenciaModalComponent {
  protected readonly ref = inject(DialogRef<boolean>);
  private readonly service = inject(FinanceiroService);
  protected readonly opcoes: readonly SelectOption[] = inject<readonly ContaBancaria[]>(
    DIALOG_DATA,
  ).map((c) => ({
    value: String(c.id),
    label: c.nome,
  }));
  protected readonly salvando = signal(false);
  protected readonly erro = signal<string | null>(null);

  protected readonly form = inject(FormBuilder).nonNullable.group({
    origem: ['', Validators.required],
    destino: ['', Validators.required],
    valor: [null as number | null, [Validators.required, Validators.min(0.01)]],
    data: ['', Validators.required],
    descricao: [''],
  });

  protected salvar(): void {
    this.form.markAllAsTouched();
    if (this.form.invalid) {
      this.erro.set('Preencha as duas contas, o valor e a data.');
      return;
    }
    const v = this.form.getRawValue();
    this.salvando.set(true);
    this.service
      .transferir({
        origem: Number(v.origem),
        destino: Number(v.destino),
        valor: paraApi(v.valor),
        data: v.data,
        descricao: v.descricao,
      })
      .subscribe({
        next: () => this.ref.close(true),
        error: (e) => {
          this.salvando.set(false);
          this.erro.set(mensagemDeErro(e));
        },
      });
  }
}
