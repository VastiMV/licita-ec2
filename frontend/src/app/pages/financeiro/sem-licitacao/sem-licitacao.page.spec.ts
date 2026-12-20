import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { of } from 'rxjs';

import {
  DocumentoSemLicitacao,
  LicitacaoParaLigar,
} from '../../../contracts/licitacoes/documento-financeiro.contracts';
import { DocumentosFinanceirosService } from '../../../services/licitacoes/documentos-financeiros.service';
import { ToastService } from '../../../shared/ui/toast/toast.service';
import { SemLicitacaoPage } from './sem-licitacao.page';

const SOLTO: DocumentoSemLicitacao = {
  id: 42,
  tipo: 'empenho',
  tipo_rotulo: 'Empenho',
  numero: '2026NE000632',
  data: '2026-11-10',
  valor: '1500.00',
  vigente_ate: null,
  item_numero: null,
  fonte: 'transparencia',
  fonte_rotulo: 'Portal da Transparência',
  orgao_pagador: 'DEPARTAMENTO X (UG 170485) · Fundo Y',
  criado_em: '2026-11-10T10:00:00Z',
  processo: '00054-00061297/2026-38',
  observacao: 'Pregão 56/2026',
  codigo_ug: '170485',
};

const LICITACOES: readonly LicitacaoParaLigar[] = [
  { id: 1, rotulo: 'Pregão 10/2026', orgao: 'Órgão A', uasg: '111', ganhou: true, itens: [] },
  {
    id: 2,
    rotulo: 'Pregão 56/2026',
    orgao: 'Órgão B',
    uasg: '170485',
    ganhou: true,
    itens: [
      { numero: '3', ganhou: false },
      { numero: '49', ganhou: true },
    ],
  },
];

describe('SemLicitacaoPage (GEN-98)', () => {
  afterEach(() => TestBed.resetTestingModule());

  function montar(docs: readonly DocumentoSemLicitacao[] = [SOLTO], documento = '') {
    const service = {
      semLicitacao: vi.fn(() => of(docs)),
      licitacoesParaLigar: vi.fn(() => of(LICITACOES)),
      ligar: vi.fn(() => of(SOLTO)),
    };
    const toast = { sucesso: vi.fn(), erro: vi.fn() };
    TestBed.configureTestingModule({
      imports: [SemLicitacaoPage],
      providers: [
        provideRouter([]),
        {
          provide: ActivatedRoute,
          useValue: {
            snapshot: { queryParamMap: convertToParamMap(documento ? { documento } : {}) },
          },
        },
        { provide: DocumentosFinanceirosService, useValue: service },
        { provide: ToastService, useValue: toast },
      ],
    });
    const fixture = TestBed.createComponent(SemLicitacaoPage);
    fixture.detectChanges();
    return { fixture, service, toast, el: fixture.nativeElement as HTMLElement };
  }

  const selects = (el: HTMLElement) => [...el.querySelectorAll('select')] as HTMLSelectElement[];
  const escolher = (select: HTMLSelectElement, valor: string) => {
    select.value = valor;
    select.dispatchEvent(new Event('change'));
  };

  it('mostra o documento com órgão pagador, processo e observação', () => {
    const { el } = montar();
    const card = el.querySelector('#documento-42')!;
    expect(card.textContent).toContain('Empenho 2026NE000632');
    expect(card.textContent).toContain('DEPARTAMENTO X (UG 170485) · Fundo Y');
    expect(card.textContent).toContain('00054-00061297/2026-38');
    expect(card.textContent).toContain('Pregão 56/2026');
  });

  it('a licitação da mesma UG vem primeiro, marcada', () => {
    const { el } = montar();
    const opcoes = [...selects(el)[0].querySelectorAll('option')].filter((o) => o.value);
    expect(opcoes[0].textContent).toContain('Mesma UG');
    expect(opcoes[0].value).toBe('2');
  });

  it('escolher licitação e item e ligar', () => {
    const { el, fixture, service } = montar();
    escolher(selects(el)[0], '2');
    fixture.detectChanges();
    escolher(selects(el)[1], '49');
    fixture.detectChanges();
    (el.querySelector('#documento-42 app-button button') as HTMLButtonElement).click();
    expect(service.ligar).toHaveBeenCalledWith(42, { oportunidade_id: 2, item_numero: '49' });
    expect(service.semLicitacao).toHaveBeenCalledTimes(2);
  });

  it('sem licitação escolhida, não liga e avisa', () => {
    const { el, service, toast } = montar();
    (el.querySelector('#documento-42 app-button button') as HTMLButtonElement).click();
    expect(service.ligar).not.toHaveBeenCalled();
    expect(toast.erro).toHaveBeenCalledWith('Escolha a licitação.');
  });

  it('o aviso do sino destaca o documento', () => {
    const { el } = montar([SOLTO], '42');
    expect(el.querySelector('#documento-42')!.classList.contains('destaque')).toBe(true);
  });

  it('documento do aviso já ligado: diz isso', () => {
    const { el } = montar([], '42');
    expect(el.textContent).toContain('já foi ligado');
    expect(el.textContent).toContain('Tudo ligado');
  });
});
