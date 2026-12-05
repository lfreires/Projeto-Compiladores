"""Composição da aplicação: routers, consumidor MQTT e stream de atualizações."""

import asyncio
import contextlib
import json
import logging
from collections.abc import AsyncIterator

from fastapi import Depends, FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sse_starlette.sse import EventSourceResponse, ServerSentEvent

from app.core.bus import bus
from app.core.config import get_settings
from app.core.db import SessionFactory, utcnow
from app.modules.auth import service as auth_service
from app.modules.auth.deps import (
    COOKIE_NAME,
    SessionCookieRenewal,
    current_user,
    current_user_brief,
)
from app.modules.auth.router import router as auth_router
from app.modules.commands.router import router as commands_router
from app.modules.commands.service import expire_overdue
from app.modules.devices.router import router as devices_router
from app.modules.events.router import router as events_router
from app.modules.incidents.router import router as incidents_router
from app.modules.ingest.mqtt_listener import MqttListener
from app.modules.stats.router import router as stats_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

listener = MqttListener(get_settings())


COMMAND_SWEEP_PERIOD_S = 1.0
# O stream confere a sessão de tempos em tempos: Sair ou expirar fecha o canal aberto.
STREAM_SESSION_CHECK_S = 60.0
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


app = FastAPI(title="Sistema Perimétrico — API", version="0.4.0", lifespan=lifespan)
app.add_middleware(SessionCookieRenewal)
app.include_router(auth_router)
# Tudo abaixo exige sessão (FT-003); papéis são conferidos dentro de cada rota.
_logged_in = [Depends(current_user)]
app.include_router(devices_router, dependencies=_logged_in)
app.include_router(events_router, dependencies=_logged_in)
app.include_router(incidents_router, dependencies=_logged_in)
app.include_router(commands_router, dependencies=_logged_in)
app.include_router(stats_router, dependencies=_logged_in)


# Campos de cada erro de validação devolvidos ao cliente. Ficam de fora `input` e `ctx`, que
# repetem o que foi enviado: no login e no desarme isso incluiria a senha (CA-8).
VALIDATION_ERROR_FIELDS = ("type", "loc", "msg")


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    errors = [{k: e[k] for k in VALIDATION_ERROR_FIELDS if k in e} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": jsonable_encoder(errors)})


@app.get("/api/health", tags=["health"])  # público: sonda de infraestrutura
async def health() -> dict[str, object]:
    return {"status": "ok", "mqtt_connected": listener.connected,
            "rejected_messages": listener.rejected_messages}


async def _session_still_valid(token: str) -> bool:
    async with SessionFactory() as session:
        return await auth_service.session_is_valid(session, token, utcnow())


# A conexão do banco usada para autenticar o stream volta ao pool antes de o canal abrir;
# um canal aberto não pode segurar uma conexão (o pool é pequeno e os streams duram horas).
@app.get("/api/stream", tags=["realtime"], dependencies=[Depends(current_user_brief)],
         responses={401: {"description": "Sem sessão"}})
async def stream(request: Request) -> EventSourceResponse:
    """Server-Sent Events: avisa o painel que algo mudou para ele buscar os dados."""
    token = request.cookies.get(COOKIE_NAME, "")

    async def generator() -> AsyncIterator[dict[str, str] | ServerSentEvent]:
        loop = asyncio.get_running_loop()
        checked_at = loop.time()
        async with bus.subscribe() as queue:
            # Proxies (como o do Vite, em Node) só repassam os cabeçalhos junto com o primeiro
            # dado. Sem isto, o navegador ficaria até o primeiro ping (15 s) sem abrir o canal.
            yield ServerSentEvent(comment="conectado")
            while not await request.is_disconnected():
                if loop.time() - checked_at >= STREAM_SESSION_CHECK_S:
                    checked_at = loop.time()
                    if not await _session_still_valid(token):
                        return  # o EventSource reconecta e recebe 401
                try:
                    message = await asyncio.wait_for(queue.get(), timeout=15)
                except TimeoutError:
                    continue
                yield {"event": message["kind"], "data": json.dumps(message)}

    return EventSourceResponse(generator(), ping=15)
