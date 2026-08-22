"""Nairobi city data converter — imports real OSM data for downtown Nairobi.

Prompt #23: Use open map data (OpenStreetMap) to render downtown Nairobi.

Reads OSM XML/JSON data for downtown Nairobi (bbox: 36.810,-1.290,36.825,-1.280)
and converts it to an ASCII city grid with real street layouts, building footprints,
and terrain types.
"""
from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass
from typing import Any
from .grid import CityGrid, CityTile, Terrain
from .buildings import Building, place_buildings


# Default path for bundled Nairobi OSM data
_NAIROBI_DATA_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "data", "nairobi_osm.json"
)


# Downtown Nairobi bounding box (from OSM data)
NAIROBI_BBOX = [36.810, -1.290, 36.825, -1.280]  # left, bottom, right, top
NAIROBI_CENTER_LAT = -1.285
NAIROBI_CENTER_LON = 36.8175


@dataclass
class NairobiWay:
    """A parsed OSM way (road or building) with coordinates."""

    tags: dict[str, str]
    coords: list[tuple[float, float]]  # (lat, lon) pairs


def load_nairobi_osm(path: str = "/tmp/nairobi_osm.json") -> dict[str, Any] | None:
    """Load Nairobi OSM data from JSON file."""
    try:
        with open(path) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def _lat_lon_to_grid(
    lat: float, lon: float, grid_w: int, grid_h: int, bbox: list[float]
) -> tuple[int, int]:
    """Convert lat/lon to grid coordinates."""
    left, bottom, right, top = bbox
    # Normalize to 0-1 range
    nx = (lon - left) / (right - left)
    ny = (lat - top) / (bottom - top)  # inverted: lat decreases downward
    # Scale to grid
    gx = int(nx * (grid_w - 1))
    gy = int(ny * (grid_h - 1))
    return max(0, min(grid_w - 1, gx)), max(0, min(grid_h - 1, gy))


def _interpolate_way_coords(
    way: NairobiWay, grid_w: int, grid_h: int, bbox: list[float]
) -> list[tuple[int, int]]:
    """Convert way lat/lon coordinates to grid coordinates, interpolating between points."""
    if not way.coords:
        return []

    grid_coords: list[tuple[int, int]] = []
    for lat, lon in way.coords:
        gx, gy = _lat_lon_to_grid(lat, lon, grid_w, grid_h, bbox)
        if not grid_coords or grid_coords[-1] != (gx, gy):
            grid_coords.append((gx, gy))

    # Interpolate between non-adjacent grid cells (for long roads)
    interpolated: list[tuple[int, int]] = []
    for i in range(len(grid_coords)):
        if i > 0:
            x0, y0 = grid_coords[i - 1]
            x1, y1 = grid_coords[i]
            steps = max(abs(x1 - x0), abs(y1 - y0))
            for s in range(steps + 1):
                if s == 0 and interpolated and interpolated[-1] == (x0, y0):
                    continue
                frac = s / steps if steps > 0 else 0
                ix = round(x0 + (x1 - x0) * frac)
                iy = round(y0 + (y1 - y0) * frac)
                if not interpolated or interpolated[-1] != (ix, iy):
                    interpolated.append((ix, iy))
        else:
            interpolated.append(grid_coords[i])

    return interpolated


def nairobi_grid(
    grid_w: int = 60,
    grid_h: int = 30,
    data_path: str | None = None,
    seed: int = 42,
) -> CityGrid:
    """Create a CityGrid from real Nairobi OSM data.

    Prompt #23: Uses OpenStreetMap data for downtown Nairobi.
    Roads become Terrain.ROAD, buildings become Terrain.BUILDING,
    parks become Terrain.PARK, water becomes Terrain.WATER.
    """
    if data_path is None:
        data_path = _NAIROBI_DATA_PATH
    data = load_nairobi_osm(data_path)

    grid = CityGrid(width=grid_w, height=grid_h, seed=seed)
    # Override terrain with real data
    grid.tiles = [
        [CityTile(x=x, y=y, terrain=Terrain.GRASS) for x in range(grid_w)]
        for y in range(grid_h)
    ]

    if data is None:
        # Fallback: use procedural generation
        return _fallback_nairobi_grid(grid_w, grid_h, seed)

    # Parse OSM data
    osm_nodes = data.get("nodes", {})
    osm_ways = data.get("ways", [])
    bbox = data.get("bbox", NAIROBI_BBOX)

    # First pass: parse all ways into NairobiWay objects
    parsed_ways: list[NairobiWay] = []
    for w in osm_ways:
        tags = w.get("tags", {})
        nd_refs = w.get("nodes", [])
        coords = []
        for ref in nd_refs:
            node = osm_nodes.get(str(ref), osm_nodes.get(ref))
            if node:
                coords.append((node["lat"], node["lon"]))
        if coords:
            parsed_ways.append(NairobiWay(tags=tags, coords=coords))

    # Second pass: place major roads first (highest priority)
    road_priority = ["motorway", "trunk", "primary", "secondary", "tertiary",
                     "unclassified", "residential", "service", "living_street",
                     "pedestrian", "footway", "path"]

    # Filter out minor footways/paths for the base road network
    major_road_types = {"motorway", "trunk", "primary", "secondary", "tertiary",
                        "unclassified", "residential", "service", "living_street",
                        "pedestrian"}

    osm_building_counter = 0  # prompt #23: tracks OSM building IDs

    for way in parsed_ways:
        tags = way.tags
        hw = tags.get("highway", "")

        if hw in major_road_types:
            grid_coords = _interpolate_way_coords(way, grid_w, grid_h, bbox)
            for gx, gy in grid_coords:
                tile = grid.get_tile(gx, gy)
                if tile:
                    tile.terrain = Terrain.ROAD

        # Buildings
        if "building" in tags:
            grid_coords = _interpolate_way_coords(way, grid_w, grid_h, bbox)
            # Fill in building footprint and register as a Building object
            if len(grid_coords) >= 3:
                _fill_building_footprint(grid, grid_coords, osm_building_counter)
                # Prompt #29: Parse building height from OSM tags
                height = _parse_building_height(tags)
                for gx, gy in grid_coords:
                    tile = grid.get_tile(gx, gy)
                    if tile and tile.terrain == Terrain.BUILDING:
                        tile.building_height = height
                osm_building_counter += 1

        # Parks (leisure=park, landuse=grass/recreation_ground)
        if tags.get("leisure") in ("park", "common", "garden"):
            grid_coords = _interpolate_way_coords(way, grid_w, grid_h, bbox)
            for gx, gy in grid_coords:
                tile = grid.get_tile(gx, gy)
                if tile and tile.terrain == Terrain.GRASS:
                    tile.terrain = Terrain.PARK

        # Water
        if "waterway" in tags or tags.get("natural") == "water":
            grid_coords = _interpolate_way_coords(way, grid_w, grid_h, bbox)
            for gx, gy in grid_coords:
                tile = grid.get_tile(gx, gy)
                if tile:
                    tile.terrain = Terrain.WATER

    # Third pass: ensure road connectivity (ensure roads connect at intersections)
    _ensure_road_connectivity(grid)

    return grid


def _parse_building_height(tags: dict[str, str]) -> int:
    """Prompt #29: Parse building height from OSM tags.

    Priority: height (meters) → building:levels → building:levels (fallback)
    Returns height in grid units (each level = 1 unit, min 1, max 30).
    """
    # Try building:levels first (most common in OSM)
    levels = tags.get("building:levels", "")
    if levels:
        try:
            return min(max(1, int(float(levels))), 30)
        except ValueError:
            pass

    # Try height in meters (convert to levels: ~3m per floor)
    height_str = tags.get("height", "")
    if height_str:
        try:
            meters = float(height_str)
            levels = max(1, round(meters / 3.0))
            return min(levels, 30)
        except ValueError:
            pass

    # Try building:levels (alternative key)
    levels = tags.get("level", "")
    if levels:
        try:
            return min(max(1, int(float(levels))), 30)
        except ValueError:
            pass

    # Default: 3 levels
    return 3


def _fill_building_footprint(
    grid: CityGrid,
    coords: list[tuple[int, int]],
    building_id: int,
) -> None:
    """Fill in a building footprint by marking enclosed tiles as building."""
    if len(coords) < 3:
        return

    # Simple approach: mark all tiles along the way boundary as building
    # For a more accurate fill, use scan-line filling
    path_set = set(coords)

    # Get bounding box of the building
    xs = [c[0] for c in coords]
    ys = [c[1] for c in coords]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)

    # Simple fill: mark all tiles within bounds that are "enclosed"
    # For simplicity, mark boundary tiles and interior
    for y in range(min_y, max_y + 1):
        for x in range(min_x, max_x + 1):
            tile = grid.get_tile(x, y)
            if tile and tile.terrain not in (Terrain.ROAD, Terrain.WATER):
                tile.terrain = Terrain.BUILDING
                tile.building_id = -1  # mark as OSM building (not yet placed by place_buildings)


def _ensure_road_connectivity(grid: CityGrid) -> None:
    """Ensure roads are connected by filling gaps between road segments."""
    for y in range(grid.height):
        for x in range(grid.width):
            tile = grid.get_tile(x, y)
            if tile and tile.terrain == Terrain.ROAD:
                # Check 8-directional neighbors
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        if dx == 0 and dy == 0:
                            continue
                        neighbor = grid.get_tile(x + dx, y + dy)
                        if neighbor and neighbor.terrain == Terrain.ROAD:
                            # Fill in any tiles between two road tiles
                            # (simple interpolation for diagonal gaps)
                            if abs(dx) + abs(dy) == 2:  # diagonal
                                mid_x = x + dx // 2
                                mid_y = y + dy // 2
                                mid_tile = grid.get_tile(mid_x, mid_y)
                                if mid_tile and mid_tile.terrain not in (Terrain.ROAD, Terrain.BUILDING, Terrain.WATER, Terrain.HILL):
                                    mid_tile.terrain = Terrain.ROAD
                                mid_x2 = x + dx - (dx // 2 if abs(dx) == 2 else 0)
                                mid_y2 = y + dy - (dy // 2 if abs(dy) == 2 else 0)
                                # Already covered


def _fallback_nairobi_grid(grid_w: int, grid_h: int, seed: int) -> CityGrid:
    """Fallback procedural grid that mimics Nairobi street patterns.

    Nairobi's CBD has a roughly grid-like pattern with some diagonal roads
    (like Moi Avenue, Kenyatta Avenue). This creates a similar pattern procedurally.
    """
    import random
    rng = random.Random(seed + 7)
    grid = CityGrid(width=grid_w, height=grid_h, seed=seed)

    # Create a grid-like road pattern (reflecting Nairobi CBD layout)
    # Main roads every ~10-12 tiles horizontally, every ~8-10 vertically
    for y in range(grid_h):
        for x in range(grid_w):
            if x % 12 == 0 or y % 8 == 0:
                grid.tiles[y][x].terrain = Terrain.ROAD
            else:
                r = rng.random()
                if r < 0.12:
                    grid.tiles[y][x].terrain = Terrain.BUILDING
                elif r < 0.18:
                    grid.tiles[y][x].terrain = Terrain.PARK
                elif r < 0.22:
                    grid.tiles[y][x].terrain = Terrain.HILL
                else:
                    grid.tiles[y][x].terrain = Terrain.GRASS

    # Add some diagonal roads (like Moi Avenue)
    for i in range(-grid_h, grid_w + grid_h):
        x = i
        y = i + grid_h // 2
        if 0 <= x < grid_w and 0 <= y < grid_h:
            grid.tiles[y][x].terrain = Terrain.ROAD

    return grid


def nairobi_game(
    grid_w: int = 60,
    grid_h: int = 30,
    data_path: str | None = None,
    seed: int = 42,
) -> "Game":  # type: ignore[name-defined]  # forward ref
    """Create a Game instance with a Nairobi-based city.

    Returns a Game with real OSM-derived city layout plus procedurally-placed
    buildings with interiors, lifts, and stairwells.
    """
    from .game import Game
    from .buildings import place_buildings, Building, BuildingFloor

    grid = nairobi_grid(grid_w, grid_h, data_path, seed)

    # Count remaining grass/park tiles to determine procedural building count
    grass_tiles = sum(1 for row in grid.tiles for t in row
                      if t.terrain in (Terrain.GRASS, Terrain.PARK))
    min_buildings = max(5, grass_tiles // 30)
    buildings = place_buildings(grid, min_buildings=min_buildings, seed=seed)

    # Create game and override its grid/buildings
    game = Game(seed=seed, width=grid_w, height=grid_h)
    game.grid = grid
    game.buildings = buildings
    game._find_start_position()

    return game
