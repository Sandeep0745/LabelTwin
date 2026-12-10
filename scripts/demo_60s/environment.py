"""Isolated demo environment: two throwaway databases, two local servers, real API calls only.

Why two states? Once the radiation change is committed, the app rightly treats the same sentence as
"already so", and the recorded layout answer only matches the label before the change. So:

  BEFORE  nothing committed yet     -> live change impact, wording gate, layout design
  AFTER   the same change, carried through the real API during setup -> compare, faults, release

Everything lives in artifacts/demo_60s/ (git-ignored). labeltwin.db, .env, data/ and the committed
evidence are never written. Account passwords are random per run and exist only in memory. AI and
network requests are off: wording and layouts replay committed Gemini answers, labelled RECORDED.
"""

import json
import os
import secrets
import shutil
import subprocess
import sys
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
import yaml

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "artifacts" / "demo_60s"
STATE = WORK / "state"
WEB = STATE / "web"
SENTENCE = "All catheters are sterilised by irradiation from now on"
# The exact committed wish C2 (data/ai_corpus/everyday_v1.txt): a shorter text has no saved answer.
WISH = "I'd rather see two columns, instead of one long column that holds all the content."
LAYOUT_VARIANT = "CVC-7020-15-1L:unit:EU-de"
COMPARE_VARIANT = "CVC-7020-20-3L:unit:EU-de"  # released during setup
RELEASE_VARIANT = "CVC-7020-15-3L:unit:EU-de"  # signed during setup, released on camera
EU_FILES = (  # the four proposed rules the C2 evaluation label was drawn with
    "eu-mfr-name-address.yaml",
    "eu-authorised-rep.yaml",
    "eu-use-by-date.yaml",
    "eu-md-indication.yaml",
)
REASON = "Automated demo sign-off (test account), not a human regulatory review"
HEADLINE_RUN = "20261122-ccbe61b-20261122-heldout"
Log = Callable[[str, str], None]


class DemoError(RuntimeError):
    """A step did not give the expected result; the demo stops instead of pretending."""


@dataclass
class Server:
    name: str
    host: str  # two loopback hosts, so the two session cookies never mix
    port: int
    password: str = field(default_factory=lambda: secrets.token_urlsafe(18), repr=False)
    proc: subprocess.Popen[bytes] | None = None

    @property
    def url(self) -> str:
        return f"http://{self.host}:{self.port}"

    @property
    def home(self) -> Path:
        return STATE / self.name

    def env(self) -> dict[str, str]:
        return {
            **os.environ,
            "APP_ENV": "development",
            "DATABASE_URL": f"sqlite:///{(self.home / 'demo.db').as_posix()}",
            "ARTIFACT_DIR": str(self.home / "artifacts"),
            "WEB_DIST_DIR": str(WEB),
            "AI_REQUESTS_ENABLED": "false",
            "GEMINI_API_KEY": "",
            "REGULATION_FETCH_ENABLED": "false",
            "REGULATION_WATCH_MINUTES": "0",
            "SESSION_SECRET": secrets.token_urlsafe(32),
            "DEMO_USER_PASSWORD": self.password,
            "PYTHONIOENCODING": "utf-8",
        }

    def task(self, *args: str) -> None:
        r = subprocess.run(  # noqa: S603  (fixed argument lists)
            [sys.executable, *args], cwd=ROOT, env=self.env(), capture_output=True, check=False
        )
        if r.returncode != 0:
            tail = (r.stdout + r.stderr).decode("utf-8", "replace")[-1500:]
            raise DemoError(f"{self.name}: {' '.join(args)} failed\n{tail}")

    def start(self) -> None:
        try:
            httpx.get(f"{self.url}/health", timeout=1)
        except httpx.HTTPError:
            pass
        else:
            raise DemoError(f"{self.url} is already in use: stop the earlier demo first")
        (self.home / "artifacts" / "evaluation").mkdir(parents=True)
        # Mission Control quotes the published benchmark run: a copy, so the original stays as is.
        src = ROOT / "artifacts" / "evaluation" / HEADLINE_RUN
        shutil.copytree(src, self.home / "artifacts" / "evaluation" / HEADLINE_RUN)
        self.task("-m", "alembic", "upgrade", "head")
        self.task("scripts/seed_demo.py", "--reset")
        self.task("scripts/demo_users.py")
        log = (self.home / "server.log").open("wb")
        self.proc = subprocess.Popen(  # noqa: S603
            [sys.executable, "-m", "uvicorn", "labeltwin_api.main:app",
             "--host", self.host, "--port", str(self.port), "--log-level", "warning"],
            cwd=ROOT, env=self.env(), stdout=log, stderr=log,
        )  # fmt: skip
        for _ in range(120):
            if self.proc.poll() is not None:
                raise DemoError(f"{self.name}: server stopped, see {self.home / 'server.log'}")
            try:
                if httpx.get(f"{self.url}/health", timeout=2).status_code == 200:
                    return
            except httpx.HTTPError:
                time.sleep(0.25)
        raise DemoError(f"{self.name}: server did not become ready")

    def stop(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                self.proc.kill()


class Api:
    """One signed-in test account. Only public endpoints: no gate is skipped."""

    def __init__(self, server: Server, user: str) -> None:
        self.password = server.password
        self.c = httpx.Client(base_url=server.url, headers={"X-LabelTwin-CSRF": "1"}, timeout=180)
        self.post("/api/v1/auth/login", {"user_id": user, "password": server.password})

    def _ok(self, r: httpx.Response) -> Any:
        if r.status_code >= 400:
            # The request is not shown: a sign-in or signature body holds the password.
            raise DemoError(f"{r.request.url.path}: {r.status_code} {r.text[:400]}")
        return r.json()

    def get(self, path: str) -> Any:
        return self._ok(self.c.get(path))

    def post(self, path: str, body: Any = None) -> Any:
        key = {"Idempotency-Key": str(uuid.uuid4())}
        return self._ok(self.c.post(path, json=body, headers=key))


@dataclass
class Demo:
    before: Server = field(default_factory=lambda: Server("before", "127.0.0.1", 8160))
    after: Server = field(default_factory=lambda: Server("after", "127.0.0.2", 8161))
    ids: dict[str, str] = field(default_factory=dict)

    def stop(self) -> None:
        self.before.stop()
        self.after.stop()


def need(ok: object, what: str) -> None:
    if not ok:
        raise DemoError(f"check failed: {what}")


def _wording(eng: Api, ra: Api, lang: str, approve: bool) -> None:
    d = eng.post("/api/v1/phrase-drafts", {"phrase_key": "STERILE_R", "language": lang})
    need(d["provider_kind"] == "RECORDED", f"STERILE_R {lang}: a recorded Gemini answer")
    sha = eng.post(f"/api/v1/phrase-drafts/{d['id']}/adopt", {})["adopted_text_sha256"]
    if approve:
        body = {"reason": REASON, "text_sha256": sha}
        ra.post(f"/api/v1/phrase-drafts/{d['id']}/approve", body)


def _eu_rules() -> dict[str, Any]:
    from labeltwin.rules.schema import Rule

    rules = []
    for name in EU_FILES:
        raw = yaml.safe_load((ROOT / "data/curated_rules/proposed" / name).read_text("utf-8"))
        rules.append({"rule_file": name, "content_hash": Rule.model_validate(raw).content_hash})
    return {"type": "rules_add", "rules": rules}


def prepare_before(demo: Demo) -> None:
    s = demo.before
    eng, ra = Api(s, "engineer"), Api(s, "ra")
    _wording(eng, ra, "en", True)
    _wording(eng, ra, "de", True)
    _wording(eng, ra, "fr", False)  # left waiting for an RA: the approval gate, on camera
    rev = eng.post("/api/v1/labels/draft", {"variant_id": COMPARE_VARIANT})["revision_id"]
    pdf = eng.c.get(f"/api/v1/labels/{rev}/artwork", params={"format": "pdf"})
    need(pdf.content.startswith(b"%PDF"), "the EO artwork is a PDF")
    (STATE / "before_EO_label.pdf").write_bytes(pdf.content)
    sim = eng.post(
        "/api/v1/changes/simulate",
        {"change": _eu_rules(), "effective_at": "2026-12-07T00:00:00Z"},
    )
    demo.ids["layout_change"] = sim["change_id"]
    eng.post(f"/api/v1/changes/{sim['change_id']}/commit")  # layouts need a confirmed change
    probe = eng.post(
        "/api/v1/layout-suggestions",
        {"variant_id": LAYOUT_VARIANT, "wish": WISH, "change_id": sim["change_id"]},
    )
    kinds = [r["provider_kind"] for r in probe["rounds"]]
    test = eng.post("/api/v1/agent-runs", {"text": SENTENCE, "wish": ""})
    need(test["stage"] == "WAITING_WORDING", f"run waits for wording, got {test['stage']}")
    impact = eng.get(f"/api/v1/changes/{test['change_id']}/impact")
    need(len(impact["affected"]) == 24, f"24 affected labels, got {len(impact['affected'])}")
    need(kinds == ["RECORDED", "RECORDED"], f"wish C2 replays two recorded answers, got {kinds}")


def _set_of(labels: list[dict[str, Any]], variant: str) -> list[dict[str, Any]]:
    """The label and its other pack level: the app releases them together."""
    sku, _, market = variant.split(":")
    return [x for x in labels if x["variant_id"].split(":")[::2] == [sku, market]]


def prepare_after(demo: Demo) -> None:
    s = demo.after
    eng, ra, qa = Api(s, "engineer"), Api(s, "ra"), Api(s, "qa")
    for lang in ("en", "de", "fr"):
        _wording(eng, ra, lang, True)
    base = "/api/v1/agent-runs"
    run = eng.post(base, {"text": SENTENCE, "wish": ""})
    need(run["stage"] == "WAITING_CONFIRM", f"run waits for confirmation, got {run['stage']}")
    run = eng.post(f"{base}/{run['id']}/continue", {"stage": run["stage"]})
    if run["stage"] == "WAITING_LAYOUT":
        more = {"option": 0} if run["layout"] else {}  # 0 = the standard layout
        run = eng.post(f"{base}/{run['id']}/continue", {"stage": run["stage"], **more})
    need(run["stage"] == "WAITING_SIGNATURES", f"24 labels drafted and checked, {run['stage']}")
    need(len(run["labels"]) == 24, "24 labels drafted")
    demo.ids["change"] = run["change_id"]
    for name, variant in (("released", COMPARE_VARIANT), ("ready", RELEASE_VARIANT)):
        for x in _set_of(run["labels"], variant):
            rid = x["revision_id"]
            art = eng.get(f"/api/v1/labels/{rid}")["artifact_hash"]
            for who in (ra, qa):
                who.post(
                    f"/api/v1/approvals/{rid}/decision",
                    {"decision": "APPROVE", "reason": REASON, "password": who.password,
                     "artifact_hash": art},
                )  # fmt: skip
            if x["variant_id"] == variant:
                demo.ids[name] = rid
                demo.ids[f"{name}_hash"] = art
    rid = demo.ids["released"]
    need(eng.post(f"/api/v1/labels/{rid}/release")["status"] == "RELEASED", "first label released")
    gate = eng.get(f"/api/v1/labels/{demo.ids['ready']}/gate")
    need(gate["allowed"], f"second label ready to release: {gate['reasons']}")
    pdf = eng.c.get(f"/api/v1/labels/{rid}/artwork", params={"format": "pdf"})
    (STATE / "after_radiation_label.pdf").write_bytes(pdf.content)


def build_web() -> None:
    """Build the unchanged frontend into the demo folder (apps/web/dist is left alone)."""
    npx = shutil.which("npx")
    if npx is None:
        raise DemoError("Node.js (npx) is needed to build the web app")
    web = ROOT / "apps" / "web"
    if not (web / "node_modules").is_dir():
        raise DemoError("run `npm install` in apps/web first")
    r = subprocess.run(  # noqa: S603
        [npx, "vite", "build", "--outDir", str(WEB), "--emptyOutDir"],
        cwd=web, capture_output=True, check=False,
    )  # fmt: skip
    if r.returncode != 0:
        raise DemoError("web build failed\n" + r.stderr.decode("utf-8", "replace")[-1500:])


def prepare(demo: Demo, log: Log) -> None:
    """Reset and prepare both states. Takes about a minute; nothing here is filmed."""
    if STATE.exists():
        shutil.rmtree(STATE)  # only the demo's own folder
    STATE.mkdir(parents=True)
    for what, work in (
        ("web app built", build_web),
        ("BEFORE: database, seed, accounts, server", demo.before.start),
        ("AFTER: database, seed, accounts, server", demo.after.start),
        ("BEFORE: wording drafted, EN and DE approved, FR waiting", lambda: prepare_before(demo)),
        ("AFTER: change committed, 24 labels checked, 2 sets signed, 1 released",
         lambda: prepare_after(demo)),
    ):  # fmt: skip
        t = time.perf_counter()
        work()
        log("SETUP", f"{what} ({time.perf_counter() - t:.1f} s)")
    (STATE / "ids.json").write_text(json.dumps(demo.ids, indent=2), "utf-8")
