import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { of } from 'rxjs';

import { reais } from '../../../contracts/financeiro/financeiro.contracts';
import {
  EntregaFinanceira,
  LicitacaoFinanceiro,
} from '../../../contracts/financeiro/licitacao.contracts';
import { LucroLicitacao } from '../../../contracts/financeiro/gestao.contracts';
import { FinanceiroService } from '../../../services/financeiro/financeiro.service';
import { GestaoFinanceiroService } from '../../../services/financeiro/gestao-financeiro.service';
import { LicitacaoFinanceiroService } from '../../../services/financeiro/licitacao-financeiro.service';
import { DocumentoFinanceiro } from '../../../contracts/licitacoes/documento-financeiro.contracts';
import { DocumentosFinanceirosService } from '../../../services/licitacoes/documentos-financeiros.service';
import { ModalService } from '../../../shared/overlay/modal.service';
import { DocumentoModalComponent } from './documento-modal.component';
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

// O exemplo do Cotador: R$ 100 + 8% transporte + 10% tributos + 35% = 158,89.
function linha(
  parte: LucroLicitacao['linhas'][number]['parte'],
  rotulo: string,
  previsto: string,
  real: string,
  diferenca: string,
  percentual: string | null,
) {
  return { parte, rotulo, previsto, real, diferenca, percentual };
}

const LUCRO: LucroLicitacao = {
  licitacao: 12,
  tem_cotacao: true,
  centro_custo: { id: 7, nome: 'Pregão 61/2026' },
  parcial: false,
  linhas: [
    linha('venda', 'Venda', '158.89', '158.89', '0.00', '0.0'),
    linha('produto', 'Produto', '100.00', '110.00', '10.00', '10.0'),
    linha('frete', 'Frete', '8.00', '8.00', '0.00', '0.0'),
    linha('outros', 'Outros custos', '0.00', '0.00', '0.00', null),
    linha('tributos', 'Tributos', '15.89', '15.89', '0.00', '0.0'),
    linha('lucro', 'Lucro', '35.00', '25.00', '-10.00', '-28.6'),
  ],
  itens: [],
};

const DOC_PORTAL: DocumentoFinanceiro = {
  id: 70,
  tipo: 'empenho',
  tipo_rotulo: 'Empenho',
  numero: '2026NE000632',
  data: '2026-11-10',
  valor: '1500.00',
  vigente_ate: null,
  item_numero: '49',
  fonte: 'transparencia',
  fonte_rotulo: 'Portal da Transparência',
  orgao_pagador: 'DEPARTAMENTO X (UG 170485) · Fundo Y',
  criado_em: '2026-11-10T10:00:00Z',
};

const DOC_MANUAL: DocumentoFinanceiro = {
  ...DOC_PORTAL,
  id: 71,
  tipo: 'contrato',
  tipo_rotulo: 'Contrato',
  numero: '12/2026',
  item_numero: null,
  fonte: 'manual',
  fonte_rotulo: 'Manual',
  orgao_pagador: null,
};

describe('LicitacaoFinanceiroPage', () => {
  afterEach(() => TestBed.resetTestingModule());

  function montar(lucro: LucroLicitacao = LUCRO) {
    const gestao = { lucro: vi.fn(() => of(lucro)) };
    const service = {
      resumo: vi.fn(() => of(DADOS)),
      salvarPrazo: vi.fn(() => of(DADOS)),
      ligar: vi.fn(() => of(ENTREGA)),
    };
    const modal = { abrir: vi.fn(() => of(false)), confirmar: vi.fn(() => of(true)) };
    const documentos = {
      daLicitacao: vi.fn(() => of([DOC_PORTAL, DOC_MANUAL])),
      apagar: vi.fn(() => of(undefined)),
    };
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
        { provide: GestaoFinanceiroService, useValue: gestao },
        { provide: DocumentosFinanceirosService, useValue: documentos },
      ],
    });
    const fixture = TestBed.createComponent(LicitacaoFinanceiroPage);
    fixture.detectChanges();
    return {
      fixture,
      service,
      modal,
      gestao,
      documentos,
      el: fixture.nativeElement as HTMLElement,
    };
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

  it('GEN-112 critério 6: lucro previsto × real por parte, com a diferença', () => {
    const { el, gestao } = montar();
    expect(gestao.lucro).toHaveBeenCalledWith(12);
    const tabela = el.querySelector('.lucro table')!;
    const linhas = [...tabela.querySelectorAll('tbody tr')].map((tr) =>
      tr.querySelector('th')?.textContent?.trim(),
    );
    expect(linhas).toEqual(['Venda', 'Produto', 'Frete', 'Outros custos', 'Tributos', 'Lucro']);
    const lucro = tabela.querySelector('tbody tr.total')!;
    expect(lucro.textContent).toContain(reais('35.00'));
    expect(lucro.textContent).toContain(reais('25.00'));
    expect(lucro.textContent).toContain('-28,6%');
    expect(lucro.querySelector('td.negativo')).not.toBeNull();
    // Previsto zero: sem percentual.
    expect(tabela.textContent).toContain('(—)');
    expect(el.querySelector('.lucro .selo.parcial')).toBeNull();
  });

  it('GEN-112 critério 7: com conta em aberto, o real aparece "Parcial"', () => {
    const { el } = montar({ ...LUCRO, parcial: true });
    expect(el.querySelector('.lucro .selo.parcial')?.textContent).toContain('Parcial');
    expect(el.querySelector('.lucro')?.textContent).toContain('o real vai mudar');
  });

  it('GEN-98: mostra os documentos com o órgão pagador', () => {
    const { el, documentos } = montar();
    expect(documentos.daLicitacao).toHaveBeenCalledWith(12);
    const linhas = [...el.querySelectorAll('.documentos tbody tr')];
    expect(linhas.length).toBe(2);
    expect(linhas[0].textContent).toContain('2026NE000632');
    expect(linhas[0].textContent).toContain('DEPARTAMENTO X (UG 170485) · Fundo Y');
    expect(linhas[0].textContent).toContain(reais('1500.00'));
    expect(linhas[1].textContent).toContain('Todos');
  });

  it('GEN-98: só o lançado à mão tem "Apagar", e pede confirmação', () => {
    const { el, documentos, modal } = montar();
    const linhas = [...el.querySelectorAll('.documentos tbody tr')];
    expect(linhas[0].textContent).not.toContain('Apagar');
    (linhas[1].querySelector('app-button button') as HTMLButtonElement).click();
    expect(modal.confirmar).toHaveBeenCalled();
    expect(documentos.apagar).toHaveBeenCalledWith(71);
  });

  it('GEN-98: "Lançar documento" abre o formulário da licitação', () => {
    const { el, modal } = montar();
    const botao = [...el.querySelectorAll('.documentos app-button button')].find((b) =>
      b.textContent?.includes('Lançar documento'),
    ) as HTMLButtonElement;
    botao.click();
    expect(modal.abrir).toHaveBeenCalledWith(DocumentoModalComponent, { salva: 12 });
  });
});
