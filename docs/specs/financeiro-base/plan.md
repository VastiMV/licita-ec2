---
title: Financeiro — base — Plano
audience: desenvolvimento, agentes de IA
---

# Plano: Financeiro — base

## Abordagem técnica

Um app Django novo, `apps/financeiro` (ADR-001), no formato dos outros apps:
`models.py`, `serializers.py`, `views.py`, `urls.py` e testes ao lado. As
regras ficam em funções de serviço testáveis sem a API. Saldo e situação são
**calculados**, nunca guardados, para não desencontrar. Nada é apagado: cancelar
e desfazer marcam o registro, com motivo, e geram histórico.

Contas que se repetem seguem a ADR-008: uma regra de repetição gera as
ocorrências; uma tarefa diária do Celery mantém 12 meses à frente, registrada
por migração como as sincronias do PNCP e do Portal
(`apps/licitacoes/migrations/0007_agenda_sincronia_pncp.py`).

O frontend ganha o item **Financeiro** no menu e as telas em
`frontend/src/app/pages/financeiro/`.

---

## Pontos de contato

- `backend/apps/financeiro/` (novo)
- `backend/config/settings/base.py` (registrar o app)
- `backend/config/urls.py` (`api/financeiro/`)
- `backend/apps/tenants/models.py` (`tenant_campo`, `TenantQuerySet`, usados
  sem mudança)
- `frontend/src/app/pages/financeiro/` (novo) e o menu
- `docs/DOMINIO.md`, `docs/ARQUITETURA.md`

---

## Contratos a respeitar

- API: rotas REST em `/api/financeiro/` (contas bancárias, transferências,
  contas, baixas, regras de repetição, calendário), no padrão DRF dos outros
  apps; autenticação existente do Licita.
- Modelo de dados: `docs/DOMINIO.md` (seção nova "Financeiro") — os campos
  são definidos lá, na implementação.
- Tenant: `apps/tenants` (todo model novo tem `tenant`).

---

## Mudanças de dados

Registradas aqui; definidas em `docs/DOMINIO.md` na implementação.
- Conta bancária: nome, saldo inicial e data, ativa.
- Transferência: origem, destino, valor, data.
- Conta: natureza (pagar ou receber), descrição, valor, vencimento (vazio =
  "data a confirmar"), anexos, regra de repetição (opcional), cancelamento
  (quem, quando, motivo).
- Baixa: conta, conta bancária, data, valor, juros, multa, desconto,
  desfazimento (quem, quando, motivo).
- Regra de repetição: frequência (mensal, semanal, anual), fim (data, número
  de vezes ou sem fim).
- Histórico: conta, ação, quem, quando, antes e depois, motivo.
- Valores em `Decimal` com 2 casas.
- Tarefa periódica nova no `django_celery_beat`.

---

## Estratégia de testes

| Camada | Tipo de teste | Prova |
|---|---|---|
| Serviços (backend) | unidade | critérios 1, 2, 3, 4, 7, 10 |
| Repetição (backend) | unidade com data congelada | critérios 5, 6 |
| API (backend) | rota DRF | criação, baixa, cancelar, desfazer, histórico, critério 9 |
| Calendário (backend) | rota DRF | critérios 8, 9 |
| Calendário (frontend) | componente Angular | critério 8 (dia negativo destacado), 9 |

Comandos (`AGENTS.md`): `cd backend && .venv/bin/python manage.py test
apps.financeiro` e `cd frontend && npx ng test --watch=false`.
