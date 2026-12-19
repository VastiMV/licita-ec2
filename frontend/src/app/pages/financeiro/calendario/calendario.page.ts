import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';

import {
  Calendario,
  ContaResumo,
  DiaCalendario,
  dataBr,
  reais,
} from '../../../contracts/financeiro/financeiro.contracts';
import { FinanceiroService } from '../../../services/financeiro/financeiro.service';
import { ModalService } from '../../../shared/overlay/modal.service';
import { IconComponent } from '../../../shared/ui/icon/icon.component';
import { DetalheModalComponent, DetalheModalDados } from '../modais/detalhe-modal.component';

const MESES = [
  'Janeiro',
  'Fevereiro',
  'Março',
  'Abril',
  'Maio',
  'Junho',
  'Julho',
  'Agosto',
  'Setembro',
  'Outubro',
  'Novembro',
  'Dezembro',
];
export const SEMANA = ['Dom', 'Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb'];

function mesAtual(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
}

/** "2026-03" + 1 → "2026-04". */
export function somarMes(mes: string, n: number): string {
  const [ano, m] = mes.split('-').map(Number);
  const total = ano * 12 + (m - 1) + n;
  return `${Math.floor(total / 12)}-${String((total % 12) + 1).padStart(2, '0')}`;
}

/** O mês dia a dia: entradas, saídas e o saldo previsto. Dia com saldo
 * negativo fica vermelho. Contas sem data e vencidas ficam numa lista à
 * parte (critérios 8 e 9 da spec financeiro-base). */
@Component({
  selector: 'app-calendario-page',
  imports: [IconComponent],
  templateUrl: './calendario.page.html',
  styleUrls: ['../financeiro.scss', './calendario.page.scss'],
})
export class CalendarioPage implements OnInit {
  private readonly service = inject(FinanceiroService);
  private readonly modal = inject(ModalService);
  private readonly router = inject(Router);

  protected readonly reais = reais;
  protected readonly dataBr = dataBr;
  protected readonly semana = SEMANA;
  protected readonly mes = signal(mesAtual());
  protected readonly dados = signal<Calendario | null>(null);
  protected readonly escolhido = signal<DiaCalendario | null>(null);
  protected readonly erro = signal(false);

  protected readonly titulo = computed(() => {
    const [ano, m] = this.mes().split('-').map(Number);
    return `${MESES[m - 1]} de ${ano}`;
  });

  /** Células vazias antes do dia 1, para o mês começar no dia da semana certo. */
  protected readonly vazios = computed(() => {
    const [ano, m] = this.mes().split('-').map(Number);
    return Array.from({ length: new Date(ano, m - 1, 1).getDay() });
  });

  ngOnInit(): void {
    this.carregar();
  }

  protected mudarMes(n: number): void {
    this.mes.set(somarMes(this.mes(), n));
    this.carregar();
  }

  protected hoje(): void {
    this.mes.set(mesAtual());
    this.carregar();
  }

  protected escolher(dia: DiaCalendario): void {
    this.escolhido.set(this.escolhido()?.data === dia.data ? null : dia);
  }

  protected numero(dia: DiaCalendario): number {
    return Number(dia.data.slice(8, 10));
  }

  protected tem(valor: string): boolean {
    return Number(valor) !== 0;
  }

  /** A linha "A entregar" (saldo do empenho, sem id) abre o financeiro da
   * licitação; as outras, o detalhe da conta. */
  protected abrir(conta: ContaResumo): void {
    if (conta.id === null) {
      void this.router.navigate(['/financeiro/licitacoes', conta.oportunidade]);
      return;
    }
    this.modal
      .abrir<boolean, DetalheModalDados>(DetalheModalComponent, { id: conta.id })
      .subscribe((mudou) => mudou && this.carregar());
  }

  private carregar(): void {
    this.erro.set(false);
    this.service.calendario(this.mes()).subscribe({
      next: (c) => {
        this.dados.set(c);
        const aberto = this.escolhido();
        this.escolhido.set(aberto ? (c.dias.find((d) => d.data === aberto.data) ?? null) : null);
      },
      error: () => this.erro.set(true),
    });
  }
}
