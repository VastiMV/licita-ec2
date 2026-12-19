---
title: Financeiro — gestão — Tarefas
audience: desenvolvimento, agentes de IA
---

# Tarefas: Financeiro — gestão

Depende de `financeiro-base` e `financeiro-licitacao`. Na ordem. Cada tarefa =
um commit = um ciclo teste vermelho → verde → limpeza. Marcar `[x]` no mesmo
commit.

- [x] 1. **Categoria** com grupos, tipo e ativa, e a lista inicial por
  migração. — teste: lista inicial criada; critério 9.
- [x] 2. **Mover e apagar / desativar** categoria. — teste: critério 8;
  histórico das contas movidas.
- [x] 3. **Categoria obrigatória na conta** e migração das contas antigas. —
  teste: critério 1; nenhuma conta sem categoria depois da migração.
- [x] 4. **Centro de custo** com "Geral" e as mesmas regras. — teste:
  critérios 3 e 10.
- [x] 5. **Centro de custo automático da licitação.** — teste: critério 2.
- [x] 6. **Valor retido** e aviso de retenção (só sino). — teste: critério 4.
- [x] 7. **Resumo do fornecedor** (em aberto por vencimento, histórico). —
  teste: critério 5.
- [x] 8. **Lucro previsto** reaproveitando `apps/cotador/formulas.py`. —
  teste: bate com o exemplo que ancora o Cotador.
- [x] 9. **Lucro real** por categoria e tributos item a item, com "parcial". —
  teste: critérios 6 e 7.
- [x] 10. **API** de categorias, centros, fornecedor e lucro. — teste: rotas e
  recusas.
- [x] 11. **Frontend: categorias e centros de custo.** — teste: critério 8 no
  componente.
- [x] 12. **Frontend: aba Financeiro do fornecedor.** — teste: total em aberto
  e histórico.
- [x] 13. **Frontend: aba Lucro da licitação.** — teste: critérios 6 e 7 no
  componente.
- [x] 14. **Documentação**: `docs/DOMINIO.md`. — teste: `mkdocs build
  --strict`.
