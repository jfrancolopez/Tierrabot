# Tierrabot

[Start here](docs/START-HERE.md) · [Printable assembly sheet](docs/hardware/00-assembly.md) · [Wiring diagram](docs/hardware/bench.svg) · [Bench reference](docs/hardware/01-bench.md)

Supervised LAN rover prototype. Simulation and read-only USB diagnostics only.

Linux checkout root, Node 22.12+ or 24, npm, make and uv:

```sh
make sim
```

Open http://127.0.0.1:8000 and paste `cat data/operator` output from another terminal. Take control → Arm → tap ↑. Space stops and disarms. Ctrl-C before switching mode.

- `make bench` — synthetic serial bench; no hardware.
- `uv run --no-project --with playwright==1.66.1 playwright install chromium webkit` then `make test` — includes browser tests. Requires Linux PTYs, g++, OpenSSL and browser runtime libraries.
- `make firmware` — compile only with PlatformIO 6.2.0.
- `docker compose up --build` — loopback server. See [server](docs/server.md), [robot](docs/robot.md), [progress](docs/STATUS.md) and [decisions](docs/decisions.md).
