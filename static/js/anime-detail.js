// AniBase Anime & Movie Detail page controller (extracted from templates/anime.html).
(function () {
    const scriptEl = document.currentScript || document.getElementById('animeDetailScript');
    const animePageConfig = scriptEl ? scriptEl.dataset : {};
    const playerAnimeName = animePageConfig.playerAnimeName || '';
    const playerUrlTemplate = animePageConfig.playerUrlTemplate || '';

    if (animePageConfig.actionToken) {
        window.ANIBASE_ACTION_TOKEN = animePageConfig.actionToken;
    }

    window.ANIBASE_DELETE_CONFIG = Object.freeze({
        isMovie: animePageConfig.isMovie === 'true',
        animeName: animePageConfig.deleteAnimeName || '',
        filename: animePageConfig.deleteFilename || '',
    });

    function encodeEpisodePath(path) {
        return String(path || '')
            .split('/')
            .map(encodeURIComponent)
            .join('/');
    }

    function playEpisode(ep) {
        if (!ep || !playerUrlTemplate) return;
        const targetUrl = playerUrlTemplate
            .replace('__ANIME__', encodeURIComponent(playerAnimeName))
            .replace('__EPISODE__', encodeEpisodePath(ep));
        if (typeof window.AniBaseNavigate === 'function') {
            window.AniBaseNavigate(targetUrl, { dir: 'forward' });
        } else {
            window.location.href = targetUrl;
        }
    }
    window.playEpisode = playEpisode;

    function initializeAnimeDetailContent() {
        const airingCards = document.querySelectorAll('.detail-airing-card[data-airing-at]');
        const airingNowGraceSeconds = 30 * 60;

        function formatAiringCountdown(seconds) {
            if (!Number.isFinite(seconds)) {
                return '';
            }
            if (seconds <= -airingNowGraceSeconds) {
                return '';
            }
            if (seconds <= 0) {
                return 'now';
            }

            const totalSeconds = Math.max(0, Math.floor(seconds));
            const days = Math.floor(totalSeconds / 86400);
            const hours = Math.floor((totalSeconds % 86400) / 3600);
            const minutes = Math.floor((totalSeconds % 3600) / 60);
            const remainingSeconds = totalSeconds % 60;
            const parts = [];

            if (days) parts.push(`${days}d`);
            if (hours || days) parts.push(`${hours}h`);
            parts.push(`${minutes}m`);
            parts.push(`${remainingSeconds}s`);
            return parts.join(' ');
        }

        function updateDetailAiringCountdowns() {
            const nowSeconds = Math.floor(Date.now() / 1000);
            airingCards.forEach((card) => {
                const airingAt = Number(card.dataset.airingAt || 0);
                const output = card.querySelector('[data-airing-countdown]');
                if (!airingAt || !output) return;
                output.textContent = formatAiringCountdown(airingAt - nowSeconds);
                card.hidden = !output.textContent;
            });
        }

        let detailAiringInterval = null;
        function startDetailAiringTimer() {
            if (detailAiringInterval) clearInterval(detailAiringInterval);
            if (!document.hidden && airingCards.length) {
                updateDetailAiringCountdowns();
                detailAiringInterval = setInterval(updateDetailAiringCountdowns, 1000);
            }
        }
        function stopDetailAiringTimer() {
            if (detailAiringInterval) {
                clearInterval(detailAiringInterval);
                detailAiringInterval = null;
            }
        }

        if (airingCards.length) {
            startDetailAiringTimer();
            document.addEventListener('visibilitychange', () => {
                if (document.hidden) stopDetailAiringTimer();
                else startDetailAiringTimer();
            });
        }

        const grid = document.getElementById('episodeGrid');
        if (!grid) return;

        grid.addEventListener('click', (event) => {
            if (event.target.closest('.episode-rename-trigger, .episode-rename-form')) {
                return;
            }
            const card = event.target.closest('.episode-card');
            if (card && card.dataset.episodeFile) {
                playEpisode(card.dataset.episodeFile);
            }
        });

        grid.addEventListener('keydown', (event) => {
            if (event.key === 'Enter' || event.key === ' ') {
                if (event.target.closest('.episode-rename-trigger, .episode-rename-form')) {
                    return;
                }
                const card = event.target.closest('.episode-card');
                if (card && card.dataset.episodeFile && event.target === card) {
                    event.preventDefault();
                    playEpisode(card.dataset.episodeFile);
                }
            }
        });

        grid.querySelectorAll('.episode-resume-progress[data-progress]').forEach((bar) => {
            const value = Math.max(0, Math.min(100, Number(bar.dataset.progress) || 0));
            const fill = bar.querySelector('span');
            if (fill) fill.style.width = `${value}%`;
        });

        const cards = Array.from(grid.querySelectorAll('.episode-card[data-episode-index]'));
        const filterButtons = Array.from(document.querySelectorAll('.episode-filter-btn[data-episode-filter]'));
        const sortButtons = Array.from(document.querySelectorAll('.episode-sort-btn[data-episode-sort]'));
        const viewButtons = Array.from(document.querySelectorAll('.episode-view-btn[data-episode-view]'));
        const emptyState = document.getElementById('episodeFilterEmpty');
        const emptyStateText = document.getElementById('episodeFilterEmptyText');
        const searchInput = document.getElementById('episodeSearchInput');
        const clearSearchBtn = document.getElementById('episodeClearSearch');
        const countPill = document.getElementById('episodeCountPill');
        const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');

        let currentFilter = 'all';
        let currentSort = 'asc';
        let currentSearch = '';
        let viewSwitchToken = 0;
        let viewSwitchTimer = null;

        function applyViewMode(mode, { animate = false } = {}) {
            const targetMode = mode === 'list' ? 'list' : 'grid';
            const alreadyInMode = grid.classList.contains('is-compact-view') === (targetMode === 'list');
            viewButtons.forEach((btn) => {
                const isActive = btn.dataset.episodeView === targetMode;
                btn.classList.toggle('active', isActive);
                btn.setAttribute('aria-pressed', isActive ? 'true' : 'false');
            });
            try {
                localStorage.setItem('anibase_episode_view_mode', targetMode);
            } catch (_) {}

            const commit = () => {
                grid.classList.remove('is-view-switching');
                grid.classList.toggle('is-compact-view', targetMode === 'list');
                if (window.initEpisodeThumbnails) {
                    window.initEpisodeThumbnails(grid);
                }
                if (animate && !reducedMotion.matches) {
                    requestAnimationFrame(() => animateAnimeEpisodeCards());
                }
            };

            viewSwitchToken += 1;
            const token = viewSwitchToken;
            if (viewSwitchTimer !== null) {
                clearTimeout(viewSwitchTimer);
                viewSwitchTimer = null;
            }

            if (!animate || alreadyInMode || reducedMotion.matches) {
                commit();
                return;
            }

            grid.classList.add('is-view-switching');
            viewSwitchTimer = setTimeout(() => {
                viewSwitchTimer = null;
                if (token === viewSwitchToken) commit();
            }, 140);
        }

        const savedViewMode = (() => {
            try {
                return localStorage.getItem('anibase_episode_view_mode') || 'grid';
            } catch (_) {
                return 'grid';
            }
        })();
        applyViewMode(savedViewMode, { animate: false });

        viewButtons.forEach((button) => {
            button.addEventListener('click', function () {
                applyViewMode(this.dataset.episodeView, { animate: true });
            });
        });

        function applyEpisodeControls({ animateWave = false } = {}) {
            const sortedCards = [...cards].sort((a, b) => {
                const aIndex = Number(a.dataset.episodeIndex || 0);
                const bIndex = Number(b.dataset.episodeIndex || 0);
                return currentSort === 'desc' ? bIndex - aIndex : aIndex - bIndex;
            });

            let visibleCount = 0;
            const normSearch = currentSearch.trim().toLowerCase();
            const numSearch = normSearch.replace(/^ep(isode)?\s*#?/i, '').trim();

            sortedCards.forEach((card) => {
                const matchesFilter = currentFilter === 'all' || card.dataset.watchState === currentFilter;
                let matchesSearch = true;
                if (normSearch) {
                    const titleText = (card.querySelector('.episode-display-name')?.textContent || '').toLowerCase();
                    const epIndex = String(card.dataset.episodeIndex || '').toLowerCase();
                    const epFile = (card.dataset.episodeFile || '').toLowerCase();
                    matchesSearch = (
                        titleText.includes(normSearch) ||
                        epFile.includes(normSearch) ||
                        (numSearch && epIndex === numSearch) ||
                        (numSearch && epIndex.padStart(2, '0') === numSearch) ||
                        (numSearch && titleText.includes(numSearch))
                    );
                }

                const isVisible = matchesFilter && matchesSearch;
                card.hidden = !isVisible;
                if (isVisible) {
                    card.classList.remove('px-ep-pending');
                    visibleCount++;
                }
                grid.appendChild(card);
            });

            if (countPill) {
                const total = cards.length;
                countPill.textContent = visibleCount === total
                    ? `${total}`
                    : `${visibleCount}/${total}`;
            }

            if (emptyState) {
                emptyState.hidden = visibleCount > 0;
                if (emptyStateText) {
                    if (normSearch && currentFilter !== 'all') {
                        emptyStateText.textContent = `No episodes matching "${currentSearch.trim()}" with filter "${currentFilter}".`;
                    } else if (normSearch) {
                        emptyStateText.textContent = `No episodes matching "${currentSearch.trim()}".`;
                    } else {
                        emptyStateText.textContent = 'No episodes match this filter.';
                    }
                }
            }
            if (window.initEpisodeThumbnails) {
                window.initEpisodeThumbnails(grid);
            }
            if (animateWave) {
                animateAnimeEpisodeCards();
            }
        }

        const searchBox = document.getElementById('episodeSearchBox');
        const searchToggleBtn = document.getElementById('episodeSearchToggle');

        if (searchToggleBtn && searchBox && searchInput) {
            searchToggleBtn.addEventListener('click', function () {
                const isOpen = searchBox.classList.toggle('is-open');
                if (isOpen) {
                    searchInput.focus();
                } else if (!searchInput.value.trim()) {
                    searchInput.blur();
                }
            });
            searchInput.addEventListener('blur', function () {
                if (!this.value.trim()) {
                    searchBox.classList.remove('is-open');
                }
            });
        }

        if (searchInput) {
            searchInput.addEventListener('input', function () {
                currentSearch = this.value;
                if (clearSearchBtn) {
                    clearSearchBtn.hidden = !currentSearch.trim();
                }
                applyEpisodeControls();
            });

            searchInput.addEventListener('keydown', function (event) {
                if (event.key === 'Escape') {
                    this.value = '';
                    currentSearch = '';
                    if (clearSearchBtn) clearSearchBtn.hidden = true;
                    if (searchBox) searchBox.classList.remove('is-open');
                    applyEpisodeControls();
                    this.blur();
                }
            });
        }

        if (clearSearchBtn) {
            clearSearchBtn.addEventListener('click', function () {
                if (searchInput) {
                    searchInput.value = '';
                    searchInput.focus();
                }
                currentSearch = '';
                clearSearchBtn.hidden = true;
                applyEpisodeControls();
            });
        }

        filterButtons.forEach((button) => {
            button.addEventListener('click', function () {
                currentFilter = this.dataset.episodeFilter || 'all';
                filterButtons.forEach((item) => item.classList.toggle('active', item === this));
                applyEpisodeControls({ animateWave: true });
            });
        });

        sortButtons.forEach((button) => {
            button.addEventListener('click', function () {
                if (this.hasAttribute('data-sort-toggle')) {
                    currentSort = currentSort === 'asc' ? 'desc' : 'asc';
                    this.dataset.episodeSort = currentSort;
                    this.classList.toggle('is-desc', currentSort === 'desc');
                    this.title = currentSort === 'asc'
                        ? 'Sort order: Ascending (click to reverse)'
                        : 'Sort order: Descending (click to reverse)';
                } else {
                    currentSort = this.dataset.episodeSort || 'asc';
                    sortButtons.forEach((item) => item.classList.toggle('active', item === this));
                }
                applyEpisodeControls({ animateWave: true });
            });
        });

        const resetEpisodeFilter = document.getElementById('episodeResetFilter');
        if (resetEpisodeFilter) {
            resetEpisodeFilter.addEventListener('click', function () {
                currentFilter = 'all';
                currentSearch = '';
                if (searchInput) searchInput.value = '';
                if (clearSearchBtn) clearSearchBtn.hidden = true;
                if (searchBox) searchBox.classList.remove('is-open');
                filterButtons.forEach((item) => item.classList.toggle('active', item.dataset.episodeFilter === 'all'));
                applyEpisodeControls({ animateWave: true });
            });
        }

        async function persistEpisodeDisplayName(card, requestedName) {
            const form = card.querySelector('.episode-rename-form');
            const input = form ? form.querySelector('input') : null;
            const trigger = card.querySelector('.episode-rename-trigger');
            const title = card.querySelector('.episode-display-name');
            const resetButton = form ? form.querySelector('[data-episode-name-reset]') : null;
            if (!form || !input || !trigger || !title) return;

            form.classList.add('is-saving');
            form.querySelectorAll('button, input').forEach((control) => { control.disabled = true; });
            try {
                const headers = { 'Content-Type': 'application/json' };
                if (window.ANIBASE_ACTION_TOKEN) {
                    headers['X-AniBase-Action-Token'] = window.ANIBASE_ACTION_TOKEN;
                }
                const response = await fetch('/api/episode/display-name', {
                    method: 'POST',
                    headers,
                    body: JSON.stringify({
                        anime_name: playerAnimeName,
                        episode: card.dataset.episodeFile,
                        display_name: requestedName,
                    }),
                });
                const data = await response.json().catch(() => ({}));
                if (!response.ok || !data.ok) {
                    throw new Error(data.message || 'Could not save the display name.');
                }

                title.textContent = data.display_name;
                input.value = data.display_name;
                trigger.classList.toggle('is-custom', Boolean(data.custom));
                trigger.setAttribute('aria-label', `Edit display name for ${data.display_name}`);
                if (resetButton) resetButton.hidden = !data.custom;
                form.hidden = true;
            } catch (error) {
                window.AniBaseUI?.toast(error.message || 'Could not save the display name.', { type: 'error' });
            } finally {
                form.classList.remove('is-saving');
                form.querySelectorAll('button, input').forEach((control) => { control.disabled = false; });
            }
        }

        cards.forEach((card) => {
            const trigger = card.querySelector('.episode-rename-trigger');
            const form = card.querySelector('.episode-rename-form');
            const input = form ? form.querySelector('input') : null;
            if (!trigger || !form || !input) return;

            trigger.addEventListener('click', (event) => {
                event.stopPropagation();
                form.hidden = !form.hidden;
                if (!form.hidden) {
                    input.focus();
                    input.select();
                }
            });
            form.addEventListener('click', (event) => {
                event.stopPropagation();
            });
            form.addEventListener('submit', (event) => {
                event.preventDefault();
                event.stopPropagation();
                persistEpisodeDisplayName(card, input.value);
            });
            const cancelButton = form.querySelector('[data-episode-name-cancel]');
            if (cancelButton) {
                cancelButton.addEventListener('click', (event) => {
                    event.stopPropagation();
                    input.value = card.querySelector('.episode-display-name').textContent.trim();
                    form.hidden = true;
                });
            }
            const nameResetButton = form.querySelector('[data-episode-name-reset]');
            if (nameResetButton) {
                nameResetButton.addEventListener('click', (event) => {
                    event.stopPropagation();
                    persistEpisodeDisplayName(card, '');
                });
            }
        });

        applyEpisodeControls();
    }

    let episodeWaveAnimations = [];
    function animateAnimeEpisodeCards() {
        episodeWaveAnimations.forEach((anim) => {
            try { anim.cancel(); } catch (_) {}
        });
        episodeWaveAnimations = [];
        if (typeof window.scatterRevealEpisodes === 'function') {
            window.scatterRevealEpisodes(document.getElementById('episodeGrid'));
            return;
        }
        if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
        const cards = Array.from(document.querySelectorAll('#episodeGrid .episode-card')).filter((c) => !c.hidden);
        if (!cards.length) return;
        const vh = window.innerHeight || 900;
        const inView = cards.filter((card) => {
            const rect = card.getBoundingClientRect();
            return rect.bottom >= -120 && rect.top <= vh + 240;
        });
        const targets = (inView.length ? inView : cards).slice(0, 24);
        targets.forEach((card, i) => {
            if (typeof card.animate !== 'function') return;
            const anim = card.animate(
                [
                    { opacity: 0, transform: 'translate3d(0, 14px, 0) scale(0.965)' },
                    { opacity: 1, transform: 'translate3d(0, 0, 0) scale(1)' },
                ],
                {
                    duration: 380,
                    delay: Math.min(i * 16, 220),
                    easing: 'cubic-bezier(0.16, 1, 0.3, 1)',
                    fill: 'backwards',
                },
            );
            episodeWaveAnimations.push(anim);
        });
    }

    let seasonRequestController = null;
    let activeSeasonUrl = window.location.href;
    const seasonViewCache = new Map();
    const seasonViewSelectors = [
        '.hero',
        '.metadata-match-modal',
        '.detail-scroll-flow',
    ];

    function seasonCacheKey(url) {
        return new URL(url, window.location.href).href;
    }

    function cacheCurrentSeasonView(url) {
        const fragments = {};
        seasonViewSelectors.forEach((selector) => {
            const element = document.querySelector(selector);
            if (element) fragments[selector] = element.outerHTML;
        });
        if (Object.keys(fragments).length) {
            const metadataScript = document.getElementById('metadataMatchScript');
            seasonViewCache.set(seasonCacheKey(url), {
                fragments,
                title: document.title,
                metadata: metadataScript ? {
                    animeName: metadataScript.dataset.animeName || '',
                    seasonName: metadataScript.dataset.seasonName || '',
                } : null,
            });
        }
    }

    function restoreSeasonView(url) {
        const cached = seasonViewCache.get(seasonCacheKey(url));
        if (!cached) return false;

        seasonViewSelectors.forEach((selector) => {
            const current = document.querySelector(selector);
            const html = cached.fragments[selector];
            if (!current || !html) return;
            const template = document.createElement('template');
            template.innerHTML = html;
            const replacement = template.content.firstElementChild;
            if (replacement) current.replaceWith(replacement);
        });
        document.title = cached.title;
        const metadataScript = document.getElementById('metadataMatchScript');
        if (metadataScript && cached.metadata) {
            metadataScript.dataset.animeName = cached.metadata.animeName;
            metadataScript.dataset.seasonName = cached.metadata.seasonName;
        }
        initializeAnimeDetailContent();
        if (window.initEpisodeThumbnails) window.initEpisodeThumbnails();
        if (window.initializeMetadataMatch) window.initializeMetadataMatch();
        if (window.initAnimeHeroMotion) window.initAnimeHeroMotion();
        if (window.initDetailTabs) window.initDetailTabs();
        animateAnimeEpisodeCards();
        return true;
    }

    async function loadAnimeSeason(url, pushHistory = true) {
        const targetUrl = seasonCacheKey(url);
        cacheCurrentSeasonView(activeSeasonUrl);
        if (seasonRequestController) seasonRequestController.abort();

        if (restoreSeasonView(targetUrl)) {
            if (pushHistory) history.pushState({ seasonUrl: targetUrl }, '', targetUrl);
            activeSeasonUrl = targetUrl;
            return;
        }

        const requestController = new AbortController();
        seasonRequestController = requestController;
        document.body.classList.add('season-switching');

        try {
            const response = await fetch(url, {
                headers: { Accept: 'text/html' },
                signal: requestController.signal,
            });
            if (!response.ok) throw new Error('Unable to load this season.');

            const nextDocument = new DOMParser().parseFromString(await response.text(), 'text/html');
            seasonViewSelectors.forEach((selector) => {
                const current = document.querySelector(selector);
                const next = nextDocument.querySelector(selector);
                if (current && next) current.replaceWith(next);
            });

            document.title = nextDocument.title;
            const currentMatchScript = document.getElementById('metadataMatchScript');
            const nextMatchScript = nextDocument.getElementById('metadataMatchScript');
            if (currentMatchScript && nextMatchScript) {
                currentMatchScript.dataset.animeName = nextMatchScript.dataset.animeName;
                currentMatchScript.dataset.seasonName = nextMatchScript.dataset.seasonName;
            }
            if (pushHistory) history.pushState({ seasonUrl: url }, '', url);
            activeSeasonUrl = targetUrl;
            initializeAnimeDetailContent();
            if (window.initEpisodeThumbnails) window.initEpisodeThumbnails();
            if (window.initializeMetadataMatch) window.initializeMetadataMatch();
            if (window.initAnimeHeroMotion) window.initAnimeHeroMotion();
            if (window.initDiscoveryTabs) window.initDiscoveryTabs();
            animateAnimeEpisodeCards();
            cacheCurrentSeasonView(targetUrl);
        } catch (error) {
            if (error.name !== 'AbortError') window.location.href = url;
        } finally {
            if (seasonRequestController === requestController) {
                seasonRequestController = null;
                document.body.classList.remove('season-switching');
            }
        }
    }

    function initDetailTabs() {
        const section = document.getElementById('discoverySection');
        if (!section) return;

        const switcher = section.querySelector('#discoverySwitcher');
        const subTabs = switcher ? Array.from(switcher.querySelectorAll('.discovery-tab-btn[data-discovery-tab]')) : [];
        const subPanels = Array.from(section.querySelectorAll('.discovery-panel[data-discovery-panel]'));

        subTabs.forEach((btn) => {
            btn.addEventListener('click', () => {
                if (btn.classList.contains('active')) return;
                const target = btn.dataset.discoveryTab;
                subTabs.forEach((item) => {
                    const active = item === btn;
                    item.classList.toggle('active', active);
                    item.setAttribute('aria-selected', active ? 'true' : 'false');
                });
                subPanels.forEach((panel) => {
                    const match = panel.dataset.discoveryPanel === target;
                    panel.hidden = !match;
                    if (match) {
                        if (typeof window.scatterRevealDiscovery === 'function') {
                            requestAnimationFrame(() => window.scatterRevealDiscovery(panel));
                        } else {
                            panel.querySelectorAll('.px-reveal').forEach((card) => card.classList.add('is-revealed', 'is-settled'));
                        }
                    }
                });
                if (window.initAnimeHeroMotion) window.initAnimeHeroMotion();
            });
        });
    }

    window.initDetailTabs = initDetailTabs;
    window.initDiscoveryTabs = initDetailTabs;

    document.addEventListener('click', async function (event) {
        const clickedElement = event.target instanceof Element ? event.target : null;
        if (!clickedElement) return;

        const heroPlayBtn = clickedElement.closest('[data-play-episode]');
        if (heroPlayBtn && heroPlayBtn.dataset.episodePath) {
            playEpisode(heroPlayBtn.dataset.episodePath);
            return;
        }

        const seasonLink = clickedElement.closest('.season-switcher-tab');
        if (seasonLink && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey) {
            event.preventDefault();
            loadAnimeSeason(seasonLink.href);
            return;
        }

        const movieDeleteBtn = clickedElement.closest('#movieDeleteBtn');
        if (!movieDeleteBtn) return;

        const deleteConfig = window.ANIBASE_DELETE_CONFIG;
        const isMovie = deleteConfig.isMovie;
        const message = isMovie
            ? 'Warning: This action will permanently delete this movie file and all its cache.\n\nAre you sure you want to delete this movie?'
            : 'Warning: This action will permanently delete this anime folder from your storage and all its cache.\n\nAre you sure you want to delete this anime?';

        const confirmed = window.AniBaseUI
            ? await window.AniBaseUI.confirm(message, {
                title: isMovie ? 'Delete Movie' : 'Delete Anime',
                confirmText: 'Delete',
                danger: true,
            })
            : false;
        if (!confirmed) {
            return;
        }

        movieDeleteBtn.disabled = true;
        movieDeleteBtn.style.opacity = '0.5';
        movieDeleteBtn.textContent = 'Deleting...';

        const payload = {
            anime_name: deleteConfig.animeName,
            is_movie: isMovie,
            filename: isMovie ? deleteConfig.filename : null,
        };

        const headers = {
            'Content-Type': 'application/json',
        };
        if (window.ANIBASE_ACTION_TOKEN) {
            headers['X-AniBase-Action-Token'] = window.ANIBASE_ACTION_TOKEN;
        }

        const trashSvg = '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="3 6 5 6 21 6"></polyline><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"></path><path d="M10 11v6"></path><path d="M14 11v6"></path><path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"></path></svg>';
        try {
            const response = await fetch('/api/anime/delete', {
                method: 'POST',
                headers,
                body: JSON.stringify(payload),
            });
            const data = await response.json().catch(() => ({}));

            if (data.status === 'success') {
                window.AniBaseUI?.toast(
                    data.warning || (isMovie ? 'Movie deleted successfully.' : 'Anime deleted successfully.'),
                    { type: data.warning ? 'warning' : 'success' }
                );
                setTimeout(() => { window.location.href = isMovie ? '/movies' : '/'; }, 450);
            } else {
                window.AniBaseUI?.toast('Failed to delete: ' + (data.message || 'Unknown error'), { type: 'error' });
                movieDeleteBtn.disabled = false;
                movieDeleteBtn.style.opacity = '1';
                movieDeleteBtn.innerHTML = trashSvg;
            }
        } catch (_) {
            window.AniBaseUI?.toast('A network error occurred.', { type: 'error' });
            movieDeleteBtn.disabled = false;
            movieDeleteBtn.style.opacity = '1';
            movieDeleteBtn.innerHTML = trashSvg;
        }
    });

    window.addEventListener('popstate', function () {
        loadAnimeSeason(window.location.href, false);
    });

    function onReady() {
        initializeAnimeDetailContent();
        initDetailTabs();
        animateAnimeEpisodeCards();
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', onReady);
    } else {
        onReady();
    }

    window.addEventListener('pageshow', (event) => {
        if (event.persisted) {
            animateAnimeEpisodeCards();
        }
    });
})();
