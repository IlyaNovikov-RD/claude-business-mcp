"""France: Recherche d'entreprises API (api.gouv.fr), open data from INSEE Sirene and RNE.

Free, no key, documented limit of 7 requests per second.
Docs: https://recherche-entreprises.api.gouv.fr/docs/
"""

from __future__ import annotations

from typing import Any

import httpx

from .common import clean, digits, record

CODE = "FR"
REGISTRY = "INSEE Sirene / RNE (recherche-entreprises.api.gouv.fr)"
BASE = "https://recherche-entreprises.api.gouv.fr/search"
PER_PAGE_MAX = 25


def _vat_from_siren(siren: str) -> str | None:
    if len(siren) != 9 or not siren.isdigit():
        return None
    key = (12 + 3 * (int(siren) % 97)) % 97
    return f"FR{key:02d}{siren}"


def normalize(item: dict[str, Any], include_raw: bool = False) -> dict[str, Any]:
    siege = item.get("siege") or {}
    siren = item.get("siren", "")
    officers = []
    for d in item.get("dirigeants") or []:
        if d.get("type_dirigeant") == "personne morale":
            name = clean(d.get("denomination"))
        else:
            name = clean(" ".join(x for x in (d.get("prenoms"), d.get("nom")) if x))
        if name:
            officers.append({"name": name, "role": clean(d.get("qualite"))})
    code = clean(item.get("activite_principale"))
    return record(
        country=CODE,
        registry=REGISTRY,
        registration_number=siren,
        vat_number=_vat_from_siren(siren),
        name=clean(item.get("nom_raison_sociale")) or clean(item.get("nom_complet")) or "",
        legal_form=clean(item.get("nature_juridique")),
        status="active" if item.get("etat_administratif") == "A" else "inactive",
        incorporation_date=clean(item.get("date_creation")),
        dissolution_date=clean(item.get("date_fermeture")),
        street=clean(
            " ".join(
                x
                for x in (siege.get("numero_voie"), siege.get("type_voie"), siege.get("libelle_voie"))
                if x
            )
        ),
        postal_code=clean(siege.get("code_postal")),
        city=clean(siege.get("libelle_commune")),
        full_address=clean(siege.get("adresse")),
        industry_codes=[code] if code else [],
        employees=clean(item.get("tranche_effectif_salarie")),
        officers=officers,
        source_url=f"https://annuaire-entreprises.data.gouv.fr/entreprise/{siren}",
        raw=item if include_raw else None,
    )


async def search(
    client: httpx.AsyncClient, query: str, limit: int, include_raw: bool = False
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    page = 1
    while len(out) < limit:
        per_page = min(PER_PAGE_MAX, limit - len(out))
        resp = await client.get(BASE, params={"q": query, "page": page, "per_page": per_page})
        resp.raise_for_status()
        data = resp.json()
        results = data.get("results") or []
        out.extend(normalize(r, include_raw) for r in results)
        if not results or page >= int(data.get("total_pages") or 1):
            break
        page += 1
    return out[:limit]


async def lookup(
    client: httpx.AsyncClient, number: str, include_raw: bool = False
) -> dict[str, Any] | None:
    siren = digits(number)[:9]
    if len(siren) != 9:
        return None
    resp = await client.get(BASE, params={"q": siren, "page": 1, "per_page": 5})
    resp.raise_for_status()
    for r in resp.json().get("results") or []:
        if r.get("siren") == siren:
            return normalize(r, include_raw)
    return None
