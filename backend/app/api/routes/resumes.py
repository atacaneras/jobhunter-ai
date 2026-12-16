import io
import re
import uuid
import zipfile
from pathlib import Path

from docx import Document
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.models.resume import Resume
from app.models.user import User
from app.schemas.resume import ResumeListItem, ResumeResponse
from app.schemas.cv_analysis import CVAnalysisResponse
from app.services.cv_analyzer import analyze_cv

router = APIRouter(prefix="/resumes", tags=["Resumes"])

MAX_FILE_SIZE = 10 * 1024 * 1024

PDF_CONTENT_TYPE = "application/pdf"
DOCX_CONTENT_TYPE = (
    "application/vnd.openxmlformats-officedocument."
    "wordprocessingml.document"
)


def extract_pdf_text(content: bytes) -> str:
    reader = PdfReader(io.BytesIO(content), strict=False)

    if reader.is_encrypted:
        if not reader.decrypt(""):
            raise ValueError("Password-protected PDFs are not supported.")

    pages = []

    for page in reader.pages:
        pages.append(page.extract_text() or "")

    return "\n".join(pages).strip()


def extract_docx_text(content: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        names = archive.namelist()

        if (
            "[Content_Types].xml" not in names
            or "word/document.xml" not in names
        ):
            raise ValueError("Invalid DOCX document.")

        if len(names) > 1000:
            raise ValueError("DOCX document contains too many files.")

        total_uncompressed_size = sum(
            item.file_size for item in archive.infolist()
        )

        if total_uncompressed_size > 50 * 1024 * 1024:
            raise ValueError("DOCX document is too large to process.")

    document = Document(io.BytesIO(content))

    parts = []

    for paragraph in document.paragraphs:
        if paragraph.text.strip():
            parts.append(paragraph.text.strip())

    for table in document.tables:
        for row in table.rows:
            cells = [
                cell.text.strip()
                for cell in row.cells
                if cell.text.strip()
            ]

            if cells:
                parts.append(" | ".join(cells))

    return "\n".join(parts).strip()


def safe_original_filename(filename: str) -> str:
    filename = filename.replace("\\", "/").split("/")[-1]
    filename = re.sub(r"[^a-zA-Z0-9._ -]", "_", filename)
    return filename[:255] or "resume"


@router.post("/upload", response_model=ResumeResponse)
async def upload_resume(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    original_filename = safe_original_filename(
        file.filename or "resume"
    )

    extension = Path(original_filename).suffix.lower()

    if extension not in {".pdf", ".docx"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF and DOCX files are supported.",
        )

    content = await file.read(MAX_FILE_SIZE + 1)

    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded file is empty.",
        )

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Maximum file size is 10 MB.",
        )

    if extension == ".pdf":
        if not content.startswith(b"%PDF-"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid PDF file.",
            )

        content_type = PDF_CONTENT_TYPE

        try:
            extracted_text = extract_pdf_text(content)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Could not read PDF: {str(exc)}",
            ) from exc

    else:
        if not content.startswith(b"PK\x03\x04"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid DOCX file.",
            )

        content_type = DOCX_CONTENT_TYPE

        try:
            extracted_text = extract_docx_text(content)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Could not read DOCX: {str(exc)}",
            ) from exc

    resume_id = uuid.uuid4()
    stored_filename = f"{resume_id}{extension}"

    upload_directory = Path(settings.upload_dir)
    upload_directory.mkdir(parents=True, exist_ok=True)

    file_path = upload_directory / stored_filename

    try:
        file_path.write_bytes(content)

        resume = Resume(
            id=resume_id,
            user_id=current_user.id,
            original_filename=original_filename,
            stored_filename=stored_filename,
            content_type=content_type,
            file_size=len(content),
            extracted_text=extracted_text,
        )

        db.add(resume)
        db.commit()
        db.refresh(resume)

    except Exception:
        db.rollback()
        file_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not save the resume.",
        )

    return ResumeResponse(
        id=resume.id,
        original_filename=resume.original_filename,
        content_type=resume.content_type,
        file_size=resume.file_size,
        extracted_text_preview=resume.extracted_text[:1000],
        extracted_text_length=len(resume.extracted_text),
        extraction_status=(
            "success" if resume.extracted_text else "no_text_found"
        ),
        created_at=resume.created_at,
    )


@router.get("", response_model=list[ResumeListItem])
def list_resumes(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return (
        db.query(Resume)
        .filter(Resume.user_id == current_user.id)
        .order_by(Resume.created_at.desc())
        .all()
    )


@router.get("/{resume_id}", response_model=ResumeResponse)
def get_resume(
    resume_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    resume = (
        db.query(Resume)
        .filter(
            Resume.id == resume_id,
            Resume.user_id == current_user.id,
        )
        .first()
    )

    if resume is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found.",
        )

    return ResumeResponse(
        id=resume.id,
        original_filename=resume.original_filename,
        content_type=resume.content_type,
        file_size=resume.file_size,
        extracted_text_preview=resume.extracted_text[:1000],
        extracted_text_length=len(resume.extracted_text),
        extraction_status=(
            "success" if resume.extracted_text else "no_text_found"
        ),
        created_at=resume.created_at,
    )


@router.delete("/{resume_id}")
def delete_resume(
    resume_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    resume = (
        db.query(Resume)
        .filter(
            Resume.id == resume_id,
            Resume.user_id == current_user.id,
        )
        .first()
    )

    if resume is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found.",
        )

    file_path = Path(settings.upload_dir) / resume.stored_filename
    try:
        file_path.unlink(missing_ok=True)
    except OSError:
        pass

    db.delete(resume)
    db.commit()
    return {"deleted": True}


@router.post("/{resume_id}/analyze", response_model=CVAnalysisResponse)
def analyze_resume(
    resume_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    resume = (
        db.query(Resume)
        .filter(
            Resume.id == resume_id,
            Resume.user_id == current_user.id,
        )
        .first()
    )

    if resume is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found.",
        )

    if not resume.extracted_text.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No text could be extracted from this resume.",
        )

    if settings.ai_provider.lower() != "gemini":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Configured AI provider is not supported yet.",
        )

    try:
        return analyze_cv(resume.extracted_text)

    except ValueError as exc:
        message = str(exc)

        if "API key is not configured" in message:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=message,
            ) from exc

        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=message,
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="CV analysis provider failed. Check the API key and provider logs.",
        ) from exc
