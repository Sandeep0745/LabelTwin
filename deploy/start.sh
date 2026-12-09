#!/bin/sh
# Container start: migrate, load the demo data once, make fresh demo accounts, serve.
# The account passwords are random and printed ONCE to this container's log (docker logs).
set -e
mkdir -p /data/artifacts
uv run alembic upgrade head
if [ ! -f /data/.seeded ]; then
  uv run python scripts/seed_demo.py --reset
  touch /data/.seeded
fi
uv run python scripts/demo_users.py
echo "---- demo accounts (shown once; synthetic, not for real use) ----"
cat /data/artifacts/demo-users.txt 2>/dev/null || true
echo "-----------------------------------------------------------------"
exec uv run uvicorn labeltwin_api.main:app --host 0.0.0.0 --port 8000
