import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';

import { reais } from '../../../contracts/financeiro/financeiro.contracts';
import { ResultadoMes } from '../../../contracts/financeiro/relatorios.contracts';
import { RelatoriosFinanceiroService } from '../../../services/financeiro/relatorios-financeiro.service';
import { ToastService } from '../../../shared/ui/toast/toast.service';
import { ResultadoPage, mesAtual } from './resultado.page';

function resultado(chave: 'caixa' | 'competencia', total: string): ResultadoMes {
  return {
    mes: '2026-03',
    chave,
    chave_rotulo: chave === 'caixa' ? 'Caixa' : 'Competência',
    receitas: chave === 'caixa' ? '0.00' : '4000.00',
    despesas: '1500.00',
    resultado: total,
    grupos: [
      {
        id: 3,
        nome: 'Despesas da empresa',
        tipo: 'despesa',
        total: '-1500.00',
        categorias: [{ id: 9, nome: 'Aluguel', total: '-1500.00', lancamentos: 1 }],
      },
    ],
    lancamentos: 1,
    sem_data: chave === 'competencia' ? 2 : 0,
  };
}

describe('ResultadoPage (GEN-113)', () => {
  afterEach(() => TestBed.resetTestingModule());

  function montar() {
    const service = {
      resultado: vi.fn((_mes: string, chave: 'caixa' | 'competencia') =>
        of(resultado(chave, chave === 'caixa' ? '-1500.00' : '2500.00')),
      ),
      exportar: vi.fn(() => of({ conteudo: new Blob(['x']), nome: 'financeiro.xlsx' })),
    };
    TestBed.configureTestingModule({
      imports: [ResultadoPage],
      providers: [
        provideRouter([]),
        { provide: RelatoriosFinanceiroService, useValue: service },
        { provide: ToastService, useValue: { sucesso: vi.fn(), erro: vi.fn() } },
      ],
    });
    const fixture = TestBed.createComponent(ResultadoPage);
    fixture.detectChanges();
    return { fixture, service, el: fixture.nativeElement as HTMLElement };
  }

  it('critério 7: mostra receitas − despesas por grupo e categoria', () => {
    const { el, service } = montar();
    expect(service.resultado).toHaveBeenCalledWith(mesAtual(), 'caixa');
    expect(el.querySelector('.plano')!.textContent).toContain('Despesas da empresa');
    expect(el.querySelector('.plano')!.textContent).toContain('Aluguel');
    expect(el.querySelector('.totais .resultado')!.textContent).toContain(reais('-1500.00'));
    expect(el.textContent).toContain('lucro estimado');
  });

  it('critério 9: a chave caixa/competência muda o resultado', () => {
    const { el, fixture, service } = montar();
    const competencia = el.querySelector('input[value="competencia"]') as HTMLInputElement;
    competencia.click();
    fixture.detectChanges();
    expect(service.resultado).toHaveBeenLastCalledWith(mesAtual(), 'competencia');
    expect(el.querySelector('.totais .resultado')!.textContent).toContain(reais('2500.00'));
    expect(el.textContent).toContain('2 conta(s) sem data');
  });

  it('exportar usa o período e a mesma chave da tela', () => {
    const { el, fixture, service } = montar();
    URL.createObjectURL = vi.fn(() => 'blob:x');
    URL.revokeObjectURL = vi.fn();
    (el.querySelector('input[value="competencia"]') as HTMLInputElement).click();
    fixture.detectChanges();
    const botao = [...el.querySelectorAll('app-button button')].find((b) =>
      b.textContent?.includes('Exportar'),
    ) as HTMLButtonElement;
    botao.click();
    expect(service.exportar).toHaveBeenCalledWith(mesAtual(), mesAtual(), 'competencia');
  });

  it('mesAtual formata AAAA-MM', () => {
    expect(mesAtual(new Date(2026, 2, 15))).toBe('2026-03');
  });
});
