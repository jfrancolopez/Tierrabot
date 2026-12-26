import json
import math
import time

from apps.server.mission import Mission
from apps.server.planner import plan
from apps.server.sim import Sim

from .conftest import serving
from .test_planning import fixture
from .test_sim import Client


def next_state(client):
    state = client.read()
    client.ws.send(
        json.dumps(
            dict(
                v=1,
                type="heartbeat",
                studio=True,
                epoch=state["epoch"],
                ticket=state["ticket"],
            )
        )
    )
    return state


def until(client, phase):
    for _ in range(80):
        state = next_state(client)
        if state["phase"] == phase and "mission" in state:
            return state["mission"]["token"]
    raise AssertionError(state["phase"])


def test_bucket_roundtrip():
    d = fixture(strategy="parallel", haul=True, station=[1, 1], gallons=1, depth=0.003)
    s = Sim(d.scene)
    s.scale = 5
    m = Mission(d.scene, d.options)
    m.plan = plan(d)
    m.cells = list(m.plan["grid"]["base"])
    m.phase = "Ready"
    assert m.action("execute", True, 0) == "OK"
    for i in range(1, 5000):
        now = i * 0.05
        m.advance(s, now)
        assert d.scene.clear(s.truth)
        if m.phase == "Waiting for bucket":
            if m.stage == "dispatch":
                assert m.checkpoint and m.bucket >= m.capacity
                a = m.plan["segments"][m.index][0]
                crossing = m.plan["hits"][m.index][m.crossing - 1][0]
                assert abs(math.dist(a, m.checkpoint["pose"][:2]) - crossing) < 1e-7
                assert m.action("dispatch", True, now) == "OK"
            else:
                assert math.dist(s.truth[:2], [1, 1]) < 1e-6
                m.action("replace", True, now)
                assert m.phase == "Paused" and not m.bucket
                m.action("mission_resume", True, now)
        if m.phase == "Completed":
            break
    assert m.phase == "Completed" and m.replacements > 1
    assert abs(m.stats()["covered"] - m.plan["routes"][0]["covered"]) < 1.0
    assert m.total <= 33 * 0.003 * 1000 * 0.8 * 1.2


def test_mission_lifecycle(tmp_path):
    with serving(tmp_path) as server:
        a, b = Client(server), Client(server)
        a.send("take")
        assert a.send("save_mission", name="A", options={}) == "Mission saved"
        assert a.send("plan", options={}) == "Planning"
        token = until(a, "Ready")
        assert a.send("execute", token=token) != "OK"
        assert a.send("execute", token=token, confirmed=True) == "OK"
        next_state(a)
        assert a.send("arm") != "OK" and a.send("motion") != "OK"
        assert a.send("mission_pause", token=token) == "OK"
        next_state(a)
        assert a.send("mission_resume", token=token, confirmed=True) == "OK"
        next_state(a)
        assert a.send("event", label="Bucket full", id="bucket-123") == "Recorded"
        until(a, "Waiting for bucket")
        assert a.send("replace", token=token) == "OK"
        until(a, "Paused")
        assert a.send("mission_resume", token=token, confirmed=True) == "OK"
        assert b.send("stop") == "Stopped"
        until(a, "Interrupted")
        assert a.send("mission_resume", token=token, confirmed=True) != "OK"
        assert a.send("plan", options={}) == "Planning"
        token = until(a, "Ready")
        assert a.send("execute", token=token, confirmed=True) == "OK"
        a.ws.close()
        until(b, "Interrupted")
        assert not b.s["taken"] and not b.s["moving"]
        b.ws.close()
    with serving(tmp_path) as server:
        c = Client(server)
        assert c.s["phase"] == "Draft" and not c.s["armed"]
        c.send("take")
        assert c.send("load_mission", name="A", confirmed=True).startswith("Loaded")
        next_state(c)
        assert c.send("plan", options={}) == "Planning"
        token = until(c, "Ready")
        assert c.send("configure", scene={"shapes": []}) == "Scenario ready"
        next_state(c)
        assert c.send("execute", token=token, confirmed=True) != "OK"
        c.ws.close()


def test_cancel_and_expiry(server):
    a = Client(server)
    a.send("take")
    a.send("plan", options={"passes": 5})
    assert a.send("stop") == "Stopped"
    until(a, "Interrupted")
    a.send("plan", options={"strategy": "parallel"})
    token = until(a, "Ready")
    assert a.send("execute", token=token, confirmed=True) == "OK"
    time.sleep(1.3)
    for _ in range(16):
        if a.read()["phase"] == "Interrupted":
            break
    assert a.s["phase"] == "Interrupted" and not a.s["moving"]
    a.ws.close()


def test_stop_revokes_ready_plan_and_import_is_draft(server):
    a = Client(server)
    a.send("take")
    definition = fixture().model_dump()
    assert a.send("import_mission", definition=definition, confirmed=True).startswith(
        "Loaded"
    )
    until(a, "Draft")
    assert a.send("plan", options={}) == "Planning"
    token = until(a, "Ready")
    assert a.send("stop") == "Stopped"
    until(a, "Interrupted")
    assert a.send("execute", token=token, confirmed=True) != "OK"
    a.ws.close()


def test_candidate_selection_is_verified_and_revokes_old_token(server):
    a = Client(server)
    a.send("take")
    assert a.send("plan", options={"passes": 2}) == "Planning"
    old = until(a, "Ready")
    route = a.s["plan"]["routes"][3]
    assert route["diagram"][1].startswith("M")
    assert a.send("choose_route", candidate=3, token="invalid") != "Planning"
    assert a.send("choose_route", candidate=3, token=old) == "Planning"
    new = until(a, "Ready")
    assert old != new and a.s["plan"]["selected"] == 3
    assert a.s["plan"]["routes"][3] == route
    assert not a.s["moving"]
    assert a.send("execute", token=old, confirmed=True) != "OK"
    assert a.send("execute", token=new, confirmed=True) == "OK"
    assert a.send("choose_route", candidate=0, token=new) != "Planning"
    a.send("stop")
    a.ws.close()
