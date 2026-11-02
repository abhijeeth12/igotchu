import uuid

from pydantic import BaseModel, Field


class NoteIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(max_length=10000)


class NoteOut(NoteIn):
    id: uuid.UUID
