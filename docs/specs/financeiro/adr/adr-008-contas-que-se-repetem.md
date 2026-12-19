---
title: "ADR-008 — Contas que se repetem funcionam como evento repetido de calendário"
status: Aceita
---

# ADR-008 — Contas que se repetem funcionam como evento repetido de calendário

## Contexto

Despesas fixas (aluguel, internet, contador, salários) entram no fluxo de caixa. O fluxo e o calendário precisam enxergar os meses seguintes.

---

## Critérios da decisão

- O calendário mostra o ano à frente.
- Ajustar um mês sem mudar os outros.
- Conta paga nunca muda.

---

## Opções consideradas

### A. Regra de repetição que gera as ocorrências
- **Mais nativa:** Mesma lógica de calendário.
- **Mais usada:** Padrão de calendário (repetição).
- **Mais à prova de futuro:** Aguenta mudança de regra.
- **A favor:** Ano todo visível. Ajuste por ocorrência.
- **Contra:** Um processo agendado a mais.

### B. Criar 12 contas de uma vez
- **Mais nativa:** —
- **Mais usada:** —
- **Mais à prova de futuro:** —
- **A favor:** Simples.
- **Contra:** No 13º mês a despesa some.

### C. Calcular na hora
- **Mais nativa:** —
- **Mais usada:** —
- **Mais à prova de futuro:** —
- **A favor:** Nada a manter.
- **Contra:** Ajuste de um mês não tem onde ficar.

---

## Decisão

Opção A. Ao lançar, o usuário marca "repete" (mensal, semanal ou anual; até uma data, N vezes ou sem fim). Um processo diário mantém 12 meses de ocorrências criadas. Editar pergunta: só esta, esta e as próximas, ou todas as não pagas. Contas pagas nunca mudam.

**Por quê:** É o modelo que o usuário já conhece do calendário e o único que mostra o ano inteiro.

---

## Consequências

- **Positivas:** Fluxo de caixa realista com as despesas fixas.
- **Custo aceito:** Um processo agendado a mais.
- **Próximos passos:** Agendar o processo junto dos outros do Licita.

---

## Ligações

- **Pesquisa:** fontes no PRD (seção "Fontes da regra de pagamento público") e no código citado.
- **ADRs relacionadas:** ADR-001
- **Documentos a atualizar:** `docs/DOMINIO.md`, `docs/ARQUITETURA.md` e, na ADR-007, `docs/TORRE.md`, no mesmo PR da implementação.
