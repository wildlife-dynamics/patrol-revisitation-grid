# Patrol Revisitation Grid Workflow

![Patrol revisitation grid: grid cells around a ranger post coloured by visit count, green for the fewest visits to red for the most (synthetic test data)](resources/thumbnail.png)

*The map from the `base` test case: 114 made-up foot and vehicle patrols from four ranger posts over June 2025 (synthetic data, not a real site's patrols).*

Maps how often each part of a landscape is revisited by ranger patrols. The workflow pulls completed patrol tracks from EarthRanger, lays a square grid over the patrolled area, and counts how many separate times patrols came into each grid cell. The result is a colour-classified map, one per group, in an interactive dashboard, and each cell's numbers as CSV.

| Field | Value |
|-------|-------|
| **Version** | 4.0.0 |
| **Author** | Tevin Temu, Wildlife Dynamics ([tevin@wildlifedynamics.com](mailto:tevin@wildlifedynamics.com)) |
| **Data source** | EarthRanger (completed patrols) |

## How it works

Track points from completed (done) EarthRanger patrols that overlap the analysis period are joined into track segments. Segments outside the segment filter's length, duration and speed limits are dropped; by default only extreme outliers are removed (longer than 100 km or 48 hours, or faster than 500 km/h). The tracks are then clipped to the patrols' legs: the line across a pause between two legs, and any track outside the analysis period, is left out. A square grid, sized automatically to the patrolled area, is laid over each group's tracks, and the track inside the analysis period is summarised per cell:

- **Visits**: separate times patrols came into the cell. A patrol that is out of a cell for at least 30 minutes and comes back counts again, so an out-and-back patrol along a road counts twice.
- **Patrols**: distinct patrols that entered the cell.
- **Hours and km patrolled**: each segment's time and distance, shared between the cells it crosses by its length in each.
- **Last patrolled** and **days since patrol** (to the end of the analysis period).

Cells no patrol entered are dropped, and visit counts are classified into five natural-breaks classes (seeded, so the same data always gives the same classes).

## What it produces

| Output | Description |
|--------|-------------|
| **Patrol Revisitation Grid map** | Patrolled grid cells coloured by visit count in 5 natural-breaks classes (green = fewest visits, red = most); hover a cell for its count |
| **Grid cells (CSV)** | One row per patrolled cell: `patrol_count`, `visit_count`, `hours_patrolled`, `km_patrolled`, `last_patrolled`, `days_since_patrol`, `geometry` |
| **Dashboard** | The map (one view per group), the workflow details and the analysis time range |

## Requirements

- Access to an **EarthRanger** instance with a configured data source
- Patrols in that instance with status **done** and recorded tracks in the analysis period

---

## 1. Load the Workflow

In the workflow runner, add a new template using this repository's URL:

```
https://github.com/wildlife-dynamics/patrol-revisitation-grid.git
```

Once added, select **Patrol Revisitation Grid** from the available templates list to load it.

---

## 2. Configure the Workflow

The form's sections, in order.

### Workflow Details

| Field | Description | Default |
|-------|-------------|---------|
| **Workflow Name** *(required)* | A short name to identify this run | — |
| **Workflow Description** | Optional description | empty |

### Data Source

| Field | Description | Default |
|-------|-------------|---------|
| **Data Source** *(required)* | The EarthRanger connection to pull patrols from | — |

### Time Range

| Field | Description | Default |
|-------|-------------|---------|
| **Since** *(required)* | Start of the analysis period | — |
| **Until** *(required)* | End of the analysis period | — |
| **Timezone** | Timezone for Since/Until and the times in the outputs | — |

Any patrol that **overlaps** the range is fetched, but only its track inside the range is counted.

### Group Data

| Field | Description | Default |
|-------|-------------|---------|
| **Groupers** | Optional. Add a Category (Patrol Type or Patrol Subject) or Time (e.g. Month) grouper to get one map per group. Leave empty for a single map | empty |

### Get Patrols

| Field | Description | Default |
|-------|-------------|---------|
| **Patrol Types** | The patrol type(s) to analyse, picked from the data source. **Leave empty to include all patrol types** | empty |

Only patrols with status **done** are fetched.

### Trajectory Segment Filter

All under **Advanced Configurations**. Removes GPS noise and unrealistic movements when patrol track points are joined into segments. In Ecoscope cloud you can pick a preset (for example Person or Vehicle) or Custom limits. One filter applies to every patrol.

| Field | Description | Default |
| ------- | ------------- | --------- |
| **Minimum Segment Length (Meters)** | Drop segments shorter than this distance | `0.001` |
| **Maximum Segment Length (Meters)** | Drop segments longer than this distance (100 km) | `100000` |
| **Minimum Segment Duration (Seconds)** | Drop segments shorter than this duration | `1` |
| **Maximum Segment Duration (Seconds)** | Drop segments longer than this duration (48 hours) | `172800` |
| **Minimum Segment Speed (Kilometers per Hour)** | Drop segments below this average speed | `0.01` |
| **Maximum Segment Speed (Kilometers per Hour)** | Drop segments above this average speed | `500` |

> **Note:** The defaults are permissive so that foot, vehicle, motorbike and aerial patrols are all kept. The trade-off is that long straight lines across GPS gaps are kept too, and every cell they cross is counted as visited. For foot patrols, tighter limits (e.g. max `5000` m, `21600` s, `9` km/h) give a more faithful map.

### Grid Cell Size

Under **Advanced Configurations**. The size of the square cells the patrolled area is divided into.

| Choice | Description | Default |
|--------|-------------|---------|
| **Auto-scale** | The cell size is picked from the size of the patrolled area | selected |
| **Customize** → **Grid Cell Size** | A cell size you set, in metres, above 0 and below 10000. Smaller cells show more detail and take longer | `5000` |

The grid is built in Web Mercator, so away from the equator a cell covers less ground than its nominal size.

---

## 3. Run the Workflow

Once all parameters are configured, submit the workflow. It runs these steps, in order:

| Step | What it does |
|---|---|
| **Workflow Details**, **Data Source**, **Time Range**, **Group Data** | The form's settings |
| **Map Base Layers** | ArcGIS World Topo Map, with World Street Map over it at half opacity |
| **Get Patrols** | Fetch the completed patrols of the chosen types that overlap the time range |
| **Get Patrol Tracks**, **Get Patrol Legs** | Fetch those patrols' track points and their legs (each leg's active time, cut to the time range) |
| **Get Local Timezone**, **Convert Times to Local Time** | Show fix and patrol start/end times in the chosen timezone |
| **Clean Patrol Track Points** | Drop points at known bad coordinates (0,0 / 1,1 / 180,90) and keep the patrol columns |
| **Join Points into Track Segments** | Join each patrol's points into segments and drop those outside the segment filter |
| **Clip Tracks to Patrol Legs** | Keep only the track made during each leg: pauses between legs and track outside the time range are dropped |
| **Index Tracks by Patrol Start** | Add the time index the Time groupers use |
| **Rename Patrol Columns** | Plain column names (`patrol_type`, `patrol_id`, …) for grouping and the outputs |
| **Split Tracks by Group** | One set of tracks per group |
| **Grid Cell Size** | A square grid over each group's tracks, with the cell size picked from the area or set on the form |
| **Summarise Patrols per Cell** | Visits, patrols, hours, km and last patrol per cell |
| **Drop Unpatrolled Cells** | Keep the cells at least one patrol entered |
| **Bin Cells by Visit Count**, **Colour Cells by Visit Count** | Five natural-breaks classes, green (fewest visits) to red (most) |
| **Gate Grid Cells for Map**, **Persist Grid Cells to Parquet**, **Pair Grid Cells with Their Data URL**, **Grid Cell Map Layer**, **Zoom Map to the Grid** | The cells saved as GeoArrow parquet, the map layer that loads them, and its initial view |
| **Save Grid Cells as CSV** | The cells' numbers, one CSV per group |
| **Draw Patrol Visits Map** | The interactive map, drawn by the dashboard's native map widget |
| **Patrol Visits Map Widget**, **Combine Map Views**, **Gather Dashboard** | The dashboard |

Outputs are saved to the directory given by `ECOSCOPE_WORKFLOWS_RESULTS`: one grid-cell table (`.csv`) and the map's cells (`geoarrow_*.parquet`) per group.

---

## More Help

- **Full documentation site:** [wildlife-dynamics.github.io/patrol-revisitation-grid](https://wildlife-dynamics.github.io/patrol-revisitation-grid/) — user guide, technical guide, and troubleshooting
- **Issues:** [github.com/wildlife-dynamics/patrol-revisitation-grid/issues](https://github.com/wildlife-dynamics/patrol-revisitation-grid/issues)

## Development

This workflow's code (`ecoscope-workflows-patrol-revisitation-grid-workflow/`) is generated from [`spec.yaml`](spec.yaml). After editing it, recompile and commit the generated changes (`--update` keeps the lock file and bumps `VERSION.yaml`):

```bash
./dev/recompile.sh --update
```

Run the test cases in [`test-cases.yaml`](test-cases.yaml). The mock cases (`base`, `custom-grid`) use the synthetic patrols in `dev/mock-io/`, made by `dev/fixtures/build_mock_fixtures.py`, and are what CI runs. The `wildlife-dynamics` case needs that EarthRanger connection.

```bash
pixi run --manifest-path pixi.toml -e default bash dev/pytest-cli.sh patrol_revisitation_grid --all --mock-only
```

The thumbnail (`resources/thumbnail.png`) is the `base` case's map.

## License

[BSD 3-Clause](LICENSE)
