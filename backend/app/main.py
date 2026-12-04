"""Composição da aplicação: routers, consumidor MQTT e stream de atualizações."""

import asyncio
import contextlib
import json
import logging
from collections.abc import AsyncIterator

from fastapi import FastAPI, Request
from sse_starlette.sse import EventSourceResponse, ServerSentEvent

from app.core.bus import bus
from app.core.config import get_settings
from app.core.db import SessionFactory, utcnow
from app.modules.commands.router import router as commands_router
from app.modules.commands.service import expire_overdue
from app.modules.devices.router import router as devices_router
from app.modules.events.router import router as events_router
from app.modules.incidents.router import router as incidents_router
from app.modules.ingest.mqtt_listener import MqttListener

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

listener = MqttListener(get_settings())


COMMAND_SWEEP_PERIOD_S = 1.0
log = logging.getLogger(__name__)


async def sweep_overdue_commands() -> None:
    """Encerra comandos sem resultado após a validade e avisa o painel."""
    while True:
        await asyncio.sleep(COMMAND_SWEEP_PERIOD_S)
        try:
            async with SessionFactory() as session:
                for device_id, cmd_id in await expire_overdue(session, utcnow()):
                    log.info("comando %s sem resposta do gateway", cmd_id)
                    bus.publish("command", device_id=device_id, cmd_id=str(cmd_id))
        except Exception:
            log.exception("falha na varredura de comandos vencidos")


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    tasks = [asyncio.create_task(listener.run(), name="mqtt-listener"),
             asyncio.create_task(sweep_overdue_commands(), name="command-sweeper")]
    yield
    for task in tasks:
        task.cancel()
    for task in tasks:
        with contextlib.suppress(asyncio.CancelledError):
            await task


app = FastAPI(title="Sistema Perimétrico — API", version="0.2.0", lifespan=lifespan)
app.include_router(devices_router)
app.include_router(events_router)
app.include_router(incidents_router)
app.include_router(commands_router)


@app.get("/api/health", tags=["health"])
async def health() -> dict[str, object]:
    return {"status": "ok", "mqtt_connected": listener.connected,
            "rejected_messages": listener.rejected_messages}


@app.get("/api/stream", tags=["realtime"])
async def stream(request: Request) -> EventSourceResponse:
    """Server-Sent Events: avisa o painel que algo mudou para ele buscar os dados."""

    async def generator() -> AsyncIterator[dict[str, str] | ServerSentEvent]:
        async with bus.subscribe() as queue:
            # Proxies (como o do Vite, em Node) só repassam os cabeçalhos junto com o primeiro
            # dado. Sem isto, o navegador ficaria até o primeiro ping (15 s) sem abrir o canal.
            yield ServerSentEvent(comment="conectado")
            while not await request.is_disconnected():
                try:
                    message = await asyncio.wait_for(queue.get(), timeout=15)
                except TimeoutError:
                    continue
                yield {"event": message["kind"], "data": json.dumps(message)}

    return EventSourceResponse(generator(), ping=15)
