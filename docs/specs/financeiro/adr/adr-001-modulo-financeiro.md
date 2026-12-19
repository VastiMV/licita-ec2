---
title: "ADR-001 — O financeiro é um módulo novo do Licita"
status: Aceita
---

# ADR-001 — O financeiro é um módulo novo do Licita

## Contexto

O PRD do financeiro (GEN-108) pede um financeiro de mercado (parte A) mais o que é próprio de licitação (parte B). Hoje existem `DocumentoFinanceiro` (empenho, liquidação, pagamento, contrato, ata), `Entrega` (data e número da nota) e `Fornecedor` (banco e PIX). Despesas sem licitação (aluguel, salários) não têm onde morar.

---

## Critérios da decisão

- A parte B (casamento, Torre, conferência de boleto) só existe dentro do Licita.
- Uma regra em um lugar só.
- Despesa sem licitação precisa caber.
- Custo mensal baixo (caixa zero).

---

## Opções consideradas

### A. Módulo novo `apps/financeiro`
- **Mais nativa:** Django app próprio, como os outros do Licita.
- **Mais usada:** Padrão de qualquer projeto Django.
- **Mais à prova de futuro:** O financeiro cresce sem mexer no domínio de licitação.
- **A favor:** Separa o fato do órgão (empenho) da conta da Inside. Cabe despesa sem licitação.
- **Contra:** Mais código para escrever.

### B. Crescer em cima do `DocumentoFinanceiro`
- **Mais nativa:** Campos novos no model existente.
- **Mais usada:** —
- **Mais à prova de futuro:** Mistura dois conceitos e trava a evolução.
- **A favor:** Menos código no começo.
- **Contra:** Aluguel não cabe num documento de licitação. Fato do órgão e conta da Inside no mesmo registro.

### C. Sistema de mercado (Omie, Conta Azul) ligado por API
- **Mais nativa:** —
- **Mais usada:** Sistemas muito usados no Brasil.
- **Mais à prova de futuro:** Depende do fornecedor do sistema.
- **A favor:** Financeiro padrão pronto.
- **Contra:** Mensalidade. A parte B teria que ser feita no Licita de qualquer jeito. Dados divididos em dois sistemas.

---

## Decisão

Opção A: um módulo novo `apps/financeiro`. Ele aponta para `DocumentoFinanceiro`, `Entrega`, `Fornecedor` e `Cotacao`, sem copiar os dados deles.

**Por quê:** É a única opção em que a parte B vive junto do financeiro sem duplicar dados, e cabe a despesa sem licitação.

---

## Consequências

- **Positivas:** Separação clara entre fato do órgão e conta da Inside.
- **Custo aceito:** Mais tempo de construção (risco R4 do PRD), mitigado por entregar a prioridade alta primeiro.
- **Próximos passos:** Documentar o módulo em `docs/ARQUITETURA.md` e as regras em `docs/DOMINIO.md` na implementação.

---

## Ligações

- **Pesquisa:** fontes no PRD (seção "Fontes da regra de pagamento público") e no código citado.
- **ADRs relacionadas:** ADR-002, ADR-007
- **Documentos a atualizar:** `docs/DOMINIO.md`, `docs/ARQUITETURA.md` e, na ADR-007, `docs/TORRE.md`, no mesmo PR da implementação.
