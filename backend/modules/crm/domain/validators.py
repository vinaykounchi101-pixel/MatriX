"""Shared CRM normalization and Lead lifecycle validation rules."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
import re
from typing import Any, Optional
from urllib.parse import urlparse

from backend.platform.errors import ValidationError

ALLOWED_ENTITY_TYPES: frozenset[str] = frozenset({"person", "organization"})
ALLOWED_STAGE_CATEGORIES: frozenset[str] = frozenset({"open", "won", "lost"})
ALLOWED_STAGE_REQUIRED_CORE_FIELDS: frozenset[str] = frozenset(
    {
        "description",
        "amount",
        "currency_code",
        "expected_close_date",
        "account_id",
        "contact_id",
        "lead_id",
    }
)
_CUSTOM_FIELD_REQ_PREFIX = "custom_fields."
_FIELD_KEY_REQ_PATTERN = re.compile(r"^[a-z][a-z0-9_]{1,62}$")
_CURRENCY_CODE_PATTERN = re.compile(r"^[A-Z]{3}$")
_MAX_AMOUNT = Decimal("99999999999999.9999")
ALLOWED_LEAD_STATUSES: frozenset[str] = frozenset(
    {"new", "contacted", "qualified", "unqualified", "disqualified"}
)
ALLOWED_LEAD_TRANSITIONS: dict[str, frozenset[str]] = {
    "new": frozenset({"new", "contacted", "qualified", "unqualified", "disqualified"}),
    "contacted": frozenset({"contacted", "qualified", "unqualified", "disqualified"}),
    "qualified": frozenset({"qualified", "contacted", "unqualified", "disqualified"}),
    "unqualified": frozenset({"unqualified", "contacted", "qualified", "disqualified"}),
    "disqualified": frozenset({"disqualified", "contacted", "qualified", "unqualified"}),
}

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PHONE_PATTERN = re.compile(r"^\+?[0-9][0-9\-\s().]{5,38}$")


def normalize_optional_email(raw: Optional[str]) -> Optional[str]:
    if raw is None:
        return None
    cleaned = raw.strip().lower()
    if not cleaned:
        return None
    if len(cleaned) > 320 or not _EMAIL_PATTERN.fullmatch(cleaned):
        raise ValidationError("Invalid email address format.")
    return cleaned


def normalize_optional_phone(raw: Optional[str]) -> Optional[str]:
    if raw is None:
        return None
    cleaned = raw.strip()
    if not cleaned:
        return None
    digits = re.sub(r"\D", "", cleaned)
    if (
        len(cleaned) > 40
        or not _PHONE_PATTERN.fullmatch(cleaned)
        or len(digits) < 6
        or len(digits) > 20
    ):
        raise ValidationError("Invalid phone number format.")
    return cleaned


def normalize_phone_for_dedup(raw: Optional[str]) -> Optional[str]:
    """Return canonical digits-only representation of a valid optional phone string."""
    cleaned = normalize_optional_phone(raw)
    if cleaned is None:
        return None
    return re.sub(r"\D", "", cleaned)


def normalize_account_name(raw: str) -> str:
    """Return deterministic case-folded and whitespace-collapsed Account name."""
    return " ".join(raw.strip().lower().split())


def normalize_optional_website(raw: Optional[str]) -> Optional[str]:
    if raw is None:
        return None
    cleaned = raw.strip()
    if not cleaned:
        return None
    if len(cleaned) > 500:
        raise ValidationError("Website URL must be 500 characters or fewer.")
    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        raise ValidationError("Website must be a valid http or https URL.")
    return cleaned


def normalize_lead_status(raw: str) -> str:
    normalized = raw.strip().lower()
    if normalized not in ALLOWED_LEAD_STATUSES:
        raise ValidationError(
            f"Unsupported lead_status '{raw}'. Allowed values: {', '.join(sorted(ALLOWED_LEAD_STATUSES))}."
        )
    return normalized


def validate_lead_status_transition(current_status: str, target_status: str) -> str:
    normalized_target = normalize_lead_status(target_status)
    allowed_next = ALLOWED_LEAD_TRANSITIONS.get(current_status, ALLOWED_LEAD_STATUSES)
    if normalized_target not in allowed_next:
        raise ValidationError(
            f"Lead status transition from '{current_status}' to '{normalized_target}' is not permitted."
        )
    return normalized_target


def normalize_currency_code(raw: Optional[str]) -> Optional[str]:
    if raw is None:
        return None
    cleaned = raw.strip().upper()
    if not cleaned:
        return None
    if not _CURRENCY_CODE_PATTERN.fullmatch(cleaned):
        raise ValidationError("currency_code must be a valid 3-letter ISO currency code.")
    return cleaned


def normalize_optional_amount(raw: Any) -> Optional[Decimal]:
    if raw is None:
        return None
    if isinstance(raw, bool):
        raise ValidationError("amount must be a numeric decimal value.")
    if isinstance(raw, float):
        raise ValidationError(
            "amount must be passed as a decimal string or exact decimal value, not float."
        )
    try:
        dec = Decimal(str(raw).strip()) if isinstance(raw, str) else Decimal(raw)
    except (InvalidOperation, ValueError) as exc:
        raise ValidationError("amount must be a valid decimal number.") from exc
    if not dec.is_finite() or dec < Decimal("0") or dec > _MAX_AMOUNT:
        raise ValidationError("amount must be between 0 and 99999999999999.9999.")
    if dec.as_tuple().exponent < -4:
        raise ValidationError("amount supports at most 4 decimal places.")
    return dec.quantize(Decimal("0.0001"))


def normalize_stage_category(raw: str) -> str:
    cleaned = raw.strip().lower()
    if cleaned not in ALLOWED_STAGE_CATEGORIES:
        raise ValidationError("stage_category must be one of: open, won, lost.")
    return cleaned


def normalize_stage_required_fields(raw: Optional[list[str]]) -> list[str]:
    if not raw:
        return []
    seen: set[str] = set()
    normalized: list[str] = []
    for item in raw:
        key = item.strip()
        if not key:
            continue
        if key in ALLOWED_STAGE_REQUIRED_CORE_FIELDS:
            canonical = key
        elif key.startswith(_CUSTOM_FIELD_REQ_PREFIX):
            cf_key = key[len(_CUSTOM_FIELD_REQ_PREFIX):].strip().lower()
            if not _FIELD_KEY_REQ_PATTERN.fullmatch(cf_key):
                raise ValidationError(
                    f"Invalid custom field requirement key '{key}'."
                )
            canonical = f"{_CUSTOM_FIELD_REQ_PREFIX}{cf_key}"
        else:
            raise ValidationError(
                f"Unsupported stage required field '{key}'.",
                details={
                    "allowed_core_fields": sorted(ALLOWED_STAGE_REQUIRED_CORE_FIELDS),
                    "custom_field_syntax": "custom_fields.<field_key>",
                },
            )
        if canonical not in seen:
            seen.add(canonical)
            normalized.append(canonical)
    return normalized
