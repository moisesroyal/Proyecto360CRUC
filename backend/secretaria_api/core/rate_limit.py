"""Limitador ligero por IP para proteger el API ante picos de peticiones."""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from .config import settings

_EXENTAS = ("/health", "/docs", "/redoc", "/openapi.json", "/static")


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, por_minuto: int | None = None) -> None:
        super().__init__(app)
        self.por_minuto = por_minuto or settings.rate_limit_per_minute
        self.ventanas: dict[str, deque[float]] = defaultdict(deque)
        self.bloqueo = threading.Lock()

    async def dispatch(self, request: Request, call_next):
        if not settings.rate_limit_enabled or request.url.path.startswith(_EXENTAS):
            return await call_next(request)
        ip = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        ip = ip or (request.client.host if request.client else "desconocida")
        ahora = time.monotonic()
        with self.bloqueo:
            ventana = self.ventanas[ip]
            while ventana and ahora - ventana[0] >= 60:
                ventana.popleft()
            if len(ventana) >= self.por_minuto:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Demasiadas peticiones. Intente nuevamente en un minuto."},
                    headers={"Retry-After": "60"},
                )
            ventana.append(ahora)
        return await call_next(request)
