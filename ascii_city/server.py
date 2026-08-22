"""Flask web server — prompts #16, #18, #19.

Prompt #16: Web server API at /api/city (JSON) and /api/move?dir=
Prompt #18:  Responsive rendering (CSS)
Prompt #19:  State persistence via localStorage + /api/state
"""
from __future__ import annotations

from flask import Flask, request, jsonify, send_from_directory
from pathlib import Path

from .game import Game, GameState
from .renderer import Renderer


app = Flask(
    __name__,
    static_folder=str(Path(__file__).parent / "static"),
    static_url_path="/static",
    template_folder=str(Path(__file__).parent / "templates"),
)

# Global game instance (one city per server)
_current_game: Game | None = None
GAME_SEED = 42


def get_game() -> Game:
    """Get or create the singleton game instance."""
    global _current_game
    if _current_game is None:
        _current_game = Game(seed=GAME_SEED)
        _current_game.toggle_first_person()  # prompt #29: start in 3D view
    return _current_game


def reset_game(seed: int = GAME_SEED) -> Game:
    """Reset the game with a new seed."""
    global _current_game
    _current_game = Game(seed=seed)
    _current_game.toggle_first_person()  # prompt #29: start in 3D view
    return _current_game


@app.route("/")
def index():
    """Serve the browser frontend (prompt #17)."""
    return send_from_directory(
        str(Path(__file__).parent / "templates"), "index.html"
    )


@app.route("/api/city")
def api_city():
    """Prompt #16: Serve current city state as JSON.

    Returns grid, player position, viewport, and current view.
    """
    game = get_game()
    game_state = game.to_state()
    view = game.render()
    status = game.status()

    return jsonify({
        "grid_width": game.grid.width,
        "grid_height": game.grid.height,
        "player_x": game.player.x,
        "player_y": game.player.y,
        "player_z": game.player.z,
        "inside_building": game.player.inside_building,
        "building_id": game.player.building_id,
        "building_floor": game.player.building_floor,
        "inside_lift": game.player.inside_lift,
        "camera_angle": game.camera_angle,
        "mini_map_active": game.mini_map_active,
        "close_in_active": game.close_in_active,
        "distance_active": game.distance_active,
        "help_active": game.help_active,
        "first_person_active": game.first_person_active,  # prompt #29
        "view": view,
        "status": status,
        "seed": game.seed,
        "state": {
            "seed": game_state.seed,
            "grid_width": game_state.grid_width,
            "grid_height": game_state.grid_height,
            "player_x": game_state.player_x,
            "player_y": game_state.player_y,
            "player_z": game_state.player_z,
            "inside_building": game_state.inside_building,
            "building_id": game_state.building_id,
            "building_floor": game_state.building_floor,
            "view_w": game_state.view_w,
            "view_h": game_state.view_h,
            "isometric": game_state.isometric,
            "close_in_active": game_state.close_in_active,
            "distance_active": game_state.distance_active,
        },
    })


@app.route("/api/view_html")
def api_view_html():
    """Prompt #17 + #24: Serve current viewport as colored HTML spans.

    Returns the viewport rendered as HTML with inline color styling,
    suitable for direct insertion into the browser DOM.
    """
    game = get_game()
    # Use a colored renderer for this request without mutating the main one
    colored_renderer = Renderer(width=game.renderer.vw, height=game.renderer.vh, color=True)
    if game.first_person_active:  # prompt #29
        fp_renderer = getattr(game, '_fp_renderer', colored_renderer) or colored_renderer
        html = fp_renderer.render_first_person_html(game.grid, game.player)
    else:
        html = colored_renderer.render_html(game.grid, game.player)
    return jsonify({
        "html": html,
        "view": game.render(),
        "status": game.status(),
    })


@app.route("/api/view_3d")
def api_view_3d():
    """Prompt #29: Serve first-person 3D raycast view as colored HTML spans.

    Returns the 3D viewport rendered with distance-based shading,
    wall heights, and ground rendering.
    """
    game = get_game()
    fp_renderer = getattr(game, '_fp_renderer', None) or game.renderer
    html = fp_renderer.render_first_person_html(game.grid, game.player)
    return jsonify({
        "html": html,
        "view": game.render(),
        "status": game.status(),
    })


@app.route("/api/nairobi", methods=["POST"])
def api_nairobi():
    """Prompt #23: Load a Nairobi-based city from OpenStreetMap data.

    Creates a new game using real OSM street/road/building data for
    downtown Nairobi (bbox: 36.810,-1.290,36.825,-1.280).
    """
    from .nairobi import nairobi_game, NAIROBI_BBOX

    data = request.json or {}
    seed = data.get("seed", GAME_SEED)
    grid_w = data.get("grid_w", 60)
    grid_h = data.get("grid_h", 30)

    game = nairobi_game(grid_w=grid_w, grid_h=grid_h, seed=seed)
    global _current_game
    _current_game = game

    return jsonify({
        "loaded": True,
        "bbox": NAIROBI_BBOX,
        "grid_width": grid_w,
        "grid_height": grid_h,
        "view": game.render(),
        "status": game.status(),
    })


@app.route("/api/move", methods=["POST"])
def api_move():
    """Prompt #16 + #21 + #22: Move the player and toggle views.

    POST body: {"action": "move"|"enter"|"exit"|"lift"|"stairs"|"map"|"close-in"|"distance"|"voxel"|"first-person"|"help"|"camera"|"reset", "dir": "n"|"s"|"e"|"w"}
    """
    from .player import Direction
    game = get_game()

    dir_map = {"n": Direction.N, "s": Direction.S, "e": Direction.E, "w": Direction.W}
    action = request.json.get("action", "move")
    direction = request.json.get("dir", "")

    moved = False

    if action == "move" and direction in dir_map:
        moved = game.handle_move(dir_map[direction])
    elif action == "enter":
        moved = game.check_enter_building()
    elif action == "exit":
        building = game.grid.buildings.get(game.player.building_id) if game.player.building_id else None
        if building:
            game.player.exit_building(building.entrance_x, building.entrance_y)
        else:
            game.player.exit_building(game.player.x, game.player.y)
        moved = True
    elif action == "lift":
        result = game.toggle_lift_floor()
        moved = result is not None
    elif action == "stairs":
        # Force stairwell transition: move onto ▲ if possible
        if game.player.inside_building:
            building = game.grid.buildings.get(game.player.building_id)
            if building:
                floor = building.floors[game.player.building_floor]
                for fy in range(len(floor.interior)):
                    for fx in range(len(floor.interior[0])):
                        if floor.get(fx, fy) == "▲":
                            game.player._int_x = fx
                            game.player._int_y = max(0, fy - 1)
                            game._move_inside(Direction.S)
                            moved = True
                            break
                    if moved:
                        break
    elif action == "map":
        game.toggle_mini_map()
        moved = True
    elif action == "close-in":
        game.toggle_close_in()
        moved = True
    elif action == "distance":
        game.toggle_distance()
        moved = True
    elif action == "help":
        game.toggle_help()
        moved = True
    elif action == "voxel":  # prompt #26
        game.toggle_voxel()
        moved = True
    elif action == "camera":
        game.toggle_camera_angle()
        moved = True
    elif action == "first-person":  # prompt #29
        game.toggle_first_person()
        moved = True
    elif action == "reset":
        seed = request.json.get("seed", GAME_SEED)
        reset_game(seed)
        moved = True

    return jsonify({
        "moved": moved,
        "view": game.render(),
        "status": game.status(),
        "player_x": game.player.x,
        "player_y": game.player.y,
        "player_z": game.player.z,
        "inside_building": game.player.inside_building,
        "building_floor": game.player.building_floor,
        "inside_lift": game.player.inside_lift,
        "camera_angle": game.camera_angle,
        "mini_map_active": game.mini_map_active,
        "close_in_active": game.close_in_active,
        "distance_active": game.distance_active,
        "help_active": game.help_active,
        "voxel_active": game.voxel_active,
    })


@app.route("/api/state", methods=["GET", "POST"])
def api_state():
    """Prompt #19: Get or set game state."""
    game = get_game()

    if request.method == "GET":
        state = game.to_state()
        return jsonify({
            "seed": state.seed,
            "grid_width": state.grid_width,
            "grid_height": state.grid_height,
            "player_x": state.player_x,
            "player_y": state.player_y,
            "player_z": state.player_z,
            "inside_building": state.inside_building,
            "building_id": state.building_id,
            "building_floor": state.building_floor,
            "view_w": state.view_w,
            "view_h": state.view_h,
            "isometric": state.isometric,
            "mini_map_active": state.mini_map_active,
            "close_in_active": state.close_in_active,
            "distance_active": state.distance_active,
            "help_active": state.help_active,
            "voxel_active": state.voxel_active,
            "first_person_active": state.first_person_active,
        })

    if request.method == "POST":
        data = request.json
        state = GameState(**{k: v for k, v in data.items()
                             if k in GameState.__dataclass_fields__})
        new_game = Game.from_state(state)
        global _current_game
        _current_game = new_game
        return jsonify({"restored": True})


def run(host: str = "127.0.0.1", port: int = 5000) -> None:
    """Run the Flask server."""
    app.run(host=host, port=port, debug=True)
