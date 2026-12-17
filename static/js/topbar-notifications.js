(function() {
    'use strict';

    const REL_TIME_UNITS = {
        detik: ['sec', 'sec'],
        menit: ['min', 'mins'],
        jam: ['hour', 'hours'],
        hari: ['day', 'days'],
        minggu: ['week', 'weeks'],
        bulan: ['month', 'months'],
        tahun: ['year', 'years'],
    };

    function formatRelativeTimeEn(raw) {
        const s = String(raw || '').trim();
        if (!s) return '';
        const low = s.toLowerCase();
        if (low === 'baru saja' || low === 'just now' || low === 'sekarang' || low === 'barusan') {
            return 'Just now';
        }
        if (low === 'kemarin') return '1 day ago';
        const exact = s.match(/^(\d+)\s+(detik|menit|jam|hari|minggu|bulan|tahun)(?:\s+yang\s+lalu)?$/i);
        if (exact) {
            const n = parseInt(exact[1], 10);
            const pair = REL_TIME_UNITS[exact[2].toLowerCase()];
            return `${n} ${n === 1 ? pair[0] : pair[1]} ago`;
        }
        return s.replace(/\b(\d+)\s+(detik|menit|jam|hari|minggu|bulan|tahun)\s+yang\s+lalu\b/gi, (_, num, unit) => {
            const n = parseInt(num, 10);
            const pair = REL_TIME_UNITS[unit.toLowerCase()];
            return `${n} ${n === 1 ? pair[0] : pair[1]} ago`;
        });
    }
    window.AniBaseFormatRelativeTime = formatRelativeTimeEn;

    function initTopbarNotifications() {
        const bell = document.getElementById('notificationBell');
        const panel = document.getElementById('scheduleNotificationPanel');
        const badge = document.getElementById('notificationBadge');
        const summary = document.getElementById('notificationSummary');
        const list = document.getElementById('notificationList');

        if (!bell || !panel || !badge || bell.dataset.notifBound === 'true') return;
        bell.dataset.notifBound = 'true';

        let alertsLoaded = false;
        let loadingAlerts = false;
        let stale = false;
        let badgeLabel = '';
        let badgeAnimation = null;
        let alertRows = [];
        const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
        let alerts = [];
        let serverNowMs = Date.now();
        let loadedAtMs = Date.now();
        const SEEN_STORAGE_KEY = 'anibase_schedule_alerts_seen';
        let seenKeys = readSeenKeys();

        function readSeenKeys() {
            try {
                const parsed = JSON.parse(localStorage.getItem(SEEN_STORAGE_KEY) || '[]');
                return new Set(Array.isArray(parsed) ? parsed.map(String) : []);
            } catch (_) {
                return new Set();
            }
        }

        function saveSeenKeys() {
            try {
                localStorage.setItem(SEEN_STORAGE_KEY, JSON.stringify([...seenKeys].slice(-200)));
            } catch (_) {
                // Ignore restricted storage errors
            }
        }

        function alertKey(item) {
            return [item.title || '', item.episode || '', item.airing_iso || item.airing_at || ''].join('|');
        }

        function markVisibleAlertsSeen() {
            if (!alertRows.length) return;
            let changed = false;
            alertRows.forEach(({ item }) => {
                const key = alertKey(item);
                if (!seenKeys.has(key)) {
                    seenKeys.add(key);
                    changed = true;
                }
            });
            if (changed) saveSeenKeys();
            updateCountdowns();
        }

        function getAlertsNowMs() {
            return serverNowMs + (Date.now() - loadedAtMs);
        }

        function formatAlertCountdown(seconds) {
            const totalMinutes = Math.max(0, Math.ceil(seconds / 60));
            const hours = Math.floor(totalMinutes / 60);
            const minutes = totalMinutes % 60;

            if (hours > 0 && minutes > 0) return `in ${hours}h ${minutes}m`;
            if (hours > 0) return `in ${hours}h`;
            return `in ${minutes}m`;
        }

        function getAlertState(item, nowMs) {
            const airingAtMs = item.airing_iso ? Date.parse(item.airing_iso) : item.airing_at * 1000;

            if (!Number.isFinite(airingAtMs)) {
                return { mode: 'upcoming', label: item.status_label || 'Upcoming', badgeRelevant: false };
            }

            if (airingAtMs <= nowMs && nowMs < airingAtMs + 1800000) {
                return { mode: 'live', label: 'Airing', badgeRelevant: true };
            }

            if (airingAtMs > nowMs) {
                return {
                    mode: 'upcoming',
                    label: formatAlertCountdown((airingAtMs - nowMs) / 1000),
                    badgeRelevant: airingAtMs <= nowMs + 7200000
                };
            }

            return { mode: 'aired', label: 'Aired', badgeRelevant: false };
        }

        function createNotifSep() {
            const sep = document.createElement('span');
            sep.className = 'ongoing-notif-sep';
            sep.setAttribute('aria-hidden', 'true');
            sep.textContent = '·';
            return sep;
        }

        function syncScheduleBadge(relevantCount) {
            const count = Math.max(0, Number(relevantCount) || 0);
            const label = count <= 0 ? '' : count > 9 ? '9+' : String(count);
            if (badgeLabel === label) return;
            badgeLabel = label;
            badge.hidden = !label;
            badge.textContent = label;
            badgeAnimation?.cancel();
            if (label && !reducedMotion.matches) {
                badgeAnimation = badge.animate(
                    [{ opacity: .65, transform: 'scale(.9)' }, { opacity: 1, transform: 'none' }],
                    { duration: 120, easing: 'cubic-bezier(.2,0,0,1)' }
                );
            }
        }

        function updateCountdowns() {
            const nowMs = getAlertsNowMs();
            let airing = 0;
            let upcoming = 0;
            let relevant = 0;
            alertRows.forEach(({ item, node, countdown }) => {
                const state = getAlertState(item, nowMs);
                if (state.mode === 'live') airing++;
                if (state.mode === 'upcoming') upcoming++;
                if (state.badgeRelevant && !seenKeys.has(alertKey(item))) relevant++;
                node.className = `notification-item is-${state.mode}`;
                countdown.className = `notification-item-countdown is-${state.mode}`;
                if (countdown.textContent !== state.label) countdown.textContent = state.label;
            });
            syncScheduleBadge(relevant);
            const text = `${airing} airing · ${upcoming} upcoming${stale ? ' · Refresh failed' : ''}`;
            if (summary.textContent !== text) summary.textContent = text;
        }

        function renderAlerts() {
            if (!list || !summary) return;
            list.replaceChildren();
            alertRows = [];
            if (!alerts.length) {
                list.innerHTML = '<div class="notification-empty">No schedule alerts for the rest of today.</div>';
            }

            alerts.forEach(item => {
                const node = document.createElement(item.detail_url ? 'a' : 'div');
                node.className = 'notification-item';
                if (item.detail_url) {
                    node.href = item.detail_url;
                }

                const rawFormat = String(item.format || '').trim();
                const formatMap = {
                    TV: 'TV',
                    TV_SHORT: 'TV Short',
                    MOVIE: 'Movie',
                    SPECIAL: 'Special',
                    OVA: 'OVA',
                    ONA: 'ONA',
                    MUSIC: 'Music',
                };
                const displayFormat = formatMap[rawFormat.toUpperCase()] || rawFormat;
                const metaParts = [
                    item.episode ? `Ep ${item.episode}` : 'Ep TBA',
                    displayFormat,
                    item.time
                ].filter(Boolean);

                const image = document.createElement('img');
                image.src = item.poster;
                image.alt = '';
                image.loading = 'lazy';
                image.onerror = () => {
                    image.onerror = null;
                    image.src = '/static/img/arcana.jpg';
                };

                const body = document.createElement('span');
                body.className = 'notification-item-body';

                const title = document.createElement('strong');
                title.textContent = item.title;
                title.title = item.title;

                const metaLine = document.createElement('small');
                metaParts.forEach((part, idx) => {
                    if (idx > 0) metaLine.appendChild(createNotifSep());
                    const seg = document.createElement('span');
                    seg.textContent = part;
                    metaLine.appendChild(seg);
                });
                if (item.in_library) {
                    if (metaParts.length > 0) metaLine.appendChild(createNotifSep());
                    const libSpan = document.createElement('span');
                    libSpan.className = 'notification-item-in-library';
                    libSpan.textContent = 'In Library';
                    metaLine.appendChild(libSpan);
                }

                body.append(title, metaLine);

                const countdown = document.createElement('span');
                node.append(image, body, countdown);
                list.appendChild(node);
                alertRows.push({ item, node, countdown });
            });
            updateCountdowns();
        }

        async function loadAlerts() {
            if (loadingAlerts || (alertsLoaded && !stale && Date.now() - loadedAtMs < 60000) ||
                !bell.dataset.alertsUrl) return;
            loadingAlerts = true;

            try {
                const response = await fetch(bell.dataset.alertsUrl, { headers: { 'Accept': 'application/json' } });
                const data = await response.json();
                if (!response.ok || data.ok === false || !Array.isArray(data.items)) {
                    throw new Error('Schedule unavailable');
                }
                const parsedNow = Date.parse(data.now_iso);
                const now = Date.now();
                const previousLink = list.contains(document.activeElement) ? document.activeElement.href : null;
                const sameItems = alertsLoaded && JSON.stringify(alerts) === JSON.stringify(data.items);
                alertsLoaded = true;
                stale = false;
                alerts = data.items;
                serverNowMs = Number.isFinite(parsedNow) ? parsedNow : now;
                loadedAtMs = now;
                if (sameItems) updateCountdowns();
                else renderAlerts();
                if (previousLink && !sameItems) {
                    const nextLink = alertRows.find(({ node }) => node.href === previousLink)?.node;
                    (nextLink || bell).focus({ preventScroll: true });
                }
                if (!panel.hidden) markVisibleAlertsSeen();
            } catch (_) {
                stale = true;
                if (alertsLoaded) updateCountdowns();
                else {
                    summary.textContent = 'Schedule unavailable';
                    list.innerHTML = '<div class="notification-empty">Schedule alerts are unavailable right now.</div>';
                }
            } finally {
                loadingAlerts = false;
            }
        }

        function openPanel() {
            panel.hidden = false;
            bell.setAttribute('aria-expanded', 'true');
            markVisibleAlertsSeen();
            loadAlerts();
        }

        function closePanel() {
            panel.hidden = true;
            bell.setAttribute('aria-expanded', 'false');
        }

        bell.addEventListener('click', function(event) {
            event.stopPropagation();
            if (panel.hidden) {
                openPanel();
            } else {
                closePanel();
            }
        });

        panel.addEventListener('click', function(event) {
            event.stopPropagation();
        });

        document.addEventListener('click', closePanel);
        document.addEventListener('keydown', function(event) {
            if (event.key !== 'Escape' || panel.hidden) return;
            if (panel.contains(document.activeElement)) bell.focus({ preventScroll: true });
            closePanel();
        });

        loadAlerts();

        window.setInterval(function() {
            if (alertsLoaded) updateCountdowns();
        }, 60000);
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initTopbarNotifications);
    } else {
        initTopbarNotifications();
    }
})();
