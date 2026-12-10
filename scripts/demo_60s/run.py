"""One command: prepare the isolated demo, run the 60-second walkthrough, write log and MP4.

    python scripts/demo_60s/run.py                 prepare, wait for Enter, run and record
    python scripts/demo_60s/run.py --now           no Enter prompt
    python scripts/demo_60s/run.py --no-video      run only (for example with your own recorder)
    python scripts/demo_60s/run.py --headless      no visible window

Needs uv, Node.js (apps/web installed) and Chrome or Edge. Playwright and an ffmpeg build are added
by uv for this command only; the project's own dependencies do not change.
"""

import argparse
import importlib.util
import json
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXTRAS = ("playwright", "imageio-ffmpeg")


def through_uv() -> int:
    extra = [x for name in EXTRAS for x in ("--with", name)]
    cmd = ["uv", "run", *extra, "python", str(Path(__file__).resolve()), *sys.argv[1:]]
    return subprocess.call(cmd, cwd=ROOT)  # noqa: S603


def git_state() -> str:
    cmd = ["git", "status", "--porcelain", "--", "apps", "packages", "data", "migrations", "tests"]
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=False).stdout  # noqa: S603


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--now", action="store_true", help="start without waiting for Enter")
    ap.add_argument("--no-video", action="store_true", help="do not record")
    ap.add_argument("--headless", action="store_true", help="no visible browser window")
    args = ap.parse_args()

    sys.path.insert(0, str(HERE))
    from environment import STATE, WORK, Demo, DemoError, prepare
    from playwright.sync_api import Error, sync_playwright
    from recorder import Recorder
    from walkthrough import Walk

    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    out = WORK / "runs" / stamp
    (out / "stills").mkdir(parents=True)
    lines: list[str] = []

    def log(kind: str, text: str, at: float | None = None) -> None:
        clock = datetime.now(UTC).strftime("%H:%M:%S.%f")[:-3]
        line = f"{clock}Z {'' if at is None else f'+{at:06.2f}s':>9} {kind:6} {text}"
        lines.append(line)
        print(line, flush=True)

    report: dict[str, Any] = {"started_utc": stamp, "result": "FAILED", "failed_step": None}
    before = git_state()
    demo, code = Demo(), 1
    try:
        prepare(demo, log)
        with sync_playwright() as pw:
            browser = None
            size = ["--start-fullscreen", "--force-device-scale-factor=1.25", "--hide-scrollbars"]
            for channel in ("chrome", "msedge"):
                try:
                    browser = pw.chromium.launch(channel=channel, headless=args.headless, args=size)
                    break
                except Error:
                    continue
            if browser is None:
                raise DemoError("Chrome or Edge is needed")
            page = browser.new_page(  # 1536 x 864 at 1.25 = 1920 x 1080 real pixels, readable text
                viewport={"width": 1536, "height": 864}, device_scale_factor=1.25
            )
            page.add_init_script(path=HERE / "overlay.js")
            walk = Walk(page, demo, log, out / "stills")
            walk.preload()
            log("READY", "demo prepared")
            if not args.now:
                input("\nReady. Press Enter, then start speaking. ")
            rec = None
            if not args.no_video:
                rec = Recorder(page.context.new_cdp_session(page), out / "frames")
                rec.start()
            walk.t0 = time.perf_counter()
            try:
                walk.run()
            except (Error, AssertionError) as e:
                raise DemoError(str(e)[:600]) from e
            finally:
                report["walkthrough_seconds"] = round(walk.now(), 2)
                report["beats"], report["operations"] = walk.beats, walk.ops
                if rec:
                    rec.stop()
            log("DONE", f"walkthrough finished in {report['walkthrough_seconds']} s", walk.now())
            browser.close()
        if rec:
            mp4 = out / "variantsafe_demo_60s.mp4"
            report["video_seconds"] = round(rec.encode(mp4, report["walkthrough_seconds"]), 2)
            report["video"] = mp4.relative_to(ROOT).as_posix()
            report["video_frames_captured"] = len(rec.frames)
            log("VIDEO", f"{report['video']} ({report['video_seconds']} s, no cuts)")
        report["result"], code = "PASSED", 0
    except DemoError as e:
        report["failed_step"] = str(e)
        log("FAILED", str(e))
    except KeyboardInterrupt:
        report["failed_step"] = "stopped by the user"
    finally:
        demo.stop()
        # All of it is stopped, even after an error; the state folder stays for inspection.
        report["prepared_before_recording"] = [
            "two isolated databases, seeded, with test accounts (passwords in memory only)",
            "wording STERILE_R: EN and DE approved by the test RA, FR left waiting",
            "the four proposed EU rules committed in the BEFORE state (the C2 evaluation label)",
            "the same change carried to 24 checked labels in the AFTER state; two sets signed by"
            " test accounts, one of them released",
        ]
        report["replayed_ai"] = ["wording STERILE_R EN, DE, FR", "layout wish C2, tries 1 and 2"]
        report["live_ai_calls"] = 0
        report["core_files_unchanged_by_this_run"] = git_state() == before
        report["state_folder"] = STATE.relative_to(ROOT).as_posix()
        (out / "report.json").write_text(json.dumps(report, indent=2), "utf-8")
        (out / "execution.log").write_text("\n".join(lines) + "\n", "utf-8")
        print(f"\n{report['result']}. Log and report: {out.relative_to(ROOT).as_posix()}")
    return code


if __name__ == "__main__":
    if any(importlib.util.find_spec(m) is None for m in ("playwright", "imageio_ffmpeg", "httpx")):
        raise SystemExit(through_uv())
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    raise SystemExit(main())
