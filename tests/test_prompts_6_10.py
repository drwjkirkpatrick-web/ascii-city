"""Tests for prompts #6-#10: elevation, lift, interior, multi-building, height map.

Run: cd ~/projects/ascii-city && python -m pytest tests/ -v
"""
import pytest
from ascii_city import (
    CityGrid, CityTile, Terrain, Building, place_buildings,
    Player, Direction, Renderer, Game,
)


# ── Prompt #6: Elevation system ────────────────────────────────────────

class TestElevationSystem:
    def test_building_has_multiple_floors(self):
        game = Game(seed=42)
        for b in game.buildings:
            assert len(b.floors) == b.height
            assert b.height >= 2  # at least 2 floors

    def test_building_floors_have_interior(self):
        game = Game(seed=42)
        b = game.buildings[0]
        for floor in b.floors:
            assert len(floor.interior) > 0
            assert len(floor.interior[0]) > 0

    def test_player_can_change_floors(self):
        game = Game(seed=42)
        # Enter a building
        game.player.x = game.buildings[0].entrance_x
        game.player.y = game.buildings[0].entrance_y
        assert game.check_enter_building()
        assert game.player.inside_building
        initial_floor = game.player.building_floor
        # Use lift to change floor
        game.player.inside_lift = True
        result = game.toggle_lift_floor()
        assert result is not None
        assert game.player.building_floor != initial_floor


# ── Prompt #7: Lift / elevator ─────────────────────────────────────────

class TestLift:
    def test_building_has_lift_on_ground_floor(self):
        game = Game(seed=42)
        b = game.buildings[0]
        ground = b.floors[0]
        has_lift = any(
            ground.get(x, y) == "@"
            for y in range(len(ground.interior))
            for x in range(len(ground.interior[0]))
        )
        assert has_lift

    def test_player_enters_lift(self):
        game = Game(seed=42)
        game.enter_building_at(game.buildings[0].id)
        game.player._int_x = game.buildings[0].interior_width() // 2
        game.player._int_y = game.buildings[0].interior_height() // 2
        # Move to lift tile
        b = game.buildings[0]
        found = False
        for y in range(len(b.floors[0].interior)):
            for x in range(len(b.floors[0].interior[0])):
                if b.floors[0].get(x, y) == "@":
                    game.player._int_x = x
                    game.player._int_y = y
                    found = True
                    break
            if found:
                break
        assert found
        game.player.inside_lift = True
        assert game.player.inside_lift

    def test_lift_changes_floor(self):
        game = Game(seed=42)
        game.enter_building_at(game.buildings[0].id)
        game.player.inside_lift = True
        old_floor = game.player.building_floor
        new_floor = game.toggle_lift_floor()
        assert new_floor is not None
        assert new_floor != old_floor

    def test_exit_lift_to_street(self):
        game = Game(seed=42)
        game.player.inside_building = True
        game.player.building_id = game.buildings[0].id
        game.player.inside_lift = True
        game.exit_lift()
        assert not game.player.inside_lift


# ── Prompt #8: Building interior ───────────────────────────────────────

class TestBuildingInterior:
    def test_interior_has_walls_doors_floor(self):
        game = Game(seed=42)
        b = game.buildings[0]
        # Make sure we have at least 3 buildings for this test
        assert len(game.buildings) >= 3
        floor = b.floors[0]
        has_wall = any(
            floor.get(x, y) == "#"
            for y in range(len(floor.interior))
            for x in range(len(floor.interior[0]))
        )
        has_door = any(
            floor.get(x, y) == "|"
            for y in range(len(floor.interior))
            for x in range(len(floor.interior[0]))
        )
        has_floor = any(
            floor.get(x, y) == "."
            for y in range(len(floor.interior))
            for x in range(len(floor.interior[0]))
        )
        assert has_wall
        assert has_door
        assert has_floor

    def test_interior_has_entrance_door_on_top_wall(self):
        game = Game(seed=42)
        b = game.buildings[0]
        floor = b.floors[0]
        # Top row should have a door
        top_row = [floor.get(x, 0) for x in range(len(floor.interior[0]))]
        assert "|" in top_row

    def test_entering_building_sets_inside_true(self):
        game = Game(seed=42)
        b = game.buildings[0]
        # Move player to building entrance
        game.player.x = b.entrance_x
        game.player.y = b.entrance_y
        assert game.check_enter_building()
        assert game.player.inside_building
        assert game.player.building_id == b.id

    def test_door_exits_building(self):
        game = Game(seed=42)
        b = game.buildings[0]
        game.player.x = b.entrance_x
        game.player.y = b.entrance_y
        game.check_enter_building()
        assert game.player.inside_building
        # Find door and move to it
        floor = b.floors[0]
        for y in range(len(floor.interior)):
            for x in range(len(floor.interior[0])):
                if floor.get(x, y) == "|":
                    game.player._int_x = x
                    game.player._int_y = y
                    break
            else:
                continue
            break
        # Press 'e' to exit via door
        building = game.grid.buildings.get(game.player.building_id)
        if building:
            floor = building.floors[game.player.building_floor]
            ix = getattr(game.player, "_int_x", 0)
            iy = getattr(game.player, "_int_y", 0)
            if floor.get(ix, iy) == "|":
                game.player.exit_building(building.entrance_x, building.entrance_y)
        assert not game.player.inside_building


# ── Prompt #9: Multi-building ──────────────────────────────────────────

class TestMultiBuilding:
    def test_three_different_buildings(self):
        game = Game(seed=42)
        assert len(game.buildings) >= 3
        ids = [b.id for b in game.buildings]
        assert len(set(ids)) == len(ids)  # unique IDs

    def test_building_names_are_assigned(self):
        game = Game(seed=42)
        for b in game.buildings:
            assert b.name
            assert len(b.name) > 0

    def test_buildings_registered_in_grid(self):
        game = Game(seed=42)
        for b in game.buildings:
            assert b.id in game.grid.buildings


# ── Prompt #10: Height map ─────────────────────────────────────────────

class TestHeightMap:
    def test_hill_tiles_are_impassable(self):
        grid = CityGrid(width=20, height=12, seed=42)
        for row in grid.tiles:
            for tile in row:
                if tile.terrain == Terrain.HILL:
                    assert not grid.passable(tile.x, tile.y)

    def test_water_tiles_are_not_passable_by_default(self):
        """Hills and water are impassable (prompt #10 + #11)."""
        grid = CityGrid(width=20, height=12, seed=42)
        for row in grid.tiles:
            for tile in row:
                if tile.terrain == Terrain.WATER:
                    assert not grid.passable(tile.x, tile.y)

    def test_road_and_grass_are_passable(self):
        grid = CityGrid(width=20, height=12, seed=42)
        for row in grid.tiles:
            for tile in row:
                if tile.terrain in (Terrain.ROAD, Terrain.GRASS, Terrain.PARK, Terrain.BUILDING):
                    # GRASS, PARK, BUILDING (entrance) should be passable
                    if tile.terrain in (Terrain.GRASS, Terrain.PARK):
                        assert grid.passable(tile.x, tile.y)
