import uuid

import requests
import sentry_sdk
import structlog
from fastapi import Depends, FastAPI, HTTPException, Request
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy import select
from sqlalchemy.orm import Session

from .auth import get_current_user
from .db import get_session
from .models import Note
from .schemas import NoteIn, NoteOut
from .settings import settings

sentry_sdk.init(dsn=settings.sentry_dsn)
log = structlog.get_logger()
limiter = Limiter(key_func=get_remote_address)
app = FastAPI()


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/notes/{note_id}", response_model=NoteOut)
def get_note(note_id: uuid.UUID, user=Depends(get_current_user), db: Session = Depends(get_session)) -> Note:
    note = db.scalar(select(Note).where(Note.id == note_id, Note.owner_id == user.id))
    if note is None:
        raise HTTPException(status_code=404)
    return note


@app.post("/notes", response_model=NoteOut, status_code=201)
@limiter.limit("30/minute")
def create_note(request: Request, body: NoteIn, user=Depends(get_current_user), db: Session = Depends(get_session)) -> Note:
    note = Note(title=body.title, body=body.body, owner_id=user.id)
    db.add(note)
    db.commit()
    log.info("note_created", note_id=str(note.id))
    return note


def notify_partner(note_id: uuid.UUID) -> None:
    requests.post(settings.partner_api_url, json={"id": str(note_id)}, timeout=5)
