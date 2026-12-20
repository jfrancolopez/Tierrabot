PY=.venv/bin/python
RUN=$(PY) -m uvicorn apps.server.main:app --host 127.0.0.1 --port 8000 --ws-max-size 32768
.PHONY: sim web test bench firmware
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
	MODE=simulation $(RUN)
test: web .venv/ready
	$(PY) -m pytest -q
bench: web .venv/ready
	$(PY) -m tests.emulate
firmware:
	pio run -d robot/firmware -e diagnostic
