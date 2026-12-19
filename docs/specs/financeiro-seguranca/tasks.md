---
title: Financeiro — segurança e avisos — Tarefas
audience: desenvolvimento, agentes de IA
---

# Tarefas: Financeiro — segurança e avisos

Depende de `financeiro-base` e `financeiro-licitacao`. Na ordem. Cada tarefa =
um commit = um ciclo teste vermelho → verde → limpeza. Marcar `[x]` no mesmo
commit.

- [ ] 1. **Ler boleto bancário** (47 dígitos): banco, valor, dígitos. —
  teste: critério 1.
- [ ] 2. **Vencimento com o reinício de 2025.** — teste: critério 2 com
  boletos antes e depois de 22/02/2025.
- [ ] 3. **Ler boleto de concessionária** (48 dígitos). — teste: valor lido,
  sem comparação com nota.
- [ ] 4. **Conferência** de valor, vencimento e banco. — teste: critérios 3,
  4 e 13.
- [ ] 5. **Favorecido final**: nome normalizado e CNPJ com `*`. — teste:
  critério 5 com o caso do golpe.
- [ ] 6. **Sugestão de PIX.** — teste: critério 6.
- [ ] 7. **Troca de dados bancários** do fornecedor gera aviso. — teste:
  critério 14; o aviso não traz os dados.
- [ ] 8. **Tipos novos de aviso** e "Precisa de você". — teste: urgentes vão
  para o Telegram; os outros não.
- [ ] 9. **Texto do Telegram** sem dado bancário ou CPF. — teste: critério 12.
- [ ] 10. **Processo diário das 7h50**, registrado por migração. — teste:
  critérios 7, 8, 10, 11 e 15; rodar duas vezes não repete aviso.
- [ ] 11. **Aviso de descasamento** quando o cálculo muda. — teste: critério
  9.
- [ ] 12. **API** de ler boleto e registrar a conferência. — teste: rotas e
  bloqueio do favorecido diferente.
- [ ] 13. **Frontend: passo a passo de pagar.** — teste: critérios 5, 6 e 13
  no componente.
- [ ] 14. **Documentação**: `docs/DOMINIO.md`. — teste: `mkdocs build
  --strict`.
