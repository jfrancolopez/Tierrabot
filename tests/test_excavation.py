import math
import random
import resource
import time
from itertools import product

import pytest
from shapely.geometry import LineString

from apps.server.mission import Mission
from apps.server.mission_config import Definition, Design, Options, Terrain
from apps.server.planner import Space, compare, placement, plan
from apps.server.scenario import PlacementDraft, Robot, Scenario, Shape
from apps.server.sim import Sim
from apps.server.terrain import Ground


@pytest.mark.parametrize("x,y", list(product([0.4, 4.6], [0.4, 6.2])))
@pytest.mark.parametrize("size", [0.5, 0.6, 0.7])
def test_place(x, y, size):
    scene = PlacementDraft(
        start=[x, y, 0], robot=Robot(length=size, width=size - 0.1, axle=-0.03)
    )
    o = Options(edge=0.1, width=size - 0.15, offset=size / 2)
    result = placement(scene, o)
    assert result["shift"] > 0
    start = result["start"]
    assert scene.clear(start, scene.margin)
    assert (
        min(start[0], 5 - start[0], start[1], 6.6 - start[1]) >= result["radius"] + 0.1
    )
    Space(scene, o, start)
    assert placement(scene.model_copy(update={"start": start}), o)["shift"] == 0


def test_placement_avoids_restrictions():
    draft = PlacementDraft(
        shapes=[Shape(kind="circle", x=0.5, y=0.5, width=0.5, height=0.5)]
    )
    opt = Options(restricted=[[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]])
    start = placement(draft, opt)["start"]
    assert max(start[:2]) > 1.3 and draft.start == [0.4, 0.4, 0]
    Space(draft, opt, start)


@pytest.mark.parametrize(
    "passes,distance,turns,percent",
    [(1, 90.65, 29, 82.17), (2, 142.77, 47, 82.70), (3, 214.15, 70, 82.70)],
)
def test_measured_fixture(passes, distance, turns, percent):
    scene = Scenario(
        shapes=[],
        robot=Robot(length=0.6, width=0.5, conveyor=0.45),
        start=[0.5, 0.5, 0],
    )
    d = Definition(
        scene=scene,
        options=Options(width=0.45, offset=0.25, overlap=0.15, edge=0.1, passes=passes),
    )
    r = plan(d)
    best = r["routes"][0]
    assert round(best["distance"], 2) == distance and best["turns"] == turns
    assert round(best["percent"], 2) == percent
    assert best["covered"] + sum(r["losses"].values()) == pytest.approx(33)
    if passes == 3:
        assert r["gain"] < 1e-7
    if passes == 1:
        assert r["losses"]["alternative"] > 0
        d.options.recovery = True
        recovered = plan(d)
        assert (
            recovered["radius"] == r["radius"]
            and recovered["routes"][0]["covered"] > best["covered"]
        )


@pytest.mark.parametrize(
    "surface", ["flat", "slope", "depression", "hill", "uneven", "custom"]
)
def test_terrain(surface):
    terrain = Terrain(surface=surface, elevations=[[0.02, 0.03], [-0.01, 0.04]])
    d = Definition(
        scene=Scenario(shapes=[]),
        options=Options(terrain=terrain, strategy="parallel", recut=True, depth=0.06),
    )
    r = plan(d)
    g = Ground(r["ground"], r["grid"])
    if surface == "flat":
        assert g.volume == pytest.approx(33 * 0.1016)
    assert r["ground"] == plan(d)["ground"]
    for i in range(len(g.initial)):
        for lap in range(4):
            g.remove(i, lap, d.options)
            assert g.remove(i, lap, d.options) == 0
    assert min(g.remaining) >= 0 and g.removed == pytest.approx(g.volume)
    assert g.stats()["remaining"] >= 0
    assert max(g.passes) <= 3
    for i in range(0, len(g.initial), 13):
        cell = g.cell(i)
        assert cell["target"] <= cell["current"] <= cell["initial"]
        assert cell["confidence"] == "synthetic only"


@pytest.mark.parametrize("seed", [1301, 1302, 1303, 1304, 1305, 1306, 1307, 1308])
def test_random_paths(seed):
    rng = random.Random(seed)
    shapes = [
        Shape(
            kind=rng.choice(["circle", "rectangle"]),
            x=rng.uniform(1.3, 4),
            y=rng.uniform(1.5, 5),
            width=0.35,
            height=0.42,
        )
        for _ in range(3)
    ]
    scene = Scenario(seed=seed, shapes=shapes, start=[0.65, 0.65, 0])
    opt = Options(
        strategy="parallel",
        angle=rng.random() * math.pi,
        auto_angle=False,
        restricted=[
            [[3, 5.6], [4, 5.8], [4, 6.1], [3, 5.9], [3, 5.6]],
            [[0, 2], [0.45, 2], [0.45, 3], [0, 3], [0, 2]],
        ],
    )
    result = plan(Definition(scene=scene, options=opt))
    space = Space(scene, opt, scene.start)
    for a, b, _, _ in result["segments"]:
        assert space.work.covers(LineString([a, b]).buffer(space.radius)), seed


def test_bounded_soak():
    start = time.perf_counter()
    cpu = time.process_time()
    d = Definition(
        scene=Scenario(width=2, height=2, shapes=[]),
        options=Options(
            strategy="parallel", passes=2, recut=True, depth=0.005, gallons=1
        ),
    )
    for run in range(15):
        m = Mission(d.scene, d.options)
        m.plan = plan(d)
        m.phase = "Ready"
        sim = Sim(d.scene)
        sim.scale = 5
        m.action("execute", True, 0)
        for n in range(1, 2000):
            now = n * 0.05
            before = m.ground.removed
            working = m.plan["segments"][m.index][2]
            m.advance(sim, now)
            if not working:
                assert m.ground.removed == before
            if m.phase == "Waiting for bucket":
                m.action("replace", True, now)
                m.action("mission_resume", True, now)
            if m.phase == "Completed":
                break
        assert m.phase == "Completed" and m.replacements > 1
        assert m.total == pytest.approx(m.ground.removed * 1000 * 0.8 * 1.2)
        assert max(m.ground.passes) == 2
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        if run == 1:
            baseline = rss
    assert rss - baseline < 64 * 1024
    print(
        "15 missions",
        time.perf_counter() - start,
        "wall",
        time.process_time() - cpu,
        "cpu",
        rss,
        "KiB peak",
        rss - baseline,
        "KiB growth",
    )


def test_design_limits():
    rows = [
        compare(
            PlacementDraft(),
            Options(),
            Design(name=str(x), length=x, width=x - 0.1, conveyor=x - 0.15),
        )
        for x in (0.5, 0.6, 0.7)
    ]
    assert rows[0]["total"] > rows[2]["total"]
    assert rows[0]["seconds"] > rows[2]["seconds"]
    assert all(0 <= r["total"] <= r["reachable"] <= 100 for r in rows)
    with pytest.raises(ValueError, match="40,000"):
        plan(
            Definition(
                scene=Scenario(), options=Options(terrain=Terrain(resolution=0.01))
            )
        )
