(function() {
    'use strict';

    const DOWNLOAD_ICON_SVG = '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path><polyline points="7 10 12 15 17 10"></polyline><line x1="12" y1="15" x2="12" y2="3"></line></svg>';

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

        // Ongoing tab elements
        const btnTabOngoing = document.getElementById('btnTabOngoingAlerts');
        const btnTabSchedule = document.getElementById('btnTabScheduleAlerts');
        const tabContentOngoing = document.getElementById('tabContentOngoingAlerts');
        const tabContentSchedule = document.getElementById('tabContentScheduleAlerts');
        const epBadge = document.getElementById('epNotifCountBadge');
        const ongoingSummary = document.getElementById('ongoingNotificationSummary');
        const ongoingList = document.getElementById('ongoingNotificationList');
        const btnCheckOngoing = document.getElementById('btnCheckOngoingNow');
        const btnMarkAllRead = document.getElementById('btnMarkAllNotifsRead');

        if (!bell || !panel || !badge || bell.dataset.notifBound === 'true') return;
        bell.dataset.notifBound = 'true';

        let alertsLoaded = false;
        let ongoingLoaded = false;
        let alerts = [];
        let ongoingNotifs = [];
        let unreadOngoingCount = 0;
        let serverNowMs = Date.now();
        let loadedAtMs = Date.now();

        function getActionToken() {
            return window.ANIBASE_ACTION_TOKEN || '';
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

        function syncUnreadState() {
            const unread = Math.max(0, Number(unreadOngoingCount) || 0);
            unreadOngoingCount = unread;

            if (unread <= 0) {
                badge.hidden = true;
                badge.textContent = '';
            } else {
                badge.hidden = false;
                badge.textContent = unread > 9 ? '9+' : String(unread);
            }

            if (epBadge) {
                if (unread > 0) {
                    epBadge.hidden = false;
                    epBadge.textContent = String(unread);
                } else {
                    epBadge.hidden = true;
                }
            }

            if (ongoingSummary && ongoingLoaded) {
                ongoingSummary.textContent = `${unread} unread · ${ongoingNotifs.length} latest`;
            }

            if (btnMarkAllRead) {
                btnMarkAllRead.disabled = unread <= 0;
            }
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

        function renderAlerts() {
            if (!list || !summary) return;
            const nowMs = getAlertsNowMs();
            let airingNow = 0;
            let upcoming = 0;

            list.innerHTML = '';

            if (!alerts.length) {
                summary.textContent = '0 airing · 0 upcoming';
                list.innerHTML = '<div class="notification-empty">No schedule alerts for the rest of today.</div>';
                return;
            }

            alerts.forEach(item => {
                const state = getAlertState(item, nowMs);
                if (state.mode === 'live') airingNow++;
                if (state.mode === 'upcoming') upcoming++;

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

        function createNotifSep() {
            const sep = document.createElement('span');
            sep.className = 'ongoing-notif-sep';
            sep.setAttribute('aria-hidden', 'true');
            sep.textContent = '·';
            return sep;
        }

        function renderOngoingNotifications() {
            if (!ongoingList || !ongoingSummary) return;
            ongoingList.innerHTML = '';

            if (!ongoingNotifs.length) {
                syncUnreadState();
                ongoingList.innerHTML = '<div class="notification-empty">No new undownloaded episodes.</div>';
                return;
            }

            syncUnreadState();

            ongoingNotifs.forEach(notif => {
                const item = document.createElement('div');
                item.className = `ongoing-notif-item ${notif.is_read ? 'read' : 'unread'}`;

                const img = document.createElement('img');
                img.className = 'ongoing-notif-thumb';
                img.src = notif.thumbnail || '/static/img/arcana.jpg';
                img.alt = '';
                img.loading = 'lazy';
                img.onerror = () => {
                    img.onerror = null;
                    img.src = '/static/img/arcana.jpg';
                };

                const body = document.createElement('div');
                body.className = 'ongoing-notif-body';

                const title = document.createElement('div');
                title.className = 'ongoing-notif-title';
                title.textContent = notif.anime_name;
                title.title = notif.anime_name;

                const metaLine = document.createElement('div');
                metaLine.className = 'ongoing-notif-meta';

                const epSpan = document.createElement('span');
                epSpan.className = 'ongoing-notif-ep-tag';
                epSpan.textContent = `Ep ${notif.episode_number}`;

                const sourceSpan = document.createElement('span');
                sourceSpan.className = 'ongoing-notif-source';
                sourceSpan.textContent = 'Samehadaku';

                metaLine.append(epSpan, createNotifSep(), sourceSpan);
                const relTime = formatRelativeTimeEn(notif.released_on);
                if (relTime) {
                    const timeSpan = document.createElement('span');
                    timeSpan.className = 'ongoing-notif-time';
                    timeSpan.textContent = relTime;
                    metaLine.append(createNotifSep(), timeSpan);
                }
                body.append(title, metaLine);

                const actions = document.createElement('div');
                actions.className = 'ongoing-notif-actions';

                if (!notif.is_downloaded) {
                    const dlBtn = document.createElement('button');
                    dlBtn.type = 'button';
                    dlBtn.className = 'ongoing-notif-btn-dl';
                    dlBtn.innerHTML = `${DOWNLOAD_ICON_SVG}<span>Download</span>`;
                    dlBtn.title = `Download ${notif.anime_name} Ep ${notif.episode_number}`;
                    dlBtn.onclick = (e) => {
                        e.stopPropagation();
                        if (window.__startOngoingQuickDownload) {
                            window.__startOngoingQuickDownload(notif.anime_name, notif.episode_url, notif.episode_number);
                        } else if (window.openSamehadakuModal) {
                            window.openSamehadakuModal(notif.anime_name);
                        }
                    };
                    actions.appendChild(dlBtn);
                } else {
                    const dlTag = document.createElement('span');
                    dlTag.className = 'ongoing-notif-saved';
                    dlTag.textContent = 'Saved';
                    actions.appendChild(dlTag);
                }

                if (!notif.is_read) {
                    const dismissBtn = document.createElement('button');
                    dismissBtn.type = 'button';
                    dismissBtn.className = 'ongoing-notif-btn-dismiss';
                    dismissBtn.innerHTML = '&times;';
                    dismissBtn.title = 'Mark as read';
                    dismissBtn.setAttribute('aria-label', 'Mark as read');
                    dismissBtn.onclick = async (e) => {
                        e.stopPropagation();
                        await markNotifRead(notif.id);
                        notif.is_read = true;
                        item.classList.remove('unread');
                        item.classList.add('read');
                        dismissBtn.remove();
                        syncUnreadState();
                    };
                    actions.appendChild(dismissBtn);
                }

                item.append(img, body, actions);
                ongoingList.appendChild(item);
            });
        }

        async function loadOngoingNotifications() {
            try {
                const res = await fetch('/api/ongoing-tracker/notifications?limit=25');
                const data = await res.json();
                if (data && data.ok) {
                    ongoingNotifs = data.notifications || [];
                    unreadOngoingCount = typeof data.unread_count === 'number'
                        ? data.unread_count
                        : ongoingNotifs.filter(n => !n.is_read).length;
                    ongoingLoaded = true;
                    renderOngoingNotifications();
                    syncUnreadState();
                }
            } catch (e) {
                console.debug('Failed to load ongoing notifications:', e);
            }
        }

        async function markNotifRead(id) {
            try {
                const token = getActionToken();
                const res = await fetch('/api/ongoing-tracker/notifications/read', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-AniBase-Action-Token': token
                    },
                    body: JSON.stringify({ id: id, action_token: token })
                });
                const data = await res.json();
                if (data && data.ok) {
                    unreadOngoingCount = typeof data.unread_count === 'number'
                        ? data.unread_count
                        : Math.max(0, unreadOngoingCount - 1);
                    syncUnreadState();
                }
            } catch (e) {
                console.debug('Failed to mark notification read:', e);
            }
        }

        async function markAllNotifsRead() {
            try {
                const token = getActionToken();
                const res = await fetch('/api/ongoing-tracker/notifications/read', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-AniBase-Action-Token': token
                    },
                    body: JSON.stringify({ all: true, action_token: token })
                });
                const data = await res.json();
                if (data && data.ok) {
                    unreadOngoingCount = 0;
                    ongoingNotifs.forEach(n => { n.is_read = true; });
                    renderOngoingNotifications();
                    syncUnreadState();
                }
            } catch (e) {
                console.debug('Failed to mark all notifications read:', e);
            }
        }

        async function checkOngoingNow() {
            if (!btnCheckOngoing) return;
            btnCheckOngoing.disabled = true;
            btnCheckOngoing.classList.add('is-spinning');
            try {
                const token = getActionToken();
                const res = await fetch('/api/ongoing-tracker/check', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-AniBase-Action-Token': token
                    },
                    body: JSON.stringify({ deep: false, action_token: token })
                });
                const data = await res.json();
                if (data && data.ok) {
                    await loadOngoingNotifications();
                }
            } catch (e) {
                console.debug('Failed check ongoing releases:', e);
            } finally {
                btnCheckOngoing.disabled = false;
                btnCheckOngoing.classList.remove('is-spinning');
            }
        }

        // Tab Switching inside Notification Panel
        if (btnTabOngoing && btnTabSchedule) {
            btnTabOngoing.addEventListener('click', () => {
                btnTabOngoing.classList.add('active');
                btnTabOngoing.setAttribute('aria-selected', 'true');
                btnTabSchedule.classList.remove('active');
                btnTabSchedule.setAttribute('aria-selected', 'false');
                if (tabContentOngoing) tabContentOngoing.hidden = false;
                if (tabContentSchedule) tabContentSchedule.hidden = true;
                if (!ongoingLoaded) loadOngoingNotifications();
            });

            btnTabSchedule.addEventListener('click', () => {
                btnTabSchedule.classList.add('active');
                btnTabSchedule.setAttribute('aria-selected', 'true');
                btnTabOngoing.classList.remove('active');
                btnTabOngoing.setAttribute('aria-selected', 'false');
                if (tabContentSchedule) tabContentSchedule.hidden = false;
                if (tabContentOngoing) tabContentOngoing.hidden = true;
                if (!alertsLoaded) loadAlerts();
            });
        }

        if (btnCheckOngoing) {
            btnCheckOngoing.addEventListener('click', (e) => {
                e.stopPropagation();
                checkOngoingNow();
            });
        }

        if (btnMarkAllRead) {
            btnMarkAllRead.addEventListener('click', (e) => {
                e.stopPropagation();
                markAllNotifsRead();
            });
        }

        function openPanel() {
            panel.hidden = false;
            bell.setAttribute('aria-expanded', 'true');
            loadOngoingNotifications();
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

        // Initial unread badge check on startup
        fetch('/api/ongoing-tracker/notifications?unread_only=true&limit=1')
            .then(r => r.json())
            .then(d => {
                if (d && d.ok) {
                    unreadOngoingCount = d.unread_count || 0;
                    syncUnreadState();
                }
            })
            .catch(() => {});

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
