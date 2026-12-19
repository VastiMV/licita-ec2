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
import { FinanceiroService } from '../../../services/financeiro/financeiro.service';
import { LicitacaoFinanceiroService } from '../../../services/financeiro/licitacao-financeiro.service';
import { ModalService } from '../../../shared/overlay/modal.service';
import { ButtonComponent } from '../../../shared/ui/button/button.component';
import { IconComponent } from '../../../shared/ui/icon/icon.component';
import { ToastService } from '../../../shared/ui/toast/toast.service';
import { mensagemDeErro } from '../modais/conta-modal.component';
import { BancoEscolhaDados, BancoEscolhaModalComponent } from './banco-escolha-modal.component';
import { DataModalComponent, DataModalDados, DataModalResultado } from './data-modal.component';
import { EntregaModalComponent, EntregaModalDados } from './entrega-modal.component';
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
  private readonly modal = inject(ModalService);
  private readonly toast = inject(ToastService);

  protected readonly reais = reais;
  protected readonly dataBr = dataBr;
  protected readonly esferas = ESFERAS;
  protected readonly dados = signal<LicitacaoFinanceiro | null>(null);
  protected readonly erro = signal(false);
  protected readonly salvandoPrazo = signal(false);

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

  protected marcarEntregue(entrega: EntregaFinanceira): void {
    this.modal
      .abrir<DataModalResultado, DataModalDados>(DataModalComponent, {
        titulo: 'A mercadoria foi entregue',
        mensagem: `Entrega de ${reais(entrega.valor)}.`,
        rotulo: 'Entregue em *',
        valor: null,
        rotulo2: 'Nota entregue ao órgão em',
        ajuda2: 'Em branco: a mesma data da entrega. A previsão de recebimento conta daqui.',
      })
      .subscribe((r) => {
        if (!r) return;
        this.executar(
          this.service.marcarEntregue(entrega.id, {
            entregue_em: r.data!,
            nota_entregue_em: r.data2,
          }),
          'Entrega registrada.',
        );
      });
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
  }
}
