# Progress

M1 local checkpoint: `make sim` + `curl -fsS http://127.0.0.1:8000/health` → simulation v1. `.venv/bin/python -m pytest -q --tb=short` → 5 passed, WebKit skipped (runtime libraries). `docker compose config -q` passed. `docker compose up --build -d` denied Docker socket access. No deployment or physical tests.
