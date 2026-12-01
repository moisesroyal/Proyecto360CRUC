"""Sesión del usuario en el frontend.

La sesión se guarda en ``app.storage.tab`` para que cada pestaña del navegador
tenga su propia identidad. Usar ``app.storage.user`` compartía la sesión entre
todas las pestañas (una cookie por navegador), de modo que iniciar sesión como
estudiante en otra ventana sobrescribía la sesión del administrador.
"""
from __future__ import annotations

from nicegui import app, ui

from .api_client import ApiClient

ADMIN_ROLES = {"admin", "admin_facultad", "coordinador", "secretaria"}
SUPERADMIN_ROLES = {"admin"}


async def ensure_tab_storage() -> bool:
    """Espera la conexión del cliente y confirma que el almacenamiento por pestaña
    esté disponible. Debe llamarse al inicio de cada página."""
    client = ui.context.client
    await client.connected()
    return client.has_socket_connection


def set_session(token: str, user: dict) -> None:
    app.storage.tab["token"] = token
    app.storage.tab["user"] = user


def clear_session() -> None:
    app.storage.tab.pop("token", None)
    app.storage.tab.pop("user", None)


def get_token() -> str | None:
    return app.storage.tab.get("token")


def get_user() -> dict | None:
    return app.storage.tab.get("user")


def is_authenticated() -> bool:
    return bool(get_token() and get_user())


def is_admin(user: dict | None = None) -> bool:
    user = user or get_user() or {}
    return user.get("rol") in ADMIN_ROLES


def is_superadmin(user: dict | None = None) -> bool:
    user = user or get_user() or {}
    return user.get("rol") in SUPERADMIN_ROLES


def is_student(user: dict | None = None) -> bool:
    user = user or get_user() or {}
    return user.get("rol") == "estudiante"


def api() -> ApiClient:
    return ApiClient(get_token())


def redirect_to_login() -> None:
    ui.navigate.to("/login")


async def guard() -> dict | None:
    if not await ensure_tab_storage():
        return None
    user = get_user()
    if not get_token() or not user:
        redirect_to_login()
        return None
    return user
