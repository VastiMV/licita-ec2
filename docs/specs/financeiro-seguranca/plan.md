---
title: Financeiro — segurança e avisos — Plano
audience: desenvolvimento, agentes de IA
---

# Plano: Financeiro — segurança e avisos

## Abordagem técnica

A leitura do boleto é um módulo próprio, `apps/financeiro/boleto.py`, sem
banco de dados (ADR-004): linha digitável de boleto bancário (47 dígitos) e de
concessionária (48), dígitos verificadores e fator de vencimento com o
reinício de 2025. Cada pagamento por boleto guarda a conferência: linha, banco,
valor e vencimento lidos, favorecido digitado, resultado e motivo da
divergência. A comparação do favorecido aceita CNPJ com `*` nos dígitos
escondidos e normaliza o nome (sem acento, pontuação, LTDA, ME, EPP).

O cadastro de fornecedor detecta, ao salvar, mudança em banco, agência, conta
ou chave PIX e gera aviso com quem e quando, sem os dados.

Os avisos usam o que já existe em `apps/notificacoes`: tipos novos, os urgentes
na lista "Precisa de você" (que manda para o Telegram), e a `chave` contra
repetição — a da conta vencida muda a cada ciclo de 3 dias. Um processo diário
às 7h50 (antes da sincronia do Portal, 8h10) varre vencimentos, vencidas,
órgãos atrasados e "data a confirmar". O descasamento é avisado quando o
cálculo da spec `financeiro-licitacao` o encontra.

---

## Pontos de contato

- `backend/apps/financeiro/boleto.py` (novo) e a conferência no pagamento
- `backend/apps/fornecedores/models.py` (detectar troca de dados bancários)
- `backend/apps/notificacoes/models.py` (tipos novos, "Precisa de você")
- `backend/apps/notificacoes/telegram.py` (texto sem dados sensíveis)
- `backend/apps/financeiro/` (processo diário de avisos, registrado por
  migração como as sincronias)
- `frontend/src/app/pages/financeiro/` (passo a passo de pagar, sugestão de
  PIX)
- `docs/DOMINIO.md`

---

## Contratos a respeitar

- API: rotas em `/api/financeiro/` para ler o boleto e registrar a
  conferência.
- Avisos: `apps/notificacoes` (`avisar`, `PRECISA_DE_VOCE`), regra GEN-104
  (Telegram só para o urgente).
- Modelo de dados: `docs/DOMINIO.md` — campos definidos lá na implementação.

---

## Mudanças de dados

Registradas aqui; definidas em `docs/DOMINIO.md` na implementação.
- Conferência de boleto ligada ao pagamento: linha digitável, banco, valor,
  vencimento, favorecido digitado (nome, CNPJ), resultado, motivo.
- Tipos novos de notificação: vence amanhã, vencida, descasamento, boleto
  divergente, favorecido diferente, troca de dados bancários, órgão atrasado,
  data a confirmar.
- Tarefa periódica nova no `django_celery_beat` (7h50).

---

## Estratégia de testes

| Camada | Tipo de teste | Prova |
|---|---|---|
| Leitura do boleto | unidade, boletos de exemplo (antes e depois de 2025, concessionária, dígito errado) | critérios 1, 2 |
| Conferência | unidade | critérios 3, 4, 13 |
| Favorecido | unidade, caso do golpe, CNPJ com `*`, "LTDA" | critério 5 |
| Troca de dados bancários | unidade | critério 14 |
| Avisos | unidade com data congelada | critérios 7 a 11, 15 |
| Texto do Telegram | unidade | critério 12 |
| Tela de pagar | componente Angular | critérios 5, 6, 13 |

Comandos (`AGENTS.md`): `cd backend && .venv/bin/python manage.py test
apps.financeiro apps.fornecedores apps.notificacoes` e `cd frontend && npx ng
test --watch=false`.
