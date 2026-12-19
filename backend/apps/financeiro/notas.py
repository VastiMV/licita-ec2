"""Leitura do XML da NF-e e do CT-e (ADR-003), com `defusedxml` (XML de
fora nunca é lido com o parser padrão: bomba de entidades, XXE).

Lê só o que o financeiro usa. O XML é o arquivo que o fornecedor manda ou
que se baixa no portal da SEFAZ: `nfeProc`/`NFe` ou `cteProc`/`CTe`.
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException


class NotaInvalida(Exception):
    """O arquivo não é uma NF-e nem um CT-e que o Licita saiba ler."""


@dataclass
class NotaLida:
    modelo: str  # "nfe" | "cte"
    chave: str
    numero: str
    serie: str
    emitente_cnpj: str
    emitente_nome: str
    destinatario_cnpj: str
    valor: Decimal
    emissao: dt.date
    # Duplicatas da NF-e: [(vencimento, valor)]. Vazio = a nota não diz.
    vencimentos: list[tuple[dt.date, Decimal]] = field(default_factory=list)


def _sem_namespace(raiz):
    for el in raiz.iter():
        if isinstance(el.tag, str) and "}" in el.tag:
            el.tag = el.tag.split("}", 1)[1]
    return raiz


def _texto(no, caminho: str) -> str:
    achado = no.find(caminho) if no is not None else None
    return (achado.text or "").strip() if achado is not None and achado.text else ""


def _digitos(texto: str) -> str:
    return re.sub(r"\D", "", texto or "")


def _data(texto: str) -> dt.date:
    try:
        return dt.date.fromisoformat(texto[:10])
    except ValueError as erro:
        raise NotaInvalida(f"Data inválida no XML: {texto!r}.") from erro


def _valor(texto: str) -> Decimal:
    try:
        valor = Decimal(texto)
    except (InvalidOperation, TypeError) as erro:
        raise NotaInvalida(f"Valor inválido no XML: {texto!r}.") from erro
    if valor <= 0:
        raise NotaInvalida("O valor da nota precisa ser maior que zero.")
    return valor.quantize(Decimal("0.01"))


def _chave(inf) -> str:
    chave = _digitos(inf.get("Id") or "")
    if len(chave) != 44:
        raise NotaInvalida("A chave de acesso do XML não tem 44 dígitos.")
    return chave


def ler_xml(conteudo: bytes) -> NotaLida:
    try:
        raiz = _sem_namespace(ElementTree.fromstring(conteudo))
    except (ElementTree.ParseError, DefusedXmlException, ValueError) as erro:
        raise NotaInvalida("O arquivo não é um XML válido.") from erro

    inf_nfe = raiz if raiz.tag == "infNFe" else raiz.find(".//infNFe")
    if inf_nfe is not None:
        return _ler_nfe(inf_nfe)
    inf_cte = raiz if raiz.tag == "infCte" else raiz.find(".//infCte")
    if inf_cte is not None:
        return _ler_cte(inf_cte)
    raise NotaInvalida("O XML não é de uma NF-e nem de um CT-e.")


def _ler_nfe(inf) -> NotaLida:
    ide, emit, dest = inf.find("ide"), inf.find("emit"), inf.find("dest")
    vencimentos = [
        (_data(_texto(dup, "dVenc")), _valor(_texto(dup, "vDup")))
        for dup in inf.findall("cobr/dup")
        if _texto(dup, "dVenc") and _texto(dup, "vDup")
    ]
    return NotaLida(
        modelo="nfe",
        chave=_chave(inf),
        numero=_texto(ide, "nNF"),
        serie=_texto(ide, "serie"),
        emitente_cnpj=_digitos(_texto(emit, "CNPJ") or _texto(emit, "CPF")),
        emitente_nome=_texto(emit, "xNome"),
        destinatario_cnpj=_digitos(_texto(dest, "CNPJ") or _texto(dest, "CPF")),
        valor=_valor(_texto(inf, "total/ICMSTot/vNF")),
        emissao=_data(_texto(ide, "dhEmi") or _texto(ide, "dEmi")),
        vencimentos=vencimentos,
    )


def _ler_cte(inf) -> NotaLida:
    ide, emit = inf.find("ide"), inf.find("emit")
    tomador = inf.find("rem")
    if tomador is None:
        tomador = inf.find("dest")
    return NotaLida(
        modelo="cte",
        chave=_chave(inf),
        numero=_texto(ide, "nCT"),
        serie=_texto(ide, "serie"),
        emitente_cnpj=_digitos(_texto(emit, "CNPJ")),
        emitente_nome=_texto(emit, "xNome"),
        destinatario_cnpj=_digitos(_texto(tomador, "CNPJ")) if tomador is not None else "",
        valor=_valor(_texto(inf, "vPrest/vTPrest")),
        emissao=_data(_texto(ide, "dhEmi")),
    )
