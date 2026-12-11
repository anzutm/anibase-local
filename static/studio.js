(function () {
    'use strict';

    const pageEl = document.getElementById('studioPage');
    const dataEl = document.getElementById('studioCatalogData');
    if (!pageEl || !dataEl) return;

    let catalog = [];
    try {
        const parsed = JSON.parse(dataEl.textContent || '[]');
        if (Array.isArray(parsed)) catalog = parsed;
    } catch (_err) {
        catalog = [];
    }

    const viewSwitcher = document.getElementById('studioViewSwitcher');
    const scopeSwitcher = document.getElementById('studioScopeSwitcher');
    const searchWrap = document.getElementById('studioSearchWrap');
    const searchTrigger = document.getElementById('studioSearchTrigger');
    const searchInput = document.getElementById('studioSearchInput');
    const searchClear = document.getElementById('studioSearchClear');
    const formatTrigger = document.getElementById('studioFormatTrigger');
    const formatLabel = document.getElementById('studioFormatLabel');
    const formatMenu = document.getElementById('studioFormatMenu');
    const sortTrigger = document.getElementById('studioSortTrigger');
    const sortLabel = document.getElementById('studioSortLabel');
    const sortMenu = document.getElementById('studioSortMenu');
    const resultCountEl = document.getElementById('studioResultCount');
    const emptyStateEl = document.getElementById('studioNoResults');
    const resetFiltersBtn = document.getElementById('studioResetFilters');

    const canvasStage = document.getElementById('studioCanvasStage');
    const webglCanvas = document.getElementById('studioWebglCanvas');
    const gridView = document.getElementById('studioGridView');
    const gridContainer = document.getElementById('studioGrid');
    const listView = document.getElementById('studioListView');
    const listContainer = document.getElementById('studioList');

    // Focus Overlay elements
    const focusOverlay = document.getElementById('studioFocusOverlay');
    const focusStatus = document.getElementById('studioFocusStatus');
    const focusTitle = document.getElementById('studioFocusTitle');
    const focusMeta = document.getElementById('studioFocusMeta');
    const focusSynopsis = document.getElementById('studioFocusSynopsis');
    const focusPrimaryLink = document.getElementById('studioFocusPrimaryLink');
    const focusCloseBtn = document.getElementById('studioFocusClose');

    // Hover HUD elements
    const canvasHud = document.getElementById('studioCanvasHud');
    const hudTitle = document.getElementById('studioHudTitle');
    const hudMeta = document.getElementById('studioHudMeta');
    const canvasCapNote = document.getElementById('studioCanvasCapNote');
    const canvasCapSep = document.getElementById('studioCanvasCapSep');

    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');

    function detectWebGL2() {
        try {
            const probe = document.createElement('canvas');
            const gl = probe.getContext('webgl2', { antialias: false, depth: false });
            if (!gl) return false;
            const ext = gl.getExtension('WEBGL_lose_context');
            if (ext) ext.loseContext();
            return true;
        } catch (_err) {
            return false;
        }
    }

    const hasWebGL2 = detectWebGL2();
    const hasCanvasEngine = typeof window.AniBaseStudioCanvas === 'function';
    const canUseCanvas = hasWebGL2 && hasCanvasEngine;

    const gridCardsByIndex = new Map();
    if (gridContainer) {
        gridContainer.querySelectorAll('.st-card').forEach((card) => {
            gridCardsByIndex.set(Number(card.dataset.catalogIndex), card);
        });
    }

    const listRowsByIndex = new Map();
    if (listContainer) {
        listContainer.querySelectorAll('.st-row').forEach((row) => {
            listRowsByIndex.set(Number(row.dataset.catalogIndex), row);
        });
    }

    const state = {
        scope: 'all',
        format: 'all',
        query: '',
        sort: 'popularity',
        view: 'grid',
        filtered: [],
    };

    let canvasEngine = null;
    let scatterObserver = null;

    function getDefaultView() {
        const isDesktop = window.innerWidth >= 768;
        if (canUseCanvas && isDesktop && !reducedMotion.matches && catalog.length >= 6) {
            return 'canvas';
        }
        return 'grid';
    }

    // Configure Canvas tab button availability
    const canvasViewBtn = viewSwitcher
        ? viewSwitcher.querySelector('[data-studio-view="canvas"]')
        : null;
    if (canvasViewBtn && !canUseCanvas) {
        canvasViewBtn.disabled = true;
        canvasViewBtn.title = hasWebGL2
            ? 'Canvas engine loading'
            : 'WebGL2 is unavailable in this browser';
    }

    function compareItems(a, b) {
        if (state.sort === 'score-desc') {
            const diff = (b.score || 0) - (a.score || 0);
            if (diff !== 0) return diff;
            return (b.popularity || 0) - (a.popularity || 0);
        }
        if (state.sort === 'newest') {
            const ya = a.year || 0;
            const yb = b.year || 0;
            if (ya === 0 && yb !== 0) return 1;
            if (yb === 0 && ya !== 0) return -1;
            if (yb !== ya) return yb - ya;
            return (b.popularity || 0) - (a.popularity || 0);
        }
        if (state.sort === 'oldest') {
            const ya = a.year || 0;
            const yb = b.year || 0;
            if (ya === 0 && yb !== 0) return 1;
            if (yb === 0 && ya !== 0) return -1;
            if (ya !== yb) return ya - yb;
            return (b.popularity || 0) - (a.popularity || 0);
        }
        // Default: popularity
        const popDiff = (b.popularity || 0) - (a.popularity || 0);
        if (popDiff !== 0) return popDiff;
        return String(a.name || '').localeCompare(String(b.name || ''));
    }

    function computeFilteredItems() {
        const q = state.query.trim().toLowerCase();
        const filtered = catalog.filter((item) => {
            if (state.scope === 'library' && !item.in_library) return false;
            if (state.scope === 'outside' && item.in_library) return false;
            if (state.format !== 'all' && item.format_key !== state.format) return false;
            if (q) {
                const haystack = String(item.search_text || item.name || '').toLowerCase();
                if (!haystack.includes(q)) return false;
            }
            return true;
        });
        filtered.sort(compareItems);
        state.filtered = filtered;
        return filtered;
    }

    function renderGridAndList(items) {
        const visibleSet = new Set(items.map((item) => item.index));

        if (gridContainer) {
            const frag = document.createDocumentFragment();
            items.forEach((item) => {
                const node = gridCardsByIndex.get(item.index);
                if (node) {
                    node.hidden = false;
                    frag.appendChild(node);
                }
            });
            gridCardsByIndex.forEach((node, idx) => {
                if (!visibleSet.has(idx)) {
                    node.hidden = true;
                    frag.appendChild(node);
                }
            });
            gridContainer.appendChild(frag);
        }

        if (listContainer) {
            const frag = document.createDocumentFragment();
            items.forEach((item) => {
                const node = listRowsByIndex.get(item.index);
                if (node) {
                    node.hidden = false;
                    frag.appendChild(node);
                }
            });
            listRowsByIndex.forEach((node, idx) => {
                if (!visibleSet.has(idx)) {
                    node.hidden = true;
                    frag.appendChild(node);
                }
            });
            listContainer.appendChild(frag);
        }

        const hasActiveFilter =
            state.scope !== 'all' || state.format !== 'all' || state.query.trim().length > 0;
        if (resultCountEl) {
            const count = items.length;
            resultCountEl.textContent = `${count} ${count === 1 ? 'title' : 'titles'}`;
            resultCountEl.hidden = !hasActiveFilter;
        }

        const isEmpty = items.length === 0;
        if (emptyStateEl) {
            emptyStateEl.hidden = !isEmpty;
        }
    }

    function syncActiveDisplay(options) {
        const opts = options || {};
        const count = state.filtered.length;
        const isEmpty = count === 0;
        const wantsCanvas = state.view === 'canvas' && canUseCanvas;
        // Avoid repetitive infinite tiling when filtered results have < 6 titles
        const useCanvasNow = wantsCanvas && count >= 6;
        const useGridNow = !isEmpty && (state.view === 'grid' || (wantsCanvas && count < 6));
        const useListNow = !isEmpty && state.view === 'list';

        document.body.classList.toggle('studio-mode-canvas', useCanvasNow);

        if (canvasStage) canvasStage.hidden = !useCanvasNow;
        if (gridView) gridView.hidden = !useGridNow;
        if (listView) listView.hidden = !useListNow;

        if (canvasCapNote) {
            if (useCanvasNow && count > 64) {
                canvasCapNote.textContent = `Top 64 of ${count}`;
                canvasCapNote.hidden = false;
                if (canvasCapSep) canvasCapSep.hidden = false;
            } else {
                canvasCapNote.textContent = '';
                canvasCapNote.hidden = true;
                if (canvasCapSep) canvasCapSep.hidden = true;
            }
        }

        if (useCanvasNow) {
            const engine = ensureCanvasEngine();
            if (engine) {
                engine.setItems(state.filtered);
                if (typeof engine.setActive === 'function') engine.setActive(true);
            } else {
                setView('grid', opts);
                return;
            }
        } else {
            closeFocusOverlay();
            updateCanvasHud(null);
            if (canvasEngine && typeof canvasEngine.setActive === 'function') {
                canvasEngine.setActive(false);
            }
            if (!opts.skipScatter && !isEmpty) {
                runScatterReveal(Boolean(opts.resetScatter));
            }
        }
    }

    let scatterBatchQueue = [];
    let scatterBatchRaf = 0;

    function animateStudioScatter(el, staggerIdx, isList) {
        if (!el || el.dataset.scatterDone === '1') return;
        el.dataset.scatterDone = '1';
        el.classList.remove('st-scatter-pending');
        if (reducedMotion.matches || typeof el.animate !== 'function') return;

        const seed = Number(el.dataset.scatterIdx || 0);
        const dir = seed % 2 === 0 ? 1 : -1;
        const dx = isList ? 0 : dir * (12 + ((seed * 7) % 14));
        const dy = isList ? 14 + ((seed * 3) % 6) : 18 + ((seed * 5) % 10);
        const rot = isList ? 0 : dir * (0.45 + ((seed * 3) % 7) * 0.08);
        const scale = isList ? 1 : 0.985;
        const delay = Math.min(220, staggerIdx * (isList ? 26 : 34));

        const anim = el.animate(
            [
                {
                    opacity: 0,
                    transform: `translate3d(${dx.toFixed(1)}px, ${dy.toFixed(1)}px, 0) rotate(${rot.toFixed(2)}deg) scale(${scale})`,
                },
                {
                    opacity: 1,
                    transform: 'translate3d(0, 0, 0) rotate(0deg) scale(1)',
                },
            ],
            {
                duration: isList ? 420 : 520,
                delay,
                easing: 'cubic-bezier(0.16, 1, 0.3, 1)',
                fill: 'backwards',
            },
        );
        anim.onfinish = () => {
            el.style.opacity = '';
            el.style.transform = '';
        };
    }

    function runScatterReveal(resetAll) {
        const isGridVisible = gridView && !gridView.hidden;
        const isListVisible = listView && !listView.hidden;
        if (!isGridVisible && !isListVisible) return;

        const isList = isListVisible;
        const selector = isList ? '#studioList .st-row:not([hidden])' : '#studioGrid .st-card:not([hidden])';
        const visibleNodes = Array.from(document.querySelectorAll(selector));
        if (!visibleNodes.length) return;

        const isSearching = Boolean(searchInput && searchInput.value.trim());
        if (reducedMotion.matches || typeof IntersectionObserver === 'undefined' || isSearching) {
            visibleNodes.forEach((n) => {
                n.classList.remove('st-scatter-pending');
                n.dataset.scatterDone = '1';
            });
            return;
        }

        if (scatterObserver) {
            scatterObserver.disconnect();
            scatterObserver = null;
        }
        scatterBatchQueue.length = 0;
        if (scatterBatchRaf) {
            cancelAnimationFrame(scatterBatchRaf);
            scatterBatchRaf = 0;
        }

        function flushScatterBatch() {
            scatterBatchRaf = 0;
            const batch = scatterBatchQueue.slice();
            scatterBatchQueue.length = 0;
            batch.sort((a, b) => {
                const ra = a.getBoundingClientRect();
                const rb = b.getBoundingClientRect();
                if (Math.abs(ra.top - rb.top) > 12) return ra.top - rb.top;
                return ra.left - rb.left;
            });
            batch.forEach((el, i) => animateStudioScatter(el, i, isList));
        }

        const viewportH = window.innerHeight || 900;
        const toObserve = [];
        let initialIdx = 0;

        visibleNodes.forEach((node, idx) => {
            node.dataset.scatterIdx = String(idx);
            if (resetAll) {
                delete node.dataset.scatterDone;
            }
            if (node.dataset.scatterDone === '1') {
                node.classList.remove('st-scatter-pending');
                return;
            }
            const rect = node.getBoundingClientRect();
            if (rect.top < viewportH * 0.96 && rect.bottom > 0) {
                node.classList.add('st-scatter-pending');
                animateStudioScatter(node, initialIdx++, isList);
            } else {
                node.classList.add('st-scatter-pending');
                toObserve.push(node);
            }
        });

        if (!toObserve.length) return;

        scatterObserver = new IntersectionObserver(
            (entries) => {
                entries.forEach((entry) => {
                    if (!entry.isIntersecting) return;
                    const target = entry.target;
                    scatterObserver.unobserve(target);
                    if (target.dataset.scatterDone === '1') return;
                    scatterBatchQueue.push(target);
                });
                if (scatterBatchQueue.length && !scatterBatchRaf) {
                    scatterBatchRaf = requestAnimationFrame(flushScatterBatch);
                }
            },
            { rootMargin: '0px 0px -36px 0px', threshold: 0.02 },
        );

        toObserve.forEach((node) => scatterObserver.observe(node));
    }

    // Hover HUD helper (used by WebGL2 Canvas engine)
    function updateCanvasHud(item) {
        if (!canvasHud || !hudTitle || !hudMeta) return;
        if (!item) {
            canvasHud.hidden = true;
            return;
        }
        hudTitle.textContent = item.name || '';
        hudMeta.textContent = '';

        const parts = [];
        if (item.year) parts.push(String(item.year));
        if (item.format_label) parts.push(item.format_label);
        if (item.score_display) parts.push(`★ ${item.score_display}`);

        parts.forEach((part, idx) => {
            if (idx > 0) {
                const sep = document.createElement('span');
                sep.className = 'st-sep';
                sep.setAttribute('aria-hidden', 'true');
                sep.textContent = '·';
                hudMeta.appendChild(sep);
            }
            const seg = document.createElement('span');
            seg.textContent = part;
            hudMeta.appendChild(seg);
        });

        if (item.in_library) {
            if (parts.length > 0) {
                const sep = document.createElement('span');
                sep.className = 'st-sep';
                sep.setAttribute('aria-hidden', 'true');
                sep.textContent = '·';
                hudMeta.appendChild(sep);
            }
            const libSpan = document.createElement('span');
            libSpan.className = 'st-hud-lib';
            libSpan.textContent = 'In Library';
            hudMeta.appendChild(libSpan);
        }

        canvasHud.hidden = false;
    }

    // Focus Overlay controller (used by WebGL2 Canvas engine on poster click)
    function openFocusOverlay(item) {
        if (!focusOverlay || !item) return;

        if (focusStatus) {
            focusStatus.textContent = item.in_library ? 'In Library' : 'Outside Library';
            focusStatus.classList.toggle('is-local', Boolean(item.in_library));
        }
        if (focusTitle) {
            focusTitle.textContent = item.name || '';
        }
        if (focusMeta) {
            const parts = [];
            if (item.format_label) parts.push(item.format_label);
            if (item.episodes) parts.push(`${item.episodes} ep`);
            if (item.season_label && item.year) {
                parts.push(`${item.season_label} ${item.year}`);
            } else if (item.year) {
                parts.push(String(item.year));
            }
            if (item.score_display) parts.push(`★ ${item.score_display}`);
            if (item.status_label) parts.push(item.status_label);
            focusMeta.textContent = parts.join(' · ');
        }
        if (focusSynopsis) {
            focusSynopsis.textContent = item.synopsis || '';
        }
        if (focusPrimaryLink) {
            if (item.detail_url) {
                focusPrimaryLink.hidden = false;
                focusPrimaryLink.href = item.detail_url;
                focusPrimaryLink.textContent = item.in_library ? 'Open Anime →' : 'Anime Info ↗';
            } else {
                focusPrimaryLink.hidden = true;
            }
        }

        focusOverlay.hidden = false;
        focusOverlay.focus({ preventScroll: true });
    }

    function closeFocusOverlay() {
        if (!focusOverlay || focusOverlay.hidden) return;
        focusOverlay.hidden = true;
        if (canvasEngine && typeof canvasEngine.clearFocus === 'function') {
            canvasEngine.clearFocus();
        }
    }

    function ensureCanvasEngine() {
        if (canvasEngine || !canUseCanvas || !webglCanvas) return canvasEngine;
        try {
            canvasEngine = window.AniBaseStudioCanvas({
                canvas: webglCanvas,
                stage: canvasStage,
                onHover: updateCanvasHud,
                onSelect: openFocusOverlay,
                onCloseFocus: closeFocusOverlay,
                reducedMotion: reducedMotion.matches,
            });
        } catch (_err) {
            canvasEngine = null;
        }
        return canvasEngine;
    }

    function setView(nextView, options) {
        const opts = options || {};
        let resolved = nextView;
        if (resolved === 'canvas' && !canUseCanvas) {
            resolved = 'grid';
        }
        state.view = resolved;

        if (viewSwitcher) {
            viewSwitcher.querySelectorAll('[data-studio-view]').forEach((btn) => {
                const active = btn.dataset.studioView === resolved;
                btn.classList.toggle('active', active);
                btn.setAttribute('aria-selected', String(active));
            });
        }

        syncActiveDisplay({ skipScatter: opts.skipScatter, resetScatter: true });
    }

    function applyAll(resetScatter) {
        const items = computeFilteredItems();
        renderGridAndList(items);
        closeFocusOverlay();
        updateCanvasHud(null);
        syncActiveDisplay({ resetScatter: Boolean(resetScatter) });
    }

    // Dropdown helpers
    function closeDropdowns() {
        [
            [formatTrigger, formatMenu],
            [sortTrigger, sortMenu],
        ].forEach(([trigger, menu]) => {
            if (trigger) trigger.setAttribute('aria-expanded', 'false');
            if (menu) menu.hidden = true;
        });
    }

    function bindDropdown(trigger, menu, labelEl, attrName, onSelect) {
        if (!trigger || !menu) return;
        trigger.addEventListener('click', (e) => {
            e.stopPropagation();
            const isOpen = !menu.hidden;
            closeDropdowns();
            if (!isOpen) {
                menu.hidden = false;
                trigger.setAttribute('aria-expanded', 'true');
            }
        });

        menu.querySelectorAll(`[data-${attrName}]`).forEach((opt) => {
            opt.addEventListener('click', (e) => {
                e.stopPropagation();
                const val = opt.getAttribute(`data-${attrName}`);
                menu.querySelectorAll(`[data-${attrName}]`).forEach((other) => {
                    const active = other === opt;
                    other.classList.toggle('is-active', active);
                    other.setAttribute('aria-selected', String(active));
                });
                if (labelEl) {
                    const firstSpan = opt.querySelector('span');
                    labelEl.textContent = firstSpan ? firstSpan.textContent : opt.textContent.trim();
                }
                closeDropdowns();
                onSelect(val);
            });
        });
    }

    bindDropdown(formatTrigger, formatMenu, formatLabel, 'studio-format', (val) => {
        state.format = val || 'all';
        applyAll(true);
    });

    bindDropdown(sortTrigger, sortMenu, sortLabel, 'studio-sort', (val) => {
        state.sort = val || 'popularity';
        applyAll(true);
    });

    document.addEventListener('click', closeDropdowns);

    // Scope switcher
    if (scopeSwitcher) {
        scopeSwitcher.querySelectorAll('[data-studio-scope]').forEach((btn) => {
            btn.addEventListener('click', () => {
                state.scope = btn.dataset.studioScope || 'all';
                scopeSwitcher.querySelectorAll('[data-studio-scope]').forEach((other) => {
                    const active = other === btn;
                    other.classList.toggle('active', active);
                    other.setAttribute('aria-selected', String(active));
                });
                applyAll(true);
            });
        });
    }

    // View switcher
    if (viewSwitcher) {
        viewSwitcher.querySelectorAll('[data-studio-view]').forEach((btn) => {
            btn.addEventListener('click', () => {
                if (btn.disabled) return;
                const next = btn.dataset.studioView || 'grid';
                if (next === state.view) return;
                setView(next);
            });
        });
    }

    function setSearchOpen(open) {
        if (!searchWrap) return;
        searchWrap.classList.toggle('is-open', open);
        if (searchTrigger) searchTrigger.setAttribute('aria-expanded', String(open));
    }

    if (searchTrigger && searchInput) {
        searchTrigger.addEventListener('click', (e) => {
            e.stopPropagation();
            const isOpen = searchWrap && searchWrap.classList.contains('is-open');
            if (isOpen && !searchInput.value.trim()) {
                setSearchOpen(false);
                searchInput.blur();
            } else {
                setSearchOpen(true);
                searchInput.focus();
            }
        });
    }

    // Search input
    if (searchInput) {
        searchInput.addEventListener('input', () => {
            state.query = searchInput.value || '';
            if (searchClear) searchClear.hidden = state.query.length === 0;
            applyAll(false);
        });

        searchInput.addEventListener('blur', () => {
            if (!searchInput.value.trim()) {
                setSearchOpen(false);
            }
        });

        searchInput.addEventListener('keydown', (e) => {
            if (e.key === 'Escape') {
                if (searchInput.value) {
                    searchInput.value = '';
                    state.query = '';
                    if (searchClear) searchClear.hidden = true;
                    applyAll(false);
                }
                setSearchOpen(false);
                searchInput.blur();
            }
        });
    }

    if (searchClear && searchInput) {
        searchClear.addEventListener('click', () => {
            searchInput.value = '';
            state.query = '';
            searchClear.hidden = true;
            searchInput.focus();
            applyAll(false);
        });
    }

    // Reset Filters
    if (resetFiltersBtn) {
        resetFiltersBtn.addEventListener('click', () => {
            state.scope = 'all';
            state.format = 'all';
            state.query = '';
            if (searchInput) searchInput.value = '';
            if (searchClear) searchClear.hidden = true;
            if (scopeSwitcher) {
                scopeSwitcher.querySelectorAll('[data-studio-scope]').forEach((btn) => {
                    const active = btn.dataset.studioScope === 'all';
                    btn.classList.toggle('active', active);
                    btn.setAttribute('aria-selected', String(active));
                });
            }
            if (formatMenu && formatLabel) {
                formatLabel.textContent = 'All Formats';
                formatMenu.querySelectorAll('[data-studio-format]').forEach((opt) => {
                    const active = opt.dataset.studioFormat === 'all';
                    opt.classList.toggle('is-active', active);
                    opt.setAttribute('aria-selected', String(active));
                });
            }
            applyAll(true);
        });
    }

    // Focus Overlay close handlers (click scrim/Close button or wheel scroll)
    if (focusOverlay) {
        focusOverlay.querySelectorAll('[data-focus-close]').forEach((el) => {
            el.addEventListener('click', closeFocusOverlay);
        });
        focusOverlay.addEventListener(
            'wheel',
            (e) => {
                if (!focusOverlay.hidden) {
                    e.preventDefault();
                    closeFocusOverlay();
                }
            },
            { passive: false },
        );
    }

    // Full-row click navigation in Tabular List mode
    if (listContainer) {
        listContainer.addEventListener('click', (e) => {
            if (e.target.closest('a, button')) return;
            const row = e.target.closest('.st-row');
            if (!row) return;
            const url = row.dataset.detailUrl;
            if (url) {
                window.location.href = url;
            }
        });
    }

    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
            closeDropdowns();
            closeFocusOverlay();
        }
    });

    window.addEventListener('pagehide', () => {
        if (canvasEngine && typeof canvasEngine.destroy === 'function') {
            canvasEngine.destroy();
            canvasEngine = null;
        }
    });

    // Floating Kinetic Anime Preview Card (Desktop List Mode Hover)
    function initStudioListHoverPreview() {
        const preview = document.getElementById('studioListPreview');
        if (!preview || !listContainer) return;
        if (window.matchMedia('(hover: none), (pointer: coarse)').matches) return;

        const imgEl = document.getElementById('stPreviewImg');
        const badgeEl = document.getElementById('stPreviewBadge');
        const titleEl = document.getElementById('stPreviewTitle');
        const synopsisEl = document.getElementById('stPreviewSynopsis');
        const metaEl = document.getElementById('stPreviewMeta');

        const catalogByIndex = new Map();
        catalog.forEach((it) => catalogByIndex.set(it.index, it));

        let activeRow = null;
        let rafId = 0;
        let targetX = 0;
        let targetY = 0;
        let curX = 0;
        let curY = 0;
        let lastX = 0;
        let initialized = false;

        const CARD_W = 228;
        const CARD_H = 385;
        const OFFSET_X = 24;
        const OFFSET_Y = -64;

        function clampPos(x, y) {
            const vw = window.innerWidth;
            const vh = window.innerHeight;
            let px = x + OFFSET_X;
            let py = y + OFFSET_Y;
            if (px + CARD_W + 16 > vw) {
                px = x - CARD_W - OFFSET_X;
            }
            px = Math.max(12, Math.min(vw - CARD_W - 12, px));
            py = Math.max(12, Math.min(vh - CARD_H - 12, py));
            return { px, py };
        }

        function tick() {
            if (!activeRow) {
                rafId = 0;
                return;
            }
            const lerp = reducedMotion.matches ? 1 : 0.16;
            curX += (targetX - curX) * lerp;
            curY += (targetY - curY) * lerp;
            const vx = curX - lastX;
            lastX = curX;
            const rot = reducedMotion.matches ? 0 : Math.max(-5, Math.min(5, vx * 0.22));
            preview.style.transform = `translate3d(${curX.toFixed(1)}px, ${curY.toFixed(1)}px, 0) rotate(${rot.toFixed(2)}deg)`;
            rafId = requestAnimationFrame(tick);
        }

        function showPreview(row, e) {
            if (listView && listView.hidden) return;
            const item = catalogByIndex.get(Number(row.dataset.catalogIndex));
            if (!item) return;

            const poster = item.poster || '/static/arcana.jpg';
            if (imgEl && imgEl.getAttribute('src') !== poster) {
                imgEl.src = poster;
            }
            if (titleEl) titleEl.textContent = item.name || '';
            if (synopsisEl) synopsisEl.textContent = item.synopsis || '';
            if (badgeEl) {
                if (item.in_library) {
                    badgeEl.textContent = 'In Library';
                    badgeEl.classList.add('is-library');
                } else if (item.score_display) {
                    badgeEl.textContent = `★ ${item.score_display}`;
                    badgeEl.classList.remove('is-library');
                } else {
                    badgeEl.textContent = '';
                    badgeEl.classList.remove('is-library');
                }
            }
            if (metaEl) {
                const parts = [];
                if (item.format_label) parts.push(item.format_label);
                if (item.episodes) parts.push(`${item.episodes} ep`);
                if (item.year) parts.push(String(item.year));
                if (item.in_library && item.score_display) parts.push(`★ ${item.score_display}`);
                metaEl.textContent = parts.join(' · ');
            }

            const { px, py } = clampPos(e.clientX, e.clientY);
            targetX = px;
            targetY = py;
            if (!initialized || !activeRow) {
                curX = px;
                curY = py;
                lastX = px;
                initialized = true;
                preview.style.transform = `translate3d(${curX.toFixed(1)}px, ${curY.toFixed(1)}px, 0)`;
            }

            activeRow = row;
            preview.classList.add('is-visible');
            if (!rafId) rafId = requestAnimationFrame(tick);
        }

        function hidePreview() {
            activeRow = null;
            preview.classList.remove('is-visible');
        }

        listContainer.addEventListener('pointerover', (e) => {
            if (e.pointerType === 'touch') return;
            const row = e.target.closest('.st-row');
            if (!row || row === activeRow) return;
            showPreview(row, e);
        });

        listContainer.addEventListener('pointermove', (e) => {
            if (e.pointerType === 'touch' || !activeRow) return;
            const { px, py } = clampPos(e.clientX, e.clientY);
            targetX = px;
            targetY = py;
        });

        listContainer.addEventListener('pointerleave', hidePreview);
        window.addEventListener('scroll', hidePreview, { passive: true });
        window.addEventListener('blur', hidePreview);
    }

    // Initial render
    computeFilteredItems();
    renderGridAndList(state.filtered);
    setView(getDefaultView());
    initStudioListHoverPreview();
})();
