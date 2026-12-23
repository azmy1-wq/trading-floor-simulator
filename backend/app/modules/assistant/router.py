from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.core.database import SessionDep
from app.core.permissions import Permission, require
from app.modules.assistant import service
from app.modules.assistant.schemas import Conversation, Question
from app.modules.users.models import User

Learner = Annotated[User, Depends(require(Permission.LEARNING_USE))]

router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.get("")
def read_conversation(user: Learner, session: SessionDep) -> Conversation:
    return service.read_conversation(session, user)


@router.post("/messages")
def ask(question: Question, user: Learner, session: SessionDep) -> StreamingResponse:
    """The answer as plain text, sent while it is written."""
    provider, pieces = service.ask(session, user, question)
    return StreamingResponse(
        pieces,
        media_type="text/plain; charset=utf-8",
        headers={
            "Cache-Control": "no-store",
            "X-Accel-Buffering": "no",
            "X-Answer-Source": provider.mode,
        },
    )


@router.delete("", status_code=204)
def clear(user: Learner, session: SessionDep) -> None:
    service.clear(session, user)
