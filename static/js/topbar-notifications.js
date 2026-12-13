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
        let alerts = [];
        let serverNowMs = Date.now();
        let loadedAtMs = Date.now();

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
            if (count <= 0) {
                badge.hidden = true;
                badge.textContent = '';
            } else {
                badge.hidden = false;
                badge.textContent = count > 9 ? '9+' : String(count);
            }
        }

        function renderAlerts() {
            if (!list || !summary) return;
            const nowMs = getAlertsNowMs();
            let airingNow = 0;
            let upcoming = 0;
            let badgeRelevant = 0;

            list.innerHTML = '';

            if (!alerts.length) {
                syncScheduleBadge(0);
                summary.textContent = '0 airing · 0 upcoming';
                list.innerHTML = '<div class="notification-empty">No schedule alerts for the rest of today.</div>';
                return;
            }

            alerts.forEach(item => {
                const state = getAlertState(item, nowMs);
                if (state.mode === 'live') airingNow++;
                if (state.mode === 'upcoming') upcoming++;
                if (state.badgeRelevant) badgeRelevant++;

                const node = document.createElement(item.detail_url ? 'a' : 'div');
                node.className = `notification-item is-${state.mode}`;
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
                if (item.in_library || item.detail_url) {
                    if (metaParts.length > 0) metaLine.appendChild(createNotifSep());
                    const libSpan = document.createElement('span');
                    libSpan.className = 'notification-item-in-library';
                    libSpan.textContent = 'In Library';
                    metaLine.appendChild(libSpan);
                }

                body.append(title, metaLine);

                const countdown = document.createElement('span');
                countdown.className = `notification-item-countdown is-${state.mode}`;
                countdown.textContent = state.label;

                node.append(image, body, countdown);
                list.appendChild(node);
            });

            syncScheduleBadge(badgeRelevant);
            summary.textContent = `${airingNow} airing · ${upcoming} upcoming`;
        }

        async function loadAlerts() {
            if (alertsLoaded || !bell.dataset.alertsUrl) return;

            try {
                const response = await fetch(bell.dataset.alertsUrl, { headers: { 'Accept': 'application/json' } });
                const data = await response.json();

                alertsLoaded = true;
                alerts = Array.isArray(data.items) ? data.items : [];
                serverNowMs = data.now_iso ? Date.parse(data.now_iso) : Date.now();
                loadedAtMs = Date.now();

                if (!response.ok || data.ok === false) {
                    if (summary) summary.textContent = 'Schedule unavailable';
                    if (list) list.innerHTML = '<div class="notification-empty">Schedule alerts are unavailable right now.</div>';
                    return;
                }

                renderAlerts();
            } catch (error) {
                alertsLoaded = true;
                if (summary) summary.textContent = 'Schedule unavailable';
                if (list) list.innerHTML = '<div class="notification-empty">Schedule alerts are unavailable right now.</div>';
            }
        }

        function openPanel() {
            panel.hidden = false;
            bell.setAttribute('aria-expanded', 'true');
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
            if (event.key === 'Escape') closePanel();
        });

        loadAlerts();

        window.setInterval(function() {
            if (alertsLoaded) renderAlerts();
        }, 60000);
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initTopbarNotifications);
    } else {
        initTopbarNotifications();
    }
})();
