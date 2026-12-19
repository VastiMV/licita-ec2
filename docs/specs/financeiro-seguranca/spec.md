---
title: Financeiro — segurança e avisos
audience: desenvolvimento, agentes de IA
owner: Operação Inside
---

# Spec: Financeiro — segurança e avisos

Terceira de cinco specs do [PRD do financeiro](../financeiro/prd.md) (GEN-108).
Depende de [`financeiro-base`](../financeiro-base/spec.md) e
[`financeiro-licitacao`](../financeiro-licitacao/spec.md).

## Resumo

Protege contra o golpe do boleto e avisa a equipe: confere o boleto antes de
pagar, exige o favorecido que o banco mostrou, avisa quando os dados bancários
de um fornecedor mudam e manda os avisos do financeiro para o sino e o
Telegram.

Caso real que motiva a spec: o PDF do boleto mostrava o nome do fornecedor,
mas um vírus tinha trocado o código de barras; ao digitar o código, o banco
mostrou outra empresa como favorecida. Prejuízo de R$ 3.800,00. O PDF não
prova nada; só o favorecido que o banco mostra prova.

---

## Atores e escopo

Atores
- Qualquer usuário logado do Licita.
- Processo diário de avisos.

Dentro do escopo
- Leitura e conferência do boleto (PRD FR-014, ADR-004).
- Favorecido final digitado a partir da tela do banco.
- Aviso de troca de dados bancários do fornecedor.
- Avisos do financeiro no sino e no Telegram (PRD FR-017).

Fora do escopo
- Ligar à API do banco (ADR-009, adiada).
- Ler o código do boleto direto do PDF.
- Aviso de valor recebido menor que a nota (spec `financeiro-gestao`).

---

## Critérios de aceite

1. Linha digitável com dígito verificador errado é recusada, com o motivo.
2. A linha digitável mostra banco, valor e vencimento, inclusive de boletos
   com vencimento depois de fevereiro de 2025 (fator de vencimento
   reiniciado).
3. Boleto com valor ou vencimento diferente da nota gera alerta no sino e no
   Telegram.
4. Boleto de banco diferente dos boletos já pagos àquele fornecedor gera
   alerta.
5. Para marcar como pago, a pessoa digita o nome e o CNPJ do favorecido que o
   banco mostrou. Iguais ao cadastro do fornecedor: libera. Diferentes:
   bloqueia, mostra "o banco vai pagar para OUTRA empresa: não pague" e avisa
   no sino e no Telegram.
6. Fornecedor com PIX no cadastro ganha a sugestão de pagar por PIX com a
   chave do cadastro.
7. Conta a pagar que vence amanhã: sino e Telegram.
8. Conta a pagar vencida e não paga: sino e Telegram.
9. Descasamento pagar × receber: sino e Telegram.
10. Pagamento do órgão atrasado (passou da previsão): só sino.
11. Conta "data a confirmar": só sino.
12. Nenhum aviso de Telegram leva dado bancário ou CPF.
13. Valor ou vencimento divergente só deixa pagar com motivo escrito, que
    aparece no histórico.
14. Troca de dados bancários de um fornecedor gera aviso no sino e no
    Telegram.
15. Conta vencida avisa de novo a cada 3 dias e para quando é paga.

---

## Requisitos funcionais

### Leitura do boleto
Linha digitável colada ou digitada: banco, valor, vencimento e dígitos
verificadores, pela regra da Febraban, com o fator de vencimento reiniciado em
2025 (ADR-004). O PDF do boleto fica anexado à conta.

**Exceções**
- Linha inválida: recusada com o motivo.
- Boleto de concessionária (água, luz): lido pelo formato próprio, sem
  comparação com nota.

### Conferência antes de pagar
Compara valor e vencimento com a nota do fornecedor e o banco com os boletos
já pagos a ele.

**Exceções**
- Divergência de valor ou vencimento: alerta e motivo obrigatório para seguir.

### Favorecido final
A pessoa digita o nome e o CNPJ que o banco mostrou. CNPJ com `*` nos dígitos
que o banco esconde é aceito; os dígitos visíveis precisam bater. O nome é
comparado sem acento, sem pontuação e sem LTDA, ME, EPP.

**Exceções**
- Diferente do cadastro: bloqueia sempre, sem motivo que libere.

### Troca de dados bancários
Mudar banco, agência, conta ou chave PIX no cadastro do fornecedor gera aviso
com quem mudou e quando (sem os dados).

### Avisos
| Aviso | Sino | Telegram | Repetição |
|---|---|---|---|
| Vence amanhã | sim | sim | uma vez |
| Vencida e não paga | sim | sim | no vencimento e a cada 3 dias |
| Descasamento | sim | sim | quando surge ou muda |
| Boleto divergente | sim | sim | uma vez por conferência |
| Favorecido diferente | sim | sim | uma vez por conferência |
| Troca de dados bancários | sim | sim | uma vez por troca |
| Órgão atrasado | sim | não | uma vez por parcela |
| Data a confirmar | sim | não | uma vez por conta |

---

## Decisões e regras que sustentam

- ADRs: [ADR-004 — leitura do boleto](../financeiro/adr/adr-004-leitura-do-boleto.md).
- Regras: `AGENTS.md`; avisos "Precisa de você" e Telegram só para o urgente
  (GEN-104, `apps/notificacoes/models.py`).

---

## Perguntas em aberto

- Nenhuma.
