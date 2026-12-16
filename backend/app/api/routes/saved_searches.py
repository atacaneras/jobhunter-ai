from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.saved_search import Notification, SavedSearch
from app.models.user import User
from app.schemas.job import (
    NotificationResponse,
    SavedSearchCreate,
    SavedSearchResponse,
    SavedSearchUpdate,
    UnreadCountResponse,
)

router = APIRouter(tags=["Saved searches"])


@router.post(
    "/saved-searches",
    response_model=SavedSearchResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_saved_search(
    payload: SavedSearchCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    search = SavedSearch(
        user_id=current_user.id,
        name=payload.name.strip(),
        criteria=payload.criteria or {},
        notify_in_app=payload.notify_in_app,
        notify_email=payload.notify_email,
        frequency=payload.frequency,
    )
    db.add(search)
    db.commit()
    db.refresh(search)
    return search


@router.get("/saved-searches", response_model=list[SavedSearchResponse])
def list_saved_searches(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return (
        db.query(SavedSearch)
        .filter(SavedSearch.user_id == current_user.id)
        .order_by(SavedSearch.created_at.desc())
        .all()
    )


@router.patch("/saved-searches/{search_id}", response_model=SavedSearchResponse)
def update_saved_search(
    search_id: UUID,
    payload: SavedSearchUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    search = (
        db.query(SavedSearch)
        .filter(SavedSearch.id == search_id, SavedSearch.user_id == current_user.id)
        .first()
    )
    if search is None:
        raise HTTPException(status_code=404, detail="Saved search not found.")

    if payload.notify_in_app is not None:
        search.notify_in_app = payload.notify_in_app
    if payload.notify_email is not None:
        search.notify_email = payload.notify_email
    if payload.frequency is not None:
        search.frequency = payload.frequency

    db.commit()
    db.refresh(search)
    return search


@router.delete("/saved-searches/{search_id}")
def delete_saved_search(
    search_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    search = (
        db.query(SavedSearch)
        .filter(
            SavedSearch.id == search_id,
            SavedSearch.user_id == current_user.id,
        )
        .first()
    )
    if search is None:
        raise HTTPException(status_code=404, detail="Saved search not found.")

    db.delete(search)
    db.commit()
    return {"deleted": True}


@router.get("/notifications", response_model=list[NotificationResponse])
def list_notifications(
    unread_only: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Notification).filter(Notification.user_id == current_user.id)
    if unread_only:
        query = query.filter(Notification.is_read.is_(False))
    return query.order_by(Notification.created_at.desc()).limit(limit).all()


@router.get("/notifications/unread-count", response_model=UnreadCountResponse)
def unread_count(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    count = (
        db.query(Notification)
        .filter(
            Notification.user_id == current_user.id,
            Notification.is_read.is_(False),
        )
        .count()
    )
    return UnreadCountResponse(count=count)


@router.post("/notifications/{notification_id}/read", response_model=NotificationResponse)
def mark_notification_read(
    notification_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    notification = (
        db.query(Notification)
        .filter(
            Notification.id == notification_id,
            Notification.user_id == current_user.id,
        )
        .first()
    )
    if notification is None:
        raise HTTPException(status_code=404, detail="Notification not found.")

    notification.is_read = True
    db.commit()
    db.refresh(notification)
    return notification


@router.post("/notifications/read-all")
def mark_all_notifications_read(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    updated = (
        db.query(Notification)
        .filter(
            Notification.user_id == current_user.id,
            Notification.is_read.is_(False),
        )
        .update({"is_read": True}, synchronize_session=False)
    )
    db.commit()
    return {"updated": updated}
