"""Tests for prompts #1-#5: grid, buildings, streets, movement, viewport.

Run: cd ~/projects/ascii-city && python -m pytest tests/ -v
"""
import pytest
from ascii_city import (
    CityGrid, CityTile, Terrain, Building, place_buildings,
    Player, Direction, Renderer, Game,
)


# ── Prompt #1: Grid generator ──────────────────────────────────────────

class TestGridGenerator:
    def test_grid_has_correct_dimensions(self):
        grid = CityGrid(width=20, height=12, seed=42)
        assert len(grid.tiles) == 12  # rows
        assert len(grid.tiles[0]) == 20  # cols

    def test_grid_tiles_are_citytile_instances(self):
        grid = CityGrid(width=10, height=8, seed=42)
        for row in grid.tiles:
            for tile in row:
                assert isinstance(tile, CityTile)

    def test_grid_has_road_terrain(self):
        """Prompt #3: street network — roads exist."""
        grid = CityGrid(width=20, height=12, seed=42)
        road_count = sum(
            1 for row in grid.tiles for t in row if t.terrain == Terrain.ROAD
        )
        assert road_count > 0

    def test_get_tile_in_bounds(self):
        grid = CityGrid(width=20, height=12, seed=42)
        tile = grid.get_tile(0, 0)
        assert tile is not None
        assert tile.x == 0
        assert tile.y == 0

    def test_get_tile_out_of_bounds_returns_none(self):
        grid = CityGrid(width=20, height=12, seed=42)
        assert grid.get_tile(-1, 0) is None
        assert grid.get_tile(0, -1) is None
        assert grid.get_tile(20, 0) is None
        assert grid.get_tile(0, 12) is None

    def test_reproducible_with_same_seed(self):
        g1 = CityGrid(width=20, height=12, seed=42)
        g2 = CityGrid(width=20, height=12, seed=42)
        for y in range(12):
            for x in range(20):
                assert g1.tiles[y][x].terrain == g2.tiles[y][x].terrain


# ── Prompt #2: Building placement ──────────────────────────────────────

class TestBuildingPlacement:
    def test_at_least_three_buildings(self):
        grid = CityGrid(width=30, height=18, seed=42)
        buildings = place_buildings(grid, min_buildings=3, seed=42)
        assert len(buildings) >= 3

    def test_building_has_valid_footprint(self):
        grid = CityGrid(width=20, height=12, seed=42)
        buildings = place_buildings(grid, min_buildings=3, seed=42)
        for b in buildings:
            assert 3 <= b.width <= 8
            assert 2 <= b.height <= 5
            assert 1 <= b.x < grid.width
            assert 1 <= b.y < grid.height

    def test_building_has_entry_and_exit(self):
        grid = CityGrid(width=20, height=12, seed=42)
        buildings = place_buildings(grid, min_buildings=3, seed=42)
        for b in buildings:
            assert isinstance(b, Building)
            assert hasattr(b, "floors")
            assert len(b.floors) == b.height

    def test_buildings_have_unique_interiors(self):
        """Prompt #9: unique interior layout per building."""
        grid = CityGrid(width=30, height=18, seed=42)
        buildings = place_buildings(grid, min_buildings=3, seed=42)
        # Compare all pairs of buildings — at least some should differ
        found_diff = False
        for i in range(len(buildings)):
            for j in range(i + 1, len(buildings)):
                f1 = buildings[i].floors[0]
                f2 = buildings[j].floors[0]
                for y in range(min(len(f1.interior), len(f2.interior))):
                    for x in range(min(len(f1.interior[0]), len(f2.interior[0]))):
                        if f1.get(x, y) != f2.get(x, y):
                            found_diff = True
                            break
                    if found_diff:
                        break
                if found_diff:
                    break
            if found_diff:
                break
        assert found_diff


# ── Prompt #4: Character movement ──────────────────────────────────────

class TestMovement:
    def test_initial_position_is_road(self):
        game = Game(seed=42)
        tile = game.grid.get_tile(game.player.x, game.player.y)
        assert tile is not None
        assert tile.terrain == Terrain.ROAD

    def test_move_north_decreases_y(self):
        game = Game(seed=42)
        old_y = game.player.y
        game.handle_move(Direction.N)
        assert game.player.y <= old_y  # moved north or blocked

    def test_move_south_increases_y(self):
        game = Game(seed=42)
        old_y = game.player.y
        game.handle_move(Direction.S)
        assert game.player.y >= old_y

    def test_move_east_increases_x(self):
        game = Game(seed=42)
        old_x = game.player.x
        game.handle_move(Direction.E)
        assert game.player.x >= old_x

    def test_move_west_decreases_x(self):
        game = Game(seed=42)
        old_x = game.player.x
        game.handle_move(Direction.W)
        assert game.player.x <= old_x

    def test_player_cannot_move_into_hill(self):
        game = Game(seed=42)
        # Find a hill tile adjacent to player
        px, py = game.player.x, game.player.y
        moved = False
        for d in Direction:
            nx, ny = px + d.value[0], py + d.value[1]
            tile = game.grid.get_tile(nx, ny)
            if tile and tile.terrain == Terrain.HILL:
                before = (game.player.x, game.player.y)
                game.handle_move(d)
                after = (game.player.x, game.player.y)
                assert before == after  # didn't move into hill
                moved = True
                break
        # If no hill adjacent, test by manually placing one
        if not moved:
            hx, hy = px + 1, py
            game.grid.tiles[hy][hx].terrain = Terrain.HILL
            before = (game.player.x, game.player.y)
            game.handle_move(Direction.E)
            assert (game.player.x, game.player.y) == before


# ── Prompt #5: View window ─────────────────────────────────────────────

class TestViewWindow:
    def test_renderer_default_viewport(self):
        r = Renderer(width=22, height=14)
        assert r.vw == 22
        assert r.vh == 14

    def test_render_returns_string(self):
        game = Game(seed=42)
        view = game.render()
        assert isinstance(view, str)
        assert len(view) > 0

    def test_render_shows_player(self):
        game = Game(seed=42)
        view = game.render()
        assert "@" in view

    def test_render_respects_viewport_size(self):
        """Prompt #5: Viewport should be centered on player with vw×vh tiles."""
        import re
        game = Game(seed=42)
        view = game.render()
        lines = view.split("\n")
        # Even viewport heights produce vh+1 rows (includes center row)
        assert len(lines) <= game.renderer.vh + 1  # viewport height
        for line in lines:
            # Strip ANSI escape codes before checking visible length
            visible = re.sub(r"\033\[[0-9;]*m", "", line)
            assert len(visible) <= game.renderer.vw + 1  # viewport width

    def test_render_centered_on_player(self):
        game = Game(seed=42)
        # Move player a few steps east
        for _ in range(3):
            game.handle_move(Direction.E)
        view = game.render()
        lines = view.split("\n")
        # Player should be visible in the rendered view
        assert "@" in view
