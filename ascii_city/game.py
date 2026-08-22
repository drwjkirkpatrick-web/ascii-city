"""Game controller — ties grid, buildings, player, renderer together.

Handles prompts #1-#15 at the logic layer.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from .grid import CityGrid, CityTile, Terrain
from .buildings import Building, place_buildings
from .player import Player, Direction
from .renderer import Renderer, VIEWPORT_W, VIEWPORT_H
from .animations import AnimationManager


@dataclass
class GameState:
    """Serializable game state for persistence (prompts #16, #19)."""

    seed: int = 42
    grid_width: int = 30
    grid_height: int = 18
    player_x: int = 0
    player_y: int = 0
    player_z: int = 0
    inside_building: bool = False
    building_id: int | None = None
    building_floor: int = 0
    view_w: int = 22  # doubled from 11
    view_h: int = 14  # doubled from 7
    isometric: bool = False
    close_in_active: bool = False  # prompt #21
    distance_active: bool = False  # prompt #22
    mini_map_active: bool = False  # prompt #12
    help_active: bool = False  # prompt #20
    voxel_active: bool = False  # prompt #26
    first_person_active: bool = False  # prompt #29


class Game:
    """Main game controller.

    Prompt #1:  City grid
    Prompt #2:  Building placement
    Prompt #3:  Street network (in grid)
    Prompt #4:  Character movement
    Prompt #5:  View window (in renderer)
    """

    def __init__(self, seed: int = 42, width: int = 30, height: int = 18) -> None:
        self.seed = seed
        self.grid = CityGrid(width=width, height=height, seed=seed)
        self.buildings = place_buildings(self.grid, min_buildings=3, seed=seed)
        self.renderer = Renderer(width=VIEWPORT_W, height=VIEWPORT_H, color=True)  # prompt #24
        self.player = Player()
        self.isometric = False
        self.camera_angle = "top-down"
        self.mini_map_active = False
        self.close_in_active = False  # prompt #21
        self.distance_active = False  # prompt #22
        self.help_active = False
        self.voxel_active = False  # prompt #26
        self.first_person_active = False  # prompt #29 (enter via 'F' key)
        self._fp_renderer = None  # prompt #29 (created on demand)
        self.anim_manager = AnimationManager(self.grid)  # prompt #28
        self._find_start_position()

    def _find_start_position(self) -> None:
        """Place player at a road intersection near center (prompt #3, #4)."""
        cx, cy = self.grid.width // 2, self.grid.height // 2
        # Find nearest road
        for radius in range(max(self.grid.width, self.grid.height)):
            for dy in range(-radius, radius + 1):
                for dx in range(-radius, radius + 1):
                    x, y = cx + dx, cy + dy
                    tile = self.grid.get_tile(x, y)
                    if tile and tile.terrain == Terrain.ROAD:
                        self.player.x = x
                        self.player.y = y
                        return
        self.player.x = cx
        self.player.y = cy

    def handle_move(self, direction: Direction) -> bool:
        """Prompt #4: Move player; returns True if moved."""
        if self.player.inside_building:
            return self._move_inside(direction)
        return self.player.move(self.grid, direction)

    def _move_inside(self, direction: Direction) -> bool:
        """Prompt #7 + #8: Movement inside building interior."""
        building = self.grid.buildings.get(self.player.building_id)
        if not building or self.player.building_floor >= len(building.floors):
            return False

        floor = building.floors[self.player.building_floor]
        dx, dy = direction.value

        # Ensure interior position is initialized
        if not hasattr(self.player, "_int_x"):
            self.player._int_x = building.interior_width() // 2
            self.player._int_y = building.interior_height() // 2

        nx = self.player._int_x + dx
        ny = self.player._int_y + dy

        # Bounds check
        if nx < 0 or ny < 0 or nx >= building.interior_width() or ny >= building.interior_height():
            return False

        ch = floor.get(nx, ny)
        if ch == "#":  # wall
            return False
        if ch == " " or ch == "":
            return False

        # Check for special tiles
        if ch == "|":  # door — exit building (prompt #8)
            self.player.exit_building(building.entrance_x, building.entrance_y)
            return True

        if ch == "@":  # lift (prompt #7)
            self.player.inside_lift = True
            self.player._int_x = nx
            self.player._int_y = ny
            return True

        if ch == "▲":  # stairwell (prompt #14)
            # If on top floor, exit to street (roof access)
            if self.player.building_floor >= len(building.floors) - 1:
                self.player.exit_building(building.entrance_x, building.entrance_y)
                return True
            # Otherwise, go up one floor
            self.player.building_floor += 1
            self.player._int_x = nx
            self.player._int_y = ny
            return True

        # Normal floor tile
        self.player._int_x = nx
        self.player._int_y = ny
        return True

    def enter_building_at(self, building_id: int) -> bool:
        """Prompt #8: Player enters a building."""
        building = self.grid.buildings.get(building_id)
        if not building:
            return False
        self.player.enter_building(building_id)
        # Set interior position to entrance (center of top wall)
        self.player._int_x = building.interior_width() // 2
        self.player._int_y = 1
        return True

    def check_enter_building(self) -> bool:
        """Check if player is on a building entrance and enter it."""
        tile = self.grid.get_tile(self.player.x, self.player.y)
        if not tile or tile.building_id is None or tile.terrain != Terrain.BUILDING:
            return False
        return self.enter_building_at(tile.building_id)

    def exit_lift(self) -> None:
        """Prompt #7: Exit the lift to street level."""
        self.player.inside_lift = False

    def handle_key_action(self) -> None:
        """Prompt #7 + #8 + #14: Handle the 'e' (action) key.

        Consolidates enter/exit building, lift interaction, and stairwell usage.
        """
        if self.player.inside_building:
            if self.player.inside_lift:
                self.exit_lift()
            else:
                building = self.grid.buildings.get(self.player.building_id)
                if building:
                    floor = building.floors[self.player.building_floor]
                    ix = getattr(self.player, "_int_x", 0)
                    iy = getattr(self.player, "_int_y", 0)
                    ch = floor.get(ix, iy)
                    if ch == "▲":
                        # Use stairwell (prompt #14)
                        if self.player.building_floor >= len(building.floors) - 1:
                            self.player.exit_building(building.entrance_x, building.entrance_y)
                        else:
                            self.player.building_floor += 1
                    # If on a normal tile or @, nothing special with 'e'
        else:
            self.check_enter_building()

    def toggle_lift_floor(self) -> int | None:
        """Prompt #7: Ride the lift to a different floor.

        Returns the new floor number, or None if not in a lift.
        """
        if not self.player.inside_lift:
            return None
        building = self.grid.buildings.get(self.player.building_id)
        if not building:
            return None
        # Cycle through floors
        new_floor = (self.player.building_floor + 1) % len(building.floors)
        self.player.building_floor = new_floor
        return new_floor

    def toggle_mini_map(self) -> None:
        """Prompt #12: Toggle 360° mini-map view."""
        self.first_person_active = False  # disable 3D view
        self.mini_map_active = not self.mini_map_active

    def toggle_close_in(self) -> None:
        """Prompt #21: Toggle close-in detailed view."""
        self.first_person_active = False  # disable 3D view
        self.close_in_active = not self.close_in_active
        # Close-in and distance are mutually exclusive
        if self.close_in_active:
            self.distance_active = False

    def toggle_distance(self) -> None:
        """Prompt #22: Toggle distance/wide overview view."""
        self.first_person_active = False  # disable 3D view
        self.distance_active = not self.distance_active
        # Close-in and distance are mutually exclusive
        if self.distance_active:
            self.close_in_active = False

    def toggle_help(self) -> None:
        """Prompt #20: Toggle help overlay."""
        self.help_active = not self.help_active

    def toggle_camera_angle(self) -> None:
        """Prompt #15: Toggle between top-down and isometric."""
        self.first_person_active = False  # disable 3D view
        if self.camera_angle == "top-down":
            self.camera_angle = "isometric"
        else:
            self.camera_angle = "top-down"

    def toggle_voxel(self) -> None:
        """Prompt #26: Toggle voxel-style rendering with height lines."""
        self.first_person_active = False  # disable 3D view
        self.voxel_active = not self.voxel_active

    def toggle_first_person(self) -> None:
        """Prompt #29: Toggle first-person 3D view.

        Uses a 120×80 viewport for immersive 3D rendering.
        """
        self.first_person_active = not self.first_person_active
        if self.first_person_active:
            if not hasattr(self, '_fp_renderer') or self._fp_renderer is None:
                self._fp_renderer = Renderer(width=120, height=80, color=True)
            self.voxel_active = False
            self.close_in_active = False
            self.distance_active = False
            self.mini_map_active = False
        else:
            self._fp_renderer = None

    def render(self) -> str:
        """Render the current view."""
        self.renderer.frame += 1  # prompt #27: animate water each frame
        self.anim_manager.update()  # prompt #28: update physics animations
        if self.help_active:
            return self._render_help()
        if self.first_person_active:  # prompt #29
            fp_renderer = getattr(self, '_fp_renderer', None) or self.renderer
            return fp_renderer.render_first_person(self.grid, self.player, self.anim_manager)
        if self.mini_map_active:
            return self._render_mini_map()
        if self.close_in_active:  # prompt #21
            return self.renderer.render_close_in(self.grid, self.player)
        if self.distance_active:  # prompt #22
            return self.renderer.render_distance(self.grid, self.player)
        if self.voxel_active:  # prompt #26
            return self.renderer.render_voxel(self.grid, self.player)
        if self.camera_angle == "isometric" and not self.player.inside_building:
            return self.renderer.render_isometric(self.grid, self.player)
        return self.renderer.render(self.grid, self.player, self.anim_manager)  # prompt #28

    def status(self) -> str:
        """Prompt #13: status bar."""
        return self.player.status(self.grid)

    def _render_help(self) -> str:
        """Prompt #20: Help overlay."""
        return """=== ASCII CITY — CONTROLS ===
Movement:      w (north)  a (west)  s (south)  d (east)
Enter building: e (on a building tile)
Exit building:  e (on a door |)
Lift:           e (enter lift @), then l (call lift / change floor)
Mini-map:       x
Close-in view:  z (detailed nearby view)
Distance view:  v (city-wide overview)
Help:           /
Camera angle:   c (toggle top-down / isometric)
Quit:           q
============================="""

    def _render_mini_map(self) -> str:
        """Prompt #12: 360° mini-map."""
        from .grid import TERRAIN_SYMBOL
        lines = ["=== MINI-MAP ==="]
        for y in range(self.grid.height):
            row = []
            for x in range(self.grid.width):
                if x == self.player.x and y == self.player.y and not self.player.inside_building:
                    row.append("@")
                else:
                    tile = self.grid.get_tile(x, y)
                    row.append(TERRAIN_SYMBOL.get(tile.terrain if tile else None, " "))
            lines.append("".join(row))
        lines.append("Legend: @=you  .=road  ,=grass  #=building  ~=water  '=park  ^=hill")
        return "\n".join(lines)

    def to_state(self) -> GameState:
        """Prompt #19: Serialize state for persistence."""
        return GameState(
            seed=self.seed,
            grid_width=self.grid.width,
            grid_height=self.grid.height,
            player_x=self.player.x,
            player_y=self.player.y,
            player_z=self.player.z,
            inside_building=self.player.inside_building,
            building_id=self.player.building_id,
            building_floor=self.player.building_floor,
            view_w=self.renderer.vw,
            view_h=self.renderer.vh,
            isometric=self.isometric,
            close_in_active=self.close_in_active,
            distance_active=self.distance_active,
            mini_map_active=self.mini_map_active,
            help_active=self.help_active,
            voxel_active=self.voxel_active,
            first_person_active=self.first_person_active,
        )

    @classmethod
    def from_state(cls, state: GameState) -> "Game":
        """Prompt #19: Restore from serialized state."""
        game = cls(seed=state.seed, width=state.grid_width, height=state.grid_height)
        game.player.x = state.player_x
        game.player.y = state.player_y
        game.player.z = state.player_z
        game.player.inside_building = state.inside_building
        game.player.building_id = state.building_id
        game.player.building_floor = state.building_floor
        game.renderer = Renderer(width=state.view_w, height=state.view_h, color=True)
        game.isometric = state.isometric
        game.close_in_active = state.close_in_active
        game.distance_active = state.distance_active
        game.mini_map_active = state.mini_map_active
        game.help_active = state.help_active
        game.voxel_active = state.voxel_active
        game.first_person_active = state.first_person_active  # prompt #29
        if state.isometric:
            game.camera_angle = "isometric"
        return game
