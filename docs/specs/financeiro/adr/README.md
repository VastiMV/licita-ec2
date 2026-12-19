# Decisões técnicas do financeiro (ADRs)

Decisões do [PRD do financeiro](../prd.md), tomadas com a operação (GEN-108).

| ADR | Decisão | Status |
|---|---|---|
| [ADR-001](adr-001-modulo-financeiro.md) | O financeiro é um módulo novo do Licita | Aceita |
| [ADR-002](adr-002-conta-a-receber-por-empenho.md) | O empenho é a conta a receber; cada entrega é uma parcela | Aceita |
| [ADR-003](adr-003-entrada-de-notas-fiscais.md) | Notas fiscais entram pelo XML, com digitação como reserva | Aceita |
| [ADR-004](adr-004-leitura-do-boleto.md) | A linha digitável do boleto é lida com código próprio | Aceita |
| [ADR-005](adr-005-dias-uteis-e-feriados.md) | Dias úteis contados com a biblioteca `holidays` | Aceita |
| [ADR-006](adr-006-conciliacao-ofx.md) | Conciliação bancária por arquivo OFX, com biblioteca pronta | Aceita |
| [ADR-007](adr-007-torre-le-o-financeiro.md) | A Torre de Controle lê o estágio Receber do financeiro | Aceita |
| [ADR-008](adr-008-contas-que-se-repetem.md) | Contas que se repetem funcionam como evento repetido de calendário | Aceita |
| [ADR-009](adr-009-api-do-banco.md) | Ligar o Licita à API do banco | Adiada |
