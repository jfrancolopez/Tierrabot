"""Offline geometry worker. Only typed inputs and computed geometry cross the pipe."""

import heapq
import json
import math
import sys
from itertools import pairwise

import numpy as np
import shapely as sh
from shapely.affinity import rotate
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import nearest_points

from .mission_config import Definition, Design, Options
from .scenario import PlacementDraft, Robot, Scenario


def polygon(coords, room):
    if coords[0] != coords[-1] or len(set(map(tuple, coords[:-1]))) != len(coords) - 1:
        raise ValueError("Close the polygon and remove duplicate vertices")
    p = Polygon(coords)
    if not p.is_valid or not p.area or not room.covers(p):
        raise ValueError("Crossing, empty or out-of-room polygon")
    return p


class Space:
    """All headings fit at every point in the eroded component, including pivots."""

    def __init__(self, scene, opt, start, place=False):
        self.opt = opt
        self.scene = scene
        self.start = tuple(start[:2])
        self.heading = start[2]
        r = scene.robot
        room = box(0, 0, scene.width, scene.height)
        zone = polygon(opt.boundary, room) if opt.boundary else room
        obstacles = [polygon(ring, room) for ring in opt.restricted]
        for obj in scene.shapes:
            x, y = obj.x, obj.y
            a, b = obj.half
            # Circumscribe disks rather than inscribing an unsafe approximation.
            obstacles.append(
                box(x - a, y - b, x + a, y + b)
                if obj.kind == "rectangle"
                else Point(x, y).buffer(a / math.cos(math.pi / 64), quad_segs=16)
            )
        blocked = sh.union_all(obstacles)
        self.work = zone.difference(blocked)
        self.zone = zone
        self.obstacles = obstacles
        self.blocked = blocked
        self.radius = (
            max(
                math.hypot(r.length / 2, r.width / 2),
                math.hypot(opt.width / 2, opt.offset),
            )
            + abs(r.axle) * 2
        )
        if self.radius > opt.turn_radius:
            raise ValueError("Required pivot envelope exceeds turn radius limit")

        # GEOS round joins use chords. Inflate by the secant of half a chord angle.
        def inflate(d):
            return d / math.cos(math.pi / 32) + 0.0001

        inner = zone.buffer(-inflate(self.radius + opt.edge), quad_segs=8)
        inner = inner.difference(
            blocked.buffer(inflate(self.radius + opt.margin), quad_segs=8)
        )
        parts = [p for p in sh.get_parts(inner) if p.area > 1e-7]
        self.components = inner
        if place:
            c, s = abs(math.cos(start[2])), abs(math.sin(start[2]))
            dx = (c * r.length + s * r.width) / 2 + scene.margin
            dy = (s * r.length + c * r.width) / 2 + scene.margin
            if dx * 2 > scene.width or dy * 2 > scene.height:
                raise ValueError("No placement with the scenario wall margin")
            allowed = inner.intersection(
                box(dx, dy, scene.width - dx, scene.height - dy)
            )
            if allowed.is_empty:
                raise ValueError("No valid pivot location")
            if not allowed.covers(Point(self.start)):
                self.start = tuple(
                    nearest_points(allowed, Point(self.start))[0].coords[0]
                )
                if not inner.covers(Point(self.start)):
                    self.start = tuple(
                        nearest_points(allowed.buffer(-1e-6), Point(self.start))[
                            0
                        ].coords[0]
                    )
        self.safe = next((p for p in parts if p.covers(Point(self.start))), None)
        if self.safe is None:
            raise ValueError(
                "Start outside allowed pivot area: check tool, margins and passages"
            )
        self.disconnected = len(parts) - 1
        self.reach = self.work.intersection(
            self.safe.buffer(
                inflate(math.hypot(opt.offset, opt.width / 2)), quad_segs=8
            )
        )
        self.station = tuple(opt.station) if opt.station is not None else self.start
        if not place and not self.safe.covers(Point(self.station)):
            raise ValueError("Station unreachable from start")
        sh.prepare(self.safe)
        self.vertices = [
            tuple(pt)
            for ring in [self.safe.exterior, *self.safe.interiors]
            for pt in list(ring.coords)[:-1]
        ]
        if len(self.vertices) > 650:
            raise ValueError("Too many buffered vertices; simplify the zone")
        self.graph = {}
        self.paths = {}

    def visible(self, a, b):
        return a == b or self.safe.covers(LineString([a, b]))

    def neighbors(self, a):
        if a not in self.graph:
            others = [b for b in self.vertices if a != b]
            visible = sh.covers(self.safe, sh.linestrings([[a, b] for b in others]))
            self.graph[a] = [
                (b, math.dist(a, b)) for b, ok in zip(others, visible) if ok
            ]
        return self.graph[a]

    def path(self, a, b):
        if a == b:
            return []
        if (a, b) in self.paths:
            return self.paths[a, b]
        if self.visible(a, b):
            return [b]
        # A* over visible polygon vertices, with an exact final line-of-sight edge.
        todo = [(math.dist(a, b), 0.0, a)]
        cost = {a: 0.0}
        parent = {}
        while todo:
            _, g, v = heapq.heappop(todo)
            if g > cost[v]:
                continue
            if self.visible(v, b):
                path = [b]
                while v != a:
                    path.append(v)
                    v = parent[v]
                self.paths[a, b] = path[::-1]
                self.paths[b, a] = path[1:] + [a]
                return path[::-1]
            for w, d in self.neighbors(v):
                if g + d < cost.get(w, math.inf):
                    cost[w] = g + d
                    parent[w] = v
                    heapq.heappush(todo, (g + d + math.dist(w, b), g + d, w))
        raise ValueError("No verified connector")

    def lanes(self, angle, shift=0):
        # Rotate a slightly inset polygon so inverse rotation cannot leave the
        # validated component due to floating-point endpoint roundoff.
        rotated = rotate(
            self.safe.buffer(-0.0001), -angle, origin=(0, 0), use_radians=True
        )
        if rotated.is_empty:
            return []
        x, y, u, v = rotated.bounds
        count = math.ceil((v - y) / (self.opt.width * (1 - self.opt.overlap))) + 1
        if count > 200:
            raise ValueError("Too many lanes; reduce overlap or zone size")
        c, s = math.cos(angle), math.sin(angle)

        def point(a, b):
            return (a * c - b * s, a * s + b * c)

        lines = []
        for i, h in enumerate(np.linspace(y + 1e-6, v - 1e-6, count)):
            h += shift * (v - y) / (count - 1)
            if h >= v:
                continue
            cut = rotated.intersection(LineString([(x - 1, h), (u + 1, h)]))
            row = sorted(
                [
                    tuple(point(*p) for p in (line.coords[0], line.coords[-1]))
                    for line in sh.get_parts(cut)
                    if line.length > 0.002
                ],
                key=lambda ab: ab[0][0] * c + ab[0][1] * s,
            )
            lines.extend(reverse(row) if i % 2 else row)
        return lines

    def perimeter(self):
        return [
            (a, b)
            for ring in [self.safe.exterior, *self.safe.interiors]
            for a, b in pairwise(ring.coords)
            if a != b
        ]

    def chain(self, at, lines, n):
        segments = []
        for a, b in lines:
            for p in self.path(at, a):
                segments.append((at, p, False, n))
                at = p
            if not self.visible(a, b):
                raise ValueError("Unsafe working segment")
            segments.append((a, b, True, n))
            at = b
        return segments


def reverse(lines):
    return [(b, a) for a, b in reversed(lines)]


def sweep(a, b, opt):
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    x, y = opt.offset * dx / length, opt.offset * dy / length
    return LineString([(a[0] + x, a[1] + y), (b[0] + x, b[1] + y)]).buffer(
        opt.width / 2, cap_style="flat"
    )


def metrics(space, segments, prior):
    opt = space.opt
    robot = space.scene.robot
    distance = empty = rotation = 0.0
    turns = reposition = 0
    heading = space.heading
    working = False
    strips = []
    for a, b, work, _ in segments:
        length = math.dist(a, b)
        angle = math.atan2(b[1] - a[1], b[0] - a[0])
        delta = abs(math.remainder(angle - heading, math.tau))
        turns += int(delta > 1e-5)
        rotation += delta
        heading = angle
        distance += length
        if work:
            strips.append(sweep(a, b, opt))
        else:
            empty += length
            reposition += int(working)
        working = work
    union = sh.union_all([prior, *strips])
    area = space.work.area
    covered = union.area
    overlap = max(0, sum(p.area for p in strips) + prior.area - covered)
    duration = distance / robot.speed + rotation / robot.turn
    station = sum(
        sum(math.dist(u, v) for u, v in pairwise([a, *space.path(a, space.station)]))
        for a, _, work, _ in segments
        if work
    ) / max(1, len(strips))
    ref = area / opt.width
    costs = dict(
        missed=max(0, 1 - covered / area) + max(0, opt.target / 100 - covered / area),
        distance=distance / ref,
        empty=empty / ref,
        turns=turns * opt.width / ref,
        duration=duration * robot.speed / ref,
        overlap=overlap / area,
        reposition=reposition * opt.width / ref,
        station=station / math.hypot(space.scene.width, space.scene.height),
    )
    weights = opt.weights.model_dump()
    score = sum(weights[k] * v for k, v in costs.items()) / sum(weights.values())
    return dict(
        distance=distance,
        empty=empty,
        turns=turns,
        duration=duration,
        covered=covered,
        overlap=overlap,
        percent=100 * covered / area,
        score=score,
        costs=costs,
        station=station,
        reposition=reposition,
    ), union


def cleanup(lines, covered, opt):
    if covered.is_empty:
        return lines
    sh.prepare(covered)
    return [
        (a, b) for a, b in lines if sweep(a, b, opt).difference(covered).area > 1e-6
    ]


def travel(segments):
    return sum(math.dist(a, b) for a, b, work, _ in segments if not work)


def candidate(space, kind, angle, flip, prior, lanes):
    opt = space.opt
    rows = lanes[angle]
    other = lanes[1 - angle]
    if flip:
        rows, other = reverse(rows), reverse(other)
    if kind == "perimeter":
        rows = space.perimeter() + rows
    if kind == "crosshatch":
        rows = rows + other
    if kind == "cleanup":
        rows = cleanup(rows, prior, opt)
    if not rows:
        return None
    segments = []
    previous = rows
    at = space.start
    saved = 0.0
    for n in range(1, opt.passes + 1):
        choices = [rows]
        if n > 1:
            if opt.repeat == "reverse":
                choices = [reverse(previous)]
            elif opt.repeat == "alternate":
                order = other if n % 2 == 0 else lanes[angle]
                choices = [order, reverse(order)]
            elif opt.repeat in ("nearest", "missed"):
                choices = [rows, reverse(rows), other, reverse(other)]
                if opt.repeat == "missed":
                    done = sh.union_all(
                        [prior, *[sweep(a, b, opt) for a, b, w, _ in segments if w]]
                    )
                    choices = [cleanup(l, done, opt) for l in choices]
        options = []
        heading = (
            space.heading
            if not segments
            else math.atan2(at[1] - segments[-1][0][1], at[0] - segments[-1][0][0])
        )
        for lines in choices:
            if not lines:
                continue
            path = space.chain(at, lines, n)
            a, b = path[0][:2]
            turn = abs(
                math.remainder(math.atan2(b[1] - a[1], b[0] - a[0]) - heading, math.tau)
            )
            value = (
                travel(path) + turn * space.scene.robot.speed / space.scene.robot.turn
            )
            if n > 1 and opt.repeat == "missed":
                value -= (
                    sh.union_all([sweep(a, b, opt) for a, b in lines])
                    .difference(done)
                    .area
                    / opt.width
                )
            options.append((value, path, lines))
        if not options:
            break
        _, path, previous = min(options, key=lambda entry: entry[0])
        if n > 1:
            saved += travel(space.chain(at, rows, n)) - travel(path)
        segments.extend(path)
        if len(segments) > 1600:
            raise ValueError("Plan exceeds 1600 segments; split into zones")
        at = path[-1][1]
    if not segments:
        return None
    if opt.recovery:
        # Try inward and outward perimeter directions, perpendicular lanes
        # and half-pitch offsets. Only pay for edges with new swath.
        done = sh.union_all(
            [prior, *[sweep(a, b, opt) for a, b, w, _ in segments if w]]
        )
        pool = space.perimeter() + lanes[0] + lanes[1]
        for j in range(2):
            pool += space.lanes(opt.angle + j * math.pi / 2, 0.5)
        if len(pool) > 400:
            raise ValueError("Simplify zone for recovery")
        extras = []
        for a, b in pool + reverse(pool):
            strip = sweep(a, b, opt)
            gain = strip.difference(done).area
            if gain > 0.001:
                extras.append((gain / math.dist(a, b), a, b, strip))
        for _, a, b, strip in sorted(extras, key=lambda e: -e[0]):
            if len(segments) >= 1600:
                break
            gain = strip.difference(done).area
            if gain <= 0.001:
                continue
            path = space.chain(at, [(a, b)], segments[-1][3])
            if len(segments) + len(path) > 1600 or gain < 0.005 * (
                travel(path) + math.dist(a, b)
            ):
                continue
            segments.extend(path)
            at = b
            done = done.union(strip)
    summary, union = metrics(space, segments, prior)
    summary.update(
        strategy=kind,
        angle=(math.degrees(opt.angle) + angle * 90) % 180,
        reverse=flip,
        saved=saved,
        passes=segments[-1][3],
    )
    return summary, segments, union


def raster(space, segments, prior, union):
    """Precompute ordered cell crossings so the live control ticker never runs GEOS."""
    scene = space.scene
    terrain = space.opt.terrain
    step = terrain.resolution
    cols, rows = math.ceil(scene.width / step), math.ceil(scene.height / step)
    if cols * rows > 40000:
        raise ValueError("Terrain exceeds 40,000 cells; increase resolution spacing")
    y, x = np.mgrid[:rows, :cols]
    x, y = (x.ravel() + 0.5) * step, (y.ravel() + 0.5) * step
    cells = np.full(x.shape, "r")
    for shape, code in [
        (space.work, "x"),
        (space.reach, "m"),
        (union, "."),
        (prior, "1"),
    ]:
        cells[sh.contains_xy(shape, x, y)] = code
    u, v = x / scene.width, y / scene.height
    z = np.zeros_like(x)
    if terrain.surface == "slope":
        z = 2 * u - 1
    elif terrain.surface in ("hill", "depression"):
        z = np.exp(-20 * ((u - 0.5) ** 2 + (v - 0.5) ** 2)) * (
            1 if terrain.surface == "hill" else -1
        )
    elif terrain.surface == "uneven":
        z = np.random.default_rng(scene.seed).uniform(-1, 1, len(x))
    z *= terrain.relief
    if terrain.surface == "custom":
        values = np.asarray(terrain.elevations)
        h, w = values.shape
        z = values[
            np.minimum((v * h).astype(int), h - 1),
            np.minimum((u * w).astype(int), w - 1),
        ]
    z[cells == "r"] = -terrain.target_depth
    hits = []
    total = 0
    for a, b, work, _ in segments:
        if not work:
            hits.append([])
            continue
        length = math.dist(a, b)
        c, s = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        along = (x - a[0]) * c + (y - a[1]) * s - space.opt.offset
        across = np.abs((y - a[1]) * c - (x - a[0]) * s)
        indices = np.where(
            (along >= 0) & (along <= length) & (across <= space.opt.width / 2)
        )[0]
        total += len(indices)
        if total > 450000:
            raise ValueError(
                "Too many cell crossings; use a coarser grid or fewer passes"
            )
        hits.append(sorted((float(along[i]), int(i)) for i in indices))
    return (
        dict(cell=step, cols=cols, base="".join(cells)),
        hits,
        dict(elevation=z.tolist(), target=-terrain.target_depth),
    )


def diagram(scene, segments):
    """Compact first-pass thumbnail coordinates; never used for execution."""
    scale = 120 / max(scene.width, scene.height)

    def point(p):
        return f"{round(p[0] * scale)},{round((scene.height - p[1]) * scale)}"

    paths = [[], []]
    for a, b, work, lap in segments:
        if lap != 1:
            break
        paths[int(work)].append(f"M{point(a)}L{point(b)}")
    return ["".join(parts) for parts in paths]


def plan(definition, start=None, cuts=(), selection=None):
    scene, opt = definition.scene, definition.options
    space = Space(scene, opt, start or scene.start)
    prior = sh.union_all(
        [sweep(a, b, opt) for a, b in cuts if math.dist(a, b) > 1e-8]
    ).intersection(space.work)
    lanes = [space.lanes(opt.angle + i * math.pi / 2) for i in range(2)]
    candidates = []
    for kind in (
        ["parallel", "perimeter", "crosshatch", "cleanup"]
        if opt.strategy == "compare"
        else [opt.strategy]
    ):
        for angle in range(2 if opt.auto_angle else 1):
            for flip in (False, True):
                entry = candidate(space, kind, angle, flip, prior, lanes)
                if entry:
                    candidates.append(entry)
    if not candidates:
        raise ValueError("No remaining reachable lanes")
    candidates.sort(key=lambda item: item[0]["score"])
    for summary, path, _ in candidates:
        summary["diagram"] = diagram(scene, path)
    selected = 0
    if selection is not None:
        selected = next(
            (i for i, (summary, _, _) in enumerate(candidates) if summary == selection),
            None,
        )
        if selected is None:
            raise ValueError("Candidate changed; compare routes again")
    _, segments, union = candidates[selected]
    grid, hits, ground = raster(space, segments, prior, union)
    last = segments[-1][3]
    earlier = sh.union_all(
        [prior, *[sweep(a, b, opt) for a, b, w, n in segments if w and n < last]]
    )
    gain = union.difference(earlier).area
    outside = space.work.difference(space.reach)
    tip = math.hypot(opt.width / 2, opt.offset)
    separated = outside.intersection(space.components.buffer(tip))
    rest = outside.difference(separated)
    walls = rest.difference(space.zone.buffer(-opt.edge))
    rest = rest.difference(walls)
    obstacles = rest.intersection(space.blocked.buffer(space.radius + opt.margin))
    # Only call an uncovered patch demonstrably reachable when a second
    # checked candidate actually sweeps it. The dilated envelope alone
    # cannot guarantee a productive approach at the required heading.
    missed = space.reach.difference(union)
    alternatives = sh.union_all([shape for _, _, shape in candidates])
    proven = missed.intersection(alternatives)
    losses = dict(
        disconnected=separated.area,
        wall=walls.area,
        obstacle=obstacles.area,
        pivot=rest.difference(obstacles).area,
        alternative=proven.area,
        uncertain=missed.difference(proven).area,
    )
    # A full bucket returns along the current verified segment to its first
    # endpoint, then along a prevalidated path to the station. Same edges back.
    hauls = [
        space.path(a, space.station) if opt.haul else [] for a, _, work, _ in segments
    ]
    return dict(
        routes=[x[0] for x in candidates],
        selected=selected,
        segments=segments,
        grid=grid,
        ground=ground,
        losses=losses,
        gain=gain,
        hits=hits,
        hauls=hauls,
        area=space.work.area,
        reachable=space.reach.area,
        disconnected=space.disconnected,
        radius=space.radius,
        initial=prior.area,
    )


def placement(scene, opt):
    space = Space(scene, opt, scene.start, place=True)
    start = [*space.start, scene.start[2]]
    Scenario.model_validate(scene.model_dump() | {"start": start})
    return dict(
        start=start, radius=space.radius, shift=math.dist(space.start, scene.start[:2])
    )


def compare(scene, opt, design):
    from .terrain import Ground

    robot = Robot.model_validate(
        scene.robot.model_dump()
        | dict(
            length=design.length,
            width=design.width,
            conveyor=design.conveyor,
            track=min(scene.robot.track, design.width),
        )
    )
    draft = scene.model_copy(update={"robot": robot})
    settings = opt.model_copy(update=dict(width=design.conveyor))
    start = placement(draft, settings)["start"]
    model = Scenario.model_validate(draft.model_dump() | dict(start=start))
    result = plan(Definition(scene=model, options=settings))
    space = Space(model, settings, start)
    ground = Ground(result["ground"], result["grid"])
    route = result["routes"][0]
    for edge, hits in zip(result["segments"], result["hits"]):
        for _, i in hits:
            ground.remove(i, edge[3], settings)
    gaps = []
    for i, a in enumerate(space.obstacles):
        for b in [space.zone.boundary, *space.obstacles[:i]]:
            p, q = nearest_points(a, b)
            gap = p.distance(q)
            if gap and space.safe.intersects(LineString([p, q])):
                gaps.append(gap)
    litres = ground.removed * 1000 * opt.efficiency * opt.expansion
    return dict(
        name=design.name,
        total=route["percent"],
        reachable=100 * route["covered"] / result["reachable"],
        area=result["area"],
        reachArea=result["reachable"],
        inaccessible=result["area"] - result["reachable"],
        distance=route["distance"],
        turns=route["turns"],
        empty=route["empty"],
        seconds=route["duration"],
        working=route["distance"] - route["empty"],
        trips=math.ceil(litres / (opt.gallons * 3.785411784 * opt.fill)),
        turnSpace=2 * space.radius,
        passage=min(gaps, default=min(scene.width, scene.height)),
        remaining=ground.stats()["remaining"],
    )


def analyze(request):
    scene = PlacementDraft.model_validate(request["draft"])
    opt = Options.model_validate(request["options"])
    if not request["designs"]:
        return placement(scene, opt)
    rows = []
    for item in request["designs"]:
        design = Design.model_validate(item)
        try:
            rows.append(compare(scene, opt, design))
        except (ValueError, sh.GEOSException) as exc:
            rows.append(dict(name=design.name, error=str(exc)[:150]))
    return dict(rows=rows)


if __name__ == "__main__":
    import resource

    resource.setrlimit(resource.RLIMIT_AS, (768 * 1024**2, 768 * 1024**2))
    resource.setrlimit(resource.RLIMIT_CPU, (18, 18))
    try:
        request = json.load(sys.stdin)
        result = (
            analyze(request)
            if "draft" in request
            else plan(
                Definition.model_validate(request["definition"]),
                request["start"],
                request["cuts"],
                request.get("selection"),
            )
        )
        json.dump(result, sys.stdout, allow_nan=False, separators=(",", ":"))
    except (ValueError, sh.GEOSException, MemoryError) as exc:
        json.dump({"error": str(exc)[:180] or "Planning resource limit"}, sys.stdout)
