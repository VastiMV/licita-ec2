---
title: Financeiro — relatórios — Tarefas
audience: desenvolvimento, agentes de IA
---

# Tarefas: Financeiro — relatórios

Depende de `financeiro-base` e `financeiro-gestao`. Na ordem. Cada tarefa =
um commit = um ciclo teste vermelho → verde → limpeza. Marcar `[x]` no mesmo
commit.

- [x] 1. **Escolher a biblioteca de OFX** e registrar em `docs/ARQUITETURA.md`.
  — teste: lê o OFX de exemplo.
- [x] 2. **Número da conta** na conta bancária. — teste: OFX de conta não
  cadastrada recusado (critério 2).
- [x] 3. **Importar OFX** sem duplicar. — teste: critério 1.
- [x] 4. **Casamento automático** e escolha manual. — teste: critérios 3 e 4.
- [x] 5. **Criar conta a partir do movimento** e desfazer casamento. — teste:
  critério 5; desfazer fica no histórico.
- [x] 6. **Diferença de saldo** banco × Licita. — teste: critério 6.
- [x] 7. **Resultado do mês** em caixa e competência. — teste: critérios 7 e 9.
- [x] 8. **Planilha para o contador** com `openpyxl`. — teste: critérios 8 e
  10.
- [x] 9. **API** de importar, casar, desfazer, resultado e exportar. — teste:
  rotas e recusas.
- [x] 10. **Frontend: tela de conciliação.** — teste: critério 6 no
  componente.
- [x] 11. **Frontend: aba Resultado e exportar** em Relatórios. — teste:
  critério 9 no componente.
- [ ] 12. **Teste com OFX real** do banco da Inside, dados sensíveis apagados.
  — teste: importa e casa sem erro. *Pendente (20/12/2026): falta o arquivo
  do banco, com os dados sensíveis apagados.*
- [x] 13. **Documentação**: `docs/DOMINIO.md`. — teste: `mkdocs build
  --strict`.
