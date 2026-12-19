---
title: PRD — Licita Financeiro
audience: operação, desenvolvimento, agentes de IA
owner: Operação Inside
---

# PRD: Licita — Financeiro (contas a pagar e a receber)

Cartão: GEN-108. Gerado pela entrevista `prd` do sdd-generators (claude-kit),
adaptada às regras do `AGENTS.md` (raiz do repositório): em português e
salvo junto da spec do financeiro.

## Resumo

Um módulo financeiro completo dentro do Licita, com o que um sistema de gestão
de mercado oferece (contas bancárias, contas a pagar e a receber, fluxo de
caixa, conciliação, resultado do mês), **mais** o que é próprio de licitação
e da realidade da Inside: entrega em partes, notas fiscais por entrega,
empenho virando conta a receber, previsão de pagamento do órgão pela lei e
pelo edital, casamento entre o que pagar ao fornecedor e o que receber do
órgão, conferência de boleto contra golpe e lucro real comparado com o
Cotador.

A empresa tem **caixa zero**: o dinheiro do órgão é o que paga o fornecedor.
O financeiro existe para que nenhuma conta vença antes do dinheiro chegar sem
que alguém saiba.

---

## Contexto e problema

Público
- Qualquer usuário do Licita. Não há perfis separados nesta entrega.

Principais usos
- Saber quanto cada órgão deve e quando paga.
- Saber quanto a Inside deve a cada fornecedor e quando vence.
- Ver no calendário do mês, dia a dia, quanto entra e quanto sai.
- Saber o lucro real de cada licitação, comparado com o previsto no Cotador.
- Conferir um boleto antes de pagar.

Contexto
- Adição a um produto em uso. O Licita já guarda empenho, liquidação e
  pagamento por licitação (`DocumentoFinanceiro`), lê os órgãos federais no
  Portal da Transparência e tem o estágio Receber na Torre de Controle.
- Hoje o controle financeiro é feito **num caderno**. A Inside está nas
  primeiras licitações ganhas.

Problemas, por prioridade
- **P1 — Golpe do boleto (alta).** Um vírus num computador da equipe
  adulterou o boleto de um fornecedor: **R$ 3.800,00 de prejuízo** numa
  empresa com caixa zero.
- **P2 — Sem visão do pós-licitação (alta).** Não se vê o que foi entregue,
  quando, nem a previsão de pagamento do órgão. Atraso passa despercebido.
- **P3 — Notas fiscais soltas (alta).** A nota do fornecedor e a do frete
  não ficam guardadas juntas, por licitação.
- **P4 — Custo real desconhecido (alta).** Não se sabe se o Cotador está
  cotando com os custos certos (produto + frete).
- **P5 — Fornecedor sem histórico (média).** Não se sabe o que cada
  fornecedor vendeu para a Inside nem quanto foi pago.

---

## Metas e métricas

| Meta | Métrica | Alvo |
|---|---|---|
| M1 — Nenhum pagamento sem conferência | Pagamentos a fornecedor registrados sem a conferência de valor/vencimento e sem a confirmação do CNPJ do beneficiário | 0 |
| M2 — Saber quando cada órgão paga | Contas a receber com previsão de pagamento | 100% |
| M3 — Nenhum atraso de órgão sem aviso | Pagamentos de órgão atrasados sem aviso no sino | 0 |
| M4 — Notas fiscais completas | Entregas com todas as notas esperadas guardadas | 100% |
| M5 — Custo real × cotado | Licitações entregues com lucro real calculado | 100% |
| M6 — Largar o caderno | Contas a pagar e a receber fora do Licita | 0, no 1º mês de uso |
| M7 — Saber quando pagar cada fornecedor | Contas a pagar com vencimento, ou marcadas "data a confirmar" com aviso | 100% |
| M8 — Nenhum descasamento sem aviso | Contas a fornecedor que vencem antes do recebimento previsto da mesma entrega sem alerta | 0 |

---

## Escopo

Incluído — parte A, o financeiro padrão de mercado
- **A1** Contas bancárias e caixa: saldo por conta e transferência entre contas.
- **A2** Plano de contas: categorias de receita e despesa.
- **A3** Centro de custo.
- **A4** Contas a pagar e a receber completas: parcelas, contas que se repetem
  todo mês, juros, multa, desconto, pagamento parcial, cancelamento, anexos.
- **A5** Situação de cada conta: em aberto, vencida, paga, paga em parte,
  cancelada.
- **A6** Fluxo de caixa realizado e previsto, com o calendário do mês dia a
  dia e o saldo previsto.
- **A7** Conciliação bancária por arquivo de extrato (OFX).
- **A8** Resultado gerencial do mês (DRE).
- **A9** Relatórios e exportação para o contador.
- **A10** Avisos de vencimento no sino e no Telegram.
- **A11** Histórico: quem lançou, alterou, pagou e cancelou.

Incluído — parte B, licitação e Inside
- **B1** Cada licitação é um centro de custo: lucro real × previsto no Cotador.
- **B2** Entrega, inclusive em partes: o que foi entregue, quando, comprovante.
- **B3** Notas fiscais juntas por entrega: fornecedor, frete, venda e, na
  triangulação, a remessa.
- **B4** Cada empenho vira conta a receber, com a previsão de pagamento.
- **B5** Impostos retidos pelo órgão (campo "valor retido").
- **B6** Casamento pagar × receber por entrega, com alerta de descasamento.
- **B7** Conferência do boleto antes de pagar.
- **B8** Fornecedor: total a pagar e histórico de compras e pagamentos.
- Despesas da empresa fora das licitações (aluguel, internet, contador,
  salários), fixas e avulsas, dentro do fluxo de caixa.
- Dinheiro que entra fora das licitações (aporte dos sócios, empréstimo):
  conta a receber sem licitação, com categoria "outras receitas" ou uma
  criada pela equipe.

Fora do escopo
- Ligar o Licita à API do banco (futuro).
- Emitir nota fiscal pelo Licita (ele só guarda a nota emitida em outro
  sistema).
- Calcular os impostos da própria Inside e fazer a contabilidade.
- Calcular a folha de pagamento (o salário entra só como conta a pagar).
- Perfis e permissões de acesso.
- O saldo ainda não empenhado de uma ata dentro do fluxo de caixa.


---

## Requisitos funcionais

### FR-001 Contas bancárias e caixa (A1)
Cada conta bancária e o caixa têm saldo próprio. Transferir entre contas não
é receita nem despesa.

**Fluxo principal**
- Cadastrar a conta com o saldo inicial.
- Cada pagamento ou recebimento baixado sai de uma conta ou entra nela.
- O saldo atual e o saldo previsto aparecem por conta e no total.

**Fluxos alternativos e exceções**
- Transferência entre contas: sai de uma, entra na outra, o total não muda.

**Erros esperados**
- Baixa sem conta escolhida: recusada.

**Prioridade:** alta

### FR-002 Plano de contas e centro de custo (A2, A3, B1)
Toda conta a pagar e a receber tem uma categoria (ex.: produto, frete,
aluguel, salários) e um centro de custo. Cada licitação ganha é um centro de
custo.

**Fluxo principal**
- Escolher a categoria ao lançar a conta.
- A conta nascida de uma licitação já vem com o centro de custo dela.

**Fluxos alternativos e exceções**
- Despesa da empresa sem licitação: centro de custo "Inside" (geral).

**Erros esperados**
- Conta sem categoria: recusada.

**Prioridade:** média

### FR-003 Contas a pagar e a receber (A4, A5)
Lançamento completo de contas, com situação calculada.

**Fluxo principal**
- Lançar a conta: descrição, valor, vencimento, categoria, centro de custo,
  anexos.
- Baixar: total ou parcial, com data, conta bancária, juros, multa ou
  desconto e comprovante.
- Situação: em aberto, vencida, paga, paga em parte, cancelada.

**Fluxos alternativos e exceções**
- Conta em parcelas: cada parcela tem vencimento próprio.
- Conta que se repete todo mês (aluguel, salários): gera as parcelas futuras
  e aparece todos os meses no calendário.
- **Data a confirmar:** sem prazo na nota nem no cadastro do fornecedor, a
  conta fica "data a confirmar" e gera aviso no sino (caso SupraPet: prazo
  sem data definida).

**Erros esperados**
- Conta errada não é apagada: é **cancelada**, e fica no histórico.

**Prioridade:** alta

### FR-004 Fluxo de caixa e calendário (A6)
O calendário do mês mostra, em cada dia, o total a pagar, o total a receber e
o saldo previsto.

**Fluxo principal**
- Abrir o mês: cada dia com entradas, saídas e o saldo previsto ao fim do dia.
- Clicar no dia: a lista das contas daquele dia.
- Ver o realizado (o que já foi baixado) e o previsto (o que está em aberto).

**Fluxos alternativos e exceções**
- Dia com saldo previsto negativo: destacado.
- O saldo da ata ainda não empenhado **não entra** (ver FR-012).

**Erros esperados**
- Conta "data a confirmar" não tem dia: aparece numa lista à parte, no mesmo
  mês.

**Prioridade:** alta

### FR-005 Conciliação bancária (A7)
Importar o extrato do banco (arquivo OFX) e bater cada movimento com a conta
baixada no Licita.

**Fluxo principal**
- Importar o arquivo baixado no app do banco.
- Cada movimento é ligado a uma conta baixada, ou fica pendente.

**Fluxos alternativos e exceções**
- Movimento sem conta no Licita: o usuário cria a conta a partir dele.

**Erros esperados**
- Arquivo de outro formato ou de outra conta: recusado com o motivo.

**Prioridade:** baixa

### FR-006 Resultado do mês e relatórios (A8, A9)
Receitas menos despesas do mês, por categoria, e exportação em planilha para
o contador.

**Fluxo principal**
- Escolher o mês: o resultado por categoria e o total.
- Exportar em planilha.

**Erros esperados**
- Mês sem lançamentos: resultado zero, sem erro.

**Prioridade:** baixa

### FR-007 Histórico (A11)
Todo lançamento, alteração, baixa e cancelamento registra quem fez e quando.

**Fluxo principal**
- Abrir uma conta: ver a linha do tempo dela.

**Prioridade:** alta

### FR-008 Entrega em partes (B2)
Uma licitação pode ter várias entregas. Cada entrega tem quantidade, data,
comprovante, caminho das notas e frete próprios (caso IBAMA: entrega
parcial).

**Fluxo principal**
- Lançar a entrega de um empenho: itens, quantidades, data, comprovante.
- A tela mostra o saldo do empenho: entregue e a entregar.
- Cada entrega tem a própria conta a receber e o próprio frete.

**Fluxos alternativos e exceções**
- Transporte: sempre por transportadora, pago pela Inside. Cada frete é de
  uma entrega de uma licitação só.

**Erros esperados**
- Entregar mais do que o empenho: recusado.

**Prioridade:** alta

### FR-009 Notas fiscais por entrega (B3)
As notas de cada entrega ficam guardadas juntas.

**Fluxo principal**
- Caminho normal: nota do fornecedor (fornecedor → Inside), nota de venda
  (Inside → órgão) e nota de frete (CT-e).
- Triangulação (caso IBAMA): as **4 notas** — venda do fornecedor para a
  Inside, remessa do fornecedor para o órgão, venda da Inside para o órgão e
  frete (CT-e).
- Cadastrar a nota do fornecedor cria a conta a pagar: vencimento = data da
  nota + prazo do fornecedor, ou "data a confirmar".
- Cadastrar a nota de frete cria a conta a pagar do frete.

**Fluxos alternativos e exceções**
- Nota faltando: a entrega mostra qual nota falta.

**Erros esperados**
- Nota duplicada (mesmo número e emitente): recusada.

**Prioridade:** alta

### FR-010 Empenho vira conta a receber, com previsão (B4)
Cada empenho gera conta a receber por entrega. A previsão de pagamento é
sugerida pelo prazo do edital e pode ser corrigida à mão.

**Fluxo principal (órgão federal)**
- Antes da liquidação: previsão = data em que o órgão recebeu a nota +
  10 dias úteis (liquidação, IN SEGES 77/2022) + prazo de pagamento do edital.
- Liquidação aparece no Portal da Transparência: previsão = data da
  liquidação + prazo de pagamento do edital.
- Pagamento aparece no Portal: a conta a receber é baixada sozinha.

**Fluxos alternativos e exceções**
- Órgão estadual ou municipal: previsão pelo prazo do edital ou do contrato;
  liquidação e pagamento lançados à mão.
- A equipe pode corrigir a previsão a qualquer momento; a correção fica no
  histórico.

**Erros esperados**
- Edital sem prazo de pagamento: a previsão fica "data a confirmar".

**Prioridade:** alta

### FR-011 Impostos retidos (B5)
A Inside é optante pelo Simples Nacional; a declaração vai na nota fiscal de
venda. A previsão de recebimento é o valor cheio da nota.

**Fluxo principal**
- Ao receber, informar o valor que caiu e o valor retido, se houver.

**Fluxos alternativos e exceções**
- Valor recebido menor que a nota: aviso de retenção indevida no sino.

**Prioridade:** média

### FR-012 Ciclo por empenho e saldo da ata (Torre)
Em registro de preços o órgão empenha quando precisa, em partes, até a ata
vencer; o valor homologado é teto, não venda garantida.

**Fluxo principal**
- Cada empenho tem o próprio ciclo: Entrega → Liquidado → Recebido.
- A licitação só vai para **Recebido** na Torre quando todos os empenhos
  emitidos foram entregues e pagos **e** a ata venceu ou o saldo acabou.
- O cartão mostra o andamento (ex.: "2 de 3 entregas pagas") e o saldo da ata
  que ainda pode ser empenhado, com a data de vencimento.
- O saldo da ata não entra no fluxo de caixa: aparece só no quadro
  **"Potencial das atas"**.

**Fluxos alternativos e exceções**
- Contrato sem ata: o saldo é o do contrato.

**Prioridade:** alta

### FR-013 Casamento pagar × receber (B6)
Cada conta a pagar de uma entrega (fornecedor e frete) é casada com a conta a
receber da mesma entrega.

**Fluxo principal**
- Se o fornecedor vence antes do recebimento previsto, gera alerta de
  descasamento com os dias de diferença (ex.: SupraPet vence em 30 dias,
  previsão do IBAMA em 45: 15 dias descobertos).
- O alerta é recalculado quando a previsão muda (liquidação, correção à mão).

**Prioridade:** alta

### FR-014 Conferência do boleto (B7)
Antes de marcar um boleto como pago, o Licita confere o que pode e exige a
confirmação do que só o banco mostra.

**Fluxo principal**
- Ler a linha digitável: banco, valor e vencimento.
- Comparar valor e vencimento com a nota do fornecedor; diferença gera alerta.
- Banco do boleto diferente do usado antes por aquele fornecedor: alerta.
- Para marcar como pago: confirmar que o CNPJ do beneficiário mostrado pelo
  banco é o do cadastro do fornecedor (o Licita mostra o CNPJ cadastrado).
- Fornecedor com PIX no cadastro: sugerir pagar pela chave do cadastro.

**Fluxos alternativos e exceções**
- Troca de dados bancários no cadastro do fornecedor: gera aviso.

**Erros esperados**
- Linha digitável inválida: recusada com o motivo.

**Prioridade:** alta

### FR-015 Fornecedor: total a pagar e histórico (B8)
**Fluxo principal**
- Por fornecedor: total em aberto, por vencimento.
- Histórico: o que vendeu para a Inside (por licitação) e quanto foi pago.

**Prioridade:** média

### FR-016 Lucro real × Cotador (B1)
Por licitação, previsto × real lado a lado, com a diferença em R$ e em %.

**Fluxo principal**
- Venda: cotado × o que o órgão pagou.
- Produto: custo do Cotador × nota do fornecedor.
- Frete: frete do Cotador × nota de frete.
- Tributos: as porcentagens **da cotação** aplicadas à venda cotada e à venda
  recebida.

**Prioridade:** média

### FR-017 Avisos (A10)
| Aviso | Sino | Telegram |
|---|---|---|
| Conta a pagar vence amanhã | sim | sim |
| Conta a pagar vencida e não paga | sim | sim |
| Descasamento pagar × receber | sim | sim |
| Boleto com valor ou vencimento diferente da nota | sim | sim |
| Pagamento do órgão atrasado | sim | não |
| Liquidação ou pagamento novo no Portal | sim | não (já existe) |
| Valor recebido menor que a nota | sim | não |
| Conta com "data a confirmar" | sim | não |

Nenhum aviso de Telegram leva dado bancário ou CPF.

**Prioridade:** alta

---

## Metas de qualidade

Velocidade
- Calendário, listas e fluxo de caixa abrem em até 2 segundos com 1 ano de
  lançamentos.

Disponibilidade
- A mesma do Licita hoje.

Segurança
- Só usuário logado acessa.
- Dados bancários de fornecedor só mudam com confirmação; toda troca gera
  aviso.

Histórico
- Todo lançamento, alteração, baixa e cancelamento registra quem e quando.

Integridade
- Valores em centavos exatos.
- Nada é apagado: o que está errado é cancelado.

Guarda de documentos
- Notas fiscais e comprovantes guardados por no mínimo 10 anos.

Dados pessoais (LGPD) e acessibilidade
- Dados bancários e CPF de terceiros só para usuário logado, nunca no Telegram.
- As regras de escrita e de cor do Licita (português direto, tabelas, cores
  testadas para daltonismo).

---

## Dependências

### Externa: Portal da Transparência
Liquidação e pagamento dos órgãos federais. Já ligado ao Licita.

### Externa: banco da Inside
Extrato em arquivo OFX para a conciliação. DDA ligado no banco, contra
boleto falso.

### Organizacional: fornecedores
Mandar a nota fiscal e o boleto de cada venda.

### Organizacional: contador
Dizer o formato de planilha que quer receber.

### Organizacional: equipe
Lançar à mão a liquidação e o pagamento dos órgãos não federais.

### Produto: módulos do Licita
Cadastro de fornecedores (banco, PIX, condição de pagamento), Cotador (custo
e tributos previstos), Armazenamento (onde notas e comprovantes são
gravados) e Torre de Controle (passa a ler entrega, liquidação e pagamento do
financeiro, com a regra do FR-012).

---

## Riscos e mitigação

### A equipe não lança tudo e volta ao caderno
- **Probabilidade:** média
- **Impacto:** o fluxo de caixa mostra números errados e ninguém confia nele.
- **Mitigação:**
  - a conta nasce sozinha da nota e do empenho;
  - aviso para "data a confirmar".
- **Plano B:** revisão semanal de 15 minutos do que ficou fora do Licita.

### O órgão atrasa além da previsão
- **Probabilidade:** alta
- **Impacto:** o fornecedor vence antes de o dinheiro chegar.
- **Mitigação:**
  - previsão ajustada pela liquidação;
  - avisos de atraso e de descasamento.
- **Plano B:** negociar mais prazo com o fornecedor antes do vencimento.

### Novo golpe de boleto ou de troca de dados bancários
- **Probabilidade:** média
- **Impacto:** prejuízo direto.
- **Mitigação:**
  - conferência do boleto (FR-014);
  - aviso em toda troca de dados bancários;
  - PIX pela chave do cadastro; DDA no banco.
- **Plano B:** avisar o banco na hora; no PIX, pedir a devolução pelo MED.

### O escopo é grande e a entrega demora
- **Probabilidade:** alta
- **Impacto:** o caderno continua por meses.
- **Mitigação:**
  - entregar por prioridade: alta, depois média, depois baixa.
- **Plano B:** planilha provisória até a prioridade alta ficar pronta.

### O Portal da Transparência atrasa ou sai do ar
- **Probabilidade:** média
- **Impacto:** a previsão fica desatualizada.
- **Mitigação:**
  - lançamento manual sempre possível;
  - a sincronia tenta de novo no dia seguinte.
- **Plano B:** lançar a liquidação à mão a partir do órgão.

### Vazamento de dados bancários
- **Probabilidade:** baixa
- **Impacto:** golpe ou multa da LGPD.
- **Mitigação:**
  - só usuário logado vê; nada sensível no Telegram.
- **Plano B:** trocar os dados afetados e avisar os fornecedores.

---

## Critérios de aceite

Contas e caixa
- [ ] Cadastrar uma nota de fornecedor cria a conta a pagar, com vencimento =
  data da nota + prazo do fornecedor, ou marcada "data a confirmar".
- [ ] Cadastrar um empenho cria a conta a receber, com previsão pelo prazo do
  edital, editável.
- [ ] Uma despesa mensal aparece todos os meses no calendário.
- [ ] Uma conta pode ser cancelada e nunca apagada; o histórico mostra quem
  cancelou e quando.
- [ ] O calendário do mês mostra, por dia, o total a pagar, o total a receber
  e o saldo previsto.

Licitação
- [ ] Uma licitação aceita várias entregas, cada uma com notas, conta a
  receber e frete próprios.
- [ ] Na triangulação, a entrega pede as 4 notas.
- [ ] Órgão federal: a liquidação no Portal muda a previsão para liquidação +
  prazo do edital.
- [ ] Órgão federal: o pagamento no Portal baixa a conta a receber.
- [ ] A Torre só marca Recebido com todos os empenhos pagos e a ata vencida ou
  sem saldo.
- [ ] O saldo da ata não aparece no fluxo de caixa, só em "Potencial das atas".
- [ ] A tela de lucro mostra previsto (Cotador) × real, por licitação.

Segurança contra golpe
- [ ] Boleto com valor ou vencimento diferente da nota gera alerta no sino e
  no Telegram.
- [ ] Só dá para marcar como pago depois de confirmar o CNPJ do beneficiário.
- [ ] Trocar os dados bancários de um fornecedor gera aviso.

Avisos
- [ ] Conta a fornecedor que vence antes do recebimento previsto da mesma
  entrega gera aviso no sino e no Telegram.
- [ ] Valor recebido menor que a nota gera aviso de retenção indevida.

---

## Testes e validação

Testes obrigatórios
- Testes automáticos de cada regra: vencimento, previsão pelo edital,
  liquidação + prazo, baixa pelo Portal, Recebido da Torre, casamento.
- Casos reais como exemplo fixo: IBAMA (entrega em partes, triangulação com
  4 notas, mais de um empenho), SupraPet (nota de 30 dias × previsão do
  IBAMA) e o golpe do boleto (boleto com valor ou banco diferente barrado).
- Registros do Portal no formato real da API, como em
  `test_sincronia_transparencia.py`.

Validação com a equipe
- Um mês em paralelo: caderno e Licita; no fim do mês os dois batem.
- Depois disso, o caderno é aposentado (M6).
- Cada parte publicada passa pela etapa Testando do Jira antes de Done.

---

## Decisões técnicas a tomar (ADRs candidatas)

Escritas à parte, antes da spec. O PRD não as resolve.

- D1 — Onde o financeiro mora no código: módulo novo ou crescer em cima do
  `DocumentoFinanceiro`.
- D2 — Como as contas se ligam ao empenho, à liquidação e ao pagamento já
  guardados.
- D3 — Como as notas fiscais entram: importar o XML da NF-e ou digitar com o
  PDF anexado.
- D4 — Como ler o boleto (linha digitável).
- D5 — Como contar dias úteis: quais feriados entram.
- D6 — Como importar o extrato OFX.
- D7 — Como a Torre calcula a etapa por empenho, com o saldo da ata.
- D8 — Como guardar as despesas que se repetem todo mês.
- D9 — Ligar o Licita à API do banco (futuro, fora desta entrega).

---

## Fontes da regra de pagamento público

- Lei 4.320/1964, art. 63 (liquidação).
- Lei 14.133/2021, art. 140 (recebimento provisório e definitivo).
- IN SEGES/ME 77/2022 (prazo de liquidação de 10 dias úteis no âmbito
  federal).
- IN RFB 1.234/2012 (retenção na fonte; optante do Simples dispensado).
