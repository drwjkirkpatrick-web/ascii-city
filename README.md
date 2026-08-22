# ASCII City

A browser-runnable ASCII city exploration game. Walk the streets, enter buildings,
ride lifts between floors, and discover the city from different camera angles —
all in classic green-on-black terminal style.

## Features (22 Testable Prompts)

| # | Prompt | Description |
|---|--------|-------------|
| 1  | Grid generator     | 2D grid of terrain tiles (road, grass, building, water, park, hill) |
| 2  | Building placement | Rectangular footprints with random width (3-8) and floors (2-5) |
| 3  | Street network     | Connected road grid at regular intervals |
| 4  | Character movement | N/S/E/W movement via WASD / arrow keys |
| 5  | View window        | Fixed 11×7 viewport centered on player |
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
| C | Toggle camera angle (top-down ↔ isometric) |
| / | Toggle help overlay |
| Esc | Close dialogs / exit building |
| Q | Quit (saves state) |

## Architecture

```
ascii_city/
├── __init__.py      # Public exports
├── grid.py          # #1,#3,#10,#11 — CityGrid, CityTile, Terrain (7 types)
├── buildings.py     # #2,#6,#7,#8,#9,#14 — Building, BuildingFloor, place_buildings
├── player.py        # #4,#13 — Player, Direction
├── renderer.py      # #5,#12,#15,#21,#22 — Renderer (view, isometric, minimap, close-in, distance)
├── game.py          # #1-#22 — Game controller + GameState serialization
├── cli.py           # CLI runner with single-key input + disk state
└── server.py        # Flask web server + REST API routes
templates/
└── index.html       # Browser frontend (#17, #18, #19, #20)
tests/
├── test_prompts_1_5.py      # 15 tests — Grid, buildings, streets, movement, viewport
├── test_prompts_6_10.py     # 12 tests — Elevation, lift, interior, multi-building, height map
├── test_prompts_11_15.py    # 16 tests — Park/lake, minimap, coordinates, Z-level, camera
├── test_prompts_16_20.py    # 20 tests — Web API, frontend, responsive, persistence, help
└── test_prompts_21_22.py    # 21 tests — Close-in render, distance render
```

## Key Symbols

| Symbol | Meaning |
|--------|---------|
| `@` | Player / Lift |
| `>` | Player in lift |
| `.` | Road |
| `,` | Grass |
| `'` | Park |
| `~` | Water |
| `#` | Building / Wall |
| `^` | Hill (impassable) |
| `\|` | Door |
| `▲` | Stairwell / Roof access |
| `D` | Building door (close-in view) |

## License
MIT
