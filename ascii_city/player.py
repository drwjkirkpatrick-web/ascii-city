"""Player model — prompt #4 (movement), #5 (view window), #13 (coordinates).

Prompt #4:  Player @, moves N/S/E/W
Prompt #5:  Fixed-size viewport centered on player
Prompt #13: Coordinate display with tile type and building name
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .grid import CityGrid


class Direction(Enum):
    N = (0, -1)
    S = (0, 1)
    E = (1, 0)
    W = (-1, 0)


@dataclass
class Player:
    """The player character @ on the city grid."""

    x: int = 0
    y: int = 0
    z: int = 0  # elevation / floor level (prompt #6, #13)
    direction: str = "N"  # last movement direction
    inside_building: bool = False
    building_id: int | None = None
    building_floor: int = 0
    inside_lift: bool = False  # prompt #7

    def move(self, grid: "CityGrid", direction: Direction) -> bool:
        """Prompt #4: Move player. Returns True if moved, False if blocked."""
        dx, dy = direction.value
        nx, ny = self.x + dx, self.y + dy

        if self.inside_building:
            return self._move_inside(direction)

        # Outdoors
        tile = grid.get_tile(nx, ny)
        if tile is None or not grid.passable(nx, ny):
            # Allow stepping onto building entrance (handled by caller)
            return False
        self.x, self.y = nx, ny
        self.direction = direction.name
        return True

    def _move_inside(self, direction: Direction) -> bool:
        """Prompt #8: Movement inside building interior handled by caller.

        Returns True if the move is allowed (non-wall tile).
        """
        return True  # actual interior movement is handled by Game

    def enter_building(self, building_id: int) -> None:
        """Prompt #8: Enter a building interior."""
        self.inside_building = True
        self.building_id = building_id
        self.building_floor = 0
        self.inside_lift = False
        # Initialize interior position to center — caller will set to door
        self._int_x = 0
        self._int_y = 0

    def exit_building(self, entrance_x: int, entrance_y: int) -> None:
        """Exit building back to street."""
        self.inside_building = False
        self.building_id = None
        self.x = entrance_x
        self.y = entrance_y
        self.inside_lift = False

    def status(self, grid: "CityGrid") -> str:
        """Prompt #13: coordinate / tile / building display."""
        if self.inside_building:
            building = grid.buildings.get(self.building_id) if self.building_id else None
            bname = building.name if building else "Unknown"
            return f"x: -, y: -, z: {self.building_floor} | {bname} (floor {self.building_floor})"

        tile = grid.get_tile(self.x, self.y)
        ttype = tile.terrain.value if tile else "void"
        # Check if on a building entrance
        bname = ""
        if tile and tile.building_id is not None:
            b = grid.buildings.get(tile.building_id)
            if b:
                bname = f" | {b.name}"
        return f"x: {self.x}, y: {self.y}, z: {self.z} | {ttype}{bname}"
