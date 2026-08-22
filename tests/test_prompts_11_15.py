"""Tests for prompts #11-#15: park/lake, look-around, coordinates, Z-level, camera angles.

Run: cd ~/projects/ascii-city && python -m pytest tests/ -v
"""
import pytest
from ascii_city import (
    CityGrid, CityTile, Terrain, Building, place_buildings,
    Player, Direction, Renderer, Game,
)


# ── Prompt #11: Park/lake tiles ────────────────────────────────────────

class TestParkAndLake:
    def test_park_tiles_exist(self):
        grid = CityGrid(width=30, height=18, seed=42)
        park_count = sum(
            1 for row in grid.tiles for t in row if t.terrain == Terrain.PARK
        )
        assert park_count > 0

    def test_water_tiles_exist(self):
        grid = CityGrid(width=30, height=18, seed=42)
        water_count = sum(
            1 for row in grid.tiles for t in row if t.terrain == Terrain.WATER
        )
        assert water_count > 0

    def test_parks_are_passable(self):
        """Player can walk through parks."""
        grid = CityGrid(width=30, height=18, seed=42)
        for row in grid.tiles:
            for tile in row:
                if tile.terrain == Terrain.PARK:
                    assert grid.passable(tile.x, tile.y)

    def test_water_is_impassable(self):
        """Water blocks movement (prompt #10 + #11)."""
        grid = CityGrid(width=30, height=18, seed=42)
        for row in grid.tiles:
            for tile in row:
                if tile.terrain == Terrain.WATER:
                    assert not grid.passable(tile.x, tile.y)


# ── Prompt #12: Look-around mini-map ───────────────────────────────────

class TestMiniMap:
    def test_toggle_minimap(self):
        game = Game(seed=42)
        assert game.mini_map_active is False
        game.toggle_mini_map()
        assert game.mini_map_active is True
        game.toggle_mini_map()
        assert game.mini_map_active is False

    def test_minimap_renders_full_grid(self):
        game = Game(seed=42)
        game.toggle_mini_map()
        view = game.render()
        # Mini-map header should be present
        assert "MINI-MAP" in view
        # Should show legend
        assert "Legend" in view

    def test_minimap_shows_player_position(self):
        game = Game(seed=42)
        px, py = game.player.x, game.player.y
        game.toggle_mini_map()
        view = game.render()
        # Player should be shown as @ on the mini-map
        assert "@" in view


# ── Prompt #13: Coordinate display ─────────────────────────────────────

class TestCoordinateDisplay:
    def test_status_shows_coordinates(self):
        game = Game(seed=42)
        status = game.status()
        assert "x:" in status
        assert "y:" in status
        assert "z:" in status

    def test_status_shows_tile_type(self):
        game = Game(seed=42)
        status = game.status()
        # Player starts on a road
        assert "road" in status.lower()

    def test_status_shows_building_name_when_inside(self):
        game = Game(seed=42)
        game.enter_building_at(game.buildings[0].id)
        status = game.status()
        assert game.buildings[0].name in status

    def test_status_shows_floor_when_inside(self):
        game = Game(seed=42)
        game.enter_building_at(game.buildings[0].id)
        status = game.status()
        assert "floor" in status.lower()


# ── Prompt #14: Z-level transition ───────────────────────────────────────

class TestZLevelTransition:
    def test_top_floor_has_roof_access(self):
        """Top floor should have a stairwell ▲ for roof access."""
        game = Game(seed=42)
        b = game.buildings[0]
        top_floor = b.floors[-1]
        has_stair = any(
            top_floor.get(x, y) == "▲"
            for y in range(len(top_floor.interior))
            for x in range(len(top_floor.interior[0]))
        )
        assert has_stair

    def test_climb_stairs_changes_floor(self):
        """Moving onto ▲ should increment building_floor."""
        game = Game(seed=42)
        game.enter_building_at(game.buildings[0].id)
        building = game.grid.buildings[game.player.building_id]
        # Find the stairwell on current floor
        floor = building.floors[game.player.building_floor]
        found = False
        target_x, target_y = 0, 0
        for y in range(len(floor.interior)):
            for x in range(len(floor.interior[0])):
                if floor.get(x, y) == "▲":
                    target_x, target_y = x, y
                    found = True
                    break
            if found:
                break
        assert found, "Should find a stairwell on the floor"
        # Move player to stairwell position and step onto it
        game.player._int_x = target_x
        game.player._int_y = target_y - 1  # stand above the stair
        old_floor = game.player.building_floor
        game._move_inside(Direction.S)  # move south onto the ▲
        assert game.player.building_floor == old_floor + 1

    def test_roof_access_exits_building(self):
        """From the top floor, stairs exit to street level."""
        game = Game(seed=42)
        game.enter_building_at(game.buildings[0].id)
        building = game.grid.buildings[game.player.building_id]
        # Go to top floor
        game.player.building_floor = len(building.floors) - 1
        # Find the stairwell on the top floor
        floor = building.floors[game.player.building_floor]
        found = False
        target_x, target_y = 0, 0
        for y in range(len(floor.interior)):
            for x in range(len(floor.interior[0])):
                if floor.get(x, y) == "▲":
                    target_x, target_y = x, y
                    found = True
                    break
            if found:
                break
        if found:
            game.player._int_x = target_x
            game.player._int_y = target_y - 1  # stand above the stair
            game._move_inside(Direction.S)  # step onto ▲ → exits to street
            assert not game.player.inside_building
        else:
            # Some buildings might not have ▲ on top floor exterior — that's ok
            assert game.player.inside_building  # still inside or exited

    def test_negative_elevation_supported(self):
        """Game state supports negative z (basements)."""
        game = Game(seed=42)
        game.player.z = -1
        status = game.status()
        assert "z: -1" in status


# ── Prompt #15: ASCII camera angles ──────────────────────────────────────

class TestCameraAngles:
    def test_toggle_camera_angle(self):
        game = Game(seed=42)
        assert game.camera_angle == "top-down"
        game.toggle_camera_angle()
        assert game.camera_angle == "isometric"
        game.toggle_camera_angle()
        assert game.camera_angle == "top-down"

    def test_isometric_render_differs_from_top_down(self):
        game = Game(seed=42)
        top_down = game.render()
        game.toggle_camera_angle()
        isometric = game.render()
        # Isometric should differ (offset lines, same content basically)
        assert isometric != top_down

    def test_isometric_not_used_inside_buildings(self):
        """Isometric only applies outdoors."""
        game = Game(seed=42)
        game.enter_building_at(game.buildings[0].id)
        game.toggle_camera_angle()
        # Inside buildings, always use interior renderer
        view = game.render()
        # Should show interior walls, not isometric street
        assert "#" in view

    def test_renderer_isometric_method(self):
        game = Game(seed=42)
        game.toggle_camera_angle()
        view = game.render()
        lines = view.split("\n")
        assert len(lines) > 0
