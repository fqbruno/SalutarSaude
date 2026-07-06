"""
Camada de alertas — PROTOTIPO (nao funcional por design).

No enunciado, a ingestao precisa de mecanismos de alerta (email/Slack) para garantir
que os dados chegaram no momento certo, na frequencia certa, sem quebra de formato e
sem nulos indevidos. Aqui entregamos a INTERFACE e o roteamento; os envios reais ficam
como stub logado — basta plugar credenciais/SDK em producao.

Uso:
    notifier = Notifier(canais=["email", "slack"])
    notifier.alerta(nivel="ERRO", titulo="Gate reprovado", detalhe=...)
"""
from __future__ import annotations
import logging
import datetime
from dataclasses import dataclass, field

log = logging.getLogger("salutar.alerts")


@dataclass
class Alerta:
    nivel: str          # INFO | AVISO | ERRO
    titulo: str
    detalhe: str
    origem: str = "pipeline.ingestao"
    ts: str = field(default_factory=lambda: datetime.datetime.now().isoformat(timespec="seconds"))


class Notifier:
    """Roteia alertas para canais. Em producao, troque os _send_* por SDKs reais."""

    def __init__(self, canais=None, email_to="dados@salutar.com.br", slack_channel="#data-alertas"):
        self.canais = canais or ["log"]
        self.email_to = email_to
        self.slack_channel = slack_channel

    def alerta(self, nivel: str, titulo: str, detalhe: str = "") -> Alerta:
        a = Alerta(nivel=nivel, titulo=titulo, detalhe=detalhe)
        for canal in self.canais:
            getattr(self, f"_send_{canal}", self._send_log)(a)
        return a

    # --- stubs de canal -------------------------------------------------------
    def _send_log(self, a: Alerta):
        lvl = {"ERRO": logging.ERROR, "AVISO": logging.WARNING}.get(a.nivel, logging.INFO)
        log.log(lvl, "[%s] %s — %s", a.nivel, a.titulo, a.detalhe)

    def _send_email(self, a: Alerta):
        # PROTOTIPO: em producao usar smtplib / SES / SendGrid.
        log.info("[EMAIL->%s] %s: %s | %s", self.email_to, a.nivel, a.titulo, a.detalhe)

    def _send_slack(self, a: Alerta):
        # PROTOTIPO: em producao usar Slack SDK / Incoming Webhook.
        emoji = {"ERRO": ":red_circle:", "AVISO": ":warning:"}.get(a.nivel, ":white_check_mark:")
        log.info("[SLACK->%s] %s *%s* — %s", self.slack_channel, emoji, a.titulo, a.detalhe)
