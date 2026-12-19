import { DIALOG_DATA, DialogRef } from '@angular/cdk/dialog';
import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { ItemDaCotacao, ItemEntregue } from '../../../contracts/financeiro/gestao.contracts';
import { ModalShellComponent } from '../../../shared/overlay/modal-shell/modal-shell.component';
import { ButtonComponent } from '../../../shared/ui/button/button.component';
import { DatePickerComponent } from '../../../shared/ui/date-picker/date-picker.component';

export interface EntregueModalDados {
  readonly mensagem: string;
  readonly entregue_em: string | null;
  readonly nota_entregue_em: string | null;
  /** Os itens da cotação (Cotador). Vazio: a licitação não tem cotação. */
  readonly itens: readonly ItemDaCotacao[];
  /** O que já foi informado, para editar. */
  readonly entregues: readonly ItemEntregue[];
}

export interface EntregueModalResultado {
  readonly entregue_em: string;
  readonly nota_entregue_em: string | null;
  readonly itens: ItemEntregue[];
}

/** "A mercadoria foi entregue": as datas e quanto de cada item do Cotador
 * foi entregue. As quantidades dão os tributos reais item a item na tela de
 * lucro (GEN-112, decisão da operação de 19/12/2026). */
@Component({
  selector: 'app-entregue-modal',
  imports: [FormsModule, ModalShellComponent, ButtonComponent, DatePickerComponent],
  template: `
    <app-modal-shell titulo="A mercadoria foi entregue" (fechar)="ref.close()">
      <div class="form">
        <p class="resumo">{{ dados.mensagem }}</p>
        <app-date-picker label="Entregue em *" [(ngModel)]="entregueEm" />
        <app-date-picker label="Nota entregue ao órgão em" [(ngModel)]="notaEm" />
        <p class="ajuda">
          Em branco: a mesma data da entrega. A previsão de recebimento conta daqui.
        </p>
        @if (dados.itens.length) {
          <fieldset class="itens">
            <legend>Quanto de cada item foi entregue?</legend>
            @for (item of dados.itens; track item.id) {
              <label class="campo">
                {{ item.descricao || 'Item sem descrição' }}
                <span class="muted">(cotado: {{ +item.quantidade }})</span>
                <input
                  class="texto"
                  inputmode="decimal"
                  [value]="quantidades[item.id] ?? ''"
                  (input)="quantidades[item.id] = $any($event.target).value"
                  placeholder="0"
                />
              </label>
            }
            <p class="ajuda">Deixe em branco o que não foi entregue agora.</p>
          </fieldset>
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
export class EntregueModalComponent {
  protected readonly ref = inject(DialogRef<EntregueModalResultado>);
  protected readonly dados = inject<EntregueModalDados>(DIALOG_DATA);
  protected entregueEm: string | null = this.dados.entregue_em;
  protected notaEm: string | null = this.dados.nota_entregue_em;
  protected readonly quantidades: Record<number, string> = Object.fromEntries(
    this.dados.entregues.map((e) => [e.item, e.quantidade]),
  );
  protected readonly faltou = signal<string | null>(null);

  protected confirmar(): void {
    if (!this.entregueEm) {
      this.faltou.set('Escolha a data da entrega.');
      return;
    }
    const itens: ItemEntregue[] = [];
    for (const item of this.dados.itens) {
      const texto = (this.quantidades[item.id] ?? '').trim().replace(',', '.');
      if (!texto) continue;
      const numero = Number(texto);
      if (!Number.isFinite(numero) || numero <= 0) {
        this.faltou.set(`Quantidade inválida em "${item.descricao}".`);
        return;
      }
      itens.push({ item: item.id, quantidade: String(numero) });
    }
    this.ref.close({ entregue_em: this.entregueEm, nota_entregue_em: this.notaEm || null, itens });
  }
}
