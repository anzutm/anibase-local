/* MAL Profile v2 interactive controller: refresh, +1 progress, filter/sort, and Grid/List view. */
document.addEventListener('DOMContentLoaded', () => {
    const pageRoot = document.getElementById('malProfilePage');
    const refreshUrl = pageRoot?.dataset.refreshUrl || '/api/mal/refresh-profile';
    const updateUrl = pageRoot?.dataset.updateUrl || '/api/mal/update-progress';

    // 1. Render distribution segments & episode progress bars
    document.querySelectorAll('.mal-dist-segment[data-percent]').forEach((el) => {
        const pct = Math.max(0, Math.min(100, parseFloat(el.dataset.percent || '0') || 0));
        el.style.width = `${pct}%`;
    });
    document.querySelectorAll('.mal-ep-progress-fill[data-progress]').forEach((el) => {
        const pct = Math.max(0, Math.min(100, parseFloat(el.dataset.progress || '0') || 0));
        el.style.width = `${pct}%`;
    });

    // 2. Defensive broken-poster handler
    document.querySelectorAll('.mal-poster-img').forEach((img) => {
        if (img.tagName !== 'IMG') return;
        img.addEventListener('error', () => {
            const wrap = img.closest('.mal-poster-wrap');
            if (wrap) wrap.classList.add('is-broken');
        }, { once: true });
    });

    // 3. Non-blocking inline status banner helper
    const statusBanner = document.getElementById('malStatusBanner');
    const statusBannerText = document.getElementById('malStatusBannerText');
    const statusBannerClose = document.getElementById('malStatusBannerClose');

    function showStatusBanner(message, tone = 'error') {
        if (!statusBanner || !statusBannerText) return;
        statusBanner.dataset.tone = tone;
        statusBannerText.textContent = message;
        statusBanner.hidden = false;
    }

    if (statusBannerClose && statusBanner) {
        statusBannerClose.addEventListener('click', () => {
            statusBanner.hidden = true;
        });
    }

    // 4. Refresh Profile
    const refreshBtn = document.getElementById('malRefreshBtn');
    if (refreshBtn) {
        refreshBtn.addEventListener('click', async () => {
            if (refreshBtn.disabled) return;
            refreshBtn.classList.add('is-loading');
            refreshBtn.setAttribute('aria-busy', 'true');
            refreshBtn.disabled = true;
            const label = refreshBtn.querySelector('span');
            const origLabel = label ? label.textContent : 'Refresh';
            if (label) label.textContent = 'Refreshing...';

            try {
                const response = await fetch(refreshUrl, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-Action-Token': window.ANIBASE_ACTION_TOKEN || '',
                    },
                    body: JSON.stringify({ action_token: window.ANIBASE_ACTION_TOKEN || '' }),
                });
                const res = await response.json().catch(() => ({}));
                if (response.ok && res.ok) {
                    window.location.reload();
                    return;
                }
                showStatusBanner(res.error || 'Could not refresh profile from MyAnimeList.', 'error');
            } catch (_) {
                showStatusBanner('Could not connect to AniBase server.', 'error');
            }

            refreshBtn.classList.remove('is-loading');
            refreshBtn.removeAttribute('aria-busy');
            refreshBtn.disabled = false;
            if (label) label.textContent = origLabel;
        });
    }

    // 5. Quick Increment (+1) episode buttons
    document.querySelectorAll('.mal-quick-inc').forEach((btn) => {
        btn.addEventListener('click', async (e) => {
            e.preventDefault();
            e.stopPropagation();
            if (btn.disabled) return;

            const malId = btn.getAttribute('data-mal-id');
            const currentEp = parseInt(btn.getAttribute('data-current-ep') || '0', 10);
            const newEp = currentEp + 1;

            btn.disabled = true;
            btn.setAttribute('aria-busy', 'true');
            btn.textContent = '...';

            try {
                const response = await fetch(updateUrl, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-Action-Token': window.ANIBASE_ACTION_TOKEN || '',
                    },
                    body: JSON.stringify({
                        mal_id: malId,
                        num_watched: newEp,
                        action_token: window.ANIBASE_ACTION_TOKEN || '',
                    }),
                });
                const result = await response.json().catch(() => ({}));
                if (response.ok && result.ok) {
                    btn.setAttribute('data-current-ep', String(newEp));
                    const countElem = document.getElementById(`ep-count-${malId}`);
                    if (countElem) countElem.textContent = String(newEp);

                    const card = btn.closest('.mal-card');
                    if (card) {
                        const totalEp = parseInt(card.getAttribute('data-total-ep') || '0', 10);
                        if (totalEp > 0) {
                            const pct = Math.min(100, Math.round((newEp / totalEp) * 1000) / 10);
                            card.setAttribute('data-progress', String(pct));
                            const fill = card.querySelector('.mal-ep-progress-fill');
                            if (fill) fill.style.width = `${pct}%`;
                        }
                    }
                } else {
                    showStatusBanner(result.error || 'Could not update episode count.', 'error');
                }
            } catch (_) {
                showStatusBanner('Network error while updating watch status.', 'error');
            } finally {
                btn.textContent = '+1';
                btn.disabled = false;
                btn.removeAttribute('aria-busy');
            }
        });
    });

    // 6. Client-side search, library filter, sort, and Grid/List view switcher
    const animeGrid = document.getElementById('malAnimeGrid');
    const searchExpand = document.getElementById('malSearchExpand');
    const searchToggle = document.getElementById('malSearchToggle');
    const searchInput = document.getElementById('malSearchInput');
    const sortSelect = document.getElementById('malSortSelect');
    const filterChips = document.querySelectorAll('.mal-filter-chip[data-lib-filter]');
    const visibleCountEl = document.getElementById('malVisibleCount');
    const filterEmptyEl = document.getElementById('malFilterEmptyState');
    const resetFiltersBtn = document.getElementById('malResetFilters');
    const viewButtons = document.querySelectorAll('.mal-view-btn[data-mal-view]');
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');

    // 7. Studio-style Scatter Reveal for Grid & List
    let scatterObserver = null;
    let scatterBatchQueue = [];
    let scatterBatchRaf = 0;

    function animateMalScatter(el, staggerIdx, isList) {
        if (!el || el.dataset.scatterDone === '1') return;
        el.dataset.scatterDone = '1';
        el.classList.remove('mal-scatter-pending');
        if (reducedMotion.matches || typeof el.animate !== 'function') return;

        const seed = Number(el.dataset.index || 0);
        const dir = seed % 2 === 0 ? 1 : -1;
        const dx = isList ? 0 : dir * (12 + ((seed * 7) % 14));
        const dy = isList ? 14 : 18 + ((seed * 5) % 10);
        const rot = isList ? 0 : dir * (0.45 + ((seed * 3) % 7) * 0.08);
        const delay = isList ? Math.min(180, staggerIdx * 24) : Math.min(220, staggerIdx * 34);

        const anim = el.animate(
            [
                {
                    opacity: 0,
                    transform: isList
                        ? `translate3d(0, ${dy}px, 0)`
                        : `translate3d(${dx.toFixed(1)}px, ${dy.toFixed(1)}px, 0) rotate(${rot.toFixed(2)}deg) scale(0.985)`,
                },
                {
                    opacity: 1,
                    transform: 'translate3d(0, 0, 0) rotate(0deg) scale(1)',
                },
            ],
            {
                duration: isList ? 380 : 520,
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

    function runMalScatterReveal(resetAll) {
        if (!animeGrid) return;
        const visibleCards = Array.from(animeGrid.querySelectorAll('.mal-card:not([hidden])'));
        if (!visibleCards.length) return;

        const isList = animeGrid.dataset.viewMode === 'list';
        const isSearching = Boolean(searchInput && searchInput.value.trim());
        if (reducedMotion.matches || typeof IntersectionObserver === 'undefined' || isSearching) {
            visibleCards.forEach((c) => {
                c.classList.remove('mal-scatter-pending');
                c.dataset.scatterDone = '1';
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
            batch.forEach((el, i) => animateMalScatter(el, i, isList));
        }

        scatterObserver = new IntersectionObserver(
            (entries) => {
                let queued = false;
                entries.forEach((entry) => {
                    if (!entry.isIntersecting) return;
                    scatterObserver.unobserve(entry.target);
                    if (entry.target.dataset.scatterDone === '1') return;
                    scatterBatchQueue.push(entry.target);
                    queued = true;
                });
                if (queued && !scatterBatchRaf) {
                    scatterBatchRaf = requestAnimationFrame(flushScatterBatch);
                }
            },
            { rootMargin: '0px 0px -24px 0px', threshold: 0.04 },
        );

        visibleCards.forEach((card) => {
            if (resetAll) {
                delete card.dataset.scatterDone;
                card.classList.add('mal-scatter-pending');
            }
            if (card.dataset.scatterDone !== '1') {
                card.classList.add('mal-scatter-pending');
                scatterObserver.observe(card);
            }
        });
    }

    const VIEW_STORAGE_KEY = 'anibase_mal_view_mode';
    if (animeGrid && viewButtons.length) {
        let savedView = 'grid';
        try {
            const stored = localStorage.getItem(VIEW_STORAGE_KEY);
            if (stored === 'grid' || stored === 'list') savedView = stored;
        } catch (_) {}

        function setViewMode(mode, shouldAnimate = false) {
            const next = mode === 'list' ? 'list' : 'grid';
            animeGrid.dataset.viewMode = next;
            viewButtons.forEach((btn) => {
                const active = btn.dataset.malView === next;
                btn.classList.toggle('is-active', active);
                btn.setAttribute('aria-pressed', String(active));
            });
            try {
                localStorage.setItem(VIEW_STORAGE_KEY, next);
            } catch (_) {}
            runMalScatterReveal(shouldAnimate);
        }

        setViewMode(savedView, true);
        viewButtons.forEach((btn) => {
            btn.addEventListener('click', () => setViewMode(btn.dataset.malView, true));
        });
    } else if (animeGrid) {
        runMalScatterReveal(true);
    }

    if (animeGrid) {
        let activeLibFilter = 'all';
        const allCards = Array.from(animeGrid.querySelectorAll('.mal-card'));

        function applyCollectionFilters() {
            const query = (searchInput ? searchInput.value : '').trim().toLowerCase();
            const sortMode = sortSelect ? sortSelect.value : 'default';

            const sorted = [...allCards].sort((a, b) => {
                if (sortMode === 'score-desc') {
                    return (parseFloat(b.dataset.score || '0') - parseFloat(a.dataset.score || '0'))
                        || (parseInt(a.dataset.index || '0', 10) - parseInt(b.dataset.index || '0', 10));
                }
                if (sortMode === 'title-asc') {
                    return (a.dataset.title || '').localeCompare(b.dataset.title || '');
                }
                if (sortMode === 'progress-desc') {
                    return (parseFloat(b.dataset.progress || '0') - parseFloat(a.dataset.progress || '0'))
                        || (parseInt(a.dataset.index || '0', 10) - parseInt(b.dataset.index || '0', 10));
                }
                return parseInt(a.dataset.index || '0', 10) - parseInt(b.dataset.index || '0', 10);
            });

            let shown = 0;
            const frag = document.createDocumentFragment();
            sorted.forEach((card) => {
                const matchesQuery = !query || (card.dataset.title || '').includes(query);
                const isLocal = card.dataset.inLibrary === '1';
                const matchesLib =
                    activeLibFilter === 'all' ||
                    (activeLibFilter === 'local' && isLocal) ||
                    (activeLibFilter === 'external' && !isLocal);

                const visible = matchesQuery && matchesLib;
                card.hidden = !visible;
                if (visible) shown += 1;
                frag.appendChild(card);
            });
            animeGrid.appendChild(frag);

            if (visibleCountEl) {
                visibleCountEl.textContent = `${shown} ${shown === 1 ? 'title' : 'titles'}`;
            }
            if (filterEmptyEl) {
                filterEmptyEl.hidden = shown > 0;
            }
            runMalScatterReveal(false);
        }

        if (searchToggle && searchExpand && searchInput) {
            searchToggle.addEventListener('click', () => {
                const isOpen = searchExpand.classList.toggle('is-open');
                searchToggle.setAttribute('aria-expanded', String(isOpen));
                if (isOpen) {
                    searchInput.focus();
                } else if (searchInput.value) {
                    searchInput.value = '';
                    applyCollectionFilters();
                }
            });

            searchInput.addEventListener('blur', () => {
                if (!searchInput.value.trim()) {
                    searchExpand.classList.remove('is-open');
                    searchToggle.setAttribute('aria-expanded', 'false');
                }
            });

            searchInput.addEventListener('keydown', (e) => {
                if (e.key === 'Escape') {
                    if (searchInput.value) {
                        searchInput.value = '';
                        applyCollectionFilters();
                    } else {
                        searchExpand.classList.remove('is-open');
                        searchToggle.setAttribute('aria-expanded', 'false');
                        searchToggle.focus();
                    }
                }
            });
        }

        if (searchInput) {
            searchInput.addEventListener('input', applyCollectionFilters);
        }
        if (sortSelect) {
            sortSelect.addEventListener('change', applyCollectionFilters);
        }
        filterChips.forEach((chip) => {
            chip.addEventListener('click', () => {
                filterChips.forEach((c) => c.classList.remove('active'));
                chip.classList.add('active');
                activeLibFilter = chip.dataset.libFilter || 'all';
                applyCollectionFilters();
            });
        });

        if (resetFiltersBtn) {
            resetFiltersBtn.addEventListener('click', () => {
                if (searchInput) searchInput.value = '';
                if (searchExpand && searchToggle) {
                    searchExpand.classList.remove('is-open');
                    searchToggle.setAttribute('aria-expanded', 'false');
                }
                if (sortSelect) sortSelect.value = 'default';
                activeLibFilter = 'all';
                filterChips.forEach((c) => c.classList.toggle('active', c.dataset.libFilter === 'all'));
                applyCollectionFilters();
            });
        }
    }

    const backToTopBtn = document.getElementById('malBackToTop');
    if (backToTopBtn) {
        backToTopBtn.addEventListener('click', () => {
            const behavior = reducedMotion.matches ? 'auto' : 'smooth';
            window.scrollTo({ top: 0, behavior });
        });
    }

    // 8. Floating Kinetic Cursor Preview Card (Desktop List Mode Hover)
    (function initMalListPreview() {
        const preview = document.getElementById('malListPreview');
        if (!preview || !animeGrid) return;
        if (window.matchMedia('(hover: none), (pointer: coarse)').matches) return;

        const imgEl = document.getElementById('malPreviewImg');
        const badgeEl = document.getElementById('malPreviewBadge');
        const titleEl = document.getElementById('malPreviewTitle');
        const metaEl = document.getElementById('malPreviewMeta');

        let activeCard = null;
        let rafId = 0;
        let targetX = 0;
        let targetY = 0;
        let curX = 0;
        let curY = 0;
        let lastX = 0;
        let initialized = false;

        const CARD_W = 228;
        const CARD_H = 365;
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
            if (!activeCard) {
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

        function showPreview(card, e) {
            if (animeGrid.dataset.viewMode !== 'list') return;
            const img = card.querySelector('.mal-poster-img');
            const poster = img?.getAttribute('src') || '/static/img/arcana.jpg';
            if (imgEl && imgEl.getAttribute('src') !== poster) {
                imgEl.src = poster;
            }
            if (titleEl) {
                titleEl.textContent = card.querySelector('.mal-anime-title')?.textContent?.trim() || '';
            }
            if (metaEl) {
                metaEl.textContent = card.querySelector('.mal-anime-sub')?.textContent?.replace(/\s+/g, ' ').trim() || '';
            }
            if (badgeEl) {
                const inLib = card.dataset.inLibrary === '1';
                const score = parseFloat(card.dataset.score || '0');
                badgeEl.classList.toggle('is-library', inLib);
                if (inLib) {
                    badgeEl.textContent = 'In Library';
                } else if (score > 0) {
                    badgeEl.textContent = `\u2605 ${score}`;
                } else {
                    badgeEl.textContent = '';
                }
            }

            const pos = clampPos(e.clientX, e.clientY);
            targetX = pos.px;
            targetY = pos.py;
            if (!initialized || activeCard !== card) {
                if (!initialized) {
                    curX = pos.px;
                    curY = pos.py;
                    lastX = curX;
                    initialized = true;
                }
                preview.style.transform = `translate3d(${curX.toFixed(1)}px, ${curY.toFixed(1)}px, 0)`;
            }
            activeCard = card;
            preview.classList.add('is-visible');
            if (!rafId) rafId = requestAnimationFrame(tick);
        }

        function hidePreview() {
            activeCard = null;
            preview.classList.remove('is-visible');
        }

        animeGrid.addEventListener('pointerover', (e) => {
            if (animeGrid.dataset.viewMode !== 'list') return;
            const card = e.target.closest('.mal-card');
            if (!card || !animeGrid.contains(card) || card.hidden) return;
            if (card === activeCard) return;
            showPreview(card, e);
        });

        animeGrid.addEventListener('pointermove', (e) => {
            if (!activeCard || animeGrid.dataset.viewMode !== 'list') return;
            const pos = clampPos(e.clientX, e.clientY);
            targetX = pos.px;
            targetY = pos.py;
        });

        animeGrid.addEventListener('pointerleave', hidePreview);
        window.addEventListener('scroll', hidePreview, { passive: true });
    })();
});
