"""Finland: YTJ open data API v3 (Finnish Patent and Registration Office, PRH).

Free, no key, CC BY 4.0. Docs: https://avoindata.prh.fi/en/ytj/swagger-ui
"""

from __future__ import annotations

from typing import Any

import httpx

from .common import clean, record

CODE = "FI"
REGISTRY = "PRH / YTJ open data (avoindata.prh.fi)"
BASE = "https://avoindata.prh.fi/opendata-ytj-api/v3/companies"
PAGE_SIZE = 100  # fixed by the API


def _desc(items: list[dict[str, Any]] | None, lang: str = "3") -> str | None:
    """Pick the English description (languageCode 3), else the first one."""
    items = items or []
    for d in items:
        if d.get("languageCode") == lang:
            return clean(d.get("description"))
    return clean(items[0].get("description")) if items else None


def _current(entries: list[dict[str, Any]] | None) -> dict[str, Any]:
    entries = entries or []
    for e in entries:
        if not e.get("endDate"):
            return e
    return entries[0] if entries else {}


def normalize(item: dict[str, Any], include_raw: bool = False) -> dict[str, Any]:
    bid = (item.get("businessId") or {}).get("value", "")
    names = item.get("names") or []
    main_names = [n for n in names if n.get("type") == "1"] or names
    current_name = _current(main_names).get("name") or ""
    previous = [n["name"] for n in main_names if n.get("endDate") and n.get("name") != current_name]
    form = _current(item.get("companyForms"))
    addresses = item.get("addresses") or []
    addr = next((a for a in addresses if a.get("type") == 1), addresses[0] if addresses else {})
    street = clean(
        " ".join(x for x in (addr.get("street"), addr.get("buildingNumber"), addr.get("entrance")) if x)
    )
    city = None
    for po in addr.get("postOffices") or []:
        if po.get("languageCode") == "1":
            city = clean(po.get("city"))
            break
    line = item.get("mainBusinessLine") or {}
    ended = bool(item.get("endDate"))
    return record(
        country=CODE,
        registry=REGISTRY,
        registration_number=bid,
        vat_number=f"FI{bid.replace('-', '')}" if bid else None,
        name=current_name,
        legal_form=_desc(form.get("descriptions")),
        status="inactive" if ended else "active",
        incorporation_date=clean(item.get("registrationDate"))
        or clean((item.get("businessId") or {}).get("registrationDate")),
        dissolution_date=clean(item.get("endDate")),
        street=street,
        postal_code=clean(addr.get("postCode")),
        city=city,
        industry_codes=[line["type"]] if line.get("type") else [],
        industry_description=_desc(line.get("descriptions")),
        website=clean((item.get("website") or {}).get("url")) if isinstance(item.get("website"), dict) else None,
        previous_names=previous,
        source_url=f"https://tietopalvelu.ytj.fi/yritys/{bid}",
        raw=item if include_raw else None,
    )


async def search(
    client: httpx.AsyncClient, query: str, limit: int, include_raw: bool = False
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    page = 1
    while len(out) < limit:
        resp = await client.get(BASE, params={"name": query, "page": page})
        if resp.status_code == 404:
            break
        resp.raise_for_status()
        data = resp.json()
        items = data.get("companies") or []
        out.extend(normalize(i, include_raw) for i in items)
        total = int(data.get("totalResults") or 0)
        if not items or page * PAGE_SIZE >= total:
            break
        page += 1
    return out[:limit]


async def lookup(
    client: httpx.AsyncClient, number: str, include_raw: bool = False
) -> dict[str, Any] | None:
    bid = number.strip().upper().removeprefix("FI")
    if "-" not in bid and len(bid) == 8:
        bid = f"{bid[:7]}-{bid[7]}"
    resp = await client.get(BASE, params={"businessId": bid})
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    items = resp.json().get("companies") or []
    return normalize(items[0], include_raw) if items else None
