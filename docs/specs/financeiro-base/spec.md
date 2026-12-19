---
title: Financeiro — base
audience: desenvolvimento, agentes de IA
owner: Operação Inside
---

# Spec: Financeiro — base

Primeira de cinco specs do [PRD do financeiro](../financeiro/prd.md) (GEN-108).

## Resumo

O básico de qualquer financeiro: contas bancárias com saldo, contas a pagar e
a receber com parcelas, baixa, cancelamento e desfazer pagamento, contas que
se repetem, histórico de tudo e o calendário do mês com o saldo previsto dia a
dia.

---

## Atores e escopo

Atores
- Qualquer usuário logado do Licita (sem perfis separados).

Dentro do escopo
- Contas bancárias e caixa: saldo e transferência entre contas (PRD FR-001).
- Contas a pagar e a receber: parcelas, baixa total ou parcial com juros,
  multa e desconto, cancelamento, desfazer pagamento (PRD FR-003).
- Situação calculada: em aberto, vencida, paga, paga em parte, cancelada.
- Contas que se repetem (PRD FR-003, ADR-008).
- Histórico (PRD FR-007).
- Calendário e fluxo de caixa (PRD FR-004).

Fora do escopo (outras specs)
- Licitação, entregas, notas fiscais, empenho e Torre (`financeiro-licitacao`).
- Boleto e avisos (`financeiro-seguranca`).
- Categorias, centro de custo, valor retido, fornecedor, lucro
  (`financeiro-gestao`).
- Conciliação, resultado do mês, exportação (`financeiro-relatorios`).

---

## Critérios de aceite

1. Dado uma conta bancária com saldo inicial de R$ 1.000, quando uma conta a
   pagar de R$ 300 é baixada nela, então o saldo passa a R$ 700.
2. Dado uma transferência de R$ 200 entre duas contas bancárias, então o saldo
   total não muda.
3. Dado uma conta de R$ 1.000, quando são pagos R$ 400, então ela fica "paga
   em parte" com R$ 600 em aberto.
4. Dado uma conta em aberto com vencimento ontem, então ela aparece como
   "vencida".
5. Dado um aluguel lançado com "repete todo mês, sem fim", então existem
   ocorrências nos próximos 12 meses.
6. Quando uma ocorrência é editada com "esta e as próximas", então as
   anteriores e as já pagas não mudam.
7. Quando uma conta é cancelada, então ela sai do fluxo de caixa e continua no
   histórico com quem cancelou e quando.
8. Dado um mês com contas, então o calendário mostra por dia as entradas, as
   saídas e o saldo previsto; dia com saldo negativo fica destacado.
9. Conta "data a confirmar" aparece numa lista à parte no calendário.
10. Quando um pagamento é desfeito, então a conta volta a ficar em aberto, o
    saldo do banco volta ao que era, e o histórico mostra quem desfez, quando
    e por quê.

---

## Requisitos funcionais

### Contas bancárias
Cadastro com nome e saldo inicial numa data. Saldo atual = saldo inicial +
recebimentos − pagamentos ± transferências. Transferência não é receita nem
despesa.

**Exceções**
- Conta bancária com movimento não é apagada: é desativada.

### Contas a pagar e a receber
Descrição, natureza (pagar ou receber), valor, vencimento (ou "data a
confirmar"), anexos e parcelas. Baixa com data, conta bancária, valor pago,
juros, multa e desconto; várias baixas até quitar.

**Exceções**
- Baixa sem conta bancária: recusada.
- Baixa maior que o saldo em aberto: recusada.
- Conta paga não é editada: primeiro desfaz o pagamento.

### Situação
Calculada, nunca digitada: cancelada > paga > paga em parte > vencida > em
aberto.

### Cancelar e desfazer pagamento
Cancelar e desfazer pedem motivo obrigatório. Nada é apagado.

**Exceções**
- Conta com baixa não é cancelada: primeiro desfaz o pagamento.

### Contas que se repetem
Ao lançar, "repete": mensal, semanal ou anual; até uma data, N vezes ou sem
fim. Ocorrências mantidas 12 meses à frente. Editar pergunta: só esta, esta e
as próximas, ou todas as não pagas. Ocorrências pagas nunca mudam (ADR-008).

### Histórico
Lançar, editar, baixar, desfazer e cancelar registram quem, quando, o que
mudou e o motivo, quando houver.

### Calendário e fluxo de caixa
Mês a mês, por dia: entradas, saídas e saldo previsto ao fim do dia (saldo
atual + contas em aberto até aquele dia). Clicar no dia lista as contas.
Lista à parte para "data a confirmar".

---

## Decisões e regras que sustentam

- ADRs: [ADR-001 — módulo novo](../financeiro/adr/adr-001-modulo-financeiro.md),
  [ADR-008 — contas que se repetem](../financeiro/adr/adr-008-contas-que-se-repetem.md).
- Regras: `AGENTS.md` (português, testes antes do PR, documentação no mesmo
  PR).

---

## Perguntas em aberto

- Nenhuma.
