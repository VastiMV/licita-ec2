---
title: "ADR-002 — O empenho é a conta a receber; cada entrega é uma parcela"
status: Aceita
---

# ADR-002 — O empenho é a conta a receber; cada entrega é uma parcela

## Contexto

Um empenho pode ter várias entregas (caso IBAMA, entrega parcial). O Portal da Transparência devolve liquidação e pagamento soltos; é preciso saber qual entrega cada um paga.

---

## Critérios da decisão

- O saldo do empenho (entregue × a entregar) precisa aparecer.
- Critério de aceite do PRD: cadastrar um empenho cria a conta a receber.
- Nada de dado duplicado.

---

## Opções consideradas

### A. Empenho = conta; entrega = parcela
- **Mais nativa:** Relação pai e filhos comum.
- **Mais usada:** Modelo de parcelas de qualquer sistema financeiro.
- **Mais à prova de futuro:** Aguenta vários empenhos por ata.
- **A favor:** Saldo do empenho sai da própria conta. Bate com o PRD.
- **Contra:** Um nível a mais (conta → parcelas).

### B. Conta só nasce na entrega
- **Mais nativa:** —
- **Mais usada:** —
- **Mais à prova de futuro:** —
- **A favor:** Mais simples.
- **Contra:** O valor ainda não entregue não aparece como a receber. Contradiz o PRD.

---

## Decisão

Opção A. O empenho cria a conta a receber; cada entrega com nota de venda vira uma parcela. Liquidação e pagamento do Portal são ligados à parcela de mesmo valor no mesmo empenho; sem par único, ficam "a ligar" e a equipe escolhe.

**Por quê:** É a única opção que mostra o saldo do empenho e atende o critério de aceite do PRD.

---

## Consequências

- **Positivas:** Saldo do empenho e andamento por entrega na mesma estrutura.
- **Custo aceito:** Ligação liquidação → parcela pelo valor é hipótese; pode exigir escolha manual.
- **Próximos passos:** Na construção, conferir se a API do Portal informa o empenho de cada liquidação, para ligar com exatidão.

---

## Ligações

- **Pesquisa:** fontes no PRD (seção "Fontes da regra de pagamento público") e no código citado.
- **ADRs relacionadas:** ADR-001, ADR-007
- **Documentos a atualizar:** `docs/DOMINIO.md`, `docs/ARQUITETURA.md` e, na ADR-007, `docs/TORRE.md`, no mesmo PR da implementação.
