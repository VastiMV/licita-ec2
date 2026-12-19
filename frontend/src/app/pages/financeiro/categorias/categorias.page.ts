import { HttpErrorResponse } from '@angular/common/http';
import { Component, OnInit, inject, signal } from '@angular/core';
import { Observable } from 'rxjs';

import {
  Categoria,
  CentroCusto,
  GrupoCategorias,
  TIPOS_CATEGORIA,
} from '../../../contracts/financeiro/gestao.contracts';
import { GestaoFinanceiroService } from '../../../services/financeiro/gestao-financeiro.service';
import { ModalService } from '../../../shared/overlay/modal.service';
import { ButtonComponent } from '../../../shared/ui/button/button.component';
import { IconComponent } from '../../../shared/ui/icon/icon.component';
import { ToastService } from '../../../shared/ui/toast/toast.service';
import { mensagemDeErro } from '../modais/conta-modal.component';
import {
  ApagarModalComponent,
  ApagarModalDados,
  ApagarModalResultado,
} from './apagar-modal.component';
import { NomeModalComponent, NomeModalDados, NomeModalResultado } from './nome-modal.component';

/** Plano de contas e centros de custo (GEN-112). Tudo configurável. Apagar
 * com contas abre a escolha "mover e apagar" ou "desativar" (critério 8). */
@Component({
  selector: 'app-categorias-page',
  imports: [ButtonComponent, IconComponent],
  templateUrl: './categorias.page.html',
  styleUrls: ['../financeiro.scss', './categorias.page.scss'],
})
export class CategoriasPage implements OnInit {
  private readonly service = inject(GestaoFinanceiroService);
  private readonly modal = inject(ModalService);
  private readonly toast = inject(ToastService);

  protected readonly grupos = signal<readonly GrupoCategorias[]>([]);
  protected readonly centros = signal<readonly CentroCusto[]>([]);

  ngOnInit(): void {
    this.service.categorias().subscribe((g) => this.grupos.set(g));
    this.service.centros().subscribe((c) => this.centros.set(c));
  }

  // ---------- categorias ----------

  protected novoGrupo(): void {
    this.pedirNome({
      titulo: 'Novo grupo',
      rotulo: 'Nome do grupo',
      opcoes: TIPOS_CATEGORIA,
      rotuloOpcao: 'Tipo',
    }).subscribe((r) => {
      if (!r) return;
      this.categorias(
        this.service.criarCategoria({ nome: r.nome, grupo: null, tipo: r.opcao as never }),
        'Grupo criado.',
      );
    });
  }

  protected novaCategoria(grupo: GrupoCategorias): void {
    this.pedirNome({ titulo: `Nova categoria em ${grupo.nome}`, rotulo: 'Nome' }).subscribe((r) => {
      if (!r) return;
      this.categorias(
        this.service.criarCategoria({ nome: r.nome, grupo: grupo.id }),
        'Categoria criada.',
      );
    });
  }

  protected renomear(categoria: Categoria): void {
    this.pedirNome({ titulo: 'Renomear', rotulo: 'Nome', valor: categoria.nome }).subscribe((r) => {
      if (!r) return;
      this.categorias(this.service.editarCategoria(categoria.id, { nome: r.nome }), 'Renomeada.');
    });
  }

  protected mudarGrupo(categoria: Categoria, evento: Event): void {
    const grupo = Number((evento.target as HTMLSelectElement).value);
    if (!grupo || grupo === categoria.grupo) return;
    this.categorias(this.service.editarCategoria(categoria.id, { grupo }), 'Categoria movida.');
  }

  protected gruposDoTipo(categoria: Categoria): readonly GrupoCategorias[] {
    return this.grupos().filter((g) => g.tipo === categoria.tipo);
  }

  protected ativar(categoria: Categoria, ativa: boolean): void {
    this.categorias(
      this.service.editarCategoria(categoria.id, { ativa }),
      ativa ? 'Categoria ativada.' : 'Categoria desativada.',
    );
  }

  protected apagarCategoria(categoria: Categoria): void {
    this.modal
      .confirmar({
        titulo: 'Apagar categoria',
        mensagem: `Apagar "${categoria.nome}"?`,
        confirmarLabel: 'Apagar',
        variantConfirmar: 'danger',
      })
      .subscribe((ok) => {
        if (!ok) return;
        this.service.apagarCategoria(categoria.id).subscribe({
          next: (g) => {
            this.grupos.set(g);
            this.toast.sucesso('Categoria apagada.');
          },
          error: (e: HttpErrorResponse) => {
            if (e.status !== 409) {
              this.toast.erro(mensagemDeErro(e));
              return;
            }
            const destinos = this.grupos()
              .filter((g) =>
                categoria.tipo === 'receita' ? g.tipo === 'receita' : g.tipo !== 'receita',
              )
              .flatMap((g) =>
                g.categorias
                  .filter((c) => c.ativa && c.id !== categoria.id)
                  .map((c) => ({ value: String(c.id), label: `${g.nome} › ${c.nome}` })),
              );
            this.escolher('a categoria', categoria.nome, e, destinos).subscribe((r) => {
              if (!r) return;
              if (r.acao === 'desativar') {
                this.ativar(categoria, false);
                return;
              }
              this.service.moverCategoria(categoria.id, r.destino).subscribe({
                next: (m) => {
                  this.toast.sucesso(`${m.movidas} conta(s) movida(s). Categoria apagada.`);
                  this.service.categorias().subscribe((g) => this.grupos.set(g));
                },
                error: (erro) => this.toast.erro(mensagemDeErro(erro)),
              });
            });
          },
        });
      });
  }

  // ---------- centros de custo ----------

  protected novoCentro(): void {
    this.pedirNome({ titulo: 'Novo centro de custo', rotulo: 'Nome' }).subscribe((r) => {
      if (!r) return;
      this.centrosDepois(this.service.criarCentro(r.nome), 'Centro de custo criado.');
    });
  }

  protected renomearCentro(centro: CentroCusto): void {
    this.pedirNome({ titulo: 'Renomear', rotulo: 'Nome', valor: centro.nome }).subscribe((r) => {
      if (!r) return;
      this.centrosDepois(this.service.editarCentro(centro.id, { nome: r.nome }), 'Renomeado.');
    });
  }

  protected ativarCentro(centro: CentroCusto, ativo: boolean): void {
    this.centrosDepois(
      this.service.editarCentro(centro.id, { ativo }),
      ativo ? 'Centro ativado.' : 'Centro desativado.',
    );
  }

  protected apagarCentro(centro: CentroCusto): void {
    this.modal
      .confirmar({
        titulo: 'Apagar centro de custo',
        mensagem: `Apagar "${centro.nome}"?`,
        confirmarLabel: 'Apagar',
        variantConfirmar: 'danger',
      })
      .subscribe((ok) => {
        if (!ok) return;
        this.service.apagarCentro(centro.id).subscribe({
          next: (c) => {
            this.centros.set(c);
            this.toast.sucesso('Centro de custo apagado.');
          },
          error: (e: HttpErrorResponse) => {
            if (e.status !== 409) {
              this.toast.erro(mensagemDeErro(e));
              return;
            }
            const destinos = this.centros()
              .filter((c) => c.ativo && c.id !== centro.id)
              .map((c) => ({ value: String(c.id), label: c.nome }));
            this.escolher('o centro de custo', centro.nome, e, destinos).subscribe((r) => {
              if (!r) return;
              if (r.acao === 'desativar') {
                this.ativarCentro(centro, false);
                return;
              }
              this.service.moverCentro(centro.id, r.destino).subscribe({
                next: (m) => {
                  this.toast.sucesso(`${m.movidas} conta(s) movida(s). Centro apagado.`);
                  this.service.centros().subscribe((c) => this.centros.set(c));
                },
                error: (erro) => this.toast.erro(mensagemDeErro(erro)),
              });
            });
          },
        });
      });
  }

  // ---------- apoio ----------

  private pedirNome(dados: NomeModalDados): Observable<NomeModalResultado | undefined> {
    return this.modal.abrir<NomeModalResultado, NomeModalDados>(NomeModalComponent, dados);
  }

  private escolher(
    oque: string,
    nome: string,
    erro: HttpErrorResponse,
    destinos: ApagarModalDados['destinos'],
  ): Observable<ApagarModalResultado | undefined> {
    return this.modal.abrir<ApagarModalResultado, ApagarModalDados>(ApagarModalComponent, {
      oque,
      nome,
      contas: Number(erro.error?.contas ?? 0),
      destinos,
    });
  }

  private categorias(pedido: Observable<readonly GrupoCategorias[]>, sucesso: string): void {
    pedido.subscribe({
      next: (g) => {
        this.grupos.set(g);
        this.toast.sucesso(sucesso);
      },
      error: (e) => this.toast.erro(mensagemDeErro(e)),
    });
  }

  private centrosDepois(pedido: Observable<readonly CentroCusto[]>, sucesso: string): void {
    pedido.subscribe({
      next: (c) => {
        this.centros.set(c);
        this.toast.sucesso(sucesso);
      },
      error: (e) => this.toast.erro(mensagemDeErro(e)),
    });
  }
}
