"""CA-2 da FT-005: as consultas de docs/architecture/STATISTICS.md dão os números da API.

O teste lê os blocos SQL do próprio documento; se a regra do código mudar sem o documento,
ou o contrário, ele falha.
"""

import re
from datetime import timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import text

from app.modules.stats.schemas import STATS_TIMEZONE
from app.modules.stats.service import bucket_kind
from tests.integration import test_stats
from tests.integration.conftest import requires_database
from tests.integration.test_auth_api import DEVICE
from tests.integration.test_stats import END, NOW, START, at, stats

pytestmark = requires_database
env = test_stats.env
history = test_stats.history

DOC = Path(__file__).resolve().parents[3] / "docs" / "architecture" / "STATISTICS.md"


def documented_queries() -> dict[str, str]:
    blocks = re.findall(r"```sql\n(.*?)```", DOC.read_text(encoding="utf-8"), re.S)
    queries = {}
    for block in blocks:
        name = re.match(r"-- name: (\w+)\n", block)
        assert name, f"bloco SQL sem '-- name:' em STATISTICS.md:\n{block}"
        queries[name.group(1)] = block
    return queries


QUERIES = documented_queries()


def test_document_has_one_query_per_number() -> None:
    assert set(QUERIES) == {"totals", "hidden_test_triggers", "by_zone", "series", "offline_s",
                            "degraded_s", "fault_s"}


async def documented(session, *, zone, start, end, include_test, now) -> dict:
    params = {"device": DEVICE, "zone": zone, "start": start, "end": end,
              "include_test": include_test, "horizon": min(end, now),
              "bucket": bucket_kind(start, end)}

    async def run(name: str, **extra):
        return (await session.execute(text(QUERIES[name]), params | extra)).mappings().all()

    totals = (await run("totals"))[0]
    by_zone = []
    for row in await run("by_zone"):
        fault = (await run("fault_s", z=row["zone"]))[0]["fault_s"]
        by_zone.append((row["zone"], row["triggers"], row["degraded_triggers"], int(fault)))
    ranked = sorted((z for z in by_zone if z[1]), key=lambda z: (-z[1], z[0]))
    return {
        "triggers": totals["triggers"], "degraded_triggers": totals["degraded_triggers"],
        "hidden_test_triggers": (await run("hidden_test_triggers"))[0]["hidden_test_triggers"],
        "by_zone": by_zone, "top_zones": [z[0] for z in ranked],
        "series": [(r["bucket"], r["triggers"], r["degraded_triggers"])
                   for r in await run("series")],
        "offline_s": int((await run("offline_s"))[0]["offline_s"]),
        "degraded_s": int((await run("degraded_s"))[0]["degraded_s"]),
    }


def from_api(result) -> dict:
    tz = ZoneInfo(STATS_TIMEZONE)
    return {
        "triggers": result.triggers, "degraded_triggers": result.degraded_triggers,
        "hidden_test_triggers": result.hidden_test_triggers,
        "by_zone": [(z.zone, z.triggers, z.degraded_triggers, z.fault_s) for z in result.by_zone],
        "top_zones": result.top_zones,
        "series": [(b.start.astimezone(tz).replace(tzinfo=None), b.triggers, b.degraded_triggers)
                   for b in result.series],
        "offline_s": result.offline_s, "degraded_s": result.degraded_s,
    }


SCENARIOS = {
    "todas as zonas, sem testes": {},
    "todas as zonas, com testes": {"include_test": True},
    "zona 1, sem testes (incidente de teste oculto)": {"zone": 1},
    "zona 2, sem testes (nenhum oculto)": {"zone": 2},
    "zona 1, com testes": {"zone": 1, "include_test": True},
    "só incidente de teste, por hora": {"start": at(26.5), "end": at(28)},
    "período sem incidentes": {"start": START - timedelta(days=30),
                               "end": START - timedelta(days=20)},
    "por dia, fim no futuro": {"end": START + timedelta(days=3), "now": at(29)},
    "começo fora da hora cheia": {"start": at(0.5), "end": at(30.25)},
}


@pytest.mark.parametrize("overrides", SCENARIOS.values(), ids=SCENARIOS.keys())
async def test_documented_sql_matches_the_api(history, overrides) -> None:
    args = {"zone": None, "start": START, "end": END, "include_test": False, "now": NOW} \
        | overrides
    api = from_api(await stats(history, **args))
    async with history() as session:
        sql = await documented(session, **args)
    assert sql == api


async def test_documented_sql_matches_mixed_test_and_real_reports(env, monkeypatch) -> None:
    await test_stats.record_reports(env["factory"], monkeypatch, test_stats.MIXED_REPORTS)
    for include_test in (False, True):
        args = {"zone": None, "start": START, "end": START + timedelta(minutes=50),
                "include_test": include_test, "now": NOW}
        api = from_api(await stats(env["factory"], **args))
        async with env["factory"]() as session:
            assert await documented(session, **args) == api

