"""Consumidor MQTT: assina os tópicos dos dispositivos, valida e despacha para os handlers."""

import asyncio
import logging
import ssl
import uuid

import aiomqtt
from pydantic import ValidationError

from app.contracts.mqtt_v1 import INBOUND_MODELS
from app.core.config import Settings
from app.core.db import SessionFactory
from app.modules.ingest import handlers

log = logging.getLogger(__name__)

_HANDLERS = {
    "event": handlers.handle_event,
    "state": handlers.handle_state,
    "status": handlers.handle_status,
    "diag": handlers.handle_diag,
    "cmd_result": handlers.handle_cmd_result,
}
_MAX_BACKOFF_S = 30


class MqttListener:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self.connected = False
        self.rejected_messages = 0
        self._client: aiomqtt.Client | None = None

    def _tls_context(self) -> ssl.SSLContext:
        context = ssl.create_default_context(cafile=self._settings.mqtt_ca_file or None)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        return context

    async def run(self) -> None:
        """Mantém a conexão para sempre, reconectando com espera progressiva."""
        s = self._settings
        backoff = 1
        while True:
            try:
                async with aiomqtt.Client(
                    hostname=s.mqtt_host, port=s.mqtt_port,
                    username=s.mqtt_username, password=s.mqtt_password,
                    tls_context=self._tls_context(),
                    identifier=f"backend-{uuid.uuid4().hex[:8]}",
                    keepalive=30,
                ) as client:
                    for suffix in _HANDLERS:
                        qos = 0 if suffix == "diag" else 1
                        await client.subscribe(f"{s.mqtt_topic_root}/+/{suffix}", qos=qos)
                    self._client = client
                    self.connected, backoff = True, 1
                    log.info("MQTT conectado em %s:%s", s.mqtt_host, s.mqtt_port)
                    async for message in client.messages:
                        await self._dispatch(str(message.topic), message.payload)
            except aiomqtt.MqttError as exc:
                self.connected, self._client = False, None
                log.warning("MQTT indisponível (%s); nova tentativa em %ss", exc, backoff)
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, _MAX_BACKOFF_S)

    async def publish(self, topic: str, payload: str) -> None:
        """Publica um comando com QoS 1 e sem retenção (contrato, seção 2: cmd nunca é retido)."""
        client = self._client
        if client is None or not self.connected:
            raise aiomqtt.MqttError("broker indisponível")
        await client.publish(topic, payload, qos=1, retain=False)

    async def _dispatch(self, topic: str, payload: bytes | bytearray | object) -> None:
        parts = topic.split("/")
        topic_device, suffix = parts[-2], parts[-1]
        model = INBOUND_MODELS.get(suffix)
        if model is None or not isinstance(payload, bytes | bytearray):
            return
        try:
            msg = model.model_validate_json(payload)
        except ValidationError as exc:
            self.rejected_messages += 1
            log.warning("mensagem inválida em %s: %s", topic, exc.errors()[:3])
            return
        if msg.device_id != topic_device:
            # A ACL já impede, mas o backend não confia só no broker.
            self.rejected_messages += 1
            log.warning("device_id %s não corresponde ao tópico %s", msg.device_id, topic)
            return
        try:
            async with SessionFactory() as session:
                await _HANDLERS[suffix](session, msg)
        except Exception:
            # Um erro de processamento não pode derrubar o consumidor.
            log.exception("falha ao processar %s", topic)
