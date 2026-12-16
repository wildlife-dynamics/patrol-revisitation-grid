"""Build the synthetic mock-IO fixtures for the test cases that run with `mock_io: true`.

    pixi run --manifest-path ecoscope-workflows-patrol-revisitation-grid-workflow/pixi.toml -e default \
        python dev/fixtures/build_mock_fixtures.py

Writes, into dev/mock-io/, what the three EarthRanger tasks would load, with the columns and types of
ecoscope's own fixtures:

- get-patrols.example-return.parquet: the patrols (get_patrols).
- get-patrol-observations-from-patrols-df.example-return.parquet: their track points, each with its
  leg's patrol_segment_id (get_patrol_observations_from_patrols_df).
- get-patrol-segments-from-patrols-df.example-return.parquet: their legs, with each leg's active
  time (get_patrol_segments_from_patrols_df).

Made-up patrols in a made-up patrol sector (about 26 x 22 km) over June 2025. Nothing comes from
EarthRanger; the tracks are drawn to look like patrolling does:

- Four ranger posts (a headquarters and three outposts) joined by winding tracks.
- 84 foot patrols ("Foot Patrol", foot_patrol): out from a post, or from a drop-off along a track,
  round an irregular loop of 5 to 13 km and back. Each post has a few usual directions, so the
  same ground is walked again and again, but never along exactly the same line. A fix every 5
  minutes at about 3 km/h. About a third stop for an hour halfway: two legs with a pause between,
  which Clip Tracks to Patrol Legs takes out.
- 30 vehicle patrols ("Vehicle Patrol", vehicle_patrol): along the tracks between posts at 20 to
  30 km/h, a fix every 3 minutes.

The tracks and the ground round the posts are visited most, the usual beats often and the far ends
of the loops rarely: a gradient on the map from many visits to few. Everything is generated
(seeded, so a re-run writes the same files). dev/pytest-cli.sh points the three tasks at these
files for every mock_io case. Re-run this script rather than editing the files.
"""

from __future__ import annotations

import math
import random
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely.geometry import Point

OUT = Path(__file__).resolve().parent.parent / "mock-io"
PAUSE = timedelta(hours=1)
SEED = 20261203
# A made-up area in the Kenyan Rift highlands: a place only, no data from there.
CENTRE = (35.70, -0.55)  # longitude, latitude of the ranger post
EAT = timezone(timedelta(hours=3))
MONTH_START = datetime(2025, 6, 1, tzinfo=EAT)

# The ranger posts, in km east / north of the headquarters.
POSTS = {
    "hq": (0.0, 0.0),
    "north": (-2.0, 8.0),
    "east": (9.0, 3.0),
    "south": (6.0, -9.0),
}
# The tracks between them, as rough waypoints; _road() bends and smooths them.
ROAD_WAYPOINTS = {
    "west": [(-12.0, -2.5), (-8.0, -0.8), (-4.0, -1.2), (0.0, 0.0)],
    "east": [(0.0, 0.0), (3.0, 1.6), (6.0, 1.4), (9.0, 3.0), (12.5, 6.0)],
    "north": [(0.0, 0.0), (-1.4, 2.8), (-0.6, 5.4), (-2.0, 8.0), (0.8, 10.8)],
    "south": [(0.0, 0.0), (1.6, -3.0), (3.6, -5.6), (6.0, -9.0)],
    "river": [(9.0, 3.0), (10.4, -0.6), (9.0, -4.4), (6.0, -9.0)],
}
# Each post's usual foot beats: (direction of the loop in degrees, how often it is chosen).
BEATS = {
    "hq": [(35, 4), (150, 3), (215, 3), (300, 2)],
    "north": [(70, 3), (200, 2), (320, 2)],
    "east": [(20, 3), (120, 2), (250, 2)],
    "south": [(110, 3), (190, 2), (300, 3)],
}
POST_WEIGHTS = {"hq": 5, "north": 3, "east": 3, "south": 3}
# The routes vehicle patrols drive: tracks in order, "-" in front of one driven backwards.
VEHICLE_ROUTES = [
    (["east", "-east"], 4),
    (["north", "-north"], 3),
    (["south", "-south"], 3),
    (["west", "-west"], 2),
    (["east", "river", "-south"], 4),
    (["south", "-river", "-east"], 3),
]
PATROL_TYPES = {
    "foot_patrol": ("Foot Patrol", "3f0c3a52-6b1e-4f4a-9a57-6f5b1d0e2a11"),
    "vehicle_patrol": ("Vehicle Patrol", "8d2e7c14-0a9b-4c3d-b6e1-2f7a9c5d4b22"),
}


def _uuid(rng: random.Random) -> str:
    return str(uuid.UUID(int=rng.getrandbits(128), version=4))


def _to_lonlat(x_km: float, y_km: float) -> tuple[float, float]:
    lat = CENTRE[1] + y_km / 110.574
    lon = CENTRE[0] + x_km / (111.320 * math.cos(math.radians(CENTRE[1])))
    return lon, lat


def _smooth(
    points: list[tuple[float, float]], rounds: int = 3
) -> list[tuple[float, float]]:
    """Round a polyline's corners (Chaikin), keeping its two ends."""
    for _ in range(rounds):
        out = [points[0]]
        for a, b in zip(points, points[1:]):
            out.append((0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]))
            out.append((0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1]))
        out.append(points[-1])
        points = out
    return points


def _road(
    waypoints: list[tuple[float, float]], rng: random.Random
) -> list[tuple[float, float]]:
    """A winding track through `waypoints`: extra bends between them, then smoothed."""
    bent = [waypoints[0]]
    for a, b in zip(waypoints, waypoints[1:]):
        length = math.dist(a, b)
        nx, ny = -(b[1] - a[1]) / length, (b[0] - a[0]) / length
        for t in (1 / 3, 2 / 3):
            off = rng.uniform(-0.12, 0.12) * length
            bent.append(
                (
                    a[0] + t * (b[0] - a[0]) + off * nx,
                    a[1] + t * (b[1] - a[1]) + off * ny,
                )
            )
        bent.append(b)
    return _smooth(bent)


def _along(road: list[tuple[float, float]], fraction: float) -> tuple[float, float]:
    """The point `fraction` of the way along a track."""
    lengths = [math.dist(a, b) for a, b in zip(road, road[1:])]
    left = fraction * sum(lengths)
    for (a, b), seg in zip(zip(road, road[1:]), lengths):
        if left <= seg:
            t = left / seg if seg else 0.0
            return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
        left -= seg
    return road[-1]


def _loop(
    start: tuple[float, float], heading: float, length_km: float, rng: random.Random
) -> list[tuple[float, float]]:
    """An irregular closed walk of about `length_km` from `start`, heading off towards `heading`
    (degrees) and coming back: a stretched, lumpy ring, different every time."""
    radius = length_km / (2 * math.pi) / 1.15
    stretch = rng.uniform(1.1, 1.9)  # longer away from the start than across
    phases = [rng.uniform(0, 2 * math.pi) for _ in range(3)]
    amps = [rng.uniform(0.10, 0.28), rng.uniform(0.06, 0.18), rng.uniform(0.03, 0.10)]
    turn = rng.choice([-1, 1])  # clockwise or anticlockwise
    n = 48
    ring = []
    for k in range(n + 1):
        a = turn * 2 * math.pi * k / n
        r = radius * (
            1
            + sum(
                amp * math.cos(m * a + ph)
                for amp, m, ph in zip(amps, (2, 3, 5), phases)
            )
        )
        ring.append((stretch * r * (1 - math.cos(a)), r * math.sin(a)))
    # the ring starts and ends at (0, 0) heading sideways; turn it to point along `heading`
    h = math.radians(heading)
    x0, y0 = ring[0]
    pts = []
    for x, y in ring:
        x, y = x - x0, y - y0
        pts.append(
            (
                start[0] + x * math.cos(h) - y * math.sin(h),
                start[1] + x * math.sin(h) + y * math.cos(h),
            )
        )
    pts[-1] = start
    return pts


def _walk(
    route: list[tuple[float, float]],
    speed_kmh: float,
    step_min: float,
    rng: random.Random,
    scatter_km: float,
):
    """Fixes along `route` every `step_min` minutes at about `speed_kmh`, with GPS-like scatter."""
    step_km = speed_kmh * step_min / 60
    fixes = [route[0]]
    walked = 0.0  # km along the route at the start of the current leg
    target = step_km * rng.uniform(0.8, 1.2)  # km along the route of the next fix
    for a, b in zip(route, route[1:]):
        seg = math.dist(a, b)
        while seg > 0 and target <= walked + seg:
            t = (target - walked) / seg
            fixes.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
            target += step_km * rng.uniform(0.8, 1.2)
        walked += seg
    fixes.append(route[-1])
    return [
        (x + rng.gauss(0, scatter_km), y + rng.gauss(0, scatter_km)) for x, y in fixes
    ]


def build(rng: random.Random) -> tuple[pd.DataFrame, gpd.GeoDataFrame, pd.DataFrame]:
    """The patrols, their track points and their legs."""
    template = gpd.read_parquet(_ecoscope_fixture("get-patrol-observations"))
    leg_template = pd.read_parquet(
        _ecoscope_fixture("get-patrol-segments-from-patrols-df")
    )
    patrols: list[dict] = []
    legs: list[dict] = []
    roads = {name: _road(points, rng) for name, points in ROAD_WAYPOINTS.items()}
    rows: list[dict] = []
    serial = 1001
    rangers = [(f"ranger_{i}", _uuid(rng), _uuid(rng)) for i in range(1, 9)]
    plans = [("foot_patrol", i) for i in range(84)] + [
        ("vehicle_patrol", i) for i in range(30)
    ]
    post_names = list(POSTS)
    for kind, _ in plans:
        if kind == "foot_patrol":
            post = rng.choices(
                post_names, weights=[POST_WEIGHTS[p] for p in post_names]
            )[0]
            beats = BEATS[post]
            heading = rng.choices([b[0] for b in beats], weights=[b[1] for b in beats])[
                0
            ] + rng.gauss(0, 14)
            start = POSTS[post]
            if rng.random() < 0.3:  # dropped off along a track instead
                start = _along(roads[rng.choice(list(roads))], rng.uniform(0.15, 0.9))
                heading = rng.uniform(0, 360)
            route = _loop(start, heading, rng.uniform(5, 13), rng)
            speed, step, scatter = rng.uniform(2.6, 3.6), 5, 0.03
        else:
            legs_driven = rng.choices(
                [r[0] for r in VEHICLE_ROUTES], weights=[r[1] for r in VEHICLE_ROUTES]
            )[0]
            route = []
            for name in legs_driven:
                road = roads[name.lstrip("-")]
                road = road[::-1] if name.startswith("-") else road
                route += road if not route else road[1:]
            speed, step, scatter = rng.uniform(20, 30), 3, 0.012
        fixes = _walk(route, speed, step, rng, scatter)
        day = rng.randrange(30)
        began = MONTH_START + timedelta(days=day, hours=rng.uniform(6, 9))
        # a pause halfway (foot patrols, about a third): the fixes after it come an hour later
        pause_at = (
            len(fixes) // 2 if kind == "foot_patrol" and rng.random() < 0.35 else None
        )
        times = [
            began
            + timedelta(minutes=step * k)
            + (PAUSE if pause_at is not None and k >= pause_at else timedelta())
            for k in range(len(fixes))
        ]
        end = times[-1]
        subject, subject_id, source = rangers[rng.randrange(len(rangers))]
        patrol_id = _uuid(rng)
        label, type_id = PATROL_TYPES[kind]
        bounds = [0, pause_at, len(fixes)] if pause_at is not None else [0, len(fixes)]
        leg_of = {}
        for a, b in zip(bounds, bounds[1:]):
            leg_id = _uuid(rng)
            leg_of.update({k: leg_id for k in range(a, b)})
            leg_start, leg_end = times[a], times[b - 1]
            legs.append(
                {
                    "patrol_id": patrol_id,
                    "patrol_serial_number": str(serial),
                    "patrol_segment_id": leg_id,
                    "patrol_type": kind,
                    "patrol_subject": subject,
                    "segment_start": leg_start.astimezone(timezone.utc),
                    "segment_end": leg_end.astimezone(timezone.utc),
                    "leg_active_seconds": (leg_end - leg_start).total_seconds(),
                    "leg_member_days": 1.0,
                    "patrol_team": None,
                    "patrol_members": [],
                    "patrol_assets": [],
                    "patrol_segment_details": "{}",
                    "patrol_type_details": "{}",
                    "patrol_elapsed_seconds": (end - began).total_seconds(),
                }
            )
        patrols.append(
            {
                "id": patrol_id,
                "priority": 0,
                "state": "done",
                "objective": f"Synthetic {label.lower()}",
                "serial_number": serial,
                "title": f"Synthetic {label}",
                "files": [],
                "notes": [],
                "patrol_segments": [
                    {"id": leg_of[a], "patrol_type": kind} for a in bounds[:-1]
                ],
                "updates": [],
            }
        )
        for k, (x, y) in enumerate(fixes):
            lon, lat = _to_lonlat(x, y)
            t = times[k].astimezone(timezone.utc)
            point_id = _uuid(rng)
            rows.append(
                {
                    "id": point_id,
                    "extra__id": point_id,
                    "extra__location": {"latitude": lat, "longitude": lon},
                    "extra__created_at": t + timedelta(seconds=rng.uniform(5, 90)),
                    "extra__recorded_at": t,
                    "extra__source": source,
                    "extra__exclusion_flags": 0,
                    "extra__subject_id": subject_id,
                    "geometry": Point(lon, lat),
                    "groupby_col": patrol_id,
                    "fixtime": t,
                    "junk_status": False,
                    "patrol_id": patrol_id,
                    "patrol_title": f"Synthetic {label}",
                    "patrol_serial_number": serial,
                    "patrol_start_time": began.isoformat(),
                    "patrol_end_time": end.isoformat(),
                    "patrol_type": type_id,
                    "patrol_type__value": kind,
                    "patrol_type__display": label,
                    "patrol_status": "done",
                    "patrol_subject": subject,
                    "patrol_segment_id": leg_of[k],
                }
            )
        serial += 1
    gdf = gpd.GeoDataFrame(
        pd.DataFrame(rows).set_index("id"), geometry="geometry", crs="EPSG:4326"
    )
    for col in ("extra__created_at", "extra__recorded_at", "fixtime"):
        gdf[col] = pd.to_datetime(gdf[col], utc=True).astype(template[col].dtype)
    for col in ("extra__exclusion_flags", "patrol_serial_number"):
        gdf[col] = gdf[col].astype(template[col].dtype)
    gdf = gdf.sort_values(["patrol_serial_number", "fixtime"])
    leg_df = pd.DataFrame(legs)[list(leg_template.columns)]
    return pd.DataFrame(patrols), gdf[[*template.columns, "patrol_segment_id"]], leg_df


def _ecoscope_fixture(task: str) -> Path:
    """One of ecoscope's own fixtures, whose columns the synthetic ones copy."""
    import ecoscope.platform.tasks.io as io_tasks

    return Path(io_tasks.__file__).parent / f"{task}.example-return.parquet"


def main() -> None:
    patrols, obs, legs = build(random.Random(SEED))
    OUT.mkdir(parents=True, exist_ok=True)
    patrols.to_parquet(OUT / "get-patrols.example-return.parquet")
    obs.to_parquet(
        OUT / "get-patrol-observations-from-patrols-df.example-return.parquet"
    )
    legs.to_parquet(OUT / "get-patrol-segments-from-patrols-df.example-return.parquet")
    print(
        f"{len(patrols)} patrols, {len(legs)} legs, {len(obs)} fixes, "
        f"{obs.fixtime.min():%Y-%m-%d} to {obs.fixtime.max():%Y-%m-%d}, "
        f"{obs.patrol_type__value.value_counts().to_dict()}"
    )


if __name__ == "__main__":
    main()
