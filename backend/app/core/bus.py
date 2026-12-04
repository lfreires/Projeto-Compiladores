"""Barramento em memória que avisa os painéis conectados (SSE) sobre mudanças.

Mensagens são apenas "algo mudou em X"; o painel busca os dados pela API. Assim o
barramento não precisa garantir entrega nem ordem: perder um aviso só atrasa a atualização
até o próximo.
"""

import asyncio
import contextlib
from collections.abc import AsyncIterator
from typing import Any

_QUEUE_SIZE = 100


class ChangeBus:
    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue[dict[str, Any]]] = set()

    def publish(self, kind: str, **data: Any) -> None:
        message = {"kind": kind, **data}
        for queue in self._subscribers:
            with contextlib.suppress(asyncio.QueueFull):  # cliente lento: descarta
                queue.put_nowait(message)

    @contextlib.asynccontextmanager
    async def subscribe(self) -> AsyncIterator[asyncio.Queue[dict[str, Any]]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=_QUEUE_SIZE)
        self._subscribers.add(queue)
        try:
            yield queue
        finally:
            self._subscribers.discard(queue)


bus = ChangeBus()
