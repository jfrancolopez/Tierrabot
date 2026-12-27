"""Bounded loopback soak with no real site or credentials."""

import resource
import statistics
import tempfile
import time
from pathlib import Path

from .conftest import serving
from .test_mission import next_state, until
from .test_sim import Client


def main():
    planning = []
    stops = []
    start = time.monotonic()
    with tempfile.TemporaryDirectory() as tmp, serving(Path(tmp)) as server:
        a, b = Client(server), Client(server)
        assert a.send("take") == "OK"
        for n in range(12):
            assert time.monotonic() - start < 90
            next_state(a)
            t = time.monotonic()
            assert (
                a.send("plan", options={"passes": 2, "terrain": {"surface": "uneven"}})
                == "Planning"
            )
            until(a, "Planning")
            if n % 2:
                token = until(a, "Ready")
                planning.append(time.monotonic() - t)
                assert a.send("execute", token=token, confirmed=True) == "OK"
                until(a, "Running")
            t = time.monotonic()
            assert b.send("stop") == "Stopped"
            stops.append(time.monotonic() - t)
            until(a, "Interrupted")
            assert not a.s["moving"]
            b.read()
        a.ws.close()
        b.ws.close()
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    print(
        dict(
            cycles=len(stops),
            failures=0,
            wall_s=time.monotonic() - start,
            cpu_s=usage.ru_utime + usage.ru_stime,
            child_peak_kib=usage.ru_maxrss,
            median_plan_s=statistics.median(planning),
            max_stop_ms=max(stops) * 1000,
            median_stop_ms=statistics.median(stops) * 1000,
        )
    )


if __name__ == "__main__":
    main()
