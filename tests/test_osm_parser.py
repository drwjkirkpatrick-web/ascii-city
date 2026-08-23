"""
Tests for the OSM parser — verifies Nairobi map data quality.
"""

import json
import os
import pytest
from ascii_city.osm_parser import (
    parse_osm_file, OSMParser,
    T_ROAD, T_BUILDING, T_WATER, T_PARK, T_FOOTWAY, T_PARKING, T_PLAZA, T_EMPTY,
    _parse_height, _building_texture, _is_landmark,
)

DATA_DIR = os.path.join(os.path.dirname(__file__), '..', 'ascii_city', 'data')
OSM_PATH = os.path.join(DATA_DIR, 'nairobi_osm.json')

# Cache world across tests
_world_cache = None


def _get_world():
    global _world_cache
    if _world_cache is None:
        _world_cache = parse_osm_file(OSM_PATH, grid_w=120, grid_h=120)
    return _world_cache


# --- Height parsing ---

class TestHeightParsing:
    def test_building_levels_tag(self):
        assert _parse_height({"building:levels": "10"}) == 10

    def test_height_meters(self):
        assert _parse_height({"height": "35"}) == 10  # 35m / 3.5 = 10 floors

    def test_default_height(self):
        assert _parse_height({}) == 3

    def test_height_clamped(self):
        assert _parse_height({"building:levels": "100"}) == 40

    def test_height_minimum(self):
        assert _parse_height({"building:levels": "0"}) == 1


# --- Texture assignment ---

class TestTextureAssignment:
    def test_serena_is_glass(self):
        assert _building_texture({"building:levels": "10"}, "Nairobi Serena Hotel") == "glass"

    def test_hotel_is_glass(self):
        assert _building_texture({"building:levels": "8"}, "Some Hotel") == "glass"

    def test_parliament_is_stone(self):
        assert _building_texture({}, "Parliament Building") == "stone"

    def test_tall_building_is_glass(self):
        assert _building_texture({"building:levels": "15"}, "") == "glass"

    def test_mid_building_is_concrete(self):
        assert _building_texture({"building:levels": "6"}, "") == "concrete"

    def test_small_building_is_brick(self):
        assert _building_texture({"building:levels": "3"}, "") == "brick"

    def test_material_tag_overrides(self):
        assert _building_texture({"building:material": "brick", "building:levels": "15"}, "") == "brick"


# --- Landmark detection ---

class TestLandmarkDetection:
    def test_hotel_is_landmark(self):
        assert _is_landmark({}, "Grand Hotel") == True

    def test_unnamed_not_landmark(self):
        assert _is_landmark({}, "") == False

    def test_random_building_not_landmark(self):
        assert _is_landmark({}, "Some Building") == False

    def test_bank_is_landmark(self):
        assert _is_landmark({}, "ABC Bank") == True


# --- World generation from real OSM data ---

class TestWorldGeneration:
    @pytest.fixture(scope="class")
    def world(self):
        return _get_world()

    def test_grid_dimensions(self, world):
        assert world['metadata']['grid_w'] == 120
        assert world['metadata']['grid_h'] == 120
        assert len(world['grid']) == 120
        assert all(len(row) == 120 for row in world['grid'])

    def test_has_buildings(self, world):
        assert len(world['buildings']) > 100, "Should have many buildings"

    def test_has_named_buildings(self, world):
        named = [b for b in world['buildings'] if b['name']]
        assert len(named) > 10, "Should have named buildings"

    def test_has_named_roads(self, world):
        named = [r for r in world['roads'] if r['name']]
        assert len(named) > 5, "Should have named roads"

    def test_has_landmarks(self, world):
        assert len(world['landmarks']) > 5

    def test_player_start_in_bounds(self, world):
        ps = world['player_start']
        assert 0 <= ps['x'] <= 120
        assert 0 <= ps['y'] <= 120

    def test_player_start_on_walkable(self, world):
        ps = world['player_start']
        gx, gy = int(ps['x']), int(ps['y'])
        tile = world['grid'][gy][gx]
        assert tile in (T_ROAD, T_FOOTWAY, T_PLAZA, T_PARK, T_EMPTY), \
            f"Player start should be walkable, got tile {tile}"

    def test_grid_has_roads(self, world):
        flat = [c for row in world['grid'] for c in row]
        assert flat.count(T_ROAD) > 100, "Should have road tiles"

    def test_grid_has_buildings(self, world):
        flat = [c for row in world['grid'] for c in row]
        assert flat.count(T_BUILDING) > 100, "Should have building tiles"

    def test_grid_has_water(self, world):
        flat = [c for row in world['grid'] for c in row]
        assert flat.count(T_WATER) > 0, "Should have water tiles"

    def test_grid_has_parks(self, world):
        flat = [c for row in world['grid'] for c in row]
        assert flat.count(T_PARK) > 0, "Should have park tiles"


class TestNairobiSpecifics:
    """Verify real Nairobi landmarks are present in the world."""

    @pytest.fixture(scope="class")
    def world(self):
        return _get_world()

    def test_kenyatta_avenue_exists(self, world):
        names = [r['name'] for r in world['roads']]
        assert any("Kenyatta" in n for n in names), "Kenyatta Avenue should be in the map"

    def test_uhuru_highway_exists(self, world):
        names = [r['name'] for r in world['roads']]
        assert any("Uhuru" in n for n in names), "Uhuru Highway should be in the map"

    def test_serena_hotel_exists(self, world):
        names = [b['name'] for b in world['buildings'] if b['name']]
        assert any("Serena" in n for n in names), "Nairobi Serena Hotel should be in the map"

    def test_intercontinental_exists(self, world):
        names = [b['name'] for b in world['buildings'] if b['name']]
        assert any("InterContinental" in n or "Intercontinental" in n for n in names), \
            "InterContinental Hotel should be in the map"


class TestBuildingData:
    @pytest.fixture(scope="class")
    def world(self):
        return _get_world()

    def test_buildings_have_texture(self, world):
        for b in world['buildings']:
            assert b['texture'] in ('concrete', 'glass', 'brick', 'stone', 'wood', 'hedge'), \
                f"Building {b.get('name', 'unnamed')} has invalid texture: {b['texture']}"

    def test_buildings_have_floors(self, world):
        for b in world['buildings'][:50]:  # check first 50
            assert isinstance(b['floors'], int)
            assert 1 <= b['floors'] <= 40

    def test_buildings_have_dimensions(self, world):
        for b in world['buildings']:
            assert b['w'] >= 1
            assert b['h'] >= 1

    def test_buildings_in_bounds(self, world):
        gw = world['metadata']['grid_w']
        gh = world['metadata']['grid_h']
        for b in world['buildings']:
            assert 0 <= b['x'] < gw
            assert 0 <= b['y'] < gh
            assert b['x'] + b['w'] <= gw
            assert b['y'] + b['h'] <= gh

    def test_landmark_buildings_flagged(self, world):
        landmarks = [b for b in world['buildings'] if b['landmark']]
        assert len(landmarks) > 0, "Should have landmark-flagged buildings"
        for b in landmarks:
            assert b['name'], "Landmark buildings must have names"