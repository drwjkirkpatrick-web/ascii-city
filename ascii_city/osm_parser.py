"""
OSM parser: reads nairobi_osm.json and produces a game world JSON.

The world JSON contains:
  - grid: 2D array of tile codes (walkable roads, building walls, water, parks, etc.)
  - buildings: list of {id, name, x, y, w, h, floors, texture, landmark}
  - roads: list of {name, nodes: [[x,y], ...], width}
  - landmarks: list of {name, x, y, type}
  - water: list of polygons [[x,y], ...]
  - parks: list of polygons [[x,y], ...]
  - player_start: {x, y, angle}
  - metadata: {name, bbox, grid_w, grid_h, lat_origin, lon_origin, scale}

The grid uses a Mercator-ish projection for lat/lon → grid coords.
Tile codes:
  0 = road (walkable)
  1 = building wall (impassable)
  2 = water (impassable)
  3 = park/grass (walkable)
  4 = footway (walkable)
  5 = parking lot (walkable)
  6 = plaza/pedestrian (walkable)
  9 = out of bounds / empty
"""

import json
import math
import os
from collections import defaultdict

# Tile codes
T_ROAD = 0
T_BUILDING = 1
T_WATER = 2
T_PARK = 3
T_FOOTWAY = 4
T_PARKING = 5
T_PLAZA = 6
T_EMPTY = 9

# Highway types → road tile (others become footway)
ROAD_TYPES = {
    "motorway", "trunk", "primary", "secondary", "tertiary",
    "residential", "unclassified", "service", "road",
    "motorway_link", "trunk_link", "primary_link",
}
FOOTWAY_TYPES = {
    "footway", "pedestrian", "path", "track", "steps",
    "cycleway", "bridleway",
}


def _parse_height(tags):
    """Parse building height in floors from OSM tags."""
    for key in ("building:levels", "level"):
        v = tags.get(key)
        if v:
            try:
                return min(max(1, int(float(v))), 40)
            except (ValueError, TypeError):
                pass
    h = tags.get("height")
    if h:
        try:
            meters = float(h)
            return min(max(1, round(meters / 3.5)), 40)
        except (ValueError, TypeError):
            pass
    return 3  # default: 3 floors


def _building_texture(tags, name=""):
    """Determine wall texture type from OSM tags."""
    name_l = (name or "").lower()

    # Named landmarks get special textures
    if "serena" in name_l:
        return "glass"
    if "laico" in name_l or "regency" in name_l:
        return "stone"
    if "parliament" in name_l:
        return "stone"
    if "court" in name_l:
        return "stone"
    if "cathedral" in name_l or "church" in name_l or "basilica" in name_l:
        return "stone"
    if "mosque" in name_l:
        return "stone"
    if "bank" in name_l:
        return "concrete"
    if "school" in name_l or "university" in name_l:
        return "concrete"
    if "hospital" in name_l:
        return "concrete"
    if "market" in name_l or "mall" in name_l:
        return "glass"
    if "station" in name_l or "railway" in name_l:
        return "brick"
    if "hotel" in name_l:
        return "glass"

    # Use building:material tag if present
    material = (tags.get("building:material") or "").lower()
    if material in ("glass",):
        return "glass"
    if material in ("brick",):
        return "brick"
    if material in ("concrete",):
        return "concrete"
    if material in ("stone",):
        return "stone"
    if material in ("wood", "timber"):
        return "wood"

    # Default by height
    floors = _parse_height(tags)
    if floors >= 10:
        return "glass"
    if floors >= 5:
        return "concrete"
    return "brick"


def _is_landmark(tags, name):
    """Determine if a building or POI is a named landmark."""
    if not name:
        return False
    landmark_keywords = [
        "hotel", "serena", "laico", "regency", "parliament", "court",
        "cathedral", "church", "basilica", "mosque", "university",
        "college", "hospital", "market", "mall", "bank", "museum",
        "theatre", "theater", "cinema", "library", "station",
        "tower", "centre", "center", "plaza", "square",
    ]
    name_l = name.lower()
    return any(kw in name_l for kw in landmark_keywords)


class OSMParser:
    """Parse OSM JSON into game world data."""

    def __init__(self, osm_data, grid_w=120, grid_h=120):
        self.nodes = {}
        self.ways = []
        self.relations = []
        self.grid_w = grid_w
        self.grid_h = grid_h

        # Extract nodes
        for nid, ndata in osm_data.get("nodes", {}).items():
            self.nodes[nid] = {
                "lat": float(ndata["lat"]),
                "lon": float(ndata["lon"]),
                "tags": ndata.get("tags", {}),
            }

        # Extract ways
        for way in osm_data.get("ways", []):
            self.ways.append({
                "id": way.get("id"),
                "nodes": way.get("nodes", []),
                "tags": way.get("tags", {}),
            })

        # Extract relations (if any)
        self.relations = osm_data.get("relations", [])

        # Compute bbox
        self.bbox = osm_data.get("bbox")
        if not self.bbox:
            lats = [n["lat"] for n in self.nodes.values()]
            lons = [n["lon"] for n in self.nodes.values()]
            if lats and lons:
                self.bbox = [min(lons), min(lats), max(lons), max(lats)]
            else:
                self.bbox = [36.81, -1.29, 36.825, -1.28]

        self.lon_min, self.lat_min, self.lon_max, self.lat_max = self.bbox

        # Projection scale
        lat_range = self.lat_max - self.lat_min
        lon_range = self.lon_max - self.lon_min
        if lat_range == 0:
            lat_range = 0.001
        if lon_range == 0:
            lon_range = 0.001

        # Use aspect ratio to fill grid
        aspect = lon_range / lat_range
        if aspect > 1:
            self.scale = self.grid_w / lon_range
        else:
            self.scale = self.grid_h / lat_range

        self.lat_origin = self.lat_min
        self.lon_origin = self.lon_min

    def project(self, lat, lon):
        """Project lat/lon to grid coordinates (x, y)."""
        x = (lon - self.lon_origin) * self.scale
        # Invert y because lat increases upward but grid y increases downward
        y = (self.lat_max - lat) * self.scale
        return (int(round(x)), int(round(y)))

    def project_f(self, lat, lon):
        """Project lat/lon to floating-point grid coordinates."""
        x = (lon - self.lon_origin) * self.scale
        y = (self.lat_max - lat) * self.scale
        return (x, y)

    def parse(self):
        """Parse OSM data into world JSON."""
        # Initialize grid
        grid = [[T_EMPTY for _ in range(self.grid_w)] for _ in range(self.grid_h)]

        buildings = []
        roads = []
        landmarks = []
        water_polys = []
        park_polys = []

        # First pass: water, parks, parking (fill areas)
        for way in self.ways:
            tags = way["tags"]
            nodes = way["nodes"]

            # Water
            if tags.get("natural") == "water" or tags.get("water"):
                pts = [self.project_f(self.nodes[nid]["lat"], self.nodes[nid]["lon"])
                       for nid in nodes if nid in self.nodes]
                if len(pts) >= 3:
                    water_polys.append(pts)
                    self._fill_polygon(grid, pts, T_WATER)

            # Parks
            if tags.get("leisure") in ("park", "garden") or tags.get("landuse") in ("park", "grass", "recreation_ground"):
                pts = [self.project_f(self.nodes[nid]["lat"], self.nodes[nid]["lon"])
                       for nid in nodes if nid in self.nodes]
                if len(pts) >= 3:
                    park_polys.append(pts)
                    self._fill_polygon(grid, pts, T_PARK)

            # Parking
            if tags.get("amenity") == "parking":
                pts = [self.project_f(self.nodes[nid]["lat"], self.nodes[nid]["lon"])
                       for nid in nodes if nid in self.nodes]
                if len(pts) >= 3:
                    self._fill_polygon(grid, pts, T_PARKING)

            # Pedestrian/plaza areas
            if tags.get("highway") == "pedestrian" and tags.get("area") == "yes":
                pts = [self.project_f(self.nodes[nid]["lat"], self.nodes[nid]["lon"])
                       for nid in nodes if nid in self.nodes]
                if len(pts) >= 3:
                    self._fill_polygon(grid, pts, T_PLAZA)

            # Landuse areas
            if tags.get("landuse") in ("commercial", "residential", "industrial"):
                pts = [self.project_f(self.nodes[nid]["lat"], self.nodes[nid]["lon"])
                       for nid in nodes if nid in self.nodes]
                if len(pts) >= 3:
                    # Mark as plaza-ish (walkable ground)
                    self._fill_polygon(grid, pts, T_PLAZA)

        # Second pass: roads (draw lines on grid)
        for way in self.ways:
            tags = way["tags"]
            hw = tags.get("highway", "")
            nodes = way["nodes"]

            if hw in ROAD_TYPES:
                name = tags.get("name", "")
                pts = [self.project_f(self.nodes[nid]["lat"], self.nodes[nid]["lon"])
                       for nid in nodes if nid in self.nodes]
                if len(pts) >= 2:
                    self._draw_line(grid, pts, T_ROAD)
                    roads.append({
                        "name": name,
                        "nodes": [[round(x, 1), round(y, 1)] for x, y in pts],
                        "width": 1,
                    })
            elif hw in FOOTWAY_TYPES and not tags.get("area") == "yes":
                pts = [self.project_f(self.nodes[nid]["lat"], self.nodes[nid]["lon"])
                       for nid in nodes if nid in self.nodes]
                if len(pts) >= 2:
                    self._draw_line(grid, pts, T_FOOTWAY)

        # Third pass: buildings (draw filled rectangles)
        for way in self.ways:
            tags = way["tags"]
            nodes = way["nodes"]

            if not tags.get("building"):
                continue
            # Skip building:part if it's a relation part (we'll handle simple buildings)
            if tags.get("building:part") == "yes" and not tags.get("building"):
                continue

            name = tags.get("name", "")
            pts_f = [self.project_f(self.nodes[nid]["lat"], self.nodes[nid]["lon"])
                     for nid in nodes if nid in self.nodes]
            if len(pts_f) < 3:
                continue

            # Get bounding box for building
            xs = [p[0] for p in pts_f]
            ys = [p[1] for p in pts_f]
            bx0, by0 = int(math.floor(min(xs))), int(math.floor(min(ys)))
            bx1, by1 = int(math.ceil(max(xs))), int(math.ceil(max(ys)))

            # Clamp to grid
            bx0 = max(0, bx0)
            by0 = max(0, by0)
            bx1 = min(self.grid_w - 1, bx1)
            by1 = min(self.grid_h - 1, by1)

            w = bx1 - bx0 + 1
            h = by1 - by0 + 1

            # Skip tiny buildings
            if w < 2 or h < 2:
                continue

            floors = _parse_height(tags)
            texture = _building_texture(tags, name)
            is_landmark = _is_landmark(tags, name)

            # Fill building footprint
            pts_int = [(int(round(x)), int(round(y))) for x, y in pts_f]
            self._fill_polygon(grid, pts_int, T_BUILDING)

            building = {
                "id": str(way.get("id", len(buildings))),
                "name": name,
                "x": bx0,
                "y": by0,
                "w": w,
                "h": h,
                "floors": floors,
                "texture": texture,
                "landmark": is_landmark,
            }
            buildings.append(building)

            if is_landmark and name:
                landmarks.append({
                    "name": name,
                    "x": bx0 + w // 2,
                    "y": by0 + h // 2,
                    "type": "building",
                })

        # Collect named POI landmarks (hotels, restaurants, etc.)
        for nid, node in self.nodes.items():
            tags = node["tags"]
            name = tags.get("name", "")
            if not name:
                continue
            if tags.get("tourism") == "hotel" or tags.get("amenity") in ("restaurant", "cafe", "bar", "bank", "hospital", "pharmacy", "cinema", "theatre"):
                gx, gy = self.project(node["lat"], node["lon"])
                if 0 <= gx < self.grid_w and 0 <= gy < self.grid_h:
                    landmarks.append({
                        "name": name,
                        "x": gx,
                        "y": gy,
                        "type": tags.get("amenity", tags.get("tourism", "poi")),
                    })

        # Find a good player start: first road tile near center
        player_start = self._find_player_start(grid)

        # Find named roads for the road list
        named_roads = [r for r in roads if r["name"]]

        world = {
            "metadata": {
                "name": "Nairobi",
                "country": "Kenya",
                "bbox": self.bbox,
                "grid_w": self.grid_w,
                "grid_h": self.grid_h,
                "lat_origin": self.lat_origin,
                "lon_origin": self.lon_origin,
                "lat_max": self.lat_max,
                "scale": round(self.scale, 6),
                "building_count": len(buildings),
                "road_count": len(named_roads),
                "landmark_count": len(landmarks),
            },
            "grid": grid,
            "buildings": buildings,
            "roads": named_roads,
            "landmarks": landmarks,
            "water": [],
            "parks": [],
            "player_start": player_start,
        }

        return world

    def _find_player_start(self, grid):
        """Find a road tile near the center of the grid."""
        cx, cy = self.grid_w // 2, self.grid_h // 2
        # Spiral outward from center looking for a road tile
        for radius in range(1, max(self.grid_w, self.grid_h)):
            for dy in range(-radius, radius + 1):
                for dx in range(-radius, radius + 1):
                    if abs(dx) != radius and abs(dy) != radius:
                        continue
                    x, y = cx + dx, cy + dy
                    if 0 <= x < self.grid_w and 0 <= y < self.grid_h:
                        if grid[y][x] in (T_ROAD, T_FOOTWAY, T_PLAZA):
                            return {"x": x + 0.5, "y": y + 0.5, "angle": 0.0}
        # Fallback: center of grid even if not road
        return {"x": cx + 0.5, "y": cy + 0.5, "angle": 0.0}

    def _draw_line(self, grid, pts, tile):
        """Draw a line through multiple points on the grid."""
        for i in range(len(pts) - 1):
            x0, y0 = pts[i]
            x1, y1 = pts[i + 1]
            self._bresenham(grid, x0, y0, x1, y1, tile)

    def _bresenham(self, grid, x0f, y0f, x1f, y1f, tile):
        """Bresenham line algorithm with float input → int grid cells."""
        x0, y0 = int(round(x0f)), int(round(y0f))
        x1, y1 = int(round(x1f)), int(round(y1f))
        dx = abs(x1 - x0)
        dy = abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy

        while True:
            if 0 <= x0 < self.grid_w and 0 <= y0 < self.grid_h:
                # Don't overwrite buildings with roads
                if grid[y0][x0] != T_BUILDING:
                    grid[y0][x0] = tile
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x0 += sx
            if e2 < dx:
                err += dx
                y0 += sy

    def _fill_polygon(self, grid, pts, tile):
        """Fill a polygon on the grid using scanline fill."""
        if len(pts) < 3:
            return

        # Convert to int points
        ipts = [(int(round(x)), int(round(y))) for x, y in pts]

        # Bounding box
        xs = [p[0] for p in ipts]
        ys = [p[1] for p in ipts]
        x_min = max(0, min(xs))
        x_max = min(self.grid_w - 1, max(xs))
        y_min = max(0, min(ys))
        y_max = min(self.grid_h - 1, max(ys))

        # Scanline fill
        for y in range(y_min, y_max + 1):
            intersections = []
            n = len(ipts)
            for i in range(n):
                j = (i + 1) % n
                yi, yj = ipts[i][1], ipts[j][1]
                if (yi <= y < yj) or (yj <= y < yi):
                    xi, xj = ipts[i][0], ipts[j][0]
                    if yj != yi:
                        x = xi + (xj - xi) * (y - yi) / (yj - yi)
                        intersections.append(x)
            intersections.sort()
            for k in range(0, len(intersections) - 1, 2):
                x_start = int(math.ceil(intersections[k]))
                x_end = int(math.floor(intersections[k + 1]))
                for x in range(max(0, x_start), min(self.grid_w - 1, x_end) + 1):
                    # Don't overwrite roads with water/parks
                    # (water/parks should replace empty, but preserve roads)
                    if tile in (T_WATER,):
                        grid[y][x] = tile
                    elif grid[y][x] in (T_EMPTY, T_PLAZA):
                        grid[y][x] = tile
                    elif tile in (T_PARK, T_PARKING) and grid[y][x] in (T_EMPTY, T_PLAZA, T_ROAD):
                        # Parks can go over empty/plaza but not roads
                        if grid[y][x] != T_ROAD:
                            grid[y][x] = tile
                    elif tile == T_BUILDING:
                        grid[y][x] = tile


def parse_osm_file(filepath, grid_w=120, grid_h=120):
    """Parse an OSM JSON file into world data."""
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
    parser = OSMParser(data, grid_w, grid_h)
    return parser.parse()


def generate_world_json(osm_path, output_path, grid_w=120, grid_h=120):
    """Parse OSM and write world JSON to file."""
    world = parse_osm_file(osm_path, grid_w, grid_h)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(world, f)
    return world


if __name__ == "__main__":
    import sys
    osm_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.path.dirname(__file__), "data", "nairobi_osm.json"
    )
    out_path = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
        os.path.dirname(__file__), "data", "world.json"
    )
    world = generate_world_json(osm_path, out_path)
    print(f"World generated: {world['metadata']['grid_w']}x{world['metadata']['grid_h']}")
    print(f"Buildings: {world['metadata']['building_count']}")
    print(f"Named roads: {world['metadata']['road_count']}")
    print(f"Landmarks: {world['metadata']['landmark_count']}")
    print(f"Player start: ({world['player_start']['x']:.1f}, {world['player_start']['y']:.1f})")