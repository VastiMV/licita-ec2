import { DIALOG_DATA, DialogRef } from '@angular/cdk/dialog';
import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { dataBr, reais } from '../../../contracts/financeiro/financeiro.contracts';
import { opcoesDeCategoria, opcoesDeCentro } from '../../../contracts/financeiro/gestao.contracts';
import {
  CriarDoMovimentoRequest,
  MovimentoBanco,
} from '../../../contracts/financeiro/relatorios.contracts';
import { GestaoFinanceiroService } from '../../../services/financeiro/gestao-financeiro.service';
import { ModalShellComponent } from '../../../shared/overlay/modal-shell/modal-shell.component';
import { ButtonComponent } from '../../../shared/ui/button/button.component';
import { SelectComponent, SelectOption } from '../../../shared/ui/select/select.component';

/** Critério 5: movimento do banco sem conta no Licita vira conta já paga (ou
 * recebida) e conciliada. Pede a descrição, a categoria e o centro. */
@Component({
  selector: 'app-criar-do-movimento-modal',
  imports: [FormsModule, ModalShellComponent, ButtonComponent, SelectComponent],
  template: `
    <app-modal-shell titulo="Criar conta a partir do extrato" (fechar)="ref.close()">
      <div class="form">
        <p class="resumo">
          {{ dataBr(movimento.data) }} · {{ reais(absoluto) }} ·
          {{ entrada ? 'entrou no banco' : 'saiu do banco' }}
        </p>
        <label class="campo">
          Descrição
          <input
            class="texto"
            [value]="descricao"
            (input)="descricao = $any($event.target).value"
          />
        </label>
        <app-select
          label="Categoria *"
          [options]="categorias()"
          placeholder="Escolha"
          [error]="faltou() ? 'Escolha a categoria.' : null"
          [(ngModel)]="categoria"
        />
        <app-select
          label="Centro de custo"
          [options]="centros()"
          placeholder="Geral"
          [(ngModel)]="centro"
        />
        <p class="ajuda">
          A conta nasce {{ entrada ? 'recebida' : 'paga' }} nesta data e já fica conciliada.
        </p>
      </div>
      <app-button modalFooter variant="ghost" (click)="ref.close()">Cancelar</app-button>
      <app-button modalFooter (click)="confirmar()">Criar conta</app-button>
    </app-modal-shell>
  `,
  styleUrl: '../modais/modais.scss',
})
export class CriarDoMovimentoModalComponent {
  protected readonly ref = inject(DialogRef<CriarDoMovimentoRequest>);
  protected readonly movimento = inject<MovimentoBanco>(DIALOG_DATA);
  protected readonly reais = reais;
  protected readonly dataBr = dataBr;
  protected readonly entrada = Number(this.movimento.valor) > 0;
  protected readonly absoluto = Math.abs(Number(this.movimento.valor));
  protected readonly categorias = signal<readonly SelectOption[]>([]);
  protected readonly centros = signal<readonly SelectOption[]>([]);
  protected readonly faltou = signal(false);
  protected descricao = this.movimento.descricao;
  protected categoria = '';
  protected centro = '';

  constructor() {
    const gestao = inject(GestaoFinanceiroService);
    const natureza = this.entrada ? 'receber' : 'pagar';
    gestao.categorias().subscribe((g) => this.categorias.set(opcoesDeCategoria(g, natureza)));
    gestao.centros().subscribe((c) => this.centros.set(opcoesDeCentro(c)));
  }

  protected confirmar(): void {
    if (!this.categoria) {
      this.faltou.set(true);
      return;
    }
    this.ref.close({
      descricao: this.descricao.trim(),
      categoria: Number(this.categoria),
      centro_custo: this.centro ? Number(this.centro) : null,
    });
  }
}
