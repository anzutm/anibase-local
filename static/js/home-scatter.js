/* Home Poster Scatter Gallery: Organic 3-layer 3D depth, seeded scatter, spring & lerp parallax physics. */
document.addEventListener('DOMContentLoaded', () => {
    const STORAGE_KEY = 'anibase_home_gallery_mode';
    const VALID_MODES = new Set(['scatter', 'grid', 'list']);

    const collectionGrid = document.getElementById('animeCollectionGrid');
    const stage = document.getElementById('homeScatterStage');
    const spotlightEl = document.getElementById('homeScatterSpotlight');
    const listEl = document.getElementById('homeScatterList');
    const switcherEl = document.getElementById('homeViewSwitcher');
    const switcherIndicator = document.getElementById('homeViewIndicator');
    const switcherBtns = [...document.querySelectorAll('.home-view-btn[data-home-view]')];
    const counterEl = document.getElementById('homeScatterCounter');
    const pageEl = document.getElementById('homeScatterPage');
    const prevBtn = document.getElementById('homeScatterPrev');
    const nextBtn = document.getElementById('homeScatterNext');
    const shuffleBtn = document.getElementById('homeScatterShuffle');
    const scatterControlsGroup = document.getElementById('homeScatterControlsGroup');
    const dockAnchor = document.getElementById('homeDockAnchor');
    const collectionSection = document.getElementById('homeCollectionSection');
    const posterFallback = listEl?.dataset.posterFallback || '';

    if (!collectionGrid || !stage || !listEl || !switcherBtns.length) return;

    const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
    const finePointer = matchMedia('(hover: hover) and (pointer: fine)');
    const easePower1Out = t => 1 - Math.pow(1 - t, 2);
    const easePower4Out = t => 1 - Math.pow(1 - t, 4);
    const easePower3InOut = t => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);

    // Deterministic seeded PRNG for stable organic scatter composition on render
    function createSeededRng(seed) {
        let a = seed >>> 0;
        return () => {
            a |= 0;
            a = (a + 0x6D2B79F5) | 0;
            let t = Math.imul(a ^ (a >>> 15), 1 | a);
            t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
            return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
        };
    }

    function shuffleSeeded(source, rand) {
        const arr = [...source];
        for (let i = arr.length - 1; i > 0; i--) {
            const j = Math.floor(rand() * (i + 1));
            [arr[i], arr[j]] = [arr[j], arr[i]];
        }
        return arr;
    }

    const DEPTH_CONFIG = {
        fg: { scaleMin: 1.0, scaleMax: 1.04, rotMax: 3.2, mouseFactor: -24, scrollFactor: -36, opacity: 1.0 },
        mg: { scaleMin: 0.88, scaleMax: 0.93, rotMax: 5.0, mouseFactor: -13, scrollFactor: -18, opacity: 0.96 },
        bg: { scaleMin: 0.78, scaleMax: 0.84, rotMax: 5.0, mouseFactor: -5, scrollFactor: -5, opacity: 0.88 },
    };
    const DEPTH_SLOTS = ['fg', 'mg', 'bg', 'fg', 'mg', 'mg', 'fg', 'bg', 'mg', 'fg', 'bg', 'mg'];

    function depthTargetOpacity(depth, mode = currentMode) {
        if (mode !== 'scatter') return 1;
        return (DEPTH_CONFIG[depth] || DEPTH_CONFIG.mg).opacity;
    }

    const cardStates = new WeakMap();
    const activeTweens = [];

    function ensureState(el) {
        let s = cardStates.get(el);
        if (!s) {
            s = {
                x: 0,
                y: 0,
                sx: 0,
                sy: 0,
                vx: 0,
                vy: 0,
                rot: 0,
                opacity: 1,
                depth: 'mg',
                scale: 1,
                fresh: true,
                settled: false,
            };
            cardStates.set(el, s);
        }
        return s;
    }

    function applyVisual(el, leanDeg = 0) {
        const s = ensureState(el);
        el.style.setProperty('--scatter-x', `${s.sx.toFixed(2)}px`);
        el.style.setProperty('--scatter-y', `${s.sy.toFixed(2)}px`);
        el.style.setProperty('--scatter-rot', `${(s.rot + leanDeg).toFixed(2)}deg`);
        el.style.setProperty('--depth-scale', s.scale.toFixed(3));
        el.style.opacity = String(Number(s.opacity.toFixed(3)));
    }

    function setInstant(el, props) {
        const s = ensureState(el);
        if (props.x !== undefined) {
            s.x = props.x;
            s.sx = props.x;
            s.vx = 0;
        }
        if (props.y !== undefined) {
            s.y = props.y;
            s.sy = props.y;
            s.vy = 0;
        }
        if (props.rot !== undefined) s.rot = props.rot;
        if (props.opacity !== undefined) s.opacity = props.opacity;
        if (props.scale !== undefined) s.scale = props.scale;
        if (props.depth !== undefined) {
            s.depth = props.depth;
            el.dataset.depth = props.depth;
        }
        s.fresh = false;
        s.settled = true;
        applyVisual(el, 0);
    }

    function killTweensOf(targets) {
        const set = new Set(targets);
        for (let i = activeTweens.length - 1; i >= 0; i--) {
            if (set.has(activeTweens[i].el)) {
                activeTweens.splice(i, 1);
            }
        }
    }

    function tweenTo(el, props, { duration = 0.9, delay = 0, ease = easePower3InOut, onComplete } = {}) {
        const s = ensureState(el);
        const startTime = performance.now() + delay * 1000;
        const durationMs = Math.max(16, duration * 1000);
        const keys = Object.keys(props);
        for (let i = activeTweens.length - 1; i >= 0; i--) {
            const tw = activeTweens[i];
            if (tw.el === el) {
                keys.forEach(k => delete tw.to[k]);
                if (Object.keys(tw.to).length === 0) activeTweens.splice(i, 1);
            }
        }
        const from = {};
        const to = {};
        keys.forEach(k => {
            from[k] = s[k];
            to[k] = props[k];
        });
        activeTweens.push({
            el,
            from,
            to,
            captured: delay <= 0,
            startTime,
            durationMs,
            ease,
            onComplete,
        });
    }

    function stepTweens(now) {
        let running = false;
        for (let i = activeTweens.length - 1; i >= 0; i--) {
            const tw = activeTweens[i];
            if (now < tw.startTime) {
                running = true;
                continue;
            }
            const s = ensureState(tw.el);
            if (!tw.captured) {
                Object.keys(tw.to).forEach(k => {
                    tw.from[k] = s[k];
                });
                tw.captured = true;
            }
            const p = Math.min(1, (now - tw.startTime) / tw.durationMs);
            const eased = tw.ease(p);
            Object.keys(tw.to).forEach(k => {
                s[k] = tw.from[k] + (tw.to[k] - tw.from[k]) * eased;
            });
            s.settled = false;
            if (p >= 1) {
                const cb = tw.onComplete;
                activeTweens.splice(i, 1);
                if (cb) cb();
            } else {
                running = true;
            }
        }
        return running;
    }

    // Damped spring chasing target coordinates for weighty kinetic poster motion
    const K = 150;
    const C = 2 * Math.sqrt(K) * 0.68;

    let engineRaf = null;
    let lastTick = 0;
    let visible = false;
    let activeEntries = [];
    let busy = false;
    let busyTimer = null;

    function stepSprings(dt) {
        if (currentMode === 'list') return false;
        let moving = false;
        activeEntries.forEach(el => {
            const s = ensureState(el);
            if (s.settled) return;
            if (reducedMotion.matches || s.fresh || Math.hypot(s.x - s.sx, s.y - s.sy) > 1400) {
                s.sx = s.x;
                s.sy = s.y;
                s.vx = 0;
                s.vy = 0;
                s.fresh = false;
                s.settled = true;
                applyVisual(el, 0);
                return;
            }
            const n = Math.ceil(dt / (1 / 240));
            const h = dt / n;
            for (let k = 0; k < n; k++) {
                s.vx += (K * (s.x - s.sx) - C * s.vx) * h;
                s.vy += (K * (s.y - s.sy) - C * s.vy) * h;
                s.sx += s.vx * h;
                s.sy += s.vy * h;
            }
            const dist = Math.abs(s.x - s.sx) + Math.abs(s.y - s.sy);
            const vel = Math.abs(s.vx) + Math.abs(s.vy);
            if (dist > 0.1 || vel > 0.8) {
                moving = true;
                const lean = Math.max(-4, Math.min(4, (s.x - s.sx) * 0.035));
                applyVisual(el, lean);
            } else {
                s.sx = s.x;
                s.sy = s.y;
                s.vx = 0;
                s.vy = 0;
                s.settled = true;
                applyVisual(el, 0);
            }
        });
        return moving;
    }

    function runEngine(now) {
        engineRaf = null;
        if (stage.hidden || document.hidden) return;
        const dt = Math.min(1 / 20, Math.max(1 / 240, (now - lastTick) / 1000));
        lastTick = now;
        const tweening = stepTweens(now);
        const springing = stepSprings(dt);
        if (tweening || springing) {
            engineRaf = requestAnimationFrame(runEngine);
        }
    }

    function kickEngine() {
        if (engineRaf !== null || stage.hidden || document.hidden) return;
        lastTick = performance.now();
        engineRaf = requestAnimationFrame(runEngine);
    }

    // Smooth Mouse + Scroll Depth Parallax via rAF linear interpolation (lerp ~0.08)
    const MOUSE_LERP = 0.08;
    const SCROLL_LERP = 0.10;
    let parallaxRaf = null;
    let targetMouseX = 0;
    let targetMouseY = 0;
    let curMouseX = 0;
    let curMouseY = 0;
    let targetSpotX = 0;
    let targetSpotY = 0;
    let curSpotX = 0;
    let curSpotY = 0;
    let targetScrollDelta = 0;
    let curScrollDelta = 0;
    let pointerInside = false;

    function resetDepthParallax() {
        activeEntries.forEach(el => {
            el.style.setProperty('--parallax-x', '0px');
            el.style.setProperty('--parallax-y', '0px');
        });
        if (spotlightEl) spotlightEl.style.setProperty('--spot-opacity', '0');
    }

    function updateTargetScrollDelta() {
        if (stage.hidden || currentMode !== 'scatter') {
            targetScrollDelta = 0;
            return;
        }
        const rect = stage.getBoundingClientRect();
        const vh = Math.max(1, window.innerHeight);
        // Normalized -1..+1 as Scatter travels through viewport center
        const centerOffset = (rect.top + rect.height * 0.5 - vh * 0.5) / vh;
        targetScrollDelta = Math.max(-1, Math.min(1, centerOffset));
    }

    function stepDepthParallax() {
        parallaxRaf = null;
        if (stage.hidden || document.hidden || reducedMotion.matches || currentMode !== 'scatter') {
            resetDepthParallax();
            return;
        }

        curMouseX += (targetMouseX - curMouseX) * MOUSE_LERP;
        curMouseY += (targetMouseY - curMouseY) * MOUSE_LERP;
        curSpotX += (targetSpotX - curSpotX) * MOUSE_LERP;
        curSpotY += (targetSpotY - curSpotY) * MOUSE_LERP;
        curScrollDelta += (targetScrollDelta - curScrollDelta) * SCROLL_LERP;

        activeEntries.forEach(el => {
            const s = ensureState(el);
            const cfg = DEPTH_CONFIG[s.depth] || DEPTH_CONFIG.mg;
            const px = finePointer.matches ? curMouseX * cfg.mouseFactor : 0;
            const py = (finePointer.matches ? curMouseY * cfg.mouseFactor : 0) + curScrollDelta * cfg.scrollFactor;
            el.style.setProperty('--parallax-x', `${px.toFixed(2)}px`);
            el.style.setProperty('--parallax-y', `${py.toFixed(2)}px`);
        });

        if (spotlightEl && finePointer.matches) {
            spotlightEl.style.setProperty('--spot-x', `${curSpotX.toFixed(1)}px`);
            spotlightEl.style.setProperty('--spot-y', `${curSpotY.toFixed(1)}px`);
            spotlightEl.style.setProperty('--spot-opacity', pointerInside ? '1' : '0');
        }

        const stillMoving =
            Math.abs(targetMouseX - curMouseX) > 0.002 ||
            Math.abs(targetMouseY - curMouseY) > 0.002 ||
            Math.abs(targetScrollDelta - curScrollDelta) > 0.002 ||
            (pointerInside && (Math.abs(targetSpotX - curSpotX) > 0.5 || Math.abs(targetSpotY - curSpotY) > 0.5));

        if (stillMoving) {
            parallaxRaf = requestAnimationFrame(stepDepthParallax);
        }
    }

    function kickDepthParallax() {
        if (parallaxRaf !== null || stage.hidden || document.hidden || reducedMotion.matches || currentMode !== 'scatter') {
            return;
        }
        parallaxRaf = requestAnimationFrame(stepDepthParallax);
    }

    function readSavedMode() {
        try {
            const saved = localStorage.getItem(STORAGE_KEY);
            return VALID_MODES.has(saved) ? saved : 'scatter';
        } catch {
            return 'scatter';
        }
    }

    function saveMode(nextMode) {
        try {
            localStorage.setItem(STORAGE_KEY, nextMode);
        } catch {
            // Ignore private/restricted storage errors
        }
    }

    function parseEpisodeProgress(statusText, watchKind) {
        const match = String(statusText || '').match(/(\d+)\s*\/\s*(\d+)/);
        if (match) {
            const watchedEpisodes = Number(match[1]);
            const total = Number(match[2]);
            if (watchedEpisodes <= 0) {
                return { watchedEpisodes: 0, progressPercent: 0 };
            }
            if (total > 0) {
                return {
                    watchedEpisodes,
                    progressPercent: Math.max(0, Math.min(100, (watchedEpisodes / total) * 100)),
                };
            }
            return { watchedEpisodes, progressPercent: 35 };
        }
        if (watchKind === 'completed' || watchKind === 'up_to_date') {
            return { watchedEpisodes: 1, progressPercent: 100 };
        }
        return { watchedEpisodes: 0, progressPercent: 0 };
    }

    const cardItemCache = new WeakMap();

    function extractCardItem(card) {
        let cached = cardItemCache.get(card);
        if (cached) return cached;
        const link = card.querySelector('a');
        const img = card.querySelector('.poster');
        const titleEl = card.querySelector('.poster-overlay h3');
        const metaSpans = [...card.querySelectorAll('.poster-card-meta span')]
            .map(s => s.textContent.trim())
            .filter(Boolean);
        const watchEl = card.querySelector('.anime-watch-corner-badge');
        const watchStatus = watchEl?.querySelector('span')?.textContent.trim() || '';
        const watchKind = card.dataset.watchStatus || (
            watchEl?.classList.contains('is-complete') ? 'completed' :
            watchEl?.classList.contains('not-started') ? 'not_started' : 'watching'
        );
        const title = titleEl?.textContent.trim() || card.dataset.title || '';
        const { watchedEpisodes, progressPercent } = parseEpisodeProgress(watchStatus, watchKind);
        cached = {
            href: link?.getAttribute('href') || '#',
            title,
            meta: metaSpans.join(' \u00B7 ') || 'Anime',
            poster: img?.getAttribute('src') || '',
            watchStatus,
            watchKind,
            watchedEpisodes,
            progressPercent,
        };
        cardItemCache.set(card, cached);
        return cached;
    }

    function collectVisibleItems() {
        const cards = collectionGrid.querySelectorAll('.card');
        const result = [];
        for (let i = 0; i < cards.length; i++) {
            if (cards[i].style.display !== 'none') {
                result.push(extractCardItem(cards[i]));
            }
        }
        return result;
    }

    function getBatchLayoutSpec(width, mode = currentMode) {
        if (mode === 'list') {
            const cols = width >= 1440 ? 4 : width >= 1024 ? 3 : width >= 640 ? 2 : 1;
            const total = Math.max(1, visibleItems.length);
            return { cols, rows: Math.ceil(total / cols), pageSize: total };
        }
        if (width >= 1024) return { cols: 8, rows: 4, pageSize: 30 };
        if (width >= 768) return { cols: 6, rows: 5, pageSize: 30 };
        if (width >= 640) return { cols: 4, rows: 5, pageSize: 20 };
        return { cols: 3, rows: 5, pageSize: 15 };
    }

    let currentMode = readSavedMode();
    let visibleItems = [];
    let pageIndex = 0;
    let shuffleEpoch = 0;
    let pendingArrival = false;
    let hasArrivedOnce = false;
    let lastRenderKey = '';
    let lastSizedDims = { w: 0, h: 0 };
    let fallbackListeners = [];
    let listRevealTargets = [];
    let listRevealed = new WeakSet();
    let listRevealStart = 0;
    let listRevealRaf = null;
    let listCardW = 280;
    let listRowH = 102;
    let listCardAnimations = [];
    let modeSwitchToken = 0;
    let modeSwitchTimer = null;
    let modeEnterTimer = null;
    let pendingMode = null;
    let gridCardAnimations = [];

    function cancelListCardAnimations() {
        for (let i = 0; i < listCardAnimations.length; i++) {
            try { listCardAnimations[i].cancel(); } catch { /* ignore */ }
        }
        listCardAnimations = [];
    }

    function updateViewIndicator({ animate = true } = {}) {
        if (!switcherEl || !switcherIndicator) return;
        const activeBtn = switcherBtns.find(btn => btn.classList.contains('active')) || switcherBtns[0];
        if (!activeBtn) return;
        const w = activeBtn.offsetWidth;
        const x = activeBtn.offsetLeft;
        if (w <= 0) return;
        if (!animate || reducedMotion.matches) {
            switcherEl.classList.add('is-measuring');
        }
        switcherIndicator.style.width = `${w}px`;
        switcherIndicator.style.transform = `translate3d(${x}px, 0, 0)`;
        switcherEl.classList.add('has-indicator');
        if (!animate || reducedMotion.matches) {
            void switcherIndicator.offsetWidth;
            switcherEl.classList.remove('is-measuring');
        }
    }

    function cancelGridCardAnimations() {
        gridCardAnimations.forEach(anim => {
            try { anim.cancel(); } catch { /* ignore */ }
        });
        gridCardAnimations = [];
    }

    function animateGridEntrance() {
        cancelGridCardAnimations();
        if (reducedMotion.matches || collectionGrid.hidden) return;
        const cards = [...collectionGrid.querySelectorAll('.card')]
            .filter(card => card.style.display !== 'none');
        if (!cards.length) return;
        const vh = window.innerHeight || 900;
        const visibleCards = [];
        for (const card of cards) {
            const rect = card.getBoundingClientRect();
            if (rect.bottom >= -80 && rect.top <= vh + 160) {
                visibleCards.push(card);
            }
            if (visibleCards.length >= 28) break;
        }
        const targets = visibleCards.length ? visibleCards : cards.slice(0, 18);
        targets.forEach((card, i) => {
            if (typeof card.animate !== 'function') return;
            const delay = Math.min(i * 18, 260);
            const anim = card.animate(
                [
                    { opacity: 0, transform: 'translate3d(0, 18px, 0) scale(0.94)' },
                    { opacity: 1, transform: 'translate3d(0, 0, 0) scale(1)' },
                ],
                {
                    duration: 420,
                    delay,
                    easing: 'cubic-bezier(0.16, 1, 0.3, 1)',
                    fill: 'backwards',
                },
            );
            gridCardAnimations.push(anim);
        });
    }

    function triggerStageEntrance() {
        if (reducedMotion.matches) return;
        if (modeEnterTimer !== null) {
            clearTimeout(modeEnterTimer);
            modeEnterTimer = null;
        }
        stage.classList.remove('is-mode-entering');
        void stage.offsetWidth;
        stage.classList.add('is-mode-entering');
        modeEnterTimer = setTimeout(() => {
            stage.classList.remove('is-mode-entering');
            modeEnterTimer = null;
        }, 300);
    }

    function switchViewMode(target) {
        if (!VALID_MODES.has(target)) return;
        const prevMode = pendingMode || currentMode;
        if (target === prevMode) return;
        pendingMode = target;

        // Instant tactile update on dock buttons & gliding pill indicator
        switcherBtns.forEach(b => {
            const active = b.dataset.homeView === target;
            b.classList.toggle('active', active);
            b.setAttribute('aria-pressed', active ? 'true' : 'false');
        });
        updateViewIndicator({ animate: true });

        modeSwitchToken += 1;
        const token = modeSwitchToken;
        if (modeSwitchTimer !== null) {
            clearTimeout(modeSwitchTimer);
            modeSwitchTimer = null;
        }
        cancelGridCardAnimations();
        cancelListCardAnimations();

        const commitSwitch = () => {
            if (token !== modeSwitchToken) return;
            pendingMode = null;
            stage.classList.remove('is-mode-exiting');
            collectionGrid.classList.remove('is-mode-exiting');
            currentMode = target;
            pageIndex = 0;
            syncVisibilityAndView({ persist: true, rebuild: true, immediateArrive: true });
            if (target === 'grid') {
                requestAnimationFrame(() => {
                    if (token === modeSwitchToken) animateGridEntrance();
                });
            } else {
                triggerStageEntrance();
            }
        };

        if (reducedMotion.matches) {
            commitSwitch();
            return;
        }

        const outgoing = prevMode === 'grid' ? collectionGrid : stage;
        if (outgoing && !outgoing.hidden) {
            outgoing.classList.remove('is-mode-entering');
            outgoing.classList.add('is-mode-exiting');
            modeSwitchTimer = setTimeout(() => {
                modeSwitchTimer = null;
                commitSwitch();
            }, 160);
        } else {
            commitSwitch();
        }
    }

    function clearMotionTimers() {
        if (busyTimer !== null) {
            clearTimeout(busyTimer);
            busyTimer = null;
        }
        busy = false;
    }

    function resetFocus() {
        listEl.classList.remove('has-focus');
        activeEntries.forEach(node => node.classList.remove('is-focused'));
    }

    // Organic asymmetric 3-layer scatter (breaks rigid horizontal rows while avoiding heavy overlaps)
    function computeScatterTargets(entries) {
        const W = Math.max(320, stage.clientWidth);
        const H = Math.max(580, stage.clientHeight);
        const { cols, rows } = getBatchLayoutSpec(W, 'scatter');
        const isCompact = W < 640;
        const padX = isCompact ? Math.max(16, W * 0.04) : Math.max(36, W * 0.036);
        const top = isCompact ? 26 : Math.max(32, H * 0.044);
        const bottom = isCompact ? 108 : Math.max(106, H * 0.12);
        const usableW = Math.max(220, W - padX * 2);
        const usableH = Math.max(360, H - top - bottom);
        const cw = usableW / cols;
        const ch = usableH / rows;

        const seed = 1337 + pageIndex * 97 + shuffleEpoch * 7919 + entries.length * 31;
        const rand = createSeededRng(seed);
        // Keep each poster's depth layer stable across shuffles so posters never flash dim <-> bright
        const depthRand = createSeededRng(1337 + pageIndex * 97 + entries.length * 31);
        const cells = shuffleSeeded([...Array(cols * rows).keys()], rand);
        const depthPool = Array.from({ length: entries.length }, (_, idx) => DEPTH_SLOTS[idx % DEPTH_SLOTS.length]);
        const depths = shuffleSeeded(depthPool, depthRand);

        // Stagger column Y baselines to intentionally break horizontal rows
        const colStagger = [-0.22, 0.24, -0.16, 0.22, -0.2, 0.18, -0.14, 0.2];

        const placed = entries.map((el, i) => {
            const c = cells[i % cells.length];
            const col = c % cols;
            const row = Math.floor(c / cols);
            const depth = isCompact ? (i % 3 === 0 ? 'fg' : 'mg') : (depths[i % depths.length] || 'mg');
            const cfg = DEPTH_CONFIG[depth];
            const scale = cfg.scaleMin + rand() * (cfg.scaleMax - cfg.scaleMin);
            const baseW = el.offsetWidth || 136;
            const baseH = el.offsetHeight || 204;
            const visW = baseW * scale;
            const visH = baseH * scale;

            const staggerY = isCompact ? 0 : colStagger[col % colStagger.length] * ch * 0.55;
            const jitterX = (rand() - 0.5) * Math.max(14, cw - visW * 0.78);
            const jitterY = (rand() - 0.5) * Math.max(14, ch - visH * 0.68);
            const centerX = padX + (col + 0.5) * cw + jitterX;
            const centerY = top + (row + 0.5) * ch + staggerY + jitterY;

            const rotDir = rand() > 0.5 ? 1 : -1;
            const rot = rotDir * (0.9 + rand() * (cfg.rotMax - 0.9));

            return {
                x: centerX - baseW * 0.5,
                y: centerY - baseH * 0.5,
                w: baseW,
                h: baseH,
                visW,
                visH,
                depth,
                scale,
                rot,
            };
        });

        // Light iterative separation so organic overlap feels cinematic without burying posters
        for (let iter = 0; iter < 6; iter++) {
            for (let i = 0; i < placed.length; i++) {
                for (let j = i + 1; j < placed.length; j++) {
                    const a = placed[i];
                    const b = placed[j];
                    const ax = a.x + a.w * 0.5;
                    const ay = a.y + a.h * 0.5;
                    const bx = b.x + b.w * 0.5;
                    const by = b.y + b.h * 0.5;
                    const dx = bx - ax;
                    const dy = by - ay;
                    const minX = (a.visW + b.visW) * 0.42;
                    const minY = (a.visH + b.visH) * 0.40;
                    if (Math.abs(dx) < minX && Math.abs(dy) < minY) {
                        const pushX = (minX - Math.abs(dx)) * 0.28 * (dx >= 0 ? 1 : -1);
                        const pushY = (minY - Math.abs(dy)) * 0.28 * (dy >= 0 ? 1 : -1);
                        a.x -= pushX;
                        b.x += pushX;
                        a.y -= pushY;
                        b.y += pushY;
                    }
                }
            }
        }

        return placed.map(p => ({
            x: Math.min(Math.max(padX, p.x), Math.max(padX, W - padX - p.w)),
            y: Math.min(Math.max(top, p.y), Math.max(top, H - bottom - p.h)),
            rot: p.rot,
            scale: p.scale,
            depth: p.depth,
        }));
    }

    function computeListTargets(entries) {
        if (!entries.length) return [];
        const W = Math.max(320, stage.clientWidth);
        const { cols } = getBatchLayoutSpec(W, 'list');
        const rows = Math.ceil(entries.length / cols);
        const padX = W < 640 ? 16 : Math.max(28, W * 0.032);
        const top = 4;
        const bottom = 124;
        const gapX = 14;
        const gapY = 12;
        const colW = Math.max(200, Math.floor((W - padX * 2 - gapX * (cols - 1)) / cols));
        stage.style.setProperty('--list-card-w', `${colW}px`);
        // Uniform list row height: measure only the first card instead of forcing layout across all entries
        const rowH = Math.max(96, entries[0].offsetHeight || 102);
        listCardW = colW;
        listRowH = rowH;
        const stepY = rowH + gapY;
        const neededH = top + bottom + rows * rowH + Math.max(0, rows - 1) * gapY;
        stage.style.height = 'auto';
        stage.style.minHeight = `${Math.max(window.innerHeight, Math.ceil(neededH))}px`;

        return entries.map((_, i) => ({
            x: padX + (i % cols) * (colW + gapX),
            y: top + Math.floor(i / cols) * stepY,
            rot: 0,
            scale: 1,
            depth: 'mg',
        }));
    }

    function currentTargets() {
        if (currentMode === 'list') {
            return computeListTargets(activeEntries);
        }
        stage.style.height = '';
        stage.style.minHeight = '';
        stage.style.removeProperty('--list-card-w');
        return computeScatterTargets(activeEntries);
    }

    function parkAtCenter() {
        const W = Math.max(320, stage.clientWidth);
        const H = Math.max(580, stage.clientHeight);
        const centerY = H * 0.5;
        // Hoist dimension reads before writes to prevent N forced synchronous reflows
        const dims = activeEntries.map(el => ({
            w: el.offsetWidth || 136,
            h: el.offsetHeight || 204,
        }));
        activeEntries.forEach((el, i) => {
            setInstant(el, {
                x: W * 0.5 - dims[i].w * 0.5,
                y: centerY - dims[i].h * 0.5,
                rot: 0,
                scale: 0.9,
                opacity: 0,
            });
        });
    }

    function placeListCardsAtTargets(targets, { pending = true } = {}) {
        for (let i = 0; i < activeEntries.length; i++) {
            const el = activeEntries[i];
            const t = targets[i];
            if (!t) continue;
            el.style.setProperty('--scatter-x', `${t.x.toFixed(1)}px`);
            el.style.setProperty('--scatter-y', `${t.y.toFixed(1)}px`);
            el.style.opacity = '';
            if (pending) {
                el.dataset.listPending = 'true';
            } else {
                delete el.dataset.listPending;
            }
        }
    }

    function applyDepthMeta(entries, targets, { instantScale = true } = {}) {
        entries.forEach((el, i) => {
            const t = targets[i];
            if (!t) return;
            const s = ensureState(el);
            s.depth = t.depth;
            el.dataset.depth = t.depth;
            if (instantScale) {
                s.scale = t.scale;
                el.style.setProperty('--depth-scale', t.scale.toFixed(3));
            }
        });
    }

    function revealVisibleListItems({ fromCenter = false } = {}) {
        listRevealRaf = null;
        if (currentMode !== 'list' || stage.hidden || !activeEntries.length || listRevealTargets.length !== activeEntries.length) {
            return;
        }
        const rect = stage.getBoundingClientRect();
        const vh = window.innerHeight || 900;
        const W = Math.max(320, stage.clientWidth);
        const H = Math.max(580, stage.clientHeight);
        // If the stage hasn't entered viewport yet, wait for scroll
        if (rect.top > vh + 40) return;

        const visibleHeightInStage = Math.max(0, vh - rect.top);
        const viewportTopInStage = Math.max(0, -rect.top);
        const viewportBottomInStage = Math.min(H, visibleHeightInStage);
        const revealCutoffY = visibleHeightInStage + 60;

        const batch = [];
        for (let i = listRevealStart; i < activeEntries.length; i++) {
            const el = activeEntries[i];
            if (listRevealed.has(el)) continue;
            const target = listRevealTargets[i];
            if (!target) continue;
            if (target.y <= revealCutoffY) {
                batch.push({ el, target });
            } else if (target.y > revealCutoffY + listRowH * 2) {
                // Targets are ordered top-to-bottom; stop scanning past visible cutoff
                break;
            }
        }

        if (!batch.length) return;

        const originX = W * 0.5;
        const visibleCenterY = (viewportTopInStage + Math.max(viewportTopInStage + 180, viewportBottomInStage)) * 0.5;
        const originY = fromCenter
            ? Math.max(110, Math.min(H - 110, visibleCenterY))
            : Math.max(viewportTopInStage + 80, Math.min(H - 80, viewportBottomInStage - 36));
        const halfW = listCardW * 0.5;
        const halfH = listRowH * 0.5;

        // Pure GPU-composited Center-Scatter via Web Animations API (zero JS rAF spring overhead)
        const maxAnimated = 24;
        for (let k = 0; k < batch.length; k++) {
            const { el, target } = batch[k];
            listRevealed.add(el);
            delete el.dataset.listPending;

            // Cards already scrolled past above viewport or under reduced motion settle immediately
            const alreadyAbove = target.y + listRowH < viewportTopInStage - 40;
            if (reducedMotion.matches || alreadyAbove || k >= maxAnimated || typeof el.animate !== 'function') {
                continue;
            }

            const cardCenterX = target.x + halfW;
            const cardCenterY = target.y + halfH;
            const dx = (originX - cardCenterX) * (fromCenter ? 0.34 : 0.24);
            const dy = (originY - cardCenterY) * (fromCenter ? 0.26 : 0.16) + 16;
            const startX = target.x + dx;
            const startY = target.y + dy;
            const delay = Math.min(k * (fromCenter ? 22 : 18), 220);
            const duration = fromCenter ? 460 : 400;

            const anim = el.animate(
                [
                    {
                        opacity: 0,
                        transform: `translate3d(${startX.toFixed(1)}px, ${startY.toFixed(1)}px, 0) scale(0.94)`,
                    },
                    {
                        opacity: 1,
                        transform: `translate3d(${target.x.toFixed(1)}px, ${target.y.toFixed(1)}px, 0) scale(1)`,
                    },
                ],
                {
                    duration,
                    delay,
                    easing: 'cubic-bezier(0.16, 1, 0.3, 1)',
                    fill: 'backwards',
                },
            );
            listCardAnimations.push(anim);
            anim.onfinish = anim.oncancel = () => {
                const idx = listCardAnimations.indexOf(anim);
                if (idx >= 0) listCardAnimations.splice(idx, 1);
            };
        }

        while (listRevealStart < activeEntries.length && listRevealed.has(activeEntries[listRevealStart])) {
            listRevealStart++;
        }
    }

    function scheduleListReveal() {
        if (currentMode !== 'list' || stage.hidden || listRevealRaf !== null) return;
        listRevealRaf = requestAnimationFrame(() => revealVisibleListItems({ fromCenter: false }));
    }

    function arrive() {
        if (!activeEntries.length) return;
        clearMotionTimers();
        cancelListCardAnimations();
        resetFocus();
        const targets = currentTargets();
        lastSizedDims = { w: stage.clientWidth, h: stage.clientHeight };

        if (currentMode === 'list') {
            listRevealTargets = targets;
            listRevealed = new WeakSet();
            listRevealStart = 0;
            pendingArrival = false;
            hasArrivedOnce = true;
            resetDepthParallax();
            if (reducedMotion.matches) {
                placeListCardsAtTargets(targets, { pending: false });
                listRevealed = new WeakSet(activeEntries);
                listRevealStart = activeEntries.length;
                return;
            }
            placeListCardsAtTargets(targets, { pending: true });
            revealVisibleListItems({ fromCenter: true });
            return;
        }

        applyDepthMeta(activeEntries, targets);
        if (reducedMotion.matches) {
            listRevealTargets = [];
            listRevealed = new WeakSet();
            listRevealStart = 0;
            activeEntries.forEach((el, i) => setInstant(el, { ...targets[i], opacity: depthTargetOpacity(targets[i].depth) }));
            pendingArrival = false;
            hasArrivedOnce = true;
            return;
        }
        parkAtCenter();
        applyDepthMeta(activeEntries, targets);
        pendingArrival = false;
        hasArrivedOnce = true;

        listRevealTargets = [];
        listRevealed = new WeakSet();
        listRevealStart = 0;
        busy = true;
        activeEntries.forEach((el, i) => {
            const delay = Math.min(0.04 + i * 0.022, 0.52);
            const targetOp = depthTargetOpacity(targets[i].depth, 'scatter');
            tweenTo(el, { opacity: targetOp }, { duration: 0.3, delay, ease: easePower1Out });
            tweenTo(el, { x: targets[i].x, y: targets[i].y, rot: targets[i].rot, scale: targets[i].scale }, {
                duration: 0.94,
                delay,
                ease: easePower4Out,
                onComplete: i === activeEntries.length - 1 ? () => { busy = false; } : undefined,
            });
        });
        const totalMs = 520 + 940 + 350;
        busyTimer = setTimeout(() => { busy = false; }, totalMs);
        updateTargetScrollDelta();
        kickEngine();
        kickDepthParallax();
    }

    function transitionLayout(targetMode, { incrementShuffle = false } = {}) {
        if (!activeEntries.length) return;
        clearMotionTimers();
        resetFocus();
        if (incrementShuffle) shuffleEpoch += 1;
        currentMode = targetMode;
        stage.dataset.viewMode = currentMode;
        const targets = currentTargets();
        applyDepthMeta(activeEntries, targets, { instantScale: false });
        if (reducedMotion.matches) {
            activeEntries.forEach((el, i) => setInstant(el, { ...targets[i], opacity: depthTargetOpacity(targets[i].depth, targetMode) }));
            return;
        }
        const duration = targetMode === 'list' ? 0.85 : 0.9;
        const stagger = targetMode === 'list' ? 0.016 : 0.012;
        busy = true;
        activeEntries.forEach((el, i) => {
            const delay = Math.min(i * stagger, 0.28);
            const targetOp = depthTargetOpacity(targets[i].depth, targetMode);
            tweenTo(el, { x: targets[i].x, y: targets[i].y, rot: targets[i].rot, scale: targets[i].scale, opacity: targetOp }, {
                duration,
                delay,
                ease: easePower3InOut,
                onComplete: i === activeEntries.length - 1 ? () => { busy = false; } : undefined,
            });
        });
        const totalMs = duration * 1000 + 280 + 350;
        busyTimer = setTimeout(() => { busy = false; }, totalMs);
        updateTargetScrollDelta();
        kickEngine();
        kickDepthParallax();
    }

    function updateHud() {
        const total = visibleItems.length;
        const { pageSize } = getBatchLayoutSpec(stage.clientWidth || window.innerWidth);
        const totalPages = Math.max(1, Math.ceil(total / pageSize));
        const start = total ? pageIndex * pageSize + 1 : 0;
        const end = Math.min(total, (pageIndex + 1) * pageSize);
        if (counterEl) {
            counterEl.textContent = total ? `${start}\u2013${end} of ${total} titles` : '0 titles';
        }
        if (pageEl) {
            pageEl.textContent = `${pageIndex + 1}/${totalPages}`;
        }
        if (prevBtn) prevBtn.disabled = pageIndex <= 0;
        if (nextBtn) nextBtn.disabled = pageIndex >= totalPages - 1;
        if (shuffleBtn) shuffleBtn.hidden = currentMode !== 'scatter';
        if (scatterControlsGroup) scatterControlsGroup.hidden = currentMode !== 'scatter' || total === 0;
    }

    function cleanupListeners() {
        fallbackListeners.forEach(off => off());
        fallbackListeners = [];
    }

    function createPosterEntry(item, mode) {
        const li = document.createElement('li');
        li.setAttribute('data-entry', '');
        li.className = 'scatter-entry scatter-poster-card';

        const link = document.createElement('a');
        link.href = item.href;
        link.className = 'scatter-poster-link';

        const frame = document.createElement('div');
        frame.className = 'scatter-poster-frame';

        const img = document.createElement('img');
        img.className = 'scatter-poster-img';
        img.alt = item.title;
        img.loading = 'lazy';
        img.decoding = 'async';
        img.addEventListener('error', () => {
            img.classList.add('is-broken');
            if (posterFallback && img.getAttribute('src') !== posterFallback) {
                img.src = posterFallback;
            }
        }, { once: true });
        img.src = item.poster || posterFallback;
        img.width = mode === 'list' ? 56 : 200;
        img.height = mode === 'list' ? 84 : 300;
        frame.appendChild(img);

        if (mode !== 'list') {
            if (item.watchStatus && item.watchKind !== 'not_started') {
                const badge = document.createElement('span');
                badge.className = 'scatter-poster-badge';
                badge.dataset.statusKind = item.watchKind || 'not_started';

                const dot = document.createElement('i');
                dot.className = 'scatter-status-dot';
                dot.setAttribute('aria-hidden', 'true');

                const label = document.createElement('span');
                label.textContent = item.watchStatus;

                badge.appendChild(dot);
                badge.appendChild(label);
                frame.appendChild(badge);
            }

            const overlay = document.createElement('div');
            overlay.className = 'scatter-poster-overlay';

            const meta = document.createElement('span');
            meta.className = 'scatter-poster-meta';
            const metaParts = String(item.meta || '').split(' \u00B7 ');
            metaParts.forEach((part, idx) => {
                if (idx > 0) meta.appendChild(document.createTextNode(' \u00B7 '));
                if (part.startsWith('\u2605')) {
                    const rSpan = document.createElement('span');
                    rSpan.className = 'card-rating';
                    rSpan.textContent = part;
                    meta.appendChild(rSpan);
                } else {
                    meta.appendChild(document.createTextNode(part));
                }
            });

            const title = document.createElement('h3');
            title.className = 'scatter-poster-title';
            title.textContent = item.title;

            overlay.appendChild(meta);
            overlay.appendChild(title);

            if (item.watchedEpisodes > 0 && item.progressPercent > 0) {
                const progressTrack = document.createElement('div');
                progressTrack.className = 'scatter-ep-progress';
                progressTrack.setAttribute('aria-hidden', 'true');
                const progressFill = document.createElement('span');
                progressFill.className = 'scatter-ep-progress-fill';
                progressFill.style.width = `${item.progressPercent.toFixed(1)}%`;
                progressTrack.appendChild(progressFill);
                overlay.appendChild(progressTrack);
            }

            frame.appendChild(overlay);
        }

        const caption = document.createElement('div');
        caption.className = 'scatter-poster-caption';
        const capTitle = document.createElement('strong');
        capTitle.className = 'scatter-caption-title';
        capTitle.textContent = item.title;
        const capMeta = document.createElement('span');
        capMeta.className = 'scatter-caption-meta';
        const capParts = String(item.meta || '').split(' \u00B7 ');
        capParts.forEach((part, idx) => {
            if (idx > 0) capMeta.appendChild(document.createTextNode(' \u00B7 '));
            if (part.startsWith('\u2605')) {
                const rSpan = document.createElement('span');
                rSpan.className = 'card-rating';
                rSpan.textContent = part;
                capMeta.appendChild(rSpan);
            } else {
                capMeta.appendChild(document.createTextNode(part));
            }
        });
        if (item.watchStatus && item.watchKind !== 'not_started') {
            capMeta.appendChild(document.createTextNode(' \u00B7 '));
            const statusSpan = document.createElement('span');
            statusSpan.className = 'scatter-caption-status';
            statusSpan.dataset.statusKind = item.watchKind || 'not_started';
            statusSpan.textContent = item.watchStatus;
            capMeta.appendChild(statusSpan);
        }
        caption.appendChild(capTitle);
        caption.appendChild(capMeta);

        link.appendChild(frame);
        link.appendChild(caption);
        li.appendChild(link);
        return li;
    }

    function buildBatch({ forceRebuild = false, immediateArrive = false } = {}) {
        const { pageSize } = getBatchLayoutSpec(stage.clientWidth || window.innerWidth);
        const totalPages = Math.max(1, Math.ceil(visibleItems.length / pageSize));
        if (pageIndex >= totalPages) pageIndex = Math.max(0, totalPages - 1);
        const batch = visibleItems.slice(pageIndex * pageSize, (pageIndex + 1) * pageSize);
        const signature = `${currentMode === 'list' ? 'list' : 'scatter'}:${pageSize}:${pageIndex}:${batch.map(it => `${it.href}|${it.title}`).join(';')}`;
        updateHud();

        if (!forceRebuild && signature === lastRenderKey && activeEntries.length === batch.length) {
            return;
        }
        lastRenderKey = signature;
        clearMotionTimers();
        cancelListCardAnimations();
        killTweensOf(activeEntries);
        cleanupListeners();

        const frag = document.createDocumentFragment();
        const mode = currentMode === 'list' ? 'list' : 'scatter';
        for (let i = 0; i < batch.length; i++) {
            frag.appendChild(createPosterEntry(batch[i], mode));
        }
        listEl.replaceChildren(frag);
        activeEntries = [...listEl.querySelectorAll('[data-entry]')];

        // Single delegated focus/hover handler on listEl (scatter mode only; avoids 4*N listeners)
        if (mode === 'scatter') {
            let focusedEntry = null;
            const activate = (entry) => {
                if (!entry || entry === focusedEntry) return;
                if (focusedEntry) focusedEntry.classList.remove('is-focused');
                focusedEntry = entry;
                listEl.classList.add('has-focus');
                entry.classList.add('is-focused');
            };
            const clearIfLeft = (entry) => {
                if (!entry || entry.matches(':hover') || entry.matches(':focus-within')) return;
                entry.classList.remove('is-focused');
                if (focusedEntry === entry) focusedEntry = null;
                if (!focusedEntry) listEl.classList.remove('has-focus');
            };
            const onOver = (ev) => {
                const entry = ev.target && ev.target.closest ? ev.target.closest('[data-entry]') : null;
                if (entry) activate(entry);
            };
            const onOut = (ev) => {
                const entry = ev.target && ev.target.closest ? ev.target.closest('[data-entry]') : null;
                if (entry && (!ev.relatedTarget || !entry.contains(ev.relatedTarget))) {
                    clearIfLeft(entry);
                }
            };
            const onFocusIn = (ev) => {
                const entry = ev.target && ev.target.closest ? ev.target.closest('[data-entry]') : null;
                if (entry) activate(entry);
            };
            const onFocusOut = (ev) => {
                const entry = ev.target && ev.target.closest ? ev.target.closest('[data-entry]') : null;
                if (entry && (!ev.relatedTarget || !entry.contains(ev.relatedTarget))) {
                    clearIfLeft(entry);
                }
            };
            listEl.addEventListener('pointerover', onOver);
            listEl.addEventListener('pointerout', onOut);
            listEl.addEventListener('focusin', onFocusIn);
            listEl.addEventListener('focusout', onFocusOut);
            fallbackListeners = [() => {
                listEl.removeEventListener('pointerover', onOver);
                listEl.removeEventListener('pointerout', onOut);
                listEl.removeEventListener('focusin', onFocusIn);
                listEl.removeEventListener('focusout', onFocusOut);
            }];
        }

        lastSizedDims = { w: stage.clientWidth, h: stage.clientHeight };

        if (immediateArrive || visible || hasArrivedOnce || reducedMotion.matches) {
            arrive();
        } else if (mode === 'list') {
            const targets = currentTargets();
            listRevealTargets = targets;
            listRevealed = new WeakSet();
            listRevealStart = 0;
            placeListCardsAtTargets(targets, { pending: true });
            pendingArrival = true;
        } else {
            parkAtCenter();
            pendingArrival = true;
        }
    }

    function syncVisibilityAndView({ persist = false, rebuild = false, immediateArrive = false, animateIndicator = false } = {}) {
        visibleItems = collectVisibleItems();
        switcherBtns.forEach(btn => {
            const active = btn.dataset.homeView === currentMode;
            btn.classList.toggle('active', active);
            btn.setAttribute('aria-pressed', active ? 'true' : 'false');
        });
        updateViewIndicator({ animate: animateIndicator });
        if (persist) saveMode(currentMode);

        const showStage = currentMode !== 'grid' && visibleItems.length > 0;
        stage.hidden = !showStage;
        collectionGrid.hidden = showStage;
        stage.dataset.viewMode = currentMode;

        if (!showStage) {
            clearMotionTimers();
            cancelListCardAnimations();
            killTweensOf(activeEntries);
            cleanupListeners();
            resetDepthParallax();
            lastRenderKey = '';
            pendingArrival = false;
            updateHud();
            scheduleDockVisibility();
            return;
        }

        buildBatch({ forceRebuild: rebuild, immediateArrive });
        scheduleDockVisibility();
    }

    const stageObserver = new IntersectionObserver(([entry]) => {
        visible = entry.isIntersecting;
        if (visible && pendingArrival && !stage.hidden) {
            arrive();
        } else if (visible && currentMode === 'list' && !stage.hidden) {
            scheduleListReveal();
        }
        if (visible && currentMode === 'scatter') {
            updateTargetScrollDelta();
            kickDepthParallax();
        }
    }, { threshold: 0.01 });
    stageObserver.observe(stage);

    switcherBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            const target = btn.dataset.homeView;
            if (!VALID_MODES.has(target)) return;
            const activeMode = pendingMode || currentMode;
            if (target === activeMode && target === 'scatter' && !pendingMode && !stage.hidden) {
                transitionLayout('scatter', { incrementShuffle: true });
                return;
            }
            if (target === activeMode) return;
            switchViewMode(target);
        });
    });

    prevBtn?.addEventListener('click', () => {
        if (pageIndex <= 0) return;
        pageIndex -= 1;
        buildBatch({ immediateArrive: true });
    });

    nextBtn?.addEventListener('click', () => {
        const { pageSize } = getBatchLayoutSpec(stage.clientWidth || window.innerWidth);
        const totalPages = Math.max(1, Math.ceil(visibleItems.length / pageSize));
        if (pageIndex >= totalPages - 1) return;
        pageIndex += 1;
        buildBatch({ immediateArrive: true });
    });

    shuffleBtn?.addEventListener('click', () => {
        if (currentMode === 'list') {
            switchViewMode('scatter');
            return;
        }
        transitionLayout('scatter', { incrementShuffle: true });
    });

    stage.addEventListener('click', event => {
        if (currentMode !== 'scatter') return;
        if (event.target.closest('[data-entry], a, button')) return;
        transitionLayout('scatter', { incrementShuffle: true });
    });

    stage.addEventListener('pointermove', event => {
        if (currentMode !== 'scatter' || reducedMotion.matches || !finePointer.matches) return;
        const rect = stage.getBoundingClientRect();
        if (rect.width <= 0 || rect.height <= 0) return;
        pointerInside = true;
        targetSpotX = event.clientX - rect.left;
        targetSpotY = event.clientY - rect.top;
        targetMouseX = Math.max(-1, Math.min(1, ((targetSpotX / rect.width) - 0.5) * 2));
        targetMouseY = Math.max(-1, Math.min(1, ((targetSpotY / rect.height) - 0.5) * 2));
        kickDepthParallax();
    }, { passive: true });

    stage.addEventListener('pointerleave', () => {
        pointerInside = false;
        targetMouseX = 0;
        targetMouseY = 0;
        kickDepthParallax();
    });

    let touchStartX = 0;
    let touchStartY = 0;
    stage.addEventListener('touchstart', e => {
        if (!e.touches.length) return;
        touchStartX = e.touches[0].clientX;
        touchStartY = e.touches[0].clientY;
    }, { passive: true });
    stage.addEventListener('touchend', e => {
        if (currentMode !== 'scatter' || !e.changedTouches.length) return;
        const dx = Math.abs(e.changedTouches[0].clientX - touchStartX);
        const dy = Math.abs(e.changedTouches[0].clientY - touchStartY);
        if (dx > 52 && dx > dy * 1.4) {
            transitionLayout('scatter', { incrementShuffle: true });
        }
    }, { passive: true });

    const ro = new ResizeObserver(() => {
        if (stage.hidden || !activeEntries.length) return;
        const w = stage.clientWidth;
        const h = stage.clientHeight;
        const widthChanged = Math.abs(w - lastSizedDims.w) >= 4;
        const heightChanged = Math.abs(h - lastSizedDims.h) >= 4;
        // In list mode stage height is set by computeListTargets(); ignore self-triggered height changes so reveal tweens are not killed.
        if (currentMode === 'list' ? !widthChanged : (!widthChanged && !heightChanged)) return;
        lastSizedDims = { w, h };
        if (currentMode === 'list') {
            const { pageSize } = getBatchLayoutSpec(w, 'list');
            const expectedCount = Math.min(pageSize, Math.max(0, visibleItems.length - pageIndex * pageSize));
            if (expectedCount !== activeEntries.length) {
                buildBatch({ immediateArrive: true });
                return;
            }
        }
        clearMotionTimers();
        cancelListCardAnimations();
        killTweensOf(activeEntries);
        const nextTargets = currentTargets();
        if (currentMode === 'list') {
            listRevealTargets = nextTargets;
            for (let i = 0; i < activeEntries.length; i++) {
                const el = activeEntries[i];
                const t = nextTargets[i];
                if (!t) continue;
                el.style.setProperty('--scatter-x', `${t.x.toFixed(1)}px`);
                el.style.setProperty('--scatter-y', `${t.y.toFixed(1)}px`);
                if (listRevealed.has(el)) {
                    delete el.dataset.listPending;
                } else {
                    el.dataset.listPending = 'true';
                }
            }
            scheduleListReveal();
            return;
        }
        applyDepthMeta(activeEntries, nextTargets);
        activeEntries.forEach((el, i) => setInstant(el, { ...nextTargets[i], opacity: depthTargetOpacity(nextTargets[i].depth) }));
    });
    ro.observe(stage);

    let dockRaf = null;
    function updateDockVisibility() {
        dockRaf = null;
        if (!dockAnchor || !collectionSection) return;
        const rect = collectionSection.getBoundingClientRect();
        const vh = window.innerHeight || 900;
        const inGallery = (rect.top < vh - 60 && rect.bottom > 80)
            || rect.top <= 40;
        dockAnchor.classList.toggle('is-visible', inGallery);
        if (!inGallery) {
            document.dispatchEvent(new Event('home:dock-hide'));
        }
    }
    function scheduleDockVisibility() {
        if (dockRaf !== null) return;
        dockRaf = requestAnimationFrame(updateDockVisibility);
    }

    window.addEventListener('scroll', () => {
        scheduleDockVisibility();
        if (currentMode === 'scatter') {
            updateTargetScrollDelta();
            kickDepthParallax();
        } else if (currentMode === 'list') {
            scheduleListReveal();
        }
    }, { passive: true });
    window.addEventListener('resize', () => {
        scheduleDockVisibility();
        if (currentMode === 'scatter') {
            updateTargetScrollDelta();
            kickDepthParallax();
        } else if (currentMode === 'list') {
            scheduleListReveal();
        }
        updateViewIndicator({ animate: false });
    }, { passive: true });

    document.addEventListener('home:filtered', () => {
        pageIndex = 0;
        syncVisibilityAndView({ persist: false });
        scheduleDockVisibility();
    });

    reducedMotion.addEventListener('change', () => {
        if (reducedMotion.matches) resetDepthParallax();
        if (!stage.hidden) {
            syncVisibilityAndView({ persist: false, rebuild: true, immediateArrive: true });
        }
    });

    window.addEventListener('pagehide', () => {
        clearMotionTimers();
        killTweensOf(activeEntries);
        cleanupListeners();
        if (engineRaf !== null) {
            cancelAnimationFrame(engineRaf);
            engineRaf = null;
        }
        if (parallaxRaf !== null) {
            cancelAnimationFrame(parallaxRaf);
            parallaxRaf = null;
        }
        if (dockRaf !== null) {
            cancelAnimationFrame(dockRaf);
            dockRaf = null;
        }
        if (listRevealRaf !== null) {
            cancelAnimationFrame(listRevealRaf);
            listRevealRaf = null;
        }
        if (modeSwitchTimer !== null) {
            clearTimeout(modeSwitchTimer);
            modeSwitchTimer = null;
        }
        if (modeEnterTimer !== null) {
            clearTimeout(modeEnterTimer);
            modeEnterTimer = null;
        }
        cancelGridCardAnimations();
        cancelListCardAnimations();
        stageObserver.disconnect();
        ro.disconnect();
    });

    syncVisibilityAndView({ persist: false });
    updateDockVisibility();
    updateViewIndicator({ animate: false });
    if (document.fonts && document.fonts.ready) {
        document.fonts.ready.then(() => updateViewIndicator({ animate: false }));
    }
});
