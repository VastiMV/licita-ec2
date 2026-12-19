import { DIALOG_DATA, DialogRef } from '@angular/cdk/dialog';
import { Component, computed, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';

import {
  BoletoLido,
  Conferencia,
  Conta,
  ContaBancaria,
  FORMAS_PAGAMENTO,
  FormaPagamento,
  dataBr,
  paraApi,
  reais,
} from '../../../contracts/financeiro/financeiro.contracts';
import { FinanceiroService } from '../../../services/financeiro/financeiro.service';
import { ModalShellComponent } from '../../../shared/overlay/modal-shell/modal-shell.component';
import { ButtonComponent } from '../../../shared/ui/button/button.component';
import { DatePickerComponent } from '../../../shared/ui/date-picker/date-picker.component';
import { InputNumberComponent } from '../../../shared/ui/input-number/input-number.component';
import { RadioGroupComponent } from '../../../shared/ui/radio-group/radio-group.component';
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
 * bancária é obrigatória: é ela que mostra de onde saiu o dinheiro.
 *
 * Conta a pagar por boleto ou PIX passa pela conferência (GEN-111): a
 * pessoa digita o favorecido que o banco mostrou e o Licita compara com o
 * cadastro do fornecedor. Diferente: bloqueia ("não pague"). Boleto com
 * valor, vencimento ou banco diferentes só segue com motivo. */
@Component({
  selector: 'app-baixa-modal',
  imports: [
    ReactiveFormsModule,
    ModalShellComponent,
    ButtonComponent,
    DatePickerComponent,
    InputNumberComponent,
    RadioGroupComponent,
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
  protected readonly dataBr = dataBr;
  protected readonly ePagar = this.conta.natureza === 'pagar';
  protected readonly formas = FORMAS_PAGAMENTO;

  // Conferência (boleto e PIX). Campos soltos: mudar qualquer um apaga a
  // conferência feita, que vale só para o que foi conferido.
  protected linha = '';
  protected favorecidoNome = '';
  protected favorecidoDocumento = '';
  protected motivo = '';
  protected readonly leitura = signal<BoletoLido | null>(null);
  protected readonly conferencia = signal<Conferencia | null>(null);
  protected readonly conferindo = signal(false);

  protected readonly form = inject(FormBuilder).nonNullable.group({
    forma: [(this.ePagar ? '' : 'outro') as FormaPagamento | ''],
    conta_bancaria: ['', Validators.required],
    data: [hojeIso(), Validators.required],
    valor: [
      Number(this.conta.em_aberto) as number | null,
      [Validators.required, Validators.min(0.01)],
    ],
    juros: [null as number | null],
    multa: [null as number | null],
    desconto: [null as number | null],
    valor_retido: [null as number | null],
  });

  private readonly v = toSignal(this.form.valueChanges, { initialValue: this.form.getRawValue() });
  protected readonly forma = computed(() => this.v().forma);
  protected readonly conferida = computed(
    () => this.forma() === 'boleto' || this.forma() === 'pix',
  );
  protected readonly concessionaria = computed(() => this.leitura()?.tipo === 'concessionaria');
  protected readonly semFornecedor = computed(
    () => this.conferida() && !this.conta.fornecedor && !this.concessionaria(),
  );
  /** Pagar só com a forma escolhida e, em boleto e PIX, a conferência liberada. */
  protected readonly podePagar = computed(
    () =>
      !this.ePagar ||
      (!!this.forma() && (!this.conferida() || this.conferencia()?.resultado === 'liberada')),
  );
  protected readonly movimento = computed(() => {
    const v = this.v();
    return (v.valor ?? 0) + (v.juros ?? 0) + (v.multa ?? 0) - (v.desconto ?? 0);
  });

  constructor() {
    this.form.controls.forma.valueChanges.subscribe(() => {
      this.leitura.set(null);
      this.esquecer();
    });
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

  protected mudou(campo: 'linha' | 'favorecidoNome' | 'favorecidoDocumento', evento: Event): void {
    this[campo] = (evento.target as HTMLInputElement).value;
    if (campo === 'linha') this.leitura.set(null);
    this.esquecer();
  }

  protected mudouMotivo(evento: Event): void {
    this.motivo = (evento.target as HTMLTextAreaElement).value;
  }

  protected lerBoleto(): void {
    this.erro.set(null);
    this.service.lerBoleto(this.linha).subscribe({
      next: (b) => this.leitura.set(b),
      error: (e) => this.erro.set(mensagemDeErro(e)),
    });
  }

  protected conferir(): void {
    const forma = this.forma();
    if (forma !== 'boleto' && forma !== 'pix') return;
    this.erro.set(null);
    this.conferindo.set(true);
    this.service
      .conferir(this.conta.id, {
        forma,
        linha: forma === 'boleto' ? this.linha : '',
        favorecido_nome: this.favorecidoNome,
        favorecido_documento: this.favorecidoDocumento,
        motivo: this.motivo,
      })
      .subscribe({
        next: (c) => {
          this.conferindo.set(false);
          this.conferencia.set(c);
        },
        error: (e) => {
          this.conferindo.set(false);
          this.erro.set(mensagemDeErro(e));
        },
      });
  }

  private esquecer(): void {
    this.conferencia.set(null);
  }

  protected salvar(): void {
    this.form.markAllAsTouched();
    if (this.form.invalid || !this.podePagar()) return;
    const v = this.form.getRawValue();
    this.salvando.set(true);
    this.erro.set(null);
    this.service
      .baixar(this.conta.id, {
        conta_bancaria: Number(v.conta_bancaria),
        forma: this.ePagar ? v.forma : '',
        conferencia: this.conferida() ? (this.conferencia()?.id ?? null) : null,
        data: v.data,
        valor: paraApi(v.valor),
        juros: paraApi(v.juros),
        multa: paraApi(v.multa),
        desconto: paraApi(v.desconto),
        valor_retido: this.ePagar ? '0.00' : paraApi(v.valor_retido),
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
