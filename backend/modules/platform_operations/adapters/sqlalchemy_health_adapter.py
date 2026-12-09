"""SQLAlchemy adapter implementing DatabaseHealthPort."""

from typing import Optional

from backend.platform.persistence.database import DatabaseSessionManager


class SqlAlchemyHealthAdapter:
    """Checks PostgreSQL availability through DatabaseSessionManager."""

    def __init__(self, session_manager: DatabaseSessionManager) -> None:
        self._session_manager = session_manager

    def ping(self) -> tuple[bool, Optional[str]]:
        return self._session_manager.ping()

