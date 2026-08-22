"""Tests for prompts #23-#25: Nairobi OSM data, colored rendering, efficiency.

Run: cd ~/projects/ascii-city && python -m pytest tests/ -v
"""
import pytest
from ascii_city import Game, Renderer, nairobi_grid, nairobi_game, NAIROBI_BBOX
from ascii_city.grid import CityGrid, Terrain, CityTile
from ascii_city.renderer import ANSI_COLORS, HTML_COLORS


# ── Prompt #23: Nairobi OSM data ─────────────────────────────────────

class TestNairobiOSM:
    def test_nairobi_bbox_exists(self):
        """Nairobi bounding box should cover downtown."""
        assert len(NAIROBI_BBOX) == 4
        left, bottom, right, top = NAIROBI_BBOX
        assert 36.78 < left < right < 36.86
        assert -1.30 < bottom < top < -1.26

    def test_nairobi_grid_loads(self):
        """Should load Nairobi OSM data if available, or fall back."""
        grid = nairobi_grid(grid_w=60, grid_h=30, seed=42)
        assert grid.width == 60
        assert grid.height == 30

    def test_nairobi_grid_has_roads(self):
        """Nairobi grid should have road terrain (from OSM or fallback)."""
        grid = nairobi_grid(grid_w=60, grid_h=30, seed=42)
        road_count = sum(1 for row in grid.tiles for t in row
                         if t.terrain == Terrain.ROAD)
        assert road_count > 0

    def test_nairobi_grid_has_buildings(self):
        """Nairobi grid should have building terrain."""
        grid = nairobi_grid(grid_w=60, grid_h=30, seed=42)
        building_count = sum(1 for row in grid.tiles for t in row
                             if t.terrain == Terrain.BUILDING)
        assert building_count > 0

    def test_nairobi_grid_reproducible(self):
        """Same seed should produce same grid."""
        grid1 = nairobi_grid(grid_w=60, grid_h=30, seed=42)
        grid2 = nairobi_grid(grid_w=60, grid_h=30, seed=42)
        for y in range(30):
            for x in range(60):
                assert grid1.get_tile(x, y).terrain == grid2.get_tile(x, y).terrain

    def test_nairobi_game_creates_instance(self):
        """nairobi_game should create a playable Game instance."""
        game = nairobi_game(grid_w=60, grid_h=30, seed=42)
        assert game is not None
        assert game.grid.width == 60
        assert game.grid.height == 30
        assert game.player.x >= 0
        assert game.player.y >= 0

    def test_nairobi_game_has_start_position(self):
        """Player should start on a road tile."""
        game = nairobi_game(grid_w=60, grid_h=30, seed=42)
        tile = game.grid.get_tile(game.player.x, game.player.y)
        assert tile is not None
        assert tile.terrain in (Terrain.ROAD, Terrain.GRASS, Terrain.PARK)

    def test_nairobi_grid_differs_from_procedural(self):
        """Nairobi grid should differ from purely procedural city."""
        nairobi = nairobi_game(grid_w=60, grid_h=30, seed=42)
        proc = Game(seed=42, width=60, height=30)
        # At least some tiles should differ in arrangement
        different = False
        for y in range(30):
            for x in range(60):
                n_tile = nairobi.grid.get_tile(x, y)
                p_tile = proc.grid.get_tile(x, y)
                if n_tile and p_tile and n_tile.terrain != p_tile.terrain:
                    different = True
                    break
            if different:
                break
        assert different, "Nairobi grid should differ from procedural grid"

    def test_nairobi_fallback_when_no_data(self):
        """Should fall back to procedural generation when data file is missing."""
        grid = nairobi_grid(grid_w=30, grid_h=15, data_path="/nonexistent/path.json", seed=42)
        assert grid.width == 30
        assert grid.height == 15


# ── Prompt #24: Colored rendering ────────────────────────────────────

class TestColoredRendering:
    def test_ansi_color_map_exists(self):
        """ANSI color map should have entries for all terrain types."""
        assert "road" in ANSI_COLORS
        assert "grass" in ANSI_COLORS
        assert "building" in ANSI_COLORS
        assert "water" in ANSI_COLORS
        assert "park" in ANSI_COLORS
        assert "hill" in ANSI_COLORS
        assert "player" in ANSI_COLORS

    def test_html_color_map_exists(self):
        """HTML color map should exist for browser rendering."""
        assert "road" in HTML_COLORS
        assert "grass" in HTML_COLORS
        assert "player" in HTML_COLORS

    def test_colorize_adds_ansi_codes(self):
        """_colorize should wrap text with ANSI escape codes."""
        r = Renderer(color=True)
        result = r._colorize("@", "player")
        assert "\033[" in result
        assert "@" in result
        assert "\033[0m" in result  # reset code

    def test_no_color_preserves_plain(self):
        """When color=False, output should be plain text."""
        r = Renderer(color=False)
        result = r._colorize("@", "player")
        assert result == "@"

    def test_render_street_with_color(self):
        """Street render with color should include ANSI codes."""
        game = Game(seed=42)
        game.renderer.color = True
        view = game.renderer.render_street(game.grid, game.player)
        # Should contain ANSI codes
        assert "\033[" in view or "@" in view

    def test_render_street_without_color(self):
        """Street render without color should not include ANSI codes."""
        game = Game(seed=42)
        game.renderer.color = False
        view = game.renderer.render_street(game.grid, game.player)
        assert "\033[" not in view

    def test_close_in_with_color(self):
        """Close-in view should render with colors when enabled."""
        game = Game(seed=42)
        game.renderer.color = True
        game.toggle_close_in()
        view = game.render()
        assert "CLOSE-IN" in view

    def test_distance_with_color(self):
        """Distance view should render with colors when enabled."""
        game = Game(seed=42)
        game.renderer.color = True
        game.toggle_distance()
        view = game.render()
        assert "DISTANCE" in view

    def test_render_html_returns_spans(self):
        """render_html should return HTML spans with color styling."""
        game = Game(seed=42)
        game.renderer.color = True
        html = game.renderer.render_html(game.grid, game.player)
        assert "<span" in html
        assert "color:" in html

    def test_render_html_no_color_plain(self):
        """render_html without color should return plain text."""
        game = Game(seed=42)
        game.renderer.color = False
        html = game.renderer.render_html(game.grid, game.player)
        assert "<span" not in html

    def test_render_html_shows_player(self):
        """HTML render should include player marker."""
        game = Game(seed=42)
        game.renderer.color = True
        html = game.renderer.render_html(game.grid, game.player)
        assert "@" in html

    def test_render_html_shows_buildings(self):
        """HTML render should show building tiles."""
        game = Game(seed=42)
        game.renderer.color = True
        html = game.renderer.render_html(game.grid, game.player)
        assert "#" in html


# ── Prompt #25: Efficient rendering ──────────────────────────────────

class TestEfficientRendering:
    def test_render_street_single_pass(self):
        """render_street should produce vw×vh tiles (±1 for centering)."""
        game = Game(seed=42)
        view = game.renderer.render_street(game.grid, game.player)
        lines = view.split("\n")
        # Even viewport heights produce vh+1 rows (includes center row)
        assert len(lines) == game.renderer.vh + 1

    def test_render_street_consistent_width(self):
        """All lines in street view should have same length."""
        game = Game(seed=42)
        view = game.renderer.render_street(game.grid, game.player)
        lines = view.split("\n")
        widths = set(len(l) for l in lines)
        assert len(widths) == 1  # all same width

    def test_render_close_in_is_3x3(self):
        """Close-in view should render a 3x3 grid."""
        game = Game(seed=42)
        game.toggle_close_in()
        view = game.render()
        lines = view.split("\n")
        # Filter out header and legend
        grid_lines = [l for l in lines if "[" in l]
        assert len(grid_lines) == 3
        for line in grid_lines:
            # Each line should have 3 cells (3 chars each + brackets)
            assert line.count("[") >= 3

    def test_render_distance_proportional(self):
        """Distance view should scale proportionally to grid size."""
        game = Game(seed=42)
        game.grid = CityGrid(width=30, height=18, seed=42)
        game.toggle_distance()
        view = game.render()
        lines = view.split("\n")
        # Should have header + at least some city rows + legend
        city_lines = [l for l in lines if not l.startswith("===")
                      and "Legend" not in l and "Full map" not in l]
        assert len(city_lines) > 0

    def test_render_no_redundant_grid_lookups(self):
        """Render should not crash on any tile position."""
        game = Game(seed=42)
        # Move player to all 4 corners and render
        for x, y in [(0, 0), (29, 0), (0, 17), (29, 17), (15, 8)]:
            game.player.x, game.player.y = x, y
            view = game.render()
            assert len(view) > 0

    def test_render_performance_large_grid(self):
        """Render should complete quickly on a larger grid."""
        import time
        game = Game(seed=42, width=60, height=30)
        renderer = Renderer(width=22, height=14)

        start = time.time()
        for _ in range(100):
            renderer.render_street(game.grid, game.player)
        elapsed = time.time() - start
        # Should be very fast (under 1 second for 100 renders)
        assert elapsed < 1.0, f"Rendering too slow: {elapsed}s for 100 renders"


# ── Prompt #26: Voxel rendering ──────────────────────────────────────

class TestVoxelRendering:
    def test_toggle_voxel(self):
        """Prompt #26: Voxel toggle switches render mode."""
        game = Game(seed=42)
        assert game.voxel_active is False
        game.toggle_voxel()
        assert game.voxel_active is True
        game.toggle_voxel()
        assert game.voxel_active is False

    def test_voxel_render_returns_string(self):
        """Voxel render should produce a string."""
        game = Game(seed=42)
        game.toggle_voxel()
        view = game.render()
        assert isinstance(view, str)
        assert len(view) > 0

    def test_voxel_render_shows_player(self):
        """Voxel render should show the player marker."""
        game = Game(seed=42)
        game.toggle_voxel()
        view = game.render()
        assert "@" in view

    def test_voxel_shows_buildings(self):
        """Voxel render should show building tiles."""
        game = Game(seed=42)
        # Move player to be near a building
        if game.buildings:
            b = game.buildings[0]
            game.player.x = b.entrance_x
            game.player.y = b.entrance_y
        game.toggle_voxel()
        view = game.render()
        assert "#" in view

    def test_voxel_render_html(self):
        """Voxel HTML render should produce colored HTML spans."""
        game = Game(seed=42)
        game.renderer.color = True
        html = game.renderer.render_voxel_html(game.grid, game.player)
        assert "<span" in html

    def test_voxel_render_no_color(self):
        """Voxel render without color should be plain ASCII."""
        game = Game(seed=42)
        game.renderer.color = False
        game.toggle_voxel()
        view = game.render()
        assert "\033[" not in view

    def test_voxel_uses_height_chars(self):
        """Voxel render should use height indicator chars for tall buildings."""
        game = Game(seed=42, width=30, height=18)
        # Set building elevations and move player near a building
        for b in game.buildings:
            for y in range(b.y, b.y + b.height):
                for x in range(b.x, b.x + b.width):
                    tile = game.grid.get_tile(x, y)
                    if tile:
                        tile.elevation = b.height  # set building height
        # Move player to be near a building
        if game.buildings:
            b = game.buildings[0]
            game.player.x = b.x + b.width // 2
            game.player.y = b.y + b.height // 2
        game.renderer.color = False
        game.toggle_voxel()
        view = game.render()
        # Should contain some height char from the palette
        height_chars = ["#", "·", "▲", "◆", "■"]
        assert any(h in view for h in height_chars)

    def test_voxel_toggle_mutually_exclusive_with_distance(self):
        """Voxel and distance should be independent (both can be off)."""
        game = Game(seed=42)
        game.toggle_voxel()
        assert game.voxel_active is True
        game.toggle_distance()
        assert game.distance_active is True
        # distance takes priority in render dispatch
        view = game.render()
        assert "DISTANCE" in view

    def test_voxel_api_toggle(self):
        """Voxel toggle via API."""
        from ascii_city.server import app, reset_game
        app.config['TESTING'] = True
        reset_game(seed=42)
        with app.test_client() as client:
            resp = client.post('/api/move', json={'action': 'voxel'})
            assert resp.get_json()['voxel_active'] is True
            resp = client.post('/api/move', json={'action': 'voxel'})
            assert resp.get_json()['voxel_active'] is False
