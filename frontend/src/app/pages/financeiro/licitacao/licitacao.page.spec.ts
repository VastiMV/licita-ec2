import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { of } from 'rxjs';

import { reais } from '../../../contracts/financeiro/financeiro.contracts';
import {
  EntregaFinanceira,
  LicitacaoFinanceiro,
} from '../../../contracts/financeiro/licitacao.contracts';
import { FinanceiroService } from '../../../services/financeiro/financeiro.service';
import { LicitacaoFinanceiroService } from '../../../services/financeiro/licitacao-financeiro.service';
import { ModalService } from '../../../shared/overlay/modal.service';
import { NotaModalComponent } from './nota-modal.component';
import { LicitacaoFinanceiroPage } from './licitacao.page';

const ENTREGA: EntregaFinanceira = {
  id: 31,
  situacao: 'entregue',
  situacao_rotulo: 'Entregue',
  caminho: 'triangulacao',
  caminho_rotulo: 'Triangulação',
  previsto_para: null,
  entregue_em: '2026-03-02',
  nota_entregue_em: '2026-03-02',
  itens: null,
  observacao: '',
  valor: '4000.00',
  previsao: '2026-04-15',
  previsao_origem: 'real',
  previsao_origem_rotulo: 'Pela nota entregue',
  conta_receber: null,
  liquidacao: null,
  pagamento: { id: 9, tipo: 'pagamento', numero: '2026OB1', data: '2026-04-10', valor: '4000.00' },
  falta_banco: true,
  notas: [],
  notas_faltando: [
    { tipo: 'remessa', rotulo: 'Remessa' },
    { tipo: 'frete', rotulo: 'Frete' },
  ],
  descasamentos: [
    {
      conta: 5,
      descricao: 'Nota 110 do fornecedor',
      vencimento: '2026-04-01',
      valor: '3000.00',
      previsao: '2026-04-15',
      dias: 14,
    },
  ],
};

const DADOS: LicitacaoFinanceiro = {
  id: 12,
  compra: 'Pregão 61/2026',
  orgao_nome: 'Órgão Exemplo',
  uf: 'DF',
  prazo_pagamento_dias: 30,
  prazo_pagamento_uteis: false,
  esfera: 'federal',
  banco_dos_orgaos: null,
  empenhos: [
    {
      id: 3,
      documento: {
        id: 1,
        tipo: 'empenho',
        numero: '2026NE1',
        data: '2026-02-01',
        valor: '10000.00',
      },
      valor: '10000.00',
      entregue: '4000.00',
      a_entregar: '6000.00',
      entregas: [ENTREGA],
    },
  ],
  andamento: {
    etapa: 'entrega',
    empenhos: 1,
    entregas: 2,
    entregas_pagas: 1,
    a_entregar: '6000.00',
    saldo_ata: '5000.00',
    ata_aberta: true,
    todos_pagos: false,
  },
  a_ligar: [
    { id: 44, tipo: 'liquidacao', numero: '2026NS7', data: '2026-03-20', valor: '4000.00' },
  ],
};

describe('LicitacaoFinanceiroPage', () => {
  afterEach(() => TestBed.resetTestingModule());

  function montar() {
    const service = {
      resumo: vi.fn(() => of(DADOS)),
      salvarPrazo: vi.fn(() => of(DADOS)),
      ligar: vi.fn(() => of(ENTREGA)),
    };
    const modal = { abrir: vi.fn(() => of(false)) };
    TestBed.configureTestingModule({
      imports: [LicitacaoFinanceiroPage],
      providers: [
        provideRouter([]),
        {
          provide: ActivatedRoute,
          useValue: { snapshot: { paramMap: convertToParamMap({ id: '12' }) } },
        },
        { provide: LicitacaoFinanceiroService, useValue: service },
        { provide: FinanceiroService, useValue: { contasBancarias: vi.fn(() => of([])) } },
        { provide: ModalService, useValue: modal },
      ],
    });
    const fixture = TestBed.createComponent(LicitacaoFinanceiroPage);
    fixture.detectChanges();
    return { fixture, service, modal, el: fixture.nativeElement as HTMLElement };
  }

  it('carrega pela rota e mostra o andamento', () => {
    const { service, el } = montar();
    expect(service.resumo).toHaveBeenCalledWith(12);
    expect(el.textContent).toContain('1 de 2');
    expect(el.textContent).toContain(reais('5000.00'));
    expect(el.textContent).toContain('falta entregar');
  });

  it('critério 6: mostra as notas que faltam na triangulação', () => {
    const { el, modal } = montar();
    const falta = el.querySelector('.falta')!;
    expect(falta.textContent).toContain('Remessa');
    expect(falta.textContent).toContain('Frete');
    (falta.querySelector('button') as HTMLButtonElement).click();
    expect(modal.abrir).toHaveBeenCalledWith(NotaModalComponent, {
      empenho: 3,
      entrega: 31,
      tipo: 'remessa',
    });
  });

  it('critério 10: alerta de descasamento com os dias', () => {
    const { el } = montar();
    expect(el.textContent).toContain('14 dias antes');
    expect(el.textContent).toContain('falta dizer em que banco entrou');
  });

  it('salvar o prazo manda os três campos', () => {
    const { el, service } = montar();
    const botao = [...el.querySelectorAll('app-button button')].find((b) =>
      b.textContent?.includes('Salvar prazo'),
    ) as HTMLButtonElement;
    botao.click();
    expect(service.salvarPrazo).toHaveBeenCalledWith(12, {
      prazo_pagamento_dias: 30,
      prazo_pagamento_uteis: false,
      esfera: 'federal',
    });
  });

  it('documento a ligar: escolher a entrega liga', () => {
    const { el, service } = montar();
    const select = el.querySelector('.ligar select') as HTMLSelectElement;
    select.value = '31';
    select.dispatchEvent(new Event('change'));
    expect(service.ligar).toHaveBeenCalledWith(44, 31);
  });
});
