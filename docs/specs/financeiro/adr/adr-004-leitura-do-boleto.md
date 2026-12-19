---
title: "ADR-004 — A linha digitável do boleto é lida com código próprio"
status: Aceita
---

# ADR-004 — A linha digitável do boleto é lida com código próprio

## Contexto

O golpe de R$ 3.800,00 (boleto adulterado) motiva a conferência do boleto antes de pagar (FR-014). A linha digitável segue regra pública da Febraban: banco, dígitos verificadores, fator de vencimento e valor. O fator de vencimento reiniciou em fevereiro de 2025.

---

## Critérios da decisão

- Exatidão do vencimento e do valor.
- Sem dependência pouco mantida.
- Testável com boletos reais.

---

## Opções consideradas

### A. Código próprio
- **Mais nativa:** Regra pública e pequena.
- **Mais usada:** —
- **Mais à prova de futuro:** Controlado pelo projeto.
- **A favor:** Sem dependência nova. Testável, inclusive a regra de 2025.
- **Contra:** Escrever e manter a regra.

### B. Biblioteca de terceiros
- **Mais nativa:** —
- **Mais usada:** Poucas e pouco mantidas.
- **Mais à prova de futuro:** Risco de ficar desatualizada.
- **A favor:** Menos código.
- **Contra:** Uma biblioteca desatualizada erra o vencimento em silêncio.

### C. Ler o código de barras do PDF ou da foto
- **Mais nativa:** —
- **Mais usada:** —
- **Mais à prova de futuro:** —
- **A favor:** Ninguém digita.
- **Contra:** Leitura de imagem e PDFs variados; complexo para o problema atual.

---

## Decisão

Opção A. O usuário cola ou digita a linha digitável; o Licita extrai banco, valor e vencimento e confere os dígitos. O PDF do boleto fica anexado à conta.

**Por quê:** Regra pública, pequena e crítica para a segurança: melhor sob controle do projeto.

---

## Consequências

- **Positivas:** Conferência de valor, vencimento e banco contra a nota e o cadastro.
- **Custo aceito:** O projeto mantém a regra da Febraban.
- **Próximos passos:** Testes com boletos reais (de banco e de concessionária). Futuro: ler o código direto do PDF.

---

## Ligações

- **Pesquisa:** fontes no PRD (seção "Fontes da regra de pagamento público") e no código citado.
- **ADRs relacionadas:** ADR-003
- **Documentos a atualizar:** `docs/DOMINIO.md`, `docs/ARQUITETURA.md` e, na ADR-007, `docs/TORRE.md`, no mesmo PR da implementação.
