import { DIALOG_DATA, DialogRef } from '@angular/cdk/dialog';
import { Component, computed, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';

import { paraApi } from '../../../contracts/financeiro/financeiro.contracts';
import { TIPOS_NOTA, TipoNota } from '../../../contracts/financeiro/licitacao.contracts';
import { LicitacaoFinanceiroService } from '../../../services/financeiro/licitacao-financeiro.service';
import { ModalShellComponent } from '../../../shared/overlay/modal-shell/modal-shell.component';
import { ButtonComponent } from '../../../shared/ui/button/button.component';
import { DatePickerComponent } from '../../../shared/ui/date-picker/date-picker.component';
import { InputNumberComponent } from '../../../shared/ui/input-number/input-number.component';
import { InputTextComponent } from '../../../shared/ui/input-text/input-text.component';
import { RadioGroupComponent } from '../../../shared/ui/radio-group/radio-group.component';
import { SelectComponent } from '../../../shared/ui/select/select.component';
import { mensagemDeErro } from '../modais/conta-modal.component';

export interface NotaModalDados {
  readonly empenho: number;
  /** Nula: nota do fornecedor que ainda não tem entrega (cria a prevista). */
  readonly entrega: number | null;
  readonly tipo: TipoNota;
}

/** Lança uma nota pelo XML (NF-e/CT-e) ou digitada, com o PDF opcional.
 * O backend recusa nota repetida e nota de outra empresa. Fecha com
 * `true` quando salvou. */
@Component({
  selector: 'app-nota-modal',
  imports: [
    ReactiveFormsModule,
    ModalShellComponent,
    ButtonComponent,
    DatePickerComponent,
    InputNumberComponent,
    InputTextComponent,
    RadioGroupComponent,
    SelectComponent,
  ],
  template: `
    <app-modal-shell titulo="Lançar nota fiscal" (fechar)="ref.close()">
      <form [formGroup]="form" (ngSubmit)="salvar()" novalidate>
        <app-select
          label="Que nota é?"
          [options]="tipos"
          [opcaoVazia]="false"
          formControlName="tipo"
        />
        <app-radio-group label="Como?" [options]="formas" formControlName="forma" />
        @if (forma() === 'xml') {
          <label class="campo">
            Arquivo XML *
            <input type="file" accept=".xml" (change)="escolher($event)" />
          </label>
          <p class="ajuda">Número, valor, emitente e vencimentos saem do XML.</p>
        } @else {
          <div class="linha">
            <app-input-text label="Número *" formControlName="numero" />
            <app-input-text label="Série" formControlName="serie" />
          </div>
          <div class="linha">
            <app-input-text label="CNPJ do emitente *" formControlName="emitente_cnpj" />
            <app-input-text label="Nome do emitente" formControlName="emitente_nome" />
          </div>
          <div class="linha">
            <app-input-number label="Valor *" prefixo="R$" formControlName="valor" />
            <app-date-picker label="Emissão *" formControlName="emissao" />
            <app-date-picker label="Vencimento" formControlName="vencimento" />
          </div>
          <p class="ajuda">
            Sem vencimento: usa a condição de pagamento do fornecedor; sem ela, fica "data a
            confirmar".
          </p>
          <label class="campo">
            PDF da nota (opcional)
            <input type="file" accept=".pdf" (change)="escolher($event)" />
          </label>
        }
        @if (erro(); as m) {
          <p class="erro">{{ m }}</p>
        }
      </form>
      <app-button modalFooter variant="ghost" (click)="ref.close()">Cancelar</app-button>
      <app-button modalFooter [disabled]="salvando()" (click)="salvar()">Lançar</app-button>
    </app-modal-shell>
  `,
  styleUrl: '../modais/modais.scss',
})
export class NotaModalComponent {
  protected readonly ref = inject(DialogRef<boolean>);
  protected readonly dados = inject<NotaModalDados>(DIALOG_DATA);
  private readonly service = inject(LicitacaoFinanceiroService);
  protected readonly salvando = signal(false);
  protected readonly erro = signal<string | null>(null);
  protected readonly tipos = TIPOS_NOTA;
  protected readonly formas = [
    { value: 'xml', label: 'Enviar o XML' },
    { value: 'digitada', label: 'Digitar' },
  ];
  private arquivo: File | null = null;

  protected readonly form = inject(FormBuilder).nonNullable.group({
    tipo: [this.dados.tipo as string],
    forma: ['xml'],
    numero: ['', Validators.required],
    serie: [''],
    emitente_cnpj: ['', Validators.required],
    emitente_nome: [''],
    valor: [null as number | null, Validators.required],
    emissao: ['', Validators.required],
    vencimento: ['' as string | null],
  });
  private readonly valores = toSignal(this.form.valueChanges, {
    initialValue: this.form.getRawValue(),
  });
  protected readonly forma = computed(() => this.valores().forma);

  protected escolher(evento: Event): void {
    this.arquivo = (evento.target as HTMLInputElement).files?.[0] ?? null;
  }

  protected salvar(): void {
    const v = this.form.getRawValue();
    const xml = v.forma === 'xml';
    if (xml && !this.arquivo) {
      this.erro.set('Escolha o arquivo XML.');
      return;
    }
    if (!xml && (!v.numero || !v.emitente_cnpj || !v.valor || !v.emissao)) {
      this.erro.set('Preencha número, CNPJ do emitente, valor e emissão.');
      return;
    }
    const digitada = xml
      ? null
      : {
          numero: v.numero,
          serie: v.serie,
          emitente_cnpj: v.emitente_cnpj,
          emitente_nome: v.emitente_nome,
          valor: paraApi(v.valor),
          emissao: v.emissao,
          vencimento: v.vencimento || null,
        };
    this.salvando.set(true);
    this.service
      .lancarNota(
        this.dados.empenho,
        v.tipo as TipoNota,
        this.dados.entrega,
        this.arquivo,
        digitada,
      )
      .subscribe({
        next: () => this.ref.close(true),
        error: (e) => {
          this.salvando.set(false);
          this.erro.set(mensagemDeErro(e));
        },
      });
  }
}
