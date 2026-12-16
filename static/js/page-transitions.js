/* Native cross-document transitions and a transform-only curtain fallback. */
(function () {
    'use strict';

    const STORAGE_KEY = 'anibase_v2_nav';
    const MAX_AGE_MS = 4000;
    const HERO_DECODE_CAP_MS = 120;
    const LEAVE_SAFETY_MS = 170; // CSS cover runs for 110 ms.
    const ENTER_CLEANUP_MS = 250; // CSS reveal runs for 190 ms.
    const NAVIGATION_RECOVERY_MS = 1500;

    const root = document.documentElement;
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
    const supportsNative = 'onpagereveal' in window && 'onpageswap' in window &&
        'CSSViewTransitionRule' in window;
    let cleanup = null;
    let nativeTransition = null;
    let pendingDestination = null;
    let leaving = false;
    let outgoingIntent = null;

    function clearVisualState() {
        const wasActive = window.__ANIBASE_VT_ACTIVE;
        cleanup?.();
        cleanup = null;
        nativeTransition = null;
        pendingDestination = null;
        leaving = false;
        root.classList.remove('v2-curtain-leaving', 'v2-curtain-prep', 'v2-curtain-enter',
            'v2-curtain-forward', 'v2-curtain-back');
        delete root.dataset.navDir;
        window.__ANIBASE_VT_ACTIVE = false;
        if (wasActive) window.dispatchEvent(new CustomEvent('anibase:vt-finish'));
    }

    function routeDepth(path) {
        if (path === '/') return 0;
        if (path.startsWith('/player/')) return 3;
        return /^\/(anime|movie|studio|seiyuu|external)\//.test(path) ? 2 : 1;
    }

    function direction(from, to, anchor) {
        if (anchor?.matches('.home-micro-back, .anime-topbar-back, .player-back, .player-home')) {
            return 'back';
        }
        return routeDepth(to.pathname) < routeDepth(from.pathname) ? 'back' : 'forward';
    }

    function currentURL() {
        return new URL(window.location.href);
    }

    function routeKey(url) {
        return url.pathname + url.search;
    }

    function readIntent() {
        try {
            return JSON.parse(sessionStorage.getItem(STORAGE_KEY));
        } catch (_) {
            return null;
        }
    }

    function removeIntent() {
        try {
            sessionStorage.removeItem(STORAGE_KEY);
        } catch (_) {}
    }

    function saveIntent(dir, from, to) {
        outgoingIntent = { dir, ts: Date.now(), from: routeKey(from), to: routeKey(to) };
        try {
            sessionStorage.setItem(STORAGE_KEY, JSON.stringify(outgoingIntent));
        } catch (_) {}
    }

    function discardOutgoingIntent() {
        const stored = readIntent();
        if (outgoingIntent && stored?.ts === outgoingIntent.ts && stored?.from === outgoingIntent.from &&
            stored?.to === outgoingIntent.to) removeIntent();
        outgoingIntent = null;
    }

    function incomingDirection() {
        const intent = readIntent();
        if (!intent) return null;
        if (!Number.isFinite(intent.ts) || Date.now() - intent.ts > MAX_AGE_MS ||
            intent.to !== routeKey(currentURL())) {
            removeIntent();
            return null;
        }
        return intent.dir === 'back' ? 'back' : 'forward';
    }

    function eligibleLink(anchor) {
        if (!anchor || !anchor.getAttribute('href') || anchor.hasAttribute('download')) return null;
        if (anchor.target && anchor.target.toLowerCase() !== '_self') return null;
        if (anchor.matches('#prevEpisodeLink, #nextEpisodeLink, #miniPlayerBrowseBtn, ' +
            '.episode-item, .player-episode-card, [data-player-nav]')) return null;
        let url;
        try {
            url = new URL(anchor.href, window.location.href);
        } catch (_) {
            return null;
        }
        if (url.origin !== window.location.origin || !/^https?:$/.test(url.protocol)) return null;
        if (routeKey(url) === routeKey(currentURL())) return null;
        if (/^\/(api\/|stream\/|static\/|mal\/(login|logout|callback)(\/|$))/.test(url.pathname)) return null;
        return url;
    }

    function afterCurtain(curtain, timeout, callback) {
        const timer = setTimeout(callback, timeout);
        function onEnd(event) {
            if (event.target === curtain && !event.pseudoElement) callback();
        }
        curtain.addEventListener('animationend', onEnd);
        return function () {
            clearTimeout(timer);
            curtain.removeEventListener('animationend', onEnd);
        };
    }

    function waitForLeadMedia(ready) {
        const img = document.querySelector('img[fetchpriority="high"]');
        let canceled = false;
        const timer = setTimeout(finish, HERO_DECODE_CAP_MS);
        function cancel() {
            canceled = true;
            clearTimeout(timer);
            img?.removeEventListener('load', finish);
            img?.removeEventListener('error', finish);
        }
        function finish() {
            if (canceled) return;
            cancel();
            ready();
        }
        if (!img || (img.complete && (!img.naturalWidth || !img.decode))) {
            queueMicrotask(finish);
        } else if (img.complete) {
            img.decode().then(finish, finish);
        } else {
            img.addEventListener('load', finish);
            img.addEventListener('error', finish);
        }
        return cancel;
    }

    function revealFallback(dir) {
        const curtain = document.querySelector('.v2-cinema-curtain');
        if (reducedMotion.matches || !curtain) {
            clearVisualState();
            return;
        }
        root.dataset.navDir = dir;
        root.classList.add('v2-curtain-prep', 'v2-curtain-' + dir);
        window.__ANIBASE_VT_ACTIVE = true;
        cleanup = waitForLeadMedia(() => {
            const frame = requestAnimationFrame(() => {
                root.classList.replace('v2-curtain-prep', 'v2-curtain-enter');
                cleanup = afterCurtain(curtain, ENTER_CLEANUP_MS, clearVisualState);
            });
            cleanup = () => cancelAnimationFrame(frame);
        });
    }

    function leaveFallback(url, dir) {
        const curtain = document.querySelector('.v2-cinema-curtain');
        if (!curtain) {
            discardOutgoingIntent();
            window.location.assign(url.href);
            return;
        }
        clearVisualState();
        root.dataset.navDir = dir;
        leaving = true;
        pendingDestination = url.href;
        root.classList.add('v2-curtain-leaving', 'v2-curtain-' + dir);
        function leave() {
            cleanup?.();
            pendingDestination = null;
            const recovery = setTimeout(() => {
                discardOutgoingIntent();
                clearVisualState();
            }, NAVIGATION_RECOVERY_MS);
            cleanup = () => clearTimeout(recovery);
            window.location.assign(url.href);
        }
        cleanup = afterCurtain(curtain, LEAVE_SAFETY_MS, leave);
    }

    function activationDirection(activation, defaultDirection) {
        if (!activation?.from || !activation.entry) return defaultDirection;
        if (activation.navigationType === 'traverse') {
            return activation.entry.index < activation.from.index ? 'back' : 'forward';
        }
        return defaultDirection || direction(new URL(activation.from.url), new URL(activation.entry.url));
    }

    if (supportsNative) {
        window.addEventListener('pageswap', (event) => {
            const activation = event.activation;
            if (!event.viewTransition || !activation?.from || !activation.entry || reducedMotion.matches) return;
            const from = new URL(activation.from.url);
            const to = new URL(activation.entry.url);
            const tagged = outgoingIntent?.to === routeKey(to) &&
                Date.now() - outgoingIntent.ts <= MAX_AGE_MS ? outgoingIntent.dir : null;
            const dir = activationDirection(activation, tagged);
            root.dataset.navDir = dir;
            saveIntent(dir, from, to);
        });
        window.addEventListener('pagereveal', (event) => {
            const intent = incomingDirection();
            removeIntent();
            const transition = event.viewTransition;
            const activation = window.navigation?.activation;
            if (reducedMotion.matches) {
                transition?.skipTransition();
                clearVisualState();
            } else if (transition) {
                clearVisualState();
                root.dataset.navDir = activationDirection(activation, intent) || 'forward';
                nativeTransition = transition;
                window.__ANIBASE_VT_ACTIVE = true;
                const finish = () => {
                    if (nativeTransition === transition) clearVisualState();
                };
                transition.finished.then(finish, finish);
            } else if (intent && activation?.navigationType !== 'traverse') {
                revealFallback(intent);
            } else {
                clearVisualState();
            }
        });
    } else {
        const intent = incomingDirection();
        removeIntent();
        if (intent && !reducedMotion.matches && !document.prerendering) {
            root.dataset.navDir = intent;
            root.classList.add('v2-curtain-prep', 'v2-curtain-' + intent);
            window.__ANIBASE_VT_ACTIVE = true;
            const ready = () => revealFallback(intent);
            document.addEventListener('DOMContentLoaded', ready, { once: true });
            cleanup = () => document.removeEventListener('DOMContentLoaded', ready);
        }
    }

    document.addEventListener('click', (event) => {
        if (event.defaultPrevented || reducedMotion.matches || event.button !== 0 ||
            event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
        const anchor = event.target.closest?.('a[href]');
        const url = eligibleLink(anchor);
        if (!url) return;
        if (!supportsNative) event.preventDefault();
        if (leaving) return;
        const from = currentURL();
        const dir = direction(from, url, anchor);
        saveIntent(dir, from, url);
        if (!supportsNative) leaveFallback(url, dir);
    });

    window.AniBaseNavigate = function (href, opts) {
        if (!href || leaving) return;
        let url;
        try {
            url = new URL(href, window.location.href);
        } catch (_) {
            return;
        }
        const from = currentURL();
        if (reducedMotion.matches || url.origin !== from.origin || routeKey(url) === routeKey(from)) {
            window.location.assign(url.href);
            return;
        }
        const dir = opts?.dir === 'back' || opts?.dir === 'forward' ? opts.dir : direction(from, url);
        saveIntent(dir, from, url);
        if (supportsNative) window.location.assign(url.href);
        else leaveFallback(url, dir);
    };

    function onMotionChange() {
        if (!reducedMotion.matches) return;
        const destination = pendingDestination;
        discardOutgoingIntent();
        nativeTransition?.skipTransition();
        clearVisualState();
        if (destination) window.location.assign(destination);
    }
    if (reducedMotion.addEventListener) reducedMotion.addEventListener('change', onMotionChange);
    else reducedMotion.addListener?.(onMotionChange);
    window.addEventListener('pagehide', clearVisualState);
    window.addEventListener('pageshow', (event) => {
        if (event.persisted) {
            discardOutgoingIntent();
            clearVisualState();
        }
    });
})();
