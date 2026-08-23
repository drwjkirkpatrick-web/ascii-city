"""
Flask server for ASCII City.

Serves the browser frontend and the pre-generated world JSON.
The entire 3D raycasting engine runs client-side in JavaScript;
this server just delivers the map data.

Endpoints:
  GET  /           → index.html
  GET  /api/world  → world JSON (generated from OSM on first run)
  GET  /static/*   → static JS/CSS files
"""

import json
import os
from flask import Flask, jsonify, send_from_directory, render_template

app = Flask(__name__,
            template_folder=os.path.join(os.path.dirname(__file__), 'templates'),
            static_folder=os.path.join(os.path.dirname(__file__), 'static'))

DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')
WORLD_PATH = os.path.join(DATA_DIR, 'world.json')
OSM_PATH = os.path.join(DATA_DIR, 'nairobi_osm.json')


def _ensure_world():
    """Generate world.json if it doesn't exist."""
    if not os.path.exists(WORLD_PATH):
        if not os.path.exists(OSM_PATH):
            raise FileNotFoundError(
                f"OSM data not found at {OSM_PATH}. "
                "Run the OSM fetcher first."
            )
        from .osm_parser import generate_world_json
        generate_world_json(OSM_PATH, WORLD_PATH)


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/world')
def api_world():
    _ensure_world()
    with open(WORLD_PATH, 'r', encoding='utf-8') as f:
        world = json.load(f)
    return jsonify(world)


@app.route('/api/world/regenerate', methods=['POST'])
def api_regenerate():
    """Regenerate the world from OSM data (useful after updating OSM)."""
    from .osm_parser import generate_world_json
    world = generate_world_json(OSM_PATH, WORLD_PATH)
    return jsonify({
        'status': 'ok',
        'metadata': world['metadata'],
    })


def run(host='0.0.0.0', port=5100, debug=False):
    """Start the server."""
    _ensure_world()
    app.run(host=host, port=port, debug=debug)


if __name__ == '__main__':
    run(debug=True)