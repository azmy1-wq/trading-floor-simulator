import logging
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ConflictError, NotFoundError
from app.modules.academy.service import get_lesson
from app.modules.assistant.models import AssistantMessage
from app.modules.assistant.providers import (
    Provider,
    ProviderError,
    RulesProvider,
    Situation,
    Turn,
    get_provider,
)
from app.modules.assistant.schemas import Context, Conversation, MessageRead, Question
from app.modules.market import service as market
from app.modules.users.models import User

logger = logging.getLogger(__name__)

SHOWN = 50
# Messages sent again to the model with each question.
MEMORY = 12


def _recent(session: Session, user: User, limit: int) -> list[AssistantMessage]:
    rows = session.scalars(
        select(AssistantMessage)
        .where(AssistantMessage.user_id == user.id, AssistantMessage.hidden_at.is_(None))
        .order_by(AssistantMessage.id.desc())
        .limit(limit)
    ).all()
    return list(reversed(rows))


def read_conversation(session: Session, user: User) -> Conversation:
    return Conversation(
        mode=get_provider().mode,
        messages=[MessageRead.model_validate(row) for row in _recent(session, user, SHOWN)],
    )


def clear(session: Session, user: User) -> None:
    session.execute(
        update(AssistantMessage)
        .where(AssistantMessage.user_id == user.id, AssistantMessage.hidden_at.is_(None))
        .values(hidden_at=datetime.now(UTC), content="")
    )
    session.commit()


def _situation(session: Session, context: Context) -> Situation:
    """Read here, not sent by the browser. Something unknown is left out."""
    title, text, takeaways, quote = None, None, [], None
    if context.lesson_id is not None:
        try:
            lesson = get_lesson(session, context.lesson_id)
            title, text, takeaways = lesson.title, lesson.transcript, lesson.takeaways
        except NotFoundError:
            pass
    if context.symbol is not None:
        try:
            read = market.read_details(session, context.symbol).quote
            quote = f"{read.name} ({read.symbol}) is at {read.price:,.2f} USD in the market replay."
        except NotFoundError:
            pass
    return Situation(title, text, takeaways, quote)


def _turns(rows: list[AssistantMessage]) -> list[Turn]:
    """The conversation as the model needs it: it starts with a question, and roles alternate."""
    turns: list[Turn] = []
    for row in rows:
        turn = Turn("user" if row.role == "user" else "assistant", row.content)
        if turns and turns[-1].role == turn.role:
            turns[-1] = turn
        elif turns or turn.role == "user":
            turns.append(turn)
    return turns


def ask(session: Session, user: User, question: Question) -> tuple[Provider, Iterator[str]]:
    """Save the question, then give the answer piece by piece. It is saved at its end."""
    day = datetime.now(UTC) - timedelta(days=1)
    asked = session.scalar(
        select(func.count()).where(
            AssistantMessage.user_id == user.id,
            AssistantMessage.role == "user",
            AssistantMessage.created_at > day,
        )
    )
    if (asked or 0) >= get_settings().assistant_daily_questions:
        raise ConflictError("You have reached the number of questions for one day.")
    session.add(AssistantMessage(user_id=user.id, role="user", content=question.text))
    session.commit()
    turns = _turns(_recent(session, user, MEMORY))
    situation = _situation(session, question.context)
    provider = get_provider()

    def answer() -> Iterator[str]:
        pieces: list[str] = []
        used = provider
        try:
            for piece in provider.stream(turns, situation):
                pieces.append(piece)
                yield piece
        except ProviderError as error:
            logger.warning("Assistant: %s", error)
            used = RulesProvider()
            notice = f"*{error} Here is a prepared answer.*\n\n"
            if pieces:
                notice = "\n\n" + notice
            pieces.append(notice)
            yield notice
            for piece in used.stream(turns, situation):
                pieces.append(piece)
                yield piece
        session.add(
            AssistantMessage(
                user_id=user.id,
                role="assistant",
                content="".join(pieces).strip(),
                source=used.mode,
            )
        )
        session.commit()

    return provider, answer()
