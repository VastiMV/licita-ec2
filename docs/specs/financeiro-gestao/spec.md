---
title: Financeiro — gestão
audience: desenvolvimento, agentes de IA
owner: Operação Inside
---

# Spec: Financeiro — gestão

Quarta de cinco specs do [PRD do financeiro](../financeiro/prd.md) (GEN-108).
Depende de [`financeiro-base`](../financeiro-base/spec.md) e
[`financeiro-licitacao`](../financeiro-licitacao/spec.md).

## Resumo

Categorias (plano de contas), centros de custo, valor retido, a visão por
fornecedor e o lucro real de cada licitação comparado com o Cotador.

---

## Atores e escopo

Atores
- Qualquer usuário logado do Licita.

Dentro do escopo
- Plano de contas configurável (PRD FR-002).
- Centros de custo configuráveis; um por licitação, automático (PRD FR-002,
  B1).
- Valor retido e aviso de retenção indevida (PRD FR-011).
- Fornecedor: total a pagar e histórico (PRD FR-015).
- Lucro real × Cotador (PRD FR-016).

Fora do escopo
- Resultado do mês (DRE) e exportação (spec `financeiro-relatorios`).

---

## Critérios de aceite

1. Toda conta tem categoria; conta sem categoria é recusada.
2. Conta nascida de uma licitação já vem com o centro de custo dela.
3. Despesa sem licitação vai para o centro de custo "Geral", ou outro
   escolhido.
4. Recebimento menor que a nota gera aviso de retenção indevida, só no sino,
   com a diferença em R$.
5. Por fornecedor: total em aberto por vencimento e histórico de compras e
   pagamentos por licitação.
6. A tela de lucro mostra, por licitação, previsto × real de venda, produto,
   frete, outros custos e tributos, com a diferença em R$ e em %.
7. Com conta em aberto no centro de custo, o lucro real aparece "parcial".
8. Apagar categoria com contas oferece "mover e apagar" ou "desativar";
   desativada some das escolhas novas e continua nas contas antigas.
9. Categoria sem contas é apagada direto.
10. O mesmo vale para centros de custo; o de uma licitação não é apagado
    enquanto a licitação existir.

---

## Requisitos funcionais

### Plano de contas
Lista pronta, totalmente configurável: criar, renomear, reorganizar em grupos,
apagar.

Lista inicial
- Receitas: venda a órgão público; outras receitas.
- Custos da licitação: produto; frete; garantia contratual; outros custos da
  licitação.
- Despesas da empresa: aluguel; internet e telefone; contador; salários e
  encargos; impostos (DAS); tarifas bancárias; outras despesas.

**Exceções**
- Categoria com contas: mover e apagar, ou desativar.

### Centros de custo
Começa com "Geral". Cada licitação ganha o seu, sozinha. Mesmas regras de
apagar e desativar das categorias.

### Valor retido
No recebimento: valor que caiu e valor retido. A Inside é optante pelo Simples
Nacional e a declaração vai na nota; a previsão é o valor cheio da nota.

**Exceções**
- Recebido menor que a nota: aviso de retenção indevida (só sino).

### Fornecedor
Total em aberto por vencimento; histórico do que vendeu (por licitação) e do
que foi pago.

### Lucro real × Cotador
Por licitação, lado a lado:

| Parte | Previsto (Cotador) | Real (financeiro) |
|---|---|---|
| Venda | valor cotado | recebido do órgão |
| Produto | custo do Cotador | contas da categoria produto |
| Frete | frete e transporte do Cotador | contas da categoria frete |
| Outros | outros e garantia do Cotador | demais contas do centro de custo |
| Tributos | % da cotação × venda cotada, por item | % da cotação × venda recebida, por item |

"Parcial" enquanto houver conta em aberto no centro de custo.

---

## Decisões e regras que sustentam

- ADRs: [ADR-001 — módulo novo](../financeiro/adr/adr-001-modulo-financeiro.md).
- Regras: `AGENTS.md`; conta do Cotador em `docs/DOMINIO.md` (seção
  `Cotacao`) e `apps/cotador/formulas.py`.

---

## Perguntas em aberto

- Nenhuma.
