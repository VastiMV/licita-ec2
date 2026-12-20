import { DIALOG_DATA, DialogRef } from '@angular/cdk/dialog';
import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Observable } from 'rxjs';

import { ContaBancaria, paraApi } from '../../../contracts/financeiro/financeiro.contracts';
import { FinanceiroService } from '../../../services/financeiro/financeiro.service';
import { ModalShellComponent } from '../../../shared/overlay/modal-shell/modal-shell.component';
import { ButtonComponent } from '../../../shared/ui/button/button.component';
import { DatePickerComponent } from '../../../shared/ui/date-picker/date-picker.component';
import { InputNumberComponent } from '../../../shared/ui/input-number/input-number.component';
import { CheckboxComponent } from '../../../shared/ui/checkbox/checkbox.component';
import { InputTextComponent } from '../../../shared/ui/input-text/input-text.component';
import { mensagemDeErro } from '../modais/conta-modal.component';

/** Cadastra ou edita uma conta bancária (ou o caixa). Com movimento, o
 * saldo inicial fica travado: mudar reescreveria o passado. */
@Component({
  selector: 'app-banco-modal',
  imports: [
    ReactiveFormsModule,
    ModalShellComponent,
    ButtonComponent,
    InputTextComponent,
    InputNumberComponent,
    DatePickerComponent,
    CheckboxComponent,
  ],
  template: `
    <app-modal-shell
      [titulo]="banco ? 'Editar conta bancária' : 'Nova conta bancária'"
      (fechar)="ref.close()"
    >
      <form [formGroup]="form" (ngSubmit)="salvar()" novalidate>
        <app-input-text
          label="Nome *"
          formControlName="nome"
          placeholder="Ex.: Banco X — conta PJ, Caixa"
        />
        <div class="linha">
          <app-input-number label="Saldo inicial" prefixo="R$" formControlName="saldo_inicial" />
          <app-date-picker label="Saldo em *" formControlName="data_saldo_inicial" />
        </div>
        @if (banco?.tem_movimento) {
          <p class="ajuda">Esta conta já tem movimento: o saldo inicial não muda.</p>
        } @else {
          <p class="ajuda">Use o saldo do extrato no dia em que começar a usar o financeiro.</p>
        }
        <app-input-text
          label="Número da conta"
          formControlName="numero_conta"
          placeholder="Como aparece no extrato OFX"
        />
        <p class="ajuda">
          Usado para reconhecer o extrato do banco na conciliação. Copie do arquivo OFX (o Licita
          guarda só os números).
        </p>
        <app-checkbox label="Recebe os pagamentos dos órgãos" formControlName="recebe_dos_orgaos" />
        <p class="ajuda">
          O pagamento que chega do Portal da Transparência baixa sozinho nesta conta. Só uma conta
          pode ter esta marca.
        </p>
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
export class BancoModalComponent {
  protected readonly ref = inject(DialogRef<boolean>);
  private readonly service = inject(FinanceiroService);
  protected readonly banco = inject<ContaBancaria | null>(DIALOG_DATA);
  protected readonly salvando = signal(false);
  protected readonly erro = signal<string | null>(null);

  protected readonly form = inject(FormBuilder).nonNullable.group({
    nome: [this.banco?.nome ?? '', Validators.required],
    saldo_inicial: [
      {
        value: Number(this.banco?.saldo_inicial ?? 0) as number | null,
        disabled: !!this.banco?.tem_movimento,
      },
    ],
    data_saldo_inicial: [
      { value: this.banco?.data_saldo_inicial ?? '', disabled: !!this.banco?.tem_movimento },
      Validators.required,
    ],
    recebe_dos_orgaos: [this.banco?.recebe_dos_orgaos ?? false],
    numero_conta: [this.banco?.numero_conta ?? ''],
  });

  protected salvar(): void {
    this.form.markAllAsTouched();
    if (this.form.invalid) {
      this.erro.set('Preencha o nome e a data do saldo.');
      return;
    }
    const v = this.form.getRawValue();
    const dados = {
      nome: v.nome,
      saldo_inicial: paraApi(v.saldo_inicial),
      data_saldo_inicial: v.data_saldo_inicial,
      recebe_dos_orgaos: v.recebe_dos_orgaos,
      numero_conta: v.numero_conta,
    };
    this.salvando.set(true);
    const pedido: Observable<unknown> = this.banco
      ? this.service.editarContaBancaria(
          this.banco.id,
          this.banco.tem_movimento
            ? { nome: v.nome, recebe_dos_orgaos: v.recebe_dos_orgaos, numero_conta: v.numero_conta }
            : dados,
        )
      : this.service.criarContaBancaria(dados);
    pedido.subscribe({
      next: () => this.ref.close(true),
      error: (e) => {
        this.salvando.set(false);
        this.erro.set(mensagemDeErro(e));
      },
    });
  }
}
