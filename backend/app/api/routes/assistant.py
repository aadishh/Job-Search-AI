"""Conversational AI Career Assistant route."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.application import AssistantChatRequest, AssistantChatResponse
from app.services.assistant_service import CareerAssistantService
from app.services.gemini_service import get_gemini_service

router = APIRouter(prefix="/assistant", tags=["Career Assistant"])


@router.post("/chat", response_model=AssistantChatResponse)
async def chat_with_assistant(
    payload: AssistantChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> AssistantChatResponse:
    """Answer user career, matching, and application progress questions using real user data."""
    service = CareerAssistantService(get_gemini_service())
    result = await service.answer_question(
        user=current_user,
        message=payload.message,
        db=db,
        job_id=payload.job_id,
    )
    return AssistantChatResponse(
        answer=result.answer,
        suggested_actions=result.suggested_actions,
        referenced_job_ids=result.referenced_job_ids,
    )
