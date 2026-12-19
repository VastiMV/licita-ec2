import { DIALOG_DATA, DialogRef } from '@angular/cdk/dialog';
import { TestBed } from '@angular/core/testing';

import { MotivoModalComponent } from './motivo-modal.component';

describe('MotivoModalComponent', () => {
  afterEach(() => TestBed.resetTestingModule());

  function montar() {
    const ref = { close: vi.fn() };
    TestBed.configureTestingModule({
      imports: [MotivoModalComponent],
      providers: [
        { provide: DialogRef, useValue: ref },
        {
          provide: DIALOG_DATA,
          useValue: { titulo: 'Cancelar', mensagem: 'x', confirmar: 'Cancelar conta' },
        },
      ],
    });
    const fixture = TestBed.createComponent(MotivoModalComponent);
    fixture.detectChanges();
    return { fixture, ref };
  }

  const confirmar = (el: HTMLElement) => {
    const botoes = el.querySelectorAll('app-button button');
    (botoes[botoes.length - 1] as HTMLButtonElement).click();
  };

  it('sem motivo não confirma', () => {
    const { fixture, ref } = montar();
    confirmar(fixture.nativeElement);
    fixture.detectChanges();
    expect(ref.close).not.toHaveBeenCalled();
    expect(fixture.nativeElement.textContent).toContain('Escreva o motivo.');
  });

  it('com motivo fecha devolvendo o texto', async () => {
    const { fixture, ref } = montar();
    const area = fixture.nativeElement.querySelector('textarea') as HTMLTextAreaElement;
    area.value = '  duplicada ';
    area.dispatchEvent(new Event('input'));
    await fixture.whenStable();
    confirmar(fixture.nativeElement);
    expect(ref.close).toHaveBeenCalledWith('duplicada');
  });
});
