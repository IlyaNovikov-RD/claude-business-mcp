"""Official open company registries, one module per country.

Every module exposes:
    CODE: ISO country code
    REGISTRY: human-readable registry name
    async def search(client, query, limit) -> list[dict]   # normalized records
    async def lookup(client, number) -> dict | None        # normalized record
"""

from . import cz, fi, fr, no

REGISTRIES = {m.CODE: m for m in (fr, no, fi, cz)}

__all__ = ["REGISTRIES"]
