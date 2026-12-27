"""Run inside the disposable server container only, via deploy/check.py."""

import json
import os
import select
import sys
from pathlib import Path

from websockets.exceptions import ConnectionClosed, InvalidStatus
from websockets.sync.client import connect

url = "ws://127.0.0.1:8000/ws"
origin = os.environ["ORIGIN"]


def login(key):
    ws = connect(url, origin=origin, proxy=None)
    ws.send(json.dumps(dict(type="hello", v=1, key=key)))
    return ws


try:
    connect(url, origin="https://invalid.example", proxy=None)
    raise AssertionError("wrong origin accepted")
except InvalidStatus:
    pass
try:
    login("invalid").recv(timeout=2)
    raise AssertionError("wrong key accepted")
except ConnectionClosed:
    pass

with login(Path("data/operator").read_text().strip()) as ws:
    state = {}
    seq = 0

    def read(kind="telemetry"):
        while True:
            msg = json.loads(ws.recv(timeout=3))
            if msg["type"] == "telemetry":
                state.update(msg)
                ws.send(
                    json.dumps(
                        dict(
                            v=1,
                            type="heartbeat",
                            ticket=msg["ticket"],
                            epoch=msg["epoch"],
                        )
                    )
                )
            if msg["type"] == kind:
                return msg

    def send(op, **fields):
        global seq
        seq += 1
        ws.send(
            json.dumps(
                dict(
                    v=1,
                    op=op,
                    ticket=state["ticket"],
                    epoch=state["epoch"],
                    seq=seq,
                    **fields,
                )
            )
        )
        return read("ack")["result"]

    phase = sys.argv[1]
    read()
    if phase == "bench":
        assert state["mode"] == "bench" and state["sample"] is None
        assert send("arm") == send("motion") == "Read-only BENCH"
        sys.exit(0)
    assert not state["armed"] and not state["moving"] and state["mode"] == "simulation"
    assert send("take") == "OK"
    if phase == "run":
        assert send("arm") == "OK"
        assert send("motion", hold=True) == "OK"
        for tick in range(450):
            read()
            assert state["moving"] == "forward"
            assert send("renew") == "OK"
            if tick >= 109 and select.select([sys.stdin], [], [], 0)[0]:
                assert sys.stdin.readline() == "deferred\n"
                break
        else:
            raise AssertionError("Updater did not acknowledge deferral")
        assert send("stop") == "Stopped"
        read()
        assert not state["armed"] and state["pose"][0] > 0.4
        assert send("mark") == "OK"
        assert send("save", name="Validation") == "Saved"
    elif phase == "change":
        assert send("save", name="AfterUpdate") == "Saved"
    else:
        assert "AfterUpdate" not in state["names"]
        assert send("load", name="Validation") == "OK"
        assert read()["doc"]["marks"][0]["pose"][0] > 0.4
