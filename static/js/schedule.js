(() => {
    const clockRoot = document.getElementById('scheduleNowClock');
    const clockHM = document.getElementById('schClockHM');
    const clockSec = document.getElementById('schClockSec');
    const clockMeta = document.getElementById('schClockMeta');
    const visibleCountEl = document.getElementById('scheduleVisibleCount');
    const searchInput = document.getElementById('scheduleSearchInput');
    const searchClearBtn = document.getElementById('schSearchClearBtn');
    const jumpNowBtn = document.getElementById('schJumpNowBtn');
    const toggleAiredBtn = document.getElementById('schToggleAiredBtn');
    const emptyStateEl = document.getElementById('scheduleEmptyState');
    const nowDivider = document.getElementById('scheduleNowDivider');

    const deskLayout = document.getElementById('v2RenderReady');
    const spotlightWrap = document.getElementById('schSpotlightWrap');
    const spotlightCard = document.getElementById('schSpotlightCard');
    const spotlightImg = document.getElementById('schSpotlightImg');
    const spotlightBadge = document.getElementById('schSpotlightBadge');
    const spotlightStatus = document.getElementById('schSpotlightStatus');
    const spotlightTitle = document.getElementById('schSpotlightTitle');
    const spotlightMeta = document.getElementById('schSpotlightMeta');
    const spotlightCta = document.getElementById('schSpotlightCta');
    const spotlightCtaLabel = document.getElementById('schSpotlightCtaLabel');

    const scopeTabs = Array.from(document.querySelectorAll('.sch-scope-btn[data-schedule-scope]'));
    const dayIndexLinks = Array.from(document.querySelectorAll('.sch-day-index-item[data-day-jump]'));
    const daySections = Array.from(document.querySelectorAll('.sch-day[data-schedule-day]'));
    const slots = Array.from(document.querySelectorAll('.sch-slot[data-slot-ts]'));
    const rows = Array.from(document.querySelectorAll('.sch-row[data-airing-at]'));

    const serverNowMs = clockRoot && clockRoot.dataset.nowIso
        ? Date.parse(clockRoot.dataset.nowIso)
        : Date.now();
    const pageLoadedMs = Date.now();
    const tzOffsetMin = clockRoot ? Number(clockRoot.dataset.tzOffset || 0) : 0;
    const tzLabel = clockRoot ? (clockRoot.dataset.tzLabel || '') : '';

    const WEEKDAYS = ['SUN', 'MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT'];
    const MONTHS = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'];

    const lookaheadDays = Number(deskLayout?.dataset.lookaheadDays || 3);
    let scheduleScope = deskLayout?.dataset.scheduleScope === 'library' ? 'library' : 'all';
    let searchTerm = '';
    let showAired = false;

    function getNowMs() {
        return serverNowMs + (Date.now() - pageLoadedMs);
    }

    function getShiftedDate(epochMs) {
        return new Date(epochMs + tzOffsetMin * 60000);
    }

    function getTimestampMs(el, isoKey, secKey) {
        const iso = el.dataset[isoKey];
        const parsed = iso ? Date.parse(iso) : NaN;
        if (Number.isFinite(parsed)) return parsed;
        const sec = Number(el.dataset[secKey]);
        return Number.isFinite(sec) ? sec * 1000 : NaN;
    }

    function formatLocalDateKey(epochMs) {
        const d = getShiftedDate(epochMs);
        return `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, '0')}-${String(d.getUTCDate()).padStart(2, '0')}`;
    }

    function formatCountdown(seconds) {
        const totalMin = Math.max(0, Math.ceil(seconds / 60));
        const totalHours = Math.floor(totalMin / 60);
        if (totalHours >= 24) {
            const days = Math.floor(totalHours / 24);
            const remH = totalHours % 24;
            return remH > 0 ? `in ${days}d ${remH}h` : `in ${days}d`;
        }
        const m = totalMin % 60;
        if (totalHours > 0 && m > 0) return `in ${totalHours}h ${m}m`;
        if (totalHours > 0) return `in ${totalHours}h`;
        return `in ${m}m`;
    }

    function updateStudioClock() {
        const d = getShiftedDate(getNowMs());
        const hh = String(d.getUTCHours()).padStart(2, '0');
        const mm = String(d.getUTCMinutes()).padStart(2, '0');
        const ss = String(d.getUTCSeconds()).padStart(2, '0');
        if (clockHM) clockHM.textContent = `${hh}:${mm}`;
        if (clockSec) clockSec.textContent = `:${ss}`;
        if (clockMeta) {
            const dow = WEEKDAYS[d.getUTCDay()];
            const day = String(d.getUTCDate()).padStart(2, '0');
            const mon = MONTHS[d.getUTCMonth()];
            clockMeta.textContent = `${tzLabel} \u00B7 ${dow} ${day} ${mon}`;
        }
    }

    function setRowStatus(row, cls, text, isSoon = false) {
        const el = row.querySelector('[data-status-label]');
        if (!el) return;
        el.textContent = text;
        el.classList.remove('schedule-status-aired', 'schedule-status-airing-now', 'schedule-status-upcoming', 'is-soon');
        el.classList.add(`schedule-status-${cls}`);
        if (isSoon && cls === 'upcoming') {
            el.classList.add('is-soon');
        }
    }

    const spotlightTop = spotlightCard ? spotlightCard.querySelector('.sch-spotlight-top') : null;
    const spotlightBottom = spotlightCard ? spotlightCard.querySelector('.sch-spotlight-bottom') : null;
    let lastSpotlightKey = '';
    let spotlightSeq = 0;

    function applySpotlightContent(r, chosenTs, isLive) {
        spotlightCard.classList.toggle('is-live', isLive);
        spotlightCard.classList.toggle('is-next', !isLive);

        if (spotlightImg && r.dataset.poster) {
            spotlightImg.src = r.dataset.poster;
            spotlightImg.alt = r.dataset.title || '';
        }
        if (spotlightBadge) {
            spotlightBadge.textContent = isLive ? 'LIVE NOW' : 'UP NEXT';
        }
        if (spotlightStatus) {
            spotlightStatus.hidden = isLive;
            if (!isLive) {
                spotlightStatus.textContent = formatCountdown((chosenTs - getNowMs()) / 1000);
            }
        }
        if (spotlightTitle) {
            spotlightTitle.textContent = r.dataset.title || '';
        }
        if (spotlightMeta) {
            const parts = [
                r.dataset.episode ? `Ep ${r.dataset.episode}` : 'Ep TBA',
                r.dataset.time || '',
                r.dataset.format || ''
            ].filter(Boolean);
            spotlightMeta.innerHTML = parts
                .map(p => `<span>${p.replace(/</g, '&lt;')}</span>`)
                .join('<span class="sch-dot" aria-hidden="true">&middot;</span>');
        }

        const detailUrl = r.dataset.detailUrl || '';
        spotlightCard.dataset.activeDetailUrl = detailUrl;
        spotlightCard.dataset.activeTitle = r.dataset.title || '';
        spotlightCard.classList.add('is-clickable');
        if (spotlightCard.tagName === 'A') {
            if (detailUrl) {
                spotlightCard.setAttribute('href', detailUrl);
            } else {
                spotlightCard.removeAttribute('href');
            }
        }
        if (spotlightCta) spotlightCta.hidden = false;
        if (spotlightCtaLabel) {
            const isInLibrary = r.dataset.inLibrary === '1';
            spotlightCtaLabel.textContent = isInLibrary
                ? 'Open in Library'
                : (detailUrl ? 'Anime Info' : 'Search in Download Hub');
        }
    }

    function updateSpotlightFromRows(nowMs) {
        if (!spotlightWrap || !spotlightCard) return;

        // Pick the best live or upcoming show matching current scope
        const eligible = rows.filter(r => scheduleScope !== 'library' || r.dataset.inLibrary === '1');
        let bestLive = null;
        let bestNext = null;

        for (const r of eligible) {
            const ts = getTimestampMs(r, 'airingIso', 'airingAt');
            if (!Number.isFinite(ts)) continue;
            if (ts <= nowMs && nowMs < ts + 1800000) {
                if (!bestLive) bestLive = { row: r, ts };
            } else if (ts > nowMs) {
                if (!bestNext || ts < bestNext.ts) bestNext = { row: r, ts };
            }
        }

        const chosen = bestLive || bestNext;
        if (!chosen) {
            spotlightWrap.hidden = true;
            lastSpotlightKey = '';
            return;
        }

        spotlightWrap.hidden = false;
        const r = chosen.row;
        const isLive = Boolean(bestLive);
        const nextKey = `${r.dataset.title || ''}|${r.dataset.episode || ''}|${isLive ? '1' : '0'}`;

        // Same spotlight item or initial load or reduced-motion: update directly without flicker
        if (!lastSpotlightKey || nextKey === lastSpotlightKey || reduceMotion || typeof spotlightCard.animate !== 'function') {
            lastSpotlightKey = nextKey;
            applySpotlightContent(r, chosen.ts, isLive);
            return;
        }

        lastSpotlightKey = nextKey;
        const seq = ++spotlightSeq;
        const nextPoster = r.dataset.poster || '';

        // Subtle exit fade + scale before swapping to the new anime
        const outOpts = { duration: 150, easing: 'ease-out', fill: 'forwards' };
        if (spotlightImg) {
            spotlightImg.animate([{ opacity: 1, transform: 'scale(1)' }, { opacity: 0.12, transform: 'scale(1.03)' }], outOpts);
        }
        if (spotlightBottom) {
            spotlightBottom.animate([{ opacity: 1, transform: 'translate3d(0, 0, 0)' }, { opacity: 0, transform: 'translate3d(0, 8px, 0)' }], outOpts);
        }
        if (spotlightTop) {
            spotlightTop.animate([{ opacity: 1 }, { opacity: 0 }], outOpts);
        }

        const commitIn = () => {
            if (seq !== spotlightSeq) return;
            applySpotlightContent(r, chosen.ts, isLive);
            if (spotlightImg) {
                spotlightImg.animate([
                    { opacity: 0.12, transform: 'scale(1.07)' },
                    { opacity: 1, transform: 'scale(1)' }
                ], { duration: 420, easing: 'cubic-bezier(0.16, 1, 0.3, 1)', fill: 'both' });
            }
            if (spotlightTop) {
                spotlightTop.animate([
                    { opacity: 0, transform: 'translate3d(0, -4px, 0)' },
                    { opacity: 1, transform: 'translate3d(0, 0, 0)' }
                ], { duration: 300, delay: 30, easing: 'cubic-bezier(0.16, 1, 0.3, 1)', fill: 'both' });
            }
            if (spotlightBottom) {
                spotlightBottom.animate([
                    { opacity: 0, transform: 'translate3d(0, 12px, 0)' },
                    { opacity: 1, transform: 'translate3d(0, 0, 0)' }
                ], { duration: 380, delay: 45, easing: 'cubic-bezier(0.16, 1, 0.3, 1)', fill: 'both' });
            }
        };

        // Preload poster image briefly (capped at 160ms) so the crossfade never flashes an empty box
        let done = false;
        const finish = () => {
            if (done) return;
            done = true;
            commitIn();
        };
        if (nextPoster) {
            const preload = new Image();
            preload.onload = () => setTimeout(finish, 110);
            preload.onerror = () => setTimeout(finish, 110);
            preload.src = nextPoster;
            setTimeout(finish, 175);
        } else {
            setTimeout(finish, 150);
        }
    }

    function applyFiltersAndLiveState() {
        const nowMs = getNowMs();
        const todayKey = formatLocalDateKey(nowMs);
        let totalMatching = 0;

        let nearestUpcomingTs = Infinity;
        rows.forEach(row => {
            const matchSearch = !searchTerm || (row.dataset.title || '').toLowerCase().includes(searchTerm);
            const matchScope = scheduleScope !== 'library' || row.dataset.inLibrary === '1';
            if (!matchSearch || !matchScope) return;
            const ts = getTimestampMs(row, 'airingIso', 'airingAt');
            if (Number.isFinite(ts) && ts > nowMs && ts < nearestUpcomingTs) {
                nearestUpcomingTs = ts;
            }
        });

        // 1. Update live status on every row & apply scope + search
        rows.forEach(row => {
            const ts = getTimestampMs(row, 'airingIso', 'airingAt');
            row.classList.remove('is-past', 'is-current', 'is-upcoming');
            if (Number.isFinite(ts)) {
                if (ts <= nowMs && nowMs < ts + 1800000) {
                    row.classList.add('is-current');
                    setRowStatus(row, 'airing-now', 'Live');
                } else if (ts > nowMs) {
                    row.classList.add('is-upcoming');
                    const diffMs = ts - nowMs;
                    const isSoon = diffMs <= 7200000 || ts === nearestUpcomingTs;
                    setRowStatus(row, 'upcoming', formatCountdown(diffMs / 1000), isSoon);
                } else {
                    row.classList.add('is-past');
                    setRowStatus(row, 'aired', 'Aired');
                }
            }

            const title = (row.dataset.title || '').toLowerCase();
            const matchSearch = !searchTerm || title.includes(searchTerm);
            const matchScope = scheduleScope !== 'library' || row.dataset.inLibrary === '1';
            const visible = matchSearch && matchScope;
            row.hidden = !visible;
            if (visible) totalMatching += 1;
        });

        // 2. Classify slots & compute smart "Earlier Today" collapse
        let todayPastSlots = [];
        let todayFutureOrLiveSlots = [];
        let todayPastRowsCount = 0;

        slots.forEach(slot => {
            const visibleRows = Array.from(slot.querySelectorAll('.sch-row:not([hidden])'));
            const hasRows = visibleRows.length > 0;
            const slotTs = getTimestampMs(slot, 'slotIso', 'slotTs');
            slot.classList.remove('is-past', 'is-current', 'is-upcoming');

            if (Number.isFinite(slotTs)) {
                if (slotTs <= nowMs && nowMs < slotTs + 1800000) slot.classList.add('is-current');
                else if (slotTs > nowMs) slot.classList.add('is-upcoming');
                else slot.classList.add('is-past');
            }

            slot.dataset.hasMatching = hasRows ? '1' : '0';
            slot.hidden = !hasRows;

            if (hasRows && slot.dataset.slotDate === todayKey) {
                if (slot.classList.contains('is-past')) {
                    todayPastSlots.push(slot);
                    todayPastRowsCount += visibleRows.length;
                } else {
                    todayFutureOrLiveSlots.push(slot);
                }
            }
        });

        // Collapse "Earlier today" by default ONLY when there are both past AND live/upcoming slots on Today and no search active
        const canCollapseEarlier = todayPastSlots.length > 0 && todayFutureOrLiveSlots.length > 0 && !searchTerm;
        const shouldHideEarlier = canCollapseEarlier && !showAired;

        if (shouldHideEarlier) {
            todayPastSlots.forEach(s => { s.hidden = true; });
        }

        // Update "Earlier today" strip & toolbar Show/Hide aired button
        daySections.forEach(day => {
            const key = day.dataset.scheduleDay;
            const earlierBtn = day.querySelector(`[data-earlier-toggle="${key}"]`);
            if (earlierBtn) {
                if (key === todayKey && canCollapseEarlier) {
                    earlierBtn.hidden = false;
                    earlierBtn.setAttribute('aria-expanded', showAired ? 'true' : 'false');
                    earlierBtn.classList.toggle('is-open', showAired);
                    const textEl = earlierBtn.querySelector('.sch-earlier-text');
                    if (textEl) {
                        textEl.textContent = showAired
                            ? `Hide earlier today (${todayPastRowsCount} aired)`
                            : `Earlier today \u00B7 ${todayPastRowsCount} aired`;
                    }
                } else {
                    earlierBtn.hidden = true;
                }
            }

            const dayMatchingRows = day.querySelectorAll('.sch-row:not([hidden])').length;
            day.hidden = dayMatchingRows === 0;
            const dayCountEl = day.querySelector('[data-day-count]');
            if (dayCountEl) dayCountEl.textContent = String(dayMatchingRows);

            const idxLink = document.querySelector(`.sch-day-index-item[data-day-jump="${key}"]`);
            const idxCount = document.querySelector(`[data-day-index-count="${key}"]`);
            if (idxLink) idxLink.hidden = dayMatchingRows === 0;
            if (idxCount) idxCount.textContent = String(dayMatchingRows);
        });

        if (toggleAiredBtn) {
            toggleAiredBtn.hidden = !canCollapseEarlier;
            toggleAiredBtn.setAttribute('aria-pressed', showAired ? 'true' : 'false');
            toggleAiredBtn.textContent = showAired ? 'Hide aired' : `Show aired (${todayPastRowsCount})`;
        }

        // 3. Place inline NOW divider cleanly inside Today's slots container
        if (nowDivider) {
            const todaySlotsWrap = document.querySelector(`[data-day-slots="${todayKey}"]`);
            if (todaySlotsWrap && (todayPastSlots.length > 0 || todayFutureOrLiveSlots.length > 0)) {
                const firstUpcomingOrLive = todayFutureOrLiveSlots[0] || null;
                if (firstUpcomingOrLive) {
                    todaySlotsWrap.insertBefore(nowDivider, firstUpcomingOrLive);
                } else {
                    todaySlotsWrap.appendChild(nowDivider);
                }
                nowDivider.hidden = false;
            } else {
                nowDivider.hidden = true;
            }
        }

        if (jumpNowBtn) {
            jumpNowBtn.hidden = !nowDivider || nowDivider.hidden;
        }

        if (visibleCountEl) {
            visibleCountEl.textContent = `${totalMatching} title${totalMatching === 1 ? '' : 's'}`;
        }

        if (emptyStateEl) {
            emptyStateEl.hidden = totalMatching > 0;
            const p = emptyStateEl.querySelector('p');
            if (p) {
                p.textContent = scheduleScope === 'library'
                    ? `No airing anime from your library found for the next ${lookaheadDays} days.`
                    : 'No broadcasts match your current filter.';
            }
        }

        if (deskLayout) {
            deskLayout.classList.toggle('is-scope-library', scheduleScope === 'library');
        }

        scopeTabs.forEach(tab => {
            const active = tab.dataset.scheduleScope === scheduleScope;
            tab.classList.toggle('active', active);
            tab.setAttribute('aria-selected', active ? 'true' : 'false');
        });

        updateSpotlightFromRows(nowMs);
    }

    const reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    let scatterObserver = null;
    let scatterBatchQueue = [];
    let scatterBatchRaf = null;

    function animateSlotScatter(slot, staggerIdx) {
        if (!slot || slot.dataset.scatterDone === '1') return;
        slot.dataset.scatterDone = '1';
        slot.classList.remove('sch-scatter-pending');
        if (reduceMotion || typeof slot.animate !== 'function') return;

        // Deterministic subtle editorial scatter vector per slot index
        const seed = Number(slot.dataset.scatterIdx || 0);
        const dir = (seed % 2 === 0) ? 1 : -1;
        const dx = dir * (12 + ((seed * 7) % 14));
        const dy = 20 + ((seed * 5) % 10);
        const rot = dir * (0.45 + ((seed * 3) % 7) * 0.08);
        const delay = Math.min(220, staggerIdx * 36);

        const anim = slot.animate([
            {
                opacity: 0,
                transform: `translate3d(${dx.toFixed(1)}px, ${dy.toFixed(1)}px, 0) rotate(${rot.toFixed(2)}deg) scale(0.985)`
            },
            {
                opacity: 1,
                transform: 'translate3d(0, 0, 0) rotate(0deg) scale(1)'
            }
        ], {
            duration: 540,
            delay,
            easing: 'cubic-bezier(0.16, 1, 0.3, 1)',
            fill: 'backwards'
        });
        anim.onfinish = () => {
            slot.style.opacity = '';
            slot.style.transform = '';
        };
    }

    function flushScatterBatch() {
        scatterBatchRaf = null;
        const batch = scatterBatchQueue.slice();
        scatterBatchQueue.length = 0;
        batch.sort((a, b) => a.getBoundingClientRect().top - b.getBoundingClientRect().top);
        batch.forEach((slot, i) => animateSlotScatter(slot, i));
    }

    function setupScheduleScatter(resetAll = false) {
        if (reduceMotion || !('IntersectionObserver' in window)) {
            slots.forEach(s => {
                s.classList.remove('sch-scatter-pending');
                s.dataset.scatterDone = '1';
            });
            return;
        }

        if (scatterObserver) {
            scatterObserver.disconnect();
            scatterObserver = null;
        }
        scatterBatchQueue.length = 0;

        const visibleSlots = slots.filter(s => !s.hidden);
        const isSearching = Boolean(searchTerm);

        visibleSlots.forEach((slot, idx) => {
            slot.dataset.scatterIdx = String(idx);
            if (isSearching) {
                slot.classList.remove('sch-scatter-pending');
                slot.dataset.scatterDone = '1';
                return;
            }
            if (resetAll || slot.dataset.scatterDone !== '1') {
                slot.dataset.scatterDone = '0';
                slot.classList.add('sch-scatter-pending');
            }
        });

        if (isSearching) return;

        scatterObserver = new IntersectionObserver((entries) => {
            let queued = false;
            entries.forEach(entry => {
                if (entry.isIntersecting && !entry.target.hidden && entry.target.dataset.scatterDone !== '1') {
                    scatterObserver.unobserve(entry.target);
                    scatterBatchQueue.push(entry.target);
                    queued = true;
                }
            });
            if (queued && !scatterBatchRaf) {
                scatterBatchRaf = requestAnimationFrame(flushScatterBatch);
            }
        }, { rootMargin: '0px 0px -24px 0px', threshold: 0.04 });

        visibleSlots.forEach(slot => {
            if (slot.dataset.scatterDone !== '1') {
                scatterObserver.observe(slot);
            }
        });
    }

    // Quick download action for non-library rows & non-library Spotlight card
    rows.forEach(row => {
        if (!row.classList.contains('is-downloadable')) return;
        const openHub = () => {
            const title = row.dataset.title || '';
            if (title && typeof window.openSamehadakuModal === 'function') {
                window.openSamehadakuModal(title, title);
            }
        };
        row.addEventListener('click', openHub);
        row.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                openHub();
            }
        });
    });

    if (spotlightCard) {
        spotlightCard.addEventListener('click', (e) => {
            const detailUrl = spotlightCard.dataset.activeDetailUrl || spotlightCard.getAttribute('href') || '';
            if (!detailUrl) {
                e.preventDefault();
                const title = spotlightCard.dataset.activeTitle || spotlightTitle?.textContent || '';
                if (title && typeof window.openSamehadakuModal === 'function') {
                    window.openSamehadakuModal(title, title);
                }
            }
        });
    }

    // Scope switcher events
    scopeTabs.forEach(tab => {
        tab.addEventListener('click', (e) => {
            e.preventDefault();
            scheduleScope = tab.dataset.scheduleScope || 'all';
            const url = new URL(window.location.href);
            url.searchParams.set('scope', scheduleScope);
            window.history.pushState({ scheduleScope }, '', url);
            applyFiltersAndLiveState();
            setupScheduleScatter(true);
        });
    });

    // Earlier Today strip & toolbar toggle
    function toggleEarlierAired() {
        showAired = !showAired;
        applyFiltersAndLiveState();
        setupScheduleScatter(false);
    }

    document.querySelectorAll('[data-earlier-toggle]').forEach(btn => {
        btn.addEventListener('click', toggleEarlierAired);
    });
    if (toggleAiredBtn) {
        toggleAiredBtn.addEventListener('click', toggleEarlierAired);
    }

    // Jump to Now
    if (jumpNowBtn) {
        jumpNowBtn.addEventListener('click', () => {
            if (nowDivider && !nowDivider.hidden) {
                nowDivider.scrollIntoView({ behavior: 'smooth', block: 'center' });
            }
        });
    }

    // Smooth scroll on 3-Day Index click
    dayIndexLinks.forEach(link => {
        link.addEventListener('click', (e) => {
            const key = link.dataset.dayJump;
            const target = document.getElementById(`schedule-day-${key}`);
            if (target && !target.hidden) {
                e.preventDefault();
                target.scrollIntoView({ behavior: 'smooth', block: 'start' });
                dayIndexLinks.forEach(l => l.classList.toggle('is-active', l === link));
            }
        });
    });

    // Scroll-Spy for 3-Day Index
    if ('IntersectionObserver' in window && daySections.length > 0) {
        const spy = new IntersectionObserver((entries) => {
            const visible = entries
                .filter(e => e.isIntersecting && !e.target.hidden)
                .sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
            if (visible.length > 0) {
                const activeKey = visible[0].target.dataset.scheduleDay;
                dayIndexLinks.forEach(l => l.classList.toggle('is-active', l.dataset.dayJump === activeKey));
            }
        }, { rootMargin: '-140px 0px -55% 0px', threshold: 0.01 });
        daySections.forEach(sec => spy.observe(sec));
    }

    // Search filter
    if (searchInput) {
        searchInput.addEventListener('input', (e) => {
            searchTerm = e.target.value.toLowerCase().trim();
            if (searchClearBtn) searchClearBtn.hidden = !searchTerm;
            applyFiltersAndLiveState();
            setupScheduleScatter(false);
        });
    }
    if (searchClearBtn && searchInput) {
        searchClearBtn.addEventListener('click', () => {
            searchInput.value = '';
            searchTerm = '';
            searchClearBtn.hidden = true;
            searchInput.focus();
            applyFiltersAndLiveState();
            setupScheduleScatter(false);
        });
    }

    const resetBtn = document.querySelector('[data-schedule-reset]');
    if (resetBtn) {
        resetBtn.addEventListener('click', () => {
            scheduleScope = 'all';
            searchTerm = '';
            if (searchInput) searchInput.value = '';
            if (searchClearBtn) searchClearBtn.hidden = true;
            applyFiltersAndLiveState();
            setupScheduleScatter(true);
        });
    }

    window.addEventListener('popstate', () => {
        const params = new URLSearchParams(window.location.search);
        scheduleScope = params.get('scope') === 'library' ? 'library' : 'all';
        applyFiltersAndLiveState();
        setupScheduleScatter(true);
    });

    // Floating Kinetic Anime Preview Card (Desktop Hover)
    function initScheduleHoverPreview() {
        const preview = document.getElementById('scheduleAnimePreview');
        if (!preview) return;
        if (window.matchMedia('(hover: none), (pointer: coarse)').matches) return;

        const imgEl = document.getElementById('schPreviewImg');
        const badgeEl = document.getElementById('schPreviewBadge');
        const titleEl = document.getElementById('schPreviewTitle');
        const metaEl = document.getElementById('schPreviewMeta');
        const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');

        let activeRow = null;
        let rafId = null;
        let targetX = 0;
        let targetY = 0;
        let curX = 0;
        let curY = 0;
        let lastX = 0;
        let initialized = false;

        const CARD_W = 224;
        const CARD_H = 360;
        const OFFSET_X = 24;
        const OFFSET_Y = -56;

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
                rafId = null;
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
            const poster = row.dataset.poster || '';
            const title = row.dataset.title || '';
            const ep = row.dataset.episode ? `Ep ${row.dataset.episode}` : 'Ep TBA';
            const fmt = row.dataset.format || '';
            const time = row.dataset.time || '';
            const inLib = row.dataset.inLibrary === '1';
            const statusNode = row.querySelector('[data-status-label]');
            const statusText = statusNode ? statusNode.textContent.trim() : '';

            if (imgEl && imgEl.getAttribute('src') !== poster) {
                imgEl.src = poster || '/static/img/arcana.jpg';
            }
            if (titleEl) titleEl.textContent = title;
            if (badgeEl) {
                badgeEl.textContent = inLib ? 'In Library' : ep;
                badgeEl.classList.toggle('is-library', inLib);
            }
            if (metaEl) {
                const parts = inLib ? [ep, time, fmt, statusText] : [time, fmt, statusText];
                metaEl.textContent = parts.filter(Boolean).join(' · ');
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

        rows.forEach((row) => {
            row.addEventListener('pointerenter', (e) => {
                if (e.pointerType === 'touch') return;
                showPreview(row, e);
            });
            row.addEventListener('pointermove', (e) => {
                if (e.pointerType === 'touch' || !activeRow) return;
                const { px, py } = clampPos(e.clientX, e.clientY);
                targetX = px;
                targetY = py;
            });
            row.addEventListener('pointerleave', () => {
                if (activeRow === row) hidePreview();
            });
        });

        window.addEventListener('scroll', hidePreview, { passive: true });
        window.addEventListener('blur', hidePreview);
    }

    // Init & Real-Time Studio Clock (1s) + Live Countdown refresh (30s)
    updateStudioClock();
    applyFiltersAndLiveState();
    setupScheduleScatter(true);
    initScheduleHoverPreview();

    window.setInterval(() => {
        if (!document.hidden) updateStudioClock();
    }, 1000);

    window.setInterval(() => {
        if (!document.hidden) applyFiltersAndLiveState();
    }, 30000);

    document.addEventListener('visibilitychange', () => {
        if (!document.hidden) {
            updateStudioClock();
            applyFiltersAndLiveState();
        }
    });
})();
