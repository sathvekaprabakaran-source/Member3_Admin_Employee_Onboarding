from typing import List

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database import get_db
from app.models import Notification, User
from app.schemas.schemas import NotificationOut
from app.services.notification_service import ws_manager

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("", response_model=List[NotificationOut])
def list_notifications(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    role_name = current_user.role.name if current_user.role else ""
    q = db.query(Notification).filter(
        or_(
            Notification.user_id == current_user.id,
            Notification.target_role == role_name,
            (Notification.user_id.is_(None) & Notification.target_role.is_(None)),
        )
    )
    if role_name == "super_admin":
        q = db.query(Notification)
    return q.order_by(Notification.created_at.desc()).limit(50).all()


@router.get("/unread-count")
def unread_count(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    role_name = current_user.role.name if current_user.role else ""
    if role_name == "super_admin":
        count = db.query(Notification).filter(Notification.is_read.is_(False)).count()
    else:
        count = (
            db.query(Notification)
            .filter(
                Notification.is_read.is_(False),
                or_(
                    Notification.user_id == current_user.id,
                    Notification.target_role == role_name,
                    (Notification.user_id.is_(None) & Notification.target_role.is_(None)),
                ),
            )
            .count()
        )
    return {"unread_count": count}


@router.patch("/{notification_id}/read", response_model=NotificationOut)
def mark_as_read(
    notification_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    notif = db.query(Notification).filter(Notification.id == notification_id).first()
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")
    notif.is_read = True
    db.commit()
    db.refresh(notif)
    return notif


@router.post("/mark-all-read")
def mark_all_read(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    role_name = current_user.role.name if current_user.role else ""
    q = db.query(Notification).filter(Notification.is_read.is_(False))
    if role_name != "super_admin":
        q = q.filter(
            or_(
                Notification.user_id == current_user.id,
                Notification.target_role == role_name,
                (Notification.user_id.is_(None) & Notification.target_role.is_(None)),
            )
        )
    updated = q.update({"is_read": True}, synchronize_session=False)
    db.commit()
    return {"marked_read": updated}


@router.websocket("/ws")
async def notifications_websocket(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        while True:
            # Keep alive; client may send ping
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception:
        ws_manager.disconnect(websocket)
