---
title: Financeiro — base — Tarefas
audience: desenvolvimento, agentes de IA
---

# Tarefas: Financeiro — base

Na ordem. Cada tarefa = um commit = um ciclo teste vermelho → verde → limpeza.
Marcar `[x]` no mesmo commit que fecha a tarefa.

> **Desvio (19/12/2026, GEN-109):** os commits saíram por camada (backend,
> frontend, documentação), não um por tarefa. As regras de repetição não têm
> rota própria: a série nasce no `POST contas/` (campo `repeticao`) e muda no
> `PUT contas/<id>/` (campo `escopo`).

- [x] 1. **App `financeiro`** registrado, com rota `api/financeiro/` vazia;
  `docs/ARQUITETURA.md` cita o app. — teste: a rota responde só a usuário
  logado.
- [x] 2. **Conta bancária** com saldo calculado. — teste: saldo inicial
  aparece; conta com movimento é desativada, não apagada.
- [x] 3. **Transferência** entre contas. — teste: critério 2.
- [x] 4. **Conta e baixa**, com situação calculada. — teste: critérios 1, 3 e
  4; baixa sem conta bancária e baixa maior que o aberto são recusadas.
- [x] 5. **Cancelar e desfazer pagamento**, com motivo obrigatório. — teste:
  critérios 7 e 10; conta com baixa não é cancelada.
- [x] 6. **Histórico** de lançar, editar, baixar, desfazer e cancelar. —
  teste: cada ação gera um registro com quem, quando e motivo.
- [x] 7. **Regra de repetição** gera as ocorrências. — teste: critério 5.
- [x] 8. **Editar a série**: só esta, esta e as próximas, todas as não pagas.
  — teste: critério 6; ocorrência paga não muda.
- [x] 9. **Tarefa diária** que mantém 12 meses à frente, registrada por
  migração. — teste: rodar duas vezes não duplica.
- [x] 10. **API** de contas bancárias, transferências, contas, baixas e
  regras. — teste: rotas e recusas.
- [x] 11. **API do calendário** do mês. — teste: critérios 8 e 9.
- [x] 12. **Frontend: menu Financeiro e contas bancárias.** — teste:
  componente lista e cria.
- [x] 13. **Frontend: contas** (lançar, baixar, desfazer, cancelar,
  repetição). — teste: componente pede o motivo e a escolha da série.
- [x] 14. **Frontend: calendário.** — teste: critérios 8 e 9 no componente.
- [x] 15. **`docs/DOMINIO.md`**: seção "Financeiro" com os campos e as regras.
  — teste: `mkdocs build --strict`.
