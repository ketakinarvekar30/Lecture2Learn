
import logging

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Lecture
from app.routers.error_responses import ai_http_exception
from app.services.ai_service import (
    AIConfigurationError,
    AIServiceError,
    generate_study_material,
)
from app.services.learning_service import get_relevant_memories
from app.services.pdf_service import chunk_text, extract_pdf_text

router = APIRouter(prefix="/api/lectures", tags=["Lectures"])

MAX_FILE_SIZE = 10 * 1024 * 1024
logger = logging.getLogger(__name__)


@router.post("/upload")
async def upload_lecture(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are supported."
        )

    content = await file.read(MAX_FILE_SIZE + 1)

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="Maximum PDF size is 10 MB."
        )

    if not content.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=400,
            detail="Invalid PDF file."
        )

    stage = "PDF extraction"
    try:
        text, page_count = extract_pdf_text(content)
        chunks = chunk_text(text)
        memories = get_relevant_memories(
            db,
            context_text=f"{file.filename}\n{text}",
        )

        stage = "AI generation"
        materials = await run_in_threadpool(
            generate_study_material,
            chunks,
            memories,
        )

        stage = "database save"
        lecture = Lecture(
            filename=file.filename,
            title=file.filename.rsplit(".", 1)[0],
            page_count=page_count,
            extracted_text=text,
            summary=materials["summary"],
            detailed_notes=materials["detailed_notes"],
            source_type="pdf",
        )

        db.add(lecture)
        db.commit()
        db.refresh(lecture)

        logger.info(
            "Lecture upload completed: pages=%d chunks=%d characters=%d",
            page_count,
            len(chunks),
            len(text),
        )
        return {
            "id": lecture.id,
            "filename": lecture.filename,
            "title": lecture.title,
            "pages": lecture.page_count,
            "source_type": lecture.source_type,
            "source_url": lecture.source_url,
            "summary": lecture.summary,
            "detailed_notes": lecture.detailed_notes,
            "message": "Lecture processed successfully!"
        }

    except ValueError as error:
        logger.info("Lecture upload rejected during %s: %s", stage, error)
        raise HTTPException(status_code=400, detail=str(error))

    except (AIConfigurationError, AIServiceError) as error:
        db.rollback()
        raise ai_http_exception(error, "Lecture upload") from error

    except SQLAlchemyError as error:
        db.rollback()
        logger.exception("Lecture upload failed during database save")
        raise HTTPException(
            status_code=500,
            detail="The lecture was processed but could not be saved.",
        ) from error

    except Exception as error:
        db.rollback()
        logger.exception("Unexpected lecture upload failure during %s", stage)
        raise HTTPException(
            status_code=500,
            detail="Lecture processing failed. Check the backend logs.",
        ) from error


@router.get("/")
def get_lectures(db: Session = Depends(get_db)):
    lectures = db.query(Lecture).order_by(
        Lecture.created_at.desc()
    ).all()

    return [
        {
            "id": item.id,
            "filename": item.filename,
            "title": item.title,
            "pages": item.page_count,
            "source_type": item.source_type,
            "created_at": item.created_at
        }
        for item in lectures
    ]


@router.get("/{lecture_id}")
def get_lecture(
    lecture_id: int,
    db: Session = Depends(get_db)
):
    lecture = db.query(Lecture).filter(
        Lecture.id == lecture_id
    ).first()

    if not lecture:
        raise HTTPException(status_code=404, detail="Lecture not found.")

    return {
        "id": lecture.id,
        "filename": lecture.filename,
        "title": lecture.title,
        "pages": lecture.page_count,
        "source_type": lecture.source_type,
        "source_url": lecture.source_url,
        "extracted_text": lecture.extracted_text,
        "summary": lecture.summary,
        "detailed_notes": lecture.detailed_notes
    }
