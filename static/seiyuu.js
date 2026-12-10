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
        let activeTab = 'all';
        let activeSort = 'default';
        let expandedAll = false;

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
            });
        });

        // Search handlers
        if (searchInput) {
            searchInput.addEventListener('input', applyFilters);
        }

        if (searchClear && searchInput) {
            searchClear.addEventListener('click', () => {
                searchInput.value = '';
                searchInput.focus();
                applyFilters();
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
            btn.addEventListener('click', () => setViewMode(btn.dataset.syView));
        });

        // Progressive pagination handler
        if (loadMoreBtn) {
            loadMoreBtn.addEventListener('click', () => {
                expandedAll = true;
                applyFilters();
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
    }

    function init() {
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
