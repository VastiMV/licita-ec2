---
title: "ADR-009 — Ligar o Licita à API do banco"
status: Adiada
---

# ADR-009 — Ligar o Licita à API do banco

## Contexto

Ligar à API do banco permitiria pagar, conferir o beneficiário e importar o extrato sem arquivo. Está fora do escopo desta entrega (PRD).

---

## Critérios da decisão

- Segurança contra golpe de boleto.
- Esforço de integração e credenciais.

---

## Opções consideradas

### A. Integrar agora
- **Mais nativa:** —
- **Mais usada:** —
- **Mais à prova de futuro:** —
- **A favor:** Conferência do beneficiário pelo próprio banco.
- **Contra:** Fora do escopo; depende do banco da Inside e de credenciais.

### B. Adiar
- **Mais nativa:** —
- **Mais usada:** —
- **Mais à prova de futuro:** —
- **A favor:** Foco na prioridade alta.
- **Contra:** Conferência do beneficiário continua manual (FR-014).

---

## Decisão

Adiada. A conferência continua pelo FR-014 e o extrato pelo OFX (ADR-006).

**Por quê:** Fora do escopo desta entrega.

---

## Consequências

- **Positivas:** Entrega mais rápida.
- **Custo aceito:** Conferência do beneficiário depende da pessoa.
- **Próximos passos:** Retomar quando o financeiro estiver em uso.

---

## Ligações

- **Pesquisa:** fontes no PRD (seção "Fontes da regra de pagamento público") e no código citado.
- **ADRs relacionadas:** ADR-004, ADR-006
- **Documentos a atualizar:** `docs/DOMINIO.md`, `docs/ARQUITETURA.md` e, na ADR-007, `docs/TORRE.md`, no mesmo PR da implementação.
