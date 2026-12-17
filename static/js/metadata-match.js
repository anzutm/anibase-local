(() => {
    let dispose = null;
    window.initializeMetadataMatch = function initializeMetadataMatch() {
        dispose?.();
        const modal = document.getElementById('metadataMatchModal');
        const form = document.getElementById('metadataSearchForm');
        const input = document.getElementById('metadataSearchInput');
        const results = document.getElementById('metadataSearchResults');
        const status = document.getElementById('metadataMatchStatus');
        const automaticButton = document.getElementById('metadataAutoMatchBtn');
        const scriptElement = document.getElementById('metadataMatchScript');
        const animeName = scriptElement?.dataset.animeName || '';
        const seasonName = scriptElement?.dataset.seasonName || '';
        const mediaType = scriptElement?.dataset.mediaType || 'anime';
        const movieFilename = scriptElement?.dataset.movieFilename || '';
        let searchController = null;
        let loadingTimer = null;
        let saving = false;
        let opener = null;
        let closeTimer = null;
        let lastQuery = null;
        const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
        const listeners = new AbortController();
        const options = { signal: listeners.signal };

        if (!modal || !form || !input || !results || !status) return;

        function setStatus(message, kind = '') {
            status.textContent = message;
            status.dataset.kind = kind;
        }

        function actionHeaders() {
            const headers = { 'Content-Type': 'application/json' };
            if (window.ANIBASE_ACTION_TOKEN) {
                headers['X-AniBase-Action-Token'] = window.ANIBASE_ACTION_TOKEN;
            }
            return headers;
        }

        function cancelSearch() {
            searchController?.abort();
            searchController = null;
            clearTimeout(loadingTimer);
            form.classList.remove('is-busy');
            results.removeAttribute('aria-busy');
        }

        function closeModal() {
            if (modal.hidden || modal.inert || saving) return;
            cancelSearch();
            modal.classList.remove('is-open');
            document.body.classList.remove('metadata-modal-open');
            if (opener?.isConnected) opener.focus({ preventScroll: true });
            if (modal.contains(document.activeElement)) document.activeElement.blur();
            modal.inert = true;
            if (reducedMotion.matches) modal.hidden = true;
            else closeTimer = setTimeout(() => { modal.hidden = true; }, 130);
        }

        function openModal(event) {
            if (!modal.hidden && !modal.inert) return;
            clearTimeout(closeTimer);
            opener = event.currentTarget;
            modal.hidden = false;
            modal.inert = false;
            document.body.classList.add('metadata-modal-open');
            void modal.offsetWidth;
            modal.classList.add('is-open');
            input.focus({ preventScroll: true });
            if (lastQuery !== input.value.trim()) searchAniList();
        }

        dispose = () => {
            listeners.abort();
            clearTimeout(closeTimer);
            cancelSearch();
            document.body.classList.remove('metadata-modal-open');
        };

        function addText(element, text) {
            if (text !== null && text !== undefined && text !== '') {
                element.textContent = String(text);
            }
        }

        function renderResults(items) {
            results.replaceChildren();
            if (!items.length) {
                const empty = document.createElement('div');
                empty.className = 'metadata-results-empty';
                empty.textContent = 'No matching anime found. Try another title or its romaji name.';
                results.appendChild(empty);
                return;
            }

            items.forEach((item) => {
                const card = document.createElement('article');
                card.className = 'metadata-result-card';

                const poster = document.createElement('div');
                poster.className = 'metadata-result-poster';
                if (item.poster) {
                    const image = document.createElement('img');
                    image.src = item.poster;
                    image.alt = '';
                    image.loading = 'lazy';
                    image.addEventListener('error', () => {
                        poster.classList.add('is-broken');
                        poster.textContent = 'No image';
                    }, { once: true });
                    poster.appendChild(image);
                } else {
                    poster.textContent = 'No image';
                }

                const copy = document.createElement('div');
                copy.className = 'metadata-result-copy';
                const title = document.createElement('h3');
                addText(title, item.title || item.romaji_title || 'Untitled');
                title.title = title.textContent;
                copy.appendChild(title);

                if (item.romaji_title && item.romaji_title !== item.title) {
                    const alternate = document.createElement('p');
                    addText(alternate, item.romaji_title);
                    copy.appendChild(alternate);
                }

                const facts = document.createElement('div');
                facts.className = 'metadata-result-facts';
                [item.format, item.year, item.season, item.episodes ? `${item.episodes} eps` : null]
                    .filter(Boolean)
                    .forEach((fact) => {
                        const chip = document.createElement('span');
                        addText(chip, fact);
                        facts.appendChild(chip);
                    });
                copy.appendChild(facts);

                const select = document.createElement('button');
                select.type = 'button';
                select.className = 'metadata-result-select';
                select.dataset.provider = item.provider || 'anilist';
                select.dataset.anilistId = item.anilist_id || '';
                select.dataset.malId = item.mal_id || '';
                select.dataset.title = item.title || item.romaji_title || '';
                select.textContent = 'Use match';

                card.append(poster, copy, select);
                results.appendChild(card);
            });
        }

        async function searchAniList() {
            const query = input.value.trim();
            if (query.length < 2) {
                setStatus('Enter at least two characters.', 'error');
                return;
            }

            if (saving || modal.inert) return;
            cancelSearch();
            lastQuery = null;
            results.replaceChildren();
            setStatus('');
            const controller = new AbortController();
            searchController = controller;
            form.classList.add('is-busy');
            results.setAttribute('aria-busy', 'true');
            loadingTimer = setTimeout(() => {
                const placeholder = document.createElement('div');
                placeholder.className = 'metadata-search-skeleton';
                placeholder.setAttribute('aria-hidden', 'true');
                results.replaceChildren(placeholder);
                setStatus('Searching AniList…', 'loading');
            }, 150);
            try {
                const movieFilter = mediaType === 'movie' ? '&media_type=movie' : '';
                const response = await fetch(`/api/anilist/search?q=${encodeURIComponent(query)}${movieFilter}`, {
                    signal: controller.signal,
                });
                const data = await response.json().catch(() => ({}));
                if (!response.ok || !data.ok) throw new Error(data.message || 'Metadata search failed.');
                if (searchController !== controller) return;
                const items = Array.isArray(data.results) ? data.results : [];
                lastQuery = query;
                renderResults(items);
                setStatus(`${items.length} result${items.length === 1 ? '' : 's'} found.`, 'success');
            } catch (error) {
                if (searchController !== controller) return;
                results.replaceChildren();
                setStatus(error.message || 'Unable to search metadata.', 'error');
            } finally {
                if (searchController === controller) cancelSearch();
            }
        }

        function setSaving(value) {
            saving = value;
            modal.querySelector('.metadata-match-dialog').setAttribute('aria-busy', String(value));
            modal.querySelectorAll('.metadata-result-select, #metadataAutoMatchBtn, button[type="submit"]')
                .forEach((button) => button.setAttribute('aria-disabled', String(value)));
            input.readOnly = value;
        }

        async function saveMatch(button) {
            if (saving || searchController || modal.inert) return;
            const provider = button.dataset.provider || 'anilist';
            const providerId = Number(provider === 'tenrai' ? button.dataset.malId : button.dataset.anilistId);
            if (!Number.isInteger(providerId) || providerId <= 0) return;

            setSaving(true);
            setStatus(`Loading metadata for ${button.dataset.title || 'selected title'}...`, 'loading');
            try {
                const response = await fetch('/api/anime/metadata-match', {
                    method: 'POST',
                    headers: actionHeaders(),
                    body: JSON.stringify({
                        anime_name: animeName,
                        ...(seasonName ? { season_name: seasonName } : {}),
                        ...(mediaType === 'movie' ? { media_type: 'movie', movie_filename: movieFilename } : {}),
                        provider,
                        ...(provider === 'tenrai' ? { mal_id: providerId } : { anilist_id: providerId })
                    })
                });
                const data = await response.json().catch(() => ({}));
                if (!response.ok || !data.ok) {
                    throw new Error(data.message || 'Could not save this match.');
                }
                setStatus('Match saved. Refreshing the page...', 'success');
                window.location.reload();
            } catch (error) {
                setSaving(false);
                setStatus(error.message || 'Could not save this match.', 'error');
            }
        }

        document.querySelectorAll('[data-metadata-match-open]').forEach((button) => {
            button.addEventListener('click', openModal, options);
        });
        document.querySelectorAll('[data-metadata-match-close]').forEach((button) => {
            button.addEventListener('click', closeModal, options);
        });
        form.addEventListener('submit', (event) => {
            event.preventDefault();
            searchAniList();
        }, options);
        input.addEventListener('input', () => {
            if (input.value.trim() === lastQuery && !searchController) return;
            lastQuery = null;
            cancelSearch();
            results.replaceChildren();
            setStatus('Search for the correct title, then choose its metadata.');
        }, options);
        results.addEventListener('click', (event) => {
            const target = event.target instanceof Element
                ? event.target.closest('.metadata-result-select')
                : null;
            if (target) saveMatch(target);
        }, options);

        if (automaticButton) {
            automaticButton.addEventListener('click', async () => {
                if (saving || modal.inert) return;
                const ok = window.AniBaseUI
                    ? await window.AniBaseUI.confirm('Remove the manual match and return to folder-name matching?', {
                        title: 'Reset Metadata Match',
                        confirmText: 'Reset Match',
                    })
                    : false;
                if (!ok) return;
                cancelSearch();
                setSaving(true);
                setStatus('Restoring automatic matching...', 'loading');
                try {
                    const response = await fetch('/api/anime/metadata-match', {
                        method: 'POST',
                        headers: actionHeaders(),
                        body: JSON.stringify({
                            anime_name: animeName,
                            ...(seasonName ? { season_name: seasonName } : {}),
                            ...(mediaType === 'movie' ? { media_type: 'movie', movie_filename: movieFilename } : {}),
                            automatic: true
                        })
                    });
                    const data = await response.json().catch(() => ({}));
                    if (!response.ok || !data.ok) {
                        throw new Error(data.message || 'Could not restore automatic matching.');
                    }
                    window.location.reload();
                } catch (error) {
                    setSaving(false);
                    setStatus(error.message || 'Could not restore automatic matching.', 'error');
                }
            }, options);
        }

        document.addEventListener('keydown', (event) => {
            if (modal.hidden || modal.inert) return;
            if (event.key === 'Escape') {
                event.preventDefault();
                closeModal();
            } else if (event.key === 'Tab') {
                const controls = [...modal.querySelectorAll('button:not(:disabled), input:not(:disabled)')];
                const first = controls[0];
                const last = controls[controls.length - 1];
                if (event.shiftKey && document.activeElement === first) {
                    event.preventDefault();
                    last.focus();
                } else if (!event.shiftKey && document.activeElement === last) {
                    event.preventDefault();
                    first.focus();
                }
            }
        }, options);
    };
    window.initializeMetadataMatch();
})();
