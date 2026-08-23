/**
 * ascii-city: Game Loop & Input System
 *
 * Manages the requestAnimationFrame loop, keyboard/mouse input,
 * minimap toggle, HUD updates, and coordinates the raycaster.
 */

class Game {
    constructor(raycaster, viewEl, hudEl, minimapEl, helpEl) {
        this.rc = raycaster;
        this.viewEl = viewEl;
        this.hudEl = hudEl;
        this.minimapEl = minimapEl;
        this.helpEl = helpEl;

        this.running = false;
        this.showMinimap = false;
        this.showHelp = false;
        this.lastTime = 0;

        // Bind
        this._loop = this._loop.bind(this);
        this._onKeyDown = this._onKeyDown.bind(this);
        this._onKeyUp = this._onKeyUp.bind(this);
        this._onMouseMove = this._onMouseMove.bind(this);
        this._onTouchStart = this._onTouchStart.bind(this);
        this._onTouchMove = this._onTouchMove.bind(this);
        this._onTouchEnd = this._onTouchEnd.bind(this);
    }

    start() {
        if (this.running) return;
        this.running = true;
        this.lastTime = performance.now();

        // Input listeners
        document.addEventListener('keydown', this._onKeyDown);
        document.addEventListener('keyup', this._onKeyUp);
        document.addEventListener('mousemove', this._onMouseMove);

        // Touch listeners for mobile
        const view = this.viewEl;
        view.addEventListener('touchstart', this._onTouchStart, { passive: false });
        view.addEventListener('touchmove', this._onTouchMove, { passive: false });
        view.addEventListener('touchend', this._onTouchEnd, { passive: false });

        // Click to lock pointer (for mouse look)
        view.addEventListener('click', () => {
            view.requestPointerLock = view.requestPointerLock || view.mozRequestPointerLock;
            if (view.requestPointerLock) view.requestPointerLock();
        });

        this._loop();
    }

    stop() {
        this.running = false;
        document.removeEventListener('keydown', this._onKeyDown);
        document.removeEventListener('keyup', this._onKeyUp);
        document.removeEventListener('mousemove', this._onMouseMove);
    }

    _loop() {
        if (!this.running) return;

        const now = performance.now();
        const dt = Math.min(0.05, (now - this.lastTime) / 1000);
        this.lastTime = now;

        // Update player position
        this.rc.update(dt);

        // Render frame
        const lines = this.rc.render();
        this.viewEl.textContent = lines.join('\n');

        // Update HUD
        this._updateHUD();

        // Update minimap if visible
        if (this.showMinimap) {
            const mmLines = this.rc.renderMinimap(24);
            this.minimapEl.textContent = mmLines.join('\n');
        }

        requestAnimationFrame(this._loop);
    }

    _updateHUD() {
        const x = this.rc.px.toFixed(1);
        const y = this.rc.py.toFixed(1);
        const deg = ((this.rc.angle * 180 / Math.PI) % 360 + 360) % 360;
        const heading = this._compassHeading(deg);
        const fps = this.rc.fps;
        const building = this.rc.nearbyBuildingName
            ? ` | 🏢 ${this.rc.nearbyBuildingName}`
            : '';

        this.hudEl.textContent = `x:${x} y:${y} | ${heading} (${deg.toFixed(0)}°) | ${fps}fps${building}`;
    }

    _compassHeading(deg) {
        const dirs = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'];
        return dirs[Math.round(deg / 45) % 8];
    }

    _onKeyDown(e) {
        const key = e.key;
        this.rc.keys[key] = true;

        // Toggle keys
        if (key === 'm' || key === 'M') {
            this.showMinimap = !this.showMinimap;
            this.minimapEl.style.display = this.showMinimap ? 'block' : 'none';
            e.preventDefault();
        }
        if (key === '/' || key === '?') {
            this.showHelp = !this.showHelp;
            this.helpEl.style.display = this.showHelp ? 'flex' : 'none';
            e.preventDefault();
        }
        // Prevent default for game keys
        if (['w', 'a', 's', 'd', 'q', 'e', 'z', 'x',
             'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', ' '].includes(key)) {
            e.preventDefault();
        }
    }

    _onKeyUp(e) {
        this.rc.keys[e.key] = false;
    }

    _onMouseMove(e) {
        // Only use mouse look when pointer is locked
        if (document.pointerLockElement || document.mozPointerLockElement) {
            this.rc.mouseDX += e.movementX || 0;
        }
    }

    // --- Touch controls for mobile ---

    _onTouchStart(e) {
        e.preventDefault();
        this._touchStartX = e.touches[0].clientX;
        this._touchStartY = e.touches[0].clientY;
        this._touchPrevX = this._touchStartX;
        this._touchPrevY = this._touchStartY;
    }

    _onTouchMove(e) {
        e.preventDefault();
        if (!this._touchPrevX) return;
        const tx = e.touches[0].clientX;
        const ty = e.touches[0].clientY;
        const dx = tx - this._touchPrevX;
        const dy = ty - this._touchPrevY;

        // Horizontal drag = rotate
        this.rc.mouseDX += dx;

        // Vertical drag = move forward/back
        if (dy < -5) this.rc.keys['w'] = true;
        else if (dy > 5) this.rc.keys['s'] = true;
        else { this.rc.keys['w'] = false; this.rc.keys['s'] = false; }

        this._touchPrevX = tx;
        this._touchPrevY = ty;
    }

    _onTouchEnd(e) {
        e.preventDefault();
        this._touchPrevX = null;
        this.rc.keys['w'] = false;
        this.rc.keys['s'] = false;
    }
}

// Export
if (typeof module !== 'undefined' && module.exports) {
    module.exports = { Game };
}