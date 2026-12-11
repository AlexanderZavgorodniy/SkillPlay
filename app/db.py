from collections.abc import Generator
from pathlib import Path
import secrets

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.config import BASE_DIR, get_settings

settings = get_settings()

db_path = BASE_DIR / "data"
db_path.mkdir(parents=True, exist_ok=True)

connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from app.models import Base, Game

    Path(db_path).mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=engine)
    _migrate_public_token()
    _backfill_public_tokens()


def _migrate_public_token() -> None:
    if not settings.database_url.startswith("sqlite"):
        return
    with engine.begin() as conn:
        cols = {row[1] for row in conn.execute(text("PRAGMA table_info(games)")).fetchall()}
        if not cols:
            return
        if "public_token" not in cols:
            conn.execute(text("ALTER TABLE games ADD COLUMN public_token VARCHAR(64)"))
        conn.execute(
            text(
                "CREATE UNIQUE INDEX IF NOT EXISTS ix_games_public_token ON games (public_token)"
            )
        )


def _backfill_public_tokens() -> None:
    db = SessionLocal()
    try:
        from app.models import Game

        games = db.query(Game).filter((Game.public_token.is_(None)) | (Game.public_token == "")).all()
        for game in games:
            game.public_token = new_public_token()
        if games:
            db.commit()
    finally:
        db.close()


def new_public_token() -> str:
    return secrets.token_urlsafe(16)
