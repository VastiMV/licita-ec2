---
title: "ADR-006 — Conciliação bancária por arquivo OFX, com biblioteca pronta"
status: Aceita
---

# ADR-006 — Conciliação bancária por arquivo OFX, com biblioteca pronta

## Contexto

A conciliação (A7) bate o extrato do banco com as contas baixadas. Os bancos exportam OFX, e cada movimento tem um identificador único.

---

## Critérios da decisão

- Não importar o mesmo movimento duas vezes.
- Ler o OFX antigo (formato irregular) com segurança.
- Funcionar com o banco da Inside.

---

## Opções consideradas

### A. Biblioteca pronta de OFX
- **Mais nativa:** —
- **Mais usada:** Bibliotecas Python conhecidas.
- **Mais à prova de futuro:** Escolhida pela manutenção ativa.
- **A favor:** O formato irregular já é tratado.
- **Contra:** Dependência nova.

### B. Leitor próprio
- **Mais nativa:** Código próprio.
- **Mais usada:** —
- **Mais à prova de futuro:** —
- **A favor:** Sem dependência.
- **Contra:** Muitos casos estranhos para tratar.

### C. Planilha CSV do banco
- **Mais nativa:** —
- **Mais usada:** Todo banco exporta.
- **Mais à prova de futuro:** Colunas mudam por banco.
- **A favor:** Universal.
- **Contra:** Sem identificador único de movimento.

---

## Decisão

Opção A. Casamento: mesmo valor e data com até 2 dias de diferença → automático; mais de uma conta possível → a equipe escolhe; nenhuma → a equipe cria a conta a partir do movimento.

**Por quê:** O identificador único do OFX evita duplicidade, e a biblioteca poupa os casos estranhos do formato.

---

## Consequências

- **Positivas:** Conciliação quase automática.
- **Custo aceito:** Dependência nova.
- **Próximos passos:** Escolher a biblioteca mais bem mantida na construção. Testar com um OFX real do banco da Inside, com dados sensíveis apagados.

---

## Ligações

- **Pesquisa:** fontes no PRD (seção "Fontes da regra de pagamento público") e no código citado.
- **ADRs relacionadas:** ADR-001
- **Documentos a atualizar:** `docs/DOMINIO.md`, `docs/ARQUITETURA.md` e, na ADR-007, `docs/TORRE.md`, no mesmo PR da implementação.
