# Demo container, run locally (scorecard phase 6, ADR-057)

> **Not for public hosting.** ADR-010 (22 Nov) decided against a hosted deployment: the demo is the local run
> plus a recorded video. This container is a clean way to run the same demo on one computer, nothing more.

One container runs the whole demo: the API serves the built web app at `/`. Synthetic data only, AI off.

```bash
docker build -t labeltwin-demo .
docker run -p 8000:8000 -v labeltwin-data:/data labeltwin-demo
```

Open http://localhost:8000. The demo accounts (engineer, ra, qa, auditor, operator) get random passwords
that are printed once in the container log (`docker logs <container>`); they are never in the image.

- AI stays off. To try live answers, add `-e GEMINI_API_KEY=... -e GEMINI_MODEL=... -e AI_REQUESTS_ENABLED=true -e AI_DAILY_CALL_CAP=20`.
  Without them the app replays saved real answers and shows hand-written examples, as it does locally.
- Data lives in the `/data` volume (SQLite). Remove the volume to start clean.
- **Not hardened for the open internet:** one process, SQLite, no HTTPS, no rate limiting beyond the
  sign-in limiter, shared demo-style accounts. Do not expose it publicly; it holds synthetic data and says
  "not for clinical use".
- Status: see the last line of the Phase 6 changelog entry for whether the image was built and run.
