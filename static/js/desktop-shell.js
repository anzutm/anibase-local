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
        } else if (mode === 'mark-broken') {
            img.classList.add('is-broken');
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

    // Shared dark-glass v2 Toast, Confirm, and Copy Fallback UI (replaces native alert/confirm/prompt)
    const TOAST_ICONS = {
        info: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="16" x2="12" y2="12"></line><line x1="12" y1="8" x2="12.01" y2="8"></line></svg>',
        success: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="20 6 9 17 4 12"></polyline></svg>',
        warning: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"></path><line x1="12" y1="9" x2="12" y2="13"></line><line x1="12" y1="17" x2="12.01" y2="17"></line></svg>',
        error: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"></circle><line x1="15" y1="9" x2="9" y2="15"></line><line x1="9" y1="9" x2="15" y2="15"></line></svg>',
    };

    function getToastStack() {
        let stack = document.getElementById('v2ToastStack');
        if (!stack) {
            stack = document.createElement('div');
            stack.id = 'v2ToastStack';
            stack.className = 'v2-toast-stack';
            stack.setAttribute('aria-live', 'polite');
            stack.setAttribute('aria-atomic', 'false');
            document.body.appendChild(stack);
        }
        return stack;
    }

    function showToast(message, options) {
        const opts = options && typeof options === 'object' ? options : {};
        const type = TOAST_ICONS[opts.type] ? opts.type : 'info';
        const duration = typeof opts.duration === 'number' ? opts.duration : (type === 'error' ? 5000 : 3600);
        const stack = getToastStack();

        const item = document.createElement('div');
        item.className = `v2-toast v2-toast--${type}`;
        item.setAttribute('role', type === 'error' ? 'alert' : 'status');

        const iconWrap = document.createElement('span');
        iconWrap.className = 'v2-toast-icon';
        iconWrap.innerHTML = TOAST_ICONS[type];

        const textWrap = document.createElement('span');
        textWrap.className = 'v2-toast-text';
        textWrap.textContent = String(message || '');

        const closeBtn = document.createElement('button');
        closeBtn.type = 'button';
        closeBtn.className = 'v2-toast-close';
        closeBtn.setAttribute('aria-label', 'Dismiss notification');
        closeBtn.innerHTML = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="18" y1="6" x2="6" y2="18"></line><line x1="6" y1="6" x2="18" y2="18"></line></svg>';

        item.appendChild(iconWrap);
        item.appendChild(textWrap);
        item.appendChild(closeBtn);
        stack.appendChild(item);

        let closed = false;
        let timer = null;
        function dismiss() {
            if (closed) return;
            closed = true;
            if (timer) clearTimeout(timer);
            item.classList.add('is-leaving');
            setTimeout(function () { item.remove(); }, 180);
        }
        closeBtn.addEventListener('click', dismiss);
        if (duration > 0) {
            timer = setTimeout(dismiss, duration);
        }
        return dismiss;
    }

    function showConfirm(message, options) {
        const opts = options && typeof options === 'object' ? options : {};
        const title = opts.title || 'Confirm Action';
        const confirmText = opts.confirmText || 'Confirm';
        const cancelText = opts.cancelText || 'Cancel';
        const danger = Boolean(opts.danger);

        return new Promise(function (resolve) {
            const previouslyFocused = document.activeElement instanceof HTMLElement ? document.activeElement : null;
            const host = document.createElement('div');
            host.className = 'v2-confirm-host';

            const backdrop = document.createElement('div');
            backdrop.className = 'v2-confirm-backdrop';
            backdrop.setAttribute('aria-hidden', 'true');

            const dialog = document.createElement('div');
            dialog.className = 'v2-confirm-dialog' + (danger ? ' is-danger' : '');
            dialog.setAttribute('role', 'dialog');
            dialog.setAttribute('aria-modal', 'true');
            dialog.setAttribute('aria-labelledby', 'v2ConfirmTitle');

            const head = document.createElement('div');
            head.className = 'v2-confirm-head';
            const heading = document.createElement('h3');
            heading.id = 'v2ConfirmTitle';
            heading.className = 'v2-confirm-title';
            heading.textContent = title;
            const closeBtn = document.createElement('button');
            closeBtn.type = 'button';
            closeBtn.className = 'v2-confirm-close';
            closeBtn.setAttribute('aria-label', 'Close dialog');
            closeBtn.innerHTML = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="18" y1="6" x2="6" y2="18"></line><line x1="6" y1="6" x2="18" y2="18"></line></svg>';
            head.appendChild(heading);
            head.appendChild(closeBtn);

            const body = document.createElement('p');
            body.className = 'v2-confirm-message';
            body.textContent = String(message || '');

            const actions = document.createElement('div');
            actions.className = 'v2-confirm-actions';
            const cancelBtn = document.createElement('button');
            cancelBtn.type = 'button';
            cancelBtn.className = 'v2-confirm-btn v2-confirm-btn--cancel';
            cancelBtn.textContent = cancelText;
            const okBtn = document.createElement('button');
            okBtn.type = 'button';
            okBtn.className = 'v2-confirm-btn ' + (danger ? 'v2-confirm-btn--danger' : 'v2-confirm-btn--primary');
            okBtn.textContent = confirmText;
            actions.appendChild(cancelBtn);
            actions.appendChild(okBtn);

            dialog.appendChild(head);
            dialog.appendChild(body);
            dialog.appendChild(actions);
            host.appendChild(backdrop);
            host.appendChild(dialog);
            document.body.appendChild(host);

            let settled = false;
            function finish(result) {
                if (settled) return;
                settled = true;
                document.removeEventListener('keydown', onKeyDown, true);
                host.remove();
                if (previouslyFocused && typeof previouslyFocused.focus === 'function') {
                    try { previouslyFocused.focus(); } catch (_) {}
                }
                resolve(result);
            }

            function onKeyDown(e) {
                if (e.key === 'Escape') {
                    e.preventDefault();
                    finish(false);
                }
            }

            backdrop.addEventListener('click', function () { finish(false); });
            closeBtn.addEventListener('click', function () { finish(false); });
            cancelBtn.addEventListener('click', function () { finish(false); });
            okBtn.addEventListener('click', function () { finish(true); });
            document.addEventListener('keydown', onKeyDown, true);
            (danger ? cancelBtn : okBtn).focus();
        });
    }

    function showCopyFallback(message, value) {
        return new Promise(function (resolve) {
            const host = document.createElement('div');
            host.className = 'v2-confirm-host';

            const backdrop = document.createElement('div');
            backdrop.className = 'v2-confirm-backdrop';
            backdrop.setAttribute('aria-hidden', 'true');

            const dialog = document.createElement('div');
            dialog.className = 'v2-confirm-dialog';
            dialog.setAttribute('role', 'dialog');
            dialog.setAttribute('aria-modal', 'true');

            const head = document.createElement('div');
            head.className = 'v2-confirm-head';
            const heading = document.createElement('h3');
            heading.className = 'v2-confirm-title';
            heading.textContent = String(message || 'Copy Link');
            const closeBtn = document.createElement('button');
            closeBtn.type = 'button';
            closeBtn.className = 'v2-confirm-close';
            closeBtn.setAttribute('aria-label', 'Close dialog');
            closeBtn.innerHTML = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="18" y1="6" x2="6" y2="18"></line><line x1="6" y1="6" x2="18" y2="18"></line></svg>';
            head.appendChild(heading);
            head.appendChild(closeBtn);

            const input = document.createElement('input');
            input.type = 'text';
            input.readOnly = true;
            input.className = 'v2-confirm-copy-input';
            input.value = String(value || '');

            const actions = document.createElement('div');
            actions.className = 'v2-confirm-actions';
            const doneBtn = document.createElement('button');
            doneBtn.type = 'button';
            doneBtn.className = 'v2-confirm-btn v2-confirm-btn--primary';
            doneBtn.textContent = 'Done';
            actions.appendChild(doneBtn);

            dialog.appendChild(head);
            dialog.appendChild(input);
            dialog.appendChild(actions);
            host.appendChild(backdrop);
            host.appendChild(dialog);
            document.body.appendChild(host);

            function finish() {
                document.removeEventListener('keydown', onKeyDown, true);
                host.remove();
                resolve();
            }
            function onKeyDown(e) {
                if (e.key === 'Escape' || e.key === 'Enter') {
                    e.preventDefault();
                    finish();
                }
            }
            backdrop.addEventListener('click', finish);
            closeBtn.addEventListener('click', finish);
            doneBtn.addEventListener('click', finish);
            document.addEventListener('keydown', onKeyDown, true);
            input.focus();
            input.select();
        });
    }

    window.AniBaseUI = {
        toast: showToast,
        confirm: showConfirm,
        copyFallback: showCopyFallback,
    };
})();
