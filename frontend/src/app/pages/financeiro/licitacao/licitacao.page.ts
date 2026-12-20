import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { Observable } from 'rxjs';

import { dataBr, reais } from '../../../contracts/financeiro/financeiro.contracts';
import {
  DocPortal,
  ESFERAS,
  EmpenhoFinanceiro,
  EntregaFinanceira,
  Esfera,
  LicitacaoFinanceiro,
  TipoNota,
} from '../../../contracts/financeiro/licitacao.contracts';
import { LucroLicitacao } from '../../../contracts/financeiro/gestao.contracts';
import { DocumentoFinanceiro } from '../../../contracts/licitacoes/documento-financeiro.contracts';
import { FinanceiroService } from '../../../services/financeiro/financeiro.service';
import { GestaoFinanceiroService } from '../../../services/financeiro/gestao-financeiro.service';
import { LicitacaoFinanceiroService } from '../../../services/financeiro/licitacao-financeiro.service';
import { DocumentosFinanceirosService } from '../../../services/licitacoes/documentos-financeiros.service';
import { ModalService } from '../../../shared/overlay/modal.service';
import { ButtonComponent } from '../../../shared/ui/button/button.component';
import { IconComponent } from '../../../shared/ui/icon/icon.component';
import { ToastService } from '../../../shared/ui/toast/toast.service';
import { mensagemDeErro } from '../modais/conta-modal.component';
import { BancoEscolhaDados, BancoEscolhaModalComponent } from './banco-escolha-modal.component';
import { DataModalComponent, DataModalDados, DataModalResultado } from './data-modal.component';
import { DocumentoModalComponent, DocumentoModalDados } from './documento-modal.component';
import { EntregaModalComponent, EntregaModalDados } from './entrega-modal.component';
import {
  EntregueModalComponent,
  EntregueModalDados,
  EntregueModalResultado,
} from './entregue-modal.component';
import { NotaModalComponent, NotaModalDados } from './nota-modal.component';

const ETAPAS: Record<string, string> = {
  empenho: 'Empenho',
  entrega: 'Entrega',
  liquidado: 'Liquidado',
  recebido: 'Recebido',
};

/** O financeiro de uma licitação (GEN-110): prazo de pagamento do edital,
 * empenhos, entregas, notas, previsão de recebimento e alertas. Aberto pelo
 * botão "Financeiro" do modal Processo (Torre) ou pelo calendário. */
@Component({
  selector: 'app-licitacao-financeiro-page',
  imports: [RouterLink, ButtonComponent, IconComponent],
  templateUrl: './licitacao.page.html',
  styleUrls: ['../financeiro.scss', './licitacao.page.scss'],
})
export class LicitacaoFinanceiroPage implements OnInit {
  private readonly rota = inject(ActivatedRoute);
  private readonly service = inject(LicitacaoFinanceiroService);
  private readonly financeiro = inject(FinanceiroService);
  private readonly gestao = inject(GestaoFinanceiroService);
  private readonly documentosService = inject(DocumentosFinanceirosService);
  private readonly modal = inject(ModalService);
  private readonly toast = inject(ToastService);

  protected readonly reais = reais;
  protected readonly dataBr = dataBr;
  protected readonly esferas = ESFERAS;
  protected readonly dados = signal<LicitacaoFinanceiro | null>(null);
  protected readonly erro = signal(false);
  protected readonly salvandoPrazo = signal(false);
  /** Lucro real × Cotador (GEN-112). */
  protected readonly lucro = signal<LucroLicitacao | null>(null);
  /** Todos os documentos financeiros da licitação (GEN-98): os do Portal,
   * do PNCP e os lançados à mão. */
  protected readonly documentos = signal<readonly DocumentoFinanceiro[] | null>(null);

  /** O formulário do prazo, solto do `dados` até salvar. */
  protected prazoDias: number | null = null;
  protected prazoUteis = false;
  protected esfera: Esfera = '';

  protected readonly etapa = computed(() => {
    const a = this.dados()?.andamento;
    return a ? ETAPAS[a.etapa] : '';
  });
  protected readonly entregas = computed(() =>
    (this.dados()?.empenhos ?? []).flatMap((e) =>
      e.entregas.map((x) => ({ entrega: x, empenho: e.documento.numero })),
    ),
  );

  ngOnInit(): void {
    this.carregar();
  }

  protected salvarPrazo(): void {
    this.salvandoPrazo.set(true);
    this.service
      .salvarPrazo(this.numero(), {
        prazo_pagamento_dias: this.prazoDias,
        prazo_pagamento_uteis: this.prazoUteis,
        esfera: this.esfera,
      })
      .subscribe({
        next: (d) => {
          this.salvandoPrazo.set(false);
          this.aplicar(d);
          this.toast.sucesso('Prazo salvo. As previsões foram recalculadas.');
        },
        error: (e) => {
          this.salvandoPrazo.set(false);
          this.toast.erro(mensagemDeErro(e));
        },
      });
  }

  protected novaEntrega(empenho: EmpenhoFinanceiro): void {
    this.modal
      .abrir<boolean, EntregaModalDados>(EntregaModalComponent, {
        empenho: empenho.id,
        numero: empenho.documento.numero,
      })
      .subscribe((ok) => ok && this.depois('Entrega prevista criada.'));
  }

  protected lancarNota(
    empenho: EmpenhoFinanceiro,
    entrega: EntregaFinanceira | null,
    tipo: TipoNota,
  ): void {
    this.modal
      .abrir<boolean, NotaModalDados>(NotaModalComponent, {
        empenho: empenho.id,
        entrega: entrega?.id ?? null,
        tipo,
      })
      .subscribe((ok) => ok && this.depois('Nota lançada.'));
  }

  /** Marcar entregue e, depois, corrigir as quantidades de cada item. */
  protected marcarEntregue(entrega: EntregaFinanceira): void {
    this.modal
      .abrir<EntregueModalResultado, EntregueModalDados>(EntregueModalComponent, {
        mensagem: `Entrega de ${reais(entrega.valor)}.`,
        entregue_em: entrega.entregue_em,
        nota_entregue_em: entrega.nota_entregue_em,
        itens: this.lucro()?.itens ?? [],
        entregues: Array.isArray(entrega.itens) ? entrega.itens : [],
      })
      .subscribe((r) => {
        if (!r) return;
        this.executar(
          this.service.marcarEntregue(entrega.id, r),
          entrega.situacao === 'entregue' ? 'Entrega atualizada.' : 'Entrega registrada.',
        );
      });
  }

  protected rotuloPercentual(percentual: string | null): string {
    if (percentual === null) return '—';
    const n = Number(percentual);
    return `${n > 0 ? '+' : ''}${n.toLocaleString('pt-BR')}%`;
  }

  protected mudarPrevisao(entrega: EntregaFinanceira): void {
    this.modal
      .abrir<DataModalResultado, DataModalDados>(DataModalComponent, {
        titulo: 'Mudar a previsão de recebimento',
        mensagem: 'A data nova fica no histórico. Quando a liquidação chegar do Portal, ela manda.',
        rotulo: 'Recebimento previsto',
        valor: entrega.previsao,
        comMotivo: true,
        podeVazia: true,
      })
      .subscribe((r) => {
        if (!r) return;
        this.executar(
          this.service.mudarPrevisao(entrega.id, r.data, r.motivo),
          'Previsão alterada.',
        );
      });
  }

  protected confirmarBanco(entrega: EntregaFinanceira): void {
    this.financeiro.contasBancarias(true).subscribe((contas) => {
      if (!contas.length) {
        this.toast.erro('Cadastre uma conta bancária primeiro.');
        return;
      }
      this.modal
        .abrir<number, BancoEscolhaDados>(BancoEscolhaModalComponent, {
          mensagem: `O órgão pagou ${reais(entrega.pagamento?.valor)} em ${dataBr(entrega.pagamento?.data)}.`,
          contas,
        })
        .subscribe((banco) => {
          if (!banco) return;
          this.executar(this.service.confirmarBanco(entrega.id, banco), 'Recebimento baixado.');
        });
    });
  }

  protected ligar(doc: DocPortal, evento: Event): void {
    const entrega = Number((evento.target as HTMLSelectElement).value);
    if (!entrega) return;
    this.executar(this.service.ligar(doc.id, entrega), 'Documento ligado à entrega.');
  }

  protected lancarDocumento(): void {
    this.modal
      .abrir<boolean, DocumentoModalDados>(DocumentoModalComponent, { salva: this.numero() })
      .subscribe((ok) => ok && this.depois('Documento lançado.'));
  }

  /** Só o lançado à mão sai; o que veio de um sistema voltaria na próxima
   * sincronia (o backend recusa). */
  protected apagarDocumento(doc: DocumentoFinanceiro): void {
    this.modal
      .confirmar({
        titulo: 'Apagar documento',
        mensagem: `Apagar ${doc.tipo_rotulo} ${doc.numero || 'sem número'}?`,
        confirmarLabel: 'Apagar',
        variantConfirmar: 'danger',
      })
      .subscribe((ok) => {
        if (!ok) return;
        this.executar(this.documentosService.apagar(doc.id), 'Documento apagado.');
      });
  }

  protected rotuloDoc(doc: DocPortal): string {
    const tipo = doc.tipo === 'pagamento' ? 'Pagamento' : 'Liquidação';
    return `${tipo} ${doc.numero} · ${dataBr(doc.data)} · ${reais(doc.valor)}`;
  }

  private executar(pedido: Observable<unknown>, sucesso: string): void {
    pedido.subscribe({
      next: () => this.depois(sucesso),
      error: (e) => this.toast.erro(mensagemDeErro(e)),
    });
  }

  private depois(mensagem: string): void {
    this.toast.sucesso(mensagem);
    this.carregar();
  }

  private numero(): number {
    return Number(this.rota.snapshot.paramMap.get('id'));
  }

  private aplicar(d: LicitacaoFinanceiro): void {
    this.dados.set(d);
    this.prazoDias = d.prazo_pagamento_dias;
    this.prazoUteis = d.prazo_pagamento_uteis;
    this.esfera = d.esfera;
  }

  private carregar(): void {
    this.erro.set(false);
    this.service.resumo(this.numero()).subscribe({
      next: (d) => this.aplicar(d),
      error: () => this.erro.set(true),
    });
    this.gestao.lucro(this.numero()).subscribe({
      next: (l) => this.lucro.set(l),
      error: () => this.lucro.set(null),
    });
    this.documentosService.daLicitacao(this.numero()).subscribe({
      next: (docs) => this.documentos.set(docs),
      error: () => this.documentos.set(null),
    });
  }
}
