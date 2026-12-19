import { TestBed } from '@angular/core/testing';
import { ActivatedRoute } from '@angular/router';
import { of } from 'rxjs';

import { Conta } from '../../../contracts/financeiro/financeiro.contracts';
import { FinanceiroService } from '../../../services/financeiro/financeiro.service';
import { ModalService } from '../../../shared/overlay/modal.service';
import { ToastService } from '../../../shared/ui/toast/toast.service';
import { ContasPage } from './contas.page';

const CONTA: Conta = {
  id: 1,
  natureza: 'pagar',
  descricao: 'Aluguel',
  valor: '2000.00',
  valor_pago: '0.00',
  em_aberto: '2000.00',
  vencimento: '2026-03-10',
  situacao: 'vencida',
  situacao_rotulo: 'Vencida',
  parcela: 1,
  parcelas: 1,
  repete: { frequencia: 'mensal', sequencia: 1 },
  observacao: '',
  cancelada_em: null,
  motivo_cancelamento: '',
  fornecedor: null,
  categoria: { id: 1, nome: 'Outras despesas' },
  centro_custo: { id: 1, nome: 'Geral' },
};

describe('ContasPage', () => {
  afterEach(() => TestBed.resetTestingModule());

  function montar(natureza: 'pagar' | 'receber' = 'pagar') {
    const service = {
      contas: vi.fn(() => of({ count: 1, next: null, previous: null, results: [CONTA] })),
      cancelar: vi.fn(() => of(CONTA)),
    };
    const modal = { abrir: vi.fn(() => of('duplicada')), confirmar: vi.fn() };
    TestBed.configureTestingModule({
      imports: [ContasPage],
      providers: [
        { provide: FinanceiroService, useValue: service },
        { provide: ModalService, useValue: modal },
        { provide: ToastService, useValue: { sucesso: vi.fn(), erro: vi.fn() } },
        { provide: ActivatedRoute, useValue: { snapshot: { data: { natureza } } } },
      ],
    });
    const fixture = TestBed.createComponent(ContasPage);
    fixture.detectChanges();
    return { fixture, service, modal };
  }

  it('lista só a natureza da rota e, por padrão, o que falta pagar', () => {
    const { service } = montar('receber');
    expect(service.contas).toHaveBeenCalledWith(
      expect.objectContaining({ natureza: 'receber', situacao: 'aberta,vencida,paga_em_parte' }),
    );
  });

  it('mostra a conta com valor em reais e a situação', () => {
    const { fixture } = montar();
    const texto = fixture.nativeElement.textContent.replace(/\s/g, ' ');
    expect(texto).toContain('Aluguel');
    expect(texto).toContain('R$ 2.000,00');
    expect(texto).toContain('Vencida');
  });

  it('cancelar pede o motivo e manda para o backend', () => {
    const { fixture, service } = montar();
    const page = fixture.componentInstance as never as {
      acoesDe: (c: Conta) => { rotulo: string; executar: () => void }[];
    };
    page
      .acoesDe(CONTA)
      .find((a) => a.rotulo === 'Cancelar conta')!
      .executar();
    expect(service.cancelar).toHaveBeenCalledWith(1, 'duplicada');
  });

  it('conta paga não oferece editar nem cancelar', () => {
    const { fixture } = montar();
    const page = fixture.componentInstance as never as {
      acoesDe: (c: Conta) => { rotulo: string }[];
    };
    const rotulos = page.acoesDe({ ...CONTA, situacao: 'paga' }).map((a) => a.rotulo);
    expect(rotulos).toEqual(['Ver detalhes']);
  });
});
