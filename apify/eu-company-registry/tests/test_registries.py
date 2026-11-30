import httpx
import pytest

from conftest import fixture
from src.main import plan_tasks
from src.registries import REGISTRIES, cz, fi, fr, no

EXPECTED_KEYS = {
    "country", "registry", "registrationNumber", "vatNumber", "name", "legalForm", "status",
    "incorporationDate", "dissolutionDate", "address", "industryCodes", "industryDescription",
    "employees", "website", "officers", "previousNames", "sourceUrl", "raw",
}


def client_for(routes):
    """routes: list of (predicate(request) -> bool, json_body, status)."""

    def handler(request: httpx.Request) -> httpx.Response:
        for pred, body, status in routes:
            if pred(request):
                return httpx.Response(status, json=body)
        return httpx.Response(404, json={})

    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


@pytest.mark.asyncio
async def test_france_search_normalizes():
    async with client_for([(lambda r: "recherche-entreprises" in str(r.url), fixture("fr_search.json"), 200)]) as c:
        rows = await fr.search(c, "michelin", 5)
    assert len(rows) == 1
    r = rows[0]
    assert set(r) == EXPECTED_KEYS
    assert r["registrationNumber"] == "424622884"
    assert r["vatNumber"] == "FR" + f"{(12 + 3 * (424622884 % 97)) % 97:02d}" + "424622884"
    assert r["status"] == "active"
    assert r["officers"] == [{"name": "DENIS MICHELIN", "role": "Gérant"}]
    assert r["address"]["postalCode"] == "74540"
    assert r["raw"] is None


@pytest.mark.asyncio
async def test_france_lookup_matches_exact_siren():
    async with client_for([(lambda r: True, fixture("fr_search.json"), 200)]) as c:
        assert (await fr.lookup(c, "424 622 884"))["name"] == "MICHELIN"
        assert await fr.lookup(c, "123456789") is None
        assert await fr.lookup(c, "12") is None


@pytest.mark.asyncio
async def test_norway_search_and_lookup():
    body = fixture("no_search.json")
    detail = body["_embedded"]["enheter"][0]
    async with client_for([
        (lambda r: r.url.path.endswith("/923609016"), detail, 200),
        (lambda r: r.url.path.endswith("/enheter"), body, 200),
    ]) as c:
        rows = await no.search(c, "equinor", 10)
        one = await no.lookup(c, "923 609 016")
        missing = await no.lookup(c, "999999999")
    assert rows[0]["vatNumber"] == "NO923609016MVA"
    assert rows[0]["industryCodes"] == ["06.100", "06.200"]
    assert rows[0]["website"] == "https://www.equinor.com"
    assert rows[0]["previousNames"] == ["STATOIL ASA"]
    assert one["employees"] == 21182
    assert missing is None


@pytest.mark.asyncio
async def test_finland_picks_current_name_and_status():
    async with client_for([(lambda r: True, fixture("fi_search.json"), 200)]) as c:
        rows = await fi.search(c, "nokia", 10)
        one = await fi.lookup(c, "01940993")
    r = rows[0]
    assert r["registrationNumber"] == "0194099-3"
    assert r["vatNumber"] == "FI01940993"
    assert r["status"] == "inactive"  # endDate is set
    assert r["legalForm"] == "Limited company"
    assert r["address"]["city"] == "HELSINKI"
    assert r["industryDescription"] == "Physiotherapy activities"
    assert one["registrationNumber"] == "0194099-3"


@pytest.mark.asyncio
async def test_czech_search_and_lookup():
    detail = fixture("cz_detail.json")
    async with client_for([
        (lambda r: r.method == "POST", {"pocetCelkem": 1, "ekonomickeSubjekty": [detail]}, 200),
        (lambda r: r.url.path.endswith("/45274649"), detail, 200),
    ]) as c:
        rows = await cz.search(c, "ČEZ", 5)
        one = await cz.lookup(c, "45274649")
    assert rows[0]["address"]["street"] == "Duhová 1444/2"
    assert rows[0]["address"]["postalCode"] == "14000"
    assert one["vatNumber"] == "CZ45274649"
    assert one["status"] == "active"


def test_plan_tasks():
    tasks, warnings = plan_tasks(
        {"searchTerms": ["acme", " "], "registrationNumbers": ["NO:923609016", "123"], "countries": ["no", "fr", "XX"]}
    )
    assert ("search", "NO", "acme") in tasks and ("search", "FR", "acme") in tasks
    assert ("lookup", "NO", "923609016") in tasks
    assert ("lookup", "FR", "123") in tasks and ("lookup", "NO", "123") in tasks
    assert len(tasks) == 5
    assert warnings and "XX" in warnings[0]


def test_all_countries_registered():
    assert set(REGISTRIES) == {"FR", "NO", "FI", "CZ"}
