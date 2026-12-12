/* ==========================================================================
   AniBase v2 — Seiyuu Editorial Dossier Controller
   Unified handler for bio toggle, scope tabs, search, sort, view mode,
   progressive pagination, and broken-image fallback recovery.
   ========================================================================== */
(function () {
    'use strict';

    const VIEW_STORAGE_KEY = 'anibase_seiyuu_view_mode';
    const INITIAL_OTHER_LIMIT = 24;

    function initBrokenImageRecovery() {
        document.querySelectorAll('.sy-portrait img, .sy-role-character img').forEach((img) => {
            if (img.complete && img.naturalWidth === 0) {
                img.hidden = true;
                const fallback = img.nextElementSibling;
                if (fallback) fallback.hidden = false;
            }
        });
    }

    function initBioToggle() {
        const bio = document.getElementById('seiyuuBio');
        const toggle = document.getElementById('seiyuuBioToggle');
        if (!bio || !toggle) return;

        if (bio.scrollHeight <= bio.clientHeight + 4) {
            toggle.hidden = true;
            bio.classList.add('is-expanded');
            return;
        }

        toggle.addEventListener('click', () => {
            const expanded = bio.classList.toggle('is-expanded');
            toggle.textContent = expanded ? 'Show less' : 'Show more';
            toggle.setAttribute('aria-expanded', String(expanded));
        });
    }

    function initRolesBrowser() {
        const grid = document.getElementById('seiyuuRolesGrid');
        if (!grid) return;

        const scopeButtons = Array.from(document.querySelectorAll('.sy-scope-btn[data-sy-tab]'));
        const searchInput = document.getElementById('seiyuuRoleSearch');
        const searchClear = document.getElementById('seiyuuSearchClear');
        const visibleCountEl = document.getElementById('seiyuuVisibleCount');
        const emptyEl = document.getElementById('seiyuuFilterEmpty');
        const resetBtn = document.getElementById('seiyuuResetFilter');
        const loadMoreWrap = document.getElementById('seiyuuLoadMoreWrap');
        const loadMoreBtn = document.getElementById('seiyuuLoadMore');

        const sortDropdown = document.getElementById('seiyuuSortDropdown');
        const sortTrigger = document.getElementById('seiyuuSortTrigger');
        const sortLabel = document.getElementById('seiyuuSortLabel');
        const sortMenu = document.getElementById('seiyuuSortMenu');
        const sortOptions = Array.from(document.querySelectorAll('.sy-sort-option[data-sy-sort]'));
        const viewButtons = Array.from(document.querySelectorAll('.sy-view-btn[data-sy-view]'));

        const allCards = Array.from(grid.querySelectorAll('.sy-role'));
        const reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        let activeTab = 'all';
        let activeSort = 'default';
        let expandedAll = false;
        let scatterObserver = null;
        let scatterBatchQueue = [];
        let scatterBatchRaf = null;

        function animateRoleScatter(card, staggerIdx) {
            if (!card || card.dataset.scatterDone === '1') return;
            card.dataset.scatterDone = '1';
            card.classList.remove('sy-scatter-pending');
            if (reduceMotion || typeof card.animate !== 'function') return;

            const seed = Number(card.dataset.scatterIdx || 0);
            const dir = (seed % 2 === 0) ? 1 : -1;
            const dx = dir * (12 + ((seed * 7) % 14));
            const dy = 18 + ((seed * 5) % 10);
            const rot = dir * (0.45 + ((seed * 3) % 7) * 0.08);
            const delay = Math.min(220, staggerIdx * 34);

            const anim = card.animate([
                {
                    opacity: 0,
                    transform: `translate3d(${dx.toFixed(1)}px, ${dy.toFixed(1)}px, 0) rotate(${rot.toFixed(2)}deg) scale(0.985)`
                },
                {
                    opacity: 1,
                    transform: 'translate3d(0, 0, 0) rotate(0deg) scale(1)'
                }
            ], {
                duration: 520,
                delay,
                easing: 'cubic-bezier(0.16, 1, 0.3, 1)',
                fill: 'backwards'
            });
            anim.onfinish = () => {
                card.style.opacity = '';
                card.style.transform = '';
            };
        }

        function flushScatterBatch() {
            scatterBatchRaf = null;
            const batch = scatterBatchQueue.slice();
            scatterBatchQueue.length = 0;
            batch.sort((a, b) => a.getBoundingClientRect().top - b.getBoundingClientRect().top);
            batch.forEach((card, i) => animateRoleScatter(card, i));
        }

        function setupRoleScatter(resetAll = false) {
            const visibleCards = Array.from(grid.querySelectorAll('.sy-role')).filter((c) => !c.hidden);
            const isSearching = Boolean(searchInput && searchInput.value.trim());

            if (reduceMotion || !('IntersectionObserver' in window) || isSearching) {
                visibleCards.forEach((c) => {
                    c.classList.remove('sy-scatter-pending');
                    c.dataset.scatterDone = '1';
                });
                return;
            }

            if (scatterObserver) {
                scatterObserver.disconnect();
                scatterObserver = null;
            }
            scatterBatchQueue.length = 0;

            const viewportH = window.innerHeight || 900;
            const toObserve = [];
            let initialIdx = 0;

            visibleCards.forEach((card, idx) => {
                card.dataset.scatterIdx = String(idx);
                if (resetAll) {
                    delete card.dataset.scatterDone;
                }
                if (card.dataset.scatterDone === '1') {
                    card.classList.remove('sy-scatter-pending');
                    return;
                }
                const rect = card.getBoundingClientRect();
                if (rect.top < viewportH * 0.96 && rect.bottom > 0) {
                    card.classList.add('sy-scatter-pending');
                    animateRoleScatter(card, initialIdx++);
                } else {
                    card.classList.add('sy-scatter-pending');
                    toObserve.push(card);
                }
            });

            if (toObserve.length === 0) return;

            scatterObserver = new IntersectionObserver((entries) => {
                entries.forEach((entry) => {
                    if (!entry.isIntersecting) return;
                    const card = entry.target;
                    scatterObserver.unobserve(card);
                    scatterBatchQueue.push(card);
                });
                if (scatterBatchQueue.length > 0 && !scatterBatchRaf) {
                    scatterBatchRaf = window.requestAnimationFrame(flushScatterBatch);
                }
            }, { rootMargin: '0px 0px -36px 0px', threshold: 0.02 });

            toObserve.forEach((card) => scatterObserver.observe(card));
        }

        function setViewMode(mode) {
            const safeMode = mode === 'grid' ? 'grid' : 'list';
            grid.dataset.viewMode = safeMode;
            viewButtons.forEach((btn) => {
                const isActive = btn.dataset.syView === safeMode;
                btn.classList.toggle('active', isActive);
                btn.setAttribute('aria-pressed', String(isActive));
            });
            try {
                window.localStorage.setItem(VIEW_STORAGE_KEY, safeMode);
            } catch (_) {
                // Ignore storage quota / private mode restrictions
            }
        }

        function sortCards(mode) {
            const sorted = allCards.slice().sort((a, b) => {
                const idxA = Number(a.dataset.roleIndex || 0);
                const idxB = Number(b.dataset.roleIndex || 0);
                if (mode === 'default') return idxA - idxB;

                const yearA = Number(a.dataset.roleYear || 0);
                const yearB = Number(b.dataset.roleYear || 0);
                if (mode === 'newest') {
                    if (yearA !== yearB) {
                        if (yearA === 0) return 1;
                        if (yearB === 0) return -1;
                        return yearB - yearA;
                    }
                    return idxA - idxB;
                }
                if (mode === 'oldest') {
                    if (yearA !== yearB) {
                        if (yearA === 0) return 1;
                        if (yearB === 0) return -1;
                        return yearA - yearB;
                    }
                    return idxA - idxB;
                }
                if (mode === 'alpha') {
                    const titleA = a.dataset.roleTitle || '';
                    const titleB = b.dataset.roleTitle || '';
                    const cmp = titleA.localeCompare(titleB);
                    if (cmp !== 0) return cmp;
                    return (a.dataset.roleChar || '').localeCompare(b.dataset.roleChar || '');
                }
                return idxA - idxB;
            });

            const frag = document.createDocumentFragment();
            sorted.forEach((card) => frag.appendChild(card));
            grid.appendChild(frag);
        }

        function applyFilters() {
            const query = searchInput ? searchInput.value.trim().toLowerCase() : '';
            if (searchClear) searchClear.hidden = query.length === 0;

            const isUnfilteredDefault = activeTab === 'all' && !query && activeSort === 'default';
            let totalMatching = 0;
            let otherShown = 0;
            let hiddenRemaining = 0;

            const orderedCards = Array.from(grid.querySelectorAll('.sy-role'));
            orderedCards.forEach((card) => {
                const group = card.dataset.roleGroup || 'other';
                const haystack = card.dataset.roleSearch || '';

                const matchesTab = activeTab === 'all' || group === activeTab;
                const matchesQuery = !query || haystack.includes(query);
                const matches = matchesTab && matchesQuery;

                if (!matches) {
                    card.hidden = true;
                    return;
                }

                totalMatching += 1;

                if (isUnfilteredDefault && !expandedAll && group === 'other') {
                    otherShown += 1;
                    if (otherShown > INITIAL_OTHER_LIMIT) {
                        card.hidden = true;
                        hiddenRemaining += 1;
                        return;
                    }
                }

                card.hidden = false;
            });

            if (visibleCountEl) {
                visibleCountEl.textContent = `${totalMatching} ${totalMatching === 1 ? 'role' : 'roles'}`;
            }

            if (emptyEl) {
                emptyEl.hidden = totalMatching > 0;
            }

            if (loadMoreWrap && loadMoreBtn) {
                if (hiddenRemaining > 0) {
                    loadMoreWrap.hidden = false;
                    loadMoreBtn.textContent = `Show ${hiddenRemaining} more ${hiddenRemaining === 1 ? 'role' : 'roles'}`;
                } else {
                    loadMoreWrap.hidden = true;
                }
            }
        }

        function closeSortMenu() {
            if (!sortMenu || !sortTrigger) return;
            sortMenu.hidden = true;
            sortTrigger.setAttribute('aria-expanded', 'false');
        }

        // Scope tab handlers
        scopeButtons.forEach((btn) => {
            btn.addEventListener('click', () => {
                activeTab = btn.dataset.syTab || 'all';
                scopeButtons.forEach((other) => {
                    const isActive = other === btn;
                    other.classList.toggle('active', isActive);
                    other.setAttribute('aria-selected', String(isActive));
                });
                applyFilters();
                setupRoleScatter(true);
            });
        });

        // Search handlers
        if (searchInput) {
            searchInput.addEventListener('input', () => {
                applyFilters();
                setupRoleScatter(false);
            });
        }

        if (searchClear && searchInput) {
            searchClear.addEventListener('click', () => {
                searchInput.value = '';
                searchInput.focus();
                applyFilters();
                setupRoleScatter(false);
            });
        }

        if (resetBtn) {
            resetBtn.addEventListener('click', () => {
                activeTab = 'all';
                activeSort = 'default';
                if (searchInput) searchInput.value = '';
                scopeButtons.forEach((btn) => {
                    const isAll = btn.dataset.syTab === 'all';
                    btn.classList.toggle('active', isAll);
                    btn.setAttribute('aria-selected', String(isAll));
                });
                sortOptions.forEach((opt) => {
                    const isDef = opt.dataset.sySort === 'default';
                    opt.classList.toggle('is-active', isDef);
                    opt.setAttribute('aria-selected', String(isDef));
                });
                if (sortLabel) sortLabel.textContent = 'Popularity';
                sortCards('default');
                applyFilters();
                setupRoleScatter(true);
            });
        }

        // Sort dropdown handlers
        if (sortTrigger && sortMenu) {
            sortTrigger.addEventListener('click', (e) => {
                e.stopPropagation();
                const willOpen = sortMenu.hidden;
                sortMenu.hidden = !willOpen;
                sortTrigger.setAttribute('aria-expanded', String(willOpen));
            });

            sortOptions.forEach((opt) => {
                opt.addEventListener('click', () => {
                    const nextSort = opt.dataset.sySort || 'default';
                    activeSort = nextSort;
                    if (sortLabel) sortLabel.textContent = opt.textContent.trim();
                    sortOptions.forEach((o) => {
                        const active = o === opt;
                        o.classList.toggle('is-active', active);
                        o.setAttribute('aria-selected', String(active));
                    });
                    closeSortMenu();
                    sortCards(nextSort);
                    applyFilters();
                    setupRoleScatter(true);
                });
            });

            document.addEventListener('click', (e) => {
                if (sortDropdown && !sortDropdown.contains(e.target)) {
                    closeSortMenu();
                }
            });

            document.addEventListener('keydown', (e) => {
                if (e.key === 'Escape') closeSortMenu();
            });
        }

        // View mode toggle handlers
        viewButtons.forEach((btn) => {
            btn.addEventListener('click', () => {
                setViewMode(btn.dataset.syView);
                setupRoleScatter(true);
            });
        });

        // Progressive pagination handler
        if (loadMoreBtn) {
            loadMoreBtn.addEventListener('click', () => {
                expandedAll = true;
                applyFilters();
                setupRoleScatter(false);
            });
        }

        // Restore saved view mode
        try {
            const savedView = window.localStorage.getItem(VIEW_STORAGE_KEY);
            if (savedView === 'grid' || savedView === 'list') {
                setViewMode(savedView);
            }
        } catch (_) {
            // Default to list view
        }

        applyFilters();
        setupRoleScatter(true);

        // Floating Kinetic Character Preview Card (List Mode Hover on fine pointers)
        const previewCard = document.getElementById('seiyuuCharPreview');
        const previewImg = document.getElementById('seiyuuPreviewImg');
        const previewFallback = document.getElementById('seiyuuPreviewFallback');
        const previewRole = document.getElementById('seiyuuPreviewRole');
        const previewChar = document.getElementById('seiyuuPreviewChar');
        const previewAnime = document.getElementById('seiyuuPreviewAnime');
        const previewMeta = document.getElementById('seiyuuPreviewMeta');
        const finePointer = window.matchMedia && window.matchMedia('(hover: hover) and (pointer: fine)').matches;

        if (previewCard && finePointer && !reduceMotion) {
            let previewActiveRow = null;
            let previewVisible = false;
            let previewRaf = null;
            let prevCurX = 0;
            let prevCurY = 0;
            let prevTargetX = 0;
            let prevTargetY = 0;
            let prevTilt = 0;

            const clampNum = (v, min, max) => Math.max(min, Math.min(max, v));

            function hidePreview() {
                previewActiveRow = null;
                previewVisible = false;
                previewCard.classList.remove('is-visible');
            }

            function updatePreviewData(row) {
                const imgUrl = row.dataset.charImg || '';
                const initial = row.dataset.charInitial || 'C';
                const charName = row.dataset.charDisplay || '';
                const animeName = row.dataset.animeDisplay || '';
                const roleNotes = row.dataset.roleNotes || '';
                const year = Number(row.dataset.roleYear) || 0;
                const fmt = row.dataset.mediaFormat || '';
                const isLocal = row.dataset.roleGroup === 'local';

                if (previewImg && previewFallback) {
                    if (imgUrl) {
                        previewFallback.hidden = true;
                        previewImg.hidden = false;
                        if (previewImg.dataset.src !== imgUrl) {
                            previewImg.dataset.src = imgUrl;
                            previewImg.src = imgUrl;
                        }
                    } else {
                        previewImg.hidden = true;
                        previewFallback.textContent = initial;
                        previewFallback.hidden = false;
                    }
                }
                if (previewRole) {
                    previewRole.textContent = roleNotes;
                    previewRole.classList.toggle('is-main', roleNotes.toLowerCase() === 'main');
                }
                if (previewChar) previewChar.textContent = charName;
                if (previewAnime) previewAnime.textContent = animeName;
                if (previewMeta) {
                    previewMeta.textContent = '';
                    const bits = [];
                    if (year) bits.push(String(year));
                    if (fmt) bits.push(fmt);
                    if (bits.length) {
                        previewMeta.appendChild(document.createTextNode(bits.join(' · ')));
                    }
                    if (isLocal) {
                        if (bits.length) previewMeta.appendChild(document.createTextNode(' · '));
                        const libSpan = document.createElement('span');
                        libSpan.className = 'is-lib';
                        libSpan.textContent = 'In Library';
                        previewMeta.appendChild(libSpan);
                    }
                }
            }

            if (previewImg && previewFallback) {
                previewImg.addEventListener('error', () => {
                    previewImg.hidden = true;
                    previewFallback.textContent = previewActiveRow ? (previewActiveRow.dataset.charInitial || 'C') : 'C';
                    previewFallback.hidden = false;
                });
            }

            function computeTarget(clientX, clientY) {
                const vw = window.innerWidth || 1280;
                const vh = window.innerHeight || 800;
                const cardW = 220;
                const cardH = previewCard.offsetHeight || 360;
                let x = clientX + 26;
                if (x + cardW + 16 > vw) {
                    x = Math.max(16, clientX - cardW - 26);
                }
                const y = clampNum(clientY - cardH * 0.42, 16, Math.max(16, vh - cardH - 16));
                return { x, y };
            }

            function previewTick() {
                previewRaf = null;
                if (!previewVisible) return;
                const dx = prevTargetX - prevCurX;
                const dy = prevTargetY - prevCurY;
                prevCurX += dx * 0.16;
                prevCurY += dy * 0.16;

                const targetTilt = clampNum(dx * 0.08, -5.0, 5.0);
                prevTilt += (targetTilt - prevTilt) * 0.18;

                previewCard.style.transform = `translate3d(${prevCurX.toFixed(1)}px, ${prevCurY.toFixed(1)}px, 0) rotate(${prevTilt.toFixed(2)}deg)`;

                if (Math.abs(dx) > 0.35 || Math.abs(dy) > 0.35 || Math.abs(prevTilt) > 0.08) {
                    previewRaf = window.requestAnimationFrame(previewTick);
                }
            }

            grid.addEventListener('pointermove', (e) => {
                if (grid.dataset.viewMode !== 'list') {
                    if (previewVisible) hidePreview();
                    return;
                }
                const row = e.target.closest('.sy-role');
                if (!row || row.hidden) {
                    if (previewVisible) hidePreview();
                    return;
                }
                const pos = computeTarget(e.clientX, e.clientY);
                prevTargetX = pos.x;
                prevTargetY = pos.y;
                if (!previewVisible) {
                    prevCurX = pos.x;
                    prevCurY = pos.y;
                    prevTilt = 0;
                    previewCard.style.transform = `translate3d(${prevCurX.toFixed(1)}px, ${prevCurY.toFixed(1)}px, 0) rotate(0deg)`;
                }
                if (previewActiveRow !== row) {
                    previewActiveRow = row;
                    updatePreviewData(row);
                }
                if (!previewVisible) {
                    previewVisible = true;
                    previewCard.classList.add('is-visible');
                }
                if (previewRaf === null) {
                    previewRaf = window.requestAnimationFrame(previewTick);
                }
            });

            grid.addEventListener('pointerleave', hidePreview);
            window.addEventListener('scroll', hidePreview, { passive: true });
            viewButtons.forEach((btn) => btn.addEventListener('click', hidePreview));
        }
    }

    function initScrolledState() {
        const update = () => {
            document.body.classList.toggle('sy-scrolled', window.scrollY > 12);
        };
        update();
        window.addEventListener('scroll', update, { passive: true });
    }

    function init() {
        initScrolledState();
        initBrokenImageRecovery();
        initBioToggle();
        initRolesBrowser();
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
