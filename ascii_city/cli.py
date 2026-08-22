"""CLI runner — prompts #4, #5, #13, #20.

Run with: python -m ascii_city.cli
"""
from __future__ import annotations

import sys
import os
import json
import subprocess
from pathlib import Path

from .game import Game
from .player import Direction


def _getch() -> str:
    """Read a single keypress (Unix)."""
    import tty
    import termios
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        ch = sys.stdin.read(1)
        return ch
    finally:
        termios.tcsetattr(fd, termios.TCTL, old)


def _getch_key() -> str:
    """Read a keypress, handling escape sequences (arrows)."""
    import tty
    import termios
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        ch = sys.stdin.read(1)
        if ch == "\x1b":
            # Escape sequence — likely arrow key
            ch2 = sys.stdin.read(1)
            ch3 = sys.stdin.read(1)
            if ch2 == "[":
                mapping = {"A": "w", "B": "s", "C": "d", "D": "a"}
                return mapping.get(ch3, ch3)
            return ch
        return ch
    finally:
        termios.tcsetattr(fd, termios.TCTL, old)


STATE_PATH = Path.home() / ".ascii_city" / "state.json"


def save_state(game: Game) -> None:
    """Prompt #19: Persist state to disk."""
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    state = game.to_state()
    with open(STATE_PATH, "w") as f:
        json.dump({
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
        }, f)


def load_state() -> Game | None:
    """Prompt #19: Load state from disk."""
    if STATE_PATH.exists():
        try:
            with open(STATE_PATH) as f:
                data = json.load(f)
            # Reconstruct minimal state — we need grid + position
            game = Game(seed=data["seed"], width=data["grid_width"], height=data["grid_height"])
            game.player.x = data["player_x"]
            game.player.y = data["player_y"]
            game.player.z = data["player_z"]
            game.player.inside_building = data["inside_building"]
            game.player.building_id = data["building_id"]
            game.player.building_floor = data["building_floor"]
            game.renderer = type(game.renderer)(width=data["view_w"], height=data["view_h"])
            game.isometric = data["isometric"]
            if data["isometric"]:
                game.camera_angle = "isometric"
            return game
        except Exception:
            return None
    return None


def run(seed: int = 42, width: int = 20, height: int = 12) -> None:
    """Main CLI game loop."""
    game = load_state() or Game(seed=seed, width=width, height=height)

    # Hide cursor
    sys.stdout.write("\033[?25l")
    sys.stdout.flush()

    try:
        while True:
            # Clear screen (safe: no user input in command)
            subprocess.run(["clear"], check=False)
            view = game.render()
            print(view)
            print()
            print(game.status())
            print("(w/a/s/d=move, e=action, x=map, /=help, c=camera, q=quit)")

            key = _getch_key()

            if key == "q":
                save_state(game)
                break
            elif key == "w":
                game.handle_move(Direction.N)
            elif key == "s":
                game.handle_move(Direction.S)
            elif key == "a":
                game.handle_move(Direction.W)
            elif key == "d":
                game.handle_move(Direction.E)
            elif key == "e":
                if game.player.inside_building:
                    if game.player.inside_lift:
                        game.exit_lift()
                    else:
                        # Try to exit via door or use stairs/lift
                        building = game.grid.buildings.get(game.player.building_id)
                        if building:
                            floor = building.floors[game.player.building_floor]
                            # Check if on stairwell
                            ix, iy = getattr(game.player, "_int_x", 0), getattr(game.player, "_int_y", 0)
                            if floor.get(ix, iy) == "▲":
                                game.player.building_floor += 1
                                if game.player.building_floor >= len(building.floors):
                                    game.player.exit_building(building.entrance_x, building.entrance_y)
                                else:
                                    game.player._int_x = ix
                                    game.player._int_y = iy
                else:
                    game.check_enter_building()
            elif key == "l":
                if game.player.inside_building:
                    result = game.toggle_lift_floor()
                    if result is not None:
                        pass  # floor changed
            elif key == "x":
                game.toggle_mini_map()
            elif key == "/":
                game.toggle_help()
            elif key == "c":
                game.toggle_camera_angle()
    finally:
        # Show cursor again
        sys.stdout.write("\033[?25h")
        sys.stdout.flush()
        save_state(game)


if __name__ == "__main__":
    run()
