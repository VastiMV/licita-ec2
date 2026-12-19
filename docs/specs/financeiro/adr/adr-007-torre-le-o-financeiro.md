---
title: "ADR-007 — A Torre de Controle lê o estágio Receber do financeiro"
status: Aceita
---

# ADR-007 — A Torre de Controle lê o estágio Receber do financeiro

## Contexto

Hoje a Torre calcula a etapa item a item com documentos soltos (`apps/licitacoes/torre.py`): pagamento → Recebido, liquidação → Liquidado, entrega → Entrega. Com entrega em partes e vários empenhos por ata, um pagamento só já marcaria Recebido.

---

## Critérios da decisão

- Uma resposta só para "está pago?".
- Regra nova: Recebido só com todos os empenhos pagos e a ata vencida ou sem saldo.
- Não mexer em Preparar, Disputar e Contratar.

---

## Opções consideradas

### A. A Torre lê o financeiro
- **Mais nativa:** —
- **Mais usada:** —
- **Mais à prova de futuro:** Fonte única da verdade.
- **A favor:** Torre e financeiro nunca discordam.
- **Contra:** Mexe numa parte que funciona. Migração das licitações com empenho.

### B. A Torre continua com documentos soltos e regra nova
- **Mais nativa:** —
- **Mais usada:** —
- **Mais à prova de futuro:** Duas regras para a mesma pergunta.
- **A favor:** Mexe menos na Torre.
- **Contra:** Torre e financeiro vão divergir.

---

## Decisão

Opção A. O estágio Receber vem das parcelas do financeiro (ADR-002). Cada empenho tem o próprio ciclo; a licitação só vai para Recebido com todos os empenhos pagos e a ata vencida ou sem saldo. O saldo da ata aparece no cartão e no quadro "Potencial das atas", nunca no fluxo de caixa.

**Por quê:** Evita duas regras para a mesma pergunta.

---

## Consequências

- **Positivas:** Andamento por entrega no cartão ("2 de 3 entregas pagas").
- **Custo aceito:** Mudança na Torre e migração única das licitações que já têm empenho.
- **Próximos passos:** Atualizar `docs/TORRE.md` (etapas Receber e seção 4, registro de preços) na implementação.

---

## Ligações

- **Pesquisa:** fontes no PRD (seção "Fontes da regra de pagamento público") e no código citado.
- **ADRs relacionadas:** ADR-001, ADR-002
- **Documentos a atualizar:** `docs/DOMINIO.md`, `docs/ARQUITETURA.md` e, na ADR-007, `docs/TORRE.md`, no mesmo PR da implementação.
