/* ==========================================================================
   AniBase Page Transitions — Opsi A: Cinema Curtain Wipe (Dual-Engine)
   1) Native Cross-Document View Transitions (Chromium 126+ / Safari 18.2+)
      with direction-aware upward/downward curtain wipe via pageswap/pagereveal.
   2) Universal Cross-Browser Curtain Wipe Fallback (Firefox, Zen, WebKitGTK
      desktop shell, older engines, or skipped VT) keeping #anibaseTopbar
      rock-solid fixed above .v2-cinema-curtain.
   ========================================================================== */
(function () {
    'use strict';

    var STORAGE_KEY = 'anibase_v2_nav';
    var MAX_AGE_MS = 4000;
    var LEAVE_SAFETY_MS = 280;
    var HERO_DECODE_CAP_MS = 120;
    var ENTER_CLEANUP_MS = 540;

    var root = document.documentElement;
    var prefersReduced = !!(
        window.matchMedia &&
        window.matchMedia('(prefers-reduced-motion: reduce)').matches
    );

    var supportsCrossDocVT =
        typeof window !== 'undefined' &&
        'onpagereveal' in window &&
        'onpageswap' in window &&
        typeof window.CSSViewTransitionRule !== 'undefined';

    var isLeaving = false;
    var cleanupTimer = null;

    function clearNavClasses() {
        if (cleanupTimer) {
            clearTimeout(cleanupTimer);
            cleanupTimer = null;
        }
        isLeaving = false;
        root.classList.remove(
            'v2-curtain-leaving',
            'v2-curtain-prep',
            'v2-curtain-enter',
            'v2-curtain-forward',
            'v2-curtain-back'
        );
    }

    function getRouteDepth(pathname) {
        var p = (pathname || '/').replace(/\/+$/, '') || '/';
        if (p === '/') return 0;
        if (
            p === '/movies' ||
            p === '/schedule' ||
            p === '/about' ||
            p === '/settings' ||
            p === '/profile' ||
            p === '/mal/profile'
        ) {
            return 1;
        }
        if (
            p.indexOf('/anime/') === 0 ||
            p.indexOf('/studio/') === 0 ||
            p.indexOf('/seiyuu/') === 0 ||
            p.indexOf('/external/') === 0
        ) {
            return 2;
        }
        if (p.indexOf('/player/') === 0) {
            return 3;
        }
        return 1;
    }

    function inferDirection(fromPath, toPath, anchor) {
        if (
            anchor &&
            anchor.classList &&
            (anchor.classList.contains('anime-topbar-back') ||
                anchor.classList.contains('player-back') ||
                anchor.classList.contains('player-home'))
        ) {
            return 'back';
        }
        var fromDepth = getRouteDepth(fromPath);
        var toDepth = getRouteDepth(toPath);
        if (toDepth < fromDepth) {
            return 'back';
        }
        return 'forward';
    }

    function saveIntent(dir, toPath) {
        try {
            sessionStorage.setItem(
                STORAGE_KEY,
                JSON.stringify({
                    dir: dir === 'back' ? 'back' : 'forward',
                    ts: Date.now(),
                    from: window.location.pathname,
                    to: toPath || ''
                })
            );
        } catch (_) {
            // Ignore private-mode storage failures
        }
    }

    function readAndConsumeIntent() {
        try {
            var raw = sessionStorage.getItem(STORAGE_KEY);
            if (!raw) return null;
            sessionStorage.removeItem(STORAGE_KEY);
            var parsed = JSON.parse(raw);
            if (!parsed || typeof parsed.ts !== 'number') return null;
            if (Date.now() - parsed.ts > MAX_AGE_MS) return null;
            return parsed;
        } catch (_) {
            return null;
        }
    }

    function isEligibleLink(anchor) {
        if (!anchor || anchor.tagName !== 'A') return false;
        var rawHref = anchor.getAttribute('href');
        if (!rawHref || rawHref.charAt(0) === '#') return false;
        if (anchor.hasAttribute('download')) return false;
        var target = (anchor.getAttribute('target') || '').trim().toLowerCase();
        if (target && target !== '_self') return false;

        var url;
        try {
            url = new URL(anchor.href, window.location.href);
        } catch (_) {
            return false;
        }

        if (url.origin !== window.location.origin) return false;
        if (url.protocol !== 'http:' && url.protocol !== 'https:') return false;

        if (url.pathname === window.location.pathname && url.search === window.location.search) {
            return false;
        }

        if (
            anchor.id === 'prevEpisodeLink' ||
            anchor.id === 'nextEpisodeLink' ||
            anchor.id === 'miniPlayerBrowseBtn' ||
            anchor.classList.contains('episode-item') ||
            anchor.classList.contains('player-episode-card')
        ) {
            return false;
        }

        var p = url.pathname;
        if (
            p.indexOf('/api/') === 0 ||
            p.indexOf('/stream/') === 0 ||
            p.indexOf('/mal/login') === 0 ||
            p.indexOf('/mal/logout') === 0 ||
            p.indexOf('/mal/callback') === 0 ||
            p.indexOf('/static/') === 0
        ) {
            return false;
        }

        return url;
    }

    function waitForLeadMedia() {
        return new Promise(function (resolve) {
            var settled = false;
            var done = function () {
                if (settled) return;
                settled = true;
                resolve();
            };
            var timer = setTimeout(done, HERO_DECODE_CAP_MS);
            var finish = function () {
                clearTimeout(timer);
                done();
            };

            var leadImg = document.querySelector('img[fetchpriority="high"]');
            if (!leadImg) {
                finish();
                return;
            }
            if (leadImg.complete && leadImg.naturalWidth > 0) {
                if (typeof leadImg.decode === 'function') {
                    leadImg.decode().then(finish, finish);
                } else {
                    finish();
                }
                return;
            }
            leadImg.addEventListener('load', finish, { once: true });
            leadImg.addEventListener('error', finish, { once: true });
        });
    }

    function triggerFallbackEnter(dir) {
        if (prefersReduced) {
            clearNavClasses();
            return;
        }
        var d = dir === 'back' ? 'back' : 'forward';
        root.dataset.navDir = d;
        window.__ANIBASE_VT_ACTIVE = true;

        if (!root.classList.contains('v2-curtain-prep')) {
            root.classList.add('v2-curtain-prep', 'v2-curtain-' + d);
        }

        var curtain = document.querySelector('.v2-cinema-curtain');

        waitForLeadMedia().then(function () {
            requestAnimationFrame(function () {
                requestAnimationFrame(function () {
                    root.classList.remove('v2-curtain-prep');
                    root.classList.add('v2-curtain-enter', 'v2-curtain-' + d);

                    var done = false;
                    function finish() {
                        if (done) return;
                        done = true;
                        if (curtain) {
                            curtain.removeEventListener('animationend', onEnd);
                        }
                        clearNavClasses();
                        window.__ANIBASE_VT_ACTIVE = false;
                        delete root.dataset.navDir;
                        window.dispatchEvent(new CustomEvent('anibase:vt-finish'));
                    }

                    function onEnd(ev) {
                        if (ev.target === curtain) {
                            finish();
                        }
                    }

                    if (curtain) {
                        curtain.addEventListener('animationend', onEnd);
                    }
                    cleanupTimer = setTimeout(finish, ENTER_CLEANUP_MS);
                });
            });
        });
    }

    /* ----------------------------------------------------------------------
       1) Native Cross-Document View Transitions Hooks (pageswap / pagereveal)
       ---------------------------------------------------------------------- */
    if (supportsCrossDocVT) {
        window.addEventListener('pageswap', function (event) {
            if (!event || !event.viewTransition || prefersReduced) return;
            var activation = event.activation;
            if (!activation || !activation.entry || !activation.from) return;

            var dir = root.dataset.navDir || 'forward';
            if (activation.navigationType === 'traverse') {
                var fromIdx = typeof activation.from.index === 'number' ? activation.from.index : 0;
                var toIdx = typeof activation.entry.index === 'number' ? activation.entry.index : 0;
                dir = toIdx < fromIdx ? 'back' : 'forward';
            } else {
                try {
                    var fromUrl = new URL(activation.from.url);
                    var toUrl = new URL(activation.entry.url);
                    if (!root.dataset.navDir) {
                        dir = inferDirection(fromUrl.pathname, toUrl.pathname, null);
                    }
                } catch (_) {}
            }
            root.dataset.navDir = dir;
            saveIntent(dir, '');
        });

        window.addEventListener('pagereveal', function (event) {
            var intent = readAndConsumeIntent();
            if (prefersReduced) {
                clearNavClasses();
                return;
            }

            if (event && event.viewTransition) {
                clearNavClasses();
                var dir = (intent && intent.dir) || root.dataset.navDir || 'forward';
                if (!intent && window.navigation && window.navigation.activation) {
                    var act = window.navigation.activation;
                    if (act.navigationType === 'traverse' && act.from && act.entry) {
                        dir = act.entry.index < act.from.index ? 'back' : 'forward';
                    }
                }
                root.dataset.navDir = dir;
                window.__ANIBASE_VT_ACTIVE = true;
                event.viewTransition.finished.finally(function () {
                    window.__ANIBASE_VT_ACTIVE = false;
                    delete root.dataset.navDir;
                    window.dispatchEvent(new CustomEvent('anibase:vt-finish'));
                });
            } else if (intent) {
                triggerFallbackEnter(intent.dir);
            } else {
                clearNavClasses();
            }
        });
    } else {
        /* ------------------------------------------------------------------
           2) Universal Cross-Browser Curtain Enter Choreography
           ------------------------------------------------------------------ */
        var initialDir = root.classList.contains('v2-curtain-back')
            ? 'back'
            : root.classList.contains('v2-curtain-forward')
              ? 'forward'
              : null;

        var pendingIntent = readAndConsumeIntent();
        var enterDir = initialDir || (pendingIntent && pendingIntent.dir);

        if (enterDir && !prefersReduced) {
            if (document.readyState === 'loading') {
                document.addEventListener(
                    'DOMContentLoaded',
                    function () {
                        triggerFallbackEnter(enterDir);
                    },
                    { once: true }
                );
            } else {
                triggerFallbackEnter(enterDir);
            }
        } else {
            clearNavClasses();
        }
    }

    /* ----------------------------------------------------------------------
       3) Click Interception — Direction Tagging (VT) & Curtain Wipe (Fallback)
       ---------------------------------------------------------------------- */
    document.addEventListener(
        'click',
        function (event) {
            if (prefersReduced || isLeaving) return;
            if (event.defaultPrevented) return;
            if (event.button !== 0) return;
            if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;

            var anchor = event.target && event.target.closest ? event.target.closest('a[href]') : null;
            var url = isEligibleLink(anchor);
            if (!url) return;

            var dir = inferDirection(window.location.pathname, url.pathname, anchor);
            root.dataset.navDir = dir;
            saveIntent(dir, url.pathname);

            if (supportsCrossDocVT) {
                return;
            }

            event.preventDefault();
            isLeaving = true;
            root.classList.add('v2-curtain-leaving', 'v2-curtain-' + dir);

            var curtain = document.querySelector('.v2-cinema-curtain');
            var navigated = false;
            var goNow = function () {
                if (navigated) return;
                navigated = true;
                if (curtain) {
                    curtain.removeEventListener('animationend', onCoverEnd);
                }
                window.location.assign(url.href);
            };
            var onCoverEnd = function (ev) {
                if (ev.target === curtain) {
                    // Wait 1 paint frame after curtain hits 0,0 so Gecko commits full solid #040607
                    requestAnimationFrame(goNow);
                }
            };
            if (curtain) {
                curtain.addEventListener('animationend', onCoverEnd);
            }
            setTimeout(goNow, LEAVE_SAFETY_MS);
        },
        false
    );

    function navigateWithTransition(href, opts) {
        if (!href) return;
        var url;
        try {
            url = new URL(href, window.location.href);
        } catch (_) {
            window.location.assign(href);
            return;
        }
        if (prefersReduced || isLeaving || url.origin !== window.location.origin) {
            window.location.assign(url.href);
            return;
        }
        var dir = (opts && opts.dir) || inferDirection(window.location.pathname, url.pathname, null);
        root.dataset.navDir = dir;
        saveIntent(dir, url.pathname);

        if (supportsCrossDocVT) {
            window.location.assign(url.href);
            return;
        }

        isLeaving = true;
        root.classList.add('v2-curtain-leaving', 'v2-curtain-' + dir);

        var curtain = document.querySelector('.v2-cinema-curtain');
        var navigated = false;
        var goNow = function () {
            if (navigated) return;
            navigated = true;
            if (curtain) {
                curtain.removeEventListener('animationend', onCoverEnd);
            }
            window.location.assign(url.href);
        };
        var onCoverEnd = function (ev) {
            if (ev.target === curtain) {
                requestAnimationFrame(goNow);
            }
        };
        if (curtain) {
            curtain.addEventListener('animationend', onCoverEnd);
        }
        setTimeout(goNow, LEAVE_SAFETY_MS);
    }

    window.AniBaseNavigate = navigateWithTransition;

    /* ----------------------------------------------------------------------
       4) bfcache / Back-Forward Safety Reset
       ---------------------------------------------------------------------- */
    window.addEventListener('pageshow', function (event) {
        if (event && event.persisted) {
            clearNavClasses();
            delete root.dataset.navDir;
        }
    });
})();
