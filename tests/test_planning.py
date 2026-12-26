import math

import pytest
from shapely.geometry import LineString
from shapely.ops import unary_union

from apps.server.mission_config import Definition, Options
from apps.server.planner import Space, plan, sweep
from apps.server.scenario import Scenario, Shape


def fixture(shapes=None, **kw):
    return Definition(scene=Scenario(shapes=shapes or []), options=Options(**kw))


def check(d):
    result = plan(d)
    space = Space(d.scene, d.options, d.scene.start)
    strips = []
    at = tuple(d.scene.start[:2])
    for i, (a, b, work, n) in enumerate(result["segments"]):
        assert a == at and space.safe.covers(LineString([a, b]))
        assert space.work.covers(LineString([a, b]).buffer(space.radius))
        if work:
            strips.append(sweep(a, b, d.options))
            current = a
            for point in result["hauls"][i]:
                assert space.visible(current, point)
                current = point
        at = b
    assert unary_union(strips).area == pytest.approx(result["routes"][0]["covered"])
    return result


@pytest.mark.parametrize(
    "start",
    [
        [0.4, 0.4, 0],
        [4.6, 0.4, math.pi / 2],
        [0.4, 6.2, math.pi],
        [4.6, 6.2, 3 * math.pi / 2],
    ],
)
def test_demo(start):
    d = Definition(scene=Scenario(start=start), options=Options())
    result = check(d)
    assert result["area"] == pytest.approx(32.64)
    assert len(result["routes"]) == 16
    assert result["routes"] == plan(d)["routes"]


def test_repeat():
    low = check(fixture(strategy="parallel", width=0.3, overlap=0.3))
    high = check(fixture(strategy="parallel", width=0.41, overlap=0.05))
    assert low["area"] == 33
    assert len(low["segments"]) > len(high["segments"])
    for mode in ["same", "reverse", "alternate", "nearest", "missed"]:
        r = check(fixture(strategy="parallel", repeat=mode, passes=2))
        assert r["routes"][0]["passes"] == 2
        if mode == "nearest":
            assert r["routes"][0]["saved"] > 0
    assert check(fixture(strategy="crosshatch"))["routes"][0]["overlap"] > 0


def test_cleanup_retains_prior_cut_and_skips_finished_rows():
    d = fixture(strategy="cleanup", auto_angle=False)
    original = plan(d)
    work = [(a, b) for a, b, active, _ in original["segments"] if active]
    updated = plan(d, cuts=work[:4])
    assert updated["initial"] > 0
    assert sum(active for _, _, active, _ in updated["segments"]) < len(work)
    assert updated["routes"][0]["covered"] >= original["routes"][0]["covered"] - 1e-6


def test_shapes():
    piers = [
        Shape(kind=kind, x=x, y=2, width=0.4, height=0.4)
        for x, kind in [(1, "circle"), (3, "rectangle")]
    ]
    check(fixture(piers, station=[0.5, 1], haul=True, angle=math.pi / 6))
    check(fixture(boundary=[[0, 0], [4, 0], [4, 2], [2, 2], [2, 5], [0, 5], [0, 0]]))
    wall = Shape(kind="rectangle", x=2.5, y=3, width=0.2, height=6)
    r = check(fixture([wall]))
    assert r["disconnected"] == 1 and all(b[0] < 2.5 for a, b, *_ in r["segments"])
    with pytest.raises(ValueError):
        plan(fixture([wall], station=[4, 1]))
    with pytest.raises(ValueError):
        plan(fixture(width=2))
    with pytest.raises(ValueError):
        fixture([Shape(kind="circle", x=6, y=1, width=1, height=1)])


def test_exclusion_detour_and_selected_swath():
    ring = [[2, 1], [3, 1], [3, 5], [2, 5], [2, 1]]
    d = fixture(restricted=[ring], station=[4, 3], haul=True)
    result = check(d)
    assert result["area"] == pytest.approx(29)
    route = next(r for r in result["routes"] if r["strategy"] == "crosshatch")
    chosen = plan(d, selection=route)
    assert chosen["routes"][chosen["selected"]] == route
    strips = [sweep(a, b, d.options) for a, b, work, _ in chosen["segments"] if work]
    assert unary_union(strips).area == pytest.approx(route["covered"])
    with pytest.raises(ValueError, match="Candidate changed"):
        plan(d, selection={**route, "score": -1})
    with pytest.raises(ValueError, match="Station unreachable"):
        plan(fixture(restricted=[ring], station=[2.5, 3]))


@pytest.mark.parametrize(
    "ring",
    [
        [[0, 0], [4, 4], [0, 4], [4, 0], [0, 0]],
        [[0, 0], [4, 0], [4, 4], [0, 4], [1, 1]],
        [[0, 0], [4, 0], [4, 4], [4, 4], [0, 0]],
        [[1, 1], [4, 1], [4, 4], [1, 4], [1, 1]],
    ],
)
def test_invalid(ring):
    with pytest.raises(ValueError):
        plan(fixture(boundary=ring))
