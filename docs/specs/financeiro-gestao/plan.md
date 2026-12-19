---
title: Financeiro — gestão — Plano
audience: desenvolvimento, agentes de IA
---

# Plano: Financeiro — gestão

## Abordagem técnica

Em `apps/financeiro` (ADR-001). Categoria e centro de custo são models com
grupo (hierarquia), tipo e situação ativa/desativada; a lista inicial de
categorias e o centro "Geral" nascem por migração de dados. O centro de custo
de uma licitação nasce sozinho na primeira conta ligada a ela. "Mover e
apagar" move as contas numa transação e registra no histórico de cada conta.

A conta passa a ter categoria obrigatória; contas criadas antes recebem "outras
despesas" ou "outras receitas" na migração. O recebimento ganha o valor
retido; diferença para a nota gera aviso do tipo "retenção" (só sino), pelo
`apps/notificacoes`.

O lucro previsto **reaproveita** `apps/cotador/formulas.py` — a fórmula não é
copiada. O real soma as contas do centro de custo por categoria e calcula os
tributos item a item com as quantidades entregues (spec
`financeiro-licitacao`).

---

## Pontos de contato

- `backend/apps/financeiro/` (categoria, centro de custo, valor retido,
  resumo do fornecedor, lucro)
- `backend/apps/cotador/formulas.py` (usado sem mudança)
- `backend/apps/notificacoes/models.py` (tipo "retenção")
- `frontend/src/app/pages/financeiro/` (categorias, centros de custo)
- `frontend/src/app/pages/fornecedores/` (aba Financeiro)
- tela da licitação (aba Lucro)
- `docs/DOMINIO.md`

---

## Contratos a respeitar

- API: rotas em `/api/financeiro/` para categorias, centros de custo, resumo
  do fornecedor e lucro da licitação.
- Conta do Cotador: `docs/DOMINIO.md` (seção `Cotacao`) e
  `apps/cotador/formulas.py`.
- Modelo de dados: `docs/DOMINIO.md` — campos definidos lá na implementação.

---

## Mudanças de dados

Registradas aqui; definidas em `docs/DOMINIO.md` na implementação.
- Categoria: nome, grupo (pai), tipo (receita, custo, despesa), ativa.
- Centro de custo: nome, licitação (opcional), ativo.
- Conta: categoria (obrigatória) e centro de custo.
- Recebimento: valor retido.
- Tipo novo de notificação: retenção.
- Migrações de dados: lista inicial, "Geral", categoria das contas antigas.

---

## Estratégia de testes

| Camada | Tipo de teste | Prova |
|---|---|---|
| Categorias e centros | unidade | critérios 1, 8, 9, 10 |
| Centro automático | unidade | critérios 2, 3 |
| Valor retido | unidade | critério 4 |
| Fornecedor | rota DRF | critério 5 |
| Lucro | unidade com a cotação de exemplo do Cotador | critérios 6, 7 |
| Telas | componente Angular | critérios 6, 7, 8 |

Comandos (`AGENTS.md`): `cd backend && .venv/bin/python manage.py test
apps.financeiro` e `cd frontend && npx ng test --watch=false`.
