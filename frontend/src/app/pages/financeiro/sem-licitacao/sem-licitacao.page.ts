import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';

import { dataBr, reais } from '../../../contracts/financeiro/financeiro.contracts';
import {
  DocumentoSemLicitacao,
  LicitacaoParaLigar,
} from '../../../contracts/licitacoes/documento-financeiro.contracts';
import { DocumentosFinanceirosService } from '../../../services/licitacoes/documentos-financeiros.service';
import { ButtonComponent } from '../../../shared/ui/button/button.component';
import { SelectComponent, SelectOption } from '../../../shared/ui/select/select.component';
import { ToastService } from '../../../shared/ui/toast/toast.service';
import { mensagemDeErro } from '../modais/conta-modal.component';

interface Escolha {
  readonly licitacao: string;
  readonly item: string;
}

/** Documentos sem licitação (GEN-98, 20/12/2026): o que o Portal da
 * Transparência trouxe e o Licita não conseguiu ligar sozinho. A equipe
 * escolhe a licitação (e o item, se quiser) e liga. O aviso "sem licitação"
 * do sino abre esta tela já no documento (`?documento=<id>`). */
@Component({
  selector: 'app-sem-licitacao-page',
  imports: [FormsModule, RouterLink, ButtonComponent, SelectComponent],
  templateUrl: './sem-licitacao.page.html',
  styleUrls: ['../financeiro.scss', './sem-licitacao.page.scss'],
})
export class SemLicitacaoPage implements OnInit {
  private readonly rota = inject(ActivatedRoute);
  private readonly service = inject(DocumentosFinanceirosService);
  private readonly toast = inject(ToastService);

  protected readonly reais = reais;
  protected readonly dataBr = dataBr;
  protected readonly documentos = signal<readonly DocumentoSemLicitacao[] | null>(null);
  protected readonly licitacoes = signal<readonly LicitacaoParaLigar[]>([]);
  protected readonly erro = signal(false);
  protected readonly ligando = signal<number | null>(null);
  /** O documento que o aviso do sino pediu para abrir. */
  protected readonly destaque = signal<number | null>(null);
  private readonly escolhas = signal<Record<number, Escolha>>({});

  ngOnInit(): void {
    const pedido = Number(this.rota.snapshot.queryParamMap.get('documento'));
    this.destaque.set(pedido || null);
    this.service.licitacoesParaLigar().subscribe({
      next: (l) => this.licitacoes.set(l),
      error: () => this.licitacoes.set([]),
    });
    this.carregar();
  }

  /** O documento do aviso não está mais na lista: alguém já ligou. */
  protected destaqueJaLigado(): boolean {
    const id = this.destaque();
    const docs = this.documentos();
    return !!id && !!docs && !docs.some((d) => d.id === id);
  }

  /** As licitações, com as da mesma UG do documento primeiro (a pista mais
   * forte: a UG que empenhou costuma ser a UASG da compra). */
  protected opcoesDeLicitacao(doc: DocumentoSemLicitacao): readonly SelectOption[] {
    const mesmaUg = (l: LicitacaoParaLigar) => !!doc.codigo_ug && l.uasg === doc.codigo_ug;
    return [...this.licitacoes()]
      .sort((a, b) => Number(mesmaUg(b)) - Number(mesmaUg(a)))
      .map((l) => ({
        value: String(l.id),
        label: [
          mesmaUg(l) ? 'Mesma UG ·' : '',
          l.rotulo,
          l.orgao ? `· ${l.orgao}` : '',
          l.ganhou ? '' : '· sem item ganho',
        ]
          .filter(Boolean)
          .join(' '),
      }));
  }

  protected opcoesDeItem(doc: DocumentoSemLicitacao): readonly SelectOption[] {
    const escolhida = this.licitacoes().find((l) => String(l.id) === this.escolha(doc).licitacao);
    return (escolhida?.itens ?? []).map((i) => ({
      value: i.numero,
      label: `Item ${i.numero}${i.ganhou ? ' · ganhou' : ''}`,
    }));
  }

  protected escolha(doc: DocumentoSemLicitacao): Escolha {
    return this.escolhas()[doc.id] ?? { licitacao: '', item: '' };
  }

  protected escolherLicitacao(doc: DocumentoSemLicitacao, licitacao: string): void {
    this.escolhas.update((e) => ({ ...e, [doc.id]: { licitacao, item: '' } }));
  }

  protected escolherItem(doc: DocumentoSemLicitacao, item: string): void {
    this.escolhas.update((e) => ({ ...e, [doc.id]: { ...this.escolha(doc), item } }));
  }

  protected ligar(doc: DocumentoSemLicitacao): void {
    const { licitacao, item } = this.escolha(doc);
    if (!licitacao) {
      this.toast.erro('Escolha a licitação.');
      return;
    }
    this.ligando.set(doc.id);
    this.service
      .ligar(doc.id, { oportunidade_id: Number(licitacao), item_numero: item || null })
      .subscribe({
        next: () => {
          this.ligando.set(null);
          this.toast.sucesso(`${doc.tipo_rotulo} ligado à licitação.`);
          this.carregar();
        },
        error: (e) => {
          this.ligando.set(null);
          this.toast.erro(mensagemDeErro(e));
        },
      });
  }

  private carregar(): void {
    this.erro.set(false);
    this.service.semLicitacao().subscribe({
      next: (docs) => {
        this.documentos.set(docs);
        this.rolarAteODestaque();
      },
      error: () => this.erro.set(true),
    });
  }

  private rolarAteODestaque(): void {
    const id = this.destaque();
    if (!id) return;
    // Depois de desenhar a lista.
    setTimeout(() =>
      document.getElementById(`documento-${id}`)?.scrollIntoView?.({ block: 'center' }),
    );
  }
}
