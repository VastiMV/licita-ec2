import { DIALOG_DATA, DialogRef } from '@angular/cdk/dialog';
import { TestBed } from '@angular/core/testing';
import { of } from 'rxjs';

import { Natureza } from '../../../contracts/financeiro/financeiro.contracts';
import { FinanceiroService } from '../../../services/financeiro/financeiro.service';
import { GestaoFinanceiroService } from '../../../services/financeiro/gestao-financeiro.service';
import { FornecedoresService } from '../../../services/fornecedores/fornecedores.service';
import { ContaModalComponent } from './conta-modal.component';

const CAT = {
  tipo: 'custo' as const,
  papel: '',
  ativa: true,
  do_sistema: false,
  contas: 0,
};

describe('ContaModalComponent: campo Fornecedor (GEN-111)', () => {
  afterEach(() => TestBed.resetTestingModule());

  function montar(natureza: Natureza) {
    const financeiro = { lancar: vi.fn(() => of({})), editar: vi.fn(() => of({})) };
    const fornecedores = {
      opcoes: vi.fn(() => of([{ id: 3, nome: 'SupraPet Comércio de Rações Ltda' }])),
    };
    // Plano de contas (GEN-112): a categoria passou a ser obrigatória.
    const gestao = {
      categorias: vi.fn(() =>
        of([
          {
            ...CAT,
            id: 10,
            nome: 'Custos da venda',
            grupo: null,
            categorias: [{ ...CAT, id: 1, nome: 'Produto', grupo: 10, papel: 'produto' }],
          },
        ]),
      ),
      centros: vi.fn(() => of([])),
    };
    TestBed.configureTestingModule({
      imports: [ContaModalComponent],
      providers: [
        { provide: DialogRef, useValue: { close: vi.fn() } },
        { provide: DIALOG_DATA, useValue: { natureza } },
        { provide: FinanceiroService, useValue: financeiro },
        { provide: FornecedoresService, useValue: fornecedores },
        { provide: GestaoFinanceiroService, useValue: gestao },
      ],
    });
    const fixture = TestBed.createComponent(ContaModalComponent);
    fixture.detectChanges();
    return { fixture, el: fixture.nativeElement as HTMLElement, financeiro, fornecedores };
  }

  it('conta a pagar mostra o fornecedor e envia o escolhido', () => {
    const t = montar('pagar');
    expect(t.el.textContent).toContain('Fornecedor');
    const form = t.fixture.componentInstance['form'];
    form.patchValue({ descricao: 'NF 110', valor: 4000, fornecedor: '3', categoria: '1' });
    t.fixture.componentInstance['salvar']();
    expect(t.financeiro.lancar).toHaveBeenCalledWith(
      expect.objectContaining({ fornecedor: 3, categoria: 1 }),
    );
  });

  it('conta a receber não tem fornecedor nem busca a lista', () => {
    const t = montar('receber');
    expect(t.fornecedores.opcoes).not.toHaveBeenCalled();
    expect(t.el.querySelector('app-select[formcontrolname="fornecedor"]')).toBeNull();
  });
});
