---
title: Financeiro — relatórios — Plano
audience: desenvolvimento, agentes de IA
---

# Plano: Financeiro — relatórios

## Abordagem técnica

Em `apps/financeiro` (ADR-001). A conciliação usa uma biblioteca de OFX
escolhida pela manutenção ativa na construção (ADR-006). Cada movimento do
banco é guardado com o código único do OFX, o que impede duplicar ao importar
de novo; a conta bancária ganha o número da conta, que identifica o arquivo.
O casamento automático roda logo após a importação; os pendentes vão para a
tela.

O resultado do mês é um cálculo único com a chave caixa (data do dinheiro) ou
competência (emissão da nota, senão mês do vencimento), agrupado pelo plano de
contas (spec `financeiro-gestao`). Fica numa aba "Resultado" em Relatórios, ao
lado de "Mês a mês".

A exportação usa o `openpyxl`, que já está no projeto (`apps/cotador/
planilha.py`), sem dependência nova.

---

## Pontos de contato

- `backend/apps/financeiro/` (movimento do banco, conciliação, resultado,
  exportação)
- `backend/requirements.txt` (biblioteca de OFX)
- `frontend/src/app/pages/financeiro/` (tela de conciliação)
- `frontend/src/app/pages/relatorios/` (aba Resultado, botão de exportar)
- `docs/DOMINIO.md`, `docs/ARQUITETURA.md`

---

## Contratos a respeitar

- API: rotas em `/api/financeiro/` para importar OFX, casar, desfazer,
  resultado do mês e exportação.
- Plano de contas: spec `financeiro-gestao`.
- Modelo de dados: `docs/DOMINIO.md` — campos definidos lá na implementação.

---

## Mudanças de dados

Registradas aqui; definidas em `docs/DOMINIO.md` na implementação.
- Conta bancária: número da conta.
- Movimento do banco: conta bancária, data, valor, descrição, código único,
  baixa casada (opcional), quem casou e quando.
- Importação: arquivo, quem, quando, quantos movimentos novos e repetidos.

---

## Estratégia de testes

| Camada | Tipo de teste | Prova |
|---|---|---|
| Importação OFX | unidade com OFX de exemplo inventado | critérios 1, 2 |
| Casamento | unidade | critérios 3, 4, 5 |
| Diferença de saldo | unidade | critério 6 |
| Resultado do mês | unidade, conta em meses diferentes de caixa e competência | critérios 7, 9 |
| Planilha | unidade: abre o arquivo e confere abas e colunas | critérios 8, 10 |
| Telas | componente Angular | critérios 6, 9 |

Antes de publicar: teste com um OFX real do banco da Inside, dados sensíveis
apagados (ADR-006).

Comandos (`AGENTS.md`): `cd backend && .venv/bin/python manage.py test
apps.financeiro` e `cd frontend && npx ng test --watch=false`.
