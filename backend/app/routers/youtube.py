import logging

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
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
from app.services.learning_service import (
    get_preferred_language,
    get_relevant_memories,
)
from app.services.pdf_service import chunk_text
from app.services.youtube_service import (
    TranscriptDependencyError,
    TranscriptServiceError,
    TranscriptUnavailableError,
    fetch_youtube_transcript,
)

router = APIRouter(prefix="/api/youtube", tags=["YouTube"])
logger = logging.getLogger(__name__)


class YouTubeProcessRequest(BaseModel):
    url: str = Field(min_length=1, max_length=2048)


@router.post("/process")
async def process_youtube_lecture(
    request: YouTubeProcessRequest,
    db: Session = Depends(get_db),
):
    try:
        video_id, canonical_url, transcript = await run_in_threadpool(
            fetch_youtube_transcript,
            request.url,
            get_preferred_language(db),
        )
    except TranscriptDependencyError as error:
        logger.exception("YouTube transcript dependency is unavailable")
        raise HTTPException(
            status_code=503,
            detail=(
                "YouTube transcript support is not installed. "
                "Install backend/requirements-youtube.txt."
            ),
        ) from error
    except TranscriptUnavailableError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except TranscriptServiceError as error:
        logger.exception("YouTube transcript request failed")
        raise HTTPException(
            status_code=502,
            detail="YouTube captions could not be retrieved. Please try again later.",
        ) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    existing = (
        db.query(Lecture)
        .filter(
            Lecture.source_type == "youtube",
            Lecture.source_url == canonical_url,
        )
        .first()
    )
    if existing is not None:
        return _lecture_response(existing)

    try:
        memories = get_relevant_memories(db, context_text=transcript)
        materials = await run_in_threadpool(
            generate_study_material,
            chunk_text(transcript),
            memories,
        )
    except (AIConfigurationError, AIServiceError) as error:
        raise ai_http_exception(error, "YouTube study generation") from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    lecture = Lecture(
        filename=f"YouTube-{video_id}",
        title=f"YouTube video {video_id}",
        page_count=0,
        extracted_text=transcript,
        summary=materials["summary"],
        detailed_notes=materials["detailed_notes"],
        source_type="youtube",
        source_url=canonical_url,
    )
    try:
        db.add(lecture)
        db.commit()
        db.refresh(lecture)
    except SQLAlchemyError as error:
        db.rollback()
        logger.exception("YouTube lecture could not be saved")
        raise HTTPException(
            status_code=500,
            detail="The lecture was processed but could not be saved.",
        ) from error

    logger.info(
        "YouTube lecture processed: video_id=%s characters=%d",
        video_id,
        len(transcript),
    )
    return _lecture_response(lecture)


def _lecture_response(lecture: Lecture) -> dict:
    return {
        "id": lecture.id,
        "filename": lecture.filename,
        "title": lecture.title,
        "pages": lecture.page_count,
        "source_type": lecture.source_type,
        "source_url": lecture.source_url,
        "summary": lecture.summary,
        "detailed_notes": lecture.detailed_notes,
        "message": "Lecture processed successfully!",
    }
