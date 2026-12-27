import json
import urllib.request

from websockets.sync.client import connect

from .conftest import serving
from .test_mission import next_state, until
from .test_sim import Client


def health(server):
    with urllib.request.urlopen(server[0] + "/health", timeout=2) as reply:
        return json.load(reply)


def test_real_simulation_idle_gate(server, tmp_path):
    a = Client(server)
    assert health(server)["idle"]
    assert a.send("take") == "OK"
    assert not health(server)["idle"]
    a.send("arm")
    h = health(server)
    assert h["armed"] and not h["moving"] and not h["idle"]
    assert a.send("motion", hold=True) == "OK"
    assert health(server)["moving"]
    a.send("stop")
    next_state(a)
    assert a.send("plan", options={}) == "Planning"
    token = until(a, "Ready")
    assert a.send("execute", token=token, confirmed=True) == "OK"
    assert health(server)["moving"] and not health(server)["idle"]
    next_state(a)
    assert a.send("mission_pause", token=token) == "OK"
    assert not health(server)["idle"] and not health(server)["moving"]
    next_state(a)
    (tmp_path / "maintenance").touch()
    assert a.send("mission_resume", token=token, confirmed=True) != "OK"
    a.ws.close()
    b = Client(server)
    until(b, "Interrupted")
    assert b.send("take") == "Maintenance lock"
    assert health(server)["idle"] and health(server)["maintenance"]
    b.ws.close()


def test_agent_blocks_update(tmp_path):
    with serving(tmp_path, "bench") as server:
        with connect(server[0].replace("http", "ws") + "/robot", proxy=None) as ws:
            ws.send(
                json.dumps(
                    dict(
                        type="hello", v=1, key=(tmp_path / "robot").read_text().strip()
                    )
                )
            )
            assert json.loads(ws.recv(timeout=2))["read_only"]
            assert not health(server)["idle"]
