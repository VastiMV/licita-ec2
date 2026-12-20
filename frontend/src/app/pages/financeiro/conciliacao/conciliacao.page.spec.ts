import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';

import { ContaBancaria, reais } from '../../../contracts/financeiro/financeiro.contracts';
import {
  MovimentoBanco,
  TelaConciliacao,
} from '../../../contracts/financeiro/relatorios.contracts';
import { FinanceiroService } from '../../../services/financeiro/financeiro.service';
import { RelatoriosFinanceiroService } from '../../../services/financeiro/relatorios-financeiro.service';
import { ModalService } from '../../../shared/overlay/modal.service';
import { ToastService } from '../../../shared/ui/toast/toast.service';
import { CriarDoMovimentoModalComponent } from './criar-do-movimento-modal.component';
import { ConciliacaoPage } from './conciliacao.page';

const BANCO: ContaBancaria = {
  id: 1,
  nome: 'Banco PJ',
  saldo_inicial: '1000.00',
  data_saldo_inicial: '2026-01-01',
  saldo_atual: '2000.00',
  ativa: true,
  tem_movimento: true,
  recebe_dos_orgaos: false,
  numero_conta: '123456',
};

const PENDENTE: MovimentoBanco = {
  id: 7,
  data: '2026-03-12',
  valor: '-500.00',
  descricao: 'BOLETO',
  tipo: 'DEBIT',
  conciliado: false,
  automatico: false,
  casado_em: null,
  casado_por: null,
  baixa: null,
  transferencia: null,
  opcoes: {
    baixas: [
      {
        id: 31,
        conta: 3,
        descricao: 'NF 110',
        data: '2026-03-11',
        valor: '500.00',
        natureza: 'pagar',
      },
      {
        id: 32,
        conta: 4,
        descricao: 'NF 111',
        data: '2026-03-12',
        valor: '500.00',
        natureza: 'pagar',
      },
    ],
    transferencias: [],
    contas_em_aberto: [
      {
        id: 9,
        descricao: 'Aluguel',
        vencimento: '2026-03-12',
        em_aberto: '500.00',
        natureza: 'pagar',
      },
    ],
  },
};

const CONCILIADO: MovimentoBanco = {
  ...PENDENTE,
  id: 8,
  descricao: 'TED',
  valor: '4000.00',
  conciliado: true,
  automatico: true,
  casado_por: 'sistema',
  baixa: {
    id: 40,
    conta: 5,
    descricao: 'Venda',
    data: '2026-03-10',
    valor: '4000.00',
    natureza: 'receber',
  },
  opcoes: undefined,
};

function tela(diferenca: string | null = '-35.90'): TelaConciliacao {
  return {
    resumo: {
      conta_bancaria: { id: 1, nome: 'Banco PJ' },
      conciliados: 1,
      pendentes: 1,
      saldo_banco: '1964.10',
      data_saldo: '2026-03-20',
      saldo_licita: '2000.00',
      diferenca,
      ultima_importacao: null,
    },
    pendentes: [PENDENTE],
    conciliados: [CONCILIADO],
  };
}

describe('ConciliacaoPage (GEN-113)', () => {
  afterEach(() => TestBed.resetTestingModule());

  function montar(t: TelaConciliacao = tela(), resultadoModal: unknown = true) {
    const service = {
      conciliacao: vi.fn(() => of(t)),
      importarOfx: vi.fn(),
      casar: vi.fn(() => of(t)),
      baixar: vi.fn(() => of(t)),
      criarConta: vi.fn(() => of(t)),
      desfazer: vi.fn(() => of(t)),
    };
    const modal = {
      confirmar: vi.fn(() => of(true)),
      abrir: vi.fn(() => of(resultadoModal)),
    };
    TestBed.configureTestingModule({
      imports: [ConciliacaoPage],
      providers: [
        provideRouter([]),
        { provide: RelatoriosFinanceiroService, useValue: service },
        { provide: FinanceiroService, useValue: { contasBancarias: vi.fn(() => of([BANCO])) } },
        { provide: ModalService, useValue: modal },
        { provide: ToastService, useValue: { sucesso: vi.fn(), erro: vi.fn() } },
      ],
    });
    const fixture = TestBed.createComponent(ConciliacaoPage);
    fixture.detectChanges();
    return { fixture, service, modal, el: fixture.nativeElement as HTMLElement };
  }

  function botao(el: HTMLElement, texto: string): HTMLButtonElement {
    return [...el.querySelectorAll('app-button button')].find((b) =>
      b.textContent?.includes(texto),
    ) as HTMLButtonElement;
  }

  it('critério 6: mostra conciliados, pendentes e a diferença de saldo', () => {
    const { el, service } = montar();
    expect(service.conciliacao).toHaveBeenCalledWith(1);
    const resumo = el.querySelector('.resumo')!;
    expect(resumo.textContent).toContain('Conciliados');
    expect(resumo.textContent).toContain(reais('1964.10'));
    expect(resumo.textContent).toContain(reais('2000.00'));
    const diferenca = el.querySelector('.resumo .diferenca')!;
    expect(diferenca.textContent).toContain(reais('-35.90'));
    expect(diferenca.classList.contains('atencao')).toBe(true);
  });

  it('critério 6: saldo igual mostra "Bate"', () => {
    const { el } = montar(tela('0.00'));
    const diferenca = el.querySelector('.resumo .diferenca')!;
    expect(diferenca.textContent).toContain('Bate');
    expect(diferenca.classList.contains('bate')).toBe(true);
  });

  it('critério 4: mais de uma possível, a equipe escolhe', () => {
    const { el, service } = montar();
    expect(el.textContent).toContain('Mais de uma possível');
    botao(el, 'NF 111').click();
    expect(service.casar).toHaveBeenCalledWith(7, { baixa: 32 });
  });

  it('conta em aberto: pede confirmação e dá baixa', () => {
    const { el, service, modal } = montar();
    botao(el, 'Dar baixa em "Aluguel"').click();
    expect(modal.confirmar).toHaveBeenCalled();
    expect(service.baixar).toHaveBeenCalledWith(7, 9);
  });

  it('critério 5: criar conta a partir do movimento', () => {
    const dados = { descricao: 'Tarifa', categoria: 12, centro_custo: null };
    const { el, service, modal } = montar(tela(), dados);
    botao(el, 'Criar conta').click();
    expect(modal.abrir).toHaveBeenCalledWith(CriarDoMovimentoModalComponent, PENDENTE);
    expect(service.criarConta).toHaveBeenCalledWith(7, dados);
  });

  it('desfazer pede o motivo', () => {
    const { el, service } = montar(tela(), 'Era outro');
    botao(el, 'Desfazer').click();
    expect(service.desfazer).toHaveBeenCalledWith(8, 'Era outro');
  });
});
