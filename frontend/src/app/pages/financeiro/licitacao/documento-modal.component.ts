import { DIALOG_DATA, DialogRef } from '@angular/cdk/dialog';
import { Component, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';

import { paraApi } from '../../../contracts/financeiro/financeiro.contracts';
import {
  TIPOS_DOCUMENTO,
  TipoDocumentoFinanceiro,
} from '../../../contracts/licitacoes/documento-financeiro.contracts';
import { DocumentosFinanceirosService } from '../../../services/licitacoes/documentos-financeiros.service';
import { ModalShellComponent } from '../../../shared/overlay/modal-shell/modal-shell.component';
import { ButtonComponent } from '../../../shared/ui/button/button.component';
import { DatePickerComponent } from '../../../shared/ui/date-picker/date-picker.component';
import { InputNumberComponent } from '../../../shared/ui/input-number/input-number.component';
import { InputTextComponent } from '../../../shared/ui/input-text/input-text.component';
import { SelectComponent } from '../../../shared/ui/select/select.component';
import { mensagemDeErro } from '../modais/conta-modal.component';

export interface DocumentoModalDados {
  /** A licitação (id da salva). */
  readonly salva: number;
}

/** Lançar à mão um documento financeiro (GEN-98): o que o Portal não traz,
 * como contrato, OF e empenho de estado ou prefeitura. Fecha com `true`
 * quando salvou. */
@Component({
  selector: 'app-documento-modal',
  imports: [
    ReactiveFormsModule,
    ModalShellComponent,
    ButtonComponent,
    DatePickerComponent,
    InputNumberComponent,
    InputTextComponent,
    SelectComponent,
  ],
  template: `
    <app-modal-shell titulo="Lançar documento" (fechar)="ref.close()">
      <form [formGroup]="form" (ngSubmit)="salvar()" novalidate>
        <app-select label="Tipo" [options]="tipos" [opcaoVazia]="false" formControlName="tipo" />
        <app-input-text label="Número" formControlName="numero" />
        <app-date-picker label="Data" formControlName="data" />
        <app-input-number label="Valor" prefixo="R$" formControlName="valor" />
        @if (temVigencia()) {
          <app-date-picker label="Vigente até" formControlName="vigente_ate" />
        }
        <app-input-text label="Item (opcional)" formControlName="item_numero" />
        <p class="ajuda">Sem item, o documento vale para a compra inteira.</p>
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
export class DocumentoModalComponent {
  protected readonly ref = inject(DialogRef<boolean>);
  protected readonly dados = inject<DocumentoModalDados>(DIALOG_DATA);
  private readonly service = inject(DocumentosFinanceirosService);
  protected readonly salvando = signal(false);
  protected readonly erro = signal<string | null>(null);
  protected readonly tipos = TIPOS_DOCUMENTO;

  protected readonly form = inject(FormBuilder).nonNullable.group({
    tipo: ['empenho' as TipoDocumentoFinanceiro],
    numero: [''],
    data: ['' as string | null],
    valor: [null as number | null],
    vigente_ate: ['' as string | null],
    item_numero: [''],
  });

  private readonly tipo = toSignal(this.form.controls.tipo.valueChanges, {
    initialValue: this.form.controls.tipo.value,
  });
  /** Só contrato e ata têm vigência. */
  protected temVigencia(): boolean {
    return this.tipo() === 'contrato' || this.tipo() === 'ata';
  }

  protected salvar(): void {
    const v = this.form.getRawValue();
    this.salvando.set(true);
    this.erro.set(null);
    this.service
      .lancar(this.dados.salva, {
        tipo: v.tipo,
        numero: v.numero.trim(),
        data: v.data || null,
        valor: v.valor === null ? null : paraApi(v.valor),
        vigente_ate: this.temVigencia() ? v.vigente_ate || null : null,
        item_numero: v.item_numero.trim(),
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
