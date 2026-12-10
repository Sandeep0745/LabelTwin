"""FR-77 (ADR-046): the official sources are checked on a timer, without a click, and a changed
clause raises one alert that names its rules and labels. Fake network only."""

import dataclasses
import json
import shutil
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import select

from labeltwin.rules.loader import DATA_DIR, Dataset
from labeltwin_api.config import Settings
from labeltwin_api.db import models as m
from labeltwin_api.services import ledger, source_watch
from labeltwin_api.source_fetch import FetchError, latest_mdr_celex
from tests.integration.conftest import Env

BASE = "/api/v1/regulatory-sources"
NOW = datetime(2026, 12, 8, 9, 0, tzinfo=UTC)
DAILY = Settings(app_env="test", regulation_watch_minutes=1440)
ONLINE = Settings(app_env="test", regulation_watch_minutes=1440, regulation_fetch_enabled=True)


@pytest.fixture
def own(base_ds: Dataset, tmp_path: Path) -> Dataset:
    """The dataset with its own copy of the files: a fetch may save a version there."""
    root = tmp_path / "data"
    shutil.copytree(DATA_DIR, root)
    return dataclasses.replace(base_ds, root=root)


def no_network(url: str, headers: dict[str, str]) -> bytes:
    raise AssertionError(f"network used: {url}")


def official(ds: Dataset, change: bool) -> Any:
    """Answers as eCFR does, with the cited text or one changed clause. The EU site is down."""
    doc = json.loads((ds.root / "sources/ecfr-21-801.json").read_text("utf-8"))
    texts = dict(doc["excerpts"])
    if change:
        texts["801.109"] += " The label must also say something new."

    def get(url: str, headers: dict[str, str]) -> bytes:
        if "publications.europa.eu" in url:
            raise OSError("site is down")
        if url.endswith("/titles.json"):
            return b'{"titles": [{"number": 21, "up_to_date_as_of": "2026-12-07"}]}'
        return f"<P>{texts[url.rsplit('section=', 1)[1]]}</P>".encode()

    return get


def tick(e: Env, ds: Dataset, cfg: Settings, now: datetime, get: Any = no_network) -> bool:
    return source_watch.tick(e.factory, lambda _: ds, cfg, now, get)


def watch(e: Env) -> dict[str, Any]:
    return dict(e.c.get(f"{BASE}/watch").json())


def by_source(w: dict[str, Any], source: str) -> dict[str, Any]:
    (a,) = [x for x in w["alerts"] if x["source"] == source]
    return dict(a)


def test_the_timer_checks_when_due_and_raises_each_alert_once(env: Env, base_ds: Dataset) -> None:
    assert env.c.get(f"{BASE}/watch").status_code == 401
    env.as_user("engineer")
    assert not tick(env, base_ds, Settings(app_env="test", regulation_watch_minutes=0), NOW)
    assert tick(env, base_ds, DAILY, NOW)  # online check is off: no_network would fail the test
    assert not tick(env, base_ds, DAILY, NOW + timedelta(hours=23))
    assert tick(env, base_ds, DAILY, NOW + timedelta(hours=24))

    w = watch(env)
    assert len(w["alerts"]) == 2  # after two checks: one alert per changed text
    demo, real = (by_source(w, s) for s in ("ecfr-21-801", "eu-mdr-2017-745"))
    # A real one: the consolidated MDR corrects a cross-reference in the clause our rules cite.
    assert (real["provenance"], real["clauses"]) == ("PUBLIC_FETCHED", ["Annex I 23.2"])
    assert "EU-STERILE-INDICATION@1.0" in real["rules"]
    assert real["labels"] and all(":EU-" in v for v in real["labels"])
    a = demo
    assert a["provenance"] == "SIMULATED"
    assert a["clauses"] == ["801.109"] and a["rules"] == ["US-METHOD-OF-USE@1.0", "US-RX-ONLY@1.0"]
    assert a["labels"] and all(":US-" in v for v in a["labels"])
    ecfr = next(r for r in w["last_check"]["results"] if r["source"] == "ecfr-21-801")
    # the demo text does not hide the official one
    assert {c["version"]: c["verdict"] for c in ecfr["compared"]} == {
        "2026-12-03-FETCHED.json": "NO_CITED_CHANGE",
        "2026-12-05-SIMULATED.json": "REVIEW_REQUIRED",
    }
    with env.db() as s:
        rows = s.execute(select(m.AuditEvent.event_type, m.AuditEvent.actor_id)).tuples().all()
        assert rows.count(("SOURCES_CHECKED", None)) == 2  # the timer, not a person
        assert rows.count(("SOURCE_ALERT_RAISED", None)) == 2
        assert ledger.verify(s).ok


def test_a_new_official_text_is_fetched_saved_and_raises_an_alert(env: Env, own: Dataset) -> None:
    env.as_user("ra")
    cited = own.root / "sources/ecfr-21-801.json"
    before = cited.read_bytes()
    versions = own.root / "sources/versions/ecfr-21-801"

    tick(env, own, ONLINE, NOW, official(own, change=False))
    assert not (versions / "2026-12-07-FETCHED.json").exists()  # same text: no new file
    results = {r["source"]: r["online"] for r in watch(env)["last_check"]["results"]}
    assert results["ecfr-21-801"] == "asked: same text as of 2026-12-07"
    assert results["eu-mdr-2017-745"].startswith("NOT CHECKED ONLINE: OSError")

    tick(env, own, ONLINE, NOW + timedelta(days=1), official(own, change=True))
    assert (versions / "2026-12-07-FETCHED.json").is_file() and cited.read_bytes() == before
    ecfr = [x for x in watch(env)["alerts"] if x["source"] == "ecfr-21-801"]
    (a,) = [x for x in ecfr if x["provenance"] == "PUBLIC_FETCHED"]
    assert (
        a["clauses"] == ["801.109"]
        and a["rules"] == ["US-METHOD-OF-USE@1.0", "US-RX-ONLY@1.0"]
        and a["labels"]
    )


def test_only_an_ra_acknowledges_and_once(env: Env, base_ds: Dataset) -> None:
    tick(env, base_ds, DAILY, NOW)
    env.as_user("engineer")
    a = by_source(watch(env), "ecfr-21-801")
    url, body = f"{BASE}/alerts/{a['id']}/acknowledge", {"reason": "rule review started"}
    assert env.c.post(url, json=body).status_code == 403
    env.as_user("ra")
    assert watch(env)["open_alerts"] == 2
    assert env.c.post(url, json={"reason": ""}).status_code == 422
    assert env.c.post(url, json=body).json()["reason"] == "rule review started"
    assert env.c.post(url, json=body).status_code == 409
    tick(env, base_ds, DAILY, NOW + timedelta(days=2))
    assert (
        watch(env)["open_alerts"] == 1
    )  # only the other one: the same text does not raise it again


def test_a_damaged_file_does_not_stop_the_other_sources(env: Env, own: Dataset) -> None:
    (own.root / "sources/versions/eu-mdr-2017-745/2026-01-01-FETCHED.json").write_text("{", "utf-8")
    tick(env, own, DAILY, NOW)
    env.as_user("ra")
    w = watch(env)
    assert w["open_alerts"] == 1
    assert [r["source"] for r in w["last_check"]["results"] if "problem" in r] == [
        "eu-mdr-2017-745"
    ]


def test_the_background_thread_runs_without_a_request(env: Env, base_ds: Dataset) -> None:
    calls = []

    def dataset(_: Any) -> Dataset:
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("database is locked")  # the timer survives it and tries again
        return base_ds

    timer = source_watch.Watch(env.factory, dataset, DAILY, tick_seconds=0.05)
    timer.start()
    try:
        until = time.monotonic() + 30
        found = False
        while not found and time.monotonic() < until:
            time.sleep(0.1)
            with env.db() as s:
                found = s.scalars(select(m.WatchRun)).first() is not None
    finally:
        timer.stop()
    assert found and len(calls) == 2


def test_the_newest_eu_version_is_taken_from_the_official_list() -> None:
    def get(url: str, headers: dict[str, str]) -> bytes:
        names = ("02017R0745-20250110", "02017R0745-20260101", "02017R0745-20270101", "32017R0745")
        rows = [{"celex": {"value": n}} for n in names]
        return json.dumps({"results": {"bindings": rows}}).encode()

    assert latest_mdr_celex(get, "2026-12-08") == "02017R0745-20260101"  # not a future one
    with pytest.raises(FetchError):
        latest_mdr_celex(get, "2024-01-01")
