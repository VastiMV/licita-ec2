import { DIALOG_DATA, DialogRef } from '@angular/cdk/dialog';
import { Component, inject, signal } from '@angular/core';

import { ModalShellComponent } from '../../../shared/overlay/modal-shell/modal-shell.component';
import { ButtonComponent } from '../../../shared/ui/button/button.component';
import { SelectComponent, SelectOption } from '../../../shared/ui/select/select.component';
import { FormsModule } from '@angular/forms';

export interface NomeModalDados {
  readonly titulo: string;
  readonly rotulo: string;
  readonly valor?: string;
  /** Escolha extra (ex.: o tipo de um grupo novo). */
  readonly opcoes?: readonly SelectOption[];
  readonly rotuloOpcao?: string;
}

export interface NomeModalResultado {
  readonly nome: string;
  readonly opcao: string;
}

/** Pede um nome (criar ou renomear categoria, grupo ou centro de custo). */
@Component({
  selector: 'app-nome-modal',
  imports: [FormsModule, ModalShellComponent, ButtonComponent, SelectComponent],
  template: `
    <app-modal-shell [titulo]="dados.titulo" (fechar)="ref.close()">
      <div class="form">
        <label class="campo">
          {{ dados.rotulo }} *
          <input class="texto" [value]="nome" (input)="nome = $any($event.target).value" />
        </label>
        @if (dados.opcoes) {
          <app-select
            [label]="dados.rotuloOpcao ?? ''"
            [options]="dados.opcoes"
            [opcaoVazia]="false"
            [(ngModel)]="opcao"
          />
        }
        @if (faltou()) {
          <p class="erro">Escreva o nome.</p>
        }
      </div>
      <app-button modalFooter variant="ghost" (click)="ref.close()">Voltar</app-button>
      <app-button modalFooter (click)="confirmar()">Salvar</app-button>
    </app-modal-shell>
  `,
  styleUrl: '../modais/modais.scss',
})
export class NomeModalComponent {
  protected readonly ref = inject(DialogRef<NomeModalResultado>);
  protected readonly dados = inject<NomeModalDados>(DIALOG_DATA);
  protected nome = this.dados.valor ?? '';
  protected opcao = this.dados.opcoes?.[0]?.value ?? '';
  protected readonly faltou = signal(false);

  protected confirmar(): void {
    const nome = this.nome.trim();
    if (!nome) {
      this.faltou.set(true);
      return;
    }
    this.ref.close({ nome, opcao: this.opcao });
  }
}
