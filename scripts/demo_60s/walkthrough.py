"""The 60-second walkthrough: real clicks in the real app, checked against the API as it goes.

Every beat (1) does its work, (2) waits for the real result, (3) checks it, and only then (4) holds
the result on screen until the beat's planned end. A failed check stops the demo (DemoError).
"""

import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from environment import (
    LAYOUT_VARIANT,
    SENTENCE,
    STATE,
    WISH,
    Api,
    Demo,
    DemoError,
    Server,
    need,
)
from playwright.sync_api import Locator, Page, expect

TOTAL = 59.5
EU = ":EU-"


class Walk:
    def __init__(self, page: Page, demo: Demo, log: Callable[..., None], shots: Path) -> None:
        self.p, self.demo, self.log, self.shots = page, demo, log, shots
        self.t0 = 0.0
        self.beats: list[dict[str, Any]] = []
        self.ops: list[dict[str, Any]] = []
        self.api = {s.name: Api(s, "engineer") for s in (demo.before, demo.after)}

    # ---- helpers ----

    def now(self) -> float:
        return time.perf_counter() - self.t0

    def wait(self, s: float) -> None:
        self.p.wait_for_timeout(max(0, s * 1000))

    @contextmanager
    def beat(self, name: str, end: float) -> Iterator[None]:
        start = self.now()
        self.log("BEAT", name, start)
        yield
        done = self.now()
        self.p.screenshot(path=self.shots / f"{len(self.beats) + 1}_{name.split()[0]}.png")
        late = round(max(0.0, self.now() - end), 2)
        if late:
            self.log("LATE", f"{name}: {late} s over its plan", self.now())
        self.wait(end - self.now())
        self.mark()
        self.beats.append(
            {
                "beat": name,
                "start_s": round(start, 2),
                "ready_s": round(done, 2),
                "end_s": round(self.now(), 2),
                "planned_end_s": end,
                "late_s": late,
            }
        )

    @contextmanager
    def op(self, what: str) -> Iterator[None]:
        """Time one real operation, from the click to its result on screen."""
        t = self.now()
        yield
        s = round(self.now() - t, 3)
        self.ops.append({"operation": what, "at_s": round(t, 2), "seconds": s})
        self.log("OP", f"{what}: {s} s", t)

    def ok(self, cond: object, what: str) -> None:
        need(cond, what)
        self.log("CHECK", f"passed: {what}", self.now())

    def caption(self, tag: str, text: str) -> None:
        self.p.evaluate("([a, b]) => window.__demo.caption(a, b)", [tag, text])

    def mark(self, *targets: Locator) -> None:
        self.p.evaluate("els => window.__demo.mark(els)", [t.element_handle() for t in targets])

    def show(self, target: Locator, block: str = "center", settle: float = 0.55) -> None:
        target.evaluate("(e, b) => e.scrollIntoView({behavior: 'smooth', block: b})", block)
        self.wait(settle)

    def click(self, target: Locator) -> None:
        target.scroll_into_view_if_needed()
        box = target.bounding_box()
        if box is None:
            raise DemoError(f"not on screen: {target}")
        xy = [box["x"] + box["width"] / 2, box["y"] + box["height"] / 2]
        self.p.evaluate("([x, y]) => window.__demo.point(x, y)", xy)
        self.wait(0.36)
        self.p.evaluate("([x, y]) => window.__demo.click(x, y)", xy)
        target.click()

    def open(self, server: Server, hash_: str) -> None:
        """Another screen; the app is one page, so the same server needs no reload."""
        if self.p.url.startswith(server.url):
            self.p.evaluate("h => { location.hash = h }", hash_)
        else:
            self.p.goto(f"{server.url}/#{hash_}", wait_until="domcontentloaded")
            self.p.wait_for_function("() => window.__demo")

    def nav(self, title: str) -> None:
        self.click(self.p.get_by_role("link", name=title, exact=True))

    # ---- the story ----

    def preload(self) -> None:
        """Not filmed: sign in to both states and warm the pages up."""
        ctx = self.p.context
        for s in (self.demo.after, self.demo.before):
            r = ctx.request.post(
                f"{s.url}/api/v1/auth/login",
                data={"user_id": "engineer", "password": s.password},
                headers={"X-LabelTwin-CSRF": "1"},
            )
            need(r.ok, f"{s.name}: sign in")
            self.p.goto(s.url, wait_until="networkidle")
        change = self.demo.ids["layout_change"]
        self.p.evaluate("id => localStorage.setItem('lastChangeId', id)", change)
        expect(self.p.get_by_text("Every label, right now")).to_be_visible()
        self.p.wait_for_load_state("networkidle")
        self.wait(1)

    def run(self) -> None:
        for step in (self.home, self.impact, self.wording, self.artwork, self.layout, self.judge,
                     self.release, self.trace):  # fmt: skip
            step()

    def home(self) -> None:
        with self.beat("Mission-Control", 4):
            self.caption("LIVE", "Mission Control: every label, right now")
            self.ok(self.p.get_by_text("label variants watched").is_visible(), "label overview")
            expect(self.p.get_by_role("heading", name="VariantSafe")).to_be_visible()

    def impact(self) -> None:
        p = self.p
        with self.beat("Change-impact", 14):
            self.nav("Agent Run")
            self.caption("LIVE", "One sentence in plain words")
            box = p.get_by_label("Your request")
            box.click()
            box.press_sequentially(SENTENCE, delay=22)
            with self.op("change impact: sentence to affected labels"):
                with p.expect_response(
                    lambda r: r.url.endswith("/agent-runs") and r.request.method == "POST"
                ) as got:
                    self.click(p.get_by_role("button", name="Start run"))
                run = got.value.json()
                heading = p.locator("h3.mb-4")
                expect(heading).to_contain_text("24", timeout=20_000)
                need_wording = p.get_by_text("New wording is needed first")
                expect(need_wording).to_be_visible(timeout=20_000)
            affected = [
                v["variant_id"]
                for v in self.api["before"].get(f"/api/v1/changes/{run['change_id']}/impact")[
                    "affected"
                ]
            ]
            self.ok(len(affected) == 24 and all(EU in v for v in affected), "24 EU labels affected")
            self.ok("24" in heading.inner_text(), "the screen shows 24")
            self.caption("LIVE", "24 EU labels must change, across 3 languages and 2 pack levels")
            self.show(heading, "start", 0.1)
            p.evaluate("window.scrollBy({top: -80, behavior: 'smooth'})")
            self.wait(0.5)
            self.mark(heading.locator("xpath=.."))

    def wording(self) -> None:
        p = self.p
        with self.beat("Wording", 21):
            panel = p.get_by_text("New wording is needed first").locator("xpath=..")
            self.mark(panel)
            self.caption("LIVE", "The run stops: new wording needs RA approval")
            self.wait(1.1)
            self.mark()
            self.click(p.get_by_role("link", name="Open the Wording Assistant"))
            drafts = p.get_by_role("heading", name="Drafts", exact=True)
            expect(drafts).to_be_visible(timeout=15_000)
            rows = [d for d in self.api["before"].get("/api/v1/phrase-drafts")["drafts"]
                    if d["phrase_key"] == "STERILE_R"]  # fmt: skip
            state = {d["language"]: d["status"] for d in rows}
            self.ok(state == {"en": "APPROVED", "de": "APPROVED", "fr": "ADOPTED"}, f"{state}")
            self.ok({d["provider_kind"] for d in rows} == {"RECORDED"}, "recorded Gemini wording")
            self.caption(
                "RECORDED AI", "EN and DE approved by a test RA; FR still blocks its labels"
            )
            row = p.locator("tr", has=p.get_by_text("STERILE_R", exact=True))
            self.show(row)
            self.mark(row)

    def artwork(self) -> None:
        p, s = self.p, self.demo.after
        with self.beat("Artwork", 28):
            self.open(s, "compare")
            self.caption("PREPARED", "German pouch: released artwork, before and after the change")
            files = p.locator("input[type=file]")
            expect(files.first).to_be_enabled(timeout=10_000)
            files.nth(0).set_input_files(STATE / "before_EO_label.pdf")
            with self.op("artwork compare"):
                files.nth(1).set_input_files(STATE / "after_radiation_label.pdf")
                found = p.get_by_text("differences found")
                expect(found).to_be_visible(timeout=20_000)
            side = p.get_by_role("button", name="Next to each other")
            side.click()
            figures = p.locator("figure")
            expect(figures).to_have_count(2)
            self.show(p.get_by_text("differences found").locator("xpath=.."), "start", 0.5)
            self.caption(
                "PREPARED", "STERILE EO → STERILE R, new German text · MDR Annex I 23.2(l)"
            )
            self.ok("Bestrahlung" in p.locator("main").inner_text(), "new German wording shown")

    def layout(self) -> None:
        p, s = self.p, self.demo.before
        with self.beat("AI-layout", 38):
            self.open(s, f"studio?variant={LAYOUT_VARIANT}")
            self.caption("RECORDED AI", "AI layout design: “I'd rather see two columns…”")
            wish = p.get_by_label("What you want from the layout")
            expect(wish).to_be_visible(timeout=10_000)
            expect(p.get_by_label("Variant", exact=True)).to_have_value(LAYOUT_VARIANT)
            wish.click()
            wish.press_sequentially(WISH, delay=6)
            ask = p.get_by_role("button", name="Suggest layouts")
            expect(ask).to_be_enabled(timeout=10_000)
            with self.op("layout: standard, try 1, refusal, try 2, checks"):
                with p.expect_response(
                    lambda r: r.url.endswith("/layout-suggestions") and r.request.method == "POST",
                    timeout=20_000,
                ) as got:
                    self.click(ask)
                body = got.value.json()
                repaired = p.get_by_text("The AI repaired its layout: try 2 passed")
                expect(repaired).to_be_visible(timeout=20_000)
            need([r["provider_kind"] for r in body["rounds"]] == ["RECORDED"] * 2, "recorded")
            ai = [o for o in body["options"] if o["source"] == "RECORDED"]
            self.ok([o["accepted"] for o in ai] == [False, True], "try 1 refused, try 2 accepted")
            why = ai[0]["problems"][0]
            self.ok(why["code"] == "DOES_NOT_FIT" and "186.1 pt of 183.9 pt" in why["detail"],
                    "refused: needs 186.1 pt, has 183.9 pt")  # fmt: skip
            tries = repaired.locator("xpath=..")
            self.show(tries)
            self.caption("RECORDED AI", "Try 1 refused: 186.1 pt needed, 183.9 pt available")
            self.mark(p.get_by_text("186.1 pt of 183.9 pt").first)
            self.wait(1.7)
            cards = p.locator("ul.grid > li")
            good = cards.filter(has_text="Recorded AI suggestion")
            self.show(good)
            self.mark(good)
            self.caption("RECORDED AI", "Try 2: two columns, accepted by the fixed checks")

    def judge(self) -> None:
        p, s, rid = self.p, self.demo.after, self.demo.ids["released"]
        with self.beat("Judge-Mode", 46):
            self.open(s, f"validation?rev={rid}")
            self.caption("LIVE", "Judge Mode: corrupt one barcode digit in a copy")
            fault = p.get_by_label("Fault", exact=True)
            expect(fault).to_be_visible(timeout=10_000)
            fault.select_option("CORRUPT_GTIN")
            self.wait(0.5)
            with self.op("fault injection, verification and release gate"):
                self.click(p.get_by_role("button", name="Inject and try to release"))
                refused = p.get_by_text("RELEASE REFUSED")
                expect(refused).to_be_visible(timeout=20_000)
            result = refused.locator("xpath=../..")
            self.ok("UDI_INVALID" in result.inner_text(), "UDI_INVALID found")
            label = self.api["after"].get(f"/api/v1/labels/{rid}")
            self.ok(label["status"] == "RELEASED"
                    and label["artifact_hash"] == self.demo.ids["released_hash"],
                    "the released original is unchanged")  # fmt: skip
            self.show(result)
            self.mark(result)
            self.caption("LIVE", "UDI_INVALID: release refused. The released original is unchanged")

    def release(self) -> None:
        p, s, rid = self.p, self.demo.after, self.demo.ids["ready"]
        api = self.api["after"]
        with self.beat("Release", 55):
            self.open(s, f"review?rev={rid}")
            self.caption(
                "PREPARED", "Two test accounts signed this exact file (automated sign-off)"
            )
            ra, qa = p.get_by_label("RA signature"), p.get_by_label("QA signature")
            expect(ra).to_contain_text("Signed", timeout=10_000)
            expect(qa).to_contain_text("Same fingerprint as this label", timeout=10_000)
            signed = api.get(f"/api/v1/approvals/{rid}")
            two = {(x["role"], x["actor_id"]) for x in signed}
            hashes = {x["artifact_hash"] for x in signed}
            self.ok(two == {("RA", "ra"), ("QA", "qa")}, "two separate accounts signed")
            self.ok(hashes == {self.demo.ids["ready_hash"]}, "both signed the same file hash")
            self.show(ra, "start", 0.1)
            p.evaluate("window.scrollBy({top: -80, behavior: 'smooth'})")
            self.mark(ra, qa)
            self.wait(2.6)
            self.mark()
            button = p.get_by_role("button", name="Release (gate-checked)")
            self.show(button, "center", 0.5)
            self.wait(0.5)
            with self.op("release through the gate"):
                self.click(button)
                done = p.get_by_role("heading", name="Released", exact=True)
                expect(done).to_be_visible(timeout=20_000)
            self.ok(api.get(f"/api/v1/labels/{rid}")["status"] == "RELEASED", "label RELEASED")
            self.caption("LIVE", "All conditions met: released, with its change order")
            self.show(done)
            self.mark(done.locator("xpath=.."))

    def trace(self) -> None:
        p, rid = self.p, self.demo.ids["ready"]
        api = self.api["after"]
        with self.beat("Traceability", TOTAL):
            t = api.get(f"/api/v1/labels/{rid}/trace/STERILE_INDICATION")
            self.ok(t["missing_links"] == [], "complete trace, no missing link")
            chip = p.get_by_role("button", name="Sterile indication", exact=True)
            chip.click()
            self.caption(
                "LIVE", "Why is it on the label? Law text, rule, product data, change order"
            )
            why = p.get_by_text("Printed because of change")
            expect(why).to_be_visible()
            self.show(why, "end", 0.4)
            self.wait(1.2)
            with self.op("audit chain verification"):
                verify = p.get_by_role("button", name="Verify chain")
                verify.click()
                intact = p.get_by_text("Chain intact")
                expect(intact).to_be_visible(timeout=15_000)
            chain = api.get("/api/v1/audit/verify-chain")
            self.ok(chain["ok"], f"audit chain intact, {chain['events_checked']} events")
            self.caption("LIVE", f"Audit chain verified: {chain['events_checked']} events intact")
            self.show(intact.locator("xpath=../.."), "center", 0.4)
