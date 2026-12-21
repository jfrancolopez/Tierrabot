PY=.venv/bin/python
HOST_PORT ?= 8000
VERSION ?= $(shell git rev-parse HEAD 2>/dev/null || echo local)
export VERSION
RUN=$(PY) -m uvicorn apps.server.main:app --host 127.0.0.1 --port $(HOST_PORT) --ws-max-size 32768
.PHONY: sim web test bench firmware doctor setup docker-build docker-up docker-down logs status backup docker-test docker-check
doctor:
	python3 deploy/doctor.py
setup: .venv/ready apps/web/node_modules/.ready
	$(PY) -m playwright install chromium webkit
.venv/ready: tests/requirements.txt
	uv venv --allow-existing --python 3.12
	uv pip install --python $(PY) -r $<
	touch $@
apps/web/node_modules/.ready: apps/web/package-lock.json
	npm ci --prefix apps/web
	touch $@
web: apps/web/node_modules/.ready
	npm run build --prefix apps/web
sim: web .venv/ready
	ORIGIN=http://127.0.0.1:$(HOST_PORT) TIERRA_VERSION=$(VERSION) MODE=simulation $(RUN)
test: web .venv/ready
	$(PY) -m pytest -q
bench: web .venv/ready
	HOST_PORT=$(HOST_PORT) TIERRA_VERSION=$(VERSION) $(PY) -m tests.emulate
firmware:
	pio run -d robot/firmware -e diagnostic
docker-build:
	docker compose build server
docker-up:
	python3 deploy/init.py
	docker compose up --build -d --wait --wait-timeout 90
docker-down:
	docker compose down
logs:
	docker compose logs --tail 80
status:
	docker compose ps
backup:
	python3 deploy/backup.py
docker-test:
	docker build --target tests -t tierrabot:tests .
	docker run --rm --network none --shm-size=512m tierrabot:tests
docker-check:
	python3 deploy/check.py
