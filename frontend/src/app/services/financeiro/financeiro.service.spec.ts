import { TestBed } from '@angular/core/testing';
import { of } from 'rxjs';

import { ApiClient } from '../../core/api/api-client';
import { ENDPOINTS } from '../../core/api/endpoints';
import { FinanceiroService } from './financeiro.service';

const F = ENDPOINTS.financeiro;

describe('FinanceiroService', () => {
  let service: FinanceiroService;
  let api: Record<'get' | 'post' | 'put' | 'delete', ReturnType<typeof vi.fn>>;

  beforeEach(() => {
    api = {
      get: vi.fn(() => of({})),
      post: vi.fn(() => of({})),
      put: vi.fn(() => of({})),
      delete: vi.fn(() => of(null)),
    };
    TestBed.configureTestingModule({ providers: [{ provide: ApiClient, useValue: api }] });
    service = TestBed.inject(FinanceiroService);
  });

  it('contas() manda os filtros para o endpoint', () => {
    service.contas({ natureza: 'pagar', situacao: 'vencida', page: 2 }).subscribe();
    expect(api.get).toHaveBeenCalledWith(F.contas, {
      natureza: 'pagar',
      situacao: 'vencida',
      page: 2,
    });
  });

  it('cancelar e desfazer levam o motivo', () => {
    service.cancelar(3, 'duplicada').subscribe();
    service.desfazerBaixa(9, 'errei').subscribe();
    expect(api.post).toHaveBeenCalledWith(F.cancelar(3), { motivo: 'duplicada' });
    expect(api.post).toHaveBeenCalledWith(F.desfazerBaixa(9), { motivo: 'errei' });
  });

  it('contasBancarias(true) pede só as ativas', () => {
    service.contasBancarias(true).subscribe();
    expect(api.get).toHaveBeenCalledWith(F.contasBancarias, { ativas: 1 });
  });

  it('calendario() pede o mês', () => {
    service.calendario('2026-03').subscribe();
    expect(api.get).toHaveBeenCalledWith(F.calendario, { mes: '2026-03' });
  });

  it('anexar() manda o arquivo no campo `arquivo`', () => {
    service.anexar(4, new File(['x'], 'nota.pdf')).subscribe();
    const [caminho, corpo] = api.post.mock.calls[0];
    expect(caminho).toBe(F.anexos(4));
    expect((corpo as FormData).get('arquivo')).toBeInstanceOf(File);
  });
});
