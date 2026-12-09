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
- **Status (10 Dec 2026):** built and run once on the author's computer. The container started in about 12 seconds; `/health`
  answered with the database at the latest version and AI off; the web app was served at `/`; the engineer account signed in
  with the logged password (HTTP 200) and was refused with a wrong one (HTTP 401). Building from scratch downloads about
  1.3 GB of packages and took close to an hour on a slow connection. Not tested: other operating systems, a reverse proxy, PostgreSQL.
