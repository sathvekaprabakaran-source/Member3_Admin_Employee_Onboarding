import asyncio
import logging
import smtplib
from email.message import EmailMessage
from typing import Dict, List, Optional

from fastapi import WebSocket
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Notification

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages active WebSocket connections for real-time in-app notifications."""

    def __init__(self) -> None:
        self._connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections.append(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        if websocket in self._connections:
            self._connections.remove(websocket)

    async def broadcast(self, payload: Dict) -> None:
        dead: List[WebSocket] = []
        for ws in list(self._connections):
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


ws_manager = ConnectionManager()


def _send_smtp_email(to_email: str, subject: str, body: str) -> None:
    if not settings.SMTP_ENABLED or not settings.SMTP_HOST:
        return
    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = settings.SMTP_FROM_EMAIL
        msg["To"] = to_email
        msg.set_content(body)
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
            if settings.SMTP_USE_TLS:
                server.starttls()
            if settings.SMTP_USER and settings.SMTP_PASSWORD:
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)
    except Exception as exc:
        logger.warning("SMTP notification failed: %s", exc)


def create_notification(
    db: Session,
    *,
    title: str,
    message: str,
    category: str = "general",
    user_id: Optional[int] = None,
    target_role: Optional[str] = None,
    entity_type: Optional[str] = None,
    entity_id: Optional[int] = None,
    email_to: Optional[str] = None,
) -> Notification:
    notif = Notification(
        user_id=user_id,
        target_role=target_role,
        title=title,
        message=message,
        category=category,
        entity_type=entity_type,
        entity_id=entity_id,
        is_read=False,
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)

    # Best-effort real-time broadcast
    payload = {
        "id": notif.id,
        "title": notif.title,
        "message": notif.message,
        "category": notif.category,
        "entity_type": notif.entity_type,
        "entity_id": notif.entity_id,
        "target_role": notif.target_role,
        "user_id": notif.user_id,
        "is_read": notif.is_read,
        "created_at": notif.created_at.isoformat() if notif.created_at else None,
    }
    try:
        loop = asyncio.get_running_loop()
        loop.create_task(ws_manager.broadcast(payload))
    except RuntimeError:
        pass

    if email_to and settings.SMTP_ENABLED:
        _send_smtp_email(email_to, title, message)

    return notif
