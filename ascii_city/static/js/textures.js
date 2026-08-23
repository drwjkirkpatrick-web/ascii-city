/**
 * ascii-city: ASCII Texture System
 *
 * Procedural wall textures rendered as character grids.
 * Each texture is a 2D array of characters, sampled by the raycaster.
 * Textures are tiled: texCoord % texSize maps UV to the texture grid.
 *
 * Texture types:
 *   concrete — brutalist concrete with window rows
 *   glass    — curtain-wall glass with reflections
 *   brick    — running bond brick pattern
 *   stone    — cut stone blocks with mortar lines
 *   wood     — timber cladding with vertical boards
 *   hedge    — garden hedge (for low barriers)
 */

// --- Texture character palettes ---

// Each texture is a function(x, y, floors) -> char
// x, y are integer texel coordinates. floors is the building height in floors.
// The raycaster samples these at (texX, texY) where texX comes from the wall
// hit position and texY comes from the vertical screen position.

const TEX_SIZE = 16; // texture tile size in texels

// Shading characters by brightness (0=darkest, 9=brightest)
const SHADE_CHARS = [
    ' ',  // 0 - pure black (not used for walls)
    '·',  // 1 - barely visible
    '∙',  // 2
    '∘',  // 3
    '◦',  // 4
    '○',  // 5
    '◉',  // 6
    '◈',  // 7
    '◆',  // 8
    '█',  // 9 - brightest
];

// Structure characters — these form the actual wall patterns
const WALL_CHARS = {
    solid:    '█',
    dim:      '▓',
    medium:   '▒',
    light:    '░',
    dot:      '·',
    space:    ' ',
    pipe:     '│',
    dash:     '─',
    plus:     '┼',
    corner:   '◆',
    window:   '▢',
    window_b: '▣',
    door:     '▮',
    glass:    '◇',
    glass_b:  '◈',
    mortar:   '·',
    brick_d:  '▚',
    brick_l:  '▞',
    stone_d:  '▚',
    stone_l:  '▞',
    wood_d:   '▚',
    wood_l:   '▞',
    hedge:    '♣',
    hedge_d:  '♠',
    hedge_l:  '♧',
};

/**
 * Concrete texture: brutalist building with horizontal window bands.
 * Windows appear on every 3rd row, with dark concrete between.
 */
function texConcrete(x, y, floors) {
    const rowInTile = y % TEX_SIZE;
    const colInTile = x % TEX_SIZE;

    // Window band: rows 3-4 and 9-10 have windows
    const isWindowRow = (rowInTile === 3 || rowInTile === 4 || rowInTile === 9 || rowInTile === 10);
    // Window columns: skip column 0 and 8 (pillars)
    const isWindowCol = !(colInTile === 0 || colInTile === 8 || colInTile === 15);

    if (isWindowRow && isWindowCol) {
        // Glass windows with some lit/unlit variation
        const lit = ((x * 7 + y * 3) % 11) < 4;
        return lit ? WALL_CHARS.glass_b : WALL_CHARS.glass;
    }

    // Horizontal seam between floors
    if (rowInTile === 0 || rowInTile === 7) {
        return WALL_CHARS.dash;
    }

    // Vertical pillar
    if (colInTile === 0 || colInTile === 15) {
        return WALL_CHARS.solid;
    }

    // Concrete surface — subtle texture
    const noise = (x * 13 + y * 7) % 5;
    if (noise === 0) return WALL_CHARS.medium;
    if (noise === 1) return WALL_CHARS.dim;
    return WALL_CHARS.solid;
}

/**
 * Glass texture: curtain wall with horizontal mullions and reflective panels.
 */
function texGlass(x, y, floors) {
    const rowInTile = y % TEX_SIZE;
    const colInTile = x % TEX_SIZE;

    // Mullion lines every 4 columns
    if (colInTile % 4 === 0) {
        return WALL_CHARS.pipe;
    }

    // Horizontal spandrel every 5 rows
    if (rowInTile % 5 === 0) {
        return WALL_CHARS.dash;
    }

    // Glass panels — reflective with variation
    const panelIdx = Math.floor(colInTile / 4) + Math.floor(rowInTile / 5);
    const reflect = (panelIdx * 17 + x * 3) % 7;

    if (reflect < 2) return WALL_CHARS.glass;      // dark reflection
    if (reflect < 4) return WALL_CHARS.glass_b;     // bright reflection
    if (reflect < 5) return WALL_CHARS.light;       // sky reflection
    if (reflect < 6) return '▒';                    // mid reflection
    return WALL_CHARS.solid;                        // frame
}

/**
 * Brick texture: running bond with mortar joints.
 */
function texBrick(x, y, floors) {
    const rowInTile = y % TEX_SIZE;
    const colInTile = x % TEX_SIZE;

    // Brick height = 2 texels, mortar joint at every 2nd row start
    const brickRow = Math.floor(rowInTile / 2);
    const isMortarRow = (rowInTile % 2 === 1);

    // Offset every other row (running bond)
    const offset = (brickRow % 2) * 4;
    const brickCol = (colInTile + offset) % 8;

    if (isMortarRow) {
        return WALL_CHARS.mortar;  // mortar joint
    }

    // Vertical mortar joint every 8 texels
    if (brickCol === 0) {
        return WALL_CHARS.mortar;
    }

    // Brick body with color variation
    const variation = (brickRow * 31 + Math.floor(colInTile / 8)) % 4;
    if (variation === 0) return WALL_CHARS.brick_d;
    if (variation === 1) return WALL_CHARS.solid;
    if (variation === 2) return WALL_CHARS.brick_l;
    return WALL_CHARS.dim;
}

/**
 * Stone texture: cut ashlar blocks with wide mortar joints.
 */
function texStone(x, y, floors) {
    const rowInTile = y % TEX_SIZE;
    const colInTile = x % TEX_SIZE;

    // Stone blocks: 4 tall, variable width
    const blockRow = Math.floor(rowInTile / 4);
    const isJointRow = (rowInTile % 4 === 0);

    // Variable block widths: 5, 7, 6, 4 pattern
    const blockWidths = [5, 7, 6, 4];
    const offset = (blockRow % 2) * 3;
    let acc = offset;
    let blockIdx = 0;
    let col = colInTile;
    while (col >= acc + blockWidths[blockIdx % 4]) {
        acc += blockWidths[blockIdx % 4];
        blockIdx++;
    }
    const isJointCol = (col === acc);

    if (isJointRow || isJointCol) {
        return WALL_CHARS.mortar;
    }

    // Stone surface
    const noise = (x * 11 + y * 5 + blockRow * 3) % 6;
    if (noise === 0) return WALL_CHARS.stone_d;
    if (noise === 1) return WALL_CHARS.light;
    if (noise === 2) return WALL_CHARS.solid;
    return WALL_CHARS.stone_l;
}

/**
 * Wood texture: vertical timber boards with occasional knot.
 */
function texWood(x, y, floors) {
    const colInTile = x % TEX_SIZE;
    const rowInTile = y % TEX_SIZE;

    // Board width = 3 texels
    const boardCol = colInTile % 3;

    // Board gap
    if (boardCol === 0) {
        return WALL_CHARS.pipe;
    }

    // Wood grain
    const grain = (y * 3 + colInTile * 7) % 4;
    if (grain === 0) return WALL_CHARS.wood_d;
    if (grain === 1) return WALL_CHARS.solid;

    // Occasional knot
    if ((x % 9 === 4) && (y % 11 === 5)) {
        return '◉';
    }

    return WALL_CHARS.wood_l;
}

/**
 * Hedge texture: dense foliage for low garden barriers.
 */
function texHedge(x, y, floors) {
    const noise = (x * 17 + y * 11) % 7;
    if (noise === 0) return WALL_CHARS.hedge_d;
    if (noise === 1) return WALL_CHARS.hedge;
    if (noise === 2) return WALL_CHARS.hedge_l;
    if (noise === 3) return '♠';
    if (noise === 4) return '♣';
    return '♧';
}

/**
 * Door texture: entrance door at ground level.
 */
function texDoor(x, y, floors) {
    const colInTile = x % TEX_SIZE;
    const rowInTile = y % TEX_SIZE;

    // Door frame
    if (colInTile === 0 || colInTile === 15) {
        return WALL_CHARS.pipe;
    }
    if (rowInTile === 0) {
        return WALL_CHARS.dash;
    }

    // Door panels
    if (rowInTile === 5 || rowInTile === 10) {
        return WALL_CHARS.dash;
    }
    if (colInTile === 7 || colInTile === 8) {
        return WALL_CHARS.pipe;
    }

    // Door handle area
    if (colInTile === 5 && rowInTile === 8) {
        return '◉';
    }

    return WALL_CHARS.dim;
}

// --- Texture registry ---

const TEXTURES = {
    concrete: texConcrete,
    glass:    texGlass,
    brick:    texBrick,
    stone:    texStone,
    wood:     texWood,
    hedge:    texHedge,
    door:     texDoor,
};

/**
 * Sample a texture at the given coordinates.
 * @param {string} texName - texture type name
 * @param {number} texX - horizontal texel coordinate (0..TEX_SIZE-1)
 * @param {number} texY - vertical texel coordinate
 * @param {number} floors - building height in floors (for variation)
 * @returns {string} - single character
 */
function sampleTexture(texName, texX, texY, floors) {
    const fn = TEXTURES[texName] || TEXTURES.concrete;
    const c = fn(texX | 0, texY | 0, floors || 3);
    return c;
}

/**
 * Get distance shading factor (0.0 = dark, 1.0 = full bright).
 * Applies both distance fade and side shading.
 */
function shadeDistance(perpDist, side, maxDist) {
    let shade = 1.0 - (perpDist / maxDist);
    if (shade < 0.08) shade = 0.08;
    if (side === 1) shade *= 0.65;  // y-faces darker
    return shade;
}

/**
 * Apply shading to a character by replacing it with a dimmer variant.
 */
function applyShade(ch, shade) {
    if (shade > 0.7) return ch;  // full bright

    // Map character to dimmer alternatives
    const dimMap = {
        '█': shade > 0.4 ? '▓' : '▒',
        '▓': shade > 0.4 ? '▒' : '░',
        '▒': shade > 0.4 ? '░' : '·',
        '░': '·',
        '◆': shade > 0.4 ? '◈' : '◇',
        '◈': '◇',
        '◉': '○',
        '▢': '□',
        '▣': '▢',
        '▮': '¦',
        '│': shade > 0.4 ? '┊' : '·',
        '─': shade > 0.4 ? '┄' : '·',
        '■': shade > 0.4 ? '□' : '·',
    };

    if (dimMap[ch]) return dimMap[ch];

    // For other chars, just return dot if very dark
    if (shade < 0.2) return '·';
    return ch;
}

// Tile type → texture name mapping (for non-building tiles rendered as walls)
const TILE_TEXTURES = {
    1: 'concrete',  // T_BUILDING (default, overridden by building data)
    2: 'hedge',     // T_WATER (low barrier when viewed as wall)
};

// Export for use in other modules
if (typeof module !== 'undefined' && module.exports) {
    module.exports = {
        TEX_SIZE, sampleTexture, shadeDistance, applyShade,
        TEXTURES, TILE_TEXTURES, SHADE_CHARS, WALL_CHARS,
    };
}