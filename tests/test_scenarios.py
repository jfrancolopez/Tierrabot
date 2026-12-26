import math
import sqlite3
import urllib.request

import pytest

from apps.server.scenario import Robot, Scenario, Shape
from apps.server.sim import Sim

from .conftest import serving
from .test_sim import Client


@pytest.mark.parametrize(
    "x,y", [(0.4, 0.4), (4.6, 0.4), (0.4, 6.2), (4.6, 6.2), (1.35, 2.6)]
)
def test_start(x, y):
    sim = Sim(Scenario(start=[x, y, 0]))
    assert sim.pose == sim.truth == [x, y, 0]
    assert sim.trail == [sim.pose] and not sim.direction


def test_geometry():
    for start in [
        [0.3, 0.4, 0],
        [0.4, 0.4, math.pi / 4],
        [2.3, 3.3, 0],
        [1, 1, math.tau],
    ]:
        with pytest.raises(ValueError):
            Scenario(start=start)
    with pytest.raises(ValueError):
        Scenario(robot=Robot(length=1))
    for kind in ["rectangle", "circle"]:
        obj = Shape(kind=kind, x=1.5, y=1, width=0.4, height=0.4)
        scene = Scenario(width=3, height=2, shapes=[obj])
        assert scene.clear([1, 1, 0])
        assert not scene.clear([1, 1, math.pi / 4])
        assert scene.ray(0.5, 1, 0) == pytest.approx(0.8)
        obj.exclusion = True
        assert scene.ray(0.5, 1, 0) == 2.5 and not scene.clear([1.5, 1, 0])
        assert Sim(scene).ranges == [235, 235]


@pytest.mark.parametrize("scale", [0.25, 0.5, 1, 2, 5])
def test_real_deadline(scale):
    s = Sim()
    s.scale = scale
    s.move(0, "forward", 100, 200, True)
    s.advance(0.26)
    assert not s.direction and s.elapsed == pytest.approx(0.25 * scale, abs=0.01)
    assert s.scene.clear(s.truth)


def test_existing_db_and_scenario_isolation(tmp_path):
    with sqlite3.connect(tmp_path / "simulation.db") as db:
        db.execute("CREATE TABLE maps(rev INTEGER PRIMARY KEY,body TEXT)")
        db.execute(
            """INSERT INTO maps VALUES(1,'{"name":"Legacy","marks":[],"revision":1}')"""
        )
    with serving(tmp_path) as server:
        a = Client(server)
        assert a.send("take") == "OK"
        assert (
            a.send("configure", scene={"name": "East", "start": [2, 1, 1]})
            == "Scenario ready"
        )
        assert a.read()["truth"] == [2, 1, 1]
        assert a.send("arm") == "OK"
        assert a.send("reset").startswith("Disarm")
        assert a.send("motion", hold=True) == "OK"
        a.read()
        assert a.send("restart") == "Busy"
        assert a.send("pause") == "OK"
        assert not a.read()["armed"]
        assert a.send("arm") == "Resume first"
        assert a.send("restart") == "OK"
        state = a.read()
        assert state["elapsed"] == 0 and state["last"] is None
        assert state["pose"] == state["truth"] == [2, 1, 1] and len(state["trail"]) == 1
        assert a.send("select", name="Demo") == "Scenario ready"
        assert a.read()["pose"] == [0.4, 0.4, 0]
        a.ws.close()
    with serving(tmp_path) as server:
        a = Client(server)
        assert a.s["names"] == ["Legacy"]
        a.send("take")
        assert a.send("select", name="East") == "Scenario ready"
        assert a.read()["pose"] == [2, 1, 1]
        a.ws.close()


def test_routes_and_transfer(server):
    for path in ["", "drive", "studio", "diagnostics", "settings"]:
        with urllib.request.urlopen(server[0] + "/" + path) as r:
            assert b'id="root"' in r.read()
    for path in ["missing", "assets/missing.js", "ws"]:
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(server[0] + "/" + path)
        assert e.value.code == 404
    a, b = Client(server), Client(server)
    a.send("take")
    assert b.send("configure", scene={}) == "Observer"
    assert a.send("release") == "OK"
    b.read()
    assert b.send("take") == "OK" and not b.read()["armed"]
    a.ws.close()
    b.ws.close()


def test_circular_obstacle_and_repeatable_noise():
    obstacle = Shape(kind="circle", x=1.1, y=0.4, width=0.3, height=0.3)
    room = Scenario(shapes=[obstacle], robot=Robot(noise=0.01))
    a, b = Sim(room), Sim(room)
    for s in [a, b]:
        s.scale = 5
        s.move(0, "forward", 100, 500, False)
        s.advance(0.51)
        assert 0.68 < s.truth[0] < 0.71 and s.truth == s.pose
        assert room.clear(s.truth)
    assert a.ranges == b.ranges


def test_robot_profiles(tmp_path):
    with serving(tmp_path) as server:
        a = Client(server)
        a.send("take")
        assert (
            a.send(
                "configure",
                scene={"robot": {"name": "Test", "bucket_gal": 10, "axle": -0.1}},
                save_profile=True,
            )
            == "Scenario ready"
        )
        a.read()
        assert "Invalid" in a.send("configure", scene={"start": [0, 0, -1]})
        a.ws.close()
    with serving(tmp_path) as server:
        a = Client(server)
        assert a.s["scene"]["robot"]["axle"] == -0.1
        assert any(r["name"] == "Test" and r["bucket_gal"] == 10 for r in a.s["robots"])
        assert all(v is None for v in a.s["scene"]["robot"]["measured"].values())
        a.ws.close()
