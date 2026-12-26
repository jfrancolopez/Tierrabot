import json
import sqlite3
from pathlib import Path

import pytest
from websockets.exceptions import ConnectionClosed, InvalidStatus
from websockets.sync.client import connect

from apps.server.sim import Sim

from .conftest import serving


def run(fault):
    s = Sim()
    s.fault = fault
    s.move(0, "forward", 50, 500, False)
    for n in range(101):
        s.advance(n * 0.01)
    assert not s.direction and s.last["applied_ms"] == 500
    return s


def test_sim():
    a = run("slip")
    b = run("blocked")
    assert a.truth == run("slip").truth != a.pose == b.pose == run("normal").pose
    assert b.truth == [0.4, 0.4, 0]
    assert run("normal").ranges == [None, None]  # wall beyond four metres
    assert run("normal").pose[0] == pytest.approx(0.55)


class Client:
    def __init__(self, server):
        url, key = server
        self.ws = connect(url.replace("http", "ws") + "/ws", origin=url)
        self.ws.send(json.dumps(dict(v=1, type="hello", key=key)))
        self.seq = 0
        self.read()

    def read(self, kind="telemetry"):
        while True:
            m = json.loads(self.ws.recv(timeout=2))
            if m["type"] == "telemetry":
                self.s = m
            if m["type"] == kind or m["type"] == "fault":
                return m

    def send(self, op, **fields):
        self.seq += 1
        m = dict(
            v=1, epoch=self.s["epoch"], ticket=self.s["ticket"], seq=self.seq, op=op
        )
        self.ws.send(json.dumps(m | fields))
        return self.read("ack")["result"]


def test_authority(server):
    url, key = server
    with pytest.raises(InvalidStatus):
        connect(url.replace("http", "ws") + "/ws", origin="https://example.invalid")
    with pytest.raises(ConnectionClosed):
        Client((url, "bad"))
    a, b = Client(server), Client(server)
    assert a.send("take") == a.send("arm") == "OK"
    assert a.send("motion", ms=500) == "OK"
    assert a.send("motion") == "Busy"
    assert a.send("motion", seq=3).startswith("Duplicate")
    assert b.send("take") == b.send("motion") == "Observer"
    assert b.send("stop") == "Stopped"
    assert a.send("motion") == "Expired"
    assert not a.read()["armed"]
    a.send("arm")
    a.send("motion", hold=True)
    for _ in range(5):
        s = a.read()
    assert not s["moving"] and s["result"] == "expired"
    assert a.send("renew") == "Expired"
    a.send("motion", hold=True)
    a.ws.close()
    for _ in range(8):
        s = b.read()
    assert not s["taken"] and not s["moving"]
    b.ws.close()


def test_update_gate(server, tmp_path):
    a = Client(server)
    a.send("take")
    (tmp_path / "maintenance").touch()
    assert a.send("arm") == "Maintenance lock"
    a.send("release")
    a.read()
    assert a.send("take") == "Maintenance lock"
    a.ws.close()


def test_saved_map_edits_are_isolated(tmp_path):
    with serving(tmp_path) as server:
        a = Client(server)
        a.send("take")
        a.send("mark")
        assert a.send("save", name="A") == "Saved"
        a.send("undo")
        a.send("load", name="A")
        assert len(a.read()["doc"]["marks"]) == 1
        a.send("mark")
        a.send("save", name="A")
        a.send("save", name="B")
        a.ws.close()
    with serving(tmp_path) as server:
        a = Client(server)
        assert a.s["names"] == ["A", "B"]
        a.send("take")
        a.send("load", name="A")
        assert len(a.read()["doc"]["marks"]) == 2
        a.ws.close()


def test_expired_and_reconnect(server):
    a = Client(server)
    a.send("take")
    a.send("arm")
    old = a.s
    for _ in range(6):
        a.read()
    assert a.send("motion", ticket=old["ticket"]) == "Expired"
    assert (
        a.send("event", ticket=old["ticket"], label="Emptied", id="late-label")
        == "Expired"
    )
    assert a.send("motion", v=2) == "Rejected or write failed"
    assert a.send("motion", cap=float("nan")) == "Rejected or write failed"
    assert a.read()["events"] == []
    a.ws.close()
    b = Client(server)
    assert b.send("arm", epoch=old["epoch"]).startswith("Duplicate")
    assert not b.read()["armed"]
    b.ws.close()


def test_persist(tmp_path):
    with serving(tmp_path) as server:
        a = Client(server)
        a.send("take")
        a.send("mark")
        a.send("save", name="Field", width=3.0)
        doc = a.read()["doc"]
        assert doc["revision"] == 1 and doc["marks"]
        assert "failed" in a.send("import", document=doc | {"width": -1})
        assert a.send("import", document=doc) == "OK"
        a.read()
        for n, label in enumerate(json.loads(Path("tests/replay.json").read_text())):
            if label == "Bucket full":
                a.send("arm")
                a.send("motion", hold=True)
            fields = dict(id=f"fixture-{n}", label=label)
            assert a.send("event", **fields) == "Recorded"
            a.read()
        assert not a.s["armed"] and not a.s["moving"]
        assert a.send("event", **fields) == "Duplicate ignored"
        a.read()
        assert (
            a.send("event", label="Undo", target="fixture-3", id="fixture-4")
            == "Recorded"
        )
        assert a.send("event", label="Emptied", id="fixture-5") == "Recorded"
        assert not a.read()["armed"]
        a.ws.close()
    with serving(tmp_path) as server:
        a = Client(server)
        assert len(a.s["events"]) == 6
        a.send("take")
        a.send("load", name="Field")
        assert a.read()["doc"] == doc
        with sqlite3.connect(tmp_path / "simulation.db") as db:
            db.execute("DROP TABLE events")
        a.send("arm")
        a.send("motion", hold=True)
        assert "failed" in a.send("event", label="Stuck", id="fixture-6")
        assert not a.read()["armed"]
        a.ws.close()
