"""Renderer — prompts #5 (view window), #12 (mini-map), #13 (status), #15 (camera angles).

Prompt #5:   Fixed-size viewport centered on player; renders only visible tiles.
Prompt #12:  Full 360° mini-map (distant overview).
Prompt #13:  Coordinate display via player.status().
Prompt #15:  ASCII camera angles — top-down (default) and isometric.

NEW:
Prompt #21: Close-in render — detailed zoomed-in view showing adjacent tiles
            with enhanced detail (building door/doorway markers, elevation hints).
Prompt #22: Distance render — wide contextual overview showing player position
            relative to the entire city layout.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from .grid import TERRAIN_SYMBOL, TERRAIN_COLOR, Terrain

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

    # ── Prompt #21: Close-in render ─────────────────────────────────────
    # A detailed zoomed-in view (3×3 area around player) with enhanced detail.
    # Shows building door markers, directional arrows, and elevation.

    def render_close_in(self, grid: "CityGrid", player: "Player") -> str:
        """Prompt #21: Detailed close-in view of the 3×3 area around the player.

        Shows enhanced detail:
        - Arrow indicating player's facing direction
        - Building door markers (D) where building entrances are
        - Elevation numbers for hills/stairs
        - Water depth indicators
        """
        if player.inside_building:
            return self._render_close_in_interior(grid, player)

        cx, cy = player.x, player.y
        # Direction arrow for the player
        dir_arrows = {"N": "↑", "S": "↓", "E": "→", "W": "←"}
        player_marker = dir_arrows.get(player.direction, "@")

        lines = ["=== CLOSE-IN VIEW ==="]
        for dy in range(-1, 2):
            row = []
            for dx in range(-1, 2):
                x, y = cx + dx, cy + dy
                tile = grid.get_tile(x, y)

                if tile is None:
                    row.append("   ")
                    continue

                if x == cx and y == cy and not player.inside_building:
                    # Player — show directional marker
                    row.append(f"[{player_marker}]")
                    continue

                # Enhanced tile display (3 chars wide for alignment)
                symbol = TERRAIN_SYMBOL.get(tile.terrain, "?")
                extra = ""

                # Building door marker
                if tile.terrain == Terrain.BUILDING and tile.building_id is not None:
                    building = grid.buildings.get(tile.building_id)
                    if building and (x, y) == (building.entrance_x, building.entrance_y):
                        extra = "D"  # Door marker
                    else:
                        extra = str(building.id % 10) if building else "#"
                # Hill elevation
                elif tile.terrain == Terrain.HILL:
                    extra = str(tile.elevation)
                # Water depth
                elif tile.terrain == Terrain.WATER:
                    extra = "~"

                row.append(f"[{symbol}{extra}]")
            lines.append("".join(row))

        lines.append("D=door  #=building  ^=hill/elevation  ~=water")
        return "\n".join(lines)

    def _render_close_in_interior(self, grid: "CityGrid", player: "Player") -> str:
        """Close-in view for building interiors."""
        building = grid.buildings.get(player.building_id) if player.building_id else None
        if not building:
            return "=== CLOSE-IN VIEW ===\n(no building)"

        floor = building.floors[player.building_floor]
        iw = len(floor.interior[0])
        ih = len(floor.interior)
        cx = getattr(player, "_int_x", iw // 2)
        cy = getattr(player, "_int_y", ih // 2)

        lines = [f"=== CLOSE-IN (Floor {player.building_floor}) ==="]
        for dy in range(-1, 2):
            row = []
            for dx in range(-1, 2):
                x, y = cx + dx, cy + dy
                if x < 0 or y < 0 or x >= iw or y >= ih:
                    row.append("   ")
                    continue
                ch = floor.get(x, y)
                if x == cx and y == cy:
                    row.append("[>]")  # Player marker
                else:
                    row.append(f"[{ch} ]")
            lines.append("".join(row))
        return "\n".join(lines)

    # ── Prompt #22: Distance render ─────────────────────────────────────
    # A wide contextual overview showing the player's position relative
    # to the entire city. Shows a scaled-down version of the full grid.

    def render_distance(self, grid: "CityGrid", player: "Player") -> str:
        """Prompt #22: Wide contextual overview of the entire city.

        Shows the full grid at a reduced scale with the player's position
        marked. Useful for orientation and finding distant landmarks.
        """
        if player.inside_building:
            # Show building floor overview instead
            building = grid.buildings.get(player.building_id) if player.building_id else None
            if not building:
                return self.render_distance(grid, player)

            lines = [f"=== DISTANCE VIEW (Floor {player.building_floor}/{len(building.floors)-1}) ==="]
            for y in range(len(building.floors)):
                if y == player.building_floor:
                    marker = " > "
                else:
                    marker = "   "
                floor_label = f"  [F{y}]{marker}"
                lines.append(floor_label)
            lines.append(f"Use lift (L) to change floors. {len(building.floors)} floors total.")
            return "\n".join(lines)

        gw, gh = grid.width, grid.height
        pw, ph = 40, max(1, int(40 * gh / gw))  # target width
        pw = min(pw, gw)
        ph = min(ph, gh)

        lines = ["=== DISTANCE VIEW ==="]
        # Scale: each char represents roughly gw/pw columns
        x_step = max(1, gw // pw)
        y_step = max(1, gh // ph)

        for y in range(0, gh, y_step):
            row = []
            for x in range(0, gw, x_step):
                tile = grid.get_tile(x, y)
                if tile is None:
                    row.append(" ")
                elif x == player.x and y == player.y:
                    row.append("@")  # Player marker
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

        lines.append("Legend: @=you  .=road  ,=grass  #=building  ~=water  '=park  ^=hill")
        lines.append(f"Full map: {gw}×{gh} | Zoom: {x_step}:{y_step} scale")
        return "\n".join(lines)
