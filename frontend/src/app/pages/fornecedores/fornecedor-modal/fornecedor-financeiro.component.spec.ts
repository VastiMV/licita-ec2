import { TestBed } from '@angular/core/testing';
import { of, throwError } from 'rxjs';

import { reais } from '../../../contracts/financeiro/financeiro.contracts';
import { ResumoFornecedor } from '../../../contracts/financeiro/gestao.contracts';
import { GestaoFinanceiroService } from '../../../services/financeiro/gestao-financeiro.service';
import { FornecedorFinanceiroComponent } from './fornecedor-financeiro.component';

const RESUMO: ResumoFornecedor = {
  fornecedor: { id: 3, nome: 'Fornecedor Exemplo Ltda' },
  em_aberto: '5000.00',
  faixas: [
    { chave: 'vencido', rotulo: 'Vencido', total: '1000.00', contas: 1 },
    { chave: 'ate_7', rotulo: 'Até 7 dias', total: '4000.00', contas: 1 },
    { chave: 'ate_30', rotulo: 'Até 30 dias', total: '0.00', contas: 0 },
    { chave: 'depois', rotulo: 'Depois', total: '0.00', contas: 0 },
    { chave: 'sem_data', rotulo: 'Sem data', total: '0.00', contas: 0 },
  ],
  abertas: [],
  historico: [
    {
      licitacao: 12,
      rotulo: 'Pregão 61/2026',
      comprado: '3000.00',
      pago: '2000.00',
      compras: [
        { id: 1, numero: '110', tipo: 'fornecedor', emissao: '2026-03-01', valor: '3000.00' },
      ],
      pagamentos: [
        {
          id: 2,
          conta: 5,
          descricao: 'Nota 110',
          data: '2026-03-20',
          valor: '2000.00',
          forma: 'pix',
        },
      ],
    },
  ],
};

describe('FornecedorFinanceiroComponent (GEN-112, critério 5)', () => {
  afterEach(() => TestBed.resetTestingModule());

  function montar(resposta = of(RESUMO)) {
    const gestao = { fornecedor: vi.fn(() => resposta) };
    TestBed.configureTestingModule({
      imports: [FornecedorFinanceiroComponent],
      providers: [{ provide: GestaoFinanceiroService, useValue: gestao }],
    });
    const fixture = TestBed.createComponent(FornecedorFinanceiroComponent);
    fixture.componentRef.setInput('fornecedor', 3);
    fixture.detectChanges();
    return { gestao, el: fixture.nativeElement as HTMLElement };
  }

  it('mostra o total em aberto e as faixas de vencimento', () => {
    const { gestao, el } = montar();
    expect(gestao.fornecedor).toHaveBeenCalledWith(3);
    expect(el.textContent).toContain(`Em aberto: ${reais('5000.00')}`);
    const faixas = el.querySelectorAll('.faixas li');
    expect(faixas.length).toBe(5);
    const vencido = el.querySelector('[data-faixa="vencido"]')!;
    expect(vencido.textContent).toContain(reais('1000.00'));
    expect(vencido.classList.contains('vazia')).toBe(false);
    expect(el.querySelector('[data-faixa="ate_30"]')!.classList.contains('vazia')).toBe(true);
  });

  it('mostra o histórico de compras e pagamentos por licitação', () => {
    const { el } = montar();
    const historico = el.querySelector('.historico')!;
    expect(historico.textContent).toContain('Pregão 61/2026');
    expect(historico.textContent).toContain(`comprado ${reais('3000.00')}`);
    expect(historico.textContent).toContain(`pago ${reais('2000.00')}`);
    expect(historico.textContent).toContain('NF 110');
    expect(historico.textContent).toContain('Nota 110');
  });

  it('sem histórico, avisa; com erro, avisa sem quebrar', () => {
    expect(montar(of({ ...RESUMO, historico: [] })).el.textContent).toContain(
      'Ainda não há compras',
    );
    TestBed.resetTestingModule();
    expect(montar(throwError(() => new Error('fora'))).el.textContent).toContain(
      'Não foi possível carregar',
    );
  });
});
