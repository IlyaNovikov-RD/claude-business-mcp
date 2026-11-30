"""Shared helpers: the normalized record shape and small parsing utilities."""

from __future__ import annotations

from typing import Any


def record(
    *,
    country: str,
    registry: str,
    registration_number: str,
    name: str,
    status: str,
    legal_form: str | None = None,
    vat_number: str | None = None,
    incorporation_date: str | None = None,
    dissolution_date: str | None = None,
    street: str | None = None,
    postal_code: str | None = None,
    city: str | None = None,
    full_address: str | None = None,
    industry_codes: list[str] | None = None,
    industry_description: str | None = None,
    employees: int | str | None = None,
    website: str | None = None,
    officers: list[dict[str, Any]] | None = None,
    previous_names: list[str] | None = None,
    source_url: str,
    raw: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build one output row. Every registry maps into exactly this shape."""
    if not full_address:
        parts = [p for p in (street, " ".join(x for x in (postal_code, city) if x)) if p]
        full_address = ", ".join(parts) or None
    return {
        "country": country,
        "registry": registry,
        "registrationNumber": registration_number,
        "vatNumber": vat_number,
        "name": name,
        "legalForm": legal_form,
        "status": status,
        "incorporationDate": incorporation_date,
        "dissolutionDate": dissolution_date,
        "address": {
            "street": street,
            "postalCode": postal_code,
            "city": city,
            "country": country,
            "full": full_address,
        },
        "industryCodes": industry_codes or [],
        "industryDescription": industry_description,
        "employees": employees,
        "website": website,
        "officers": officers or [],
        "previousNames": previous_names or [],
        "sourceUrl": source_url,
        "raw": raw,
    }


def clean(value: Any) -> str | None:
    """Strip strings and turn empty values into None."""
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def digits(value: str) -> str:
    return "".join(ch for ch in value if ch.isdigit())
