import { Component, OnInit, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';

import { reais } from '../../../contracts/financeiro/financeiro.contracts';
import {
  CHAVES_RESULTADO,
  ChaveResultado,
  ResultadoMes,
} from '../../../contracts/financeiro/relatorios.contracts';
import { RelatoriosFinanceiroService } from '../../../services/financeiro/relatorios-financeiro.service';
import { ButtonComponent } from '../../../shared/ui/button/button.component';
import { IconComponent } from '../../../shared/ui/icon/icon.component';
import { ToastService } from '../../../shared/ui/toast/toast.service';
import { mensagemDeErro } from '../../financeiro/modais/conta-modal.component';
import { nomeDoMes } from '../relatorios.page';

/** "2026-03" do mês de hoje. */
export function mesAtual(hoje = new Date()): string {
  return `${hoje.getFullYear()}-${String(hoje.getMonth() + 1).padStart(2, '0')}`;
}

/** Resultado do mês (GEN-113, critérios 7 e 9): receitas − custos −
 * despesas por grupo e categoria do plano de contas, em caixa ou em
 * competência. E a planilha para o contador, na mesma chave. */
@Component({
  selector: 'app-resultado-page',
  imports: [RouterLink, ButtonComponent, IconComponent],
  templateUrl: './resultado.page.html',
  styleUrl: './resultado.page.scss',
})
export class ResultadoPage implements OnInit {
  private readonly service = inject(RelatoriosFinanceiroService);
  private readonly toast = inject(ToastService);

  protected readonly reais = reais;
  protected readonly nomeDoMes = nomeDoMes;
  protected readonly chaves = CHAVES_RESULTADO;
  protected readonly mes = signal(mesAtual());
  protected readonly chave = signal<ChaveResultado>('caixa');
  protected readonly dados = signal<ResultadoMes | null>(null);
  protected readonly erro = signal(false);
  protected readonly inicio = signal(mesAtual());
  protected readonly fim = signal(mesAtual());
  protected readonly exportando = signal(false);

  ngOnInit(): void {
    this.carregar();
  }

  protected mudarMes(valor: string): void {
    if (!valor) return;
    this.mes.set(valor);
    this.carregar();
  }

  protected mudarChave(valor: ChaveResultado): void {
    this.chave.set(valor);
    this.carregar();
  }

  protected numero(valor: string): number {
    return Number(valor);
  }

  protected exportar(): void {
    this.exportando.set(true);
    this.service.exportar(this.inicio(), this.fim(), this.chave()).subscribe({
      next: ({ conteudo, nome }) => {
        this.exportando.set(false);
        salvarArquivo(conteudo, nome);
      },
      error: (e) => {
        this.exportando.set(false);
        lerErroDoBlob(e).then((m) => this.toast.erro(m));
      },
    });
  }

  private carregar(): void {
    this.erro.set(false);
    this.service.resultado(this.mes(), this.chave()).subscribe({
      next: (d) => this.dados.set(d),
      error: () => {
        this.dados.set(null);
        this.erro.set(true);
      },
    });
  }
}

/** O arquivo vem por fetch autenticado (o token vai no header), então o
 * download é montado aqui a partir do blob. */
function salvarArquivo(conteudo: Blob, nome: string): void {
  const url = URL.createObjectURL(conteudo);
  const link = document.createElement('a');
  link.href = url;
  link.download = nome;
  link.click();
  URL.revokeObjectURL(url);
}

/** O erro do download vem como Blob: lê o `detail` de dentro dele. */
async function lerErroDoBlob(erro: unknown): Promise<string> {
  const corpo = (erro as { error?: unknown })?.error;
  if (corpo instanceof Blob) {
    try {
      const detalhe = JSON.parse(await corpo.text())?.detail;
      if (typeof detalhe === 'string') return detalhe;
    } catch {
      // não é JSON: cai na mensagem padrão
    }
    return 'Não foi possível gerar a planilha.';
  }
  return mensagemDeErro(erro as { error?: unknown });
}
