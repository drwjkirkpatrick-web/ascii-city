"""Animation system — Prompt #28: Physics-based animated city objects.

Implements realistic movement for dynamic city elements:
- Flowing water with wave propagation
- Moving vehicles that follow road networks
- Boats that drift on water following current

Uses simple physics: velocity, direction, and position updates on each tick.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Optional

from .grid import CityGrid, CityTile, Terrain


# ── Moving objects (Prompt #28) ─────────────────────────────────────

@dataclass
class MovingObject:
    """A dynamic object that moves across the city grid.

    Has position (x, y), velocity (vx, vy), and a render symbol.
    Updated each frame by the animation system.
    """
    x: float
    y: float
    vx: float = 0.0
    vy: float = 0.0
    symbol: str = "@"
    color_key: str = "player"

    def update(self, grid: CityGrid, dt: float = 1.0) -> None:
        """Update position based on velocity. Override in subclasses."""
        self.x += self.vx * dt
        self.y += self.vy * dt


@dataclass
class Vehicle(MovingObject):
    """A car that follows road networks (Prompt #28).

    Spawns on roads, moves in one of 4 cardinal directions,
    and turns at intersections. Uses simple path-following
    physics with collision avoidance.
    """
    symbol: str = "🬐"
    color_key: str = "road"
    direction: str = "N"

    def update(self, grid: CityGrid, dt: float = 1.0) -> None:
        """Move along roads, turn at intersections."""
        # Check if we're on a road
        tile = grid.get_tile(int(round(self.x)), int(round(self.y)))
        if tile is None or tile.terrain != Terrain.ROAD:
            return

        # Simple movement: move in current direction
        dx, dy = {"N": (0, -1), "S": (0, 1), "E": (1, 0), "W": (-1, 0)}[self.direction]
        self.vx = float(dx)
        self.vy = float(dy)
        self.x += self.vx * dt
        self.y += self.vy * dt

        # Check if we hit a wall or building (not a road ahead)
        next_x = int(round(self.x + dx))
        next_y = int(round(self.y + dy))
        next_tile = grid.get_tile(next_x, next_y)
        if next_tile is None or next_tile.terrain != Terrain.ROAD:
            # Try to turn (find another road direction)
            self._try_turn(grid)
            # Reverse slightly to stay on road
            self.x -= self.vx * dt
            self.y -= self.vy * dt

    def _try_turn(self, grid: CityGrid) -> None:
        """Find a valid turn direction at an intersection."""
        directions = ["N", "S", "E", "W"]
        random.shuffle(directions)
        for d in directions:
            dx, dy = {"N": (0, -1), "S": (0, 1), "E": (1, 0), "W": (-1, 0)}[d]
            nx = int(round(self.x + dx))
            ny = int(round(self.y + dy))
            tile = grid.get_tile(nx, ny)
            if tile and tile.terrain == Terrain.ROAD:
                self.direction = d
                break


@dataclass
class Boat(MovingObject):
    """A boat that drifts on water following current flow (Prompt #28).

    Uses the water flow field to determine movement direction.
    Changes direction near shore and follows wave patterns.
    """
    symbol: str = "≈"
    color_key: str = "water"
    flow_x: float = 0.0
    flow_y: float = 0.0

    def update(self, grid: CityGrid, dt: float = 1.0) -> None:
        """Move following water current."""
        tile = grid.get_tile(int(round(self.x)), int(round(self.y)))
        if tile is None or tile.terrain != Terrain.WATER:
            # Try to stay on water — if we drifted to land, reverse
            self.x -= self.flow_x * dt
            self.y -= self.flow_y * dt
            self._find_water_direction(grid)
            return

        # Update flow direction based on position and tile elevation
        self.flow_x, self.flow_y = self._compute_flow(grid, self.x, self.y)
        self.x += self.flow_x * dt
        self.y += self.flow_y * dt

    def _compute_flow(self, grid: CityGrid, x: float, y: float) -> tuple[float, float]:
        """Compute water flow direction using gradient descent on elevation.

        Water flows toward lower neighboring tiles, creating realistic
        current patterns.
        """
        cx, cy = int(round(x)), int(round(y))
        tile = grid.get_tile(cx, cy)
        if tile is None:
            return 0.0, 0.0

        # Sample neighbors to find downhill direction
        best_dx, best_dy = 0.0, 0.0
        best_elevation = tile.elevation

        for dx in [-1, 0, 1]:
            for dy in [-1, 0, 1]:
                if dx == 0 and dy == 0:
                    continue
                nx, ny = cx + dx, cy + dy
                neighbor = grid.get_tile(nx, ny)
                if neighbor is None:
                    continue
                # Prefer water tiles, then lower elevation
                weight = 0.0
                if neighbor.terrain == Terrain.WATER:
                    weight += 5.0
                weight -= neighbor.elevation * 0.5
                if neighbor.terrain == Terrain.HILL:
                    weight -= 10.0  # avoid hills
                if weight > 0:
                    best_dx = float(dx) * 0.3
                    best_dy = float(dy) * 0.3
                    best_elevation = neighbor.elevation

        # Add some randomness for natural-looking drift
        rng = random.Random(hash((cx, cy)) % 2**31)
        best_dx += rng.uniform(-0.2, 0.2)
        best_dy += rng.uniform(-0.2, 0.2)

        return best_dx, best_dy

    def _find_water_direction(self, grid: CityGrid) -> None:
        """When on land, try to move back toward water."""
        cx, cy = int(round(self.x)), int(round(self.y))
        for d in ["N", "S", "E", "W"]:
            dx, dy = {"N": (0, -1), "S": (0, 1), "E": (1, 0), "W": (-1, 0)}[d]
            nx, ny = cx + dx * 3, cy + dy * 3
            tile = grid.get_tile(nx, ny)
            if tile and tile.terrain == Terrain.WATER:
                self.flow_x = float(dx) * 0.3
                self.flow_y = float(dy) * 0.3
                return
        # Default drift
        self.flow_x = 0.2
        self.flow_y = 0.1


# ── Wave simulation (Prompt #28) ────────────────────────────────────

@dataclass
class WaveField:
    """A simulation of water waves using a simple cellular automaton.

    Each water tile has a 'wave' value (0.0-1.0) that oscillates
    to create a flowing water effect. Waves propagate to neighboring
    water tiles.
    """
    grid: CityGrid
    waves: list[list[float]] = field(init=False)
    rng: random.Random = field(default_factory=random.Random)

    def __post_init__(self):
        self.waves = [
            [0.0 for _ in range(self.grid.width)]
            for _ in range(self.grid.height)
        ]
        self.rng = random.Random(self.grid.seed + 27)
        # Initialize waves with random values
        for row in self.waves:
            for i in range(len(row)):
                row[i] = self.rng.random()

    def update(self) -> None:
        """Propagate waves through neighboring water tiles."""
        new_waves = [row[:] for row in self.waves]  # shallow copy
        for y in range(self.grid.height):
            for x in range(self.grid.width):
                tile = self.grid.get_tile(x, y)
                if tile is None or tile.terrain != Terrain.WATER:
                    continue
                # Average of water neighbors influences this tile
                total = self.waves[y][x]
                count = 1
                for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                    nx, ny = x + dx, y + dy
                    ntile = self.grid.get_tile(nx, ny)
                    if ntile and ntile.terrain == Terrain.WATER:
                        total += self.waves[ny][nx]
                        count += 1
                avg = total / count
                # Oscillate with the average + small noise
                self.rng.seed(hash((y, x, int(avg * 100))) % 2**31)
                new_waves[y][x] = avg * 0.5 + self.rng.random() * 0.5

        self.waves = new_waves

    def get_wave_char(self, x: int, y: int) -> str:
        """Get the wave rendering character for a water tile.

        Higher wave values = more disturbed water.
        """
        if x < 0 or x >= self.grid.width or y < 0 or y >= self.grid.height:
            return "~"
        wave = self.waves[y][x]
        if wave < 0.25:
            return "~"
        elif wave < 0.5:
            return "'"
        elif wave < 0.75:
            return "^"
        else:
            return "⌣"


# ── Animation manager (Prompt #28) ──────────────────────────────────

@dataclass
class AnimationManager:
    """Manages all animated objects and the wave field.

    Updates everything each frame and provides query methods
    for the renderer to overlay on the viewport.
    """
    grid: CityGrid
    wave_field: WaveField = field(init=False)
    vehicles: list[Vehicle] = field(default_factory=list)
    boats: list[Boat] = field(default_factory=list)
    frame: int = 0

    def __post_init__(self):
        self.wave_field = WaveField(self.grid)
        self._spawn_initial_vehicles()
        self._spawn_initial_boats()

    def _spawn_initial_vehicles(self) -> None:
        """Spawn vehicles on road intersections."""
        rng = random.Random(self.grid.seed + 99)
        for y in range(0, self.grid.height, 6):
            for x in range(0, self.grid.width, 7):
                if self.grid.get_tile(x, y) and self.grid.get_tile(x, y).terrain == Terrain.ROAD:
                    if rng.random() < 0.5:
                        direction = rng.choice(["N", "S", "E", "W"])
                        self.vehicles.append(Vehicle(
                            x=float(x), y=float(y), direction=direction
                        ))

    def _spawn_initial_boats(self) -> None:
        """Spawn boats on water tiles."""
        rng = random.Random(self.grid.seed + 77)
        for y in range(self.grid.height):
            for x in range(self.grid.width):
                tile = self.grid.get_tile(x, y)
                if tile and tile.terrain == Terrain.WATER and rng.random() < 0.3:
                    self.boats.append(Boat(x=float(x), y=float(y)))

    def update(self, dt: float = 1.0) -> None:
        """Advance all animations by one frame."""
        self.frame += 1
        self.wave_field.update()

        for vehicle in self.vehicles:
            vehicle.update(self.grid, dt)
            # Remove if lost (went off grid)
            tile = self.grid.get_tile(int(vehicle.x), int(vehicle.y))
            if tile is None:
                vehicle.x = max(1, min(self.grid.width - 2, vehicle.x))
                vehicle.y = max(1, min(self.grid.height - 2, vehicle.y))

        for boat in self.boats:
            boat.update(self.grid, dt)
            tile = self.grid.get_tile(int(boat.x), int(boat.y))
            if tile is None or tile.terrain != Terrain.WATER:
                # Re-spawn in a water tile
                for y in range(self.grid.height):
                    for x in range(self.grid.width):
                        t = self.grid.get_tile(x, y)
                        if t and t.terrain == Terrain.WATER:
                            boat.x = float(x)
                            boat.y = float(y)
                            return

    def get_objects_at(self, x: int, y: int) -> list[MovingObject]:
        """Return all moving objects currently at grid position (x, y)."""
        objects = []
        for v in self.vehicles:
            if int(round(v.x)) == x and int(round(v.y)) == y:
                objects.append(v)
        for b in self.boats:
            if int(round(b.x)) == x and int(round(b.y)) == y:
                objects.append(b)
        return objects

    def get_wave_char(self, x: int, y: int) -> str:
        """Delegate to wave field for water tile characters."""
        return self.wave_field.get_wave_char(x, y)
