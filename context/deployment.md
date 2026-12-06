# LabelTwin — Deployment

> **No hosted deployment (user decision, 22 Nov; ADR-010).** The demo is the local run plus a recorded
> video. The PostgreSQL path is tested locally (`dev.py test-pg`), so hosting remains possible later.
> Earlier note: hosted deployment was **deferred until Phase 8** (user decision, 21 Nov). Until then this file
> (1) defines the local run modes, (2) records the constraints that code written **now** must
> respect so deployment later needs no rewrite, and (3) keeps the researched free-tier options.
> Free-tier facts change often: **recheck every row before deploying.**

Related: [architecture.md](architecture.md) (ADR-010 open) · [phasewise_roadmap.md](phasewise_roadmap.md)
Phase 8 · PROJECT.md §4.2–4.4

---

## 1. Run modes

| Mode | When | What | Status |
|---|---|---|---|
| **A: Local (primary)** | All phases; the judged demo | `python scripts/dev.py setup` → `… api` (:8000) + `… web` (:5173, proxies `/api` and `/health`). SQLite `./labeltwin.db`, artifacts in `./artifacts/`. AI off by default | Planned (Phase 0) |
| A′: Local + PostgreSQL | Before any hosted use | Set `DATABASE_URL=postgresql+psycopg://…`. Tested: `python scripts/dev.py test-pg` runs migrations and the full suite on PostgreSQL 16 from the pip package `pgserver` (dev-only) | **Tested 22 Nov (272/272)** |
| B: Hosted preview | — | See §3 (kept for reference) | **Not doing** (user, ADR-010) |
| **C: Recorded fallback** | Phase 8 | 90–120 s captioned video of a real local run + stills in the deck; never presented as live | Planned |

## 2. Deploy-ready constraints for code written now

| # | Constraint | Reason |
|---|---|---|
| D-1 | Default-path dependencies are pip-installable wheels only (no GTK, Zint CLI, Tesseract on the hosted path) | Serverless/free hosts have no system packages |
| D-2 | The API is stateless: no reliance on local disk between requests; artifacts go through `ArtifactStore` | Vercel functions and Render free disks are ephemeral |
| D-3 | DB access through `DATABASE_URL` only; SQLAlchemy `NullPool` option for serverless; pooled connection string for Supabase | Serverless opens a new connection per invocation |
| D-4 | No long jobs in request handlers (evaluation, OCR, batch renders run as CLI/local) | Function time limits; 512 MB RAM hosts |
| D-5 | Frontend calls relative `/api/...` (same origin) | No CORS/cookie cross-site issues when hosted |
| D-6 | Secrets only in server env vars; never `VITE_*` | Vite inlines `VITE_*` into the bundle |
| D-7 | Fonts bundled; no system font dependence | Hosts have no fonts |
| D-8 | Python bundle stays small (avoid OpenCV/PaddleOCR on the API path) | Vercel Python function size limit (reported 500 MB) |

## 3. Hosted options (researched 21 Nov 2026; verify before use)

**Option A: all on Vercel Hobby.** Static Vite build + FastAPI as Python functions on one domain.
DB/storage: Supabase Free (or Neon Free for DB only). Pros: one deploy, same origin, no sleeping
server. Cons: no system binaries; function limits; Hobby terms (below).

**Option B: Vercel (frontend) + Render Free (Docker API).** Any system package allowed. Cons:
sleeps after ~15 min idle, ~30–60 s cold start, ephemeral disk; CORS + cross-site cookies to handle.

**Fallback frontend:** Cloudflare Pages Free (same `dist/` output).

| Service | Facts found 21 Nov 2026 (secondary sources flagged) | Implication |
|---|---|---|
| Vercel Hobby | Non-commercial, personal use only (ToS). Python function: ~300 s max duration, ~500 MB uncompressed bundle (community report). Hackathon with prizes is a **grey area**; Vercel says to ask Support | Ask Vercel Support in writing, or use Cloudflare Pages for the frontend |
| Render Free | 750 instance-hours/month; restarts possible; ~15 min idle spin-down (third-party); **free Postgres expires after 30 days** (+14-day grace, then deleted) | Never use Render Postgres |
| Supabase Free | ~500 MB DB, 1 GB storage, 2 projects; **pauses after ~7 days of low activity** | Weekly keep-alive (GitHub Actions cron) if used |
| Neon Free | 1 GB storage/project, 100 CU-hours/project/month, scales to zero after 5 min (Oct 2026 FAQ) | Good DB-only alternative |
| Gemini API | Free tier exists, per-project limits; exact per-model limits shown in AI Studio; Pro models reported paid-only | Pick a Flash-class model; daily cap; AI off by default |
| Hugging Face Docker Spaces | Forum reports (Jul–Sep 2026) that free Docker Spaces now need PRO | Don't plan on it |
| Koyeb / Fly.io / Railway / Cloud Run / Oracle | Card required or no real free tier (reports) | Excluded |

Sources: vercel.com/docs/plans/hobby, vercel.com/docs/functions/limitations,
vercel.com/docs/limits/fair-use-guidelines, render.com/docs/free,
render.com/changelog/free-postgresql-instances-now-expire-after-30-days-previously-90,
supabase.com/docs/guides/platform/free-project-pausing, neon.com/faqs/free-plan-limits-and-quotas,
ai.google.dev/gemini-api/docs/rate-limits.

## 4. Environment variables

| Var | Local default | Hosted | Secret? |
|---|---|---|---|
| `APP_ENV` | development | production | no |
| `DEMO_DATA_ONLY` | true | true | no |
| `DATABASE_URL` | `sqlite:///./labeltwin.db` | pooled Postgres URL | **yes** |
| `ARTIFACT_STORAGE` / `ARTIFACT_DIR` | local / `./artifacts` | supabase / — | no |
| `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` | — | set | key: **yes** |
| `SESSION_SECRET` | empty = random per process (sessions end on restart) | strong random (the API refuses to sign cookies without it outside development) | **yes** |
| `COOKIE_SECURE` | false | true (HTTPS) | no |
| `SESSION_TTL_HOURS` | 8 | 8 | no |
| `CORS_ALLOW_ORIGINS` | `http://localhost:5173` | the site origin | no |
| `AI_REQUESTS_ENABLED` / `AI_PROVIDER` / `GEMINI_MODEL` / `GEMINI_API_KEY` | false / gemini / — / — | per decision | key: **yes** |
| `AI_DAILY_CALL_CAP` | 0 | small number | no |
| `RULESET_MODE` | demo_approved_only | demo_approved_only | no |
| `ALLOW_PUBLIC_DEMO_RESET` | false | false | no |

## 5. Pre-deployment checklist (Phase 8)

- [ ] ADR-010 decided by the user; Vercel Hobby eligibility confirmed or Cloudflare Pages chosen
- [ ] Full test suite + migrations green **on PostgreSQL**
- [ ] Only synthetic/public data; seeded demo users with non-default passwords; no public registration
- [ ] Judge-mode sandbox only; mutating endpoints rate-limited; demo reset is operator-only
  (22 Nov: idempotency keys and the failed-password limiter are built, ADR-019; general
  rate limits on mutations are not, and the limiter is per process: both needed before hosting)
- [ ] Keep-alive for Supabase (if used); health check from a signed-out browser
- [ ] Recorded fallback ready; the deck doesn't depend on the live URL

## 6. Deployment log

| Date | Target | Version/commit | Result | Notes |
|---|---|---|---|---|
| 22 Nov | — | — | Not deployed | User decision: no hosting (ADR-010); local + recorded video |
