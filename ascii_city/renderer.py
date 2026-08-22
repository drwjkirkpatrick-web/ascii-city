"""Renderer — prompt #5 (view window), #13 (status), #15 (camera angles).

Prompt #5:  Fixed-size viewport centered on player; renders only visible tiles.
Prompt #13: Coordinate display via player.status().
Prompt #15: ASCII camera angles — top-down (default) and isometric.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from .grid import TERRAIN_SYMBOL, Terrain

if TYPE_CHECKING:
    from .grid import CityGrid
    from .player import Player
    from .buildings import Building


VIEWPORT_W = 11  # prompt #5: default viewport size
VIEWPORT_H = 7


class Renderer:
    """Renders the city grid or building interior to an ASCII string."""

    def __init__(self, width: int = VIEWPORT_W, height: int = VIEWPORT_H) -> None:
        self.vw = width
        self.vh = height

    def render_street(self, grid: "CityGrid", player: "Player") -> str:
        """Prompt #5: Render the street-level viewport centered on player."""
        half_w = self.vw // 2
        half_h = self.vh // 2
        cx, cy = player.x, player.y

        lines: list[str] = []
        for dy in range(-half_h, half_h + 1):
            y = cy + dy
            row = []
            for dx in range(-half_w, half_w + 1):
                x = cx + dx
                tile = grid.get_tile(x, y)
                if tile is None:
                    row.append(" ")
                elif x == player.x and y == player.y and not player.inside_building:
                    row.append("@")
                elif tile.building_id is not None and tile.terrain == Terrain.BUILDING:
                    row.append("#")
                else:
                    row.append(TERRAIN_SYMBOL.get(tile.terrain, "?"))
            lines.append("".join(row))
        return "\n".join(lines)

    def render_interior(self, grid: "CityGrid", player: "Player") -> str:
        """Prompt #8 + #5: Render building interior viewport."""
        building = grid.buildings.get(player.building_id) if player.building_id else None
        if not building or player.building_floor >= len(building.floors):
            return self.render_street(grid, player)

        floor = building.floors[player.building_floor]
        half_w = self.vw // 2
        half_h = self.vh // 2

        iw = len(floor.interior[0])
        ih = len(floor.interior)
        cx = iw // 2
        cy = ih // 2

        lines: list[str] = []
        for dy in range(-half_h, half_h + 1):
            y = cy + dy
            row = []
            if y < 0 or y >= ih:
                lines.append(" " * self.vw)
                continue
            for dx in range(-half_w, half_w + 1):
                x = cx + dx
                if x < 0 or x >= iw:
                    row.append(" ")
                elif player.inside_lift and player.building_floor == 0 and floor.get(x, y) == "@":
                    row.append(">@")  # player in lift
                else:
                    row.append(floor.get(x, y))
            lines.append("".join(row))
        return "\n".join(lines)

    def render(self, grid: "CityGrid", player: "Player") -> str:
        """Prompt #15: dispatch to street or interior rendering."""
        if player.inside_building:
            return self.render_interior(grid, player)
        return self.render_street(grid, player)

    def render_isometric(self, grid: "CityGrid", player: "Player") -> str:
        """Prompt #15: Isometric camera angle using / and \\ for 3D effect."""
        half_w = self.vw // 2
        half_h = self.vh // 2
        cx, cy = player.x, player.y

        lines: list[str] = []
        for dy in range(-half_h, half_h + 1):
            y = cy + dy
            offset = " " * (abs(dy) % 2)
            row = [offset]
            for dx in range(-half_w, half_w + 1):
                x = cx + dx
                tile = grid.get_tile(x, y)
                if tile is None:
                    row.append(" ")
                elif x == player.x and y == player.y and not player.inside_building:
                    row.append("@")
                elif tile.terrain == Terrain.ROAD:
                    row.append(".")
                elif tile.terrain == Terrain.GRASS:
                    row.append(",")
                elif tile.terrain == Terrain.BUILDING:
                    row.append("#")
                elif tile.terrain == Terrain.WATER:
                    row.append("~")
                elif tile.terrain == Terrain.PARK:
                    row.append("'")
                elif tile.terrain == Terrain.HILL:
                    row.append("^")
                else:
                    row.append("?")
            lines.append("".join(row))
        return "\n".join(lines)
