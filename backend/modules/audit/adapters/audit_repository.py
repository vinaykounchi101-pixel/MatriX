"""Repository for immutable security and tenant audit events."""

from typing import Any, Optional

from sqlalchemy.orm import Session

from backend.modules.audit.adapters.models import AuditEventModel
from backend.platform.observability.logging import _redact_mapping


class SqlAlchemyAuditRepository:
    """Persists append-only security, auth, membership, and tenant audit records."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def record(
        self,
        *,
        event_type: str,
        outcome: str,
        correlation_id: str,
        organization_id: Optional[str] = None,
        actor_user_id: Optional[str] = None,
        target_type: Optional[str] = None,
        target_id: Optional[str] = None,
        metadata: Optional[dict[str, Any]] = None,
    ) -> AuditEventModel:
        sanitized_metadata = _redact_mapping(metadata) if metadata else {}
        event = AuditEventModel(
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            event_type=event_type,
            target_type=target_type,
            target_id=target_id,
            outcome=outcome,
            correlation_id=correlation_id,
            metadata_json=sanitized_metadata,
        )
        self._session.add(event)
        return event
