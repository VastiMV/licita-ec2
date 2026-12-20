import { ComponentFixture, TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { of } from 'rxjs';

import { EstadoSentinelaResponse } from '../../contracts/sentinela/sentinela.contracts';
import { NotificacoesResponse } from '../../contracts/notificacoes/notificacoes.contracts';
import { ModalService } from '../../shared/overlay/modal.service';
import { EmpresasService } from '../../services/empresas/empresas.service';
import { NotificacoesService } from '../../services/notificacoes/notificacoes.service';
import { RadarService } from '../../services/licitacoes/radar.service';
import { SentinelaService } from '../../services/sentinela/sentinela.service';
import { TopoStatusComponent, chamadaDoTitulo, vigiaDe } from './topo-status.component';

// GEN-104 (19/11/2026): o sino em duas partes.
const AVISOS: NotificacoesResponse = {
  nao_lidas: 1,
  para_saber_nao_lidas: 1,
  precisa: [
    {
      id: 8,
      tipo: 'mensagem',
      nivel: 'alerta',
      titulo: 'Mensagem do pregoeiro · Pregão 61/2026 · item 22',
      texto: 'Enviar a proposta ajustada em até 2 horas.',
      oportunidade_id: 20,
      criada_em: '2026-11-19T11:00:00Z',
      lida: false,
    },
  ],
  para_saber: [
    {
      id: 7,
      tipo: 'resultado',
      nivel: 'info',
      titulo: 'Resultado · Dispensa 12/2026 · 2 itens',
      texto: 'Item 2: EMPRESA X · Marca Y · R$ 1.250,00\nItem 3: EMPRESA Z · R$ 3,33',
      oportunidade_id: 17,
      criada_em: '2026-11-19T10:00:00Z',
      lida: false,
    },
  ],
};

describe('TopoStatusComponent', () => {
  let fixture: ComponentFixture<TopoStatusComponent>;
  let el: HTMLElement;
  let avisos: {
    listar: ReturnType<typeof vi.fn>;
    marcarLidas: ReturnType<typeof vi.fn>;
    testarTelegram: ReturnType<typeof vi.fn>;
  };
  let modal: { abrir: ReturnType<typeof vi.fn> };

  beforeEach(() => {
    avisos = {
      listar: vi.fn(() => of(AVISOS)),
      marcarLidas: vi.fn(() => of({ ok: true })),
      testarTelegram: vi.fn(() => of({ ligado: true, enviados: 2, chats: 2 })),
    };
    modal = { abrir: vi.fn(() => of(undefined)) };
    TestBed.configureTestingModule({
      imports: [TopoStatusComponent],
      providers: [
        provideRouter([]),
        { provide: NotificacoesService, useValue: avisos },
        { provide: ModalService, useValue: modal },
        { provide: RadarService, useValue: { total: () => of(12) } },
        {
          provide: SentinelaService,
          useValue: {
            estado: () =>
              of({
                estado: 'nao_instalada',
                ultimo_pulso: null,
                ultima_captura: null,
                detalhe: '',
              }),
          },
        },
        {
          provide: EmpresasService,
          useValue: {
            opcoes: () =>
              of([{ id: 1, nome: 'Inside Solutions Ltda', cnpj_formatado: '22.015.414/0001-27' }]),
          },
        },
      ],
    });
    fixture = TestBed.createComponent(TopoStatusComponent);
    fixture.detectChanges();
    el = fixture.nativeElement as HTMLElement;
  });

  const clicar = (seletor: string) => {
    (el.querySelector(seletor) as HTMLButtonElement).click();
    fixture.detectChanges();
  };

  it('mostra a empresa, o Radar, a Sentinela e o sino', () => {
    expect(el.querySelector('.empresa')?.textContent).toContain(
      'Inside Solutions Ltda · CNPJ 22.015.414/0001-27',
    );
    expect(el.querySelector('.radar')?.getAttribute('href')).toBe('/radar');
    expect(el.querySelector('.sentinela')?.textContent).toContain('não instalada');
    expect(el.querySelector('.sino')).toBeTruthy();
  });

  it('o Radar mostra quantas sugestões há e leva à lista (GEN-68)', async () => {
    await new Promise((r) => setTimeout(r, 0));
    fixture.detectChanges();

    expect(el.querySelector('.radar .selo')?.textContent).toContain('12');
    expect(el.querySelector('.radar')?.textContent).not.toContain('em breve');
  });

  it('a Sentinela não finge que está lendo', () => {
    expect(el.querySelector('.sentinela')?.textContent).not.toContain('há');
    expect(el.querySelector('.sentinela .ponto.verde')).toBeNull();
  });

  it('clicar abre o painel que explica; clicar de novo fecha', () => {
    clicar('.sentinela');
    expect(el.querySelector('.painel')?.textContent).toContain('Instale no Chrome');

    clicar('.sentinela');
    expect(el.querySelector('.painel')).toBeNull();
  });

  it('só um painel aberto por vez', () => {
    clicar('.sentinela');
    clicar('.sino');

    const paineis = el.querySelectorAll('.painel');
    expect(paineis.length).toBe(1);
    expect(paineis[0].textContent).toContain('Nenhum aviso ainda');
  });

  const avisosChegarem = async () => {
    await new Promise((r) => setTimeout(r, 0));
    fixture.detectChanges();
  };

  it('o número conta só "Precisa de você" e o urgente vem em cima', async () => {
    await avisosChegarem();
    expect(el.querySelector('.sino .contador')?.textContent?.trim()).toBe('1');

    clicar('.sino');

    expect(el.querySelector('.parte.precisa')?.textContent).toContain('Precisa de você · 1');
    const itens = [...el.querySelectorAll('.aviso')];
    expect(itens.length).toBe(1);
    expect(itens[0].textContent).toContain('pregoeiro');
    expect(el.querySelector('.parte.para-saber')?.textContent).toContain('1 novos · mostrar');
  });

  it('"Para saber" começa recolhido e abre com um clique', async () => {
    await avisosChegarem();
    clicar('.sino');
    clicar('.parte.para-saber .link');

    const itens = [...el.querySelectorAll('.aviso')];
    expect(itens.length).toBe(2);
    expect(itens[1].textContent).toContain('Item 3: EMPRESA Z');
  });

  it('com urgente novo o sino treme e o título pisca; abrir o sino para', async () => {
    vi.useFakeTimers();
    try {
      document.title = 'Licita';
      fixture.destroy();
      fixture = TestBed.createComponent(TopoStatusComponent);
      fixture.detectChanges();
      el = fixture.nativeElement as HTMLElement;
      await vi.advanceTimersByTimeAsync(0);
      fixture.detectChanges();

      expect(el.querySelector('.sino')?.classList).toContain('chamando');
      await vi.advanceTimersByTimeAsync(1000);
      expect(document.title).toBe('🔴 Pregoeiro! · Licita');
      await vi.advanceTimersByTimeAsync(1000);
      expect(document.title).toBe('Licita');

      clicar('.sino');
      await vi.advanceTimersByTimeAsync(3000);
      expect(el.querySelector('.sino')?.classList).not.toContain('chamando');
      expect(document.title).toBe('Licita');
    } finally {
      vi.useRealTimers();
    }
  });

  it('o que grita no título, por tipo', () => {
    expect(chamadaDoTitulo('mensagem')).toBe('Pregoeiro!');
    expect(chamadaDoTitulo('convocacao')).toBe('Convocação!');
    expect(chamadaDoTitulo('situacao')).toBe('Atenção!');
    expect(chamadaDoTitulo('sentinela')).toBe('Sentinela parada!');
  });

  it('clicar num resultado abre o relatório e marca como lido', async () => {
    await avisosChegarem();
    clicar('.sino');
    clicar('.parte.para-saber .link');
    (el.querySelectorAll('.aviso')[1] as HTMLButtonElement).click();
    fixture.detectChanges();
    await new Promise((r) => setTimeout(r, 50));

    expect(avisos.marcarLidas).toHaveBeenCalledWith([7]);
    expect(modal.abrir).toHaveBeenCalledWith(expect.anything(), {
      id: 17,
      titulo: AVISOS.para_saber[0].titulo,
    });
  });

  it('aviso "sem licitação" abre a lista já no documento (GEN-98)', async () => {
    avisos.listar.mockReturnValue(
      of({
        ...AVISOS,
        para_saber: [
          {
            id: 9,
            tipo: 'financeiro',
            nivel: 'aviso',
            titulo: 'Empenho sem licitação · 2026NE000632',
            texto: 'Ligue à mão.',
            oportunidade_id: null,
            documento_id: 42,
            criada_em: '2026-12-20T10:00:00Z',
            lida: false,
          },
        ],
      }),
    );
    const router = TestBed.inject(Router);
    const navegar = vi.spyOn(router, 'navigate').mockResolvedValue(true);
    fixture = TestBed.createComponent(TopoStatusComponent);
    fixture.detectChanges();
    el = fixture.nativeElement as HTMLElement;
    await avisosChegarem();
    clicar('.sino');
    clicar('.parte.para-saber .link');
    (el.querySelectorAll('.aviso')[1] as HTMLButtonElement).click();

    expect(navegar).toHaveBeenCalledWith(['/financeiro/sem-licitacao'], {
      queryParams: { documento: 42 },
    });
  });

  it('"Testar Telegram" diz para quantos foi', async () => {
    await avisosChegarem();
    clicar('.sino');
    clicar('.telegram .link');

    expect(el.querySelector('.telegram')?.textContent).toContain(
      'Teste enviado para 2 de 2 pessoas',
    );
  });

  it('marcar todos como lidos', async () => {
    await avisosChegarem();
    clicar('.sino');
    clicar('.avisos-topo .link');

    expect(avisos.marcarLidas).toHaveBeenCalledWith();
  });
});

describe('vigiaDe (o botão da Sentinela)', () => {
  const agora = new Date('2026-11-09T10:30:00-03:00');
  const estado = (e: Partial<EstadoSentinelaResponse>): EstadoSentinelaResponse => ({
    estado: 'ok',
    ultimo_pulso: '2026-11-09T10:28:00-03:00',
    ultima_captura: '2026-11-09T10:10:00-03:00',
    detalhe: '',
    ...e,
  });

  it('lendo: verde, com há quanto tempo', () => {
    const v = vigiaDe(estado({}), agora);

    expect(v.classe).toBe('ok');
    expect(v.texto).toBe('há 2 min');
    expect(v.explicacao).toContain('Última leitura há 20 min');
  });

  it('sessão caiu: âmbar, pedindo o Carlinhos', () => {
    const v = vigiaDe(
      estado({ estado: 'precisa_de_voce', detalhe: 'A sessão do Compras.gov caiu' }),
      agora,
    );

    expect(v.classe).toBe('atencao');
    expect(v.texto).toBe('precisa de você');
    expect(v.explicacao).toContain('A sessão do Compras.gov caiu');
  });

  it('calada em horário de trabalho: vermelho', () => {
    const v = vigiaDe(
      estado({ estado: 'parada', ultimo_pulso: '2026-11-09T10:00:00-03:00' }),
      agora,
    );

    expect(v.classe).toBe('parada');
    expect(v.texto).toBe('parada há 30 min');
  });

  it('nunca falou (ou sem resposta do Licita): não instalada, nunca verde', () => {
    expect(vigiaDe(null, agora).texto).toBe('não instalada');
    expect(vigiaDe(null, agora).classe).toBe('atencao');
  });
});
