/**
 * static/samehadaku-downloader.js
 * Frontend logic for Samehadaku episode downloader in AniBase.
 * Mendukung Rilisan Episode Terbaru secara instan saat modal dibuka,
 * pencarian global anime, dan pemilihan resolusi unduhan langsung.
 */

(function () {
    'use strict';

    let currentAnimeName = '';
    let currentAnimeHubUrl = '';
    let currentSeriesResults = [];
    let latestEpisodesList = [];
    let lastActiveView = 'latest'; // 'latest' | 'search' | 'details' | 'quick_ep'
    let currentProvider = 'samehadaku'; // 'samehadaku' | 'lendrive'
    let currentAnimeDetailsData = null;
    let pollTimer = null;
    let localEpisodeNumbers = new Set();
    const downloadTiersRegistry = {};

    function getLendriveBaseUrl() {
        const raw = typeof window.ANIBASE_LENDRIVE_BASE_URL === 'string'
            ? window.ANIBASE_LENDRIVE_BASE_URL.trim()
            : '';
        if (/^https?:\/\//i.test(raw)) {
            return raw.replace(/\/+$/, '');
        }
        return 'https://lendrive.web.id';
    }

    function escapeHtml(value) {
        if (value === null || value === undefined) return '';
        return String(value).replace(/[&<>"']/g, c => ({
            '&': '&amp;',
            '<': '&lt;',
            '>': '&gt;',
            '"': '&quot;',
            "'": '&#39;',
        })[c]);
    }

    function encodeJsUri(value) {
        return encodeURIComponent(String(value ?? ''))
            .replace(/'/g, '%27')
            .replace(/\(/g, '%28')
            .replace(/\)/g, '%29');
    }

    function sanitizeHttpUrl(url, fallback = '') {
        const clean = String(url || '').trim();
        if (!clean) return fallback;
        if (clean.startsWith('/static/')) return clean;
        try {
            const parsed = new URL(clean, window.location.origin);
            if (parsed.protocol === 'http:' || parsed.protocol === 'https:') {
                return clean;
            }
        } catch (_) {}
        return fallback;
    }

    // Helper pendeteksi provider berdasarkan URL
    function getProviderForUrl(url) {
        if (!url) return currentProvider;
        if (typeof url === 'string') {
            try {
                const host = new URL(url, window.location.origin).hostname.toLowerCase();
                const configuredHost = new URL(getLendriveBaseUrl()).hostname.toLowerCase();
                if (host === 'lendrive.web.id' || host.endsWith('.lendrive.web.id') || (configuredHost && host === configuredHost)) {
                    return 'lendrive';
                }
                if (host === 'samehadaku.how' || host.endsWith('.samehadaku.how') || host === 'samehadaku.email') {
                    return 'samehadaku';
                }
            } catch (_) {
                if (url.includes('lendrive.web.id')) return 'lendrive';
                if (url.includes('samehadaku')) return 'samehadaku';
            }
        }
        return currentProvider;
    }

    // Dapatkan action token untuk otorisasi POST request
    function getActionToken() {
        if (window.ANIBASE_ACTION_TOKEN) return window.ANIBASE_ACTION_TOKEN;
        const meta = document.querySelector('meta[name="action-token"]');
        if (meta && meta.content) return meta.content;
        const input = document.querySelector('input[name="action_token"]');
        if (input && input.value) return input.value;
        return window.__ACTION_TOKEN__ || '';
    }

    // Helper format ukuran byte ke KB/MB/GB
    function formatBytes(bytes) {
        if (!bytes || bytes <= 0) return '0 B';
        const sizes = ['B', 'KB', 'MB', 'GB', 'TB'];
        const i = Math.floor(Math.log(bytes) / Math.log(1024));
        return (bytes / Math.pow(1024, i)).toFixed(1) + ' ' + sizes[i];
    }

    // Helper format kecepatan unduh
    function formatSpeed(bps) {
        if (!bps || bps <= 0) return '0 KB/s';
        return formatBytes(bps) + '/s';
    }

    // Buat elemen modal jika belum ada
    function ensureModalDOM() {
        let modal = document.getElementById('samehadakuModal');
        if (modal) return modal;

        modal = document.createElement('div');
        modal.id = 'samehadakuModal';
        modal.className = 'samehadaku-modal';
        modal.hidden = true;

        modal.innerHTML = `
            <div class="samehadaku-backdrop" data-samehadaku-close></div>
            <div class="samehadaku-dialog" role="dialog" aria-modal="true" aria-labelledby="samehadakuModalTitle">
                <header class="samehadaku-header">
                    <div class="samehadaku-header-left">
                        <h2 class="samehadaku-eyebrow-title" id="samehadakuModalTitle">Download Hub</h2>
                        <div class="samehadaku-provider-tabs" id="samehadakuProviderTabs" role="tablist" aria-label="Download source">
                            <button type="button" class="samehadaku-provider-btn active" data-provider-val="samehadaku" title="Samehadaku (Sub Indo)">
                                <span class="provider-pill-label">Samehadaku</span>
                            </button>
                            <button type="button" class="samehadaku-provider-btn" data-provider-val="lendrive" title="Lendrive (x265 HEVC DualSubs)">
                                <span class="provider-pill-label">Lendrive</span>
                                <span class="provider-pill-meta">HEVC</span>
                            </button>
                        </div>
                    </div>

                    <div class="samehadaku-header-right">
                        <div class="samehadaku-modal-tabs" role="tablist" aria-label="Download Hub navigation">
                            <button type="button" class="samehadaku-modal-tab-btn active" id="modalTabLatest" role="tab">
                                <span>Latest</span>
                            </button>
                            <button type="button" class="samehadaku-modal-tab-btn" id="modalTabTracker" role="tab">
                                <span>Ongoing</span>
                                <span class="samehadaku-modal-tab-badge" id="modalTrackerBadge" hidden>0</span>
                            </button>
                        </div>
                        <span class="samehadaku-header-sep" aria-hidden="true"></span>
                        <div class="samehadaku-toolbar-utils">
                            <button type="button" class="samehadaku-icon-btn samehadaku-refresh-tab-btn" id="modalTabRefreshBtn" onclick="window.__refreshCurrentView()" title="Refresh latest releases" aria-label="Refresh">
                                <svg class="samehadaku-refresh-icon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="23 4 23 10 17 10"></polyline><polyline points="1 20 1 14 7 14"></polyline><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"></path></svg>
                            </button>
                            <button type="button" class="samehadaku-icon-btn samehadaku-cookie-tab-btn" id="modalTabCookieBtn" onclick="window.__setLendriveCookiePrompt()" title="Lendrive session cookie" aria-label="Lendrive cookie" style="display: none;">
                                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="3"></circle><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"></path></svg>
                            </button>
                            <button type="button" class="samehadaku-close-btn" data-samehadaku-close aria-label="Close">
                                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="18" y1="6" x2="6" y2="18"></line><line x1="6" y1="6" x2="18" y2="18"></line></svg>
                            </button>
                        </div>
                    </div>
                </header>

                <div class="samehadaku-search-row">
                    <svg class="samehadaku-search-icon" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="8"></circle><line x1="21" y1="21" x2="16.65" y2="16.65"></line></svg>
                    <input type="search" id="samehadakuSearchInput" placeholder="Search anime on Samehadaku..." autocomplete="off">
                    <button type="button" id="samehadakuSearchBtn" aria-label="Search">Search</button>
                </div>

                <div class="samehadaku-body" id="samehadakuModalBody">
                    <div class="samehadaku-status-box" id="samehadakuStatusBox">
                        <div class="samehadaku-spinner"></div>
                        <div>Loading latest releases...</div>
                    </div>
                </div>

                <div class="samehadaku-downloads-tray" id="samehadakuTray" hidden>
                    <div class="samehadaku-downloads-tray-header">
                        <div class="samehadaku-tray-header-left">
                            <h4>Download Queue</h4>
                            <span class="samehadaku-tray-queue-indicator" id="samehadakuQueueIndicator"></span>
                        </div>
                        <div class="samehadaku-tray-header-actions">
                            <span class="samehadaku-tray-limit-label">Parallel</span>
                            <div class="samehadaku-dd is-up" id="samehadakuQueueLimitDd">
                                <input type="hidden" id="samehadakuQueueLimitSelect" value="2">
                                <button type="button" class="samehadaku-dd-trigger" aria-haspopup="listbox" aria-expanded="false" title="Max concurrent downloads">
                                    <span class="samehadaku-dd-label">2</span>
                                    <svg class="samehadaku-dd-chevron" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="6 9 12 15 18 9"></polyline></svg>
                                </button>
                                <div class="samehadaku-dd-menu" role="listbox" hidden>
                                    <button type="button" class="samehadaku-dd-option" data-value="1" role="option"><span>1</span><svg class="samehadaku-dd-check" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"></polyline></svg></button>
                                    <button type="button" class="samehadaku-dd-option is-selected" data-value="2" role="option" aria-selected="true"><span>2</span><svg class="samehadaku-dd-check" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"></polyline></svg></button>
                                    <button type="button" class="samehadaku-dd-option" data-value="3" role="option"><span>3</span><svg class="samehadaku-dd-check" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"></polyline></svg></button>
                                    <button type="button" class="samehadaku-dd-option" data-value="5" role="option"><span>5</span><svg class="samehadaku-dd-check" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"></polyline></svg></button>
                                </div>
                            </div>
                            <button type="button" class="samehadaku-tray-clear-btn" id="samehadakuClearTrayBtn">Clear completed</button>
                        </div>
                    </div>
                    <div id="samehadakuTasksList"></div>
                </div>
            </div>
        `;

        document.body.appendChild(modal);

        // Pasang event listener modal
        modal.querySelectorAll('[data-samehadaku-close]').forEach(el => {
            el.addEventListener('click', closeSamehadakuModal);
        });

        // Event listener pemilihan sumber (Samehadaku vs Lendrive)
        modal.querySelectorAll('[data-provider-val]').forEach(btn => {
            btn.addEventListener('click', () => {
                const targetProvider = btn.getAttribute('data-provider-val');
                if (targetProvider && targetProvider !== currentProvider) {
                    switchProvider(targetProvider, true);
                }
            });
        });

        const searchBtn = modal.querySelector('#samehadakuSearchBtn');
        const searchInput = modal.querySelector('#samehadakuSearchInput');
        if (searchBtn && searchInput) {
            searchBtn.addEventListener('click', () => {
                triggerSearch(searchInput.value.trim());
            });
            searchInput.addEventListener('keydown', (e) => {
                if (e.key === 'Enter') {
                    e.preventDefault();
                    triggerSearch(searchInput.value.trim());
                }
            });
            searchInput.addEventListener('input', () => {
                // Jika input dikosongkan dan kita tidak di view latest, kembalikan ke latest
                if (!searchInput.value.trim() && lastActiveView !== 'latest') {
                    loadLatestReleases();
                }
            });
        }

        const clearBtn = modal.querySelector('#samehadakuClearTrayBtn');
        if (clearBtn) {
            clearBtn.addEventListener('click', clearCompletedTasks);
        }

        const queueDd = modal.querySelector('#samehadakuQueueLimitDd');
        if (queueDd) {
            bindCustomDropdown(queueDd, (val) => {
                window.__setDownloadQueueLimit(val);
            });
        }

        // Tutup semua custom dropdown jika klik di luar
        document.addEventListener('click', (e) => {
            if (!e.target.closest('.samehadaku-dd')) {
                document.querySelectorAll('.samehadaku-dd.is-open').forEach(dd => closeCustomDropdown(dd));
            }
        });

        const tabLatest = modal.querySelector('#modalTabLatest');
        const tabTracker = modal.querySelector('#modalTabTracker');
        if (tabLatest && tabTracker) {
            tabLatest.addEventListener('click', () => {
                tabLatest.classList.add('active');
                tabTracker.classList.remove('active');
                loadLatestReleases();
            });
            tabTracker.addEventListener('click', () => {
                tabTracker.classList.add('active');
                tabLatest.classList.remove('active');
                loadOngoingTrackerView();
            });
        }

        return modal;
    }

    // Deteksi nomor episode lokal yang sudah ada di halaman anime.html
    function detectLocalEpisodes() {
        localEpisodeNumbers.clear();
        const epCards = document.querySelectorAll('[data-episode-number]');
        epCards.forEach(card => {
            const num = card.getAttribute('data-episode-number');
            if (num) localEpisodeNumbers.add(String(num).trim());
        });
    }

    // Ganti provider sumber unduhan (Samehadaku vs Lendrive)
    function switchProvider(newProvider, preserveQuery = true) {
        if (newProvider !== 'samehadaku' && newProvider !== 'lendrive') newProvider = 'samehadaku';
        currentProvider = newProvider;

        const modal = document.getElementById('samehadakuModal');
        if (!modal) return;

        // Perbarui highlight tombol tab provider
        modal.querySelectorAll('[data-provider-val]').forEach(btn => {
            if (btn.getAttribute('data-provider-val') === currentProvider) {
                btn.classList.add('active');
            } else {
                btn.classList.remove('active');
            }
        });

        const isLendrive = currentProvider === 'lendrive';
        const eyebrow = modal.querySelector('#samehadakuEyebrow');
        const subtitle = modal.querySelector('#samehadakuModalSubtitle');
        const searchInput = modal.querySelector('#samehadakuSearchInput');
        const cookieBtnTab = modal.querySelector('#modalTabCookieBtn');

        if (cookieBtnTab) cookieBtnTab.style.display = isLendrive ? 'inline-flex' : 'none';

        if (eyebrow) {
            eyebrow.textContent = isLendrive ? 'Lendrive · HEVC' : 'Samehadaku';
            eyebrow.classList.toggle('is-lendrive', isLendrive);
        }

        if (subtitle) {
            subtitle.textContent = isLendrive
                ? 'x265 / HEVC anime releases with DualSubs straight to your library'
                : 'Download episodes straight to your local AniBase library';
        }

        if (searchInput) {
            searchInput.placeholder = isLendrive
                ? 'Search anime on Lendrive (HEVC)...'
                : 'Search anime on Samehadaku...';
        }

        // Cek query pencarian atau reload view
        const q = searchInput ? searchInput.value.trim() : '';
        if (q && preserveQuery) {
            triggerSearch(q);
        } else {
            const tabLatest = modal.querySelector('#modalTabLatest');
            const tabTracker = modal.querySelector('#modalTabTracker');
            if (tabLatest) tabLatest.classList.add('active');
            if (tabTracker) tabTracker.classList.remove('active');
            loadLatestReleases();
        }
    }

    // Buka modal
    function openSamehadakuModal(animeTitle, initialQuery, preferredProvider = 'samehadaku') {
        const modal = ensureModalDOM();
        modal.hidden = false;
        document.body.classList.add('samehadaku-modal-open');

        detectLocalEpisodes();

        currentAnimeName = animeTitle || '';
        const searchInput = modal.querySelector('#samehadakuSearchInput');
        const query = initialQuery || animeTitle || '';

        // Terapkan provider yang diminta tombol
        if (preferredProvider && (preferredProvider === 'samehadaku' || preferredProvider === 'lendrive')) {
            currentProvider = preferredProvider;
            modal.querySelectorAll('[data-provider-val]').forEach(btn => {
                if (btn.getAttribute('data-provider-val') === currentProvider) {
                    btn.classList.add('active');
                } else {
                    btn.classList.remove('active');
                }
            });
            const isLendrive = currentProvider === 'lendrive';
            const eyebrow = modal.querySelector('#samehadakuEyebrow');
            const subtitle = modal.querySelector('#samehadakuModalSubtitle');
            if (eyebrow) {
                eyebrow.textContent = isLendrive ? 'Lendrive · HEVC' : 'Samehadaku';
                eyebrow.classList.toggle('is-lendrive', isLendrive);
            }
            if (subtitle) {
                subtitle.textContent = isLendrive
                    ? 'x265 / HEVC anime releases with DualSubs straight to your library'
                    : 'Download episodes straight to your local AniBase library';
            }
            if (searchInput) {
                searchInput.placeholder = isLendrive
                    ? 'Search anime on Lendrive (HEVC)...'
                    : 'Search anime on Samehadaku...';
            }
        }

        const isLendriveNow = currentProvider === 'lendrive';
        const cookieBtnTab = modal.querySelector('#modalTabCookieBtn');
        if (cookieBtnTab) cookieBtnTab.style.display = isLendriveNow ? 'inline-flex' : 'none';

        if (searchInput) {
            searchInput.value = query;
            if (query) {
                triggerSearch(query);
            } else {
                loadLatestReleases();
            }
        } else {
            loadLatestReleases();
        }

        // Mulai polling status unduhan jika ada
        startStatusPolling();
    }

    // Tutup modal (tetap lanjutkan polling latar belakang jika masih ada unduhan aktif agar ikon topbar tetap update)
    function closeSamehadakuModal() {
        const modal = document.getElementById('samehadakuModal');
        if (modal) {
            modal.hidden = true;
            document.body.classList.remove('samehadaku-modal-open');
        }
        if (!hasActiveBackgroundDownloads) {
            stopStatusPolling();
        }
    }

    // Render loading spinner
    function showLoading(msg) {
        const body = document.getElementById('samehadakuModalBody');
        if (!body) return;
        body.innerHTML = `
            <div class="samehadaku-status-box">
                <div class="samehadaku-spinner"></div>
                <div>${escapeHtml(msg || 'Loading from Samehadaku...')}</div>
            </div>
        `;
    }

    // Render status box
    function showMessage(msg, isError, isTrustedHtml = false) {
        const body = document.getElementById('samehadakuModalBody');
        if (!body) return;
        const rendered = isTrustedHtml ? String(msg || '') : escapeHtml(msg || '');
        body.innerHTML = `
            <div class="samehadaku-status-box" style="${isError ? 'color: #ef4444;' : ''}">
                ${rendered}
            </div>
        `;
    }

    // Render pesan khusus proteksi Anti-Bot WAF Lendrive
    function renderLendriveProtectedMessage(cookieConfigured) {
        const body = document.getElementById('samehadakuModalBody');
        if (!body) return;
        const lendriveUrl = sanitizeHttpUrl(getLendriveBaseUrl(), 'https://lendrive.web.id');
        let lendriveHost = 'lendrive.web.id';
        try {
            lendriveHost = new URL(lendriveUrl).host || lendriveHost;
        } catch (_) {}
        body.innerHTML = `
            <div class="samehadaku-status-box samehadaku-waf-box">
                <div class="samehadaku-waf-icon" aria-hidden="true">
                    <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"></path><line x1="12" y1="8" x2="12" y2="12"></line><line x1="12" y1="16" x2="12.01" y2="16"></line></svg>
                </div>
                <h3 class="samehadaku-waf-title">Anti-Bot Verification Active on Lendrive</h3>
                <p class="samehadaku-waf-desc">
                    <strong>${escapeHtml(lendriveHost)}</strong> currently requires browser verification. Open Lendrive in your browser, then paste your session cookie here to access it from AniBase.
                </p>
                <div class="samehadaku-waf-actions">
                    <a href="${escapeHtml(lendriveUrl)}" target="_blank" rel="noopener noreferrer" class="samehadaku-batch-btn-primary" style="text-decoration: none;">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"></circle><line x1="2" y1="12" x2="22" y2="12"></line><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"></path></svg>
                        <span>Open Lendrive</span>
                    </a>
                    <button type="button" class="samehadaku-batch-btn-secondary" onclick="window.__setLendriveCookiePrompt()">
                        <span>${cookieConfigured ? 'Update Cookie' : 'Set Cookie'}</span>
                    </button>
                    <button type="button" class="samehadaku-batch-btn-secondary" onclick="window.__retryLendrive()">
                        <span>Retry</span>
                    </button>
                </div>
            </div>
        `;
    }

    function setRefreshButtonsSpinning(isSpinning) {
        document.querySelectorAll('.samehadaku-refresh-icon').forEach(icon => {
            if (isSpinning) {
                icon.classList.add('is-spinning');
            } else {
                icon.classList.remove('is-spinning');
            }
        });
        document.querySelectorAll('.samehadaku-refresh-tab-btn, .samehadaku-btn-refresh').forEach(btn => {
            btn.disabled = isSpinning;
        });
    }

    window.__refreshCurrentView = function () {
        if (lastActiveView === 'tracker') {
            if (typeof loadOngoingTrackerView === 'function') {
                loadOngoingTrackerView();
                return;
            }
        }
        loadLatestReleases(1, true);
    };

    window.__retryLendrive = function() {
        loadLatestReleases(1, true);
    };

    window.__setLendriveCookiePrompt = async function () {
        const val = prompt(
            'How to get your Lendrive Session Cookie:\n\n' +
            '1. Open https://lendrive.web.id in your browser (complete bot verification if prompted).\n' +
            '2. Press F12 -> Application (or Storage) tab -> Cookies -> https://lendrive.web.id\n' +
            '3. Copy the value of cookie "wssplashchk" (or paste format: wssplashchk=...)\n\n' +
            'Paste your Cookie here (leave empty and click OK to reset):',
            ''
        );
        if (val === null) return;
        const token = getActionToken();
        try {
            const res = await fetch('/api/lendrive/cookie', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-AniBase-Action-Token': token,
                    'X-Action-Token': token,
                },
                body: JSON.stringify({ cookie: val.trim(), action_token: token })
            });
            const data = await res.json();
            if (data && data.ok) {
                alert(val.trim() ? 'Lendrive cookie saved. Reloading releases...' : 'Lendrive cookie reset.');
                loadLatestReleases(1, true);
            } else {
                alert(data.error || 'Failed to save cookie');
            }
        } catch (err) {
            alert('Error: ' + err.message);
        }
    };

    // Muat rilisan anime terbaru dari sumber aktif (Samehadaku vs Lendrive)
    async function loadLatestReleases(page = 1, forceRefresh = false) {
        lastActiveView = 'latest';
        const providerName = currentProvider === 'lendrive' ? 'Lendrive (x265 HEVC)' : 'Samehadaku';
        setRefreshButtonsSpinning(true);
        showLoading(`Loading latest releases from ${providerName}${forceRefresh ? ' (refreshing live)...' : ''}...`);

        try {
            const refreshParam = forceRefresh ? '&refresh=1' : '';
            const res = await fetch(`/api/${currentProvider}/latest?page=${page}${refreshParam}`);
            const data = await res.json();

            if (!data.ok || !data.results || data.results.length === 0) {
                if (currentProvider === 'lendrive' && data.is_protected) {
                    renderLendriveProtectedMessage(data.cookie_configured);
                    return;
                }
                showMessage(`No latest episodes available from ${providerName} right now. Try searching the anime title manually.`);
                return;
            }

            latestEpisodesList = data.results;
            renderLatestReleases(data.results, page);
        } catch (err) {
            showMessage(`Failed to load latest episodes: ${err.message}`, true);
        } finally {
            setRefreshButtonsSpinning(false);
        }
    }

    // Render grid rilisan terbaru dengan thumbnail & badge episode
    function closeCustomDropdown(dd) {
        if (!dd) return;
        dd.classList.remove('is-open');
        const trigger = dd.querySelector('.samehadaku-dd-trigger');
        const menu = dd.querySelector('.samehadaku-dd-menu');
        if (trigger) trigger.setAttribute('aria-expanded', 'false');
        if (menu) menu.hidden = true;
    }

    function setCustomDropdownValue(dd, value) {
        if (!dd) return;
        const hiddenInput = dd.querySelector('input[type="hidden"]');
        const labelEl = dd.querySelector('.samehadaku-dd-label');
        const opts = dd.querySelectorAll('.samehadaku-dd-option');
        opts.forEach(opt => {
            const match = opt.getAttribute('data-value') === String(value);
            opt.classList.toggle('is-selected', match);
            opt.setAttribute('aria-selected', match ? 'true' : 'false');
            if (match && labelEl) {
                const txt = opt.querySelector('span');
                labelEl.textContent = txt ? txt.textContent : value;
            }
        });
        if (hiddenInput) hiddenInput.value = String(value);
    }

    function bindCustomDropdown(dd, onChange) {
        if (!dd || dd.dataset.bound === '1') return;
        dd.dataset.bound = '1';
        const trigger = dd.querySelector('.samehadaku-dd-trigger');
        const menu = dd.querySelector('.samehadaku-dd-menu');
        if (!trigger || !menu) return;

        trigger.addEventListener('click', (e) => {
            e.stopPropagation();
            const willOpen = !dd.classList.contains('is-open');
            document.querySelectorAll('.samehadaku-dd.is-open').forEach(other => {
                if (other !== dd) closeCustomDropdown(other);
            });
            dd.classList.toggle('is-open', willOpen);
            trigger.setAttribute('aria-expanded', willOpen ? 'true' : 'false');
            menu.hidden = !willOpen;
        });

        dd.querySelectorAll('.samehadaku-dd-option').forEach(opt => {
            opt.addEventListener('click', (e) => {
                e.stopPropagation();
                const val = opt.getAttribute('data-value');
                setCustomDropdownValue(dd, val);
                closeCustomDropdown(dd);
                if (typeof onChange === 'function') onChange(val);
            });
        });
    }

    // Normalisasi label format/codec panjang dari scraper agar rapi & tidak terpotong kasar
    function normalizeFormatLabel(rawFmt) {
        const s = String(rawFmt || 'MKV').trim();
        const u = s.toUpperCase();
        if (!u) return 'MKV';
        if (u.includes('X265') || u.includes('HEVC')) {
            if (u.includes('MP4')) return 'MP4 · HEVC';
            if (u.includes('MKV')) return 'MKV · HEVC';
            return 'X265 · HEVC';
        }
        if (u.includes('X264')) {
            if (u.includes('MP4')) return 'MP4 · x264';
            return 'MKV · x264';
        }
        if (u.includes('MKV')) return 'MKV';
        if (u.includes('MP4')) return 'MP4';
        // Pangkas bracket/kurung deskriptif panjang dari scraper
        const cleaned = s.replace(/\s*[\[\(].*?[\]\)]\s*/g, ' ').replace(/\s+/g, ' ').trim();
        return (cleaned || s).slice(0, 18).toUpperCase();
    }

    function formatShortCodecBadge(rawBadge, isLendrive) {
        const s = String(rawBadge || '').trim();
        if (!s) return '';
        const u = s.toUpperCase();
        if (u.includes('DUAL')) return isLendrive ? 'DualSub' : 'DualSub';
        if (u.includes('X265') || u.includes('HEVC')) return isLendrive ? '' : 'HEVC';
        if (u.includes('MKV')) return 'MKV';
        if (u.includes('MP4')) return 'MP4';
        const cleaned = s.replace(/\s*[\[\(].*$/, '').trim();
        return cleaned.length > 10 ? cleaned.slice(0, 10) : cleaned;
    }

    function renderLatestReleases(episodes, page = 1) {
        lastActiveView = 'latest';
        const tabLatest = document.getElementById('modalTabLatest');
        const tabTracker = document.getElementById('modalTabTracker');
        if (tabLatest) tabLatest.classList.add('active');
        if (tabTracker) tabTracker.classList.remove('active');

        const body = document.getElementById('samehadakuModalBody');
        if (!body) return;

        const isLendrive = currentProvider === 'lendrive';

        let html = `
            <div class="samehadaku-section-header">
                <div class="samehadaku-section-title-wrap">
                    <span class="samehadaku-section-title">Latest Releases</span>
                    <span class="samehadaku-section-subtitle">${isLendrive ? 'Lendrive HEVC · DualSubs' : 'Samehadaku · Sub Indo'}</span>
                </div>
                <div class="samehadaku-section-badge">${episodes.length}</div>
            </div>
            <div class="samehadaku-latest-grid">
        `;

        episodes.forEach((ep, idx) => {
            const rawThumb = ep.thumbnail ? sanitizeHttpUrl(ep.thumbnail, '') : '';
            const epLabel = escapeHtml(ep.episode || 'New Ep');
            const normTime = window.AniBaseFormatRelativeTime ? window.AniBaseFormatRelativeTime(ep.released_on) : (ep.released_on || '');
            const timeLabel = escapeHtml(normTime);
            const epNum = String(ep.episode_number || '');
            const safeEpNumArg = encodeJsUri(epNum);
            const rawTitle = String(ep.title || '');
            const safeTitleHtml = escapeHtml(rawTitle);
            const targetUrl = ep.episode_url || ep.url || '';
            const safeTargetArg = encodeJsUri(targetUrl);
            const safeTitleArg = encodeJsUri(rawTitle);
            const seriesUrl = ep.anime_url || ep.url || '';
            const safeSeriesArg = encodeJsUri(seriesUrl);
            const shortCodec = formatShortCodecBadge(ep.format_badge, isLendrive);
            const formatBadge = shortCodec ? `<span class="samehadaku-meta-dot" aria-hidden="true">&middot;</span><span class="samehadaku-badge-hevc">${escapeHtml(shortCodec)}</span>` : '';
            const thumbMarkup = rawThumb
                ? `<img class="samehadaku-latest-thumb" src="${escapeHtml(rawThumb)}" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.onerror=null;if(this.parentElement){this.parentElement.classList.add('is-thumb-fallback');}this.remove();">`
                : '';

            html += `
                <div class="samehadaku-latest-card" data-idx="${idx}">
                    <div class="samehadaku-latest-thumb-wrap${rawThumb ? '' : ' is-thumb-fallback'}" onclick="window.__quickDownloadEpisode('${safeTargetArg}', '${safeTitleArg}', decodeURIComponent('${safeEpNumArg}'))" title="Download ${safeTitleHtml} ${epLabel}">
                        <div class="samehadaku-thumb-placeholder" aria-hidden="true">
                            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><polygon points="5 3 19 12 5 21 5 3"></polygon></svg>
                        </div>
                        ${thumbMarkup}
                        <div class="samehadaku-latest-overlay"></div>
                    </div>
                    <div class="samehadaku-latest-content">
                        <div class="samehadaku-latest-title" onclick="window.__quickDownloadEpisode('${safeTargetArg}', '${safeTitleArg}', decodeURIComponent('${safeEpNumArg}'))" title="${safeTitleHtml}">
                            ${safeTitleHtml}
                        </div>
                        <div class="samehadaku-latest-meta">
                            <span class="samehadaku-latest-ep-inline">${epLabel}</span>
                            ${timeLabel ? `<span class="samehadaku-meta-dot" aria-hidden="true">&middot;</span><span class="samehadaku-latest-time">${timeLabel}</span>` : ''}
                            ${formatBadge}
                        </div>
                        <div class="samehadaku-latest-actions">
                            <button type="button" class="samehadaku-btn-download-ep" onclick="window.__quickDownloadEpisode('${safeTargetArg}', '${safeTitleArg}', decodeURIComponent('${safeEpNumArg}'))">
                                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
                                <span>Download</span>
                            </button>
                            ${seriesUrl ? `
                                <button type="button" class="samehadaku-btn-view-series" onclick="window.__viewAnimeSeries('${safeSeriesArg}', '${safeTitleArg}')" title="View all episodes">
                                    Series
                                </button>
                            ` : ''}
                        </div>
                    </div>
                </div>
            `;
        });

        html += `</div>`;
        body.innerHTML = html;
    }

    // Muat tampilan Ongoing Watchlist Tracker
    async function loadOngoingTrackerView() {
        lastActiveView = 'tracker';
        const tabLatest = document.getElementById('modalTabLatest');
        const tabTracker = document.getElementById('modalTabTracker');
        if (tabTracker) tabTracker.classList.add('active');
        if (tabLatest) tabLatest.classList.remove('active');

        showLoading('Loading tracked ongoing series...');

        try {
            const res = await fetch('/api/ongoing-tracker/list');
            const data = await res.json();

            if (!data.ok || !data.tracked_anime) {
                showMessage('Failed to load tracked ongoing anime.', true);
                return;
            }

            renderOngoingTrackerView(data.tracked_anime);
        } catch (err) {
            showMessage(`Failed to load ongoing tracker: ${err.message}`, true);
        }
    }

    // Render daftar borderless editorial Ongoing Watchlist (2 grup: New Episodes & Up to Date)
    function renderOngoingTrackerView(trackedList) {
        lastActiveView = 'tracker';
        const body = document.getElementById('samehadakuModalBody');
        if (!body) return;

        const tabLatest = document.getElementById('modalTabLatest');
        const tabTracker = document.getElementById('modalTabTracker');
        if (tabTracker) tabTracker.classList.add('active');
        if (tabLatest) tabLatest.classList.remove('active');

        const withNew = (trackedList || []).filter(item => item.has_new_episode)
            .sort((a, b) => a.anime_name.localeCompare(b.anime_name));
        const upToDate = (trackedList || []).filter(item => !item.has_new_episode)
            .sort((a, b) => a.anime_name.localeCompare(b.anime_name));

        const modalBadge = document.getElementById('modalTrackerBadge');
        if (modalBadge) {
            if (withNew.length > 0) {
                modalBadge.hidden = false;
                modalBadge.textContent = String(withNew.length);
                modalBadge.classList.add('has-new');
            } else {
                modalBadge.hidden = true;
                modalBadge.classList.remove('has-new');
            }
        }

        if (!trackedList || trackedList.length === 0) {
            body.innerHTML = `
                <div class="samehadaku-status-box">
                    <p style="font-size: 14.5px; font-weight: 600; color: #f4f4f5; margin: 0;">No ongoing anime tracked yet</p>
                    <p style="color: var(--v2-muted); font-size: 12.5px; max-width: 420px; margin: 0 0 10px; line-height: 1.55;">
                        Airing series in your library are detected automatically, or scan now to check for new episodes.
                    </p>
                    <button type="button" class="samehadaku-batch-btn-primary" onclick="window.__checkOngoingReleases()">
                        <span>Scan &amp; Check Now</span>
                    </button>
                </div>
            `;
            return;
        }

        function buildLocalRange(item) {
            const localMax = item.highest_local_ep || 0;
            if (item.local_episodes && item.local_episodes.length > 0) {
                const minEp = Math.min(...item.local_episodes);
                const maxEp = Math.max(...item.local_episodes);
                return minEp === maxEp ? `Ep ${minEp}` : `Ep ${minEp}–${maxEp}`;
            }
            return localMax > 0 ? `Ep 1–${localMax}` : 'None';
        }

        let html = `
            <div class="samehadaku-section-header">
                <div class="samehadaku-section-title-wrap">
                    <span class="samehadaku-section-title">Ongoing Tracker</span>
                    <span class="samehadaku-section-subtitle">${withNew.length > 0 ? `${withNew.length} new · ${trackedList.length} tracked` : `${trackedList.length} tracked · all up to date`}</span>
                </div>
                <button type="button" class="samehadaku-tracker-check-btn" id="btnModalTrackerCheck" onclick="window.__checkOngoingReleases()">
                    <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M21.5 2v6h-6M21.34 15.57a10 10 0 1 1-.57-8.38l5.67-5.67"/></svg>
                    <span>Check releases</span>
                </button>
            </div>
        `;

        if (withNew.length > 0) {
            html += `
                <div class="samehadaku-tracker-group">
                    <div class="samehadaku-tracker-group-head">
                        <span class="samehadaku-tracker-group-eyebrow is-accent">New Episodes Available</span>
                        <span class="samehadaku-tracker-group-count">${withNew.length}</span>
                    </div>
                    <div class="samehadaku-tracker-list">
            `;

            withNew.forEach((item) => {
                const localMax = item.highest_local_ep || 0;
                const sameMax = item.latest_samehadaku_ep || 0;
                const missing = item.missing_episodes || [];
                const nextEp = missing.length > 0 ? missing[0] : (sameMax > localMax ? sameMax : null);
                const localText = buildLocalRange(item);

                const safeAnimeHtml = escapeHtml(item.anime_name);
                const safeAnimeArg = encodeJsUri(item.anime_name);
                const safeSamehadakuArg = encodeJsUri(item.samehadaku_url || '');
                const safeNextEpHtml = escapeHtml(nextEp);
                const safeNextEpArg = encodeJsUri(nextEp || '');

                html += `
                    <div class="samehadaku-tracker-row is-new">
                        <div class="samehadaku-tracker-row-main">
                            <div class="samehadaku-tracker-row-title-line">
                                <span class="samehadaku-tracker-row-title" title="${safeAnimeHtml}">${safeAnimeHtml}</span>
                                <span class="samehadaku-tracker-new-tag">Ep ${safeNextEpHtml} new</span>
                            </div>
                            <div class="samehadaku-tracker-row-meta">
                                <span>Local ${escapeHtml(localText)}</span>
                                <span class="samehadaku-meta-dot" aria-hidden="true">&middot;</span>
                                <span>Latest ${sameMax > 0 ? `Ep ${escapeHtml(sameMax)}` : 'Pending'}</span>
                            </div>
                        </div>
                        <div class="samehadaku-tracker-row-actions">
                            ${nextEp ? `
                                <button type="button" class="samehadaku-tracker-btn-dl" onclick="window.__startOngoingQuickDownload('${safeAnimeArg}', '${safeSamehadakuArg}', decodeURIComponent('${safeNextEpArg}'))">
                                    <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
                                    <span>Download Ep ${safeNextEpHtml}</span>
                                </button>
                            ` : ''}
                            <button type="button" class="samehadaku-tracker-link-btn" onclick="window.__searchFromTracker('${safeAnimeArg}')">Open series</button>
                            <button type="button" class="samehadaku-tracker-row-remove" title="Remove from tracker" aria-label="Remove from tracker" onclick="window.__removeOngoingTracker('${safeAnimeArg}')">&times;</button>
                        </div>
                    </div>
                `;
            });

            html += `</div></div>`;
        }

        if (upToDate.length > 0) {
            html += `
                <div class="samehadaku-tracker-group">
                    <div class="samehadaku-tracker-group-head">
                        <span class="samehadaku-tracker-group-eyebrow">Up to Date</span>
                        <span class="samehadaku-tracker-group-count">${upToDate.length}</span>
                    </div>
                    <div class="samehadaku-tracker-list">
            `;

            upToDate.forEach((item) => {
                const localText = buildLocalRange(item);
                const safeAnimeHtml = escapeHtml(item.anime_name);
                const safeAnimeArg = encodeJsUri(item.anime_name);

                html += `
                    <div class="samehadaku-tracker-row is-compact">
                        <span class="samehadaku-tracker-row-title" title="${safeAnimeHtml}">${safeAnimeHtml}</span>
                        <div class="samehadaku-tracker-row-right">
                            <span class="samehadaku-tracker-row-meta-inline">Local ${escapeHtml(localText)} &middot; Up to date</span>
                            <button type="button" class="samehadaku-tracker-link-btn" onclick="window.__searchFromTracker('${safeAnimeArg}')">Open</button>
                            <button type="button" class="samehadaku-tracker-row-remove" title="Remove from tracker" aria-label="Remove from tracker" onclick="window.__removeOngoingTracker('${safeAnimeArg}')">&times;</button>
                        </div>
                    </div>
                `;
            });

            html += `</div></div>`;
        }

        body.innerHTML = html;
    }

    // Unduh cepat episode tertentu langsung dari kartu latest releases
    window.__quickDownloadEpisode = async function (encodedEpUrl, encodedTitle, epNumber) {
        const epUrl = decodeURIComponent(encodedEpUrl);
        const title = decodeURIComponent(encodedTitle);
        // Bersihkan kata 'Episode X' atau akhiran tanda hubung dari judul anime agar nama serial bersih
        const cleanAnime = title
            .replace(/(?:\s*-\s*)?(?:episode|episodes|eps?|e)\s*\d+.*$/i, '')
            .replace(/\s*[-–—]\s*\d{1,4}(?:\.\d+)?\s*$/i, '')
            .replace(/[\s\-–—]+$/, '')
            .trim();
        currentAnimeName = cleanAnime || title;
        lastActiveView = 'quick_ep';

        const provider = getProviderForUrl(epUrl);
        const providerName = provider === 'lendrive' ? 'Lendrive' : 'Samehadaku';
        const displayEp = epNumber ? `Episode ${epNumber}` : 'Episode';
        showLoading(`Fetching download options for "${currentAnimeName}" ${displayEp} from ${providerName}...`);

        try {
            const res = await fetch(`/api/${provider}/downloads?url=${encodeURIComponent(epUrl)}`);
            const data = await res.json();

            if (!data.ok || !data.downloads || data.downloads.length === 0) {
                showMessage(`No download links found for this episode on ${providerName}. Try searching the series title manually.`, true);
                return;
            }

            renderQuickEpisodeDownloads(epUrl, currentAnimeName, epNumber, data.downloads);
        } catch (err) {
            showMessage(`Failed to load download links: ${err.message}`, true);
        }
    };

    // Render tampilan unduhan cepat untuk episode tunggal (borderless)
    function renderQuickEpisodeDownloads(epUrl, title, epNumber, downloads) {
        const body = document.getElementById('samehadakuModalBody');
        if (!body) return;

        const epDisplay = epNumber ? `Episode ${epNumber}` : 'Episode Download';
        let html = `
            <div class="samehadaku-episodes-header">
                <div class="samehadaku-episodes-nav-bar">
                    <button type="button" class="samehadaku-back-to-series" onclick="window.__backToPreviousView()" title="Back">
                        <svg class="samehadaku-back-icon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                            <path d="M19 12H5M12 19l-7-7 7-7"/>
                        </svg>
                        <span>Back</span>
                    </button>
                    <div class="samehadaku-section-badge">
                        Download Options
                    </div>
                </div>
                <div class="samehadaku-episodes-title-wrap">
                    <h3 class="samehadaku-episodes-anime-title">${escapeHtml(title)} &middot; ${escapeHtml(epDisplay)}</h3>
                </div>
            </div>
            <div class="samehadaku-quick-options-wrap">
        `;

        html += generateDownloadTiersHTML(downloads, epNumber || '1', 'quick');

        html += `</div>`;
        body.innerHTML = html;
    }

    // Lihat semua episode anime dari hub
    window.__viewAnimeSeries = function (encodedAnimeUrl, encodedTitle) {
        const url = decodeURIComponent(encodedAnimeUrl);
        const title = decodeURIComponent(encodedTitle);
        loadAnimeDetails(url, title);
    };

    // Navigasi kembali
    window.__backToPreviousView = function () {
        if (lastActiveView === 'tracker') {
            loadOngoingTrackerView();
        } else if (lastActiveView === 'search' && currentSeriesResults.length > 0) {
            renderSearchResults(currentSeriesResults);
        } else if (latestEpisodesList.length > 0) {
            renderLatestReleases(latestEpisodesList);
        } else {
            loadLatestReleases();
        }
    };

    // Pencarian ke server AniBase
    async function triggerSearch(query) {
        if (!query) {
            loadLatestReleases();
            return;
        }

        lastActiveView = 'search';
        const providerName = currentProvider === 'lendrive' ? 'Lendrive' : 'Samehadaku';
        showLoading(`Searching "${query}" on ${providerName}...`);

        try {
            const res = await fetch(`/api/${currentProvider}/search?q=${encodeURIComponent(query)}`);
            const data = await res.json();

            if (!data.ok || !data.results || data.results.length === 0) {
                if (currentProvider === 'lendrive' && data.is_protected) {
                    renderLendriveProtectedMessage(false);
                    return;
                }
                showMessage(`
                    No results found for "<strong>${escapeHtml(query)}</strong>" on ${escapeHtml(providerName)}. Try a shorter keyword.<br><br>
                    <button type="button" class="samehadaku-back-to-series" onclick="window.__backToPreviousView()" title="Back to Latest Releases">
                        <svg class="samehadaku-back-icon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                            <path d="M19 12H5M12 19l-7-7 7-7"/>
                        </svg>
                        <span>Back to Latest</span>
                    </button>
                `, false, true);
                return;
            }

            // Filter defensif: pastikan hanya serial anime dan batch yang ditampilkan (bukan postingan episode)
            const animeOnly = (data.results || []).filter(r => !r.is_episode || r.is_anime || r.is_batch);
            const finalResults = (animeOnly.length > 0) ? animeOnly : data.results;

            currentSeriesResults = finalResults;

            // Jika hanya ada 1 hasil yang merupakan anime hub, langsung buka detailnya
            const animeHubs = finalResults.filter(r => r.is_anime);
            if (animeHubs.length === 1 && !finalResults[0].is_episode) {
                loadAnimeDetails(animeHubs[0].url, animeHubs[0].title);
            } else {
                renderSearchResults(finalResults);
            }
        } catch (err) {
            showMessage(`Search failed: ${err.message}`, true);
        }
    }

    // Render kartu hasil pencarian
    function renderSearchResults(results) {
        lastActiveView = 'search';
        const body = document.getElementById('samehadakuModalBody');
        if (!body) return;

        const providerLabel = currentProvider === 'lendrive' ? 'Lendrive' : 'Samehadaku';

        let html = `
            <div class="samehadaku-section-header">
                <button type="button" class="samehadaku-back-to-series" onclick="window.__backToPreviousView()" title="Back to Latest">
                    <svg class="samehadaku-back-icon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                        <path d="M19 12H5M12 19l-7-7 7-7"/>
                    </svg>
                    <span>Back to Latest</span>
                </button>
                <span class="samehadaku-section-badge">${results.length} results · ${providerLabel}</span>
            </div>
            <div class="samehadaku-series-list">
        `;

        results.forEach((item, idx) => {
            const typeLabel = escapeHtml(item.is_batch ? 'Batch' : (item.type || 'Series'));
            const thumb = sanitizeHttpUrl(item.thumbnail);
            const safeTitleHtml = escapeHtml(item.title || '');
            const formatText = item.format_badge ? `<span class="samehadaku-meta-dot" aria-hidden="true">&middot;</span><span class="samehadaku-badge-hevc">${escapeHtml(item.format_badge)}</span>` : '';
            html += `
                <div class="samehadaku-series-card" data-idx="${idx}" onclick="window.__selectSamehadakuSeries(${idx})">
                    ${thumb ? `<img src="${escapeHtml(thumb)}" class="samehadaku-series-thumb" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.style.display='none'">` : `<div class="samehadaku-series-thumb"></div>`}
                    <div class="samehadaku-series-body">
                        <div class="samehadaku-series-title" title="${safeTitleHtml}">${safeTitleHtml}</div>
                        <div class="samehadaku-series-meta">
                            <span>${typeLabel}</span>
                            ${formatText}
                        </div>
                    </div>
                    <div class="samehadaku-series-right">
                        ${item.score ? `<span class="samehadaku-series-score"><span class="score-star" aria-hidden="true">&#9733;</span>${escapeHtml(item.score)}</span>` : ''}
                        <svg class="samehadaku-series-arrow" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m12 5 7 7-7 7"/></svg>
                    </div>
                </div>
            `;
        });

        html += `</div>`;
        body.innerHTML = html;
    }

    // Pilih serial dari hasil pencarian
    window.__selectSamehadakuSeries = function (idx) {
        const item = currentSeriesResults[idx];
        if (!item) return;
        loadAnimeDetails(item.url, item.title);
    };

    // Muat daftar episode dan detail anime
    async function loadAnimeDetails(pageUrl, title) {
        lastActiveView = 'details';
        showLoading(`Loading episodes for "${title}"...`);
        currentAnimeHubUrl = pageUrl;

        const provider = getProviderForUrl(pageUrl);

        try {
            const res = await fetch(`/api/${provider}/episodes?url=${encodeURIComponent(pageUrl)}&anime_name=${encodeURIComponent(title || currentAnimeName || '')}`);
            const data = await res.json();

            if (!data.ok) {
                showMessage(`Failed to load anime details: ${data.error || 'Unknown error'}`, true);
                return;
            }

            currentAnimeDetailsData = data;
            renderAnimeEpisodes(data);
        } catch (err) {
            showMessage(`Failed to load episodes: ${err.message}`, true);
        }
    }

    // Render daftar episode
    function renderAnimeEpisodes(details) {
        lastActiveView = 'details';
        const body = document.getElementById('samehadakuModalBody');
        if (!body) return;

        const episodes = details.episodes || [];
        const batchLinks = details.batch_links || [];
        const rawTitle = details.title || currentAnimeName || 'Detail Anime';
        const cleanTitle = rawTitle.replace(/[\s\-–—]+$/, '');
        currentAnimeName = cleanTitle;
        const posterFallback = sanitizeHttpUrl(details.poster, '/static/arcana.jpg');

        // Perbarui nomor episode lokal dari data pustaka
        const localLib = details.local_library || {};
        if (localLib.matched && Array.isArray(localLib.existing_episodes)) {
            localLib.existing_episodes.forEach(n => localEpisodeNumbers.add(String(n)));
        }

        // Klasifikasikan episode yang belum ada di library
        const missingEpisodes = [];
        episodes.forEach((ep, epIdx) => {
            const epNum = ep.episode || String(epIdx + 1);
            const isLocal = ep.is_local !== undefined ? ep.is_local : localEpisodeNumbers.has(String(epNum));
            ep._isLocal = isLocal;
            ep._epNum = epNum;
            if (!isLocal) {
                missingEpisodes.push({ ...ep, _origIdx: epIdx });
            }
        });

        let html = `
            <div class="samehadaku-episodes-header">
                <div class="samehadaku-episodes-nav-bar">
                    <button type="button" class="samehadaku-back-to-series" onclick="window.__backToPreviousView()" title="Back to previous view">
                        <svg class="samehadaku-back-icon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                            <path d="M19 12H5M12 19l-7-7 7-7"/>
                        </svg>
                        <span>Back</span>
                    </button>
                    <div class="samehadaku-section-badge">
                        ${episodes.length} Episodes Available
                    </div>
                </div>
                <div class="samehadaku-episodes-title-wrap">
                    <h3 class="samehadaku-episodes-anime-title">${escapeHtml(cleanTitle)}</h3>
                </div>
            </div>
        `;

        // Slim inline Batch Sync strip untuk episode yang belum ada
        if (missingEpisodes.length > 0) {
            html += `
                <div class="samehadaku-batch-strip" id="samehadakuBatchBanner">
                    <div class="samehadaku-batch-strip-row">
                        <div class="samehadaku-batch-strip-left">
                            <span class="samehadaku-batch-badge">BATCH SYNC</span>
                            <span class="samehadaku-batch-count-info"><strong>${missingEpisodes.length}</strong>/${episodes.length} missing</span>
                        </div>
                        <div class="samehadaku-batch-strip-controls">
                            <div class="samehadaku-dd" id="samehadakuBatchQualityDd">
                                <input type="hidden" id="samehadakuBatchQuality" value="1080p">
                                <button type="button" class="samehadaku-dd-trigger" aria-haspopup="listbox" aria-expanded="false" aria-label="Batch download quality">
                                    <span class="samehadaku-dd-label">1080p (MKV)</span>
                                    <svg class="samehadaku-dd-chevron" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="6 9 12 15 18 9"></polyline></svg>
                                </button>
                                <div class="samehadaku-dd-menu" role="listbox" hidden>
                                    <button type="button" class="samehadaku-dd-option is-selected" data-value="1080p" role="option" aria-selected="true"><span>1080p (MKV)</span><svg class="samehadaku-dd-check" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"></polyline></svg></button>
                                    <button type="button" class="samehadaku-dd-option" data-value="720p" role="option"><span>720p (MKV)</span><svg class="samehadaku-dd-check" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"></polyline></svg></button>
                                    <button type="button" class="samehadaku-dd-option" data-value="480p" role="option"><span>480p (MKV)</span><svg class="samehadaku-dd-check" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"></polyline></svg></button>
                                </div>
                            </div>
                            <button type="button" class="samehadaku-batch-toggle-link" id="btnToggleAllBatchEps">Deselect all</button>
                            <button type="button" class="samehadaku-batch-btn-primary" id="btnStartBatchDownload">
                                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3"/></svg>
                                <span id="btnStartBatchText">Download All (${missingEpisodes.length})</span>
                            </button>
                        </div>
                    </div>
                    ${currentProvider === 'lendrive' ? `
                        <p class="samehadaku-batch-strip-note">Lendrive note: background sync runs on direct mirrors (Pixeldrain); use per-episode links for safelinks.</p>
                    ` : ''}
                </div>
            `;
        } else if (episodes.length > 0 && localLib.matched) {
            html += `
                <div class="samehadaku-all-synced-banner">
                    <span style="font-size:15px;">✓</span>
                    <span>All <strong>${episodes.length}</strong> episodes are already synced in your local library (<em>${escapeHtml(localLib.anime_name || cleanTitle)}</em>).</span>
                </div>
            `;
        }

        // Tampilkan batch links jika ada
        if (batchLinks.length > 0) {
            html += `
                <div class="samehadaku-batch-links-group">
                    <div class="samehadaku-batch-links-heading">BATCH DOWNLOADS AVAILABLE</div>
            `;
            batchLinks.forEach((b, bIdx) => {
                html += `
                    <div class="samehadaku-ep-item" style="margin-bottom: 6px;">
                        <div class="samehadaku-ep-summary" onclick="window.__toggleEpisodeLinks('batch-${bIdx}', '${encodeJsUri(b.url)}')">
                            <div class="samehadaku-ep-thumb-wrap samehadaku-ep-thumb-batch">
                                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"></path><polyline points="3.27 6.96 12 12.01 20.73 6.96"></polyline><line x1="12" y1="22.08" x2="12" y2="12"></line></svg>
                                <span class="samehadaku-ep-badge-num">BATCH</span>
                            </div>
                            <div class="samehadaku-ep-info">
                                <div class="samehadaku-ep-title-row">
                                    <span class="samehadaku-ep-title">${escapeHtml(b.title)}</span>
                                </div>
                                <div class="samehadaku-ep-meta-row">
                                    <span class="samehadaku-ep-status-hint">Complete season archive</span>
                                </div>
                            </div>
                            <div class="samehadaku-ep-action">
                                <button type="button" class="samehadaku-ep-expand-btn" id="btn-batch-${bIdx}">
                                    <span>Show links</span>
                                </button>
                            </div>
                        </div>
                        <div class="samehadaku-ep-details" id="details-batch-${bIdx}" hidden>
                            <div class="samehadaku-spinner" style="width:18px; height:18px; margin:0;"></div> Loading download links...
                        </div>
                    </div>
                `;
            });
            html += `</div>`;
        }

        if (episodes.length === 0) {
            html += `<div class="samehadaku-status-box">No episodes could be extracted from this page.</div>`;
            body.innerHTML = html;
            return;
        }

        // Render setiap episode dengan thumbnail 16:9, nomor badge, dan aksi download
        episodes.forEach((ep, epIdx) => {
            const epNum = String(ep._epNum || ep.episode || String(epIdx + 1));
            const safeEpNumHtml = escapeHtml(epNum);
            const safeEpNumArg = encodeJsUri(epNum);
            const safeEpUrlArg = encodeJsUri(ep.url);
            const safeEpTitleHtml = escapeHtml(ep.title || '');
            const isLocal = ep._isLocal;
            const epThumb = sanitizeHttpUrl(ep.thumbnail, posterFallback);
            const safePosterFallback = escapeHtml(posterFallback);

            html += `
                <div class="samehadaku-ep-item ${!isLocal ? 'is-missing' : ''}" id="item-ep-${epIdx}">
                    <div class="samehadaku-ep-summary" onclick="window.__toggleEpisodeLinks('ep-${epIdx}', '${safeEpUrlArg}', decodeURIComponent('${safeEpNumArg}'))">
                        <div class="samehadaku-ep-thumb-wrap">
                            <img class="samehadaku-ep-thumb" src="${escapeHtml(epThumb)}" alt="${safeEpTitleHtml}" loading="lazy" referrerpolicy="no-referrer" onerror="this.onerror=null;this.src='${safePosterFallback}'">
                            <div class="samehadaku-ep-thumb-overlay">
                                <svg class="samehadaku-ep-play-icon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
                            </div>
                            <span class="samehadaku-ep-badge-num">EP ${safeEpNumHtml}</span>
                        </div>
                        <div class="samehadaku-ep-info">
                            <div class="samehadaku-ep-title-row">
                                <span class="samehadaku-ep-title">${safeEpTitleHtml}</span>
                                ${isLocal ? `<span class="samehadaku-ep-badge-local" title="Already in your local library">IN LIBRARY</span>` : `<span class="samehadaku-ep-badge-missing" title="Not yet downloaded to library">MISSING</span>`}
                            </div>
                            ${ep.date ? `<div class="samehadaku-ep-meta-row"><span class="samehadaku-ep-date">${escapeHtml(ep.date)}</span></div>` : ''}
                        </div>
                        <div class="samehadaku-ep-action" onclick="event.stopPropagation()">
                            ${!isLocal ? `
                                <label class="samehadaku-batch-checkbox-wrap" title="Select for batch download">
                                    <input type="checkbox" class="samehadaku-batch-checkbox" data-ep-idx="${epIdx}" checked>
                                    <span class="samehadaku-batch-checkbox-custom"></span>
                                </label>
                            ` : ''}
                            <button type="button" class="samehadaku-ep-expand-btn" id="btn-ep-${epIdx}" onclick="window.__toggleEpisodeLinks('ep-${epIdx}', '${safeEpUrlArg}', decodeURIComponent('${safeEpNumArg}'))">
                                <span>Quality</span>
                            </button>
                        </div>
                    </div>
                    <div class="samehadaku-ep-details" id="details-ep-${epIdx}" hidden>
                        <div style="display:flex; align-items:center; gap:8px;">
                            <div class="samehadaku-spinner" style="width:18px; height:18px; margin:0;"></div>
                            <span style="font-size:12px;">Loading download options...</span>
                        </div>
                    </div>
                </div>
            `;
        });

        body.innerHTML = html;

        // Pasang interaktivitas Batch Download jika ada episode yang belum diunduh
        if (missingEpisodes.length > 0) {
            const startBtn = body.querySelector('#btnStartBatchDownload');
            const startText = body.querySelector('#btnStartBatchText');
            const toggleLink = body.querySelector('#btnToggleAllBatchEps');
            const qualitySelect = body.querySelector('#samehadakuBatchQuality');
            const qualityDd = body.querySelector('#samehadakuBatchQualityDd');
            if (qualityDd) bindCustomDropdown(qualityDd);
            const checkboxes = body.querySelectorAll('.samehadaku-batch-checkbox');

            function getSelectedEpisodes() {
                const selected = [];
                checkboxes.forEach(cb => {
                    if (cb.checked) {
                        const idx = parseInt(cb.getAttribute('data-ep-idx'), 10);
                        if (!isNaN(idx) && episodes[idx]) {
                            selected.push(episodes[idx]);
                        }
                    }
                });
                return selected;
            }

            function updateBatchButtonState() {
                const selected = getSelectedEpisodes();
                if (startBtn && startText) {
                    if (selected.length === 0) {
                        startBtn.disabled = true;
                        startText.textContent = 'Select at least 1';
                    } else if (selected.length === missingEpisodes.length) {
                        startBtn.disabled = false;
                        startText.textContent = `Download All (${selected.length})`;
                    } else {
                        startBtn.disabled = false;
                        startText.textContent = `Download Selected (${selected.length})`;
                    }
                }
                if (toggleLink) {
                    toggleLink.textContent = selected.length === 0 ? 'Select all' : 'Deselect all';
                }
            }

            checkboxes.forEach(cb => {
                cb.addEventListener('change', updateBatchButtonState);
            });

            if (toggleLink) {
                toggleLink.addEventListener('click', () => {
                    const anyChecked = Array.from(checkboxes).some(cb => cb.checked);
                    checkboxes.forEach(cb => cb.checked = !anyChecked);
                    updateBatchButtonState();
                });
            }

            if (startBtn) {
                startBtn.addEventListener('click', () => {
                    const selected = getSelectedEpisodes();
                    if (selected.length === 0) return;
                    const qual = qualitySelect ? qualitySelect.value : '1080p';
                    window.__startBatchDownload(cleanTitle, selected, qual, 'MKV');
                });
            }
        }
    }

    // Toggle expand/collapse episode download links
    window.__toggleEpisodeLinks = async function (id, encodedUrl, epNum) {
        const detailsDiv = document.getElementById(`details-${id}`);
        const btn = document.getElementById(`btn-${id}`);
        if (!detailsDiv) return;

        if (!detailsDiv.hidden) {
            detailsDiv.hidden = true;
            if (btn) btn.innerHTML = '<span>Quality</span>';
            return;
        }

        detailsDiv.hidden = false;
        if (btn) btn.innerHTML = '<span>Close</span>';

        // Jika sudah pernah di-load, tidak perlu fetch ulang
        if (detailsDiv.getAttribute('data-loaded') === 'true') {
            return;
        }

        const url = decodeURIComponent(encodedUrl);
        const provider = getProviderForUrl(url);

        try {
            const res = await fetch(`/api/${provider}/downloads?url=${encodeURIComponent(url)}`);
            const data = await res.json();

            if (!data.ok || !data.downloads || data.downloads.length === 0) {
                detailsDiv.innerHTML = `<span style="font-size:12px; color:#f87171;">No download links found on this page.</span>`;
                return;
            }

            detailsDiv.innerHTML = generateDownloadTiersHTML(data.downloads, epNum, id);
            detailsDiv.setAttribute('data-loaded', 'true');
        } catch (err) {
            detailsDiv.innerHTML = `<span style="font-size:12px; color:#f87171;">Failed to load links: ${escapeHtml(err.message)}</span>`;
        }
    };

    // Helper untuk membuat HTML daftar pilihan resolusi per format (MKV, MP4)
    function generateDownloadTiersHTML(downloads, epNum, epId = 'ep') {
        if (!downloads || downloads.length === 0) {
            return '<div class="samehadaku-status-box" style="padding: 12px; font-size: 12px;">No download links available.</div>';
        }

        // Kelompokkan per format yang sudah dinormalisasi (MKV, MP4, X265 · HEVC, dll.)
        const formatGroups = {};
        downloads.forEach((tier, tIdx) => {
            const rawFmt = (tier.format || 'MKV').toUpperCase();
            const displayFmt = normalizeFormatLabel(rawFmt);
            if (!formatGroups[displayFmt]) formatGroups[displayFmt] = [];
            formatGroups[displayFmt].push({ tier, tIdx, rawFmt });
        });

        let html = `<div class="samehadaku-download-picker">`;

        Object.keys(formatGroups).forEach((displayFmt) => {
            const tiers = formatGroups[displayFmt];
            const safeFmt = escapeHtml(displayFmt);
            html += `
                <div class="samehadaku-format-row">
                    <span class="samehadaku-format-badge">${safeFmt}</span>
                    <div class="samehadaku-resolutions-grid">
            `;

            tiers.forEach(({ tier, tIdx, rawFmt }) => {
                const quality = tier.quality || '720p';
                const safeQuality = escapeHtml(quality);
                const safeEpId = String(epId || 'ep').replace(/[^a-zA-Z0-9_-]/g, '_');
                const tierKey = `${safeEpId}_${displayFmt}_${tIdx}_${quality}`.replace(/[^a-zA-Z0-9_-]/g, '_');

                // Daftarkan tier ke registry untuk aksi klik resolusi (pertahankan format asli untuk ekstensi)
                const extFmt = rawFmt.includes('MP4') ? 'MP4' : 'MKV';
                downloadTiersRegistry[tierKey] = {
                    epId: safeEpId,
                    epNum: epNum,
                    format: extFmt,
                    quality: quality,
                    links: tier.links || [],
                    animeName: currentAnimeName,
                    provider: currentProvider,
                };

                html += `
                    <button
                        type="button"
                        class="samehadaku-btn-res"
                        id="btn-res-${tierKey}"
                        title="Direct download ${safeQuality} (${safeFmt})"
                        onclick="window.__handleResolutionClick('${tierKey}')"
                    >
                        <svg class="samehadaku-res-icon" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
                        <span class="samehadaku-res-text">${safeQuality}</span>
                    </button>
                `;
            });

            html += `
                    </div>
                </div>
            `;
        });

        // Kontainer untuk menampilkan mirror alternatif jika direct gagal atau tidak tersedia
        const safeFallbackEpId = String(epId || 'ep').replace(/[^a-zA-Z0-9_-]/g, '_');
        html += `
            <div class="samehadaku-fallback-container" id="fallback-${safeFallbackEpId}" hidden></div>
        </div>`;

        return html;
    }

    // Klik tombol resolusi: otomatis unduh direct, jika gagal atau tidak tersedia maka tampilkan alternatif
    window.__handleResolutionClick = async function (tierKey) {
        const tier = downloadTiersRegistry[tierKey];
        if (!tier) return;

        const epId = tier.epId;
        const resBtn = document.getElementById(`btn-res-${tierKey}`);
        const fallbackContainer = document.getElementById(`fallback-${epId}`);
        const provider = tier.provider || currentProvider;

        // Tampilkan status loading pada tombol
        const safeTierQuality = escapeHtml(tier.quality);
        if (resBtn) {
            resBtn.classList.add('loading');
            resBtn.innerHTML = `<span class="samehadaku-spinner" style="width:12px; height:12px; margin:0; border-width:2px;"></span> <span>${safeTierQuality}</span>`;
        }

        // Cari direct download link (Prioritas 1: Pixeldrain, Prioritas 2: Mediafire direct resolver)
        let directUrl = null;
        const directLink = (tier.links || []).find(l => l.is_direct && (l.direct_download_url || l.direct_url));
        if (directLink) {
            directUrl = directLink.direct_download_url || directLink.direct_url;
        } else {
            // Hanya gunakan Mediafire jika URL-nya benar-benar domain mediafire.com dan bukan safelink/shortener
            const mfLink = (tier.links || []).find(l => {
                const u = (l.url || '').toLowerCase();
                const isShortener = l.is_safelink || u.includes('sfe.ad') || u.includes('ouo.io') || u.includes('urlwebsite.com') || u.includes('shorturl');
                return !isShortener && u.includes('mediafire.com');
            });
            if (mfLink && mfLink.url) {
                directUrl = mfLink.url;
            }
        }

        if (!directUrl) {
            // Direct download tidak tersedia di provider ini untuk resolusi ini
            if (resBtn) {
                resBtn.classList.remove('loading');
                resBtn.innerHTML = `<svg class="samehadaku-res-icon" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg> <span>${safeTierQuality}</span>`;
            }
            const hasSafelink = (tier.links || []).some(l => l.is_safelink || (l.url || '').includes('sfe.ad') || (l.url || '').includes('ouo.io') || (l.url || '').includes('urlwebsite.com'));
            const reasonMsg = hasSafelink
                ? 'Lendrive links are behind a safelink (sfe.ad). Click a mirror below to open and pass it in your browser:'
                : `Direct download unavailable for ${tier.format} ${tier.quality}.`;
            showAlternativeServers(epId, tier, reasonMsg);
            return;
        }

        // Mulai unduhan langsung ke backend AniBase
        const ext = (tier.format || 'mkv').toLowerCase();
        const rawAnime = tier.animeName || currentAnimeName || 'Anime';
        const cleanAnime = rawAnime
            .replace(/(?:\s*-\s*)?(?:episode|episodes|eps?|e)\s*\d+.*$/i, '')
            .replace(/\s*[-–—]\s*\d{1,4}(?:\.\d+)?\s*$/i, '')
            .replace(/[\s\-–—]+$/, '')
            .trim() || 'Anime';
        const epPadded = tier.epNum ? String(tier.epNum).padStart(2, '0') : '01';
        const filename = provider === 'lendrive'
            ? `[LENDRIVE] ${cleanAnime} - ${epPadded} [${tier.quality} HEVC][DualSubs].${ext}`
            : `${cleanAnime} - Ep ${tier.epNum || '1'} [${tier.quality}].${ext}`;
        const token = getActionToken();

        const tray = document.getElementById('samehadakuTray');
        if (tray) tray.hidden = false;

        try {
            const res = await fetch(`/api/${provider}/download`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-AniBase-Action-Token': token,
                    'X-Action-Token': token,
                },
                body: JSON.stringify({
                    url: directUrl,
                    anime_name: cleanAnime,
                    episode: tier.epNum,
                    filename: filename,
                    provider: provider,
                    action_token: token,
                })
            });

            let data;
            const rawText = await res.text();
            try {
                data = JSON.parse(rawText);
            } catch (jsonErr) {
                data = { ok: false, error: `Server response (${res.status})` };
            }

            if (!data.ok) {
                // Direct download gagal dimulai di server
                if (resBtn) {
                    resBtn.classList.remove('loading');
                    resBtn.innerHTML = `<svg class="samehadaku-res-icon" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg> <span>${safeTierQuality}</span>`;
                }
                const errorMsg = data.message || data.error || 'Direct download server did not respond';
                showAlternativeServers(epId, tier, `Direct download failed (${errorMsg}).`);
                return;
            }

            // Direct download berhasil dimulai!
            if (resBtn) {
                resBtn.classList.remove('loading');
                resBtn.classList.add('success');
                resBtn.innerHTML = `<span>✓</span> <span>Downloading ${safeTierQuality}</span>`;
                setTimeout(() => {
                    if (resBtn) {
                        resBtn.classList.remove('success');
                        resBtn.innerHTML = `<svg class="samehadaku-res-icon" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg> <span>${safeTierQuality}</span>`;
                    }
                }, 4000);
            }

            // Sembunyikan fallback server jika sebelumnya terbuka
            if (fallbackContainer) {
                fallbackContainer.hidden = true;
            }

            // Jalankan polling tray status unduhan
            startStatusPolling();
            pollDownloadStatus();

        } catch (err) {
            if (resBtn) {
                resBtn.classList.remove('loading');
                resBtn.innerHTML = `<svg class="samehadaku-res-icon" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg> <span>${safeTierQuality}</span>`;
            }
            showAlternativeServers(epId, tier, `Direct download connection error: ${err.message}`);
        }
    };

    // Tampilkan pilihan tempat download lain saat direct tidak berhasil atau tidak tersedia
    function showAlternativeServers(epId, tier, reason) {
        const container = document.getElementById(`fallback-${epId}`);
        if (!container) return;

        const links = tier.links || [];
        const externalLinks = links.filter(l => !l.is_direct || (!l.direct_download_url && !l.direct_url));
        const listToDisplay = externalLinks.length > 0 ? externalLinks : links;

        let linksHTML = '';
        if (listToDisplay.length === 0) {
            linksHTML = '<span style="font-size:12px; color:var(--v2-muted);">No alternative download mirrors available for this resolution.</span>';
        } else {
            listToDisplay.forEach((l) => {
                const isSafelink = Boolean(l.is_safelink || (l.url || '').includes('sfe.ad') || (l.url || '').includes('ouo.io') || (l.url || '').includes('urlwebsite.com'));
                const safeHost = escapeHtml(l.host || 'Server');
                const safeLinkUrl = sanitizeHttpUrl(l.url, '#');
                const btnTitle = isSafelink
                    ? `Open ${safeHost} (Safelink) in browser`
                    : `Download via ${safeHost}`;
                const labelHtml = isSafelink
                    ? `<span>${safeHost} <small style="opacity:0.75; font-size:10px; font-weight:500;">(Safelink)</small></span>`
                    : `<span>${safeHost}</span>`;
                linksHTML += `
                    <a
                        href="${escapeHtml(safeLinkUrl)}"
                        target="_blank"
                        rel="noopener noreferrer"
                        class="samehadaku-btn-ext ${isSafelink ? 'samehadaku-btn-safelink' : ''}"
                        title="${btnTitle}"
                    >
                        ${labelHtml}
                        <span aria-hidden="true">&nearr;</span>
                    </a>
                `;
            });
        }

        const isSafelinkNotice = reason && (reason.toLowerCase().includes('safelink') || reason.toLowerCase().includes('sfe.ad'));
        const subText = isSafelinkNotice
            ? 'Click a mirror below to open and download the file in your browser:'
            : 'Choose an alternative mirror below to open the download link:';
        const safeEpId = String(epId || 'ep').replace(/[^a-zA-Z0-9_-]/g, '_');

        container.hidden = false;
        container.innerHTML = `
            <div class="samehadaku-fallback-box ${isSafelinkNotice ? 'safelink-warning' : ''}">
                <div class="samehadaku-fallback-header">
                    <div class="samehadaku-fallback-title-wrap">
                        <span class="samehadaku-fallback-badge">${escapeHtml(tier.format)} ${escapeHtml(tier.quality)}</span>
                        <span class="samehadaku-fallback-msg">${escapeHtml(reason)}</span>
                    </div>
                    <button type="button" class="samehadaku-fallback-close" onclick="document.getElementById('fallback-${safeEpId}').hidden = true;" title="Close alternatives">✕</button>
                </div>
                <div class="samehadaku-fallback-sub">${subText}</div>
                <div class="samehadaku-fallback-links">
                    ${linksHTML}
                </div>
            </div>
        `;
    }

    // Memulai unduhan langsung (Pixeldrain) ke background worker
    window.__startDirectDownload = async function (encodedUrl, encodedEp, encodedFilename) {
        const url = decodeURIComponent(encodedUrl);
        const ep = decodeURIComponent(encodedEp);
        const filename = decodeURIComponent(encodedFilename || '');
        const token = getActionToken();
        const rawAnime = currentAnimeName || 'Anime';
        const cleanAnime = rawAnime
            .replace(/(?:\s*-\s*)?(?:episode|episodes|eps?|e)\s*\d+.*$/i, '')
            .replace(/\s*[-–—]\s*\d{1,4}(?:\.\d+)?\s*$/i, '')
            .replace(/[\s\-–—]+$/, '')
            .trim() || 'Anime';
        const provider = getProviderForUrl(url);
        const epPadded = ep ? String(ep).padStart(2, '0') : '01';
        const finalFilename = filename || (provider === 'lendrive'
            ? `[LENDRIVE] ${cleanAnime} - ${epPadded} [HEVC][DualSubs].mkv`
            : `${cleanAnime} - Ep ${ep || '1'}.mkv`);

        const tray = document.getElementById('samehadakuTray');
        if (tray) tray.hidden = false;

        try {
            const res = await fetch(`/api/${provider}/download`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-AniBase-Action-Token': token,
                    'X-Action-Token': token,
                },
                body: JSON.stringify({
                    url: url,
                    anime_name: cleanAnime,
                    episode: ep,
                    filename: finalFilename,
                    provider: provider,
                    action_token: token,
                })
            });

            const data = await res.json();
            if (!data.ok) {
                alert(`Failed to start download: ${data.message || data.error || 'Error'}`);
                return;
            }

            // Tampilkan notifikasi singkat
            startStatusPolling();
            pollDownloadStatus();
        } catch (err) {
            alert(`Download error: ${err.message}`);
        }
    };

    // Memulai antrean unduhan batch episode yang belum ada
    window.__startBatchDownload = async function (animeTitle, epsList, quality = '1080p', format = 'MKV') {
        const token = getActionToken();
        const tray = document.getElementById('samehadakuTray');
        if (tray) tray.hidden = false;

        const payloadEps = epsList.map(e => ({
            episode: String(e.episode || e._epNum || ''),
            url: e.url,
            title: e.title || '',
        }));

        const provider = (epsList.length > 0 && epsList[0].url) ? getProviderForUrl(epsList[0].url) : currentProvider;

        try {
            const res = await fetch(`/api/${provider}/download/batch`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-AniBase-Action-Token': token,
                    'X-Action-Token': token,
                },
                body: JSON.stringify({
                    anime_name: animeTitle,
                    episodes: payloadEps,
                    preferred_quality: quality,
                    preferred_format: format,
                    action_token: token,
                })
            });

            const data = await res.json();
            if (!data.ok) {
                alert(`Failed to start batch download: ${data.message || data.error || 'Unknown error'}`);
                return;
            }

            startStatusPolling();
            pollDownloadStatus();
        } catch (err) {
            alert(`Batch queue error: ${err.message}`);
        }
    };

    // Membatalkan seluruh antrean unduhan batch
    window.__cancelBatchDownload = async function (batchId) {
        if (!confirm('Cancel this entire episode batch queue?')) return;
        const token = getActionToken();
        try {
            const res = await fetch('/api/samehadaku/download/batch/cancel', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-AniBase-Action-Token': token,
                    'X-Action-Token': token,
                },
                body: JSON.stringify({
                    batch_id: batchId,
                    action_token: token,
                })
            });
            const data = await res.json();
            if (data.ok) {
                pollDownloadStatus();
            }
        } catch (err) {
            console.error('Failed to cancel batch:', err);
        }
    };

    // Fungsi helper untuk memperbarui badge episode di DOM jika episode selesai diunduh
    function updateEpisodeBadgeInDom(epNum) {
        if (!epNum) return;
        const targetNum = String(epNum).trim();
        const epItems = document.querySelectorAll('.samehadaku-ep-item');
        epItems.forEach(item => {
            const badgeNum = item.querySelector('.samehadaku-ep-badge-num');
            if (badgeNum && badgeNum.textContent.replace(/\D/g, '') === targetNum) {
                const titleRow = item.querySelector('.samehadaku-ep-title-row');
                if (titleRow) {
                    const missingBadge = titleRow.querySelector('.samehadaku-ep-badge-missing');
                    if (missingBadge) missingBadge.remove();

                    if (!titleRow.querySelector('.samehadaku-ep-badge-local')) {
                        const badge = document.createElement('span');
                        badge.className = 'samehadaku-ep-badge-local';
                        badge.title = 'Already in your local library';
                        badge.textContent = '✓ Di Library';
                        titleRow.appendChild(badge);
                    }
                }
                const cbWrap = item.querySelector('.samehadaku-batch-checkbox-wrap');
                if (cbWrap) cbWrap.remove();
                item.classList.remove('is-missing');
            }
        });
    }

    // Polling status unduhan individu dan batch
    let hasActiveBackgroundDownloads = false;
    let topbarDlSuccessTimer = null;
    const seenCompletedTaskIds = new Set();
    let initialTaskSyncDone = false;

    function ensureTopbarDownloadVisuals() {
        const btns = document.querySelectorAll('#anibaseTopbar [data-samehadaku-trigger]');
        btns.forEach(btn => {
            if (btn.dataset.dlVisualsInit === '1') return;
            btn.dataset.dlVisualsInit = '1';
            btn.dataset.defaultTitle = btn.getAttribute('title') || 'Download Anime';
            btn.insertAdjacentHTML('beforeend', `
                <svg class="topbar-dl-ring" viewBox="0 0 32 32" aria-hidden="true">
                    <circle class="topbar-dl-ring-track" cx="16" cy="16" r="13"></circle>
                    <circle class="topbar-dl-ring-arc" cx="16" cy="16" r="13"></circle>
                </svg>
                <svg class="topbar-dl-check" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                    <path d="M5 13l4 4L19 7"></path>
                </svg>
            `);
        });
        return btns;
    }

    function updateTopbarDownloadIndicator(tasks, batches) {
        const btns = ensureTopbarDownloadVisuals();
        if (!btns.length) return;

        const activeTasks = (tasks || []).filter(t => t.status === 'downloading' || t.status === 'queued' || t.status === 'pending');
        const activeBatches = (batches || []).filter(b => b.status === 'in_progress');
        const isDownloading = activeTasks.length > 0 || activeBatches.length > 0;

        let newlyCompleted = false;
        (tasks || []).forEach(t => {
            if (t.status === 'completed' && t.task_id) {
                if (!seenCompletedTaskIds.has(t.task_id)) {
                    seenCompletedTaskIds.add(t.task_id);
                    if (initialTaskSyncDone) newlyCompleted = true;
                }
            }
        });
        initialTaskSyncDone = true;

        const wasDownloading = hasActiveBackgroundDownloads;
        hasActiveBackgroundDownloads = isDownloading;

        if (isDownloading) {
            if (topbarDlSuccessTimer) {
                clearTimeout(topbarDlSuccessTimer);
                topbarDlSuccessTimer = null;
            }
            const downloadingTasks = activeTasks.filter(t => t.status === 'downloading');
            let sumPct = 0;
            let knownCount = 0;
            downloadingTasks.forEach(t => {
                if (t.total_bytes > 0) {
                    sumPct += Math.min(100, (t.downloaded_bytes / t.total_bytes) * 100);
                    knownCount += 1;
                } else if (typeof t.percent === 'number' && t.percent > 0) {
                    sumPct += Math.min(100, t.percent);
                    knownCount += 1;
                }
            });
            const avgPct = knownCount > 0 ? Math.round(sumPct / knownCount) : 0;
            const indeterminate = knownCount === 0;
            const ringCircumference = 81.68;
            const offset = ringCircumference * (1 - Math.max(4, avgPct) / 100);

            btns.forEach(btn => {
                btn.classList.remove('is-download-done');
                btn.classList.add('is-downloading');
                btn.classList.toggle('is-indeterminate', indeterminate);
                btn.style.setProperty('--dl-offset', offset.toFixed(2));
                btn.title = indeterminate
                    ? `Downloading (${activeTasks.length || 1} active)...`
                    : `Downloading ${avgPct}% (${activeTasks.length} active)`;
            });
        } else if (newlyCompleted || (wasDownloading && !isDownloading)) {
            btns.forEach(btn => {
                btn.classList.remove('is-downloading', 'is-indeterminate');
                btn.classList.add('is-download-done');
                btn.style.removeProperty('--dl-offset');
                btn.title = 'Download complete';
            });
            if (topbarDlSuccessTimer) clearTimeout(topbarDlSuccessTimer);
            topbarDlSuccessTimer = setTimeout(() => {
                btns.forEach(btn => {
                    btn.classList.remove('is-download-done');
                    btn.title = btn.dataset.defaultTitle || 'Download Anime';
                });
                topbarDlSuccessTimer = null;
            }, 4500);
        } else {
            btns.forEach(btn => {
                if (!btn.classList.contains('is-download-done')) {
                    btn.classList.remove('is-downloading', 'is-indeterminate');
                    btn.style.removeProperty('--dl-offset');
                    btn.title = btn.dataset.defaultTitle || 'Download Anime';
                }
            });
        }
    }

    async function pollDownloadStatus() {
        try {
            const [tasksRes, batchRes] = await Promise.all([
                fetch('/api/samehadaku/download/status'),
                fetch('/api/samehadaku/download/batch/status')
            ]);
            const tasksData = await tasksRes.json();
            const batchData = await batchRes.json();

            const tasks = tasksData.ok ? (tasksData.tasks || []) : [];
            const batches = batchData.ok ? (batchData.batches || (batchData.batch ? [batchData.batch] : [])) : [];
            const queueInfo = tasksData.ok ? tasksData.queue_info : null;

            renderDownloadTasks(tasks, batches, queueInfo);
            updateTopbarDownloadIndicator(tasks, batches);

            // Jika ada unduhan yang selesai, tandai episode sebagai ada di library
            tasks.forEach(t => {
                if (t.status === 'completed' && t.episode) {
                    const epStr = String(t.episode).trim();
                    if (!localEpisodeNumbers.has(epStr)) {
                        localEpisodeNumbers.add(epStr);
                        updateEpisodeBadgeInDom(epStr);
                    }
                }
            });

            // Hentikan polling otomatis jika modal tertutup dan tidak ada unduhan aktif
            const modalEl = document.getElementById('samehadakuModal');
            const modalOpen = Boolean(modalEl && !modalEl.hidden);
            if (!hasActiveBackgroundDownloads && !modalOpen && pollTimer) {
                stopStatusPolling();
            }
        } catch (err) {
            // Abaikan error polling transien
        }
    }

    function startStatusPolling() {
        if (pollTimer) return;
        pollDownloadStatus();
        pollTimer = setInterval(pollDownloadStatus, 1500);
    }

    function stopStatusPolling() {
        if (pollTimer) {
            clearInterval(pollTimer);
            pollTimer = null;
        }
    }

    // Render daftar tugas unduhan dan antrean batch di drawer bawah
    function renderDownloadTasks(tasks, batches = [], queueInfo = null) {
        const tray = document.getElementById('samehadakuTray');
        const container = document.getElementById('samehadakuTasksList');
        if (!tray || !container) return;

        if (tasks.length === 0 && batches.length === 0) {
            tray.hidden = true;
            return;
        }

        tray.hidden = false;

        // Perbarui kontrol kuota paralel dan indikator antrean
        if (queueInfo) {
            const queueDd = document.getElementById('samehadakuQueueLimitDd');
            if (queueDd && !queueDd.classList.contains('is-open') && queueInfo.max_concurrent) {
                setCustomDropdownValue(queueDd, String(queueInfo.max_concurrent));
            }
            const indicator = document.getElementById('samehadakuQueueIndicator');
            if (indicator) {
                if (queueInfo.queued_count > 0 || queueInfo.paused_count > 0) {
                    indicator.textContent = `${queueInfo.active_count}/${queueInfo.max_concurrent} active · ${queueInfo.queued_count} queued${queueInfo.paused_count > 0 ? ` · ${queueInfo.paused_count} paused` : ''}`;
                } else if (queueInfo.active_count > 0) {
                    indicator.textContent = `${queueInfo.active_count}/${queueInfo.max_concurrent} active`;
                } else {
                    indicator.textContent = '';
                }
            }
        }

        let html = '';

        // 1. Tampilkan kartu progress Batch jika ada
        const activeOrRecentBatches = batches.slice(0, 3);
        activeOrRecentBatches.forEach(b => {
            const batchPercent = b.total_episodes > 0 ? Math.min(100, Math.round((b.completed_count / b.total_episodes) * 100)) : 0;
            const isCompleted = b.status === 'completed';
            const isCancelled = b.status === 'cancelled';
            const isInProgress = b.status === 'in_progress';

            const safeBatchId = String(b.batch_id || '').replace(/[^a-zA-Z0-9_-]/g, '_');
            const safeBatchStatus = escapeHtml(b.status || '');
            let batchStatusText = '';
            if (isInProgress) {
                batchStatusText = `Processing <strong>Episode ${escapeHtml(b.current_episode || '?')}</strong>...`;
            } else if (isCompleted) {
                batchStatusText = `<span style="color:#4ade80; font-weight:600;">✓ Batch complete (${b.completed_count}/${b.total_episodes})</span>`;
            } else if (isCancelled) {
                batchStatusText = `<span style="color:var(--v2-muted, #94a3b8);">Batch cancelled</span>`;
            }

            html += `
                <div class="samehadaku-batch-tray-card ${safeBatchStatus}" id="batch-${safeBatchId}">
                    <div class="samehadaku-batch-tray-top">
                        <div class="samehadaku-batch-tray-title-wrap">
                            <span class="samehadaku-batch-tray-title">Batch: ${escapeHtml(b.anime_name)} · ${escapeHtml(b.preferred_quality)}</span>
                        </div>
                        <span class="samehadaku-batch-tray-counts">
                            ${b.completed_count}/${b.total_episodes} done ${b.failed_count > 0 ? `<span style="color:#f87171; font-size:11px;">(${b.failed_count} failed)</span>` : ''}
                        </span>
                    </div>
                    <div class="samehadaku-progress-bar-bg">
                        <div class="samehadaku-progress-bar-fill ${isCompleted ? 'completed' : (isCancelled ? 'error' : '')}" style="width: ${batchPercent}%;"></div>
                    </div>
                    <div class="samehadaku-batch-tray-bottom">
                        <span class="samehadaku-batch-tray-status">${batchStatusText}</span>
                        ${isInProgress ? `
                            <button type="button" class="samehadaku-batch-tray-cancel-btn" onclick="window.__cancelBatchDownload('${safeBatchId}')">Cancel batch</button>
                        ` : ''}
                    </div>
                </div>
            `;
        });

        // 2. Tampilkan tugas unduhan individu
        tasks.forEach(t => {
            const safeTaskId = String(t.task_id || '').replace(/[^a-zA-Z0-9_-]/g, '_');
            const percent = t.total_bytes > 0 ? Math.min(100, (t.downloaded_bytes / t.total_bytes * 100)).toFixed(1) : (t.percent || 0);
            const statusClass = t.status === 'completed' ? 'completed' : (t.status === 'error' || t.status === 'cancelled' ? 'error' : (t.status === 'paused' ? 'paused' : ''));
            const speedText = t.status === 'downloading' ? formatSpeed(t.speed_bps) : '';
            const downloadedText = formatBytes(t.downloaded_bytes);
            const totalText = t.total_bytes > 0 ? formatBytes(t.total_bytes) : '?';
            const taskProvider = t.provider === 'lendrive' ? 'lendrive' : 'samehadaku';
            const providerBadgeHtml = `<span class="samehadaku-task-provider-badge ${taskProvider}">${taskProvider === 'lendrive' ? 'Lendrive' : 'Samehadaku'}</span>`;

            let statusLabel = escapeHtml(t.status);
            let destInfo = '';
            let actionButtons = '';

            if (t.status === 'completed') {
                statusLabel = '<span style="color:#4ade80; font-weight:600;">Completed</span>';
                const folderName = t.dest_anime_folder || t.matched_anime;
                if (folderName) {
                    destInfo = ` &middot; Saved to <strong>${escapeHtml(folderName)}</strong>`;
                }
            } else if (t.status === 'downloading') {
                statusLabel = '<span style="color:var(--v2-accent-bright); font-weight:600;">Downloading</span>';
                if (t.is_resumed) {
                    statusLabel += ' <span class="samehadaku-task-badge-resumed" title="Resumed from previous bytes">Resumed</span>';
                }
                const folderName = t.dest_anime_folder || t.matched_anime;
                if (folderName) {
                    destInfo = ` &middot; Folder <em>${escapeHtml(folderName)}</em>`;
                }
                actionButtons = `
                    <button type="button" class="samehadaku-task-pause-btn" onclick="window.__pauseSamehadakuDownload('${safeTaskId}')" title="Pause download">Pause</button>
                    <button type="button" class="samehadaku-task-cancel-btn" onclick="window.__cancelSamehadakuDownload('${safeTaskId}')" title="Cancel download">Cancel</button>
                `;
            } else if (t.status === 'queued') {
                const pos = t.queue_position ? `#${escapeHtml(t.queue_position)}` : '';
                statusLabel = `<span style="color:#fbbf24; font-weight:600;">Queued ${pos}</span>`;
                actionButtons = `
                    <button type="button" class="samehadaku-task-cancel-btn" onclick="window.__cancelSamehadakuDownload('${safeTaskId}')" title="Remove from queue">Cancel</button>
                `;
            } else if (t.status === 'paused') {
                statusLabel = '<span style="color:#fb923c; font-weight:600;">Paused</span>';
                actionButtons = `
                    <button type="button" class="samehadaku-task-resume-btn" onclick="window.__resumeSamehadakuDownload('${safeTaskId}')" title="Resume download">Resume</button>
                    <button type="button" class="samehadaku-task-cancel-btn" onclick="window.__cancelSamehadakuDownload('${safeTaskId}')" title="Cancel download">Cancel</button>
                `;
            } else if (t.status === 'error') {
                statusLabel = '<span style="color:#f87171; font-weight:600;">Failed</span>';
                actionButtons = `
                    <button type="button" class="samehadaku-task-retry-btn" onclick="window.__resumeSamehadakuDownload('${safeTaskId}')" title="Retry from last byte">Retry</button>
                    <button type="button" class="samehadaku-task-cancel-btn" onclick="window.__cancelSamehadakuDownload('${safeTaskId}')" title="Remove from list">Remove</button>
                `;
            } else if (t.status === 'cancelled') {
                statusLabel = '<span style="color:var(--v2-muted, #94a3b8);">Cancelled</span>';
            }

            const safeFilename = escapeHtml(t.filename || '');
            html += `
                <div class="samehadaku-task-item" id="task-${safeTaskId}">
                    <div class="samehadaku-task-top">
                        <span class="samehadaku-task-filename" title="${safeFilename}">${providerBadgeHtml}${safeFilename}</span>
                        <span class="samehadaku-task-stats">${downloadedText} / ${totalText} (${percent}%) ${speedText ? `&bull; ${speedText}` : ''}</span>
                    </div>
                    <div class="samehadaku-progress-bar-bg">
                        <div class="samehadaku-progress-bar-fill ${statusClass}" style="width: ${percent}%;"></div>
                    </div>
                    <div class="samehadaku-task-bottom">
                        <span>Status: ${statusLabel}${destInfo} ${t.error ? ` - <span style="color:#ef4444;">${escapeHtml(t.error)}</span>` : ''}</span>
                        <div class="samehadaku-task-actions">
                            ${actionButtons}
                        </div>
                    </div>
                </div>
            `;
        });

        container.innerHTML = html;
    }

    // Jeda unduhan (Pause)
    window.__pauseSamehadakuDownload = async function (taskId) {
        const token = getActionToken();
        try {
            await fetch('/api/samehadaku/download/pause', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-AniBase-Action-Token': token,
                    'X-Action-Token': token,
                },
                body: JSON.stringify({
                    task_id: taskId,
                    action_token: token,
                })
            });
            pollDownloadStatus();
        } catch (err) {
            console.error('Failed to pause download:', err);
        }
    };

    // Lanjutkan / Coba Lagi unduhan (Resume / Retry)
    window.__resumeSamehadakuDownload = async function (taskId) {
        const token = getActionToken();
        try {
            await fetch('/api/samehadaku/download/resume', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-AniBase-Action-Token': token,
                    'X-Action-Token': token,
                },
                body: JSON.stringify({
                    task_id: taskId,
                    action_token: token,
                })
            });
            pollDownloadStatus();
        } catch (err) {
            console.error('Failed to resume download:', err);
        }
    };

    // Ubah kuota download paralel
    window.__setDownloadQueueLimit = async function (limit) {
        const token = getActionToken();
        try {
            await fetch('/api/samehadaku/download/queue/settings', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-AniBase-Action-Token': token,
                    'X-Action-Token': token,
                },
                body: JSON.stringify({
                    max_concurrent: parseInt(limit, 10),
                    action_token: token,
                })
            });
            pollDownloadStatus();
        } catch (err) {
            console.error('Failed to set download queue limit:', err);
        }
    };

    // Batalkan unduhan
    window.__cancelSamehadakuDownload = async function (taskId) {
        const token = getActionToken();
        try {
            await fetch('/api/samehadaku/download/cancel', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-AniBase-Action-Token': token,
                    'X-Action-Token': token,
                },
                body: JSON.stringify({
                    task_id: taskId,
                    action_token: token,
                })
            });
            pollDownloadStatus();
        } catch (err) {
            console.error('Failed to cancel download:', err);
        }
    };

    // Bersihkan tugas unduhan yang selesai
    async function clearCompletedTasks() {
        const token = getActionToken();
        try {
            await fetch('/api/samehadaku/download/clear', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-AniBase-Action-Token': token,
                    'X-Action-Token': token,
                },
                body: JSON.stringify({
                    action_token: token,
                })
            });
            pollDownloadStatus();
        } catch (err) {
            console.error('Failed to clear completed tasks:', err);
        }
    }

    // Pencarian serial dari kartu Ongoing Tracker
    window.__searchFromTracker = function (encodedTitle) {
        const title = decodeURIComponent(encodedTitle);
        const searchInput = document.getElementById('samehadakuSearchInput');
        if (searchInput) searchInput.value = title;
        triggerSearch(title);
    };

    // Tracking notification ID yang sudah dimunculkan dalam sesi ini
    const shownToastNotificationIds = new Set();

    // Tampilkan Floating Glassmorphism Toast saat ada episode baru rilis
    function showOngoingEpisodeToast(notif) {
        if (!notif || !notif.id) return;
        if (shownToastNotificationIds.has(notif.id)) return;
        shownToastNotificationIds.add(notif.id);

        let toast = document.getElementById('samehadakuOngoingToast');
        if (!toast) {
            toast = document.createElement('div');
            toast.id = 'samehadakuOngoingToast';
            toast.className = 'samehadaku-ongoing-toast';
            document.body.appendChild(toast);
        }

        const thumb = sanitizeHttpUrl(notif.thumbnail, '/static/arcana.jpg');
        const safeThumb = escapeHtml(thumb);
        const safeTitle = escapeHtml(notif.anime_name || 'Ongoing Anime');
        const safeEp = escapeHtml(`Episode ${notif.episode_number} now available`);
        const normRel = window.AniBaseFormatRelativeTime ? window.AniBaseFormatRelativeTime(notif.released_on) : (notif.released_on || '');
        const safeMeta = escapeHtml(normRel ? `Samehadaku · ${normRel}` : 'Available on Samehadaku');

        toast.innerHTML = `
            <div class="samehadaku-toast-header">
                <span class="samehadaku-toast-badge">New Episode</span>
                <button type="button" class="samehadaku-toast-close" id="btnCloseOngoingToast" aria-label="Close">&times;</button>
            </div>
            <div class="samehadaku-toast-body">
                <img src="${safeThumb}" class="samehadaku-toast-thumb" alt="" onerror="this.onerror=null;this.src='/static/arcana.jpg'">
                <div class="samehadaku-toast-info">
                    <div class="samehadaku-toast-title" title="${safeTitle}">${safeTitle}</div>
                    <div class="samehadaku-toast-ep">${safeEp}</div>
                    <div class="samehadaku-toast-meta">${safeMeta}</div>
                </div>
            </div>
            <div class="samehadaku-toast-footer">
                <button type="button" class="samehadaku-toast-btn-dl" id="btnDlOngoingToast">
                    <span>Download Now</span>
                </button>
                <button type="button" class="samehadaku-toast-btn-view" id="btnViewOngoingToast">
                    Open Series
                </button>
            </div>
        `;

        // Tampilkan toast
        requestAnimationFrame(() => {
            toast.classList.add('show');
        });

        let hideTimer = setTimeout(() => {
            toast.classList.remove('show');
        }, 12000);

        const closeBtn = toast.querySelector('#btnCloseOngoingToast');
        if (closeBtn) {
            closeBtn.onclick = () => {
                clearTimeout(hideTimer);
                toast.classList.remove('show');
                const token = getActionToken();
                fetch('/api/ongoing-tracker/notifications/read', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json', 'X-AniBase-Action-Token': token },
                    body: JSON.stringify({ id: notif.id, action_token: token })
                }).catch(() => {});
            };
        }

        const dlBtn = toast.querySelector('#btnDlOngoingToast');
        if (dlBtn) {
            dlBtn.onclick = () => {
                clearTimeout(hideTimer);
                toast.classList.remove('show');
                window.__startOngoingQuickDownload(notif.anime_name, notif.episode_url, notif.episode_number);
            };
        }

        const viewBtn = toast.querySelector('#btnViewOngoingToast');
        if (viewBtn) {
            viewBtn.onclick = () => {
                clearTimeout(hideTimer);
                toast.classList.remove('show');
                openSamehadakuModal(notif.anime_name);
            };
        }
    }

    // 1-Klik Unduh Langsung Episode Baru
    window.__startOngoingQuickDownload = async function (encodedAnimeName, encodedEpUrl, epNum) {
        const animeName = decodeURIComponent(encodedAnimeName);
        const epUrl = decodeURIComponent(encodedEpUrl || '');
        const token = getActionToken();

        // Pastikan tray terlihat
        const tray = document.getElementById('samehadakuTray');
        if (tray) tray.hidden = false;

        try {
            const res = await fetch('/api/ongoing-tracker/quick-download', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-AniBase-Action-Token': token,
                    'X-Action-Token': token,
                },
                body: JSON.stringify({
                    anime_name: animeName,
                    episode_url: epUrl,
                    quality: '1080p',
                    format: 'MKV',
                    action_token: token,
                })
            });
            const data = await res.json();
            if (data && data.ok) {
                startStatusPolling();
                pollDownloadStatus();
                if (lastActiveView === 'tracker') {
                    loadOngoingTrackerView();
                }
            } else {
                openSamehadakuModal(animeName);
            }
        } catch (err) {
            console.error('Failed quick download:', err);
            openSamehadakuModal(animeName);
        }
    };

    // Hapus anime dari Ongoing Tracker
    window.__removeOngoingTracker = async function (encodedAnimeName) {
        const animeName = decodeURIComponent(encodedAnimeName);
        if (!confirm(`Remove "${animeName}" from Ongoing Tracker?`)) {
            return;
        }
        const token = getActionToken();
        try {
            const res = await fetch('/api/ongoing-tracker/delete', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-AniBase-Action-Token': token,
                    'X-Action-Token': token,
                },
                body: JSON.stringify({ anime_name: animeName, action_token: token })
            });
            const data = await res.json();
            if (data && data.ok) {
                loadOngoingTrackerView();
            } else {
                alert(data.error || 'Failed to remove anime from tracker');
            }
        } catch (err) {
            console.error('Failed to remove ongoing tracker item:', err);
            alert('An error occurred while removing anime');
        }
    };

    // Pemeriksaan manual rilisan episode baru untuk modal tracker
    window.__checkOngoingReleases = async function () {
        const btn = document.getElementById('btnModalTrackerCheck');
        if (btn) btn.classList.add('loading');
        const token = getActionToken();

        try {
            const res = await fetch('/api/ongoing-tracker/check', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-AniBase-Action-Token': token,
                    'X-Action-Token': token,
                },
                body: JSON.stringify({ deep: false, action_token: token })
            });
            const data = await res.json();
            if (data && data.ok) {
                if (data.new_alerts && data.new_alerts.length > 0) {
                    showOngoingEpisodeToast(data.new_alerts[0]);
                }
                loadOngoingTrackerView();
            }
        } catch (err) {
            console.error('Check ongoing error:', err);
        } finally {
            if (btn) btn.classList.remove('loading');
        }
    };

    // Pengecekan notifikasi episode baru yang belum dibaca (untuk popup toast)
    async function checkUnreadEpisodeToasts() {
        try {
            const res = await fetch('/api/ongoing-tracker/notifications?unread_only=true&limit=1');
            const data = await res.json();
            if (data && data.ok && data.notifications && data.notifications.length > 0) {
                const notif = data.notifications[0];
                if (!notif.is_downloaded && !shownToastNotificationIds.has(notif.id)) {
                    showOngoingEpisodeToast(notif);
                }
            }
        } catch (e) {
            // silent
        }
    }

    // Inisialisasi tombol toggle pantau ongoing pada halaman detail anime
    function initDetailTrackButtons() {
        document.querySelectorAll('[data-ongoing-tracker-toggle]').forEach(btn => {
            const animeName = btn.getAttribute('data-anime-name') || '';
            if (!animeName) return;

            // Periksa status pemantauan saat ini
            fetch('/api/ongoing-tracker/list')
                .then(r => r.json())
                .then(d => {
                    if (d && d.ok && Array.isArray(d.tracked_anime)) {
                        const isTracked = d.tracked_anime.some(item =>
                            item.anime_name.toLowerCase() === animeName.toLowerCase() && item.is_tracked
                        );
                        if (isTracked) {
                            btn.classList.add('is-tracked');
                            const label = btn.querySelector('.track-label');
                            if (label) label.textContent = '✓ Tracking';
                            btn.title = 'Actively tracked. Click to stop tracking.';
                        }
                    }
                })
                .catch(() => {});

            btn.addEventListener('click', async (e) => {
                e.preventDefault();
                const currentlyTracked = btn.classList.contains('is-tracked');
                const nextState = !currentlyTracked;
                const token = getActionToken();

                try {
                    const res = await fetch('/api/ongoing-tracker/toggle', {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json',
                            'X-AniBase-Action-Token': token,
                            'X-Action-Token': token,
                        },
                        body: JSON.stringify({
                            anime_name: animeName,
                            is_tracked: nextState,
                            action_token: token,
                        })
                    });
                    const data = await res.json();
                    if (data && data.ok) {
                        if (nextState) {
                            btn.classList.add('is-tracked');
                            const label = btn.querySelector('.track-label');
                            if (label) label.textContent = '✓ Tracking';
                            btn.title = 'Actively tracked. Click to stop tracking.';
                        } else {
                            btn.classList.remove('is-tracked');
                            const label = btn.querySelector('.track-label');
                            if (label) label.textContent = 'Track Ongoing';
                            btn.title = 'Track new episode releases on Samehadaku.';
                        }
                    }
                } catch (err) {
                    console.error('Failed to toggle tracking:', err);
                }
            });
        });
    }

    // Expose ke global window
    window.openSamehadakuModal = openSamehadakuModal;
    window.closeSamehadakuModal = closeSamehadakuModal;
    window.showOngoingEpisodeToast = showOngoingEpisodeToast;

    // Pasang handler shortcut keyboard (Esc untuk menutup)
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
            const modal = document.getElementById('samehadakuModal');
            if (modal && !modal.hidden) {
                closeSamehadakuModal();
            }
        }
    });

    // Pasang trigger otomatis jika tombol [data-samehadaku-trigger] ada di halaman
    document.addEventListener('DOMContentLoaded', () => {
        document.querySelectorAll('[data-samehadaku-trigger]').forEach(btn => {
            btn.addEventListener('click', (e) => {
                e.preventDefault();
                const animeName = btn.getAttribute('data-anime-title') || btn.getAttribute('data-anime-name') || '';
                const query = btn.getAttribute('data-search-query') || btn.getAttribute('data-query') || animeName;
                const provider = btn.getAttribute('data-provider') || 'samehadaku';
                openSamehadakuModal(animeName, query, provider);
            });
        });

        initDetailTrackButtons();
        ensureTopbarDownloadVisuals();

        // Cek sekali saat halaman dibuka: jika ada unduhan berjalan di background, nyalakan animasi ring topbar
        pollDownloadStatus().then(() => {
            if (hasActiveBackgroundDownloads) {
                startStatusPolling();
            }
        });

        // Jalankan pengecekan toast setelah delay singkat, pause saat tab/window hidden
        setTimeout(() => {
            if (!document.hidden) checkUnreadEpisodeToasts();
        }, 2500);
        setInterval(() => {
            if (!document.hidden) checkUnreadEpisodeToasts();
        }, 60000);
        document.addEventListener('visibilitychange', () => {
            if (!document.hidden) checkUnreadEpisodeToasts();
        });
    });
})();
