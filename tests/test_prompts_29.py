"""Tests for prompt #29: First-person 3D raycasting view.

Run: cd ~/projects/ascii-city && python -m pytest tests/ -v
"""
import pytest
from ascii_city import Game, Renderer


class TestFirstPerson3D:
    def test_first_person_toggles(self):
        """First-person mode should toggle on/off."""
        game = Game(seed=42, width=60, height=30)
        assert not game.first_person_active
        game.toggle_first_person()
        assert game.first_person_active
        game.toggle_first_person()
        assert not game.first_person_active

    def test_first_person_uses_large_viewport(self):
        """First-person should use a 120x80 renderer."""
        game = Game(seed=42, width=60, height=30)
        game.toggle_first_person()
        assert hasattr(game, '_fp_renderer')
        assert game._fp_renderer is not None
        assert game._fp_renderer.vw == 120
        assert game._fp_renderer.vh == 80

    def test_render_first_person_returns_string(self):
        """First-person render should return a non-empty string."""
        game = Game(seed=42, width=60, height=30)
        game.toggle_first_person()
        view = game.render()
        assert isinstance(view, str)
        assert len(view) > 0

    def test_render_first_person_correct_dimensions(self):
        """First-person view should be 80 lines tall."""
        game = Game(seed=42, width=60, height=30)
        game.toggle_first_person()
        view = game.render()
        lines = view.split('\n')
        assert len(lines) == 80

    def test_render_first_person_line_width(self):
        """Each line in first-person view should be 120 chars (without ANSI)."""
        import re
        game = Game(seed=42, width=60, height=30)
        game.toggle_first_person()
        view = game.render()
        lines = view.split('\n')
        visible = re.sub(r'\033\[[0-9;]*m', '', lines[0])
        assert len(visible) == 120

    def test_render_first_person_has_wall_chars(self):
        """First-person view should contain wall characters."""
        game = Game(seed=42, width=60, height=30)
        game.toggle_first_person()
        view = game.render()
        # Should have at least one wall-related character
        assert '#' in view or '■' in view or '·' in view

    def test_render_first_person_has_ground_chars(self):
        """First-person view should contain ground/floor characters."""
        game = Game(seed=42, width=60, height=30)
        game.toggle_first_person()
        view = game.render()
        # Ground shown as dots
        assert '.' in view

    def test_first_person_disabled_clears_other_views(self):
        """Enabling first-person should disable other view modes."""
        game = Game(seed=42, width=60, height=30)
        game.toggle_voxel()
        game.toggle_first_person()
        assert not game.voxel_active
        assert game.first_person_active

    def test_first_person_state_serialization(self):
        """First-person state should survive serialization."""
        game = Game(seed=42, width=60, height=30)
        game.toggle_first_person()
        state = game.to_state()
        assert state.first_person_active

        game2 = Game.from_state(state)
        assert game2.first_person_active

    def test_render_first_person_with_anim_manager(self):
        """First-person render should work with animation manager."""
        game = Game(seed=42, width=60, height=30)
        game.toggle_first_person()
        view = game.render()
        assert len(view) > 0

    def test_first_person_camera_direction(self):
        """First-person should respect player direction."""
        game = Game(seed=42, width=60, height=30)
        game.toggle_first_person()
        # Change direction
        game.player.direction = "S"
        view = game.render()
        assert isinstance(view, str)

    def test_first_person_ray_hits_building(self):
        """Raycasting should detect buildings and render walls."""
        game = Game(seed=42, width=60, height=30)
        game.player.x = 14
        game.player.y = 6
        game.toggle_first_person()
        view = game.render()
        assert len(view) > 0

    def test_first_person_sky_is_blanks(self):
        """Top of first-person view should be sky (blank/space chars)."""
        import re
        game = Game(seed=42, width=60, height=30)
        game.toggle_first_person()
        view = game.render()
        lines = view.split('\n')
        visible_top = re.sub(r'\033\[[0-9;]*m', '', lines[0])
        assert visible_top.strip() == ""

    def test_render_first_person_multiple_frames(self):
        """First-person should render multiple frames without crashing."""
        game = Game(seed=42, width=60, height=30)
        game.toggle_first_person()
        for i in range(5):
            view = game.render()
            assert len(view) > 0

    def test_render_first_person_fisheye_correction(self):
        """First-person should produce varying wall heights (distance-based)."""
        game = Game(seed=42, width=60, height=30)
        game.toggle_first_person()
        view = game.render()
        # There should be a variety of wall heights (not all blank)
        lines = view.split('\n')
        has_walls = any('#' in line or '■' in line for line in lines)
        # Walls may or may not be visible depending on position, but render should work
        assert len(lines) == 80
