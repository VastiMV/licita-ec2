---
title: "ADR-005 — Dias úteis contados com a biblioteca `holidays`"
status: Aceita
---

# ADR-005 — Dias úteis contados com a biblioteca `holidays`

## Contexto

A previsão de pagamento federal usa 10 dias úteis para a liquidação (IN SEGES 77/2022). O Licita ainda não conta dias úteis em lugar nenhum.

---

## Critérios da decisão

- Contar feriados nacionais e do estado do órgão.
- Sem manutenção manual anual.
- Erro pequeno aceitável, porque a previsão é editável.

---

## Opções consideradas

### A. Biblioteca `holidays`, nacionais + UF do órgão
- **Mais nativa:** Biblioteca Python dedicada.
- **Mais usada:** Muito usada e mantida.
- **Mais à prova de futuro:** Atualizada pela comunidade.
- **A favor:** Sem manutenção. Cobre feriado estadual.
- **Contra:** Não cobre feriado municipal. Dependência nova.

### B. Tabela própria de feriados nacionais
- **Mais nativa:** Código próprio.
- **Mais usada:** —
- **Mais à prova de futuro:** —
- **A favor:** Sem dependência.
- **Contra:** Erra órgão estadual.

### C. Cadastro manual de feriados
- **Mais nativa:** —
- **Mais usada:** —
- **Mais à prova de futuro:** —
- **A favor:** Cobre municipal.
- **Contra:** Trabalho todo ano; esquecer erra em silêncio.

---

## Decisão

Opção A. A biblioteca `holidays` com os feriados nacionais e os da UF do órgão.

**Por quê:** Cobre os casos que mais importam sem trabalho manual; o que falta (municipal) é corrigido na previsão editável.

---

## Consequências

- **Positivas:** Previsão de pagamento coerente com o calendário do órgão.
- **Custo aceito:** Feriado municipal ignorado: a previsão pode adiantar 1 ou 2 dias.
- **Próximos passos:** Fixar a versão da biblioteca nas dependências do backend.

---

## Ligações

- **Pesquisa:** fontes no PRD (seção "Fontes da regra de pagamento público") e no código citado.
- **ADRs relacionadas:** ADR-002
- **Documentos a atualizar:** `docs/DOMINIO.md`, `docs/ARQUITETURA.md` e, na ADR-007, `docs/TORRE.md`, no mesmo PR da implementação.
