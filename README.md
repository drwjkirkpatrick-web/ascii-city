# ASCII City

A browser-runnable ASCII city exploration game. Walk the streets, enter buildings,
ride lifts between floors, and discover the city from different camera angles —
in full color in your terminal and browser.

> **Built for free** on [Laguna-s-2.1](https://hermes.nousresearch.com) as an experiment in AI-assisted coding quality. All 26 prompts implemented, tested, and committed by autonomous coding agents.

## Badges
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)
![Flask](https://img.shields.io/badge/flask-3.0-orange)
![Tests: 177 passing](https://img.shields.io/badge/tests-177%20passing-brightgreen)
![License: MIT](https://img.shields.io/badge/license-MIT-blue)

## Features (30 Testable Prompts)

| # | Prompt | Description |
|---|--------|-------------|
| 1  | Grid generator     | 2D grid of terrain tiles (road, grass, building, water, park, hill) |
| 2  | Building placement | Rectangular footprints with random width (3-8) and floors (2-5) |
| 3  | Street network     | Connected road grid at regular intervals |
| 4  | Character movement | N/S/E/W movement via WASD / arrow keys |
| 5  | View window        | Fixed 22×14 viewport centered on player (doubled from 11×7) |
| 6  | Elevation system   | Multi-floor buildings with z-levels |
| 7  | Lift/elevator      | Ride lifts between floors inside buildings |
| 8  | Building interior  | Walls `#`, doors `\|`, floor `.` with unique room layouts |
| 9  | Multi-building     | 3+ buildings per city with unique interiors |
| 10 | Height map         | Impassable hills `^` and water `~` |
| 11 | Park/lake          | Navigable park `,` and water `~` terrain |
| 12 | Look-around        | Full 360° mini-map via `x` key |
| 13 | Coordinates        | Status bar with x, y, z, tile type, building name |
| 14 | Z-level transition | Stairwells `▲` connect floors; roof access exits to street |
| 15 | Camera angles      | Top-down and isometric view toggle |
| 16 | Web server API     | Flask REST API (`/api/city`, `/api/move`, `/api/state`) |
| 17 | Browser frontend   | HTML/CSS/JS client with monospace terminal aesthetic |
| 18 | Responsive rendering | Font scales to viewport, dark theme |
| 19 | State persistence  | Saves to `localStorage` / disk state file |
| 20 | Help overlay       | `/` key toggles controls overlay |
| 21 | Close-in render    | Detailed 3×3 nearby view with door markers and elevation numbers |
| 22 | Distance render    | City-wide overview showing full grid at scaled zoom |
| 23 | Nairobi OSM map    | Real OpenStreetMap data for downtown Nairobi (roads + buildings) |
| 24 | Colored rendering  | ANSI color codes for terminal + HTML spans for browser |
| 25 | Efficient rendering| Single-pass rendering, pre-mapped symbol dicts, no redundant lookups |
| 26 | Voxel rendering    | 3D-style height indicators showing building elevations with vertical lines |
| 27 | Animated water     | Flowing water with wave propagation — different characters cycle (~'^^) |
| 28 | Physics animations | Moving vehicles on roads + boats following water flow + wave simulation |
| 29 | First-person 3D view | Raycasting engine: Wolfenstein-style 3D walls with 60° FOV, 120×80 viewport, distance-based shading |
| 30 | OSM building heights | Real NYC/Nairobi building heights from OSM `building:levels` tags drive variable-height 3D walls |

## Quick Start

### Prerequisites
- Python 3.11+
- Flask

### Install
```bash
cd ~/projects/ascii-city
pip install flask pytest
```

### Run in Browser
```bash
python -m ascii_city.server
# Open http://127.0.0.1:5000
```

### Run CLI
```bash
python -m ascii_city.cli
```

### Run Tests
```bash
python -m pytest tests/ -v
```

## Controls

| Key | Action |
|-----|--------|
| W/A/S/D or ↑←↓→ | Move north/west/south/east |
| E | Enter building / exit / use stairs |
| L | Ride lift between floors |
| X | Toggle 360° mini-map |
| Z | Toggle close-in view (detailed nearby) |
| V | Toggle distance view (city-wide overview) |
| B | Toggle voxel rendering (height indicators) |
| F | Toggle first-person 3D view (120×80 raycasted) |
| C | Toggle camera angle (top-down ↔ isometric) |
| N | Load Nairobi OSM downtown map |
| / | Toggle help overlay |
| Esc | Close dialogs / exit building |
| Q | Quit (saves state) |

## Architecture

```
ascii_city/
├── __init__.py      # Public exports
├── __main__.py      # Entry point: python -m ascii_city (starts server)
├── grid.py          # #1,#3,#10,#11,#29 — CityGrid, CityTile, Terrain + building_height
├── buildings.py     # #2,#6,#7,#8,#9,#14 — Building, BuildingFloor, place_buildings
├── player.py        # #4,#13 — Player, Direction
├── renderer.py      # #5,#12,#15,#21,#22,#24,#25,#27,#28,#29 — Renderer (all render modes)
├── game.py          # #1-#29 — Game controller + GameState serialization
├── nairobi.py       # #23,#29 — Nairobi OSM data converter + building height parser
|├── cli.py           # CLI runner with single-key input + disk state
├── server.py        # Flask web server + REST API routes
├── animations.py    # #27,#28,#29 — WaveField, Vehicle, Boat, AnimationMana...[truncated]
├── data/
│   └── nairobi_osm.json  # Bundled OSM data for downtown Nairobi
└── templates/
    └── index.html   # Browser frontend (#17, #18, #19, #20)
tests/
├── test_prompts_1_5.py      # 15 tests — Grid, buildings, streets, movement, viewport
├── test_prompts_6_10.py     # 12 tests — Elevation, lift, interior, multi-building, height map
├── test_prompts_11_15.py    # 16 tests — Park/lake, minimap, coordinates, Z-level, camera
├── test_prompts_16_20.py    # 24 tests — Web API, frontend, responsive, persistence, help
├── test_prompts_21_22.py    # 21 tests — Close-in render, distance render
├── test_prompts_23_26.py    # 49 tests — Nairobi OSM, colored rendering, efficiency, voxel rendering
├── test_prompts_27_28.py    # 18 tests — Animated water, physics-based moving objects
```

## Key Symbols

| Symbol | Meaning |
|--------|---------|
| `@` | Player / Lift (ground floor) |
| `>` | Player in lift (other floors) |
| `.` | Road |
| `,` | Grass |
| `'` | Park |
| `~` | Water |
| `#` | Building / Wall |
| `^` | Hill (impassable) |
| `\|` | Door |
| `▲` | Stairwell / Roof access |
| `D` | Building door (close-in view) |
| `■◆▲·` | Voxel height indicators (tallest to shortest) |
| `🬐` | Moving vehicle (traffic on roads) |
| `≈` | Animated boat (floating on water) |

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Browser frontend |
| `/api/city` | GET | Current city state + viewport + status |
| `/api/move` | POST | Move player, toggle views, enter/exit buildings |
| `/api/state` | GET/POST | Get/set serialized game state (persistence) |
| `/api/nairobi` | POST | Load Nairobi OSM downtown map |
| `/api/view_html` | GET | Current viewport as colored HTML spans |

**POST body for `/api/move`:**
```json
{
  "action": "move"|"enter"|"exit"|"lift"|"stairs"|"map"|"close-in"|"distance"|"voxel"|"help"|"camera"|"reset",
  "dir": "n"|"s"|"e"|"w"
}
```

## Nairobi Map Data

The `/api/nairobi` endpoint loads real OpenStreetMap data for downtown Nairobi
(bbox: 36.810,-1.290,36.825,-1.280). The data is bundled in
`ascii_city/data/nairobi_osm.json` and includes:
- 1,203 buildings with real footprints
- 50+ road segments (trunk, secondary, tertiary, residential, service)
- Real street pattern of Nairobi CBD

Press **N** in the browser to load the Nairobi map.

## License
MIT
