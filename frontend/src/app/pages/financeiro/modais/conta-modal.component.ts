import { DIALOG_DATA, DialogRef } from '@angular/cdk/dialog';
import { Component, computed, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Observable } from 'rxjs';

import {
  Conta,
  Escopo,
  Frequencia,
  Natureza,
  paraApi,
} from '../../../contracts/financeiro/financeiro.contracts';
import { FinanceiroService } from '../../../services/financeiro/financeiro.service';
import { opcoesDeCategoria, opcoesDeCentro } from '../../../contracts/financeiro/gestao.contracts';
import { FornecedoresService } from '../../../services/fornecedores/fornecedores.service';
import { GestaoFinanceiroService } from '../../../services/financeiro/gestao-financeiro.service';
import { ModalShellComponent } from '../../../shared/overlay/modal-shell/modal-shell.component';
import { ButtonComponent } from '../../../shared/ui/button/button.component';
import { DatePickerComponent } from '../../../shared/ui/date-picker/date-picker.component';
import { InputNumberComponent } from '../../../shared/ui/input-number/input-number.component';
import { InputTextComponent } from '../../../shared/ui/input-text/input-text.component';
import {
  RadioGroupComponent,
  RadioOption,
} from '../../../shared/ui/radio-group/radio-group.component';
import { SelectComponent, SelectOption } from '../../../shared/ui/select/select.component';

export interface ContaModalDados {
  /** `null` = lançar; uma conta = editar. */
  readonly conta: Conta | null;
  readonly natureza: Natureza;
}

const FORMAS: readonly RadioOption[] = [
  { value: 'unica', label: 'Uma vez' },
  { value: 'parcelas', label: 'Parcelada' },
  { value: 'repete', label: 'Repete' },
];

const FREQUENCIAS: readonly SelectOption[] = [
  { value: 'semanal', label: 'Toda semana' },
  { value: 'mensal', label: 'Todo mês' },
  { value: 'anual', label: 'Todo ano' },
];

const FINS: readonly RadioOption[] = [
  { value: 'nunca', label: 'Sem fim' },
  { value: 'data', label: 'Até uma data' },
  { value: 'vezes', label: 'Número de vezes' },
];

const ESCOPOS: readonly RadioOption[] = [
  { value: 'esta', label: 'Só esta' },
  { value: 'proximas', label: 'Esta e as próximas' },
  { value: 'nao_pagas', label: 'Todas as não pagas' },
];

/** Lança ou edita uma conta. Repetir funciona como um evento de calendário
 * (ADR-008): toda semana, mês ou ano; sem fim, até uma data ou N vezes. */
@Component({
  selector: 'app-conta-modal',
  imports: [
    ReactiveFormsModule,
    ModalShellComponent,
    ButtonComponent,
    InputTextComponent,
    InputNumberComponent,
    DatePickerComponent,
    RadioGroupComponent,
    SelectComponent,
  ],
  templateUrl: './conta-modal.component.html',
  styleUrl: './modais.scss',
})
export class ContaModalComponent {
  private readonly ref = inject(DialogRef<boolean>);
  private readonly service = inject(FinanceiroService);
  private readonly dados = inject<ContaModalDados>(DIALOG_DATA);

  protected readonly conta = this.dados.conta;
  protected readonly natureza = this.conta?.natureza ?? this.dados.natureza;
  protected readonly formas = FORMAS;
  protected readonly frequencias = FREQUENCIAS;
  protected readonly fins = FINS;
  protected readonly escopos = ESCOPOS;
  protected readonly salvando = signal(false);
  protected readonly erro = signal<string | null>(null);
  /** Só a pagar (GEN-111): boleto e PIX comparam o favorecido com ele. */
  protected readonly fornecedores = signal<readonly SelectOption[]>([]);
  /** Plano de contas e centro de custo (GEN-112). Categoria obrigatória. */
  protected readonly categorias = signal<readonly SelectOption[]>([]);
  protected readonly centros = signal<readonly SelectOption[]>([]);

  protected readonly form = inject(FormBuilder).nonNullable.group({
    fornecedor: [this.conta?.fornecedor ? String(this.conta.fornecedor.id) : ''],
    categoria: [this.conta ? String(this.conta.categoria.id) : '', Validators.required],
    centro_custo: [this.conta ? String(this.conta.centro_custo.id) : ''],
    descricao: [this.conta?.descricao ?? '', Validators.required],
    valor: [
      this.conta ? Number(this.conta.valor) : (null as number | null),
      [Validators.required, Validators.min(0.01)],
    ],
    vencimento: [this.conta?.vencimento ?? ''],
    observacao: [this.conta?.observacao ?? ''],
    forma: ['unica'],
    parcelas: [2 as number | null],
    frequencia: ['mensal'],
    fim: ['nunca'],
    termina_em: [''],
    ocorrencias: [12 as number | null],
    escopo: ['esta'],
  });

  private readonly valores = toSignal(this.form.valueChanges, {
    initialValue: this.form.getRawValue(),
  });
  protected readonly forma = computed(() => this.valores().forma);
  protected readonly fim = computed(() => this.valores().fim);

  constructor() {
    const gestao = inject(GestaoFinanceiroService);
    gestao
      .categorias()
      .subscribe((g) =>
        this.categorias.set(opcoesDeCategoria(g, this.natureza, this.conta?.categoria.id ?? null)),
      );
    gestao
      .centros()
      .subscribe((c) => this.centros.set(opcoesDeCentro(c, this.conta?.centro_custo.id ?? null)));
    if (this.natureza !== 'pagar') return;
    inject(FornecedoresService)
      .opcoes()
      .subscribe((lista) =>
        this.fornecedores.set(lista.map((f) => ({ value: String(f.id), label: f.nome }))),
      );
  }

  protected get titulo(): string {
    const tipo = this.natureza === 'pagar' ? 'conta a pagar' : 'conta a receber';
    return this.conta ? `Editar ${tipo}` : `Lançar ${tipo}`;
  }

  protected campoInvalido(campo: 'descricao' | 'valor' | 'categoria'): string | null {
    const c = this.form.controls[campo];
    return c.touched && c.invalid ? 'Campo obrigatório.' : null;
  }

  protected salvar(): void {
    this.form.markAllAsTouched();
    if (this.form.invalid) return;
    const v = this.form.getRawValue();
    this.salvando.set(true);
    this.erro.set(null);

    const pedido: Observable<unknown> = this.conta
      ? this.service.editar(this.conta.id, {
          descricao: v.descricao,
          valor: paraApi(v.valor),
          vencimento: v.vencimento || null,
          observacao: v.observacao,
          escopo: v.escopo as Escopo,
          categoria: Number(v.categoria),
          centro_custo: v.centro_custo ? Number(v.centro_custo) : null,
          ...(this.natureza === 'pagar'
            ? { fornecedor: v.fornecedor ? Number(v.fornecedor) : null }
            : {}),
        })
      : this.service.lancar({
          natureza: this.natureza,
          descricao: v.descricao,
          valor: paraApi(v.valor),
          vencimento: v.vencimento || null,
          observacao: v.observacao,
          fornecedor: v.fornecedor ? Number(v.fornecedor) : null,
          categoria: Number(v.categoria),
          centro_custo: v.centro_custo ? Number(v.centro_custo) : null,
          parcelas: v.forma === 'parcelas' ? (v.parcelas ?? 1) : 1,
          repeticao:
            v.forma === 'repete'
              ? {
                  frequencia: v.frequencia as Frequencia,
                  termina_em: v.fim === 'data' ? v.termina_em || null : null,
                  ocorrencias: v.fim === 'vezes' ? v.ocorrencias : null,
                }
              : null,
        });

    pedido.subscribe({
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

/** O texto que o backend mandou (`detail` ou o primeiro erro de campo). */
export function mensagemDeErro(e: { error?: unknown }): string {
  const corpo = e?.error as Record<string, unknown> | undefined;
  if (corpo && typeof corpo === 'object') {
    if (typeof corpo['detail'] === 'string') return corpo['detail'];
    for (const [campo, valor] of Object.entries(corpo)) {
      const texto = Array.isArray(valor) ? valor[0] : valor;
      if (typeof texto === 'string') return `${campo}: ${texto}`;
    }
  }
  return 'Não foi possível salvar agora. Tente de novo.';
}
