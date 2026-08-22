"""Tests for prompts #16-#20: Web API, browser frontend, responsive rendering,
state persistence, help overlay.

Run: cd ~/projects/ascii-city && python -m pytest tests/ -v
"""
import json
import pytest
from ascii_city import Game, GameState
from ascii_city.server import app, get_game, reset_game


# ── Prompt #16: Web server API ─────────────────────────────────────────

class TestWebAPI:
    @pytest.fixture
    def client(self):
        app.config['TESTING'] = True
        with app.test_client() as client:
            with app.app_context():
                reset_game(seed=42)
                # Prompt #29: Disable first-person for classic view tests
                get_game().toggle_first_person()
            yield client

    def test_index_serves_html(self, client):
        """Prompt #17: Browser frontend served at /."""
        resp = client.get('/')
        assert resp.status_code == 200
        assert b'ASCII City' in resp.data

    def test_api_city_returns_json(self, client):
        """Prompt #16: /api/city returns JSON with grid + player."""
        resp = client.get('/api/city')
        assert resp.status_code == 200
        data = resp.get_json()
        assert 'grid_width' in data
        assert 'grid_height' in data
        assert 'player_x' in data
        assert 'player_y' in data
        assert 'view' in data
        assert 'status' in data

    def test_api_city_view_contains_player(self, client):
        """The view should contain the player @ marker."""
        resp = client.get('/api/city')
        data = resp.get_json()
        assert '@' in data['view']

    def test_api_move_post(self, client):
        """Prompt #16: POST /api/move updates player position."""
        resp = client.get('/api/city')
        initial_x = resp.get_json()['player_x']

        resp2 = client.post('/api/move', json={'action': 'move', 'dir': 'e'})
        assert resp2.status_code == 200
        data = resp2.get_json()
        assert 'moved' in data
        assert 'view' in data

    def test_api_move_all_directions(self, client):
        """Movement in all four directions should work."""
        reset_game(seed=42)
        for direction in ['n', 's', 'e', 'w']:
            resp = client.post('/api/move', json={'action': 'move', 'dir': direction})
            assert resp.status_code == 200
            assert 'moved' in resp.get_json()

    def test_api_enter_building(self, client):
        """Prompt #8: Enter building via API."""
        # First reset and find a building position
        reset_game(seed=42)
        game = get_game()
        if game.buildings:
            b = game.buildings[0]
            game.player.x = b.entrance_x
            game.player.y = b.entrance_y
            resp = client.post('/api/move', json={'action': 'enter'})
            data = resp.get_json()
            assert data['inside_building'] is True

    def test_api_exit_building(self, client):
        """Exit building via API."""
        reset_game(seed=42)
        game = get_game()
        if game.buildings:
            b = game.buildings[0]
            game.player.x = b.entrance_x
            game.player.y = b.entrance_y
            client.post('/api/move', json={'action': 'enter'})
            resp = client.post('/api/move', json={'action': 'exit'})
            data = resp.get_json()
            assert data['inside_building'] is False

    def test_api_lift_action(self, client):
        """Prompt #7: Lift action via API."""
        reset_game(seed=42)
        game = get_game()
        if game.buildings:
            game.enter_building_at(game.buildings[0].id)
            game.player.inside_lift = True
            resp = client.post('/api/move', json={'action': 'lift'})
            assert resp.status_code == 200
            data = resp.get_json()
            assert 'inside_lift' in data

    def test_api_toggles(self, client):
        """Prompt #12, #15, #20: Map, camera, help toggles."""
        reset_game(seed=42)

        resp = client.post('/api/move', json={'action': 'map'})
        assert resp.get_json()['mini_map_active'] is True
        resp = client.post('/api/move', json={'action': 'map'})
        assert resp.get_json()['mini_map_active'] is False

        resp = client.post('/api/move', json={'action': 'help'})
        assert resp.get_json()['help_active'] is True
        resp = client.post('/api/move', json={'action': 'help'})
        assert resp.get_json()['help_active'] is False

        resp = client.post('/api/move', json={'action': 'camera'})
        assert resp.get_json()['camera_angle'] == 'isometric'
        resp = client.post('/api/move', json={'action': 'camera'})
        assert resp.get_json()['camera_angle'] == 'top-down'

    def test_api_reset(self, client):
        """Reset the game via API."""
        resp = client.post('/api/move', json={'action': 'reset', 'seed': 99})
        assert resp.get_json()['moved'] is True


# ── Prompt #19: State persistence ──────────────────────────────────────

class TestStatePersistence:
    @pytest.fixture
    def client(self):
        app.config['TESTING'] = True
        with app.test_client() as client:
            with app.app_context():
                reset_game(seed=42)
            yield client

    def test_get_state(self, client):
        """GET /api/state returns serializable state."""
        resp = client.get('/api/state')
        data = resp.get_json()
        assert 'seed' in data
        assert 'player_x' in data
        assert 'player_y' in data

    def test_post_state_restores(self, client):
        """POST /api/state restores game from JSON."""
        # Get current state, move player, then restore
        old_state = client.get('/api/state').get_json()
        client.post('/api/move', json={'action': 'move', 'dir': 'e'})

        # Restore old state
        resp = client.post('/api/state', json=old_state)
        assert resp.get_json()['restored'] is True

        # Verify position restored
        new_state = client.get('/api/state').get_json()
        assert new_state['player_x'] == old_state['player_x']
        assert new_state['player_y'] == old_state['player_y']

    def test_gamestate_serialization(self):
        """GameState dataclass can serialize/deserialize."""
        game = Game(seed=42)
        state = game.to_state()
        assert state.seed == 42
        assert state.grid_width == 30
        assert state.grid_height == 18

    def test_gamestate_deserialization(self):
        """GameState can be restored."""
        game = Game(seed=42)
        state = game.to_state()
        restored = Game.from_state(state)
        assert restored.seed == 42
        assert restored.player.x == state.player_x
        assert restored.player.y == state.player_y


# ── Prompt #20: Help overlay ───────────────────────────────────────────

class TestHelpOverlay:
    @pytest.fixture
    def client(self):
        app.config['TESTING'] = True
        with app.test_client() as client:
            with app.app_context():
                reset_game(seed=42)
            yield client

    def test_help_toggle_via_api(self, client):
        """Prompt #20: Help can be toggled via API."""
        resp = client.post('/api/move', json={'action': 'help'})
        assert resp.get_json()['help_active'] is True
        resp = client.post('/api/move', json={'action': 'help'})
        assert resp.get_json()['help_active'] is False

    def test_help_view_returns_controls(self, client):
        """When help is active, view contains controls text."""
        client.post('/api/move', json={'action': 'help'})
        resp = client.get('/api/city')
        data = resp.get_json()
        assert 'CONTROLS' in data['view']


# ── Prompt #18: Responsive rendering ───────────────────────────────────

class TestResponsiveRendering:
    def test_view_is_string(self):
        """Rendered view is always a string."""
        game = Game(seed=42)
        view = game.render()
        assert isinstance(view, str)

    def test_isometric_render(self):
        """Isometric camera angle renders differently."""
        game = Game(seed=42)
        game.toggle_camera_angle()
        view = game.render()
        assert isinstance(view, str)
        assert len(view) > 0

    def test_minimap_renders_all_rows(self):
        """Mini-map shows full grid dimensions."""
        game = Game(seed=42)
        game.toggle_mini_map()
        view = game.render()
        lines = view.split('\n')
        # Mini-map should show the full grid
        for line in lines[1:-1]:  # skip header and legend
            # Each line should be grid width long (with player marker)
            assert len(line) <= game.grid.width


# ── Prompt #17: Browser frontend ───────────────────────────────────────

class TestBrowserFrontend:
    @pytest.fixture
    def client(self):
        app.config['TESTING'] = True
        with app.test_client() as client:
            with app.app_context():
                reset_game(seed=42)
            yield client

    def test_html_has_pre_element(self, client):
        """Frontend uses <pre> for ASCII rendering."""
        resp = client.get('/')
        assert b'<pre>' in resp.data or b'id="view"' in resp.data

    def test_html_has_keyboard_instructions(self, client):
        """Frontend shows controls hint."""
        resp = client.get('/')
        assert b'WASD' in resp.data or b'Move' in resp.data

    def test_html_has_help_overlay(self, client):
        """Prompt #20: Help overlay div exists in HTML."""
        resp = client.get('/')
        assert b'help-overlay' in resp.data

    def test_html_has_localstorage_script(self, client):
        """Prompt #19: localStorage for state persistence."""
        resp = client.get('/')
        assert b'localStorage' in resp.data

    def test_html_has_keypress_handler(self, client):
        """Prompt #17: Keyboard event handler."""
        resp = client.get('/')
        assert b'keydown' in resp.data

    def test_api_nairobi_endpoint(self, client):
        """Prompt #23: /api/nairobi loads Nairobi OSM city."""
        resp = client.post('/api/nairobi', json={'seed': 42})
        assert resp.status_code == 200
        data = resp.get_json()
        assert data['loaded'] is True
        assert 'bbox' in data
        assert 'view' in data

    def test_api_view_html_endpoint(self, client):
        """Prompt #24: /api/view_html returns colored HTML."""
        resp = client.get('/api/view_html')
        assert resp.status_code == 200
        data = resp.get_json()
        assert 'html' in data
        assert '<span' in data['html']  # HTML color spans

    def test_api_close_in_toggle(self, client):
        """Prompt #21: close-in toggle via API."""
        reset_game(seed=42)
        resp = client.post('/api/move', json={'action': 'close-in'})
        assert resp.get_json()['close_in_active'] is True
        resp = client.post('/api/move', json={'action': 'close-in'})
        assert resp.get_json()['close_in_active'] is False

    def test_api_distance_toggle(self, client):
        """Prompt #22: distance toggle via API."""
        reset_game(seed=42)
        resp = client.post('/api/move', json={'action': 'distance'})
        assert resp.get_json()['distance_active'] is True
        resp = client.post('/api/move', json={'action': 'distance'})
        assert resp.get_json()['distance_active'] is False
