"""Limite de tentativas de senha (login e desarme).

Conta falhas por chave (usuário e IP) numa janela deslizante. Fica na memória do processo: basta
para um único backend; com mais de uma instância (FT-008) teria de ir para o banco.
"""

import math
import time
from collections import deque
from collections.abc import Callable

MAX_FAILURES = 5
WINDOW_S = 15 * 60


class AttemptLimiter:
    def __init__(self, max_failures: int = MAX_FAILURES, window_s: float = WINDOW_S,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.max_failures = max_failures
        self.window_s = window_s
        self._clock = clock
        self._failures: dict[str, deque[float]] = {}

    def _recent(self, key: str, now: float) -> deque[float]:
        failures = self._failures.get(key)
        if failures is None:
            return deque()
        while failures and now - failures[0] >= self.window_s:
            failures.popleft()
        if not failures:
            del self._failures[key]
        return failures

    def retry_after(self, *keys: str) -> int:
        """Segundos até poder tentar de novo; 0 se liberado."""
        now = self._clock()
        wait = 0.0
        for key in keys:
            failures = self._recent(key, now)
            if len(failures) >= self.max_failures:
                # Libera quando a falha mais antiga que ainda conta sair da janela.
                oldest = failures[len(failures) - self.max_failures]
                wait = max(wait, oldest + self.window_s - now)
        return math.ceil(wait)

    def record_failure(self, *keys: str) -> None:
        now = self._clock()
        for key in keys:
            self._recent(key, now)
            self._failures.setdefault(key, deque()).append(now)

    def reset(self, key: str) -> None:
        self._failures.pop(key, None)

    def clear(self) -> None:
        self._failures.clear()


def user_key(username: str) -> str:
    return f"user:{username}"


def ip_key(ip: str | None) -> str:
    return f"ip:{ip or '?'}"
