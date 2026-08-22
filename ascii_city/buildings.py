"""Buildings — prompts #2 and #9: rectangular footprints, multi-floor interiors.

Prompt #2:  Buildings occupy rectangular footprints with random width (3–8)
            and height (2–5) on the grid.
Prompt #9:  At least 3 buildings per city, each with a unique interior.
Prompt #6:  Each building can have multiple floors (z-levels).
Prompt #8:  Building interior — walls #, doors |, floor .
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from .grid import CityGrid, CityTile, Terrain

if TYPE_CHECKING:
    pass


@dataclass
class Room:
    """A rectangular room inside a building floor (prompt #8)."""

    x: int  # x within the building's interior grid
    y: int
    width: int
    height: int
    name: str


@dataclass
class BuildingFloor:
    """One floor of a building interior (prompt #6 + #8).

    Interior grid uses:
      '.' = floor
      '#' = wall
      '|' = door (connects to hallway)
      '@' = lift
      '▲' = stairwell to next floor (prompt #14)
      '>' = player standing in lift (combined marker)
    """

    floor_num: int
    interior: list[list[str]] = field(default_factory=list)

    def get(self, x: int, y: int) -> str:
        if 0 <= y < len(self.interior) and 0 <= x < len(self.interior[0]):
            return self.interior[y][x]
        return " "

    def set(self, x: int, y: int, ch: str) -> None:
        if 0 <= y < len(self.interior) and 0 <= x < len(self.interior[0]):
            self.interior[y][x] = ch


@dataclass
class Building:
    """Prompt #2 + #6: a building with a footprint and multiple floors."""

    id: int
    x: int  # top-left of footprint on city grid
    y: int
    width: int  # 3–8 (grid footprint width)
    height: int  # 2–5 (number of floors, prompt #6)
    name: str
    floors: list[BuildingFloor] = field(default_factory=list)
    entrance_x: int = 0  # x of door on city grid (set after creation)
    entrance_y: int = 0  # y of door on city grid

    def __post_init__(self) -> None:
        self._generate_floors()

    def _generate_floors(self) -> None:
        """Prompt #8 + #9: generate unique interior per floor.

        Interior is footprint-minus-border, using width for interior width
        and a floor grid height derived from width (so wider buildings have
        taller interiors). Floor count (self.height) is separate from the
        interior height dimension.
        """
        rng = random.Random(self.id * 1000003 + self.height * 97 + len(self.name))
        # Interior width from footprint width; interior height matches width for square-ish feel
        interior_w = max(self.width - 2, 7)
        interior_h = max(self.width - 2, 7)
        for floor_i in range(self.height):
            floor = self._generate_floor(rng, floor_i, interior_w, interior_h)
            self.floors.append(floor)

    def _generate_floor(
        self, rng: random.Random, floor_i: int, iw: int, ih: int
    ) -> BuildingFloor:
        """Generate a single floor interior (prompt #8).

        Layout: outer wall of '#' with an entrance door on the top wall.
        Inside, place 1–2 rectangular rooms with floor '.'.
        Stairwell '▲' on floors below the top (prompt #14).
        Lift '@' on ground floor only (prompt #7).

        Each building gets unique layout via seed-based random offsets.
        """
        # Start with solid walls
        grid = [["#" for _ in range(iw)] for _ in range(ih)]

        # Carve open interior (floor)
        for y in range(1, ih - 1):
            for x in range(1, iw - 1):
                grid[y][x] = "."

        # Entrance door on top wall — offset by building id for uniqueness
        door_offset = rng.randint(0, max(0, iw - 4))
        door_x = max(1, min(iw - 2, iw // 2 - 1 + door_offset))
        grid[0][door_x] = "|"

        # Lift on ground floor (prompt #7) — randomized position
        if floor_i == 0:
            lx = rng.randint(1, iw - 2)
            ly = rng.randint(1, ih - 2)
            grid[ly][lx] = "@"

        # Stairwell on non-top floors (prompt #14) — randomized to avoid lift
        if floor_i < self.height - 1:
            sx = rng.randint(1, iw - 2)
            sy = rng.randint(1, ih - 2)
            # Avoid colliding with lift on ground floor
            if floor_i == 0 and sx == getattr(self, "_lift_x", -1):
                sx = (sx + 2) % (iw - 2) + 1
            grid[sy][sx] = "▲"
            if floor_i == 0:
                self._lift_x = lx

        # Roof access on top floor (prompt #14)
        if floor_i == self.height - 1:
            grid[ih - 2][iw - 2] = "▲"

        # Add a room divider for floors 1+ to make interiors unique (prompt #9).
        # Always add for interior >= 5, using rng for placement.
        if floor_i >= 1 and iw >= 5 and ih >= 5:
            wall_x = rng.randint(1, iw - 2)
            wall_start = rng.randint(1, ih // 2)
            wall_end = rng.randint(wall_start + 1, ih - 2)
            for y in range(wall_start, wall_end):
                grid[y][wall_x] = "#"
            # Door in divider
            grid[(wall_start + wall_end) // 2][wall_x] = "|"

        return BuildingFloor(floor_num=floor_i, interior=grid)

    def interior_width(self) -> int:
        return len(self.floors[0].interior[0])

    def interior_height(self) -> int:
        return len(self.floors[0].interior)


def place_buildings(grid: CityGrid, min_buildings: int = 3, seed: int = 42) -> list[Building]:
    """Prompt #2 + #9: place at least 3 buildings on the grid.

    Buildings are placed on grass/park tiles, away from roads, hills, and water,
    with rectangular footprints of random width (3–8) and height (2–5 floors).
    """
    rng = random.Random(seed + 100)
    buildings: list[Building] = []
    placed_footprints: list[tuple[int, int, int, int]] = []
    names = ["Town Hall", "Merchant Shop", "Apartment", "Library", "Cafe", "Bank", "Gallery"]

    attempts = 0
    max_attempts = 500

    while len(buildings) < min_buildings and attempts < max_attempts:
        attempts += 1
        # Footprint width 3–8, floors 2–5 (prompt #2)
        w = rng.randint(3, 8)
        h_floors = rng.randint(2, 5)  # number of floors (prompt #6)
        # Grid footprint: width = w, grid height = 2–3 tiles (separate from floor count)
        fw = w
        fh = rng.randint(2, 3)

        bx = rng.randint(1, max(1, grid.width - fw - 1))
        by = rng.randint(1, max(1, grid.height - fh - 1))

        # Check footprint doesn't overlap roads, hills, water, or other buildings
        ok = True
        for fy in range(by, by + fh):
            for fx in range(bx, bx + fw):
                tile = grid.get_tile(fx, fy)
                if tile is None:
                    ok = False
                    break
                if tile.terrain in (Terrain.ROAD, Terrain.HILL, Terrain.WATER):
                    ok = False
                    break
                if tile.building_id is not None and tile.building_id >= 0:
                    # Only block if a procedural building (>=0) claims this tile
                    ok = False
                    break
            if not ok:
                break
        if not ok:
            continue

        # Check not too close to other buildings (1-tile gap)
        too_close = False
        for (px, py, pw, ph) in placed_footprints:
            if (bx < px + pw + 1 and bx + fw + 1 > px
                    and by < py + ph + 1 and by + fh + 1 > py):
                too_close = True
                break
        if too_close:
            continue

        # Place it
        bid = len(buildings) + 1
        name = names[rng.randint(0, len(names) - 1)]
        building = Building(
            id=bid, x=bx, y=by, width=fw, height=h_floors, name=name,
        )
        # Entrance door at center of front (bottom edge of footprint)
        building.entrance_x = bx + fw // 2
        building.entrance_y = by + fh - 1
        buildings.append(building)
        placed_footprints.append((bx, by, fw, fh))

        # Mark grid tiles with building_id
        for fy in range(by, by + fh):
            for fx in range(bx, bx + fw):
                tile = grid.get_tile(fx, fy)
                if tile:
                    tile.building_id = bid
                    tile.terrain = Terrain.BUILDING

    # Attach buildings to grid for lookup
    grid.buildings = {b.id: b for b in buildings}
    return buildings
