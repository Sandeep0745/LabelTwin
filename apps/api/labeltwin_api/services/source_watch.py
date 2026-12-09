"""Regulation watch (FR-77, ADR-046): the source re-check, run by a timer instead of a click.

While the API runs, a background thread checks every REGULATION_WATCH_MINUTES (the time of the last
check is in the database, so a restart does not skip or repeat one). With REGULATION_FETCH_ENABLED
it first asks eCFR and the EU Publications Office for a newer text and saves it as a new version;
otherwise it compares the versions already saved. A cited clause that changed raises ONE alert per
text, naming the clauses, rules and labels. An RA acknowledges it with a reason.

It changes no rule and no label: a rule fix goes through a governed change. Alerts from SIMULATED
versions (demo text, not law) say so.
"""

import logging
import secrets
import threading
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from labeltwin.domain.hashing import content_hash
from labeltwin.rules.loader import Dataset
from labeltwin.rules.source_recheck import Snapshot
from labeltwin_api import source_fetch
from labeltwin_api.config import Settings
from labeltwin_api.db import models as m
from labeltwin_api.services import ledger, source_recheck
from labeltwin_api.services.base_state import aware
from labeltwin_api.services.workflow import WorkflowError

log = logging.getLogger("labeltwin.watch")
TICK_SECONDS = 30
NOTICE = (
    "A timer in the API checks the saved official texts while the app is running; nobody has to "
    "click. Only the clauses saved for our rules are compared. An alert asks a person to review "
    "the rules it names: nothing is changed automatically. SIMULATED versions are demo text "
    "written for this prototype, not law."
)


def _newest_text(ds: Dataset, source: str) -> Snapshot:
    official = [v for v in source_recheck._versions(ds, source) if v.provenance != "SIMULATED"]
    return official[-1] if official else source_recheck._cited(ds, source)


def fetch_new(ds: Dataset, get: source_fetch.Fetcher, now: datetime) -> dict[str, str]:
    """Asks the official sites. Saves a version only if the text differs from the newest saved one.
    One site failing is recorded and does not stop the other."""

    def mdr() -> dict[str, Any]:
        celex = source_fetch.latest_mdr_celex(get, now.date().isoformat())
        return source_fetch.fetch_mdr(get, celex)

    jobs: dict[str, Callable[[], dict[str, Any]]] = {
        "ecfr-21-801": lambda: source_fetch.fetch_ecfr(get, source_fetch.latest_ecfr_date(get)),
        "eu-mdr-2017-745": mdr,
    }
    folder: Path = ds.root / "sources"
    out: dict[str, str] = {}
    for source, job in jobs.items():
        if not (folder / f"{source}.json").is_file():
            continue
        try:
            doc = job()
            newest = _newest_text(ds, source)
            if content_hash(doc["excerpts"]) == newest.recorded_sha256:
                out[source] = f"asked: same text as of {doc['as_of']}"
            else:
                path, _ = source_fetch.save_version(folder, source, doc)
                out[source] = f"asked: new text saved as {path.name}"
        except (source_fetch.FetchError, OSError, ValueError, KeyError, WorkflowError) as exc:
            out[source] = f"NOT CHECKED ONLINE: {type(exc).__name__}: {str(exc)[:200]}"
    return out


def check(
    session: Session,
    ds: Dataset,
    now: datetime,
    get: source_fetch.Fetcher | None = None,
) -> m.WatchRun:
    """One scheduled check of every saved source. `get` is the network; None = saved files only."""
    asked = fetch_new(ds, get, now) if get else {}
    results: list[dict[str, Any]] = []
    alerts: list[m.SourceAlert] = []
    known = set(
        session.execute(
            select(m.SourceAlert.source, m.SourceAlert.cited_sha256, m.SourceAlert.compared_sha256)
        ).tuples()
    )
    for path in sorted((ds.root / "sources").glob("*.json")):
        source = path.stem
        row: dict[str, Any] = {"source": source, "online": asked.get(source, "not asked")}
        try:
            versions = source_recheck._versions(ds, source)
            # The newest official text and the newest demo text: one never hides the other.
            newest = {v.provenance == "SIMULATED": v.name for v in versions}
            row["compared"] = []
            for name in newest.values():
                report, found = source_recheck.compare(session, ds, source, name)
                row["compared"].append({"version": name, "verdict": report.verdict})
                cited_sha, sha = report.cited.recorded_sha256, report.compared.recorded_sha256
                if report.verdict == "NO_CITED_CHANGE" or (source, cited_sha, sha) in known:
                    continue
                alerts.append(
                    m.SourceAlert(
                        id=f"alert-{secrets.token_hex(6)}",
                        source=source,
                        version=name,
                        provenance=report.compared.provenance,
                        verdict=report.verdict,
                        cited_sha256=cited_sha,
                        compared_sha256=sha,
                        clauses_json=sorted(
                            {c for r in found["rules_to_review"] for c in r["clauses"]}
                        ),
                        rules_json=[r["rule"] for r in found["rules_to_review"]],
                        labels_json=[a["variant_id"] for a in found["affected_labels"]],
                        raised_at=now,
                    )
                )
        except WorkflowError as exc:  # a damaged file must not hide the other sources
            row["problem"] = exc.message
        results.append(row)
    run = m.WatchRun(
        id=f"watch-{secrets.token_hex(6)}",
        started_at=now,
        online=get is not None,
        results_json=results,
        alerts_raised=len(alerts),
    )
    session.add_all([run, *alerts])
    ledger.append(
        session,
        "source-watch",
        None,  # the timer, not a person
        "SOURCES_CHECKED",
        {"run_id": run.id, "trigger": "SCHEDULE", "online": run.online, "results": results},
    )
    for a in alerts:
        ledger.append(
            session,
            f"source-alert:{a.id}",
            None,
            "SOURCE_ALERT_RAISED",
            {
                "source": a.source,
                "version": a.version,
                "provenance": a.provenance,
                "verdict": a.verdict,
                "clauses": a.clauses_json,
                "rules": a.rules_json,
                "labels": a.labels_json,
            },
        )
    session.commit()
    return run


def _last(session: Session) -> m.WatchRun | None:
    return session.scalars(select(m.WatchRun).order_by(m.WatchRun.started_at.desc())).first()


def next_due(session: Session, settings: Settings) -> datetime | None:
    """None = never (the watch is off). A time in the past = at the next tick."""
    if settings.regulation_watch_minutes <= 0:
        return None
    last = _last(session)
    if last is None:
        return datetime.min.replace(tzinfo=UTC)
    return aware(last.started_at) + timedelta(minutes=settings.regulation_watch_minutes)


def tick(
    factory: sessionmaker[Session],
    dataset: Callable[[Session], Dataset],
    settings: Settings,
    now: datetime,
    get: source_fetch.Fetcher = source_fetch.http_get,
) -> bool:
    """What the timer does: a check if one is due. The network only if it is switched on."""
    with factory() as session:
        due = next_due(session, settings)
        if due is None or now < due:
            return False
        online = get if settings.regulation_fetch_enabled else None
        check(session, dataset(session), now, online)
        return True


class Watch:
    """The background timer, started and stopped with the API."""

    def __init__(
        self,
        factory: sessionmaker[Session],
        dataset: Callable[[Session], Dataset],
        settings: Settings,
        tick_seconds: float = TICK_SECONDS,
    ) -> None:
        self._args = (factory, dataset, settings)
        self._tick_seconds = tick_seconds
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, name="regulation-watch", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=5)

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                tick(*self._args, datetime.now(UTC))
            except Exception:  # a locked or unmigrated database: the next tick tries again
                log.exception("regulation watch: this check failed and is tried again")
            self._stop.wait(self._tick_seconds)


# ---- what the screen shows ----


def _alert(session: Session, a: m.SourceAlert) -> dict[str, Any]:
    who = session.get(m.User, a.acknowledged_by) if a.acknowledged_by else None
    return {
        "id": a.id,
        "source": a.source,
        "version": a.version,
        "provenance": a.provenance,
        "verdict": a.verdict,
        "clauses": a.clauses_json,
        "rules": a.rules_json,
        "labels": a.labels_json,
        "raised_at": aware(a.raised_at).isoformat(),
        "acknowledged_by": who.display_name if who else a.acknowledged_by,
        "acknowledged_at": aware(a.acknowledged_at).isoformat() if a.acknowledged_at else None,
        "reason": a.reason,
    }


def view(session: Session, settings: Settings) -> dict[str, Any]:
    last, due = _last(session), next_due(session, settings)
    alerts = session.scalars(
        select(m.SourceAlert).order_by(m.SourceAlert.raised_at.desc(), m.SourceAlert.source)
    ).all()
    return {
        "on": due is not None,
        "every_minutes": settings.regulation_watch_minutes,
        "online": settings.regulation_fetch_enabled,
        "last_check": (
            {
                "at": aware(last.started_at).isoformat(),
                "online": last.online,
                "results": last.results_json,
            }
            if last
            else None
        ),
        "next_check": due.isoformat() if due and last else None,
        "alerts": [_alert(session, a) for a in alerts],
        "open_alerts": sum(a.acknowledged_at is None for a in alerts),
        "notice": NOTICE,
    }


def acknowledge(session: Session, user: m.User, alert_id: str, reason: str) -> dict[str, Any]:
    a = session.get(m.SourceAlert, alert_id)
    if a is None:
        raise WorkflowError(404, "NOT_FOUND", f"alert {alert_id!r} not found")
    if a.acknowledged_at is not None:
        raise WorkflowError(409, "ALREADY_ACKNOWLEDGED", "this alert was already acknowledged")
    a.acknowledged_by, a.acknowledged_at, a.reason = user.id, datetime.now(UTC), reason
    ledger.append(
        session,
        f"source-alert:{a.id}",
        user.id,
        "SOURCE_ALERT_ACKNOWLEDGED",
        {"reason": reason, "rules": a.rules_json},
    )
    session.commit()
    return _alert(session, a)
