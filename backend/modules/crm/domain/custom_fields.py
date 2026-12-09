"""Domain validation and typed serialization for the reusable custom-field engine."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import re
from typing import Any, Optional
from urllib.parse import urlparse

from backend.platform.errors import ValidationError

CUSTOM_FIELD_ENTITY_TYPES: frozenset[str] = frozenset(
    {"lead", "account", "contact", "opportunity"}
)
SUPPORTED_VALUE_STORAGE_ENTITY_TYPES: frozenset[str] = frozenset(
    {"account", "contact", "lead", "opportunity"}
)
CUSTOM_FIELD_TYPES: frozenset[str] = frozenset(
    {
        "text",
        "long_text",
        "integer",
        "decimal",
        "boolean",
        "date",
        "single_select",
        "multi_select",
        "url",
        "email",
        "phone",
        "currency",
    }
)
SELECT_FIELD_TYPES: frozenset[str] = frozenset({"single_select", "multi_select"})

_FIELD_KEY_PATTERN = re.compile(r"^[a-z][a-z0-9_]{1,62}$")
_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PHONE_PATTERN = re.compile(r"^\+?[0-9][0-9\-\s().]{5,38}$")
_CURRENCY_CODE_PATTERN = re.compile(r"^[A-Z]{3}$")

_INT64_MIN = -(2**63)
_INT64_MAX = 2**63 - 1
_MAX_DECIMAL_ABS = Decimal("99999999999999.9999")


@dataclass(frozen=True)
class NormalizedCustomFieldValue:
    """Typed storage payload mapped directly onto CustomFieldValueModel columns."""

    value_text: Optional[str] = None
    value_integer: Optional[int] = None
    value_decimal: Optional[Decimal] = None
    currency_code: Optional[str] = None
    value_boolean: Optional[bool] = None
    value_date: Optional[date] = None
    value_json: Optional[list[str]] = None


def validate_entity_type(entity_type: str) -> str:
    """Normalize and validate supported CRM custom-field entity targets."""
    normalized = entity_type.strip().lower()
    if normalized not in CUSTOM_FIELD_ENTITY_TYPES:
        raise ValidationError(
            f"Unsupported custom-field entity_type '{entity_type}'.",
            details={"allowed_entity_types": sorted(CUSTOM_FIELD_ENTITY_TYPES)},
        )
    return normalized


def validate_field_type(field_type: str) -> str:
    """Normalize and validate supported custom-field data types."""
    normalized = field_type.strip().lower()
    if normalized not in CUSTOM_FIELD_TYPES:
        raise ValidationError(
            f"Unsupported custom-field field_type '{field_type}'.",
            details={"allowed_field_types": sorted(CUSTOM_FIELD_TYPES)},
        )
    return normalized


def validate_field_key(field_key: str) -> str:
    """Ensure field keys are stable snake_case identifiers."""
    normalized = field_key.strip()
    if not _FIELD_KEY_PATTERN.fullmatch(normalized):
        raise ValidationError(
            "field_key must start with a lowercase letter and contain 2-63 lowercase "
            "alphanumeric or underscore characters."
        )
    return normalized


def validate_definition_options(
    field_type: str, options: Optional[list[str]]
) -> Optional[list[str]]:
    """Validate allowed select options for single_select/multi_select definitions."""
    if field_type in SELECT_FIELD_TYPES:
        if not options or not isinstance(options, list):
            raise ValidationError(
                f"Field type '{field_type}' requires a non-empty list of allowed options."
            )
        cleaned: list[str] = []
        seen: set[str] = set()
        for raw_opt in options:
            if not isinstance(raw_opt, str):
                raise ValidationError("Each select option must be a string.")
            opt = raw_opt.strip()
            if not opt or len(opt) > 100:
                raise ValidationError(
                    "Each select option must be between 1 and 100 characters."
                )
            if opt not in seen:
                seen.add(opt)
                cleaned.append(opt)
        if not cleaned:
            raise ValidationError(
                f"Field type '{field_type}' requires at least one valid option."
            )
        return cleaned

    if options:
        raise ValidationError(
            f"options can only be configured for single_select or multi_select fields."
        )
    return None


def _parse_decimal(raw_value: Any, *, field_key: str) -> Decimal:
    if isinstance(raw_value, bool) or raw_value is None:
        raise ValidationError(f"Custom field '{field_key}' must be a valid decimal number.")
    try:
        dec = Decimal(str(raw_value).strip()) if isinstance(raw_value, str) else Decimal(str(raw_value))
    except (InvalidOperation, ValueError) as exc:
        raise ValidationError(
            f"Custom field '{field_key}' must be a valid decimal number."
        ) from exc

    if not dec.is_finite():
        raise ValidationError(f"Custom field '{field_key}' must be a finite decimal number.")
    exponent = dec.as_tuple().exponent
    if isinstance(exponent, int) and exponent < -4:
        raise ValidationError(
            f"Custom field '{field_key}' supports at most 4 decimal places."
        )
    if abs(dec) > _MAX_DECIMAL_ABS:
        raise ValidationError(
            f"Custom field '{field_key}' exceeds maximum numeric precision (18, 4)."
        )
    return dec.quantize(Decimal("0.0001"))


def normalize_and_validate_custom_field_value(
    *,
    field_key: str,
    field_type: str,
    options: Optional[list[str]],
    raw_value: Any,
) -> Optional[NormalizedCustomFieldValue]:
    """Validate a raw custom-field value and convert it into typed storage columns."""
    if raw_value is None:
        return None

    if field_type == "text":
        if not isinstance(raw_value, str):
            raise ValidationError(f"Custom field '{field_key}' must be text.")
        trimmed = raw_value.strip()
        if not trimmed:
            return None
        if len(trimmed) > 500:
            raise ValidationError(
                f"Custom field '{field_key}' must be 500 characters or fewer."
            )
        return NormalizedCustomFieldValue(value_text=trimmed)

    if field_type == "long_text":
        if not isinstance(raw_value, str):
            raise ValidationError(f"Custom field '{field_key}' must be text.")
        trimmed = raw_value.strip()
        if not trimmed:
            return None
        if len(trimmed) > 10000:
            raise ValidationError(
                f"Custom field '{field_key}' must be 10000 characters or fewer."
            )
        return NormalizedCustomFieldValue(value_text=trimmed)

    if field_type == "integer":
        if isinstance(raw_value, bool):
            raise ValidationError(f"Custom field '{field_key}' must be an integer.")
        if isinstance(raw_value, int):
            parsed = raw_value
        elif isinstance(raw_value, str) and re.fullmatch(r"[+-]?\d+", raw_value.strip()):
            parsed = int(raw_value.strip())
        else:
            raise ValidationError(f"Custom field '{field_key}' must be an integer.")
        if parsed < _INT64_MIN or parsed > _INT64_MAX:
            raise ValidationError(
                f"Custom field '{field_key}' is outside the supported 64-bit integer range."
            )
        return NormalizedCustomFieldValue(value_integer=parsed)

    if field_type == "decimal":
        dec = _parse_decimal(raw_value, field_key=field_key)
        return NormalizedCustomFieldValue(value_decimal=dec)

    if field_type == "currency":
        if not isinstance(raw_value, dict):
            raise ValidationError(
                f"Custom field '{field_key}' must be an object with 'amount' and 'currency'."
            )
        amount_raw = raw_value.get("amount")
        currency_raw = raw_value.get("currency") or raw_value.get("currency_code")
        if amount_raw is None or not isinstance(currency_raw, str):
            raise ValidationError(
                f"Custom field '{field_key}' requires 'amount' and 3-letter 'currency'."
            )
        currency_code = currency_raw.strip().upper()
        if not _CURRENCY_CODE_PATTERN.fullmatch(currency_code):
            raise ValidationError(
                f"Custom field '{field_key}' currency must be a 3-letter ISO-4217 code."
            )
        dec = _parse_decimal(amount_raw, field_key=field_key)
        return NormalizedCustomFieldValue(value_decimal=dec, currency_code=currency_code)

    if field_type == "boolean":
        if not isinstance(raw_value, bool):
            raise ValidationError(f"Custom field '{field_key}' must be a boolean.")
        return NormalizedCustomFieldValue(value_boolean=raw_value)

    if field_type == "date":
        if isinstance(raw_value, datetime):
            raise ValidationError(
                f"Custom field '{field_key}' must be an ISO-8601 date (YYYY-MM-DD)."
            )
        if isinstance(raw_value, date):
            parsed_date = raw_value
        elif isinstance(raw_value, str):
            try:
                parsed_date = date.fromisoformat(raw_value.strip())
            except ValueError as exc:
                raise ValidationError(
                    f"Custom field '{field_key}' must be an ISO-8601 date (YYYY-MM-DD)."
                ) from exc
        else:
            raise ValidationError(
                f"Custom field '{field_key}' must be an ISO-8601 date (YYYY-MM-DD)."
            )
        return NormalizedCustomFieldValue(value_date=parsed_date)

    if field_type == "single_select":
        if not isinstance(raw_value, str):
            raise ValidationError(f"Custom field '{field_key}' must be a string option.")
        selected = raw_value.strip()
        allowed = set(options or [])
        if selected not in allowed:
            raise ValidationError(
                f"Custom field '{field_key}' has invalid option '{raw_value}'.",
                details={"allowed_options": options or []},
            )
        return NormalizedCustomFieldValue(value_text=selected)

    if field_type == "multi_select":
        if not isinstance(raw_value, list):
            raise ValidationError(
                f"Custom field '{field_key}' must be a list of allowed options."
            )
        allowed = set(options or [])
        cleaned_list: list[str] = []
        seen: set[str] = set()
        for item in raw_value:
            if not isinstance(item, str):
                raise ValidationError(
                    f"Custom field '{field_key}' options must all be strings."
                )
            opt = item.strip()
            if opt not in allowed:
                raise ValidationError(
                    f"Custom field '{field_key}' contains invalid option '{item}'.",
                    details={"allowed_options": options or []},
                )
            if opt not in seen:
                seen.add(opt)
                cleaned_list.append(opt)
        if not cleaned_list:
            return None
        return NormalizedCustomFieldValue(value_json=cleaned_list)

    if field_type == "url":
        if not isinstance(raw_value, str):
            raise ValidationError(f"Custom field '{field_key}' must be a valid URL string.")
        trimmed = raw_value.strip()
        if not trimmed or len(trimmed) > 2048:
            raise ValidationError(
                f"Custom field '{field_key}' must be a valid URL up to 2048 characters."
            )
        parsed_url = urlparse(trimmed)
        if parsed_url.scheme.lower() not in {"http", "https"} or not parsed_url.netloc:
            raise ValidationError(
                f"Custom field '{field_key}' must be an http or https URL."
            )
        return NormalizedCustomFieldValue(value_text=trimmed)

    if field_type == "email":
        if not isinstance(raw_value, str):
            raise ValidationError(f"Custom field '{field_key}' must be an email string.")
        trimmed = raw_value.strip().lower()
        if len(trimmed) > 320 or not _EMAIL_PATTERN.fullmatch(trimmed):
            raise ValidationError(
                f"Custom field '{field_key}' must be a valid email address."
            )
        return NormalizedCustomFieldValue(value_text=trimmed)

    if field_type == "phone":
        if not isinstance(raw_value, str):
            raise ValidationError(f"Custom field '{field_key}' must be a phone string.")
        trimmed = raw_value.strip()
        digits = re.sub(r"\D", "", trimmed)
        if (
            len(trimmed) > 40
            or not _PHONE_PATTERN.fullmatch(trimmed)
            or len(digits) < 6
            or len(digits) > 20
        ):
            raise ValidationError(
                f"Custom field '{field_key}' must be a valid phone number."
            )
        return NormalizedCustomFieldValue(value_text=trimmed)

    raise ValidationError(f"Unsupported custom-field type '{field_type}'.")


def extract_custom_field_output_value(
    *,
    field_type: str,
    value_text: Optional[str],
    value_integer: Optional[int],
    value_decimal: Optional[Decimal],
    currency_code: Optional[str],
    value_boolean: Optional[bool],
    value_date: Optional[date],
    value_json: Optional[list[str]],
) -> Any:
    """Serialize typed storage columns back to JSON-safe API values."""
    if field_type in {"text", "long_text", "single_select", "url", "email", "phone"}:
        return value_text
    if field_type == "integer":
        return value_integer
    if field_type == "decimal":
        return format(value_decimal, "f") if value_decimal is not None else None
    if field_type == "currency":
        if value_decimal is None:
            return None
        return {
            "amount": format(value_decimal, "f"),
            "currency": currency_code,
        }
    if field_type == "boolean":
        return value_boolean
    if field_type == "date":
        return value_date.isoformat() if value_date is not None else None
    if field_type == "multi_select":
        return value_json if value_json is not None else []
    return None
