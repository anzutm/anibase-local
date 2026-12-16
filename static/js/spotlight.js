// static/js/spotlight.js - Global Spotlight Command Palette (Ctrl+K)
(() => {
    let overlay = null;
    let input = null;
    let resultsContainer = null;
    let clearBtn = null;
    let escBtn = null;

    let isOpen = false;
    let isInitialized = false;
    let previousFocus = null;
    let restoringFocus = false;
    let refreshingLibrary = false;
    let previousOverflow = '';
    let closeTimer = null;
    let loadingTimer = null;
    let status = null;
    const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
    let selectedIndex = 0;
    let visibleItems = [];
    let debounceTimer = null;
    let fetchController = null;
    const queryCache = new Map();

    const ACTION_ICONS = {
        home: `<svg viewBox="0 0 24 24"><path d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"></path><polyline points="9 22 9 12 15 12 15 22"></polyline></svg>`,
        film: `<svg viewBox="0 0 24 24"><rect x="2" y="2" width="20" height="20" rx="2.18" ry="2.18"></rect><line x1="7" y1="2" x2="7" y2="22"></line><line x1="17" y1="2" x2="17" y2="22"></line><line x1="2" y1="12" x2="22" y2="12"></line><line x1="2" y1="7" x2="7" y2="7"></line><line x1="2" y1="17" x2="7" y2="17"></line><line x1="17" y1="17" x2="22" y2="17"></line><line x1="17" y1="7" x2="22" y2="7"></line></svg>`,
        calendar: `<svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"></rect><line x1="16" y1="2" x2="16" y2="6"></line><line x1="8" y1="2" x2="8" y2="6"></line><line x1="3" y1="10" x2="21" y2="10"></line></svg>`,
        gear: `<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="3"></circle><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"></path></svg>`,
        user: `<svg viewBox="0 0 24 24"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"></path><circle cx="12" cy="7" r="4"></circle></svg>`,
        refresh: `<svg viewBox="0 0 24 24"><polyline points="23 4 23 10 17 10"></polyline><polyline points="1 20 1 14 7 14"></polyline><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"></path></svg>`
    };

    function initSpotlightDOM() {
        if (isInitialized && overlay) return true;

        overlay = document.getElementById('spotlightOverlay');
        if (!overlay) return false;

        input = document.getElementById('spotlightInput');
        resultsContainer = document.getElementById('spotlightResults');
        clearBtn = document.getElementById('spotlightClearBtn');
        escBtn = document.getElementById('spotlightEscBtn');
        status = document.getElementById('spotlightStatus');

        const backdrop = document.getElementById('spotlightBackdrop');
        backdrop?.addEventListener('click', closeSpotlight);
        escBtn?.addEventListener('click', closeSpotlight);

        clearBtn?.addEventListener('click', () => {
            if (!input) return;
            if (input.value.trim()) {
                input.value = '';
                input.focus();
                handleInput();
            } else {
                closeSpotlight();
            }
        });

        input?.addEventListener('input', handleInput);
        input?.addEventListener('keydown', handleKeyNavigation);

        // Hook up topbar search box
        hookTopbarSearch();
        isInitialized = true;
        return true;
    }

    function hookTopbarSearch() {
        const topbarSearch = document.getElementById('animeSearch');
        if (!topbarSearch) return;

        const searchBox = topbarSearch.closest('.search-box');
        if (searchBox && !searchBox.querySelector('.search-box-shortcut')) {
            const isMac = navigator.platform?.toUpperCase().includes('MAC');
            const shortcutBadge = document.createElement('kbd');
            shortcutBadge.className = 'search-box-shortcut';
            shortcutBadge.textContent = isMac ? '⌘K' : 'Ctrl K';
            searchBox.appendChild(shortcutBadge);
        }

        topbarSearch.addEventListener('click', (e) => {
            e.preventDefault();
            openSpotlight(topbarSearch.value);
        });

        topbarSearch.addEventListener('focus', () => {
            if (restoringFocus) return;
            openSpotlight();
        });
    }

    function openSpotlight(initialQuery = '') {
        if (!overlay && !initSpotlightDOM()) return;

        if (isOpen) {
            input?.focus({ preventScroll: true });
            return;
        }
        if (document.querySelector('.metadata-match-modal:not([hidden]):not([inert])')) return;
        clearTimeout(closeTimer);
        previousFocus = document.activeElement;
        previousOverflow = document.body.style.overflow;
        isOpen = true;
        overlay.hidden = false;
        overlay.inert = false;
        overlay.setAttribute('aria-hidden', 'false');
        document.body.style.overflow = 'hidden';

        // Flush the starting pose before revealing the separate backdrop and panel.
        void overlay.offsetWidth;
        overlay.classList.add('is-open');

        const queryToSearch = typeof initialQuery === 'string' ? initialQuery : '';
        input.value = queryToSearch;
        input.focus({ preventScroll: true });
        if (queryToSearch) input.select();

        if (clearBtn) {
            clearBtn.hidden = false;
            clearBtn.setAttribute('aria-label', queryToSearch.trim() ? 'Clear query' : 'Close spotlight');
            clearBtn.title = queryToSearch.trim() ? 'Clear query' : 'Close (Esc)';
        }

        fetchSpotlightData(queryToSearch.trim());
    }

    function closeSpotlight() {
        if (!isOpen || !overlay) return;

        isOpen = false;
        overlay.classList.remove('is-open');
        document.body.style.overflow = previousOverflow;
        restoringFocus = true;
        if (previousFocus?.isConnected) previousFocus.focus({ preventScroll: true });
        restoringFocus = false;
        if (overlay.contains(document.activeElement)) document.activeElement.blur();
        overlay.inert = true;
        overlay.setAttribute('aria-hidden', 'true');
        cancelSearch();
        if (reducedMotion.matches) overlay.hidden = true;
        else closeTimer = setTimeout(() => { overlay.hidden = true; }, 130);
    }

    function cancelSearch() {
        clearTimeout(debounceTimer);
        clearTimeout(loadingTimer);
        fetchController?.abort();
        fetchController = null;
        resultsContainer.removeAttribute('aria-busy');
    }

    function toggleSpotlight() {
        if (isOpen) {
            closeSpotlight();
        } else {
            openSpotlight();
        }
    }

    function handleInput() {
        const query = (input?.value || '').trim();
        if (clearBtn) {
            clearBtn.setAttribute('aria-label', query ? 'Clear query' : 'Close spotlight');
            clearBtn.title = query ? 'Clear query' : 'Close (Esc)';
        }

        cancelSearch();
        resetResults();
        debounceTimer = setTimeout(() => {
            fetchSpotlightData(query);
        }, 120);
    }

    function renderLoading(query = '') {
        if (!resultsContainer) return;
        const msg = query ? `Searching for "${escapeHtml(query)}"...` : 'Loading recommendations...';
        status.textContent = query ? 'Searching library…' : 'Loading recommendations…';
        resultsContainer.innerHTML = `
            <div class="spotlight-empty-state">
                <div class="spotlight-skeleton" aria-hidden="true"></div>
                <p class="spotlight-empty-text">${msg}</p>
            </div>
        `;
    }

    function renderEmpty(query = '') {
        if (!resultsContainer) return;
        status.textContent = query ? 'No results found.' : '';
        const msg = query
            ? `No results found for "${escapeHtml(query)}"`
            : 'Type to search your local library...';
        resultsContainer.innerHTML = `
            <div class="spotlight-empty-state">
                <p class="spotlight-empty-text">${msg}</p>
            </div>
        `;
    }

    function renderError(message = 'Unable to search library.') {
        if (!resultsContainer) return;
        status.textContent = message;
        resultsContainer.innerHTML = `
            <div class="spotlight-empty-state">
                <p class="spotlight-empty-text" data-kind="error">${escapeHtml(message)}</p>
            </div>
        `;
    }

    function resetResults() {
        visibleItems = [];
        input.removeAttribute('aria-activedescendant');
        resultsContainer.replaceChildren();
        status.textContent = '';
    }

    async function fetchSpotlightData(query) {
        if (!isOpen) return;
        cancelSearch();
        resetResults();
        const cacheKey = query.toLowerCase();
        if (queryCache.has(cacheKey)) {
            renderResults(queryCache.get(cacheKey), query);
            return;
        }

        const controller = new AbortController();
        fetchController = controller;
        resultsContainer.setAttribute('aria-busy', 'true');
        loadingTimer = setTimeout(() => renderLoading(query), 150);

        try {
            const response = await fetch(`/api/search/spotlight?q=${encodeURIComponent(query)}&limit=15`, {
                signal: controller.signal,
                headers: { 'Accept': 'application/json' }
            });
            if (!response.ok) throw new Error('Search request failed');
            const data = await response.json();
            if (fetchController !== controller || !isOpen) return;
            queryCache.set(cacheKey, data);
            renderResults(data, query);
        } catch (err) {
            if (fetchController === controller && isOpen && err.name !== 'AbortError') renderError();
        } finally {
            if (fetchController === controller) {
                fetchController = null;
                clearTimeout(loadingTimer);
                resultsContainer.removeAttribute('aria-busy');
            }
        }
    }

    function renderResults(data, query) {
        if (!resultsContainer) return;

        const results = data?.results || {};
        const animeList = results.anime || [];
        const movieList = results.movies || [];
        const actionList = results.actions || [];

        visibleItems = [];
        resultsContainer.innerHTML = '';

        const totalFound = animeList.length + movieList.length + actionList.length;

        if (totalFound === 0) {
            renderEmpty(query);
            return;
        }

        status.textContent = `${totalFound} result${totalFound === 1 ? '' : 's'} found.`;

        // 1. Anime Series Section
        if (animeList.length > 0) {
            const section = document.createElement('div');
            section.className = 'spotlight-section';
            section.innerHTML = `
                <div class="spotlight-section-title">
                    <span class="spotlight-section-label">Anime Series</span>
                    <span class="spotlight-section-count">${animeList.length}</span>
                </div>
            `;
            animeList.forEach((item) => {
                const element = createAnimeItemElement(item);
                section.appendChild(element);
                const itemIndex = visibleItems.length;
                element.addEventListener('mouseenter', () => {
                    selectedIndex = itemIndex;
                    highlightSelectedItem();
                });
                visibleItems.push({ element, data: item });
            });
            resultsContainer.appendChild(section);
        }

        // 2. Movies Section
        if (movieList.length > 0) {
            const section = document.createElement('div');
            section.className = 'spotlight-section';
            section.innerHTML = `
                <div class="spotlight-section-title">
                    <span class="spotlight-section-label">Movies</span>
                    <span class="spotlight-section-count">${movieList.length}</span>
                </div>
            `;
            movieList.forEach((item) => {
                const element = createMovieItemElement(item);
                section.appendChild(element);
                const itemIndex = visibleItems.length;
                element.addEventListener('mouseenter', () => {
                    selectedIndex = itemIndex;
                    highlightSelectedItem();
                });
                visibleItems.push({ element, data: item });
            });
            resultsContainer.appendChild(section);
        }

        // 3. Quick Actions Section
        if (actionList.length > 0) {
            const section = document.createElement('div');
            section.className = 'spotlight-section';
            section.innerHTML = `
                <div class="spotlight-section-title">
                    <span class="spotlight-section-label">Commands</span>
                    <span class="spotlight-section-count">${actionList.length}</span>
                </div>
            `;
            actionList.forEach((item) => {
                const element = createActionItemElement(item);
                section.appendChild(element);
                const itemIndex = visibleItems.length;
                element.addEventListener('mouseenter', () => {
                    selectedIndex = itemIndex;
                    highlightSelectedItem();
                });
                visibleItems.push({ element, data: item });
            });
            resultsContainer.appendChild(section);
        }

        selectedIndex = 0;
        highlightSelectedItem();
    }

    function formatSpotlightScore(raw) {
        const n = Number(raw);
        if (!Number.isFinite(n) || n <= 0) return '';
        const scaled = n > 10 ? n / 10 : n;
        return scaled.toFixed(1);
    }

    function formatStatusLabel(raw) {
        if (!raw) return '';
        return String(raw)
            .toLowerCase()
            .replace(/\b\w/g, (ch) => ch.toUpperCase());
    }

    const ENTER_ICON = `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="9 10 4 15 9 20"></polyline><path d="M20 4v7a4 4 0 0 1-4 4H4"></path></svg>`;

    const SPOTLIGHT_SEP = '<span class="spotlight-meta-sep" aria-hidden="true">&middot;</span>';

    function createAnimeItemElement(item) {
        const div = document.createElement('div');
        div.className = 'spotlight-item';
        div.setAttribute('role', 'option');
        div.setAttribute('aria-selected', 'false');

        const genresText = Array.isArray(item.genres) ? item.genres.slice(0, 3).join(' / ') : '';
        const statusKind = item.watch_status_kind || 'not_started';
        const statusLabel = formatStatusLabel(item.watch_status_label || '');
        const progressLabel = item.watch_progress_label ? ` ${item.watch_progress_label}` : '';
        const statusFull = statusLabel ? `${statusLabel}${progressLabel}` : '';
        const scoreStr = formatSpotlightScore(item.score);

        const metaParts = [];
        if (statusFull) {
            metaParts.push(`<span class="spotlight-meta-status ${escapeHtml(statusKind)}">${escapeHtml(statusFull)}</span>`);
        }
        if (item.year) {
            metaParts.push(`<span class="spotlight-meta-year">${escapeHtml(item.year)}</span>`);
        }
        if (genresText) {
            metaParts.push(`<span class="spotlight-meta-text">${escapeHtml(genresText)}</span>`);
        }

        div.innerHTML = `
            <img class="spotlight-item-poster" src="${escapeHtml(item.poster)}" alt="" loading="lazy" onerror="this.onerror=null;this.classList.add('is-broken');">
            <div class="spotlight-item-body">
                <div class="spotlight-item-title-row">
                    <span class="spotlight-item-title">${escapeHtml(item.title)}</span>
                </div>
                <div class="spotlight-item-desc">${metaParts.join(SPOTLIGHT_SEP)}</div>
            </div>
            <div class="spotlight-item-right">
                ${scoreStr ? `<span class="spotlight-item-score"><span class="spotlight-score-star" aria-hidden="true">&#9733;</span>${scoreStr}</span>` : ''}
                <span class="spotlight-item-enter">${ENTER_ICON}</span>
            </div>
        `;

        div.addEventListener('click', () => executeItem(item));
        return div;
    }

    function createMovieItemElement(item) {
        const div = document.createElement('div');
        div.className = 'spotlight-item';
        div.setAttribute('role', 'option');
        div.setAttribute('aria-selected', 'false');

        const statusKind = item.watch_status_kind || 'not_started';
        const statusLabel = formatStatusLabel(item.watch_status_label || '');
        const scoreStr = formatSpotlightScore(item.score);

        const metaParts = [];
        if (statusLabel) {
            metaParts.push(`<span class="spotlight-meta-status ${escapeHtml(statusKind)}">${escapeHtml(statusLabel)}</span>`);
        }
        metaParts.push('<span class="spotlight-meta-year">Movie</span>');
        if (item.year) {
            metaParts.push(`<span class="spotlight-meta-text">${escapeHtml(item.year)}</span>`);
        }

        div.innerHTML = `
            <img class="spotlight-item-poster" src="${escapeHtml(item.poster)}" alt="" loading="lazy" onerror="this.onerror=null;this.classList.add('is-broken');">
            <div class="spotlight-item-body">
                <div class="spotlight-item-title-row">
                    <span class="spotlight-item-title">${escapeHtml(item.title)}</span>
                </div>
                <div class="spotlight-item-desc">${metaParts.join(SPOTLIGHT_SEP)}</div>
            </div>
            <div class="spotlight-item-right">
                ${scoreStr ? `<span class="spotlight-item-score"><span class="spotlight-score-star" aria-hidden="true">&#9733;</span>${scoreStr}</span>` : ''}
                <span class="spotlight-item-enter">${ENTER_ICON}</span>
            </div>
        `;

        div.addEventListener('click', () => executeItem(item));
        return div;
    }

    function createActionItemElement(item) {
        const div = document.createElement('div');
        div.className = 'spotlight-item';
        div.setAttribute('role', 'option');
        div.setAttribute('aria-selected', 'false');

        const iconSvg = ACTION_ICONS[item.icon] || ACTION_ICONS.home;

        div.innerHTML = `
            <div class="spotlight-action-icon" aria-hidden="true">${iconSvg}</div>
            <div class="spotlight-item-body">
                <div class="spotlight-item-title-row">
                    <span class="spotlight-item-title">${escapeHtml(item.title)}</span>
                </div>
                <div class="spotlight-item-desc">
                    <span class="spotlight-meta-text">${escapeHtml(item.subtitle)}</span>
                </div>
            </div>
            <div class="spotlight-item-right">
                <span class="spotlight-item-enter">${ENTER_ICON}</span>
            </div>
        `;

        div.addEventListener('click', () => executeItem(item));
        return div;
    }

    function handleKeyNavigation(e) {
        if (e.key === 'ArrowDown') {
            e.preventDefault();
            if (visibleItems.length === 0) return;
            selectedIndex = (selectedIndex + 1) % visibleItems.length;
            highlightSelectedItem();
        } else if (e.key === 'ArrowUp') {
            e.preventDefault();
            if (visibleItems.length === 0) return;
            selectedIndex = (selectedIndex - 1 + visibleItems.length) % visibleItems.length;
            highlightSelectedItem();
        } else if (e.key === 'Enter') {
            e.preventDefault();
            executeSelected();
        }
    }

    function highlightSelectedItem() {
        visibleItems.forEach((item, index) => {
            const isSelected = index === selectedIndex;
            item.element.classList.toggle('is-selected', isSelected);
            item.element.setAttribute('aria-selected', isSelected ? 'true' : 'false');
            if (isSelected) {
                item.element.id = `spotlight-option-${index}`;
                input.setAttribute('aria-activedescendant', item.element.id);
                item.element.scrollIntoView({ block: 'nearest', behavior: 'instant' });
            }
        });
    }

    function executeSelected() {
        if (visibleItems.length === 0 || selectedIndex < 0 || selectedIndex >= visibleItems.length) return;
        executeItem(visibleItems[selectedIndex].data);
    }

    function executeItem(item) {
        if (!item) return;

        if (item.url === '#action:refresh_library') {
            closeSpotlight();
            triggerLibraryRefresh();
            return;
        }

        if (item.url) {
            closeSpotlight();
            if (typeof window.AniBaseNavigate === 'function') {
                window.AniBaseNavigate(item.url);
            } else {
                window.location.href = item.url;
            }
        }
    }

    async function triggerLibraryRefresh() {
        if (refreshingLibrary) return;
        refreshingLibrary = true;
        const token = window.ANIBASE_ACTION_TOKEN || '';
        try {
            const response = await fetch('/api/library/refresh', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    ...(token ? { 'X-Action-Token': token } : {})
                }
            });
            const data = await response.json();
            if (!response.ok || data.ok === false) {
                throw new Error(data.message || 'Unable to start library refresh.');
            }
            queryCache.clear();
            showToast(data.message || 'Library refresh started in background.');
        } catch (error) {
            showToast(error.message || 'Unable to start library refresh.', true);
        } finally {
            refreshingLibrary = false;
        }
    }

    function showToast(message, isError = false) {
        const toast = document.createElement('div');
        toast.className = 'spotlight-toast';
        toast.setAttribute('role', isError ? 'alert' : 'status');
        document.body.appendChild(toast);
        toast.textContent = message;
        setTimeout(() => toast.remove(), isError ? 6500 : 3200);
    }

    function escapeHtml(str) {
        if (str === null || str === undefined) return '';
        return String(str)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    // Global Shortcut & Active Spotlight Keyboard Capture
    window.addEventListener('keydown', (e) => {
        const isModifier = e.ctrlKey || e.metaKey;
        if (isModifier && (e.key === 'k' || e.key === 'K')) {
            e.preventDefault();
            e.stopPropagation();
            toggleSpotlight();
            return;
        }
        if (!isOpen) return;

        if (e.key === 'Tab') {
            e.preventDefault();
            (e.target === input ? clearBtn : input).focus({ preventScroll: true });
            return;
        }

        if (e.key === 'Escape') {
            e.preventDefault();
            closeSpotlight();
            return;
        }

        // Keep Arrow/Enter navigation working even if focus slipped off the input
        if (e.target !== input && (e.key === 'ArrowDown' || e.key === 'ArrowUp')) {
            handleKeyNavigation(e);
            return;
        }

        // Auto-focus search input the instant the user starts typing any letter/number/Backspace
        if (input && document.activeElement !== input && !isModifier && !e.altKey) {
            if (e.key.length === 1 || e.key === 'Backspace') {
                input.focus({ preventScroll: true });
            }
        }
    }, true);

    // Public API
    window.AniBaseSpotlight = {
        open: openSpotlight,
        close: closeSpotlight,
        toggle: toggleSpotlight,
    };

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initSpotlightDOM);
    } else {
        initSpotlightDOM();
    }
})();
