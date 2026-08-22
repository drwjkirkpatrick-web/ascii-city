"""City grid — prompt #1: 2D grid of CityTile cells with terrain types."""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from enum import Enum


class Terrain(Enum):
    ROAD = "road"
    GRASS = "grass"
    BUILDING = "building"
    WATER = "water"
    PARK = "park"
    HILL = "hill"  # prompt #10: impassable


# Render symbols
TERRAIN_SYMBOL = {
    Terrain.ROAD: ".",
    Terrain.GRASS: ",",
    Terrain.BUILDING: "#",
    Terrain.WATER: "~",
    Terrain.PARK: "'",
    Terrain.HILL: "^",
    None: " ",  # empty / void outside city bounds
}

TERRAIN_COLOR = {
    Terrain.ROAD: "#666666",
    Terrain.GRASS: "#3a8a3a",
    Terrain.BUILDING: "#8b8b8b",
    Terrain.WATER: "#3a6ea0",
    Terrain.PARK: "#2a9a2a",
    Terrain.HILL: "#5a5a5a",
}


@dataclass
class CityTile:
    """A single cell in the city grid.

    Prompt #1: each tile has a terrain type.
    Prompt #6: elevation (z-level base) is stored here for outdoor terrain.
    """

    x: int
    y: int
    terrain: Terrain = Terrain.GRASS
    elevation: int = 0  # outdoor ground elevation (prompt #10 height map)
    building_id: int | None = None  # set if a building footprint covers this tile
    building_height: int = 0  # prompt #29: building height in grid units (from OSM levels)
    # Interior data — populated when inside a building (prompts #8, #9)
    is_interior: bool = False


@dataclass
class CityGrid:
    """Prompt #1 + #3: 2D grid with connected road network.

    Roads form a connected grid: every row and every column has a road
    at regular intervals, guaranteeing the player can reach any road
    tile (prompt #3 street network).
    """

    width: int = 20
    height: int = 12
    seed: int = 42
    tiles: list[list[CityTile]] = field(init=False)
    buildings: dict[int, "Building"] = field(default_factory=dict)  # prompt #2, lazy import

    def __post_init__(self) -> None:
        rng = random.Random(self.seed)
        self.tiles = [
            [CityTile(x=x, y=y) for x in range(self.width)]
            for y in range(self.height)
        ]
        self._generate_roads(rng)
        self._generate_terrain(rng)

    def _generate_roads(self, rng: random.Random) -> None:
        """Prompt #3: Create a connected road grid.

        Main roads every 7 columns and every 6 rows — less dense so
        buildings have room to spawn on grass/park tiles.
        """
        road_every_x = 7
        road_every_y = 6
        for row in self.tiles:
            for tile in row:
                if tile.x % road_every_x == 0 or tile.y % road_every_y == 0:
                    tile.terrain = Terrain.ROAD

    def _generate_terrain(self, rng: random.Random) -> None:
        """Fill non-road tiles with terrain, place hills and water."""
        for row in self.tiles:
            for tile in row:
                if tile.terrain == Terrain.ROAD:
                    continue
                r = rng.random()
                if r < 0.15:
                    tile.terrain = Terrain.WATER
                elif r < 0.20:
                    tile.terrain = Terrain.HILL
                elif r < 0.55:
                    tile.terrain = Terrain.GRASS
                else:
                    tile.terrain = Terrain.PARK

    def get_tile(self, x: int, y: int) -> CityTile | None:
        """Return tile at (x, y) or None if out of bounds."""
        if x < 0 or x >= self.width or y < 0 or y >= self.height:
            return None
        return self.tiles[y][x]

    def passable(self, x: int, y: int) -> bool:
        """Prompt #10: is this terrain tile passable?"""
        tile = self.get_tile(x, y)
        if tile is None:
            return False
        return tile.terrain not in (Terrain.HILL, Terrain.WATER)

    def is_road(self, x: int, y: int) -> bool:
        tile = self.get_tile(x, y)
        return tile is not None and tile.terrain == Terrain.ROAD
