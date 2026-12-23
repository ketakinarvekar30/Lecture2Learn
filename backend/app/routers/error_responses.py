import logging

from fastapi import HTTPException

from app.services.ai_service import AIConfigurationError, AIServiceError

logger = logging.getLogger(__name__)


def ai_http_exception(error: Exception, operation: str) -> HTTPException:
    if isinstance(error, AIConfigurationError):
        logger.error("%s requested without Gemini configuration", operation)
        return HTTPException(
            status_code=503,
            detail=(
                "AI generation is not configured. "
                "Set GEMINI_API_KEY in backend/.env."
            ),
        )

    if isinstance(error, AIServiceError):
        logger.error(
            "%s failed (provider HTTP status=%s)",
            operation,
            error.status_code,
            exc_info=True,
        )
        if error.status_code in (401, 403):
            detail = (
                "AI authentication failed. Check GEMINI_API_KEY and GEMINI_MODEL "
                "in backend/.env."
            )
        elif error.status_code == 429:
            detail = "The AI service is temporarily busy. Please try again later."
        elif error.status_code == 503:
            detail = (
                "The AI service is temporarily unavailable due to high demand. "
                "Please try again shortly."
            )
        elif error.status_code == 504:
            detail = (
                "The AI service timed out while generating content. "
                "Please try again shortly."
            )
        elif error.status_code == 404:
            detail = (
                "The configured Gemini model is unavailable. "
                "Check GEMINI_MODEL in backend/.env."
            )
        else:
            detail = "AI generation failed. Check the backend logs."
        if error.status_code in (503, 504):
            status_code = error.status_code
        else:
            status_code = 502
        return HTTPException(status_code=status_code, detail=detail)

    logger.info("%s input rejected: %s", operation, error)
    return HTTPException(status_code=400, detail=str(error))
