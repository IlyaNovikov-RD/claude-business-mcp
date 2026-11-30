"""Norway: Enhetsregisteret (Brønnøysund Register Centre) open API.

Free, no key, open licence (NLOD). Docs: https://data.brreg.no/enhetsregisteret/api/dokumentasjon/en/index.html
"""

from __future__ import annotations

from typing import Any

import httpx

from .common import clean, digits, record

CODE = "NO"
REGISTRY = "Brønnøysund Enhetsregisteret (data.brreg.no)"
BASE = "https://data.brreg.no/enhetsregisteret/api/enheter"
PAGE_MAX = 100


def normalize(item: dict[str, Any], include_raw: bool = False) -> dict[str, Any]:
    addr = item.get("forretningsadresse") or item.get("postadresse") or {}
    orgnr = item.get("organisasjonsnummer", "")
    codes, desc = [], None
    for key in ("naeringskode1", "naeringskode2", "naeringskode3"):
        nk = item.get(key) or {}
        if nk.get("kode"):
            codes.append(nk["kode"])
            desc = desc or clean(nk.get("beskrivelse"))
    inactive = item.get("konkurs") or item.get("underAvvikling") or item.get(
        "underTvangsavviklingEllerTvangsopplosning"
    ) or item.get("slettedato")
    website = clean(item.get("hjemmeside"))
    return record(
        country=CODE,
        registry=REGISTRY,
        registration_number=orgnr,
        vat_number=f"NO{orgnr}MVA" if item.get("registrertIMvaregisteret") else None,
        name=clean(item.get("navn")) or "",
        legal_form=clean((item.get("organisasjonsform") or {}).get("beskrivelse")),
        status="inactive" if inactive else "active",
        incorporation_date=clean(item.get("stiftelsesdato"))
        or clean(item.get("registreringsdatoEnhetsregisteret")),
        dissolution_date=clean(item.get("slettedato")),
        street=clean(", ".join(addr.get("adresse") or [])),
        postal_code=clean(addr.get("postnummer")),
        city=clean(addr.get("poststed")),
        industry_codes=codes,
        industry_description=desc,
        employees=item.get("antallAnsatte"),
        website=f"https://{website}" if website and not website.startswith("http") else website,
        previous_names=[h["navn"] for h in item.get("historiskeNavn") or [] if h.get("navn")],
        source_url=f"https://virksomhet.brreg.no/nb/oppslag/enheter/{orgnr}",
        raw=item if include_raw else None,
    )


async def search(
    client: httpx.AsyncClient, query: str, limit: int, include_raw: bool = False
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    page = 0
    while len(out) < limit:
        size = min(PAGE_MAX, limit - len(out))
        resp = await client.get(BASE, params={"navn": query, "page": page, "size": size})
        resp.raise_for_status()
        data = resp.json()
        items = (data.get("_embedded") or {}).get("enheter") or []
        out.extend(normalize(i, include_raw) for i in items)
        total_pages = int((data.get("page") or {}).get("totalPages") or 0)
        if not items or page + 1 >= total_pages:
            break
        page += 1
    return out[:limit]


async def lookup(
    client: httpx.AsyncClient, number: str, include_raw: bool = False
) -> dict[str, Any] | None:
    orgnr = digits(number)
    if len(orgnr) != 9:
        return None
    resp = await client.get(f"{BASE}/{orgnr}")
    if resp.status_code in (404, 410):
        return None
    resp.raise_for_status()
    return normalize(resp.json(), include_raw)
