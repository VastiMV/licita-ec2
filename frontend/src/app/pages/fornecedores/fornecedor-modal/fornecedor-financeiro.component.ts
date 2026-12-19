import { Component, OnInit, inject, input, signal } from '@angular/core';

import { dataBr, reais } from '../../../contracts/financeiro/financeiro.contracts';
import { ResumoFornecedor } from '../../../contracts/financeiro/gestao.contracts';
import { GestaoFinanceiroService } from '../../../services/financeiro/gestao-financeiro.service';

/** O financeiro do fornecedor (GEN-112, critério 5): quanto falta pagar,
 * por vencimento, e o histórico de compras e pagamentos por licitação. */
@Component({
  selector: 'app-fornecedor-financeiro',
  template: `
    <section class="financeiro" aria-labelledby="titulo-fin-fornecedor">
      <h3 id="titulo-fin-fornecedor">Financeiro</h3>
      @if (resumo(); as r) {
        <p>
          Em aberto: <strong>{{ reais(r.em_aberto) }}</strong>
        </p>
        <ul class="faixas">
          @for (f of r.faixas; track f.chave) {
            <li [class.vazia]="!f.contas" [attr.data-faixa]="f.chave">
              <span>{{ f.rotulo }}</span>
              <strong>{{ reais(f.total) }}</strong>
            </li>
          }
        </ul>
        @for (h of r.historico; track h.licitacao) {
          <details class="historico">
            <summary>
              {{ h.rotulo }} · comprado {{ reais(h.comprado) }} · pago {{ reais(h.pago) }}
            </summary>
            <ul>
              @for (c of h.compras; track c.id) {
                <li>NF {{ c.numero }} · {{ dataBr(c.emissao) }} · {{ reais(c.valor) }}</li>
              }
              @for (p of h.pagamentos; track p.id) {
                <li>Pago {{ dataBr(p.data) }} · {{ reais(p.valor) }} · {{ p.descricao }}</li>
              }
            </ul>
          </details>
        } @empty {
          <p class="muted">Ainda não há compras nem pagamentos deste fornecedor.</p>
        }
      } @else if (erro()) {
        <p class="muted">Não foi possível carregar o financeiro agora.</p>
      } @else {
        <p class="muted">Carregando…</p>
      }
    </section>
  `,
  styles: `
    .financeiro {
      margin-top: var(--space-4);
    }
    .faixas {
      list-style: none;
      padding: 0;
      margin: var(--space-2) 0;
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(9rem, 1fr));
      gap: var(--space-2);
    }
    .faixas li {
      display: flex;
      flex-direction: column;
      padding: var(--space-2) var(--space-3);
      border: 1px solid var(--color-border);
      border-radius: var(--radius-md);
      font-size: var(--font-size-sm);
    }
    .faixas li[data-faixa='vencido']:not(.vazia) {
      border-color: var(--color-danger);
    }
    .faixas .vazia {
      opacity: 0.6;
    }
    .historico {
      margin-top: var(--space-2);
    }
    .historico ul {
      margin: var(--space-1) 0 0;
      font-size: var(--font-size-sm);
    }
  `,
})
export class FornecedorFinanceiroComponent implements OnInit {
  private readonly service = inject(GestaoFinanceiroService);
  readonly fornecedor = input.required<number>();
  protected readonly reais = reais;
  protected readonly dataBr = dataBr;
  protected readonly resumo = signal<ResumoFornecedor | null>(null);
  protected readonly erro = signal(false);

  ngOnInit(): void {
    this.service.fornecedor(this.fornecedor()).subscribe({
      next: (r) => this.resumo.set(r),
      error: () => this.erro.set(true),
    });
  }
}
