---
title: Financeiro — licitação
audience: desenvolvimento, agentes de IA
owner: Operação Inside
---

# Spec: Financeiro — licitação

Segunda de cinco specs do [PRD do financeiro](../financeiro/prd.md) (GEN-108).
Depende de [`financeiro-base`](../financeiro-base/spec.md).

## Resumo

Liga o financeiro à licitação: o empenho vira conta a receber, cada entrega
vira uma parcela com as suas notas, as notas do fornecedor e do frete viram
contas a pagar, a previsão de pagamento do órgão segue a lei e o edital, e o
casamento pagar × receber mostra quando o fornecedor vence antes do dinheiro
do órgão. A Torre de Controle passa a ler o estágio Receber daqui.

---

## Atores e escopo

Atores
- Qualquer usuário logado do Licita.
- Sincronia diária do Portal da Transparência (já existe).

Dentro do escopo
- Entrega em partes, prevista e entregue (PRD FR-008).
- Notas fiscais por entrega, por XML ou digitadas (PRD FR-009, ADR-003).
- Empenho como conta a receber, entrega como parcela (PRD FR-010, ADR-002).
- Previsão de pagamento por dias úteis e prazo do edital (PRD FR-010,
  ADR-005).
- Casamento pagar × receber (PRD FR-013).
- Torre por empenho e saldo da ata (PRD FR-012, ADR-007).
- Migração das licitações que já têm empenho.

Fora do escopo (outras specs)
- Envio dos avisos para o sino e o Telegram (`financeiro-seguranca`). Aqui o
  alerta é calculado e mostrado na tela.
- Conferência do boleto (`financeiro-seguranca`).
- Valor retido, lucro real e centro de custo (`financeiro-gestao`).

---

## Critérios de aceite

1. Lançar um empenho de R$ 10.000 cria uma conta a receber de R$ 10.000 com
   saldo a entregar de R$ 10.000.
2. Uma entrega com nota de venda de R$ 4.000 vira uma parcela de R$ 4.000 e o
   saldo a entregar cai para R$ 6.000.
3. Entregar mais do que o empenho é recusado.
4. O XML da nota do fornecedor cria a conta a pagar com o vencimento da nota;
   sem vencimento na nota, usa a condição de pagamento do cadastro do
   fornecedor; sem as duas, "data a confirmar".
5. A mesma nota enviada duas vezes é recusada (chave de 44 dígitos, ou número
   + emitente na digitada).
6. Na triangulação, a entrega mostra quais das 4 notas faltam (venda do
   fornecedor, remessa, venda da Inside, frete).
7. Órgão federal sem liquidação: previsão = nota entregue ao órgão + 10 dias
   úteis (feriados nacionais e da UF do órgão) + prazo do edital.
8. Liquidação chega pelo Portal: previsão = data da liquidação + prazo do
   edital.
9. Pagamento chega pelo Portal: a parcela de mesmo valor do empenho é baixada;
   com mais de uma possível, fica "a ligar" para a equipe escolher.
10. Nota do fornecedor que vence antes da previsão de recebimento da mesma
    entrega mostra o alerta de descasamento com os dias de diferença.
11. A Torre só mostra Recebido com todos os empenhos pagos e a ata vencida ou
    sem saldo; o cartão mostra o andamento e o saldo da ata.
12. As licitações que já têm empenho ganham conta a receber e parcelas na
    migração.
13. Lançar a nota do fornecedor para um empenho cria a entrega prevista e já
    mostra o alerta, se o fornecedor vencer antes da previsão estimada.
14. Órgão estadual ou municipal: previsão = nota entregue ao órgão + prazo do
    edital, sem os 10 dias úteis.

---

## Requisitos funcionais

### Prazo de pagamento do edital
Campo na licitação: número de dias (sugerido 30) e "corridos / úteis"
(sugerido corridos).

**Exceções**
- Sem prazo: a previsão fica "data a confirmar".

### Entrega prevista e entregue
A entrega nasce **prevista** quando a nota do fornecedor é lançada para um
empenho, e passa a **entregue** quando a mercadoria chega (data, quantidades,
comprovante). Campo "nota entregue ao órgão em", que vem com a data da entrega.
Campo "caminho das notas": normal ou triangulação. Transporte sempre por
transportadora paga pela Inside; um frete por entrega.

**Exceções**
- Quantidade acima do saldo do empenho: recusada.

### Notas fiscais
Por XML (NF-e e CT-e) ou digitadas com o PDF. A nota do fornecedor e a do frete
criam contas a pagar (spec `financeiro-base`). A nota de venda define o valor
da parcela.

**Exceções**
- Nota duplicada: recusada.
- XML inválido ou de outra empresa: recusado com o motivo.

### Previsão de pagamento
- Estimada (entrega prevista): hoje + prazo de entrega do fornecedor + 10 dias
  úteis (só federal) + prazo do edital.
- Real (entrega entregue): nota entregue ao órgão + 10 dias úteis (só federal)
  + prazo do edital.
- Liquidação (federal, pelo Portal): data da liquidação + prazo do edital.
- Editável à mão a qualquer momento; a edição fica no histórico.
- Esfera do órgão (federal, estadual, municipal) pelo dado do PNCP.

### Ligação com o Portal
Liquidação e pagamento do Portal são ligados à parcela de mesmo valor no mesmo
empenho. Sem par único: "a ligar".

### Casamento pagar × receber
Por entrega: compara o vencimento de cada conta a pagar (fornecedor e frete)
com a previsão de recebimento. Recalculado quando qualquer data muda.

### Torre
Estágio Receber lido do financeiro. Cada empenho com o próprio ciclo (Entrega
→ Liquidado → Recebido). Recebido só com todos os empenhos pagos e a ata
vencida ou sem saldo. Saldo da ata no cartão e em "Potencial das atas"; nunca
no fluxo de caixa.

---

## Decisões e regras que sustentam

- ADRs: [ADR-002](../financeiro/adr/adr-002-conta-a-receber-por-empenho.md),
  [ADR-003](../financeiro/adr/adr-003-entrada-de-notas-fiscais.md),
  [ADR-005](../financeiro/adr/adr-005-dias-uteis-e-feriados.md),
  [ADR-007](../financeiro/adr/adr-007-torre-le-o-financeiro.md).
- Regras: `AGENTS.md`; Torre em `docs/TORRE.md`.

---

## Perguntas em aberto

- Nenhuma.
