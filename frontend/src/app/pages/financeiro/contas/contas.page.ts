import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';

import {
  Conta,
  Natureza,
  SITUACOES,
  dataBr,
  reais,
} from '../../../contracts/financeiro/financeiro.contracts';
import { FinanceiroService } from '../../../services/financeiro/financeiro.service';
import { ModalService } from '../../../shared/overlay/modal.service';
import { ButtonComponent } from '../../../shared/ui/button/button.component';
import { DataTableComponent } from '../../../shared/ui/data-table/data-table.component';
import {
  ColunaTabela,
  EstadoTabela,
  TomCelula,
  estadoInicialTabela,
} from '../../../shared/ui/data-table/data-table.model';
import { TabelaAcoesDirective } from '../../../shared/ui/data-table/tabela-acoes.directive';
import { IconComponent } from '../../../shared/ui/icon/icon.component';
import { ItemMenu, MenuComponent } from '../../../shared/ui/menu/menu.component';
import { ToastService } from '../../../shared/ui/toast/toast.service';
import { BaixaModalComponent, BaixaModalDados } from '../modais/baixa-modal.component';
import {
  ContaModalComponent,
  ContaModalDados,
  mensagemDeErro,
} from '../modais/conta-modal.component';
import { DetalheModalComponent, DetalheModalDados } from '../modais/detalhe-modal.component';
import { MotivoModalComponent, MotivoModalDados } from '../modais/motivo-modal.component';

const TONS: Record<string, TomCelula | null> = {
  vencida: 'perigo',
  paga_em_parte: 'alerta',
  paga: 'sucesso',
  aberta: null,
  cancelada: null,
};

/** "Em aberto" de verdade: o que ainda falta pagar, vencido ou não. */
const PENDENTES = 'aberta,vencida,paga_em_parte';

const FILTROS: readonly { readonly value: string; readonly label: string }[] = [
  { value: PENDENTES, label: 'Falta pagar' },
  ...SITUACOES,
  { value: '', label: 'Todas' },
];

const COLUNAS: readonly ColunaTabela<Conta>[] = [
  {
    chave: 'vencimento',
    titulo: 'Vencimento',
    valor: (c) => dataBr(c.vencimento),
    umaLinha: true,
    ordenavel: false,
  },
  {
    chave: 'descricao',
    titulo: 'Descrição',
    valor: (c) => c.descricao,
    secundario: (c) => (c.repete ? `Repete (${c.repete.frequencia})` : c.observacao || null),
    ordenavel: false,
  },
  {
    chave: 'valor',
    titulo: 'Valor',
    valor: (c) => reais(c.valor),
    numerica: true,
    ordenavel: false,
  },
  {
    chave: 'em_aberto',
    titulo: 'Em aberto',
    valor: (c) => reais(c.em_aberto),
    numerica: true,
    ordenavel: false,
  },
  {
    chave: 'situacao',
    titulo: 'Situação',
    valor: (c) => c.situacao_rotulo,
    tom: (c) => TONS[c.situacao] ?? null,
    umaLinha: true,
    ordenavel: false,
  },
];

/** Contas a pagar ou a receber — a mesma tela, a natureza vem da rota. */
@Component({
  selector: 'app-contas-page',
  imports: [
    FormsModule,
    DataTableComponent,
    TabelaAcoesDirective,
    MenuComponent,
    ButtonComponent,
    IconComponent,
  ],
  templateUrl: './contas.page.html',
  styleUrl: '../financeiro.scss',
})
export class ContasPage implements OnInit {
  private readonly service = inject(FinanceiroService);
  private readonly modal = inject(ModalService);
  private readonly toast = inject(ToastService);

  protected readonly natureza: Natureza =
    inject(ActivatedRoute).snapshot.data['natureza'] ?? 'pagar';
  protected readonly titulo = this.natureza === 'pagar' ? 'Contas a pagar' : 'Contas a receber';
  protected readonly colunas = COLUNAS;
  protected readonly filtros = FILTROS;
  protected situacao = PENDENTES;

  protected readonly estado = signal<EstadoTabela>(estadoInicialTabela({ tamanhoPagina: 25 }));
  protected readonly linhas = signal<readonly Conta[]>([]);
  protected readonly total = signal(0);
  protected readonly carregando = signal(false);
  protected readonly erro = signal(false);

  protected readonly chaveDe = (c: Conta) => c.id;
  protected readonly vencida = (c: Conta) => c.situacao === 'vencida';

  ngOnInit(): void {
    this.carregar();
  }

  protected aoMudarEstado(estado: EstadoTabela): void {
    this.estado.set(estado);
    this.carregar();
  }

  protected aoMudarFiltro(): void {
    this.estado.update((e) => ({ ...e, pagina: 1 }));
    this.carregar();
  }

  protected lancar(): void {
    this.modal
      .abrir<boolean, ContaModalDados>(ContaModalComponent, {
        conta: null,
        natureza: this.natureza,
      })
      .subscribe((ok) => {
        if (!ok) return;
        this.toast.sucesso('Conta lançada.');
        this.carregar();
      });
  }

  protected acoesDe(conta: Conta): readonly ItemMenu[] {
    const itens: ItemMenu[] = [
      { rotulo: 'Ver detalhes', icone: 'eye', executar: () => this.ver(conta) },
    ];
    const aberta = ['aberta', 'vencida', 'paga_em_parte'].includes(conta.situacao);
    if (aberta) {
      itens.push({
        rotulo: this.natureza === 'pagar' ? 'Pagar' : 'Receber',
        icone: 'check',
        executar: () => this.baixar(conta),
      });
    }
    if (conta.situacao === 'aberta' || conta.situacao === 'vencida') {
      itens.push({ rotulo: 'Editar', icone: 'edit', executar: () => this.editar(conta) });
      itens.push({
        rotulo: 'Cancelar conta',
        icone: 'trash',
        tom: 'perigo',
        executar: () => this.cancelar(conta),
      });
    }
    return itens;
  }

  protected ver(conta: Conta): void {
    this.modal
      .abrir<boolean, DetalheModalDados>(DetalheModalComponent, { id: conta.id })
      .subscribe((mudou) => mudou && this.carregar());
  }

  private baixar(conta: Conta): void {
    this.modal.abrir<boolean, BaixaModalDados>(BaixaModalComponent, { conta }).subscribe((ok) => {
      if (!ok) return;
      this.toast.sucesso(
        this.natureza === 'pagar' ? 'Pagamento registrado.' : 'Recebimento registrado.',
      );
      this.carregar();
    });
  }

  private editar(conta: Conta): void {
    this.modal
      .abrir<boolean, ContaModalDados>(ContaModalComponent, { conta, natureza: this.natureza })
      .subscribe((ok) => {
        if (!ok) return;
        this.toast.sucesso('Conta atualizada.');
        this.carregar();
      });
  }

  private cancelar(conta: Conta): void {
    this.modal
      .abrir<string, MotivoModalDados>(MotivoModalComponent, {
        titulo: 'Cancelar conta',
        mensagem: `"${conta.descricao}" sai do fluxo de caixa, mas continua no histórico.`,
        confirmar: 'Cancelar conta',
      })
      .subscribe((motivo) => {
        if (!motivo) return;
        this.service.cancelar(conta.id, motivo).subscribe({
          next: () => {
            this.toast.sucesso('Conta cancelada.');
            this.carregar();
          },
          error: (e) => this.toast.erro(mensagemDeErro(e)),
        });
      });
  }

  private carregar(): void {
    const e = this.estado();
    this.carregando.set(true);
    this.erro.set(false);
    this.service
      .contas({
        natureza: this.natureza,
        situacao: this.situacao,
        q: e.busca,
        page: e.pagina,
        tamanho: e.tamanhoPagina,
      })
      .subscribe({
        next: (pagina) => {
          this.linhas.set(pagina.results);
          this.total.set(pagina.count);
          this.carregando.set(false);
        },
        error: () => {
          this.carregando.set(false);
          this.erro.set(true);
          this.linhas.set([]);
          this.total.set(0);
        },
      });
  }
}
