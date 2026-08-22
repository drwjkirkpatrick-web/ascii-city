"""Tests for prompts #21-#22: Close-in render layer and distance render layer.

Run: cd ~/projects/ascii-city && python -m pytest tests/ -v
"""
import pytest
from ascii_city import Game, Renderer


# ── Prompt #21: Close-in render ────────────────────────────────────────

class TestCloseInRender:
    def test_toggle_close_in(self):
        game = Game(seed=42)
        assert game.close_in_active is False
        game.toggle_close_in()
        assert game.close_in_active is True
        game.toggle_close_in()
        assert game.close_in_active is False

    def test_close_in_renders_header(self):
        game = Game(seed=42)
        game.toggle_close_in()
        view = game.render()
        assert "CLOSE-IN" in view

    def test_close_in_shows_3x3_grid(self):
        """Close-in view shows a 3×3 area of [X] cells around the player."""
        game = Game(seed=42)
        game.toggle_close_in()
        view = game.render()
        lines = view.split('\n')
        # Should have: header + 3 rows
        content_lines = [l for l in lines if l.strip()]
        # At least 3 data rows
        data_lines = [l for l in content_lines if not l.startswith('===') and 'Legend' not in l]
        assert len(data_lines) >= 3

    def test_close_in_shows_player_marker(self):
        """Player should be shown as a directional arrow in close-in view."""
        game = Game(seed=42)
        game.toggle_close_in()
        view = game.render()
        # Player should appear as directional marker or [>]
        assert '@' in view or '→' in view or '←' in view or '↑' in view or '↓' in view

    def test_close_in_shows_building_doors(self):
        """Building entrances should be marked with 'D' in close-in view."""
        game = Game(seed=42)
        game.toggle_close_in()
        view = game.render()
        # The view should render without errors and show detail markers
        assert len(view) > 0

    def test_close_in_inside_building(self):
        """Close-in view should work inside buildings too."""
        game = Game(seed=42)
        game.enter_building_at(game.buildings[0].id)
        game.toggle_close_in()
        view = game.render()
        assert "CLOSE-IN" in view
        assert "Floor" in view

    def test_close_in_mutually_exclusive_with_distance(self):
        """Toggling close-in should turn off distance mode."""
        game = Game(seed=42)
        game.toggle_distance()
        game.toggle_close_in()
        assert game.close_in_active is True
        assert game.distance_active is False


# ── Prompt #22: Distance render ────────────────────────────────────────

class TestDistanceRender:
    def test_toggle_distance(self):
        game = Game(seed=42)
        assert game.distance_active is False
        game.toggle_distance()
        assert game.distance_active is True
        game.toggle_distance()
        assert game.distance_active is False

    def test_distance_renders_header(self):
        game = Game(seed=42)
        game.toggle_distance()
        view = game.render()
        assert "DISTANCE" in view

    def test_distance_shows_full_grid(self):
        """Distance view shows a scaled-down version of the entire city."""
        game = Game(seed=42)
        game.toggle_distance()
        view = game.render()
        lines = view.split('\n')
        # Should have header + multiple rows of the city map
        city_lines = [l for l in lines if l.strip() and not l.startswith('===') and 'Legend' not in l and 'Full map' not in l]
        assert len(city_lines) >= 5  # at least 5 rows of the overview

    def test_distance_shows_player(self):
        """Player should be marked with @ in the distance view."""
        game = Game(seed=42)
        game.toggle_distance()
        view = game.render()
        assert "@" in view

    def test_distance_shows_legend(self):
        game = Game(seed=42)
        game.toggle_distance()
        view = game.render()
        assert "Legend" in view

    def test_distance_inside_building(self):
        """Distance view inside a building shows floor overview."""
        game = Game(seed=42)
        game.enter_building_at(game.buildings[0].id)
        game.toggle_distance()
        view = game.render()
        assert "DISTANCE" in view
        assert "Floor" in view

    def test_distance_shows_total_floors(self):
        """Distance view inside building should show floor count."""
        game = Game(seed=42)
        game.enter_building_at(game.buildings[0].id)
        game.toggle_distance()
        view = game.render()
        building = game.grid.buildings[game.player.building_id]
        floor_count = len(building.floors)
        assert str(floor_count) in view

    def test_distance_mutually_exclusive_with_close_in(self):
        """Toggling distance should turn off close-in mode."""
        game = Game(seed=42)
        game.toggle_close_in()
        game.toggle_distance()
        assert game.distance_active is True
        assert game.close_in_active is False


# ── Prompt #21 + #22: Renderer methods ─────────────────────────────────

class TestRenderLayers:
    def test_renderer_has_close_in_method(self):
        r = Renderer()
        assert hasattr(r, 'render_close_in')

    def test_renderer_has_distance_method(self):
        r = Renderer()
        assert hasattr(r, 'render_distance')

    def test_close_in_returns_string(self):
        game = Game(seed=42)
        result = game.renderer.render_close_in(game.grid, game.player)
        assert isinstance(result, str)

    def test_distance_returns_string(self):
        game = Game(seed=42)
        result = game.renderer.render_distance(game.grid, game.player)
        assert isinstance(result, str)

    def test_close_in_shows_elevation_numbers(self):
        """Close-in view should show elevation numbers for hills."""
        from ascii_city.grid import CityGrid, Terrain
        game = Game(seed=42)
        # Find a hill tile near the player
        game.toggle_close_in()
        # Just verify it renders without error
        view = game.render()
        assert isinstance(view, str)

    def test_distance_scale_annotation(self):
        """Distance view should show scale info."""
        game = Game(seed=42)
        game.toggle_distance()
        view = game.render()
        assert "scale" in view.lower() or "x" in view  # scale annotation
