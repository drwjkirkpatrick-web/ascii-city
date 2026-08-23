# ASCII City — Nairobi

A 3D first-person city exploration game where every wall, floor, and object is
rendered as **ASCII art**. The game maps **real Nairobi city data** from OpenStreetMap
into a navigable 3D world — walk down Kenyatta Avenue, past the InterContinental Hotel,
around Uhuru Highway, and through Central Park.

## Architecture

```
nairobi_osm.json  ──▶  osm_parser.py  ──▶  world.json
(1.5MB OSM data)       (Python)           (236KB game map)
                                                │
                                                ▼
                     Flask server (:5100)
                     /api/world  →  world.json
                     /           →  index.html
                                                │
                                                ▼
                     Browser (JavaScript, 60fps)
                     ├── textures.js   ASCII wall textures
                     ├── raycaster.js  DDA raycasting engine
                     ├── game.js       input + game loop + HUD
                     └── index.html    terminal-style viewport
```

The 3D engine runs **entirely in the browser** — the Python server just parses
OSM data into a game map and serves it. This gives buttery-smooth 60fps movement
with zero per-frame server round-trips.

## Features

- **Real Nairobi map**: 1,185 buildings, 219 named roads, 234 landmarks from OSM
- **DDA raycasting**: Wolfenstein-style 3D with fisheye correction
- **ASCII textures**: procedural concrete, glass, brick, stone, wood, hedge patterns
  with windows, doors, and floor numbers
- **Variable building heights**: tall towers loom above, low shops sit at eye level
- **Distance shading**: walls fade into the distance; N/S sides darker than E/W
- **Floor & ceiling rendering**: ground texture with distance-based shading
- **Minimap**: toggleable overlay showing city layout and player position
- **Touch controls**: drag to look/move on mobile
- **Mouse look**: click to lock pointer for FPS-style mouselook
- **Building identification**: HUD shows the name of the building you're facing

## Quick Start

```bash
# Install
pip install -e ".[dev]"

# Run the server
python -m ascii_city.server

# Open in browser
# http://localhost:5100
```

## Controls

| Key | Action |
|-----|--------|
| W / ↑ | Move forward |
| S / ↓ | Move backward |
| A / ← | Turn left |
| D / → | Turn right |
| Z | Strafe left |
| X | Strafe right |
| Q / E | Turn left / right (alt) |
| Click | Enable mouse look |
| M | Toggle minimap |
| / | Toggle help overlay |

**Touch**: Drag horizontally to turn, drag vertically to move forward/back.

## Nairobi Landmarks

The game world includes real Nairobi features:

- **Streets**: Kenyatta Avenue, Uhuru Highway, Moi Avenue, Tom Mboya Street, Haile Selassie Avenue
- **Buildings**: Nairobi Serena Hotel, InterContinental Hotel, Parliament Building, KICC
- **Geography**: Central Park, Uhuru Park, Nairobi River

Buildings are assigned textures based on their type:
- **Glass** — hotels, banks, tall towers (10+ floors)
- **Concrete** — mid-rise office buildings (4-9 floors)
- **Brick** — low-rise shops and residential (1-3 floors)
- **Stone** — government and institutional buildings
- **Wood** — traditional structures

## Project Structure

```
ascii-city/
├── ascii_city/
│   ├── osm_parser.py        # OSM → game world parser
│   ├── server.py            # Flask server (serves world + HTML)
│   ├── data/
│   │   ├── nairobi_osm.json # Raw OSM data (source)
│   │   └── world.json       # Generated game map
│   ├── static/js/
│   │   ├── textures.js      # Procedural ASCII textures
│   │   ├── raycaster.js     # DDA raycasting engine
│   │   └── game.js          # Game loop + input + HUD
│   └── templates/
│       └── index.html       # Terminal-style game viewport
├── tests/
│   └── test_osm_parser.py   # 36 tests (heights, textures, landmarks, Nairobi specifics)
└── pyproject.toml
```

## Regenerating the World

If you update the OSM data or want to change grid parameters:

```bash
python -m ascii_city.osm_parser
```

Or via API:

```bash
curl -X POST http://localhost:5100/api/world/regenerate
```

## Testing

```bash
python -m pytest tests/test_osm_parser.py -v
```

## Tech Stack

- **Python 3.11+**: OSM parsing, Flask server
- **JavaScript**: DDA raycaster, procedural textures, game loop
- **Flask**: serves static files + world JSON API
- **OpenStreetMap**: real Nairobi building/road/landmark data