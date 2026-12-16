document.addEventListener('DOMContentLoaded', function() {
    document.querySelectorAll('#animeCollectionGrid .poster').forEach((img) => {
        img.addEventListener('error', () => {
            img.classList.add('is-broken');
            img.src = '/static/img/arcana.jpg';
        }, { once: true });
    });

    document.querySelectorAll('a[href="#homeCollectionSection"]').forEach(link => {
        link.addEventListener('click', function(event) {
            const targetId = this.getAttribute('href').slice(1);
            const target = document.getElementById(targetId);
            if (!target) return;
            event.preventDefault();
            const top = target.getBoundingClientRect().top + window.scrollY;
            window.scrollTo({ top: Math.max(0, top), behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
            history.replaceState(null, '', '#' + targetId);
        });
    });

    const continueSection = document.getElementById('continueWatchingSection');
    const collectionGrid = document.getElementById('animeCollectionGrid');
    const libraryCountBadge = document.getElementById('homeLibraryCount');
    const cards = Array.from(document.querySelectorAll('#animeCollectionGrid .card'));
    const filterBtns = document.querySelectorAll('.home-dock-chip[data-filter]');
    const watchFilterBtns = document.querySelectorAll('[data-watch-filter]');
    const filterControl = document.getElementById('homeFilterControl');
    const filterTrigger = document.getElementById('homeFilterTrigger');
    const filterPopover = document.getElementById('homeFilterPopover');
    const filterBadge = document.getElementById('homeFilterBadge');
    const dockResetFilters = document.getElementById('homeDockResetFilters');
    const libraryFilterEmpty = document.getElementById('libraryFilterEmpty');
    const isLibraryEmpty = libraryFilterEmpty?.dataset.libraryEmpty === 'true';
    const libraryResetFilters = document.getElementById('libraryResetFilters');
    const sortControl = document.getElementById('animeSortControl');
    const sortTrigger = document.getElementById('animeSortTrigger');
    const sortMenu = document.getElementById('animeSortMenu');
    const sortLabel = document.getElementById('animeSortLabel');
    const sortOptions = document.querySelectorAll('.home-dock-opt[data-sort]');
    const refreshLibraryButton = document.getElementById('homeRefreshLibrary');
    const refreshLibraryStatus = document.getElementById('homeRefreshStatus');
    const homeStatus = document.getElementById('homeStatus');
    const homeStatusText = document.getElementById('homeStatusText');

    let homeStatusTimer = null;
    function showHomeStatus(message, isError = false) {
        if (!homeStatus || !homeStatusText) return;
        homeStatusText.textContent = message;
        homeStatus.classList.toggle('is-error', isError);
        homeStatus.classList.add('show');
        if (homeStatusTimer) clearTimeout(homeStatusTimer);
        homeStatusTimer = setTimeout(() => {
            homeStatus.classList.remove('show');
            homeStatusTimer = null;
        }, 4200);
    }

    const libraryErrorRetry = document.getElementById('libraryErrorRetry');
    if (libraryErrorRetry) {
        libraryErrorRetry.addEventListener('click', () => window.location.reload());
    }

    let currentStatus = document.querySelector('.home-dock-chip[data-filter].active')?.getAttribute('data-filter') || 'ALL';
    let currentWatchStatus = document.querySelector('.home-dock-chip[data-watch-filter].active')?.getAttribute('data-watch-filter') || 'all';
    let currentSort = 'default';

    function closeDockMenus() {
        if (filterControl && filterTrigger && filterPopover) {
            filterControl.classList.remove('open');
            filterTrigger.setAttribute('aria-expanded', 'false');
            filterPopover.hidden = true;
        }
        if (sortControl && sortTrigger && sortMenu) {
            sortControl.classList.remove('open');
            sortTrigger.setAttribute('aria-expanded', 'false');
            sortMenu.hidden = true;
        }
    }

    function updateFilterBadge() {
        const activeCount = (currentStatus !== 'ALL' ? 1 : 0) + (currentWatchStatus !== 'all' ? 1 : 0);
        if (filterBadge) {
            filterBadge.textContent = String(activeCount);
            filterBadge.hidden = activeCount === 0;
        }
        if (dockResetFilters) {
            dockResetFilters.hidden = activeCount === 0;
        }
    }

    if (refreshLibraryButton) {
        refreshLibraryButton.addEventListener('click', async function() {
            const label = this.querySelector('[data-refresh-label]');
            this.disabled = true;
            this.classList.add('is-loading');
            if (label) label.textContent = 'Scanning...';
            if (refreshLibraryStatus) {
                refreshLibraryStatus.textContent = 'Checking anime folders';
                refreshLibraryStatus.classList.remove('is-error');
            }

            try {
                const response = await fetch(this.dataset.refreshUrl, {
                    method: 'POST',
                    headers: {
                        'Accept': 'application/json',
                        'X-AniBase-Action-Token': window.ANIBASE_ACTION_TOKEN || ''
                    }
                });
                const data = await response.json().catch(() => ({}));
                if (!response.ok || !data.ok) {
                    throw new Error(data.message || 'Library refresh failed.');
                }
                if (refreshLibraryStatus) {
                    refreshLibraryStatus.textContent = `Found ${data.anime_count || 0} anime. Reloading...`;
                }
                window.location.reload();
            } catch (error) {
                this.disabled = false;
                this.classList.remove('is-loading');
                if (label) label.textContent = 'Refresh';
                if (refreshLibraryStatus) {
                    refreshLibraryStatus.textContent = error.message || 'Library refresh failed.';
                    refreshLibraryStatus.classList.add('is-error');
                }
            }
        });
    }

    function getNumber(value) {
        const parsed = Number(value);
        return Number.isFinite(parsed) ? parsed : 0;
    }

    function sortCards() {
        if (!collectionGrid) {
            return;
        }

        const sortedCards = [...cards].sort((a, b) => {
            const titleA = a.dataset.title || '';
            const titleB = b.dataset.title || '';
            const scoreA = getNumber(a.dataset.score);
            const scoreB = getNumber(b.dataset.score);
            const episodesA = getNumber(a.dataset.episodes);
            const episodesB = getNumber(b.dataset.episodes);
            const indexA = getNumber(a.dataset.index);
            const indexB = getNumber(b.dataset.index);

            if (currentSort === 'title-asc') {
                return titleA.localeCompare(titleB);
            }

            if (currentSort === 'title-desc') {
                return titleB.localeCompare(titleA);
            }

            if (currentSort === 'score-desc') {
                return scoreB - scoreA || titleA.localeCompare(titleB);
            }

            if (currentSort === 'episodes-desc') {
                return episodesB - episodesA || titleA.localeCompare(titleB);
            }

            return indexA - indexB;
        });

        sortedCards.forEach(card => collectionGrid.appendChild(card));
    }

    function applyFilters() {
        updateFilterBadge();

        sortCards();

        let visibleCount = 0;
        cards.forEach((card) => {
            const status = card.getAttribute('data-status');
            const watchStatus = card.dataset.watchStatus || '';

            const matchesStatus = (currentStatus === 'ALL' || status === currentStatus);
            const matchesWatchStatus = (currentWatchStatus === 'all' || watchStatus === currentWatchStatus);

            if (matchesStatus && matchesWatchStatus) {
                card.style.display = "flex";
                visibleCount++;
            } else {
                card.style.display = "none";
                card.classList.remove('filter-item');
            }
        });

        if (libraryCountBadge && libraryCountBadge.textContent !== String(visibleCount)) {
            libraryCountBadge.textContent = String(visibleCount);
            libraryCountBadge.setAttribute('aria-label', `${visibleCount} ${visibleCount === 1 ? 'title' : 'titles'}`);
        }

        if (libraryFilterEmpty) {
            libraryFilterEmpty.hidden = isLibraryEmpty ? false : visibleCount > 0;
            if (!isLibraryEmpty && visibleCount === 0) {
                closeDockMenus();
            }
        }
        document.dispatchEvent(new Event('home:filtered'));

    }

    filterBtns.forEach(btn => {
        btn.addEventListener('click', function(e) {
            e.preventDefault();
            filterBtns.forEach(b => {
                const active = b === this;
                b.classList.toggle('active', active);
                b.setAttribute('aria-pressed', active ? 'true' : 'false');
            });
            currentStatus = this.getAttribute('data-filter');
            applyFilters();
        });
    });

    watchFilterBtns.forEach(btn => {
        btn.addEventListener('click', function() {
            const selected = this.getAttribute('data-watch-filter') || 'all';
            currentWatchStatus = selected;
            watchFilterBtns.forEach(b => {
                const isMatch = (b.getAttribute('data-watch-filter') || 'all') === selected;
                b.classList.toggle('active', isMatch);
                if (b.hasAttribute('aria-pressed')) {
                    b.setAttribute('aria-pressed', isMatch ? 'true' : 'false');
                }
            });
            applyFilters();
        });
    });

    function resetAllFilters() {
        currentStatus = 'ALL';
        currentWatchStatus = 'all';
        filterBtns.forEach(btn => {
            const active = btn.getAttribute('data-filter') === 'ALL';
            btn.classList.toggle('active', active);
            btn.setAttribute('aria-pressed', active ? 'true' : 'false');
        });
        watchFilterBtns.forEach(btn => {
            const isAll = btn.getAttribute('data-watch-filter') === 'all';
            btn.classList.toggle('active', isAll);
            if (btn.hasAttribute('aria-pressed')) {
                btn.setAttribute('aria-pressed', isAll ? 'true' : 'false');
            }
        });
        applyFilters();
    }

    if (libraryResetFilters) {
        libraryResetFilters.addEventListener('click', resetAllFilters);
    }
    if (dockResetFilters) {
        dockResetFilters.addEventListener('click', resetAllFilters);
    }

    if (filterTrigger && filterControl && filterPopover) {
        filterTrigger.addEventListener('click', function(e) {
            e.stopPropagation();
            const willOpen = filterPopover.hidden;
            closeDockMenus();
            if (willOpen) {
                filterControl.classList.add('open');
                filterTrigger.setAttribute('aria-expanded', 'true');
                filterPopover.hidden = false;
            }
        });
    }

    if (sortTrigger && sortControl && sortMenu) {
        sortTrigger.addEventListener('click', function(e) {
            e.stopPropagation();
            const willOpen = sortMenu.hidden;
            closeDockMenus();
            if (willOpen) {
                sortControl.classList.add('open');
                sortTrigger.setAttribute('aria-expanded', 'true');
                sortMenu.hidden = false;
            }
        });
    }

    sortOptions.forEach(option => {
        option.addEventListener('click', function() {
            sortOptions.forEach(item => {
                item.classList.remove('active');
                item.setAttribute('aria-pressed', 'false');
            });

            this.classList.add('active');
            this.setAttribute('aria-pressed', 'true');
            currentSort = this.dataset.sort || 'default';
            if (sortLabel) {
                sortLabel.textContent = this.textContent.trim();
            }
            closeDockMenus();
            applyFilters();
        });
    });

    document.addEventListener('click', function(e) {
        const insideFilter = filterControl && filterControl.contains(e.target);
        const insideSort = sortControl && sortControl.contains(e.target);
        if (!insideFilter && !insideSort) {
            closeDockMenus();
        }
    });

    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape') closeDockMenus();
    });
    document.addEventListener('home:dock-hide', closeDockMenus);

    const continueGrid = document.getElementById('continueGrid');
    const continueCountBadge = document.getElementById('homeResumeCount');

    function updateContinueCount() {
        const items = continueGrid ? Array.from(continueGrid.querySelectorAll('.home-resume-card')) : [];
        if (continueCountBadge) {
            continueCountBadge.textContent = String(items.length);
            continueCountBadge.setAttribute('aria-label', `${items.length} items`);
        }
        if (continueSection) {
            continueSection.hidden = items.length === 0;
        }
    }

    document.querySelectorAll('.home-resume-progress-fill[data-progress]').forEach(fill => {
        const value = Number(fill.dataset.progress);
        const progress = Number.isFinite(value) ? Math.max(0, Math.min(100, value)) : 0;
        fill.style.width = `${progress}%`;
    });

    const airingCountdowns = document.querySelectorAll('.anime-airing-countdown[data-airing-at]');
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

    function updateAiringCountdowns() {
        const nowSeconds = Math.floor(Date.now() / 1000);
        airingCountdowns.forEach(card => {
            const airingAt = Number(card.dataset.airingAt || 0);
            const output = card.querySelector('[data-airing-countdown]');
            if (!airingAt || !output) {
                return;
            }

            output.textContent = formatAiringCountdown(airingAt - nowSeconds);
            card.hidden = !output.textContent;
        });
    }

    let homeAiringInterval = null;
    function startHomeAiringTimer() {
        if (homeAiringInterval) clearInterval(homeAiringInterval);
        if (!document.hidden && airingCountdowns.length) {
            updateAiringCountdowns();
            homeAiringInterval = setInterval(updateAiringCountdowns, 1000);
        }
    }
    function stopHomeAiringTimer() {
        if (homeAiringInterval) {
            clearInterval(homeAiringInterval);
            homeAiringInterval = null;
        }
    }

    if (airingCountdowns.length) {
        startHomeAiringTimer();
        document.addEventListener('visibilitychange', () => {
            if (document.hidden) stopHomeAiringTimer();
            else startHomeAiringTimer();
        });
    }

    document.querySelectorAll('.home-resume-remove').forEach(button => {
        button.addEventListener('click', async function(e) {
            e.preventDefault();
            e.stopPropagation();

            const historyKey = this.dataset.historyKey;
            if (!historyKey) {
                return;
            }

            this.disabled = true;
            this.textContent = '…';

            try {
                const response = await fetch('/api/watch-history/remove', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-AniBase-Action-Token': window.ANIBASE_ACTION_TOKEN || ''
                    },
                    body: JSON.stringify({ history_key: historyKey })
                });
                const data = await response.json().catch(() => ({}));
                if (!response.ok || !data.ok) {
                    throw new Error(data.message || 'Failed to remove watch history entry');
                }

                const card = this.closest('.home-resume-card');
                if (card) {
                    card.remove();
                }
                updateContinueCount();
            } catch (error) {
                console.error('Failed to remove watch history entry', error);
                showHomeStatus(error.message || 'Failed to remove watch history entry.', true);
            } finally {
                this.disabled = false;
                if (this.isConnected) {
                    this.textContent = '×';
                }
            }
        });
    });

    updateContinueCount();
    applyFilters();
});
