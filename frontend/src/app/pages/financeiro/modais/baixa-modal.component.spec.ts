import { DIALOG_DATA, DialogRef } from '@angular/cdk/dialog';
import { TestBed } from '@angular/core/testing';
import { of } from 'rxjs';

import { Conferencia, Conta } from '../../../contracts/financeiro/financeiro.contracts';
import { FinanceiroService } from '../../../services/financeiro/financeiro.service';
import { BaixaModalComponent } from './baixa-modal.component';

const CONTA: Conta = {
  id: 5,
  natureza: 'pagar',
  descricao: 'NF 110 SupraPet',
  valor: '4000.00',
  valor_pago: '0.00',
  em_aberto: '4000.00',
  vencimento: '2026-03-20',
  situacao: 'aberta',
  situacao_rotulo: 'Em aberto',
  parcela: 1,
  parcelas: 1,
  repete: null,
  observacao: '',
  cancelada_em: null,
  motivo_cancelamento: '',
  fornecedor: { id: 3, nome: 'SupraPet Comércio de Rações Ltda', cnpj: '45723174000110' },
  sugestao_pix: { chave: 'pix@fornecedor.com', fornecedor: 'SupraPet' },
  categoria: { id: 1, nome: 'Outras despesas' },
  centro_custo: { id: 1, nome: 'Geral' },
};

function conferencia(
  resultado: Conferencia['resultado'],
  extra: Partial<Conferencia> = {},
): Conferencia {
  return {
    id: 9,
    resultado,
    mensagem: {
      liberada: 'Conferido. Pode pagar.',
      divergente: 'O boleto tem diferenças. Para seguir, escreva o motivo.',
      bloqueada: 'O banco vai pagar para OUTRA empresa: não pague.',
    }[resultado],
    divergencias: [],
    tipo_boleto: 'bancario',
    banco: '341',
    valor_lido: '4000.00',
    vencimento_lido: '2026-03-20',
    ...extra,
  };
}

describe('BaixaModalComponent (GEN-111)', () => {
  afterEach(() => TestBed.resetTestingModule());

  function montar(conta: Conta = CONTA, resposta: Conferencia = conferencia('liberada')) {
    const ref = { close: vi.fn() };
    const service = {
      contasBancarias: vi.fn(() => of([{ id: 1, nome: 'Banco PJ', saldo_atual: '100.00' }])),
      lerBoleto: vi.fn(() =>
        of({
          tipo: 'bancario',
          banco: '341',
          banco_nome: 'Itaú',
          valor: '4000.00',
          vencimento: '2026-03-20',
        }),
      ),
      conferir: vi.fn(() => of(resposta)),
      baixar: vi.fn(() => of(conta)),
    };
    TestBed.configureTestingModule({
      imports: [BaixaModalComponent],
      providers: [
        { provide: DialogRef, useValue: ref },
        { provide: DIALOG_DATA, useValue: { conta } },
        { provide: FinanceiroService, useValue: service },
      ],
    });
    const fixture = TestBed.createComponent(BaixaModalComponent);
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    const escolher = (forma: string) => {
      fixture.componentInstance['form'].controls.forma.setValue(forma as never);
      fixture.detectChanges();
    };
    const digitar = (indice: number, valor: string) => {
      const input = el.querySelectorAll('input.texto')[indice] as HTMLInputElement;
      input.value = valor;
      input.dispatchEvent(new Event('input'));
      fixture.detectChanges();
    };
    const botao = (texto: string) =>
      [...el.querySelectorAll('app-button button')].find((b) =>
        b.textContent?.includes(texto),
      ) as HTMLButtonElement;
    const clicar = (texto: string) => {
      botao(texto).click();
      fixture.detectChanges();
    };
    return { fixture, el, ref, service, escolher, digitar, botao, clicar };
  }

  it('a pagar não paga sem escolher a forma', () => {
    const { botao } = montar();
    expect(botao('Pagar').disabled).toBe(true);
  });

  it('critério 5: favorecido diferente mostra "não pague" e não deixa pagar', () => {
    const t = montar(CONTA, conferencia('bloqueada'));
    t.escolher('boleto');
    t.digitar(0, '34191.79001 01043.510047 91020.150008 1 89110000041240');
    t.digitar(1, 'OUTRA EMPRESA PAGAMENTOS');
    t.digitar(2, '11.444.777/0001-61');
    t.clicar('Conferir');
    expect(t.service.conferir).toHaveBeenCalledWith(
      5,
      expect.objectContaining({
        forma: 'boleto',
        favorecido_nome: 'OUTRA EMPRESA PAGAMENTOS',
        favorecido_documento: '11.444.777/0001-61',
      }),
    );
    expect(t.el.querySelector('.conferencia.bloqueada')?.textContent).toContain('NÃO PAGUE');
    expect(t.botao('Pagar').disabled).toBe(true);
  });

  it('liberada: paga mandando a forma e a conferência', () => {
    const t = montar();
    t.escolher('boleto');
    t.digitar(0, '123');
    t.digitar(1, 'SUPRAPET');
    t.digitar(2, '45.***.***/0001-10');
    t.clicar('Conferir');
    expect(t.el.querySelector('.conferencia.ok')).not.toBeNull();
    t.clicar('Pagar');
    expect(t.service.baixar).toHaveBeenCalledWith(
      5,
      expect.objectContaining({ forma: 'boleto', conferencia: 9, conta_bancaria: 1 }),
    );
  });

  it('mudar o favorecido depois de conferir pede nova conferência', () => {
    const t = montar();
    t.escolher('pix');
    t.digitar(0, 'SUPRAPET');
    t.digitar(1, '45.***.***/0001-10');
    t.clicar('Conferir');
    expect(t.botao('Pagar').disabled).toBe(false);
    t.digitar(1, '46.***.***/0001-10');
    expect(t.botao('Pagar').disabled).toBe(true);
  });

  it('critério 13: divergência pede motivo e confere de novo com ele', () => {
    const t = montar(
      CONTA,
      conferencia('divergente', {
        divergencias: ['o boleto é de R$ 4000.00, a conta tem R$ 3800.00'],
      }),
    );
    t.escolher('boleto');
    t.digitar(0, '123');
    t.digitar(1, 'SUPRAPET');
    t.digitar(2, '45.***.***/0001-10');
    t.clicar('Conferir');
    expect(t.el.textContent).toContain('R$ 3800.00');
    const motivo = t.el.querySelector('.divergente textarea') as HTMLTextAreaElement;
    motivo.value = 'juros combinados';
    motivo.dispatchEvent(new Event('input'));
    t.clicar('Seguir com o motivo');
    expect(t.service.conferir).toHaveBeenLastCalledWith(
      5,
      expect.objectContaining({ motivo: 'juros combinados' }),
    );
  });

  it('critério 6: PIX mostra a chave do cadastro', () => {
    const t = montar();
    t.escolher('pix');
    expect(t.el.textContent).toContain('pix@fornecedor.com');
  });

  it('sem fornecedor, boleto e PIX avisam e não conferem', () => {
    const t = montar({ ...CONTA, fornecedor: null, sugestao_pix: null });
    t.escolher('pix');
    expect(t.el.textContent).toContain('Esta conta não tem fornecedor');
    expect(t.botao('Conferir').disabled).toBe(true);
  });

  it('transferência paga como antes, sem conferência', () => {
    const t = montar();
    t.escolher('transferencia');
    t.clicar('Pagar');
    expect(t.service.conferir).not.toHaveBeenCalled();
    expect(t.service.baixar).toHaveBeenCalledWith(
      5,
      expect.objectContaining({ forma: 'transferencia', conferencia: null }),
    );
  });

  it('recebimento não pede forma nem conferência', () => {
    const t = montar({ ...CONTA, natureza: 'receber' });
    expect(t.el.textContent).not.toContain('Como vai pagar');
    t.clicar('Receber');
    expect(t.service.baixar).toHaveBeenCalledWith(5, expect.objectContaining({ forma: '' }));
  });

  it('GEN-112: recebimento manda o valor retido; conta a pagar manda zero', () => {
    const t = montar({ ...CONTA, natureza: 'receber' });
    expect(t.el.textContent).toContain('retido');
    t.fixture.componentInstance['form'].patchValue({ valor_retido: 150 });
    t.clicar('Receber');
    expect(t.service.baixar).toHaveBeenCalledWith(
      5,
      expect.objectContaining({ valor_retido: '150.00' }),
    );

    TestBed.resetTestingModule();
    const p = montar();
    expect(p.el.textContent).not.toContain('retido');
    p.escolher('transferencia');
    p.clicar('Pagar');
    expect(p.service.baixar).toHaveBeenCalledWith(
      5,
      expect.objectContaining({ valor_retido: '0.00' }),
    );
  });
});
