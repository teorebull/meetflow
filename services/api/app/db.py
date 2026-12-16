"""SQLite database configuration and SQLAlchemy session management."""

import os
from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from .models import Base

DEFAULT_DATABASE_URL = "sqlite:///./data/meetflow.db"


def configured_database_url() -> str:
    """Return the configured local database URL."""

    return os.getenv("MEETFLOW_DATABASE_URL", DEFAULT_DATABASE_URL)


class Database:
    """Own an engine and session factory for one application instance."""

    def __init__(self, url: str) -> None:
        connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
        if url.startswith("sqlite:///") and not url.endswith(":memory:"):
            database_path = Path(url.removeprefix("sqlite:///"))
            database_path.parent.mkdir(parents=True, exist_ok=True)
        self.engine = create_engine(url, connect_args=connect_args)
        self.session_factory = sessionmaker(
            bind=self.engine, autoflush=False, autocommit=False
        )

    def create_schema(self) -> None:
        """Create the current schema for a fresh local database.

        Alembic remains the authoritative migration history. Creating metadata
        here keeps the local demo usable without a separate bootstrap command.
        """

        Base.metadata.create_all(self.engine)
        if self.engine.dialect.name == "sqlite":
            from .search import ensure_fts_index

            with self.session_factory() as session:
                ensure_fts_index(session)
                session.commit()

    def session(self) -> Generator[Session, None, None]:
        """Yield a request-scoped SQLAlchemy session."""

        database_session = self.session_factory()
        try:
            yield database_session
        finally:
            database_session.close()
