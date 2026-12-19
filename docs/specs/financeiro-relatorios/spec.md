---
title: Financeiro — relatórios
audience: desenvolvimento, agentes de IA
owner: Operação Inside
---

# Spec: Financeiro — relatórios

Quinta de cinco specs do [PRD do financeiro](../financeiro/prd.md) (GEN-108).
Depende de [`financeiro-base`](../financeiro-base/spec.md) e
[`financeiro-gestao`](../financeiro-gestao/spec.md).

## Resumo

Conciliação bancária pelo arquivo OFX, o resultado do mês (DRE) em regime de
caixa e de competência, e a exportação em planilha para o contador.

---

## Atores e escopo

Atores
- Qualquer usuário logado do Licita.

Dentro do escopo
- Conciliação bancária por OFX (PRD FR-005, ADR-006).
- Resultado do mês por grupo e categoria (PRD FR-006).
- Exportação para o contador (PRD FR-006).

Fora do escopo
- Ligar à API do banco (ADR-009, adiada).
- Formato específico do contador: entra como ajuste quando ele informar.
- O lucro estimado de "Relatórios › Mês a mês" (continua como está).

---

## Critérios de aceite

1. Importar um OFX cria os movimentos do banco; importar o mesmo arquivo de
   novo não duplica nada.
2. OFX de uma conta não cadastrada é recusado, com o motivo.
3. Movimento com mesmo valor e data com até 2 dias de diferença de uma conta
   baixada é casado sozinho.
4. Com mais de uma conta possível, a equipe escolhe.
5. Movimento sem conta no Licita permite criar a conta a partir dele.
6. A tela mostra conciliados, pendentes e a diferença entre o saldo do banco e
   o saldo do Licita.
7. O resultado do mês mostra receitas − despesas por grupo e categoria do
   plano de contas.
8. A exportação gera uma planilha com todos os lançamentos do período.
9. A chave caixa/competência muda o mês em que cada lançamento entra.
10. A planilha tem uma aba por mês do período, com as colunas combinadas.

---

## Requisitos funcionais

### Conciliação OFX
Importar o arquivo do banco. Movimento identificado pelo código único do OFX;
conta bancária identificada pelo número no arquivo. Casamento: mesmo valor e
data com até 2 dias → automático; mais de uma opção → a equipe escolhe;
nenhuma → criar a conta a partir do movimento. Desfazer um casamento é
possível e fica no histórico.

**Exceções**
- Arquivo em outro formato: recusado com o motivo.
- Conta bancária não cadastrada: recusado com o motivo.

### Resultado do mês
Receitas − despesas por grupo e categoria, com duas visões:
- **Caixa:** data em que o dinheiro entrou ou saiu.
- **Competência:** data de emissão da nota, quando a conta veio de uma nota;
  senão o mês do vencimento.
A tela diz que o número é real (financeiro), diferente do lucro estimado de
"Relatórios › Mês a mês".

### Exportação para o contador
Planilha Excel padrão, uma aba por mês do período. Colunas: data, descrição,
categoria, centro de custo, fornecedor ou órgão, número da nota, valor,
situação, conta bancária, data do pagamento.

**Exceções**
- Período sem lançamentos: planilha com as abas vazias e o cabeçalho.

---

## Decisões e regras que sustentam

- ADRs: [ADR-006 — conciliação OFX](../financeiro/adr/adr-006-conciliacao-ofx.md).
- Regras: `AGENTS.md`.

---

## Perguntas em aberto

- Nenhuma.
