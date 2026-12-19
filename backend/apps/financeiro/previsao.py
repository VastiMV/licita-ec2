"""Quando o órgão paga (GEN-110, ADR-005).

| Situação | Previsão |
|---|---|
| Entrega prevista | chegada prevista + 10 dias úteis (só federal) + prazo do edital |
| Entrega entregue | nota entregue ao órgão + 10 dias úteis (só federal) + prazo do edital |
| Liquidação no Portal (federal) | data da liquidação + prazo do edital |
| Editada à mão | a data digitada (fica no histórico) |

Dias úteis: sem sábado, domingo, feriados nacionais e os da UF do órgão
(biblioteca `holidays`). Feriado municipal não entra: a biblioteca não tem.
Sem prazo do edital, a previsão fica "data a confirmar" (`None`).
"""

from __future__ import annotations

import datetime as dt
from functools import lru_cache

import holidays

DIAS_UTEIS_FEDERAL = 10


@lru_cache(maxsize=64)
def _feriados(uf: str, ano: int):
    try:
        return holidays.country_holidays("BR", subdiv=uf or None, years=ano)
    except NotImplementedError:  # UF desconhecida: só os nacionais
        return holidays.country_holidays("BR", years=ano)


def dia_util(data: dt.date, uf: str = "") -> bool:
    return data.weekday() < 5 and data not in _feriados((uf or "").upper(), data.year)


def somar_dias_uteis(inicio: dt.date, dias: int, uf: str = "") -> dt.date:
    data = inicio
    while dias > 0:
        data += dt.timedelta(days=1)
        if dia_util(data, uf):
            dias -= 1
    return data


def somar_prazo(inicio: dt.date, dias: int, uteis: bool, uf: str = "") -> dt.date:
    return somar_dias_uteis(inicio, dias, uf) if uteis else inicio + dt.timedelta(days=dias)


def prever(salva, base: dt.date | None, *, liquidada: bool = False) -> dt.date | None:
    """A previsão a partir de `base` (chegada, nota entregue ou liquidação).
    `liquidada`: a base já é a liquidação, então não somam os 10 dias úteis."""

    if base is None or salva.prazo_pagamento_dias is None:
        return None
    data = base
    if salva.esfera == "federal" and not liquidada:
        data = somar_dias_uteis(data, DIAS_UTEIS_FEDERAL, salva.uf)
    return somar_prazo(data, salva.prazo_pagamento_dias, salva.prazo_pagamento_uteis, salva.uf)
