"""Repository for immutable security and tenant audit events."""

from typing import Any, Optional

from sqlalchemy import and_, func, select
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

    def list_for_target(
        self,
        *,
        organization_id: str,
        target_type: str,
        target_id: str,
        limit: int = 50,
    ) -> list[AuditEventModel]:
        stmt = (
            select(AuditEventModel)
            .where(
                AuditEventModel.organization_id == organization_id,
                AuditEventModel.target_type == target_type,
                AuditEventModel.target_id == target_id,
            )
            .order_by(AuditEventModel.created_at.desc())
            .limit(limit)
        )
        return list(self._session.scalars(stmt).all())

    def list_for_organization(
        self,
        *,
        organization_id: str,
        event_type: Optional[str] = None,
        target_type: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[AuditEventModel], int]:
        conditions = [AuditEventModel.organization_id == organization_id]
        if event_type:
            conditions.append(AuditEventModel.event_type == event_type)
        if target_type:
            conditions.append(AuditEventModel.target_type == target_type)

        count_stmt = select(func.count()).select_from(AuditEventModel).where(and_(*conditions))
        total = int(self._session.scalar(count_stmt) or 0)

        stmt = (
            select(AuditEventModel)
            .where(and_(*conditions))
            .order_by(AuditEventModel.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self._session.scalars(stmt).all()), total
