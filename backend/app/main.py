"""The same lesson contract serves local checks and supervised live inference."""
import asyncio
from collections.abc import AsyncIterator

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from . import live, provider
from .notes_live import NotesRequest, NotesReview, review_notes
from .schemas import Confirmation, ExamResult, Interpretation, Teaching
from .teaching import confirmed, interpret
from .verifier import evaluate

app = FastAPI(title="BlankSlate lessons", version="0.5.0")


@app.exception_handler(RequestValidationError)
async def invalid_input(request: Request, exc: RequestValidationError):
    # Do not echo private coursework in validation errors.
    return JSONResponse({"detail": "Check request fields and lengths."}, status_code=422)


def mode(response: Response) -> str:
    response.headers["Cache-Control"] = "no-store"
    try:
        return provider.web_mode()
    except provider.ProviderError:
        raise HTTPException(503, "Lesson service configuration unavailable.") from None


async def lesson(request: Request, selected: str = Depends(mode)) -> AsyncIterator[str]:
    if selected == "mock":
        if request.headers.get("X-Lesson-Mode", "mock") != selected:
            raise HTTPException(409, "Mode changed. Reload the lesson.")
        yield selected
        return
    # An old local UI must never silently send learner work to a newly live backend.
    if request.headers.get("X-Lesson-Mode") != selected:
        raise HTTPException(409, "Mode changed. Reload the lesson.")
    local = selected == "local_ollama"
    exam = request.scope["path"] == "/api/exam"
    calls = 1
    if exam:
        body = await request.json()
        calls = 0 if isinstance(body, dict) and body.get("rule") == "unknown" else 3
    try:
        with provider.local_request() if local else provider.web_request(calls=calls):
            async with asyncio.timeout((640 if exam else 420) if local else 65):
                yield selected
    except live.PreviewError:
        raise HTTPException(409, "Review your teaching again.") from None
    except provider.LimitError:
        raise HTTPException(429, "Live demo limit reached.") from None
    except (provider.ProviderError, TimeoutError):
        raise HTTPException(503, "Local Qwen unavailable." if local else "Live model unavailable.") from None
    except ValueError:
        raise HTTPException(502, "Model response could not be verified.") from None


@app.get("/api/health")
async def health(selected: str = Depends(mode)) -> dict[str, str]:
    if selected == "local_ollama":
        return {"status": "ok", "mode": selected, "model": provider.OLLAMA_MODEL}
    return {"status": "ok", "mode": selected}


def check_lengths(selected: str, *fields: str) -> None:
    if selected == "local_ollama" and any(len(field) > provider.LOCAL_TEXT_LIMIT for field in fields):
        raise HTTPException(422, "Local Qwen accepts up to 2,000 characters per field.")


@app.post("/api/interpret", response_model_exclude_none=True)
async def suggest_rule(teaching: Teaching, selected: str = Depends(lesson)) -> Interpretation:
    if selected == "mock":
        return interpret(teaching)
    check_lengths(selected, teaching.text)
    return await live.interpret_live(teaching)


@app.post("/api/exam")
async def exam(teaching: Confirmation, selected: str = Depends(lesson)) -> ExamResult:
    if selected == "mock":
        return evaluate(teaching.topic, confirmed(teaching))
    check_lengths(selected, teaching.text)
    return await live.exam_live(teaching)


@app.post("/api/notes/review")
async def check_notes(notes: NotesRequest, selected: str = Depends(lesson)) -> NotesReview:
    if selected == "mock":
        raise HTTPException(503, "Live notes review is disabled.")
    check_lengths(selected, notes.text, notes.passage)
    return await review_notes(notes)
