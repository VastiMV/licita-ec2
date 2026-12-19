---
title: Financeiro — licitação — Tarefas
audience: desenvolvimento, agentes de IA
---

# Tarefas: Financeiro — licitação

Depende de `financeiro-base` pronta. Na ordem. Cada tarefa = um commit = um
ciclo teste vermelho → verde → limpeza. Marcar `[x]` no mesmo commit.

- [x] 1. **Prazo de pagamento e esfera** na licitação (campos e API). — teste:
  valores sugeridos (30, corridos) e esfera do PNCP.
- [x] 2. **Calendário de dias úteis** com `holidays` (nacionais + UF). —
  teste: feriado estadual conta; municipal não.
- [x] 3. **Conta a receber do empenho.** — teste: critério 1.
- [x] 4. **Entrega prevista e entregue** como parcela, com saldo do empenho. —
  teste: critérios 2 e 3.
- [x] 5. **Nota digitada** (número + emitente) com PDF no Armazenamento. —
  teste: critério 5 na digitada.
- [x] 6. **Leitura do XML da NF-e** com `defusedxml`. — teste: critérios 4 e
  5; XML inválido recusado.
- [x] 7. **XML do CT-e** (frete) cria a conta a pagar do frete. — teste:
  conta criada com o valor do frete.
- [x] 8. **Notas que faltam** por caminho (normal, triangulação). — teste:
  critério 6.
- [x] 9. **Previsão** estimada, real e manual. — teste: critérios 7, 13 e 14.
- [x] 10. **Liquidação do Portal** recalcula a previsão. — teste: critério 8.
- [x] 11. **Pagamento do Portal** baixa a parcela, ou fica "a ligar". —
  teste: critério 9.
- [x] 12. **Casamento pagar × receber.** — teste: critério 10 com o caso
  SupraPet × IBAMA.
- [x] 13. **Torre lê o financeiro** (Receber por empenho, saldo da ata). —
  teste: critério 11; as outras etapas não mudam.
- [x] 14. **Migração** das licitações com empenho. — teste: critério 12.
- [x] 15. **Frontend: aba Financeiro da licitação** (empenhos, entregas, notas,
  contas, alerta). Feita como página `/financeiro/licitacoes/<id>`, aberta
  pelo botão "Financeiro" do modal Processo. — teste: critérios 6 e 10 no
  componente.
- [x] 16. **Frontend: lista "a ligar"** e campo de prazo. — teste: ligar uma
  liquidação à parcela.
- [x] 17. **Frontend: cartão da Torre** com andamento e saldo da ata. — teste:
  "2 de 3 entregas pagas".
- [x] 18. **Documentação**: `docs/DOMINIO.md`, `docs/TORRE.md`,
  `docs/ARQUITETURA.md`. — teste: `mkdocs build --strict`.
