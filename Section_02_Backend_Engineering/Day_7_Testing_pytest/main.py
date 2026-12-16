"""
Day 7 - Testing with pytest
---------------------------
A small notes API backed by SQLite. `test_main.py` in this folder tests it with:
  - TestClient (no server needed)
  - a throw-away in-memory database via app.dependency_overrides
  - parametrize, fixtures and pytest.raises

Run the app:
    uvicorn main:app --reload        # http://127.0.0.1:8000/docs

Run the tests:
    pytest -v
    pytest --cov=main --cov-report=term-missing
"""

from contextlib import asynccontextmanager

import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

engine = create_engine("sqlite:///./day7_notes.db", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    pass


class Note(Base):
    __tablename__ = "notes"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str]
    done: Mapped[bool] = mapped_column(default=False)


class NoteIn(BaseModel):
    title: str = Field(min_length=1, max_length=100)


class NoteOut(BaseModel):
    id: int
    title: str
    done: bool


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def word_count(text: str) -> int:
    """A plain function, tested without the API."""
    return len(text.split())


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)    # runs once when the server starts
    yield


app = FastAPI(title="Day 7 - Notes API under test", lifespan=lifespan)


@app.post("/notes", response_model=NoteOut, status_code=201)
def create_note(payload: NoteIn, db: Session = Depends(get_db)):
    note = Note(title=payload.title)
    db.add(note)
    db.commit()
    db.refresh(note)
    return note


@app.get("/notes", response_model=list[NoteOut])
def list_notes(done: bool | None = None, db: Session = Depends(get_db)):
    stmt = select(Note).order_by(Note.id)
    if done is not None:
        stmt = stmt.where(Note.done == done)
    return db.scalars(stmt).all()


@app.get("/notes/{note_id}", response_model=NoteOut)
def get_note(note_id: int, db: Session = Depends(get_db)):
    note = db.get(Note, note_id)
    if note is None:
        raise HTTPException(status_code=404, detail="Note not found")
    return note


@app.post("/notes/{note_id}/done", response_model=NoteOut)
def mark_done(note_id: int, db: Session = Depends(get_db)):
    note = get_note(note_id, db)
    note.done = True
    db.commit()
    db.refresh(note)
    return note


@app.delete("/notes/{note_id}", status_code=204)
def delete_note(note_id: int, db: Session = Depends(get_db)):
    note = get_note(note_id, db)
    db.delete(note)
    db.commit()
    return Response(status_code=204)


if __name__ == "__main__":
    uvicorn.run(app)
