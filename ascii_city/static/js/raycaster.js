/**
 * ascii-city: DDA Raycaster Engine
 *
 * Wolfenstein-style raycasting with ASCII texture mapping.
 * Runs at 60fps in the browser, rendering to a <pre> element.
 *
 * Features:
 *   - DDA ray traversal for wall hits
 *   - Perpendicular distance (fisheye-corrected)
 *   - Texture-mapped walls (procedural ASCII textures)
 *   - Floor and ceiling rendering with distance shading
 *   - Variable building heights (multi-floor buildings appear taller)
 *   - Different textures per building (concrete, glass, brick, stone, wood)
 *   - Side shading (N/S walls darker than E/W)
 *   - Sprite rendering for landmarks (named building labels)
 */

const FOV = Math.PI / 3;        // 60° field of view
const MAX_DIST = 30;            // max ray distance in grid cells
const MOVE_SPEED = 4.0;         // grid cells per second
const ROT_SPEED = 2.5;          // radians per second
const WALL_SCALE = 2.5;         // height multiplier for wall rendering

// Tile codes (must match osm_parser.py)
const T_ROAD = 0;
const T_BUILDING = 1;
const T_WATER = 2;
const T_PARK = 3;
const T_FOOTWAY = 4;
const T_PARKING = 5;
const T_PLAZA = 6;
const T_EMPTY = 9;

// Walkable tiles
const WALKABLE = new Set([T_ROAD, T_FOOTWAY, T_PARKING, T_PLAZA, T_PARK, T_EMPTY]);


class Raycaster {
    /**
     * @param {object} world - parsed world JSON from the server
     * @param {int} viewW - viewport width in characters
     * @param {int} viewH - viewport height in characters
     */
    constructor(world, viewW = 120, viewH = 60) {
        this.world = world;
        this.grid = world.grid;
        this.gridW = world.metadata.grid_w;
        this.gridH = world.metadata.grid_h;
        this.buildings = world.buildings;
        this.viewW = viewW;
        this.viewH = viewH;
        this.maxDist = MAX_DIST;

        // Build building lookup: grid[y][x] → building object
        this.buildingMap = this._buildBuildingMap();

        // Player state
        const start = world.player_start;
        this.px = start.x;
        this.py = start.y;
        this.angle = start.angle || 0;

        // Input state
        this.keys = {};
        this.mouseDX = 0;

        // Frame timing
        this.lastTime = 0;
        this.fps = 0;
        this.frameCount = 0;
        this.fpsTimer = 0;

        // Current building (for name display)
        this.currentBuildingName = null;
        this.nearbyBuildingName = null;

        // Bind methods
        this.render = this.render.bind(this);
        this.update = this.update.bind(this);
    }

    _buildBuildingMap() {
        // Map grid cells to building objects for texture lookup
        const map = {};
        for (const b of this.buildings) {
            for (let y = b.y; y < b.y + b.h; y++) {
                for (let x = b.x; x < b.x + b.w; x++) {
                    if (y >= 0 && y < this.gridH && x >= 0 && x < this.gridW) {
                        const key = y * this.gridW + x;
                        // Only set if this cell is actually a building tile
                        if (this.grid[y][x] === T_BUILDING) {
                            map[key] = b;
                        }
                    }
                }
            }
        }
        return map;
    }

    _getBuildingAt(x, y) {
        return this.buildingMap[y * this.gridW + x];
    }

    isWalkable(x, y) {
        const ix = Math.floor(x);
        const iy = Math.floor(y);
        if (ix < 0 || ix >= this.gridW || iy < 0 || iy >= this.gridH) return false;
        return WALKABLE.has(this.grid[iy][ix]);
    }

    /**
     * Main update loop — called every frame with dt in seconds.
     */
    update(dt) {
        // Rotation
        if (this.keys['ArrowLeft'] || this.keys['a']) {
            this.angle -= ROT_SPEED * dt;
        }
        if (this.keys['ArrowRight'] || this.keys['d']) {
            this.angle += ROT_SPEED * dt;
        }
        // Also support Q/E for rotation
        if (this.keys['q']) {
            this.angle -= ROT_SPEED * dt;
        }
        if (this.keys['e']) {
            this.angle += ROT_SPEED * dt;
        }

        // Mouse look
        if (this.mouseDX !== 0) {
            this.angle += this.mouseDX * 0.003;
            this.mouseDX = 0;
        }

        // Movement
        let dx = 0, dy = 0;
        if (this.keys['w'] || this.keys['ArrowUp']) {
            dx += Math.cos(this.angle) * MOVE_SPEED * dt;
            dy += Math.sin(this.angle) * MOVE_SPEED * dt;
        }
        if (this.keys['s'] || this.keys['ArrowDown']) {
            dx -= Math.cos(this.angle) * MOVE_SPEED * dt;
            dy -= Math.sin(this.angle) * MOVE_SPEED * dt;
        }
        // Strafe with A/D is rotation above; use Z/X or comma/period for strafe
        if (this.keys['x']) {
            dx += Math.cos(this.angle + Math.PI / 2) * MOVE_SPEED * dt;
            dy += Math.sin(this.angle + Math.PI / 2) * MOVE_SPEED * dt;
        }
        if (this.keys['z']) {
            dx += Math.cos(this.angle - Math.PI / 2) * MOVE_SPEED * dt;
            dy += Math.sin(this.angle - Math.PI / 2) * MOVE_SPEED * dt;
        }

        // Collision detection: try X and Y separately
        if (this.isWalkable(this.px + dx, this.py)) {
            this.px += dx;
        }
        if (this.isWalkable(this.px, this.py + dy)) {
            this.py += dy;
        }

        // Update nearby building name
        this._updateNearbyBuilding();

        // FPS tracking
        this.frameCount++;
        this.fpsTimer += dt;
        if (this.fpsTimer >= 1.0) {
            this.fps = this.frameCount;
            this.frameCount = 0;
            this.fpsTimer = 0;
        }
    }

    _updateNearbyBuilding() {
        // Check the tile directly in front of the player
        const fx = this.px + Math.cos(this.angle) * 1.0;
        const fy = this.py + Math.sin(this.angle) * 1.0;
        const ix = Math.floor(fx);
        const iy = Math.floor(fy);
        const b = this._getBuildingAt(ix, iy);
        this.nearbyBuildingName = b ? b.name : null;
    }

    /**
     * Cast a single ray and return hit info.
     * @param {number} rayAngle - absolute ray angle
     * @returns {object} - {hit, x, y, side, perpDist, texX, building}
     */
    _castRay(rayAngle) {
        const dx = Math.cos(rayAngle);
        const dy = Math.sin(rayAngle);

        // DDA setup
        let mapX = Math.floor(this.px);
        let mapY = Math.floor(this.py);

        // Guard against division by zero
        const deltaX = dx === 0 ? 1e30 : Math.abs(1 / dx);
        const deltaY = dy === 0 ? 1e30 : Math.abs(1 / dy);

        let stepX, stepY, sideDistX, sideDistY;

        if (dx < 0) {
            stepX = -1;
            sideDistX = (this.px - mapX) * deltaX;
        } else {
            stepX = 1;
            sideDistX = (mapX + 1 - this.px) * deltaX;
        }
        if (dy < 0) {
            stepY = -1;
            sideDistY = (this.py - mapY) * deltaY;
        } else {
            stepY = 1;
            sideDistY = (mapY + 1 - this.py) * deltaY;
        }

        let hit = 0;
        let side = 0;
        let dist = 0;

        while (hit === 0 && dist < this.maxDist) {
            if (sideDistX < sideDistY) {
                sideDistX += deltaX;
                mapX += stepX;
                side = 0;
            } else {
                sideDistY += deltaY;
                mapY += stepY;
                side = 1;
            }

            if (mapX < 0 || mapX >= this.gridW || mapY < 0 || mapY >= this.gridH) {
                hit = 2;  // out of bounds
                break;
            }

            const tile = this.grid[mapY][mapX];
            if (tile === T_BUILDING || tile === T_WATER) {
                hit = 1;
            }
            dist = side === 0
                ? (sideDistX - deltaX)
                : (sideDistY - deltaY);
        }

        if (hit === 0 || hit === 2) {
            return { hit: false, perpDist: this.maxDist, side, mapX, mapY };
        }

        // Perpendicular distance (fisheye correction)
        const perpDist = side === 0
            ? (mapX - this.px + (1 - stepX) / 2) / dx
            : (mapY - this.py + (1 - stepY) / 2) / dy;

        // Texture X coordinate: where on the wall the ray hit
        let wallX;
        if (side === 0) {
            wallX = this.py + perpDist * dy;
        } else {
            wallX = this.px + perpDist * dx;
        }
        wallX -= Math.floor(wallX);

        // Flip texture for certain sides
        if (side === 0 && dx > 0) wallX = 1 - wallX;
        if (side === 1 && dy < 0) wallX = 1 - wallX;

        const texX = Math.floor(wallX * 16);  // 16-texel wide textures

        // Get building at hit location for texture
        const building = this._getBuildingAt(mapX, mapY);
        const tile = this.grid[mapY][mapX];
        let textureName = 'concrete';
        let floors = 3;

        if (tile === T_WATER) {
            textureName = 'hedge';
            floors = 1;
        } else if (building) {
            textureName = building.texture || 'concrete';
            floors = building.floors || 3;
        }

        return {
            hit: true,
            perpDist: Math.max(0.1, perpDist),
            side,
            mapX,
            mapY,
            texX,
            textureName,
            floors,
            building,
        };
    }

    /**
     * Render the full frame as an array of strings.
     * @returns {string[]} - array of viewH strings, each viewW chars long
     */
    render() {
        const W = this.viewW;
        const H = this.viewH;
        const halfH = H / 2;
        const cosA = Math.cos(this.angle);
        const sinA = Math.sin(this.angle);

        // Pre-allocate columns
        const columns = new Array(W);

        for (let col = 0; col < W; col++) {
            // Ray angle: spread across FOV
            const cameraX = (2 * col / W) - 1;  // -1 to 1
            const rayAngle = this.angle + Math.atan(cameraX * Math.tan(FOV / 2));

            const ray = this._castRay(rayAngle);

            const colChars = new Array(H);

            if (!ray.hit) {
                // No hit: all sky/floor
                for (let row = 0; row < H; row++) {
                    colChars[row] = row < halfH ? this._skyChar(col, row) : this._floorChar(col, row, ray.perpDist);
                }
                columns[col] = colChars;
                continue;
            }

            const dist = ray.perpDist;
            const shade = this._shadeFactor(dist, ray.side);

            // Wall height: taller buildings = taller walls
            const baseHeight = ray.floors * WALL_SCALE;
            const wallHeight = Math.min(H, Math.floor((baseHeight * H / (dist * 3))));
            const wallTop = Math.floor(halfH - wallHeight / 2);

            // Texture sampling
            for (let row = 0; row < H; row++) {
                if (row < wallTop) {
                    // Sky / ceiling
                    colChars[row] = this._skyChar(col, row);
                } else if (row < wallTop + wallHeight) {
                    // Wall: sample texture
                    const texY = Math.floor((row - wallTop) * 16 / wallHeight);
                    let ch = sampleTexture(ray.textureName, ray.texX, texY, ray.floors);
                    ch = applyShade(ch, shade);
                    colChars[row] = ch;
                } else {
                    // Floor
                    colChars[row] = this._floorChar(col, row, dist);
                }
            }

            columns[col] = colChars;
        }

        // Transpose columns → rows
        const lines = new Array(H);
        for (let row = 0; row < H; row++) {
            const buf = new Array(W);
            for (let col = 0; col < W; col++) {
                buf[col] = columns[col][row];
            }
            lines[row] = buf.join('');
        }

        return lines;
    }

    _skyChar(col, row) {
        // Sky: dark with occasional stars
        const hash = (col * 37 + row * 53) % 97;
        if (hash < 3) return '·';
        if (hash < 5) return '∙';
        return ' ';
    }

    _floorChar(col, row, dist) {
        // Floor: distance-based shading
        const halfH = this.viewH / 2;
        const floorDist = (halfH / Math.max(1, row - halfH + 1)) * 0.5;
        const shade = Math.max(0.1, 1.0 - floorDist / 15);

        // Subtle floor pattern
        const hash = (col * 7 + row * 11) % 5;
        if (shade > 0.6) {
            if (hash === 0) return '░';
            return '·';
        }
        if (shade > 0.3) {
            if (hash === 0) return '·';
            return ' ';
        }
        return ' ';
    }

    _shadeFactor(dist, side) {
        let s = 1.0 - (dist / this.maxDist);
        if (s < 0.1) s = 0.1;
        if (side === 1) s *= 0.65;
        return s;
    }

    /**
     * Get the minimap as an array of strings.
     * @param {int} size - minimap size in characters
     * @returns {string[]} - minimap lines
     */
    renderMinimap(size = 24) {
        const lines = [];
        const scale = size / Math.max(this.gridW, this.gridH);
        const px = Math.floor(this.px * scale);
        const py = Math.floor(this.py * scale);

        for (let row = 0; row < size; row++) {
            const buf = [];
            for (let col = 0; col < size; col++) {
                const gx = Math.floor(col / scale);
                const gy = Math.floor(row / scale);
                if (gx < 0 || gx >= this.gridW || gy < 0 || gy >= this.gridH) {
                    buf.push(' ');
                    continue;
                }

                if (col === px && row === py) {
                    buf.push('@');
                    continue;
                }

                const tile = this.grid[gy][gx];
                switch (tile) {
                    case T_ROAD: buf.push('·'); break;
                    case T_BUILDING: buf.push('█'); break;
                    case T_WATER: buf.push('≈'); break;
                    case T_PARK: buf.push('♣'); break;
                    case T_FOOTWAY: buf.push('⋅'); break;
                    case T_PARKING: buf.push('▒'); break;
                    case T_PLAZA: buf.push('░'); break;
                    default: buf.push(' '); break;
                }
            }
            lines.push(buf.join(''));
        }

        // Draw direction indicator
        const dirX = Math.round(px + Math.cos(this.angle) * 3);
        const dirY = Math.round(py + Math.sin(this.angle) * 3)
        if (dirY >= 0 && dirY < size && dirX >= 0 && dirX < size) {
            const line = lines[dirY];
            lines[dirY] = line.substring(0, dirX) + '+' + line.substring(dirX + 1);
        }

        return lines;
    }
}

// Export
if (typeof module !== 'undefined' && module.exports) {
    module.exports = { Raycaster, FOV, MAX_DIST, MOVE_SPEED, ROT_SPEED };
}