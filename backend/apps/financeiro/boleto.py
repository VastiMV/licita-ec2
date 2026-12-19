"""Leitura da linha digitável do boleto (GEN-111, ADR-004).

Código próprio, sem biblioteca: a regra é pública (Febraban) e é crítica
para a segurança. Lê boleto bancário (47 dígitos) e de concessionária (48,
começa com 8). Também aceita o código de barras (44 dígitos).

- Bancário: banco (3 primeiros dígitos), dígitos dos 3 campos (módulo 10),
  dígito geral (módulo 11), fator de vencimento e valor.
- Fator de vencimento: dias desde 07/10/1997. Chegou a 9999 em 21/02/2025 e
  voltou a 1000 em 22/02/2025. O mesmo fator vale para duas datas; fica a
  mais perto de hoje.
- Concessionária: 4 blocos de 11 dígitos + 1 dígito cada (módulo 10 ou 11,
  pelo 3º dígito), dígito geral e o valor quando o boleto traz valor em reais.

O PDF não prova nada: o que prova é o favorecido que o banco mostra (ver
`seguranca.py`).
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass
from decimal import Decimal

BASE_1997 = dt.date(1997, 10, 7)
BASE_2025 = dt.date(2025, 2, 22)  # fator 1000 do novo ciclo

# Códigos de compensação públicos (Banco Central). O que não está aqui
# aparece como "Banco 999".
BANCOS = {
    "001": "Banco do Brasil",
    "004": "Banco do Nordeste",
    "021": "Banestes",
    "033": "Santander",
    "041": "Banrisul",
    "047": "Banese",
    "070": "BRB",
    "077": "Inter",
    "085": "Ailos",
    "104": "Caixa Econômica Federal",
    "136": "Unicred",
    "197": "Stone",
    "208": "BTG Pactual",
    "212": "Banco Original",
    "237": "Bradesco",
    "260": "Nubank",
    "290": "PagBank",
    "323": "Mercado Pago",
    "336": "C6 Bank",
    "341": "Itaú",
    "380": "PicPay",
    "389": "Banco Mercantil",
    "403": "Cora",
    "422": "Safra",
    "623": "Banco Pan",
    "655": "Banco Votorantim",
    "748": "Sicredi",
    "756": "Sicoob",
}

SEGMENTOS = {
    "1": "Prefeitura",
    "2": "Saneamento",
    "3": "Energia elétrica e gás",
    "4": "Telecomunicações",
    "5": "Órgão governamental",
    "6": "Carnê ou assemelhado",
    "7": "Multa de trânsito",
    "9": "Uso exclusivo do banco",
}


class BoletoInvalido(ValueError):
    """A linha não é um boleto válido. A mensagem diz por quê."""


@dataclass(frozen=True)
class Boleto:
    tipo: str  # "bancario" | "concessionaria"
    linha: str  # só os dígitos, como digitada
    codigo_barras: str  # 44 dígitos
    banco: str  # código (bancário) ou "" (concessionária)
    banco_nome: str  # nome do banco ou o segmento da concessionária
    valor: Decimal | None  # None = valor livre ou não informado
    vencimento: dt.date | None  # None = sem vencimento no código


def nome_do_banco(codigo: str) -> str:
    return BANCOS.get(codigo, f"Banco {codigo}")


def modulo10(numeros: str) -> int:
    """Pesos 2, 1, 2, 1… da direita; soma os algarismos de cada produto."""

    soma = 0
    for i, d in enumerate(reversed(numeros)):
        produto = int(d) * (2 if i % 2 == 0 else 1)
        soma += produto // 10 + produto % 10
    return (10 - soma % 10) % 10


def _soma11(numeros: str) -> int:
    return sum(int(d) * (2 + i % 8) for i, d in enumerate(reversed(numeros)))


def modulo11_bancario(numeros: str) -> int:
    """Dígito geral do boleto bancário: 0, 10 e 11 viram 1."""

    dv = 11 - _soma11(numeros) % 11
    return 1 if dv in (0, 10, 11) else dv


def modulo11_arrecadacao(numeros: str) -> int:
    """Concessionária: resto 0 ou 1 vira 0."""

    resto = _soma11(numeros) % 11
    return 0 if resto in (0, 1) else 11 - resto


def vencimento_do_fator(fator: int, referencia: dt.date) -> dt.date | None:
    """Fator 0 = sem vencimento. Com o reinício de 2025, fica a data mais
    perto da referência (hoje)."""

    if fator == 0:
        return None
    if fator < 1000:
        raise BoletoInvalido(f"Fator de vencimento {fator} não existe.")
    antiga = BASE_1997 + dt.timedelta(days=fator)
    nova = BASE_2025 + dt.timedelta(days=fator - 1000)
    return min((antiga, nova), key=lambda d: abs((d - referencia).days))


def _centavos(numeros: str) -> Decimal:
    return (Decimal(int(numeros)) / 100).quantize(Decimal("0.01"))


def so_digitos(texto: str) -> str:
    return re.sub(r"\D", "", texto or "")


def ler(texto: str, referencia: dt.date | None = None) -> Boleto:
    """Lê a linha digitável (47 ou 48 dígitos) ou o código de barras (44)."""

    referencia = referencia or dt.date.today()
    numeros = so_digitos(texto)
    if not numeros:
        raise BoletoInvalido("Cole ou digite a linha digitável do boleto.")
    if len(numeros) == 47:
        return _bancario(numeros, referencia)
    if len(numeros) == 48:
        return _concessionaria(numeros)
    if len(numeros) == 44:
        return _concessionaria_barras(numeros, numeros) if numeros[0] == "8" else _bancario_barras(
            numeros, numeros, referencia
        )
    raise BoletoInvalido(
        f"A linha tem {len(numeros)} números. Boleto de banco tem 47; de concessionária (água, luz), 48."
    )


def _bancario(linha: str, referencia: dt.date) -> Boleto:
    campos = ((linha[0:9], linha[9]), (linha[10:20], linha[20]), (linha[21:31], linha[31]))
    for n, (numeros, dv) in enumerate(campos, start=1):
        if modulo10(numeros) != int(dv):
            raise BoletoInvalido(f"O dígito do campo {n} não confere. Confira a digitação.")
    barras = linha[0:4] + linha[32] + linha[33:47] + linha[4:9] + linha[10:20] + linha[21:31]
    return _bancario_barras(barras, linha, referencia)


def _bancario_barras(barras: str, linha: str, referencia: dt.date) -> Boleto:
    if modulo11_bancario(barras[:4] + barras[5:]) != int(barras[4]):
        raise BoletoInvalido("O dígito verificador geral não confere. Confira a digitação.")
    if barras[3] != "9":
        raise BoletoInvalido("Boleto em outra moeda que não o real.")
    valor = _centavos(barras[9:19])
    return Boleto(
        tipo="bancario",
        linha=linha,
        codigo_barras=barras,
        banco=barras[:3],
        banco_nome=nome_do_banco(barras[:3]),
        valor=valor or None,
        vencimento=vencimento_do_fator(int(barras[5:9]), referencia),
    )


def _concessionaria(linha: str) -> Boleto:
    if linha[0] != "8":
        raise BoletoInvalido("Linha de 48 números precisa começar com 8 (boleto de concessionária).")
    calcula = _modulo_da_arrecadacao(linha[2])
    blocos = [linha[i:i + 12] for i in range(0, 48, 12)]
    for n, bloco in enumerate(blocos, start=1):
        if calcula(bloco[:11]) != int(bloco[11]):
            raise BoletoInvalido(f"O dígito do bloco {n} não confere. Confira a digitação.")
    return _concessionaria_barras("".join(b[:11] for b in blocos), linha)


def _modulo_da_arrecadacao(identificador: str):
    if identificador in "67":
        return modulo10
    if identificador in "89":
        return modulo11_arrecadacao
    raise BoletoInvalido("O 3º número da linha de concessionária precisa ser 6, 7, 8 ou 9.")


def _concessionaria_barras(barras: str, linha: str) -> Boleto:
    calcula = _modulo_da_arrecadacao(barras[2])
    if calcula(barras[:3] + barras[4:]) != int(barras[3]):
        raise BoletoInvalido("O dígito verificador geral não confere. Confira a digitação.")
    # 6 e 8: o valor está em reais; 7 e 9: é referência (não é dinheiro).
    valor = _centavos(barras[4:15]) if barras[2] in "68" else None
    return Boleto(
        tipo="concessionaria",
        linha=linha,
        codigo_barras=barras,
        banco="",
        banco_nome=SEGMENTOS.get(barras[1], "Concessionária"),
        valor=valor or None,
        vencimento=None,
    )
