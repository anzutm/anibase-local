// AniBase desktop shell hooks (pywebview only).
// The window uses the native OS titlebar. This file keeps the in-page behavior
// that needs the desktop bridge: external links, shortcuts, and fullscreen sync.
(function () {
    const ua = navigator.userAgent || '';
    const isLinuxWebKitGtk =
        /Linux/i.test(ua) &&
        /AppleWebKit\//i.test(ua) &&
        !/Chrome|Chromium|Edg|Firefox|Android|OPR/i.test(ua);
    if (isLinuxWebKitGtk) {
        document.documentElement.classList.add('is-webkitgtk-shell');
    }

    // Hydrate CSRF action token from <meta name="action-token"> without inline <script>
    if (!window.ANIBASE_ACTION_TOKEN) {
        const metaToken = document.querySelector('meta[name="action-token"]');
        if (metaToken && metaToken.content) {
            window.ANIBASE_ACTION_TOKEN = metaToken.content;
        }
    }

    // Shared delegated image fallback handler (replaces inline onerror="..." attributes)
    document.addEventListener('error', function (e) {
        const img = e.target;
        if (!(img instanceof HTMLImageElement)) return;
        const mode = img.dataset.imgFallback;
        if (!mode) return;
        if (mode === 'arcana') {
            if (img.dataset.fbDone === '1') return;
            img.dataset.fbDone = '1';
            img.classList.add('is-broken');
            img.src = '/static/img/arcana.jpg';
        } else if (mode === 'hide-show-next') {
            img.hidden = true;
            if (img.nextElementSibling) img.nextElementSibling.hidden = false;
        } else if (mode === 'movie-still') {
            if (!img.dataset.fbTried && img.dataset.fallbackSrc) {
                img.dataset.fbTried = '1';
                img.src = img.dataset.fallbackSrc;
            } else {
                const frame = img.closest('.movie-still-frame');
                if (frame) {
                    frame.classList.remove('is-loading');
                    frame.classList.add('is-broken');
                }
            }
        }
    }, true);

    // Shared delegated click helpers for Spotlight and page reload buttons
    document.addEventListener('click', function (e) {
        const target = e.target instanceof Element ? e.target : null;
        if (!target) return;
        if (target.closest('[data-open-spotlight]')) {
            if (window.AniBaseSpotlight && typeof window.AniBaseSpotlight.open === 'function') {
                window.AniBaseSpotlight.open();
            }
            return;
        }
        if (target.closest('[data-reload-page]')) {
            window.location.reload();
        }
    });

    function api() {
        return window.pywebview && window.pywebview.api ? window.pywebview.api : null;
    }

    function initDesktopShell() {
        // Suppress the default context menu on empty space (keep it on inputs and media)
        document.addEventListener('contextmenu', function (e) {
            const keep = e.target.closest('input, textarea, [contenteditable="true"], .plyr, video, audio');
            if (!keep) e.preventDefault();
        });

        // Open links to other hosts in the default browser
        document.addEventListener('click', function (e) {
            const link = e.target.closest('a[href]');
            if (!link) return;
            const href = link.getAttribute('href');
            if (!href || href.startsWith('#') || href.startsWith('javascript:')) return;
            try {
                const targetUrl = new URL(href, window.location.href);
                if (targetUrl.hostname !== '127.0.0.1' && targetUrl.hostname !== 'localhost') {
                    e.preventDefault();
                    const bridge = api();
                    if (bridge && bridge.open_external) {
                        bridge.open_external(targetUrl.href);
                    } else {
                        window.open(targetUrl.href, '_blank');
                    }
                }
            } catch (_) {}
        });

        // Shortcuts: Ctrl+W close or hide to tray, Ctrl+F search, F11 fullscreen, Esc leaves fullscreen
        window.addEventListener('keydown', function (e) {
            const bridge = api();
            if (e.ctrlKey || e.metaKey) {
                const key = e.key.toLowerCase();
                if (key === 'p') {
                    e.preventDefault();
                    return;
                }
                if (key === 'w') {
                    e.preventDefault();
                    if (bridge && bridge.close) bridge.close();
                    return;
                }
                if (key === 'f') {
                    const isInput = e.target && e.target.closest && e.target.closest('input, textarea, [contenteditable="true"]');
                    if (!isInput && window.AniBaseSpotlight && window.AniBaseSpotlight.open) {
                        e.preventDefault();
                        window.AniBaseSpotlight.open();
                    }
                    return;
                }
            }
            if (e.key === 'F11') {
                e.preventDefault();
                if (bridge && bridge.toggle_fullscreen) {
                    bridge.toggle_fullscreen();
                } else if (document.fullscreenElement) {
                    document.exitFullscreen().catch(function () {});
                } else {
                    document.documentElement.requestFullscreen().catch(function () {});
                }
                return;
            }
            if (e.key === 'Escape') {
                const spotlight = document.getElementById('spotlightOverlay');
                const spotlightOpen = spotlight && spotlight.classList.contains('is-open');
                const isFull = document.body.classList.contains('is-desktop-fullscreen') || Boolean(document.fullscreenElement);
                if (!spotlightOpen && isFull) {
                    e.preventDefault();
                    if (bridge && bridge.set_fullscreen) {
                        bridge.set_fullscreen(false);
                    } else if (document.fullscreenElement) {
                        document.exitFullscreen().catch(function () {});
                    }
                }
            }
        }, { capture: true });

        // Keep the fullscreen class and the native window in sync
        document.addEventListener('fullscreenchange', function () {
            const isFull = Boolean(document.fullscreenElement);
            document.body.classList.toggle('is-desktop-fullscreen', isFull);
            const bridge = api();
            if (bridge && bridge.set_fullscreen) bridge.set_fullscreen(isFull);
        });

        const bridge = api();
        if (bridge && bridge.get_state) {
            bridge.get_state().then(function (state) {
                if (state && state.fullscreen) {
                    document.body.classList.add('is-desktop-fullscreen');
                }
            }).catch(function () {});
        }
    }

    let initialized = false;
    function safeInit() {
        if (initialized || !window.pywebview) return;
        initialized = true;
        initDesktopShell();
    }

    if (window.pywebview && window.pywebview.api) {
        safeInit();
    } else {
        window.addEventListener('pywebviewready', safeInit);
        window.addEventListener('DOMContentLoaded', function () {
            setTimeout(safeInit, 100);
        });
    }
})();
