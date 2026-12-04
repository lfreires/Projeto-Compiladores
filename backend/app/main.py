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
from app.modules.devices.router import router as devices_router
from app.modules.events.router import router as events_router
from app.modules.incidents.router import router as incidents_router
from app.modules.ingest.mqtt_listener import MqttListener

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

listener = MqttListener(get_settings())


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    task = asyncio.create_task(listener.run(), name="mqtt-listener")
    yield
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task


app = FastAPI(title="Sistema Perimétrico — API", version="0.1.0", lifespan=lifespan)
app.include_router(devices_router)
app.include_router(events_router)
app.include_router(incidents_router)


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
