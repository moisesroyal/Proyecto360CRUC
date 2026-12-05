"""Cliente HTTP del frontend hacia la API FastAPI."""
from __future__ import annotations

import asyncio
from typing import Any

import httpx

from .config import settings


class ApiError(Exception):
    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class ApiClient:
    def __init__(self, token: str | None = None, base_url: str | None = None):
        self.token = token
        self.base_url = (base_url or settings.backend_url).rstrip("/")

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    async def request(
        self,
        method: str,
        path: str,
        *,
        json: dict | None = None,
        params: dict | None = None,
        timeout: float = 20.0,
    ) -> Any:
        url = f"{self.base_url}/api{path}"
        intentos = 2 if method.upper() == "GET" else 1
        for intento in range(intentos):
            try:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    response = await client.request(
                        method,
                        url,
                        json=json,
                        params=params,
                        headers=self._headers(),
                    )
            except httpx.RequestError as exc:
                if intento + 1 < intentos:
                    await asyncio.sleep(0.25 * (intento + 1))
                    continue
                raise ApiError(503, f"No se pudo conectar con el backend: {exc}") from exc

            try:
                self._raise_for_error(response)
            except ApiError as exc:
                if exc.status_code in {502, 503, 504} and intento + 1 < intentos:
                    await asyncio.sleep(0.25 * (intento + 1))
                    continue
                raise
            if response.status_code == 204 or not response.content:
                return None
            return response.json()
        return None

    @staticmethod
    def _raise_for_error(response: httpx.Response) -> None:
        if response.status_code < 400:
            return
        detail = "Error inesperado del servidor."
        try:
            payload = response.json()
            detail = payload.get("detail", detail)
            if isinstance(detail, list):
                detail = "; ".join(str(item) for item in detail)
        except ValueError:
            detail = response.text or detail
        raise ApiError(response.status_code, str(detail))

    async def request_bytes(
        self, path: str, params: dict | None = None, timeout: float = 30.0
    ) -> tuple[bytes, str]:
        url = f"{self.base_url}/api{path}"
        for intento in range(2):
            try:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    response = await client.get(url, params=params, headers=self._headers())
            except httpx.RequestError as exc:
                if intento == 0:
                    await asyncio.sleep(0.25)
                    continue
                raise ApiError(503, f"No se pudo conectar con el backend: {exc}") from exc
            try:
                self._raise_for_error(response)
            except ApiError as exc:
                if exc.status_code in {502, 503, 504} and intento == 0:
                    await asyncio.sleep(0.25)
                    continue
                raise
            media_type = response.headers.get("content-type", "application/octet-stream")
            return response.content, media_type
        return b"", "application/octet-stream"

    async def get(self, path: str, params: dict | None = None, timeout: float = 20.0) -> Any:
        return await self.request("GET", path, params=params, timeout=timeout)

    async def post(
        self, path: str, json: dict | None = None, timeout: float = 20.0
    ) -> Any:
        return await self.request("POST", path, json=json, timeout=timeout)

    async def patch(
        self, path: str, json: dict | None = None, timeout: float = 20.0
    ) -> Any:
        return await self.request("PATCH", path, json=json, timeout=timeout)

    async def delete(self, path: str, timeout: float = 20.0) -> Any:
        return await self.request("DELETE", path, timeout=timeout)


async def login(identifier: str, password: str) -> dict:
    return await ApiClient().post(
        "/auth/login", {"identifier": identifier, "password": password}
    )


async def register(payload: dict) -> dict:
    return await ApiClient().post("/auth/register", payload)


async def forgot_password(identifier: str) -> dict:
    return await ApiClient().post("/auth/forgot-password", {"identifier": identifier})


async def reset_password(token: str, password: str) -> dict:
    return await ApiClient().post(
        "/auth/reset-password", {"token": token, "password": password}
    )
