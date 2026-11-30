"""Czech Republic: ARES REST API (Ministry of Finance), all public registers in one place.

Free, no key. Docs: https://ares.gov.cz/swagger-ui/
"""

from __future__ import annotations

from typing import Any

import httpx

from .common import clean, digits, record

CODE = "CZ"
REGISTRY = "ARES (ares.gov.cz)"
BASE = "https://ares.gov.cz/ekonomicke-subjekty-v-be/rest/ekonomicke-subjekty"
PAGE_MAX = 100


def normalize(item: dict[str, Any], include_raw: bool = False) -> dict[str, Any]:
    sidlo = item.get("sidlo") or {}
    ico = item.get("ico", "")
    street = None
    if sidlo.get("nazevUlice") or sidlo.get("cisloDomovni"):
        num = str(sidlo.get("cisloDomovni") or "")
        if sidlo.get("cisloOrientacni"):
            num = f"{num}/{sidlo['cisloOrientacni']}"
        street = clean(" ".join(x for x in (sidlo.get("nazevUlice") or sidlo.get("nazevCastiObce"), num) if x))
    psc = sidlo.get("psc")
    regs = item.get("seznamRegistraci") or {}
    active = regs.get("stavZdrojeRes") == "AKTIVNI" or regs.get("stavZdrojeVr") == "AKTIVNI"
    if item.get("datumZaniku"):
        active = False
    codes = item.get("czNace") or item.get("czNace2008") or []
    return record(
        country=CODE,
        registry=REGISTRY,
        registration_number=ico,
        vat_number=clean(item.get("dic")),
        name=clean(item.get("obchodniJmeno")) or "",
        legal_form=clean(item.get("pravniForma")),
        status="active" if active else "inactive",
        incorporation_date=clean(item.get("datumVzniku")),
        dissolution_date=clean(item.get("datumZaniku")),
        street=street,
        postal_code=str(psc) if psc else None,
        city=clean(sidlo.get("nazevObce")),
        full_address=clean(sidlo.get("textovaAdresa")),
        industry_codes=[str(c) for c in codes],
        source_url=f"https://ares.gov.cz/ekonomicke-subjekty?ico={ico}",
        raw=item if include_raw else None,
    )


async def search(
    client: httpx.AsyncClient, query: str, limit: int, include_raw: bool = False
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    start = 0
    while len(out) < limit:
        count = min(PAGE_MAX, limit - len(out))
        resp = await client.post(
            f"{BASE}/vyhledat", json={"obchodniJmeno": query, "start": start, "pocet": count}
        )
        if resp.status_code == 404:
            break
        resp.raise_for_status()
        data = resp.json()
        items = data.get("ekonomickeSubjekty") or []
        out.extend(normalize(i, include_raw) for i in items)
        start += len(items)
        if not items or start >= int(data.get("pocetCelkem") or 0):
            break
    return out[:limit]


async def lookup(
    client: httpx.AsyncClient, number: str, include_raw: bool = False
) -> dict[str, Any] | None:
    ico = digits(number).zfill(8)
    if len(ico) != 8:
        return None
    resp = await client.get(f"{BASE}/{ico}")
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    return normalize(resp.json(), include_raw)
