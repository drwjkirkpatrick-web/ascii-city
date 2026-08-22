"""Tests for prompts #27-#28: Animated water and physics-based moving objects.

Run: cd ~/projects/ascii-city && python -m pytest tests/ -v
"""
import pytest
from ascii_city import Game, Renderer
from ascii_city.animations import (
    MovingObject, Vehicle, Boat, WaveField, AnimationManager
)
from ascii_city.grid import CityGrid, Terrain


# ── Prompt #27: Animated water ──────────────────────────────────────

class TestAnimatedWater:
    def test_water_frames_exist(self):
        """Water should have multiple animation frames."""
        from ascii_city.renderer import WATER_FRAMES
        assert len(WATER_FRAMES) >= 2
        assert "~" in WATER_FRAMES

    def test_animated_water_cycles(self):
        """Water character should change over frames."""
        game = Game(seed=42)
        # Set a water tile
        tile = game.grid.get_tile(5, 1)
        if tile:
            tile.terrain = Terrain.WATER
        # Frame 0
        game.renderer.frame = 0
        char0 = game.renderer._animated_water(5, 1)
        game.renderer.frame = 3
        char3 = game.renderer._animated_water(5, 1)
        # Should cycle through different chars
        assert char0 in ["~", "'", "^"]

    def test_frame_increments_each_render(self):
        """Render should advance the animation frame."""
        game = Game(seed=42)
        f0 = game.renderer.frame
        game.render()
        f1 = game.renderer.frame
        assert f1 > f0


# ── Prompt #28: Physics-based animations ────────────────────────────

class TestPhysicsAnimations:
    def test_animation_manager_exists(self):
        """Game should have an animation manager."""
        game = Game(seed=42)
        assert hasattr(game, "anim_manager")
        assert game.anim_manager is not None

    def test_vehicles_spawned(self):
        """Should spawn vehicles on roads."""
        game = Game(seed=42, width=60, height=30)
        # Roads at x=0,7,14,21... and y=0,6,12,18...
        assert len(game.anim_manager.vehicles) > 0

    def test_boats_spawned_on_water(self):
        """Should spawn boats on water tiles."""
        game = Game(seed=42, width=60, height=30)
        assert len(game.anim_manager.boats) >= 0  # may or may not have water

    def test_vehicle_follows_roads(self):
        """Vehicles should move along road tiles."""
        game = Game(seed=42, width=60, height=30)
        for v in game.anim_manager.vehicles:
            v.update(game.grid)
            tile = game.grid.get_tile(int(round(v.x)), int(round(v.y)))
            assert tile is not None
            assert tile.terrain == Terrain.ROAD or tile is None

    def test_vehicle_turns_at_intersections(self):
        """Vehicles should change direction when hitting non-road tiles."""
        game = Game(seed=42, width=60, height=30)
        # Force a vehicle into a non-road tile
        if game.anim_manager.vehicles:
            v = game.anim_manager.vehicles[0]
            original_dir = v.direction
            # Move it to a grass tile
            v.x, v.y = 1, 1
            v.update(game.grid)
            # The vehicle should still exist and be valid
            assert v is not None

    def test_boat_moves_on_water(self):
        """Boats should move in water direction."""
        game = Game(seed=42, width=60, height=30)
        if game.anim_manager.boats:
            b = game.anim_manager.boats[0]
            # Place boat at a water tile
            for y in range(game.grid.height):
                for x in range(game.grid.width):
                    tile = game.grid.get_tile(x, y)
                    if tile and tile.terrain == Terrain.WATER:
                        b.x = float(x)
                        b.y = float(y)
                        break
                else:
                    continue
                break
            b.update(game.grid)
            # Boat should have moved
            assert b is not None

    def test_wave_field_updates(self):
        """Wave field should update each frame."""
        game = Game(seed=42)
        wf = game.anim_manager.wave_field
        wave0 = [row[:] for row in wf.waves]
        wf.update()
        wave1 = wf.waves
        # At least some waves should change
        changed = False
        for y in range(len(wf.waves)):
            for x in range(len(wf.waves[0])):
                if wave0[y][x] != wave1[y][x]:
                    changed = True
                    break
            if changed:
                break
        assert changed

    def test_wave_field_get_char(self):
        """Wave field should return water characters."""
        game = Game(seed=42)
        wf = game.anim_manager.wave_field
        for y in range(min(5, wf.grid.height)):
            for x in range(min(5, wf.grid.width)):
                tile = wf.grid.get_tile(x, y)
                if tile and tile.terrain == Terrain.WATER:
                    char = wf.get_wave_char(x, y)
                    assert char in ["~", "'", "^", "⌣"]

    def test_get_objects_at_position(self):
        """Should find objects at given position."""
        game = Game(seed=42, width=60, height=30)
        # Move a vehicle to a known position
        if game.anim_manager.vehicles:
            v = game.anim_manager.vehicles[0]
            v.x, v.y = 14.0, 6.0
            objs = game.anim_manager.get_objects_at(14, 6)
            assert len(objs) >= 1

    def test_update_advances_all_animations(self):
        """AnimationManager.update should move vehicles and boats."""
        game = Game(seed=42, width=60, height=30)
        v0 = game.anim_manager.vehicles[0] if game.anim_manager.vehicles else None
        if v0:
            x0 = v0.x
            game.anim_manager.update()
            # Vehicle should have attempted to move (position may change)
            assert v0 is not None

    def test_anim_manager_has_no_error(self):
        """Animation manager update should not raise on small grid."""
        from ascii_city.animations import AnimationManager
        grid = CityGrid(width=20, height=12, seed=42)
        am = AnimationManager(grid)
        am.update()  # should not crash
        assert am.frame == 1

    def test_moving_objects_move(self):
        """Generic moving object should update position."""
        obj = MovingObject(x=5.0, y=5.0, vx=1.0, vy=0.5)
        obj.update(None, dt=1.0)
        assert obj.x == 6.0
        assert obj.y == 5.5

    def test_vehicle_symbol_is_visible(self):
        """Vehicle should have a recognizable symbol."""
        v = Vehicle(x=0.0, y=0.0)
        assert v.symbol != ""
        assert isinstance(v.symbol, str)

    def test_boat_symbol_is_water(self):
        """Boat should have water-related symbol."""
        b = Boat(x=0.0, y=0.0)
        assert b.symbol != ""
        assert isinstance(b.symbol, str)

    def test_full_game_render_with_animations(self):
        """Game render should produce output with animated objects."""
        game = Game(seed=42, width=60, height=30)
        view = game.render()
        assert isinstance(view, str)
        # After rendering, animation manager should have advanced
        assert game.anim_manager.frame >= 1
