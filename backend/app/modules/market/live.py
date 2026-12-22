"""Pushes new quotes to the browsers over WebSocket.

The worker writes quotes and notifies PostgreSQL. This process listens, reads
the quotes once, and sends the same message to every connected browser.
"""

import asyncio
import contextlib
import logging

import psycopg
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.core.config import get_settings
from app.core.database import get_engine
from app.core.permissions import Permission
from app.core.security import read_access_token
from app.modules.market import replay, service
from app.modules.users.models import User

logger = logging.getLogger(__name__)
router = APIRouter()

NOT_SIGNED_IN = 4401


class QuoteHub:
    def __init__(self) -> None:
        self._clients: set[WebSocket] = set()

    def add(self, client: WebSocket) -> None:
        self._clients.add(client)

    def remove(self, client: WebSocket) -> None:
        self._clients.discard(client)

    async def broadcast(self, message: str) -> None:
        async def send(client: WebSocket) -> None:
            try:
                await asyncio.wait_for(client.send_text(message), timeout=5)
            except Exception:  # a closed or blocked browser must not delay the others
                self.remove(client)

        await asyncio.gather(*(send(client) for client in list(self._clients)))

    async def listen(self) -> None:
        """Runs as long as the API. Reconnects when the database restarts."""
        while True:
            try:
                await self._listen_once()
            except (psycopg.Error, OSError) as error:
                logger.warning("Live quotes interrupted: %s", error)
                await asyncio.sleep(3)

    async def _listen_once(self) -> None:
        settings = get_settings()
        connection = await psycopg.AsyncConnection.connect(
            host=settings.db_host,
            port=settings.db_port,
            user=settings.db_user,
            password=settings.db_password.get_secret_value(),
            dbname=settings.db_name,
            autocommit=True,
        )
        async with connection:
            await connection.execute(f"LISTEN {replay.CHANNEL}")
            async for _ in connection.notifies():
                if self._clients:
                    await self.broadcast(await run_in_threadpool(read_message))


hub = QuoteHub()


def read_message() -> str:
    with Session(get_engine()) as session:
        return service.read_market(session).model_dump_json()


def _is_allowed(token: str) -> bool:
    user_id = read_access_token(token)
    if user_id is None:
        return False
    with Session(get_engine()) as session:
        user = session.get(User, user_id)
        return (
            user is not None
            and user.status == "active"
            and Permission.MARKET_READ in user.permission_codes
        )


@router.websocket("/market/live")
async def live_quotes(socket: WebSocket) -> None:
    """The first message must be the access token.

    The connection ends when a token would expire. The browser then connects
    again with a new one, so a locked account does not stay connected.
    """
    await socket.accept()
    with contextlib.suppress(WebSocketDisconnect, TimeoutError):
        token = await asyncio.wait_for(socket.receive_text(), timeout=10)
        if not await run_in_threadpool(_is_allowed, token):
            await socket.close(NOT_SIGNED_IN)
            return
        await socket.send_text(await run_in_threadpool(read_message))
        hub.add(socket)
        try:
            async with asyncio.timeout(get_settings().access_token_minutes * 60):
                while True:
                    await socket.receive_text()
        except TimeoutError:
            await socket.close(NOT_SIGNED_IN)
        finally:
            hub.remove(socket)
