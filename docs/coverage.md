# Studio coverage · simulation only

See [M2.6](m26.md) for automatic placement, recovery, synthetic excavation, robot design comparison and reproducible validation. Measurements below marked `164c1b9` describe the earlier implementation.

## Ten steps

1. Check `/health` for simulation and `actuation:false`. Open `/studio`, sign in and take control. Stay disarmed. Leave the red STOP accessible.
2. Duplicate Demo or choose Empty crawlspace. Save the start and scenario. Use normal simulation with no slip. Set the simulation speed before starting.
3. Expand **Coverage → Work zone & station**. Use the room or draw at least four distinct corners in order and close. Include the current pose. Add exclusions the same way. Alternatively import ordered boundary or exclusion marks; ordinary markers also participate.
4. For collection trips, choose **Draw Station** and tap a clear point, or use **Station here**. Enable travel under Bucket assumptions. Without travel, empty in place.
5. Set tool width, forward offset, lane angle, overlap, pivot limit and clearances. Check units. Set target, passes (1–10), repeat mode and cost weights. At least one weight must be positive.
6. Choose **Compare routes → Route comparison**. The cards show the first pass of the best candidate per strategy. Mint lines show working travel and violet lines show transfers. The scrollable table covers all passes. Choose a card or numbered row to check a different candidate. Wait for Ready and verify the rank on the map panel. Selection alone never starts travel. On a geometry error, inspect the start, margins, corridor widths and closed rings.
7. Review arrows, dashed connectors, pass numbers, work swath and missed regions. Preview animation moves a cursor only. Save or export the definition in Mission library. Keep exported geometry private.
8. Choose **Start simulation → Confirm motion**. Watch elapsed simulation time, covered area and volume. Pause before skipping the remainder of a working line; it will travel dry on that same path. Resume requires confirmation.
9. On **Bucket full**, verify zero motion and checkpoint. If configured, send to station and confirm motion. Confirm bucket emptied, then explicitly resume and confirm to return. At no point does replacing a bucket initiate travel.
10. Review missed and repeat colours, add Teach history observations and corrections, then try cleanup. STOP interrupts and requires a new plan. Release before handing off. Loading a saved or imported definition resets to a draft; generate and confirm again.

## Geometry and comparison

Metres, radians and counterclockwise headings are canonical. Closed simple work rings and up to 12 exclusion rings are clipped against the room's free area. Structural obstacles and exclusions are both forbidden. Circles are conservatively circumscribed. The all-heading radius is the larger of the chassis half-diagonal and offset tool tip distance, plus twice the absolute axle offset. Wall and obstacle clearances are added separately with a chord allowance. This sacrifices narrow passages. The pivot limit is an envelope constraint, not a car steering model.

Only the eroded component containing the start is eligible. Visibility graph A* connects endpoints and checks station access. Pivots fit everywhere on the route. Parallel lanes alternate direction; perimeter adds boundary circuits, crosshatch uses both axes and cleanup drops fully covered lines. Compare tries both ends and, by default, the perpendicular angle. Repeats can reuse the start, reverse, alternate axes, minimize connector travel plus initial turn time, or prioritize missed area. Savings compare empty travel with starting the chosen rows again. No global optimum is guaranteed.

Projected coverage uses the geometric union of forward-offset working strips and compatible earlier cuts, divided by work area after obstacle subtraction. Turns and transfers collect nothing. Lower score wins: sum of weighted costs divided by total weight. With reference distance D = work area / width, divide total and empty distances by D; multiply turns and reposition counts by width / D. Duration × speed / D includes pivots. Overlap is excess strip area / work area. Missed fraction adds any target shortfall. Station cost is mean checked distance from working starts to station (default: start) divided by room diagonal. ETA excludes bucket detours and waiting. A target is a preference, never a coverage guarantee.

## Execution and limitations

Route #1 is the lowest-cost candidate. The server recomputes a selection against the same stopped pose, cuts and settings, matches its metrics and first-pass diagram, then prepares the selected heatmap and station paths. The previous execution token expires. The confirmation identifies the selected rank and strategy. Saved definitions contain the planning settings; choose the alternative again after regenerating. Thumbnails are rounded illustrations. The worker checks the full precision geometry.

The worker has 18 CPU seconds, 22 seconds wall time and a 768 MiB address-space limit. Simplify beyond 650 buffered vertices, 200 lanes per orientation or 1,600 segments. The simulator follows ideal centreline pivots and translation at profile limits; manual trim, acceleration and wheel transients are outside this model. It requires aligned estimate and truth. A delayed ticker faults. Loss of control interrupts. Manual arming is separate.

Live heat uses the synthetic terrain cell centres, 5 cm apart by default. Green means one crossing, blue repeated, amber missed, grey outside estimated reach, red restricted. Sampling can miss thin features. The estimate of reachable area is an upper bound. Geometric coverage history uses up to the last 1,600 actual working strips on compatible replans with unchanged width and offset; resets and definition loads clear it. Skipped work earns no coverage. A new plan resets bucket counters. Saved drafts contain scenario and settings; export omits measured calibration. No checkpoints, authority or execution state survive restart.

Collected litres per eligible crossing = cell area × min(nominal depth, remaining depth) × efficiency × expansion × 1,000. Default collection counts new cells only. Repeat excavation permits one cut per cell per pass. Capacity is US gallons × 3.785411784 × usable fraction. The simulated pose stops at the crossing that fills the bucket, including at 5× speed. Volume is quantized to a whole cell and may exceed capacity by up to one cell. A station trip retraces the current line to its start, follows checked connectors and reverses to the checkpoint. All amounts are estimates. Teach observations are contextual notes; inspect the map and decide whether to change exclusions or run cleanup. They never authorize motion.

## Local measurements

Repeat comparison on the empty 33 m² fixture (`strategy="parallel"`, other defaults). One pass covered 85.09% with 4.35 m empty travel. At five and ten passes, `same` used 38.68 and 81.58 m empty travel at 85.09%. `nearest` used 24.71 and 46.17 m at 92.73%. `missed` finished after four productive passes in both runs: 20.42 m empty at 92.73%. The pass count is a maximum in missed mode.

Reproduce from the checkout with the native test dependencies:

```bash
OPENBLAS_NUM_THREADS=1 python3 - <<'PY'
from tests.test_planning import fixture
from apps.server.planner import plan
for n in (1, 5, 10):
    for mode in ("same", "nearest", "missed"):
        route = plan(fixture(strategy="parallel", passes=n, repeat=mode))["routes"][0]
        print(n, mode, route["passes"], round(route["empty"], 2), round(route["percent"], 2))
PY
```

Native Debian, disposable synthetic fixtures, default options, 16 candidates. Median of three fresh worker calls including startup, route diagrams and result decoding at `164c1b9`: empty 33 m² **357 ms**, Demo 32.64 m² **403 ms**; peak child RSS 64,628 KiB. Best candidate per strategy on Demo:

|Strategy|Union m²|Travel m|Empty m|Time s|Cost|
|---|---:|---:|---:|---:|---:|
|Parallel|26.646|88.495|10.934|169.4|0.399|
|Perimeter|28.813|119.821|17.211|227.3|0.396|
|Crosshatch|29.056|177.310|27.545|342.3|0.535|
|Cleanup, no prior cuts|26.646|88.495|10.934|169.4|0.399|

Perimeter won both fixtures. Final sampled vs geometric area: 29.981 vs 29.703 m² empty, 29.094 vs 28.813 m² Demo. Ten loopback observer STOP acknowledgements while planning ten passes: median 0.48 ms, max 0.56 ms. Chromium Drive at 390 × 844, 4.2 s hold: 85 ACKs, p95 1.3 ms, 9.88 telemetry frames/s averaging 563 bytes, 60 rendered frames/s, 1.9% of one server core, 54,868 KiB server RSS. These are local browser and process measurements; no phone, radio, container or actuator timing inferred.

## Operator checklist

- [ ] Confirm private origin, observer STOP, one owner and no actuation. On Drive inspect the network for absence of Studio assets.
- [ ] Compare empty, pier and concave zones; reject a crossed boundary, blocked station and oversized pivot. Verify inaccessible areas remain uncovered.
- [ ] Compare 1, 5 and 10 passes and cleanup after a partial run. Inspect overlays, bucket checkpoints, empty travel, swaps and return.
- [ ] Try pause, dry skip, STOP during planning and execution, tab background, lease loss and disconnect. Require explicit recovery. No motion on reconnect.
- [ ] Save, export, import and restart using disposable data. Check draft-only recovery, rejected malformed input and unchanged maps. Test backup and restore separately.
- [ ] Repeat on an authorized iPhone and laptop over trusted HTTPS. Record device, browser, latency and failures privately. Keep physical tests separate.
