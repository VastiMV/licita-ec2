---
title: "ADR-003 — Notas fiscais entram pelo XML, com digitação como reserva"
status: Aceita
---

# ADR-003 — Notas fiscais entram pelo XML, com digitação como reserva

## Contexto

Cada entrega precisa das suas notas (fornecedor, frete, venda e, na triangulação, a remessa). Toda NF-e e CT-e tem um XML com emitente, número, valor, data, itens e, muitas vezes, os vencimentos.

---

## Critérios da decisão

- Evitar erro de digitação.
- Nunca travar quando só existe o PDF.
- Recusar nota duplicada.

---

## Opções consideradas

### A. Só XML
- **Mais nativa:** Biblioteca padrão de XML.
- **Mais usada:** Padrão nacional (NF-e, CT-e).
- **Mais à prova de futuro:** —
- **A favor:** Sem erro de digitação.
- **Contra:** Trava quando o fornecedor manda só o PDF.

### B. Só digitação com PDF
- **Mais nativa:** —
- **Mais usada:** —
- **Mais à prova de futuro:** —
- **A favor:** Funciona sempre.
- **Contra:** Lento e sujeito a erro (risco R1).

### C. XML primeiro, digitação como reserva
- **Mais nativa:** Biblioteca padrão de XML.
- **Mais usada:** Padrão nacional.
- **Mais à prova de futuro:** Abre caminho para consultar a Receita no futuro.
- **A favor:** Rápido quando há XML. Nunca trava.
- **Contra:** Dois caminhos para manter.

---

## Decisão

Opção C. Com XML, o Licita preenche a nota e as contas sozinho; sem XML, a equipe digita e anexa o PDF. Duplicidade: chave de 44 dígitos (XML) ou número + emitente (digitada).

**Por quê:** Junta a ausência de erro do XML com a garantia de nunca travar.

---

## Consequências

- **Positivas:** Vencimento sai da própria nota quando ela traz as parcelas.
- **Custo aceito:** Dois caminhos de entrada para manter e testar.
- **Próximos passos:** Ler o XML com proteção contra XML malicioso. Futuro: confirmar a nota na Receita com o certificado digital da Inside.

---

## Ligações

- **Pesquisa:** fontes no PRD (seção "Fontes da regra de pagamento público") e no código citado.
- **ADRs relacionadas:** ADR-001
- **Documentos a atualizar:** `docs/DOMINIO.md`, `docs/ARQUITETURA.md` e, na ADR-007, `docs/TORRE.md`, no mesmo PR da implementação.
