#!/usr/bin/env bash
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [[ ! -d .venv ]]; then
  python3 -m venv .venv
fi

. .venv/bin/activate
python -m pip install -r apps/api/requirements-dev.lock
(
  cd apps/api
  python -m ruff check .
  python -m ruff format --check .
  python -m pytest -q
  PHARMAIQ_AUDIT_CACHE_DIR="$(mktemp -d /tmp/pharmaiq-pip-audit.XXXXXX)"
  pip-audit --cache-dir "$PHARMAIQ_AUDIT_CACHE_DIR" -r requirements.lock
  PHARMAIQ_DATABASE_URL=sqlite:////tmp/pharmaiq-verify.db alembic upgrade head
  PHARMAIQ_DATABASE_URL=sqlite:////tmp/pharmaiq-verify.db alembic downgrade base
  PHARMAIQ_DATABASE_URL=sqlite:////tmp/pharmaiq-verify.db alembic upgrade head
)
(
  cd apps/web
  PHARMAIQ_NPM_CACHE_DIR="$(mktemp -d /tmp/pharmaiq-npm-cache.XXXXXX)"
  npm ci --cache "$PHARMAIQ_NPM_CACHE_DIR"
  npm run lint
  npm test -- --run
  npm run build
  npm audit --omit=dev --audit-level=high
)

echo "PharmaIQ foundation verification passed."
