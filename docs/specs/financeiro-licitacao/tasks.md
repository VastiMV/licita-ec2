---
title: Financeiro — licitação — Tarefas
audience: desenvolvimento, agentes de IA
---

# Tarefas: Financeiro — licitação

Depende de `financeiro-base` pronta. Na ordem. Cada tarefa = um commit = um
ciclo teste vermelho → verde → limpeza. Marcar `[x]` no mesmo commit.

- [ ] 1. **Prazo de pagamento e esfera** na licitação (campos e API). — teste:
  valores sugeridos (30, corridos) e esfera do PNCP.
- [ ] 2. **Calendário de dias úteis** com `holidays` (nacionais + UF). —
  teste: feriado estadual conta; municipal não.
- [ ] 3. **Conta a receber do empenho.** — teste: critério 1.
- [ ] 4. **Entrega prevista e entregue** como parcela, com saldo do empenho. —
  teste: critérios 2 e 3.
- [ ] 5. **Nota digitada** (número + emitente) com PDF no Armazenamento. —
  teste: critério 5 na digitada.
- [ ] 6. **Leitura do XML da NF-e** com `defusedxml`. — teste: critérios 4 e
  5; XML inválido recusado.
- [ ] 7. **XML do CT-e** (frete) cria a conta a pagar do frete. — teste:
  conta criada com o valor do frete.
- [ ] 8. **Notas que faltam** por caminho (normal, triangulação). — teste:
  critério 6.
- [ ] 9. **Previsão** estimada, real e manual. — teste: critérios 7, 13 e 14.
- [ ] 10. **Liquidação do Portal** recalcula a previsão. — teste: critério 8.
- [ ] 11. **Pagamento do Portal** baixa a parcela, ou fica "a ligar". —
  teste: critério 9.
- [ ] 12. **Casamento pagar × receber.** — teste: critério 10 com o caso
  SupraPet × IBAMA.
- [ ] 13. **Torre lê o financeiro** (Receber por empenho, saldo da ata). —
  teste: critério 11; as outras etapas não mudam.
- [ ] 14. **Migração** das licitações com empenho. — teste: critério 12.
- [ ] 15. **Frontend: aba Financeiro da licitação** (empenhos, entregas, notas,
  contas, alerta). — teste: critérios 6 e 10 no componente.
- [ ] 16. **Frontend: lista "a ligar"** e campo de prazo. — teste: ligar uma
  liquidação à parcela.
- [ ] 17. **Frontend: cartão da Torre** com andamento e saldo da ata. — teste:
  "2 de 3 entregas pagas".
- [ ] 18. **Documentação**: `docs/DOMINIO.md`, `docs/TORRE.md`,
  `docs/ARQUITETURA.md`. — teste: `mkdocs build --strict`.
