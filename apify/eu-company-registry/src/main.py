"""EU Company Registry Lookup: search official open company registries and return one clean schema.

Charging (pay per event): one `company` event per company record pushed to the dataset.
Nothing is charged for queries that find nothing or for failed requests.
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
from apify import Actor

from .registries import REGISTRIES

USER_AGENT = "eu-company-registry-actor/1.0 (+https://apify.com)"
MAX_PER_QUERY = 1000


def plan_tasks(actor_input: dict[str, Any]) -> tuple[list[tuple[str, str, str]], list[str]]:
    """Turn the input into (kind, country, value) tasks. Returns tasks and input warnings."""
    warnings: list[str] = []
    countries = [c.upper() for c in actor_input.get("countries") or list(REGISTRIES)]
    unknown = [c for c in countries if c not in REGISTRIES]
    if unknown:
        warnings.append(f"Unsupported countries ignored: {', '.join(unknown)}")
    countries = [c for c in countries if c in REGISTRIES]

    tasks: list[tuple[str, str, str]] = []
    for q in actor_input.get("searchTerms") or []:
        q = str(q).strip()
        if q:
            tasks.extend(("search", c, q) for c in countries)

    for entry in actor_input.get("registrationNumbers") or []:
        entry = str(entry).strip()
        if not entry:
            continue
        # "NO:923609016" pins a country; a bare number is tried in every selected country.
        if ":" in entry and entry.split(":", 1)[0].upper() in REGISTRIES:
            c, num = entry.split(":", 1)
            tasks.append(("lookup", c.upper(), num.strip()))
        else:
            tasks.extend(("lookup", c, entry) for c in countries)
    return tasks, warnings


async def run_task(
    client: httpx.AsyncClient,
    kind: str,
    country: str,
    value: str,
    limit: int,
    include_raw: bool,
) -> list[dict[str, Any]]:
    reg = REGISTRIES[country]
    if kind == "search":
        return await reg.search(client, value, limit, include_raw)
    found = await reg.lookup(client, value, include_raw)
    return [found] if found else []


async def main() -> None:
    async with Actor:
        actor_input = await Actor.get_input() or {}
        limit = max(1, min(int(actor_input.get("maxResultsPerQuery") or 20), MAX_PER_QUERY))
        active_only = bool(actor_input.get("activeOnly", False))
        include_raw = bool(actor_input.get("includeRawData", False))

        tasks, warnings = plan_tasks(actor_input)
        for w in warnings:
            Actor.log.warning(w)
        if not tasks:
            await Actor.fail(status_message="Add at least one search term or registration number.")
            return

        pushed = 0
        failed = 0
        seen: set[tuple[str, str]] = set()
        async with httpx.AsyncClient(
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            timeout=30,
            follow_redirects=True,
        ) as client:
            for kind, country, value in tasks:
                try:
                    rows = await _with_retries(run_task, client, kind, country, value, limit, include_raw)
                except Exception as exc:  # one registry failing must not stop the others
                    failed += 1
                    Actor.log.error(f"{country} {kind} '{value}' failed: {exc}")
                    continue
                for row in rows:
                    key = (row["country"], row["registrationNumber"])
                    if key in seen or (active_only and row["status"] != "active"):
                        continue
                    seen.add(key)
                    row["query"] = value
                    result = await Actor.push_data(row, charged_event_name="company")
                    pushed += 1
                    if result and result.event_charge_limit_reached:
                        await Actor.set_status_message(
                            f"Stopped at your spending limit after {pushed} companies."
                        )
                        return
                Actor.log.info(f"{country} {kind} '{value}': {len(rows)} found")

        if failed and not pushed:
            await Actor.fail(status_message=f"All {failed} registry requests failed; see the log.")
            return
        msg = f"Done: {pushed} companies"
        if failed:
            msg += f", {failed} registry requests failed (see log, not charged)"
        await Actor.set_status_message(msg)


async def _with_retries(fn, *args, attempts: int = 3):
    for i in range(attempts):
        try:
            return await fn(*args)
        except (httpx.TransportError, httpx.HTTPStatusError) as exc:
            status = getattr(getattr(exc, "response", None), "status_code", 0)
            if i == attempts - 1 or (status and status < 500 and status != 429):
                raise
            await asyncio.sleep(2 ** i)
    return []
