import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { Observable } from 'rxjs';

import { ContaBancaria, dataBr, reais } from '../../../contracts/financeiro/financeiro.contracts';
import {
  BaixaCasavel,
  ContaEmAbertoSugerida,
  CriarDoMovimentoRequest,
  MovimentoBanco,
  TelaConciliacao,
  TransferenciaCasavel,
} from '../../../contracts/financeiro/relatorios.contracts';
import { FinanceiroService } from '../../../services/financeiro/financeiro.service';
import { RelatoriosFinanceiroService } from '../../../services/financeiro/relatorios-financeiro.service';
import { ModalService } from '../../../shared/overlay/modal.service';
import { ButtonComponent } from '../../../shared/ui/button/button.component';
import { IconComponent } from '../../../shared/ui/icon/icon.component';
import { ToastService } from '../../../shared/ui/toast/toast.service';
import { mensagemDeErro } from '../modais/conta-modal.component';
import { MotivoModalComponent, MotivoModalDados } from '../modais/motivo-modal.component';
import { CriarDoMovimentoModalComponent } from './criar-do-movimento-modal.component';

/** Conciliação bancária pelo extrato OFX (GEN-113, ADR-006). Importa o
 * arquivo, mostra conciliados, pendentes e a diferença de saldo (critério 6)
 * e, em cada pendente, o que dá para fazer: casar, dar baixa ou criar. */
@Component({
  selector: 'app-conciliacao-page',
  imports: [RouterLink, ButtonComponent, IconComponent],
  templateUrl: './conciliacao.page.html',
  styleUrls: ['../financeiro.scss', './conciliacao.page.scss'],
})
export class ConciliacaoPage implements OnInit {
  private readonly financeiro = inject(FinanceiroService);
  private readonly service = inject(RelatoriosFinanceiroService);
  private readonly modal = inject(ModalService);
  private readonly toast = inject(ToastService);

  protected readonly reais = reais;
  protected readonly dataBr = dataBr;
  protected readonly bancos = signal<readonly ContaBancaria[]>([]);
  protected readonly banco = signal<number | null>(null);
  protected readonly tela = signal<TelaConciliacao | null>(null);
  protected readonly importando = signal(false);
  protected readonly ocupado = signal<number | null>(null);

  protected readonly semNumero = computed(() => this.bancos().filter((b) => !b.numero_conta));
  protected readonly nomesSemNumero = computed(() =>
    this.semNumero()
      .map((b) => b.nome)
      .join(', '),
  );
  protected readonly diferenca = computed(() => {
    const d = this.tela()?.resumo.diferenca;
    return d === null || d === undefined ? null : Number(d);
  });

  ngOnInit(): void {
    this.financeiro.contasBancarias(true).subscribe((bancos) => {
      this.bancos.set(bancos);
      const primeiro = bancos.find((b) => b.numero_conta) ?? bancos[0];
      if (primeiro) this.escolherBanco(primeiro.id);
    });
  }

  protected escolherBanco(id: number | string): void {
    const numero = Number(id);
    this.banco.set(numero);
    this.service.conciliacao(numero).subscribe({
      next: (t) => this.tela.set(t),
      error: (e) => this.toast.erro(mensagemDeErro(e)),
    });
  }

  protected importar(evento: Event): void {
    const campo = evento.target as HTMLInputElement;
    const arquivo = campo.files?.[0];
    campo.value = '';
    if (!arquivo) return;
    this.importando.set(true);
    this.service.importarOfx(arquivo).subscribe({
      next: (r) => {
        this.importando.set(false);
        this.banco.set(r.importacao.conta_bancaria);
        this.tela.set(r);
        const { novos, repetidos } = r.importacao;
        this.toast.sucesso(
          `${novos} movimento(s) novo(s)` +
            (repetidos ? `, ${repetidos} já importado(s) antes` : '') +
            `. ${r.resumo.pendentes} pendente(s).`,
        );
      },
      error: (e) => {
        this.importando.set(false);
        this.toast.erro(mensagemDeErro(e));
      },
    });
  }

  protected entrada(m: MovimentoBanco): boolean {
    return Number(m.valor) > 0;
  }

  protected absoluto(valor: string): number {
    return Math.abs(Number(valor));
  }

  protected casarBaixa(m: MovimentoBanco, b: BaixaCasavel): void {
    this.agir(m, this.service.casar(m.id, { baixa: b.id }), 'Conciliado.');
  }

  protected casarTransferencia(m: MovimentoBanco, t: TransferenciaCasavel): void {
    this.agir(m, this.service.casar(m.id, { transferencia: t.id }), 'Conciliado.');
  }

  protected darBaixa(m: MovimentoBanco, c: ContaEmAbertoSugerida): void {
    this.modal
      .confirmar({
        titulo: this.entrada(m) ? 'Receber e conciliar' : 'Pagar e conciliar',
        mensagem: `Dar baixa em "${c.descricao}" em ${dataBr(m.data)}, ${reais(this.absoluto(m.valor))}, e conciliar com o extrato?`,
        confirmarLabel: 'Dar baixa',
      })
      .subscribe((ok) => {
        if (ok) this.agir(m, this.service.baixar(m.id, c.id), 'Baixa feita e conciliada.');
      });
  }

  protected criarConta(m: MovimentoBanco): void {
    this.modal
      .abrir<CriarDoMovimentoRequest, MovimentoBanco>(CriarDoMovimentoModalComponent, m)
      .subscribe((dados) => {
        if (dados) this.agir(m, this.service.criarConta(m.id, dados), 'Conta criada e conciliada.');
      });
  }

  protected desfazer(m: MovimentoBanco): void {
    this.modal
      .abrir<string, MotivoModalDados>(MotivoModalComponent, {
        titulo: 'Desfazer a conciliação',
        mensagem: 'O pagamento continua no Licita. Só deixa de estar ligado a este movimento.',
        confirmar: 'Desfazer',
      })
      .subscribe((motivo) => {
        if (motivo) this.agir(m, this.service.desfazer(m.id, motivo), 'Conciliação desfeita.');
      });
  }

  private agir(m: MovimentoBanco, pedido: Observable<TelaConciliacao>, sucesso: string): void {
    this.ocupado.set(m.id);
    pedido.subscribe({
      next: (t) => {
        this.ocupado.set(null);
        this.tela.set(t);
        this.toast.sucesso(sucesso);
      },
      error: (e) => {
        this.ocupado.set(null);
        this.toast.erro(mensagemDeErro(e));
      },
    });
  }
}
