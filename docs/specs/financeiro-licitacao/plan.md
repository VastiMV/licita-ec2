---
title: Financeiro — licitação — Plano
audience: desenvolvimento, agentes de IA
---

# Plano: Financeiro — licitação

## Abordagem técnica

Constrói sobre `apps/financeiro` (spec `financeiro-base`, ADR-001). O empenho
que já existe (`DocumentoFinanceiro` tipo empenho) ganha uma conta a receber
que aponta para ele; as entregas (`Entrega`, que já existe) são as parcelas
(ADR-002). As notas fiscais entram por XML lido com `defusedxml`, ou digitadas
com o PDF, e os arquivos vão para o Armazenamento (ADR-003). A previsão de
pagamento é um cálculo único que usa a biblioteca `holidays` com os feriados
nacionais e da UF do órgão (ADR-005), e guarda a origem da data (estimada,
real, liquidação, manual).

A sincronia do Portal (`apps/licitacoes/sincronia_transparencia.py`), depois
de gravar liquidação ou pagamento, liga o registro à parcela e recalcula a
previsão; sem par único, o registro fica "a ligar". A Torre
(`apps/licitacoes/torre.py`) passa a ler o estágio Receber das parcelas
(ADR-007); Preparar, Disputar e Contratar não mudam. Uma migração de dados
cria conta e parcelas para as licitações que já têm empenho e entrega.

O casamento compara, por entrega, cada vencimento a pagar com a previsão de
recebimento, e é recalculado quando uma data muda. O envio do alerta ao sino e
ao Telegram fica na spec `financeiro-seguranca`; aqui ele é calculado e
mostrado na tela.

---

## Pontos de contato

- `backend/apps/licitacoes/models.py` (`OportunidadeSalva`, `Entrega`)
- `backend/apps/licitacoes/sincronia_transparencia.py`
- `backend/apps/licitacoes/torre.py`
- `backend/apps/financeiro/` (contas a receber do empenho, notas, previsão,
  casamento, "a ligar")
- `backend/apps/armazenamento/` (usado sem mudança)
- `backend/apps/fornecedores/models.py` (condição de pagamento e prazo de
  entrega, lidos sem mudança)
- `backend/requirements.txt` (`holidays`, `defusedxml`)
- `frontend/src/app/pages/` (aba Financeiro da licitação, cartão da Torre)
- `docs/DOMINIO.md`, `docs/TORRE.md`, `docs/ARQUITETURA.md`

---

## Contratos a respeitar

- API: rotas em `/api/financeiro/` (contas a receber do empenho, entregas,
  notas, previsão, a ligar) e os campos novos da licitação em
  `/api/licitacoes/`.
- Modelo de dados: `docs/DOMINIO.md` — campos definidos lá na implementação.
- Torre: `docs/TORRE.md` (etapas Receber e seção 4, registro de preços).
- Portal da Transparência: formato real da API, como em
  `apps/licitacoes/test_sincronia_transparencia.py`.

---

## Mudanças de dados

Registradas aqui; definidas em `docs/DOMINIO.md` na implementação.
- Licitação: prazo de pagamento (dias; corridos ou úteis) e esfera do órgão
  (do PNCP, editável).
- Entrega: situação (prevista, entregue), quantidades por item, nota entregue
  ao órgão em, caminho das notas (normal, triangulação), comprovante.
- Conta a receber do empenho, apontando para o `DocumentoFinanceiro`.
- Nota fiscal: tipo (fornecedor, venda, remessa, frete), chave ou número +
  emitente, valor, emissão, vencimentos, arquivos.
- Previsão: data e origem (estimada, real, liquidação, manual).
- "A ligar": registros do Portal sem parcela única.
- Migração de dados das licitações com empenho.

---

## Estratégia de testes

| Camada | Tipo de teste | Prova |
|---|---|---|
| Previsão | unidade com feriados de exemplo | critérios 7, 8, 13, 14 |
| Notas (XML e digitada) | unidade com XMLs de exemplo sem dados reais de terceiros | critérios 4, 5, 6 |
| Empenho e entregas | unidade | critérios 1, 2, 3 |
| Portal | unidade no formato real da API | critérios 8, 9 |
| Casamento | unidade, caso SupraPet × IBAMA | critérios 10, 13 |
| Torre | unidade, ata aberta e vencida | critério 11 |
| Migração | teste de migração | critério 12 |
| Aba Financeiro | componente Angular | critérios 6, 10 |

Comandos (`AGENTS.md`): `cd backend && .venv/bin/python manage.py test
apps.financeiro apps.licitacoes` e `cd frontend && npx ng test --watch=false`.
