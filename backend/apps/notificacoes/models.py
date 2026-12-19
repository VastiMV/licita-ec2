"""O sino do Licita (09/11/2026): o que pede atenção, num lugar só.

Uma notificação vale para a equipe inteira; cada pessoa marca as suas como
lidas (`Leitura`). `chave` impede repetir o mesmo aviso (ex.: a mesma
convocação lida de novo na próxima ronda).
"""

from __future__ import annotations

from django.conf import settings
from django.db import models


# GEN-104 (19/11/2026): o que pede ação do Carlinhos. Fica em cima no sino,
# conta no número vermelho, faz o sino tremer, o título da aba piscar, vai
# para o Telegram e vira balão da Sentinela. O resto é "Para saber".
# "sentinela" (ela parada ou sem ler, GEN-73) entra aqui por decisão da dona
# (19/11/2026): sem ela, ninguém fica sabendo do pregoeiro.
PRECISA_DE_VOCE = frozenset({"mensagem", "convocacao", "desconto", "recurso", "situacao", "sentinela"})

# GEN-111 (19/12/2026, spec financeiro-seguranca): os avisos do financeiro
# que pedem ação vão para "Precisa de você" (e o Telegram). Órgão atrasado
# e "data a confirmar" ficam só no sino ("Para saber").
FINANCEIRO_URGENTE = frozenset(
    {"fin_vence", "fin_vencida", "fin_descasa", "fin_boleto", "fin_favorecido", "fin_banco"}
)
PRECISA_DE_VOCE = PRECISA_DE_VOCE | FINANCEIRO_URGENTE


def precisa_de_voce(tipo: str) -> bool:
    return tipo in PRECISA_DE_VOCE


class Notificacao(models.Model):
    class Tipo(models.TextChoices):
        CONVOCACAO = "convocacao", "Convocação"
        DESCONTO = "desconto", "Pedido de desconto"
        RECURSO = "recurso", "Recurso"
        DATA = "data", "Data alterada"
        SITUACAO = "situacao", "Compra suspensa, revogada ou anulada"
        FAVORITO = "favorito", "Fora dos favoritos"
        RESULTADO = "resultado", "Resultado saiu"
        RELATORIO = "relatorio", "Relatório completo"
        # A caixa de mensagens do fornecedor no Compras.gov.br (09/11/2026).
        MENSAGEM = "mensagem", "Mensagem do Compras.gov"
        # A própria Sentinela parada ou sem ler (GEN-73, 14/11/2026).
        SENTINELA = "sentinela", "Sentinela sem ler"
        # Empenho, liquidação ou pagamento do Portal da Transparência (GEN-97, 18/11/2026).
        FINANCEIRO = "financeiro", "Empenho, liquidação ou pagamento"
        # GEN-111: avisos do financeiro (contas a pagar e a receber).
        FIN_VENCE = "fin_vence", "Conta vence amanhã"
        FIN_VENCIDA = "fin_vencida", "Conta vencida e não paga"
        FIN_DESCASA = "fin_descasa", "Paga antes de receber"
        FIN_BOLETO = "fin_boleto", "Boleto divergente"
        FIN_FAVORECIDO = "fin_favorecido", "Favorecido diferente"
        FIN_BANCO = "fin_banco", "Dados bancários trocados"
        FIN_ORGAO = "fin_orgao", "Órgão atrasado"
        FIN_SEM_DATA = "fin_sem_data", "Conta sem data"
        FIN_RETENCAO = "fin_retencao", "Retenção indevida"

    class Nivel(models.TextChoices):
        ALERTA = "alerta", "Alerta"
        AVISO = "aviso", "Aviso"
        INFO = "info", "Informação"

    tipo = models.CharField("tipo", max_length=16, choices=Tipo.choices)
    nivel = models.CharField("nível", max_length=8, choices=Nivel.choices, default=Nivel.INFO)
    titulo = models.CharField("título", max_length=200)
    texto = models.TextField("texto", blank=True)
    oportunidade = models.ForeignKey(
        "licitacoes.OportunidadeSalva",
        verbose_name="licitação",
        related_name="notificacoes",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
    )
    chave = models.CharField("chave", max_length=200, unique=True)
    criada_em = models.DateTimeField("criada em", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "notificação"
        verbose_name_plural = "notificações"
        ordering = ["-criada_em", "-id"]

    def __str__(self) -> str:
        return self.titulo


class Leitura(models.Model):
    notificacao = models.ForeignKey(Notificacao, related_name="leituras", on_delete=models.CASCADE)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="+", on_delete=models.CASCADE)
    lida_em = models.DateTimeField("lida em", auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["notificacao", "usuario"], name="leitura_unica")]
