"""Entry point for running as `python -m ascii_city`.

Launches the Flask web server by default.
Use `python -m ascii_city.cli` for terminal mode.
"""
from .server import app, run

if __name__ == "__main__":
    run()
