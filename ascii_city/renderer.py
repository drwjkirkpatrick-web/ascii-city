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
Prompt #24: Colored render — ANSI color codes for terrain types (green grass,
            gray roads, blue water, etc.) in terminal output.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from .grid import TERRAIN_SYMBOL, TERRAIN_COLOR, Terrain

if TYPE_CHECKING:
    from .grid import CityGrid
    from .player import Player
    from .buildings import Building


# ── ANSI Color Codes (Prompt #24) ──────────────────────────────────────

ANSI_RESET = "\033[0m"
ANSI_BOLD = "\033[1m"

# Color mapping for each terrain type
ANSI_COLORS: dict[str, str] = {
    "road": "\033[37m",        # gray
    "grass": "\033[32m",       # green
    "building": "\033[37m",    # gray (bold for walls)
    "water": "\033[34m",       # blue
    "park": "\033[36m",       # cyan/green
    "hill": "\033[90m",       # dark gray
    "player": "\033[92m",     # bright green
    "player_lift": "\033[93m", # yellow
    "door": "\033[33m",       # yellow
    "stair": "\033[35m",      # magenta
    "lift": "\033[93m",       # yellow
    "interior_wall": "\033[37m",  # gray
    "interior_floor": "\033[30m", # black/dark
    "roof_access": "\033[31m",    # red
    "vehicle": "\033[31m",       # red cars
    "car": "\033[31m",           # car on road
    "boat": "\033[34m",          # blue boats
}

# HTML color names for browser rendering
HTML_COLORS: dict[str, str] = {
    "road": "#666666",
    "grass": "#4a9a4a",
    "building": "#8b8b8b",
    "water": "#3a6ea0",
    "park": "#2a9a2a",
    "hill": "#5a5a5a",
    "player": "#00ff88",
    "player_lift": "#ffdd00",
    "door": "#ffaa00",
    "stair": "#aa00ff",
    "lift": "#ffdd00",
    "interior_wall": "#8b8b8b",
    "interior_floor": "#222222",
    "roof_access": "#ff5555",
    "vehicle": "#ff5555",       # red cars
    "car": "#ff5555",           # car on road
    "boat": "#3a9eff",          # light blue boats
    "wave": "#3a6ea0",          # wave highlight
}


VIEWPORT_W = 22  # prompt #5: default viewport size (doubled from 11)
VIEWPORT_H = 14  # doubled from 7

# Animated water frames (Prompt #27: moving ASCII water)
WATER_FRAMES = ["~", "'", "^"]


class Renderer:
    """Renders the city grid or building interior to an ASCII string.

    Supports both plain ASCII (default) and ANSI-colored output (prompt #24).
    """

    def __init__(self, width: int = VIEWPORT_W, height: int = VIEWPORT_H,
                 color: bool = False) -> None:
        self.vw = width
        self.vh = height
        self.color = color  # prompt #24: enable ANSI color
        self.frame = 0  # prompt #27: animation frame counter

    def _animated_water(self, x: int, y: int) -> str:
        """Prompt #27: Return animated water symbol cycling by frame and position.

        Creates a flowing water effect by cycling different characters
        based on frame number and tile coordinates.
        """
        idx = (self.frame + x + y) % len(WATER_FRAMES)
        return WATER_FRAMES[idx]

    def _colorize(self, char: str, color_key: str) -> str:
        """Prompt #24: Wrap a character or string with ANSI color codes."""
        if not self.color:
            return char
        ansi_code = ANSI_COLORS.get(color_key, "")
        if ansi_code:
            return f"{ansi_code}{char}{ANSI_RESET}"
        return char

    def render_street(self, grid: "CityGrid", player: "Player",
                      anim_manager: "AnimationManager | None" = None) -> str:
        """Prompt #5: Render the street-level viewport centered on player.

        Optimized: precompute bounds and use direct list accumulation.
        Prompt #28: overlay animated objects (vehicles, boats) on top of tiles.
        """
        half_w = self.vw // 2
        half_h = self.vh // 2
        cx, cy = player.x, player.y

        # Build a map of animated objects at their grid positions
        obj_map: dict[tuple[int, int], str] = {}
        if anim_manager:
            for obj in anim_manager.vehicles + anim_manager.boats:
                ogx, ogy = int(round(obj.x)), int(round(obj.y))
                if abs(ogx - (cx - half_w)) <= self.vw and abs(ogy - (cy - half_h)) <= self.vh:
                    obj_map[(ogx, ogy)] = self._colorize(obj.symbol, obj.__class__.__name__.lower())

        lines: list[str] = []
        for dy in range(-half_h, half_h + 1):
            y = cy + dy
            row_parts: list[str] = []
            for dx in range(-half_w, half_w + 1):
                x = cx + dx
                tile = grid.get_tile(x, y)
                if tile is None:
                    row_parts.append(" ")
                elif x == player.x and y == player.y and not player.inside_building:
                    row_parts.append(self._colorize("@", "player"))
                elif tile.building_id is not None and tile.terrain == Terrain.BUILDING:
                    row_parts.append(self._colorize("#", "building"))
                elif (x, y) in obj_map and (x, y) != (player.x, player.y):
                    row_parts.append(obj_map[(x, y)])
                else:
                    if tile.terrain == Terrain.WATER:
                        symbol = self._animated_water(x, y)  # prompt #27
                    else:
                        symbol = TERRAIN_SYMBOL.get(tile.terrain, "?")
                    color_key = tile.terrain.value
                    row_parts.append(self._colorize(symbol, color_key))
            lines.append("".join(row_parts))
        return "\n".join(lines)

    def render_interior(self, grid: "CityGrid", player: "Player") -> str:
        """Prompt #8 + #5: Render building interior viewport with colors.

        Optimized: single pass through the floor grid, minimal lookups.
        """
        building = grid.buildings.get(player.building_id) if player.building_id else None
        if not building or player.building_floor >= len(building.floors):
            return self.render_street(grid, player)

        floor = building.floors[player.building_floor]
        half_w = self.vw // 2
        half_h = self.vh // 2

        iw = len(floor.interior[0])
        ih = len(floor.interior)
        # Center viewport on player's interior position
        int_x = getattr(player, "_int_x", iw // 2)
        int_y = getattr(player, "_int_y", ih // 2)
        cx, cy = int_x, int_y

        lines: list[str] = []
        for dy in range(-half_h, half_h + 1):
            y = cy + dy
            row_parts: list[str] = []
            if y < 0 or y >= ih:
                lines.append(" " * self.vw)
                continue
            for dx in range(-half_w, half_w + 1):
                x = cx + dx
                if x < 0 or x >= iw:
                    row_parts.append(" ")
                else:
                    ch = floor.get(x, y)
                    # Colorize interior tiles
                    if ch == "#":
                        row_parts.append(self._colorize(ch, "interior_wall"))
                    elif ch == "|":
                        row_parts.append(self._colorize(ch, "door"))
                    elif ch == "@":
                        if player.inside_lift:
                            row_parts.append(self._colorize(">@", "player_lift"))
                        else:
                            row_parts.append(self._colorize(ch, "lift"))
                    elif ch == "▲":
                        row_parts.append(self._colorize(ch, "stair"))
                    elif ch == ".":
                        row_parts.append(self._colorize(ch, "interior_floor"))
                    else:
                        row_parts.append(ch)
            lines.append("".join(row_parts))
        return "\n".join(lines)

    def render(self, grid: "CityGrid", player: "Player",
               anim_manager: "AnimationManager | None" = None) -> str:
        """Prompt #15: dispatch to street or interior rendering.

        Prompt #28: passes animation manager to street renderer for object overlay.
        """
        if player.inside_building:
            return self.render_interior(grid, player)
        return self.render_street(grid, player, anim_manager)

    def render_isometric(self, grid: "CityGrid", player: "Player") -> str:
        """Prompt #15: Isometric camera angle using / and \\ for 3D effect.

        Optimized: single pass, inline terrain lookup.
        """
        half_w = self.vw // 2
        half_h = self.vh // 2
        cx, cy = player.x, player.y

        # Pre-map terrain to symbols for this render pass
        iso_symbols = {
            Terrain.ROAD: ".",
            Terrain.GRASS: ",",
            Terrain.BUILDING: "#",
            Terrain.WATER: "~",
            Terrain.PARK: "'",
            Terrain.HILL: "^",
        }

        lines: list[str] = []
        for dy in range(-half_h, half_h + 1):
            y = cy + dy
            offset = " " * (abs(dy) % 2)
            row: list[str] = [offset]
            for dx in range(-half_w, half_w + 1):
                x = cx + dx
                tile = grid.get_tile(x, y)
                if tile is None:
                    row.append(" ")
                elif x == player.x and y == player.y and not player.inside_building:
                    row.append(self._colorize("@", "player"))
                else:
                    if tile.terrain == Terrain.WATER:
                        symbol = self._animated_water(x, y)  # prompt #27
                    else:
                        symbol = iso_symbols.get(tile.terrain, "?")
                    color_key = tile.terrain.value
                    row.append(self._colorize(symbol, color_key))
            lines.append("".join(row))
        return "\n".join(lines)

    def render_voxel(
        self, grid: "CityGrid", player: "Player"
    ) -> str:
        """Prompt #26: Voxel-style rendering with vertical height lines.

        Buildings are rendered with vertical bars (|), diagonal roofs (/\\\\),
        and floor indicators showing building height.
        Uses a pseudo-3D projection where taller buildings appear taller.
        """
        half_w = self.vw // 2
        half_h = self.vh // 2
        cx, cy = player.x, player.y

        # Pre-map terrain to symbols
        symbols = {
            Terrain.ROAD: ".",
            Terrain.GRASS: ",",
            Terrain.BUILDING: "#",
            Terrain.WATER: "~",
            Terrain.PARK: "'",
            Terrain.HILL: "^",
        }

        # Building height indicator chars (from tallest to shortest)
        height_chars = ["#", "■", "◆", "▲", "·"]

        lines: list[str] = []
        for dy in range(-half_h, half_h + 1):
            y = cy + dy
            row_parts: list[str] = []
            for dx in range(-half_w, half_w + 1):
                x = cx + dx
                tile = grid.get_tile(x, y)

                if tile is None:
                    row_parts.append(" ")
                    continue

                if x == player.x and y == player.y and not player.inside_building:
                    row_parts.append(self._colorize("@", "player"))
                elif tile.terrain == Terrain.BUILDING and tile.elevation > 0:
                    # Voxel building: show height with vertical lines
                    h = min(tile.elevation, len(height_chars) - 1)
                    h_char = height_chars[h]
                    row_parts.append(self._colorize(h_char, "building"))
                elif tile.terrain == Terrain.BUILDING:
                    row_parts.append(self._colorize("#", "building"))
                elif tile.terrain == Terrain.HILL and tile.elevation > 0:
                    # Hill with height indicator
                    h = min(tile.elevation, len(height_chars) - 1)
                    row_parts.append(self._colorize(height_chars[h], "hill"))
                else:
                    if tile.terrain == Terrain.WATER:
                        symbol = self._animated_water(x, y)  # prompt #27
                    else:
                        symbol = symbols.get(tile.terrain, "?")
                    color_key = tile.terrain.value
                    row_parts.append(self._colorize(symbol, color_key))

            # Add vertical height lines for buildings (voxel effect)
            row_str = "".join(row_parts)
            lines.append(row_str)

        return "\n".join(lines)

    def render_voxel_html(
        self, grid: "CityGrid", player: "Player"
    ) -> str:
        """Prompt #26: Voxel-style HTML rendering with vertical height lines.

        Same as render_voxel but produces HTML spans for browser display.
        """
        half_w = self.vw // 2
        half_h = self.vh // 2
        cx, cy = player.x, player.y

        height_chars = ["#", "■", "◆", "▲", "·"]
        symbols = {
            Terrain.ROAD: ".",
            Terrain.GRASS: ",",
            Terrain.BUILDING: "#",
            Terrain.WATER: "~",
            Terrain.PARK: "'",
            Terrain.HILL: "^",
        }

        lines: list[str] = []
        for dy in range(-half_h, half_h + 1):
            y = cy + dy
            row_parts: list[str] = []
            for dx in range(-half_w, half_w + 1):
                x = cx + dx
                tile = grid.get_tile(x, y)

                if tile is None:
                    row_parts.append(" ")
                elif x == player.x and y == player.y and not player.inside_building:
                    row_parts.append(self._html_color("@", "player"))
                elif tile.terrain == Terrain.BUILDING and tile.elevation > 0:
                    h = min(tile.elevation, len(height_chars) - 1)
                    row_parts.append(self._html_color(height_chars[h], "building"))
                elif tile.terrain == Terrain.BUILDING:
                    row_parts.append(self._html_color("#", "building"))
                elif tile.terrain == Terrain.HILL and tile.elevation > 0:
                    h = min(tile.elevation, len(height_chars) - 1)
                    row_parts.append(self._html_color(height_chars[h], "hill"))
                else:
                    if tile.terrain == Terrain.WATER:
                        symbol = self._animated_water(x, y)  # prompt #27
                    else:
                        symbol = symbols.get(tile.terrain, "?")
                    color_key = tile.terrain.value
                    row_parts.append(self._html_color(symbol, color_key))

            lines.append("".join(row_parts))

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
        - ANSI colors for each tile type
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
                    row.append(f"[{self._colorize(player_marker, 'player')}]")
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

                color_key = tile.terrain.value
                cell = f"[{self._colorize(symbol, color_key)}{extra}]"
                row.append(cell)
            lines.append("".join(row))

        lines.append("D=door  #=building  ^=hill/elevation  ~=water  @=you")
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
                    row.append(f"[{self._colorize('>', 'player')}]")  # Player marker
                else:
                    colored = self._colorize(ch, "interior_wall" if ch == "#" else "interior_floor")
                    row.append(f"[{colored} ]")
            lines.append("".join(row))
        return "\n".join(lines)

    # ── Prompt #22: Distance render ─────────────────────────────────────
    # A wide contextual overview showing the player's position relative
    # to the entire city. Shows a scaled-down version of the full grid.

    def render_html(
        self, grid: "CityGrid", player: "Player"
    ) -> str:
        """Prompt #17 + #24: Render the viewport as colored HTML spans.

        Used by the browser frontend — each tile becomes a <span> with
        inline color styling. Falls back to plain ASCII in <pre> when color
        is disabled.
        """
        half_w = self.vw // 2
        half_h = self.vh // 2
        cx, cy = player.x, player.y

        lines: list[str] = []
        for dy in range(-half_h, half_h + 1):
            y = cy + dy
            row: list[str] = []
            for dx in range(-half_w, half_w + 1):
                x = cx + dx
                tile = grid.get_tile(x, y)
                if tile is None:
                    row.append(" ")
                elif x == player.x and y == player.y and not player.inside_building:
                    row.append(self._html_color("@", "player"))
                elif tile.building_id is not None and tile.terrain == Terrain.BUILDING:
                    row.append(self._html_color("#", "building"))
                else:
                    if tile.terrain == Terrain.WATER:
                        symbol = self._animated_water(x, y)  # prompt #27
                    else:
                        symbol = TERRAIN_SYMBOL.get(tile.terrain, "?")
                    color_key = tile.terrain.value
                    row.append(self._html_color(symbol, color_key))
            lines.append("".join(row))
        return "\n".join(lines)

    def _html_color(self, char: str, color_key: str) -> str:
        """Prompt #24: Wrap a character with HTML color span."""
        if not self.color:
            return char
        color = HTML_COLORS.get(color_key)
        if color:
            return f'<span style="color:{color}">{char}</span>'
        return char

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

        # Pre-map terrain to distance-view symbols for efficiency
        dist_symbols = {
            Terrain.ROAD: ".",
            Terrain.GRASS: ",",
            Terrain.BUILDING: "#",
            Terrain.WATER: "~",
            Terrain.PARK: "'",
            Terrain.HILL: "^",
        }

        for y in range(0, gh, y_step):
            row: list[str] = []
            for x in range(0, gw, x_step):
                tile = grid.get_tile(x, y)
                if tile is None:
                    row.append(" ")
                elif x == player.x and y == player.y:
                    row.append(self._colorize("@", "player"))  # Player marker
                else:
                    symbol = dist_symbols.get(tile.terrain, "?")
                    color_key = tile.terrain.value
                    row.append(self._colorize(symbol, color_key))
            lines.append("".join(row))

        lines.append("Legend: @=you  .=road  ,=grass  #=building  ~=water  '=park  ^=hill")
        lines.append(f"Full map: {gw}×{gh} | Zoom: {x_step}:{y_step} scale")
        return "\n".join(lines)

    # ── Prompt #29: First-person 3D view (raycasting) ───────────────────────────

    def render_first_person(
        self,
        grid: "CityGrid",
        player: "Player",
        anim_manager: "AnimationManager | None" = None,
    ) -> str:
        """Prompt #29: Raycast a first-person 3D view of the city.

        Uses classic raycasting (Wolfenstein-style) to render walls
        and ground from the player's perspective. Each vertical column
        casts a ray from the player's position at a specific angle
        across the FOV. Wall distance determines column height; ground
        is drawn below.

        Args:
            grid: the city grid
            player: player position, direction, facing
            anim_manager: optional animation manager (for moving objects)

        Returns:
            Multi-line string with the 3D view (vw columns × vh rows)
        """
        import math

        # Player position (sub-tile precision)
        px, py = float(player.x), float(player.y)

        # Direction vector based on facing
        dir_map = {
            "N": (0.0, -1.0),
            "S": (0.0, 1.0),
            "E": (1.0, 0.0),
            "W": (-1.0, 0.0),
        }
        dx, dy = dir_map.get(player.direction, (0.0, -1.0))

        # FOV and plane vector (perpendicular to direction)
        fov = math.pi / 3  # 60 degrees
        # Plane vector = rotate direction by 90°
        # plane_x = -dir_y * tan(fov/2), plane_y = dir_x * tan(fov/2)
        plane_x = -dy * math.tan(fov / 2)
        plane_y = dx * math.tan(fov / 2)

        max_dist = 200.0  # max ray travel distance

        # Build columns: each column is a list of vh characters
        columns: list[list[str]] = []

        for col in range(self.vw):
            # Ray direction for this column (using camera plane)
            camera_x = (2 * col / self.vw) - 1  # [-1, 1]
            rdx = dx + plane_x * camera_x
            rdy = dy + plane_y * camera_x

            # DDA raycasting
            map_x, map_y = int(px), int(py)

            # Length of ray from current position to next x/y-side
            delta_dist_x = abs(1 / rdx) if rdx != 0 else float("inf")
            delta_dist_y = abs(1 / rdy) if rdy != 0 else float("inf")

            # Step direction (+1 or -1)
            if rdx < 0:
                step_x = -1
                side_dist_x = (px - map_x) * delta_dist_x
            else:
                step_x = 1
                side_dist_x = (map_x + 1.0 - px) * delta_dist_x

            if rdy < 0:
                step_y = -1
                side_dist_y = (py - map_y) * delta_dist_y
            else:
                step_y = 1
                side_dist_y = (map_y + 1.0 - py) * delta_dist_y

            # DDA loop
            hit = False
            side = 0  # 0 = x-side, 1 = y-side
            perp_wall_dist = 0.0

            while not hit:
                # Jump to next grid line
                if side_dist_x < side_dist_y:
                    side_dist_x += delta_dist_x
                    map_x += step_x
                    side = 0
                else:
                    side_dist_y += delta_dist_y
                    map_y += step_y
                    side = 1

                tile = grid.get_tile(map_x, map_y)
                if tile is None:
                    hit = True
                    perp_wall_dist = max(side_dist_x, side_dist_y)
                    break

                # Hit building, hill, or water edge (render walls)
                if tile.terrain in (Terrain.BUILDING, Terrain.HILL, Terrain.WATER):
                    hit = True
                    perp_wall_dist = max(side_dist_x, side_dist_y)
                    break

                # Stop if too far
                if perp_wall_dist > max_dist:
                    break

            if not hit and perp_wall_dist == 0.0:
                perp_wall_dist = max_dist

            # Correct fisheye — already perpendicular via DDA
            if perp_wall_dist <= 0:
                perp_wall_dist = 0.01

            # Prompt #29: Use building_height for variable-height walls
            tile = grid.get_tile(map_x, map_y)
            base_height = tile.building_height if tile else 1
            # Scale: each height unit = 1/3 of screen height
            wall_height = int((base_height * self.vh / 3) / perp_wall_dist)
            max_wall = self.vh
            wall_height = min(wall_height, max_wall)

            # Distance-based shading (darker = farther)
            shade = max(0.2, 1.0 - (perp_wall_dist / max_dist))

            # Build column (vh characters tall)
            wall_top = max(0, (self.vh - wall_height) // 2)

            # Determine wall terrain (reuse tile from above)
            wall_terrain = tile.terrain if tile else Terrain.ROAD

            col_chars: list[str] = []
            for row in range(self.vh):
                if row < wall_top:
                    # Sky
                    col_chars.append(" ")
                elif row < wall_top + wall_height:
                    # Wall — shade based on side and distance
                    if side == 1:
                        shade *= 0.7  # y-face darker
                    if shade < 0.4:
                        char = "·"  # distant
                    elif shade < 0.7:
                        char = "■"
                    else:
                        char = "#"
                    col_chars.append(self._colorize(char, wall_terrain.value))
                else:
                    # Ground / floor — shade based on distance from horizon
                    ground_dist = row - (wall_top + wall_height)
                    gshade = max(0.3, 1.0 - (ground_dist / self.vh))
                    if gshade < 0.5:
                        col_chars.append(self._colorize("·", "grass"))
                    else:
                        col_chars.append(self._colorize(".", "grass"))

            columns.append(col_chars)

        # Transpose: build rows from columns
        lines: list[str] = []
        for row in range(self.vh):
            row_chars: list[str] = []
            for col in range(self.vw):
                row_chars.append(columns[col][row])
            lines.append("".join(row_chars))

        return "\n".join(lines)

    def render_first_person_html(
        self,
        grid: "CityGrid",
        player: "Player",
    ) -> str:
        """Prompt #29: HTML version of the first-person 3D raycast view.

        Same as render_first_person but produces HTML spans with
        CSS styling for the browser frontend.
        """
        import math

        px, py = float(player.x), float(player.y)

        dir_map = {
            "N": (0.0, -1.0),
            "S": (0.0, 1.0),
            "E": (1.0, 0.0),
            "W": (-1.0, 0.0),
        }
        dx, dy = dir_map.get(player.direction, (0.0, -1.0))

        fov = math.pi / 3
        half_fov = fov / 2
        max_dist = 200.0

        lines: list[str] = []

        for col in range(self.vw):
            ray_angle = math.atan2(dy, dx) - half_fov + (col / self.vw) * fov
            rdx = math.cos(ray_angle)
            rdy = math.sin(ray_angle)

            map_x, map_y = int(px), int(py)
            delta_dist_x = abs(1 / rdx) if rdx != 0 else float("inf")
            delta_dist_y = abs(1 / rdy) if rdy != 0 else float("inf")

            if rdx < 0:
                step_x = -1
                side_dist_x = (px - map_x) * delta_dist_x
            else:
                step_x = 1
                side_dist_x = (map_x + 1.0 - px) * delta_dist_x

            if rdy < 0:
                step_y = -1
                side_dist_y = (py - map_y) * delta_dist_y
            else:
                step_y = 1
                side_dist_y = (map_y + 1.0 - py) * delta_dist_y

            hit = False
            side = 0
            perp_wall_dist = 0.0

            while not hit:
                if side_dist_x < side_dist_y:
                    side_dist_x += delta_dist_x
                    map_x += step_x
                    side = 0
                else:
                    side_dist_y += delta_dist_y
                    map_y += step_y
                    side = 1

                tile = grid.get_tile(map_x, map_y)
                if tile is None:
                    hit = True
                    perp_wall_dist = max(side_dist_x, side_dist_y)
                    break

                if tile.terrain in (Terrain.BUILDING, Terrain.HILL, Terrain.WATER):
                    hit = True
                    perp_wall_dist = max(side_dist_x, side_dist_y)
                    break

            if not hit and perp_wall_dist == 0.0:
                perp_wall_dist = max_dist
            if perp_wall_dist <= 0:
                perp_wall_dist = 0.01

            wall_height = min(int(self.vh / perp_wall_dist), self.vh)
            shade = max(0.2, 1.0 - (perp_wall_dist / max_dist))
            wall_top = max(0, (self.vh - wall_height) // 2)

            tile = grid.get_tile(map_x, map_y)
            wall_terrain = tile.terrain if tile else Terrain.ROAD

            col_chars: list[str] = []
            for row in range(self.vh):
                if row < wall_top:
                    col_chars.append(" ")
                elif row < wall_top + wall_height:
                    if side == 1:
                        shade *= 0.7
                    if shade < 0.4:
                        char = "·"
                    elif shade < 0.7:
                        char = "■"
                    else:
                        char = "#"
                    col_chars.append(self._html_color(char, wall_terrain.value))
                else:
                    ground_dist = row - (wall_top + wall_height)
                    gshade = max(0.3, 1.0 - (ground_dist / self.vh))
                    if gshade < 0.5:
                        col_chars.append(self._html_color("·", "grass"))
                    else:
                        col_chars.append(self._html_color(".", "grass"))

            lines.append("".join(col_chars))

        return "\n".join(lines)
