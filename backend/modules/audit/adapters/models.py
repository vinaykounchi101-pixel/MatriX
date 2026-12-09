"""SQLAlchemy ORM model for security and tenant audit events."""

from datetime import datetime
from typing import Any, Optional
import uuid

from sqlalchemy import JSON, ForeignKey, String, Uuid, event
from sqlalchemy.orm import Mapped, mapped_column

from backend.platform.persistence.database import Base, UTCDateTime, utc_now


class AuditEventModel(Base):
    """ORM-guarded append-only audit trail for auth, membership, RBAC, and tenant events."""

    __tablename__ = "audit_events"

    id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    organization_id: Mapped[Optional[str]] = mapped_column(
        Uuid(as_uuid=False),
        ForeignKey("organizations.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    actor_user_id: Mapped[Optional[str]] = mapped_column(
        Uuid(as_uuid=False),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    event_type: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    target_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    target_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    outcome: Mapped[str] = mapped_column(String(24), nullable=False)
    correlation_id: Mapped[str] = mapped_column(String(128), nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), index=True, nullable=False, default=utc_now
    )


@event.listens_for(AuditEventModel, "before_update")
def _prevent_audit_update(_mapper: Any, _connection: Any, _target: AuditEventModel) -> None:
    raise PermissionError("Audit events are immutable and cannot be updated.")


@event.listens_for(AuditEventModel, "before_delete")
def _prevent_audit_delete(_mapper: Any, _connection: Any, _target: AuditEventModel) -> None:
    raise PermissionError("Audit events are immutable and cannot be deleted.")
