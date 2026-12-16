from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.application import Application, ApplicationEvent
from app.models.job import Job
from app.models.user import User
from app.schemas.application import (
    ApplicationCreate,
    ApplicationEventResponse,
    ApplicationResponse,
    ApplicationUpdate,
)

router = APIRouter(prefix="/applications", tags=["Applications"])


def build_response(db: Session, application: Application) -> ApplicationResponse:
    events = (
        db.query(ApplicationEvent)
        .filter(ApplicationEvent.application_id == application.id)
        .order_by(ApplicationEvent.created_at.asc())
        .all()
    )

    return ApplicationResponse(
        id=application.id,
        job_id=application.job_id,
        job_title=application.job_title,
        company=application.company,
        application_url=application.application_url,
        source=application.source,
        status=application.status,
        notes=application.notes,
        applied_at=application.applied_at,
        follow_up_at=application.follow_up_at,
        interview_at=application.interview_at,
        created_at=application.created_at,
        updated_at=application.updated_at,
        events=[
            ApplicationEventResponse.model_validate(event)
            for event in events
        ],
    )


def get_owned_application(
    db: Session,
    application_id: UUID,
    user: User,
) -> Application:
    application = (
        db.query(Application)
        .filter(
            Application.id == application_id,
            Application.user_id == user.id,
        )
        .first()
    )

    if application is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application not found.",
        )

    return application


@router.get("", response_model=list[ApplicationResponse])
def list_applications(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    applications = (
        db.query(Application)
        .filter(Application.user_id == current_user.id)
        .order_by(Application.updated_at.desc())
        .all()
    )

    return [build_response(db, application) for application in applications]


@router.post(
    "",
    response_model=ApplicationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_application(
    payload: ApplicationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = (
        db.query(Job)
        .filter(Job.id == payload.job_id)
        .first()
    )

    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found.",
        )

    existing = (
        db.query(Application)
        .filter(
            Application.user_id == current_user.id,
            Application.job_id == job.id,
        )
        .first()
    )

    if existing is not None:
        return build_response(db, existing)

    application = Application(
        user_id=current_user.id,
        job_id=job.id,
        job_title=job.title,
        company=job.company,
        application_url=job.application_url,
        source=job.source,
        status=payload.status,
        notes=payload.notes,
        applied_at=(
            datetime.now(timezone.utc)
            if payload.status == "applied"
            else None
        ),
    )

    db.add(application)
    db.flush()

    db.add(
        ApplicationEvent(
            application_id=application.id,
            status=payload.status,
            note=payload.notes,
        )
    )

    db.commit()
    db.refresh(application)

    return build_response(db, application)


@router.patch("/{application_id}", response_model=ApplicationResponse)
def update_application(
    application_id: UUID,
    payload: ApplicationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    application = get_owned_application(db, application_id, current_user)
    data = payload.model_dump(exclude_unset=True)

    if "status" in data and data["status"] is not None:
        new_status = data["status"]

        if new_status != application.status:
            application.status = new_status

            if new_status == "applied" and application.applied_at is None:
                application.applied_at = datetime.now(timezone.utc)

            db.add(
                ApplicationEvent(
                    application_id=application.id,
                    status=new_status,
                )
            )

    if "notes" in data:
        application.notes = data["notes"]

    if "follow_up_at" in data:
        application.follow_up_at = data["follow_up_at"]

    if "interview_at" in data:
        application.interview_at = data["interview_at"]

    db.commit()
    db.refresh(application)

    return build_response(db, application)


@router.delete(
    "/{application_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_application(
    application_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    application = get_owned_application(db, application_id, current_user)

    db.query(ApplicationEvent).filter(
        ApplicationEvent.application_id == application.id
    ).delete()

    db.delete(application)
    db.commit()
