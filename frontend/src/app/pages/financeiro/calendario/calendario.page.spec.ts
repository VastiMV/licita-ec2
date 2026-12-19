import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { of } from 'rxjs';

import { Calendario } from '../../../contracts/financeiro/financeiro.contracts';
import { FinanceiroService } from '../../../services/financeiro/financeiro.service';
import { ModalService } from '../../../shared/overlay/modal.service';
import { CalendarioPage, somarMes } from './calendario.page';

function dia(data: string, saldo: string, extra: Partial<Calendario['dias'][number]> = {}) {
  return {
    data,
    entradas: '0.00',
    saidas: '0.00',
    saldo,
    negativo: Number(saldo) < 0,
    realizado: false,
    contas: [],
    ...extra,
  };
}

const CAL: Calendario = {
  mes: '2026-03',
  hoje: '2026-03-01',
  saldo_atual: '1000.00',
  dias: [dia('2026-03-01', '1000.00'), dia('2026-03-02', '-500.00', { saidas: '1500.00' })],
  sem_data: [
    {
      id: 7,
      descricao: 'Nota SupraPet',
      natureza: 'pagar',
      valor: '90.00',
      em_aberto: '90.00',
      vencimento: null,
      situacao: 'aberta',
      situacao_rotulo: 'Em aberto',
    },
    {
      id: null,
      empenho: 3,
      oportunidade: 12,
      descricao: 'A entregar · empenho 2026NE1',
      natureza: 'receber',
      valor: '6000.00',
      em_aberto: '6000.00',
      vencimento: null,
      situacao: 'a_entregar',
      situacao_rotulo: 'A entregar',
    },
  ],
  vencidas: [],
};

describe('CalendarioPage', () => {
  afterEach(() => TestBed.resetTestingModule());

  function montar() {
    const service = { calendario: vi.fn((_mes: string) => of(CAL)) };
    TestBed.configureTestingModule({
      imports: [CalendarioPage],
      providers: [
        provideRouter([]),
        { provide: FinanceiroService, useValue: service },
        { provide: ModalService, useValue: { abrir: vi.fn(() => of(false)) } },
      ],
    });
    const fixture = TestBed.createComponent(CalendarioPage);
    fixture.detectChanges();
    return { fixture, service };
  }

  it('somarMes() vira o ano', () => {
    expect(somarMes('2026-12', 1)).toBe('2027-01');
    expect(somarMes('2026-01', -1)).toBe('2025-12');
  });

  it('dia com saldo negativo fica destacado', () => {
    const { fixture } = montar();
    const dias = fixture.nativeElement.querySelectorAll('.dia');
    expect(dias.length).toBe(2);
    expect(dias[1].classList).toContain('negativo');
    expect(dias[0].classList).not.toContain('negativo');
  });

  it('conta sem data aparece na lista à parte', () => {
    const { fixture } = montar();
    expect(fixture.nativeElement.textContent).toContain('Data a confirmar (2)');
    expect(fixture.nativeElement.textContent).toContain('Nota SupraPet');
  });

  it('trocar de mês pede o mês novo', () => {
    const { fixture, service } = montar();
    (
      fixture.nativeElement.querySelector('[aria-label="Próximo mês"]') as HTMLButtonElement
    ).click();
    expect(service.calendario).toHaveBeenLastCalledWith(
      somarMes(service.calendario.mock.calls[0][0] as string, 1),
    );
  });

  it('saldo a entregar abre o financeiro da licitação, não o detalhe da conta', () => {
    const { fixture } = montar();
    const navegar = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const linhas = [...fixture.nativeElement.querySelectorAll('.conta')] as HTMLButtonElement[];
    linhas.find((b) => b.textContent?.includes('A entregar'))!.click();
    expect(navegar).toHaveBeenCalledWith(['/financeiro/licitacoes', 12]);
  });
});
