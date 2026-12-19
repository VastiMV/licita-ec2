import { DIALOG_DATA, DialogRef } from '@angular/cdk/dialog';
import { Component, computed, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';

import {
  Conta,
  ContaBancaria,
  paraApi,
  reais,
} from '../../../contracts/financeiro/financeiro.contracts';
import { FinanceiroService } from '../../../services/financeiro/financeiro.service';
import { ModalShellComponent } from '../../../shared/overlay/modal-shell/modal-shell.component';
import { ButtonComponent } from '../../../shared/ui/button/button.component';
import { DatePickerComponent } from '../../../shared/ui/date-picker/date-picker.component';
import { InputNumberComponent } from '../../../shared/ui/input-number/input-number.component';
import { SelectComponent, SelectOption } from '../../../shared/ui/select/select.component';
import { mensagemDeErro } from './conta-modal.component';

export interface BaixaModalDados {
  readonly conta: Conta;
}

function hojeIso(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

/** Registra um pagamento (ou recebimento), total ou parcial. A conta
 * bancária é obrigatória: é ela que mostra de onde saiu o dinheiro. */
@Component({
  selector: 'app-baixa-modal',
  imports: [
    ReactiveFormsModule,
    ModalShellComponent,
    ButtonComponent,
    DatePickerComponent,
    InputNumberComponent,
    SelectComponent,
  ],
  templateUrl: './baixa-modal.component.html',
  styleUrl: './modais.scss',
})
export class BaixaModalComponent {
  private readonly ref = inject(DialogRef<boolean>);
  private readonly service = inject(FinanceiroService);
  protected readonly conta = inject<BaixaModalDados>(DIALOG_DATA).conta;
  protected readonly reais = reais;
  protected readonly bancos = signal<readonly SelectOption[]>([]);
  protected readonly salvando = signal(false);
  protected readonly erro = signal<string | null>(null);
  protected readonly verbo = this.conta.natureza === 'pagar' ? 'Pagar' : 'Receber';

  protected readonly form = inject(FormBuilder).nonNullable.group({
    conta_bancaria: ['', Validators.required],
    data: [hojeIso(), Validators.required],
    valor: [
      Number(this.conta.em_aberto) as number | null,
      [Validators.required, Validators.min(0.01)],
    ],
    juros: [null as number | null],
    multa: [null as number | null],
    desconto: [null as number | null],
  });

  private readonly v = toSignal(this.form.valueChanges, { initialValue: this.form.getRawValue() });
  protected readonly movimento = computed(() => {
    const v = this.v();
    return (v.valor ?? 0) + (v.juros ?? 0) + (v.multa ?? 0) - (v.desconto ?? 0);
  });

  constructor() {
    this.service.contasBancarias(true).subscribe((lista: readonly ContaBancaria[]) => {
      this.bancos.set(
        lista.map((c) => ({
          value: String(c.id),
          label: `${c.nome} (saldo ${reais(c.saldo_atual)})`,
        })),
      );
      if (lista.length === 1) this.form.controls.conta_bancaria.setValue(String(lista[0].id));
    });
  }

  protected campo(nome: 'conta_bancaria' | 'data' | 'valor'): string | null {
    const c = this.form.controls[nome];
    return c.touched && c.invalid ? 'Campo obrigatório.' : null;
  }

  protected salvar(): void {
    this.form.markAllAsTouched();
    if (this.form.invalid) return;
    const v = this.form.getRawValue();
    this.salvando.set(true);
    this.erro.set(null);
    this.service
      .baixar(this.conta.id, {
        conta_bancaria: Number(v.conta_bancaria),
        data: v.data,
        valor: paraApi(v.valor),
        juros: paraApi(v.juros),
        multa: paraApi(v.multa),
        desconto: paraApi(v.desconto),
      })
      .subscribe({
        next: () => this.ref.close(true),
        error: (e) => {
          this.salvando.set(false);
          this.erro.set(mensagemDeErro(e));
        },
      });
  }

  protected fechar(): void {
    this.ref.close();
  }
}
