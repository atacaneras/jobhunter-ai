from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.career import WorkExperience, Education, Certification
from app.models.user import User
from app.schemas.career import (
    WorkExperienceCreate,
    WorkExperienceUpdate,
    WorkExperienceResponse,
    EducationCreate,
    EducationUpdate,
    EducationResponse,
    CertificationCreate,
    CertificationUpdate,
    CertificationResponse,
)

router = APIRouter(prefix="/career", tags=["Career History"])


def get_owned_record(db, model, record_id: UUID, user_id: UUID):
    record = (
        db.query(model)
        .filter(
            model.id == record_id,
            model.user_id == user_id,
        )
        .first()
    )

    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Record not found.",
        )

    return record


# WORK EXPERIENCE

@router.get("/work-experiences", response_model=list[WorkExperienceResponse])
def list_work_experiences(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return (
        db.query(WorkExperience)
        .filter(WorkExperience.user_id == current_user.id)
        .order_by(WorkExperience.sort_order, WorkExperience.created_at)
        .all()
    )


@router.post(
    "/work-experiences",
    response_model=WorkExperienceResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_work_experience(
    payload: WorkExperienceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = WorkExperience(
        **payload.model_dump(),
        user_id=current_user.id,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@router.put(
    "/work-experiences/{record_id}",
    response_model=WorkExperienceResponse,
)
def update_work_experience(
    record_id: UUID,
    payload: WorkExperienceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = get_owned_record(
        db, WorkExperience, record_id, current_user.id
    )

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(record, field, value)

    db.commit()
    db.refresh(record)
    return record


@router.delete(
    "/work-experiences/{record_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_work_experience(
    record_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = get_owned_record(
        db, WorkExperience, record_id, current_user.id
    )
    db.delete(record)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# EDUCATION

@router.get("/education", response_model=list[EducationResponse])
def list_education(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return (
        db.query(Education)
        .filter(Education.user_id == current_user.id)
        .order_by(Education.sort_order, Education.created_at)
        .all()
    )


@router.post(
    "/education",
    response_model=EducationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_education(
    payload: EducationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = Education(
        **payload.model_dump(),
        user_id=current_user.id,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@router.put("/education/{record_id}", response_model=EducationResponse)
def update_education(
    record_id: UUID,
    payload: EducationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = get_owned_record(
        db, Education, record_id, current_user.id
    )

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(record, field, value)

    db.commit()
    db.refresh(record)
    return record


@router.delete(
    "/education/{record_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_education(
    record_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = get_owned_record(
        db, Education, record_id, current_user.id
    )
    db.delete(record)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# CERTIFICATIONS

@router.get("/certifications", response_model=list[CertificationResponse])
def list_certifications(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return (
        db.query(Certification)
        .filter(Certification.user_id == current_user.id)
        .order_by(Certification.sort_order, Certification.created_at)
        .all()
    )


@router.post(
    "/certifications",
    response_model=CertificationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_certification(
    payload: CertificationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = Certification(
        **payload.model_dump(),
        user_id=current_user.id,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@router.put(
    "/certifications/{record_id}",
    response_model=CertificationResponse,
)
def update_certification(
    record_id: UUID,
    payload: CertificationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = get_owned_record(
        db, Certification, record_id, current_user.id
    )

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(record, field, value)

    db.commit()
    db.refresh(record)
    return record


@router.delete(
    "/certifications/{record_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_certification(
    record_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = get_owned_record(
        db, Certification, record_id, current_user.id
    )
    db.delete(record)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
