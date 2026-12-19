import { HttpErrorResponse } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { of, throwError } from 'rxjs';

import { Categoria, GrupoCategorias } from '../../../contracts/financeiro/gestao.contracts';
import { GestaoFinanceiroService } from '../../../services/financeiro/gestao-financeiro.service';
import { ModalService } from '../../../shared/overlay/modal.service';
import { ToastService } from '../../../shared/ui/toast/toast.service';
import { ApagarModalComponent } from './apagar-modal.component';
import { CategoriasPage } from './categorias.page';

const BASE = { papel: '', ativa: true, do_sistema: false, contas: 0 };
const ALUGUEL: Categoria = {
  ...BASE,
  id: 21,
  nome: 'Aluguel',
  tipo: 'despesa',
  grupo: 20,
  contas: 3,
};
const LUZ: Categoria = { ...BASE, id: 22, nome: 'Luz', tipo: 'despesa', grupo: 20 };
const VENDA: Categoria = {
  ...BASE,
  id: 2,
  nome: 'Venda',
  tipo: 'receita',
  grupo: 1,
  papel: 'venda',
  do_sistema: true,
};
const GRUPOS: GrupoCategorias[] = [
  { ...BASE, id: 1, nome: 'Receitas', tipo: 'receita', grupo: null, categorias: [VENDA] },
  { ...BASE, id: 20, nome: 'Despesas', tipo: 'despesa', grupo: null, categorias: [ALUGUEL, LUZ] },
];

describe('CategoriasPage (GEN-112)', () => {
  afterEach(() => TestBed.resetTestingModule());

  function montar(opcoes: { apagar?: unknown; escolha?: unknown } = {}) {
    const service = {
      categorias: vi.fn(() => of(GRUPOS)),
      centros: vi.fn(() =>
        of([{ id: 1, nome: 'Geral', geral: true, licitacao: null, ativo: true, contas: 0 }]),
      ),
      apagarCategoria: vi.fn(() => opcoes.apagar ?? of(GRUPOS)),
      moverCategoria: vi.fn(() => of({ movidas: 3 })),
      editarCategoria: vi.fn(() => of(GRUPOS)),
    };
    const modal = {
      confirmar: vi.fn(() => of(true)),
      abrir: vi.fn(() => of(opcoes.escolha)),
    };
    const toast = { sucesso: vi.fn(), erro: vi.fn() };
    TestBed.configureTestingModule({
      imports: [CategoriasPage],
      providers: [
        { provide: GestaoFinanceiroService, useValue: service },
        { provide: ModalService, useValue: modal },
        { provide: ToastService, useValue: toast },
      ],
    });
    const fixture = TestBed.createComponent(CategoriasPage);
    fixture.detectChanges();
    return { fixture, service, modal, toast, el: fixture.nativeElement as HTMLElement };
  }

  const emUso = () =>
    throwError(
      () => new HttpErrorResponse({ status: 409, error: { detail: 'Em uso', contas: 3 } }),
    );

  it('mostra os grupos, as categorias e marca a do sistema', () => {
    const { el } = montar();
    expect(el.textContent).toContain('Receitas');
    expect(el.textContent).toContain('Aluguel');
    expect(el.textContent).toContain('Usada pelo sistema');
  });

  it('critério 9: categoria sem contas é apagada direto', () => {
    const { fixture, service, modal, toast } = montar();
    fixture.componentInstance['apagarCategoria'](LUZ);
    expect(service.apagarCategoria).toHaveBeenCalledWith(22);
    expect(modal.abrir).not.toHaveBeenCalled();
    expect(toast.sucesso).toHaveBeenCalledWith('Categoria apagada.');
  });

  it('critério 8: com contas, oferece mover e apagar; mover chama o backend', () => {
    const { fixture, service, modal } = montar({
      apagar: emUso(),
      escolha: { acao: 'mover', destino: 22 },
    });
    fixture.componentInstance['apagarCategoria'](ALUGUEL);
    expect(modal.abrir).toHaveBeenCalledWith(ApagarModalComponent, {
      oque: 'a categoria',
      nome: 'Aluguel',
      contas: 3,
      // Só do mesmo lado (custo/despesa), ativas e sem a própria.
      destinos: [{ value: '22', label: 'Despesas › Luz' }],
    });
    expect(service.moverCategoria).toHaveBeenCalledWith(21, 22);
  });

  it('critério 8: com contas, "desativar" desativa em vez de apagar', () => {
    const { fixture, service } = montar({ apagar: emUso(), escolha: { acao: 'desativar' } });
    fixture.componentInstance['apagarCategoria'](ALUGUEL);
    expect(service.moverCategoria).not.toHaveBeenCalled();
    expect(service.editarCategoria).toHaveBeenCalledWith(21, { ativa: false });
  });

  it('outro erro só mostra a mensagem', () => {
    const { fixture, modal, toast } = montar({
      apagar: throwError(
        () => new HttpErrorResponse({ status: 400, error: { detail: 'Não pode.' } }),
      ),
    });
    fixture.componentInstance['apagarCategoria'](ALUGUEL);
    expect(modal.abrir).not.toHaveBeenCalled();
    expect(toast.erro).toHaveBeenCalled();
  });
});
