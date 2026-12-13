/* AniBase v2 — About Curtain-Reveal Scroll Controller
 * Zero external dependencies, auto-sleeping rAF when idle.
 * - Hit-test isolation (.is-active) for clip-path fixed curtain stages
 * - Snappy damped scroll-scrub stagger + smooth Hero top-sliver exit fade
 * - Non-hijacking magnetic idle-settle at curtain boundaries (desktop only)
 * - Scroll-down cue & bottom-right progress HUD with min accent fill
 * - Disabled automatically on mobile/short viewports and prefers-reduced-motion: reduce
 */
(function () {
    'use strict';

    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
    const compactCurtain = window.matchMedia('(max-width: 760px), (max-height: 680px)');
    const finePointer = window.matchMedia('(hover: hover) and (pointer: fine)');
    const scrollCue = document.getElementById('aboutScrollCue');
    const scrollHud = document.getElementById('aboutScrollHud');
    const hudFill = document.getElementById('aboutHudFill');
    const hudCounter = document.getElementById('aboutHudCounter');
    const privacyWrap = document.getElementById('about-privacy');
    const editorialSheet = document.getElementById('aboutEditorialSheet');
    const closingWrap = document.getElementById('aboutCurtainWrap');
    const chapters = Array.from(document.querySelectorAll('.about-chapter[data-chapter]'));
    const totalChapters = Math.max(chapters.length, 4);

    // One-shot split-char intro reveal on AniBase wordmark (WAAPI, no pinned fill: forwards)
    function runHeroIntro() {
        const titleEl = document.getElementById('about-title');
        if (!titleEl || titleEl.dataset.introDone === '1') return;
        titleEl.dataset.introDone = '1';
        if (reducedMotion.matches || typeof titleEl.animate !== 'function') return;

        const rawText = (titleEl.textContent || '').trim();
        if (!rawText) return;

        titleEl.setAttribute('aria-label', rawText);
        titleEl.textContent = '';

        const chars = [];
        for (let i = 0; i < rawText.length; i++) {
            const mask = document.createElement('span');
            mask.className = 'about-char-mask';
            mask.setAttribute('aria-hidden', 'true');

            const span = document.createElement('span');
            span.className = 'about-char';
            span.textContent = rawText[i] === ' ' ? '\u00A0' : rawText[i];

            mask.appendChild(span);
            titleEl.appendChild(mask);
            chars.push(span);
        }

        chars.forEach(function (span, idx) {
            span.animate(
                [
                    { transform: 'translate3d(0, 108%, 0)', opacity: 0 },
                    { transform: 'translate3d(0, 0, 0)', opacity: 1 },
                ],
                {
                    duration: 720,
                    delay: 40 + idx * 42,
                    easing: 'cubic-bezier(0.16, 1, 0.3, 1)',
                    fill: 'backwards',
                }
            );
        });

        const masthead = titleEl.closest('.about-masthead');
        if (masthead) {
            const followEls = [
                masthead.querySelector('.about-eyebrow'),
                masthead.querySelector('.about-version'),
                masthead.querySelector('.about-lead'),
                masthead.querySelector('.about-actions'),
            ].filter(Boolean);

            followEls.forEach(function (el, idx) {
                el.animate(
                    [
                        { transform: 'translate3d(0, 14px, 0)', opacity: 0 },
                        { transform: 'translate3d(0, 0, 0)', opacity: 1 },
                    ],
                    {
                        duration: 540,
                        delay: 140 + idx * 65,
                        easing: 'cubic-bezier(0.16, 1, 0.3, 1)',
                        fill: 'backwards',
                    }
                );
            });
        }

        // Staggered intro reveal for Hero Stat Strip columns & scroll cue
        const statItems = Array.from(document.querySelectorAll('.about-stat-strip .about-stat'));
        statItems.forEach(function (stat, idx) {
            stat.animate(
                [
                    { transform: 'translate3d(0, 14px, 0)', opacity: 0 },
                    { transform: 'translate3d(0, 0, 0)', opacity: 1 },
                ],
                {
                    duration: 520,
                    delay: 340 + idx * 70,
                    easing: 'cubic-bezier(0.16, 1, 0.3, 1)',
                    fill: 'backwards',
                }
            );
        });

        if (scrollCue) {
            scrollCue.animate(
                [
                    { transform: 'translate3d(0, 10px, 0)', opacity: 0 },
                    { transform: 'translate3d(0, 0, 0)', opacity: 1 },
                ],
                {
                    duration: 480,
                    delay: 640,
                    easing: 'cubic-bezier(0.16, 1, 0.3, 1)',
                    fill: 'backwards',
                }
            );
        }
    }

    runHeroIntro();

    // Defensive broken-poster & closing-art marker (no inline onerror in template)
    Array.from(document.querySelectorAll('.about-poster-tile img')).forEach(function (img) {
        const markBroken = function () {
            const tile = img.closest('.about-poster-tile');
            if (tile) tile.classList.add('is-broken');
        };
        img.addEventListener('error', markBroken, { once: true });
        if (img.complete && img.naturalWidth === 0) {
            markBroken();
        }
    });

    const closingArtImg = document.querySelector('[data-closing-parallax]');
    if (closingArtImg) {
        const markClosingBroken = function () {
            closingArtImg.classList.add('is-broken');
        };
        closingArtImg.addEventListener('error', markClosingBroken, { once: true });
        if (closingArtImg.complete && closingArtImg.naturalWidth === 0) {
            markClosingBroken();
        }
    }

    const curtains = Array.from(document.querySelectorAll('.about-curtain-wrap[data-curtain]')).map(function (wrap) {
        return {
            wrap: wrap,
            stage: wrap.querySelector('.about-curtain-stage'),
            isFlow: wrap.classList.contains('about-curtain-wrap--privacy') || wrap.classList.contains('about-curtain-wrap--closing'),
            mode: wrap.dataset.curtain || 'reveal',
            spotlight: wrap.querySelector('[data-about-spotlight]'),
            posterWall: wrap.querySelector('.about-poster-wall'),
            posterCols: Array.from(wrap.querySelectorAll('.about-poster-col[data-parallax]')).map(function (el) {
                const parsed = parseFloat(el.dataset.parallax || '0.18');
                return {
                    el: el,
                    speed: Number.isFinite(parsed) ? parsed : 0.18,
                };
            }),
            items: Array.from(wrap.querySelectorAll('[data-curtain-item]')).map(function (el) {
                return {
                    el: el,
                    index: parseInt(el.dataset.curtainItem || '0', 10) || 0,
                };
            }),
            currentP: -1,
            targetP: 0,
            currentExit: -1,
            targetExit: 0,
        };
    });

    function clamp(v, lo, hi) {
        return Math.max(lo, Math.min(hi, v));
    }

    function easeOutQuart(t) {
        return 1 - Math.pow(1 - t, 4);
    }

    function clearCurtainStyles(c) {
        if (c.posterWall) {
            c.posterWall.style.opacity = '';
        }
        c.posterCols.forEach(function (col) {
            col.el.style.transform = '';
        });
        c.items.forEach(function (item) {
            item.el.style.transform = '';
            item.el.style.opacity = '';
        });
    }

    function applyCurtainState(c, p, exitP) {
        if (c.mode === 'hero') {
            const out = clamp(p, 0, 1);
            const posterFade = out <= 0.48 ? 1 : clamp(1 - (out - 0.48) / 0.34, 0, 1);
            const textFade = out <= 0.25 ? 1 : clamp(1 - (out - 0.25) / 0.45, 0, 1);
            if (c.posterWall) {
                c.posterWall.style.opacity = String(posterFade.toFixed(3));
            }
            c.posterCols.forEach(function (col) {
                const py = -(out * col.speed * 320);
                col.el.style.transform = 'translate3d(0, ' + py.toFixed(2) + 'px, 0)';
            });
            c.items.forEach(function (item) {
                const ty = -out * 34;
                item.el.style.transform = 'translate3d(0, ' + ty.toFixed(2) + 'px, 0)';
                item.el.style.opacity = String(textFade.toFixed(3));
            });
            return;
        }

        const outEased = easeOutQuart(clamp(exitP || 0, 0, 1));
        c.items.forEach(function (item) {
            const delay = 0.05 + item.index * 0.08;
            const localP = clamp((p - delay) / Math.max(0.28, 1 - delay), 0, 1);
            const eased = easeOutQuart(localP);
            const enterY = (1 - eased) * 26;
            const exitY = -outEased * 28;
            const opacity = eased * (1 - outEased * 0.88);
            item.el.style.transform = 'translate3d(0, ' + (enterY + exitY).toFixed(2) + 'px, 0)';
            item.el.style.opacity = String(opacity.toFixed(3));
        });
    }

    let scrollRafId = 0;
    let settleTimer = 0;
    let settleCooldownUntil = 0;

    function cancelSettle() {
        if (settleTimer) {
            window.clearTimeout(settleTimer);
            settleTimer = 0;
        }
    }

    function runMagneticSettle() {
        settleTimer = 0;
        if (reducedMotion.matches || compactCurtain.matches) return;
        if (Date.now() < settleCooldownUntil) return;

        const viewH = window.innerHeight || 900;
        const scrollY = window.scrollY || 0;
        const maxScroll = Math.max(0, document.documentElement.scrollHeight - viewH);
        let snapTo = null;

        if (privacyWrap) {
            const pRect = privacyWrap.getBoundingClientRect();
            if (pRect.top > 2 && pRect.top <= viewH * 0.48) {
                snapTo = Math.round(scrollY + pRect.top);
            } else if (pRect.top >= viewH * 0.72 && pRect.top < viewH - 2) {
                snapTo = 0;
            }
        }

        if (snapTo === null && editorialSheet) {
            const sRect = editorialSheet.getBoundingClientRect();
            if (sRect.top > 2 && sRect.top <= viewH * 0.36) {
                snapTo = Math.round(scrollY + sRect.top);
            }
        }

        if (snapTo === null && closingWrap) {
            const cRect = closingWrap.getBoundingClientRect();
            const visibleClosing = Math.max(0, viewH - cRect.top);
            if (cRect.height > 0 && visibleClosing >= cRect.height * 0.65 && maxScroll - scrollY > 2) {
                snapTo = maxScroll;
            }
        }

        if (snapTo !== null && Math.abs(snapTo - scrollY) > 2) {
            settleCooldownUntil = Date.now() + 520;
            window.scrollTo({
                top: clamp(snapTo, 0, maxScroll),
                behavior: 'smooth',
            });
        }
    }

    function scheduleSettle() {
        cancelSettle();
        if (reducedMotion.matches || compactCurtain.matches) return;
        if (Date.now() < settleCooldownUntil) return;
        settleTimer = window.setTimeout(runMagneticSettle, 110);
    }

    function computeTargets() {
        const scrollY = window.scrollY || 0;
        const viewH = window.innerHeight || 900;
        const maxScroll = Math.max(1, document.documentElement.scrollHeight - viewH);
        const docProgress = clamp(scrollY / maxScroll, 0, 1);

        if (scrollCue) {
            scrollCue.classList.toggle('is-hidden', scrollY > 90);
        }

        if (hudFill) {
            const hudScale = Math.max(0.08, docProgress);
            hudFill.style.transform = 'scaleX(' + hudScale.toFixed(4) + ')';
        }

        if (hudCounter && chapters.length > 0) {
            let activeChapter = 1;
            const pivot = viewH * 0.45;
            for (let i = 0; i < chapters.length; i++) {
                const rect = chapters[i].getBoundingClientRect();
                if (rect.top <= pivot) {
                    activeChapter = parseInt(chapters[i].dataset.chapter || String(i + 1), 10) || (i + 1);
                }
            }
            hudCounter.textContent =
                String(activeChapter).padStart(2, '0') + ' / ' + String(totalChapters).padStart(2, '0');
        }

        if (scrollHud && closingWrap) {
            const cRect = closingWrap.getBoundingClientRect();
            scrollHud.classList.toggle('is-hidden', cRect.top < viewH * 0.65);
        }

        curtains.forEach(function (c) {
            const rect = c.wrap.getBoundingClientRect();
            const visible = rect.bottom > 0 && rect.top < viewH;
            c.wrap.classList.toggle('is-active', visible);

            if (c.mode === 'hero') {
                c.targetP = clamp(-rect.top / Math.max(viewH, 1), 0, 1);
                c.targetExit = 0;
            } else if (c.isFlow) {
                const startY = viewH * 0.92;
                const endY = viewH * 0.28;
                const denom = Math.max(1, startY - endY);
                c.targetP = clamp((startY - rect.top) / denom, 0, 1);
                c.targetExit = 0;
            } else {
                const startY = viewH * 0.88;
                const endY = Math.max(viewH - rect.height, viewH * 0.14);
                const denom = Math.max(1, startY - endY);
                c.targetP = clamp((startY - rect.top) / denom, 0, 1);
                c.targetExit = rect.top < 0
                    ? clamp(-rect.top / Math.max(viewH * 0.65, 1), 0, 1)
                    : 0;
            }
        });
    }

    function stepScrub() {
        scrollRafId = 0;
        computeTargets();

        if (reducedMotion.matches || compactCurtain.matches) {
            curtains.forEach(function (c) {
                clearCurtainStyles(c);
                c.currentP = c.targetP;
                c.currentExit = c.targetExit;
            });
            return;
        }

        let needsMore = false;
        curtains.forEach(function (c) {
            if (c.currentP < 0) {
                c.currentP = c.targetP;
                c.currentExit = c.targetExit;
            } else {
                const diff = c.targetP - c.currentP;
                if (Math.abs(diff) > 0.0015) {
                    c.currentP += diff * 0.24;
                    needsMore = true;
                } else {
                    c.currentP = c.targetP;
                }

                const exitDiff = c.targetExit - c.currentExit;
                if (Math.abs(exitDiff) > 0.0015) {
                    c.currentExit += exitDiff * 0.22;
                    needsMore = true;
                } else {
                    c.currentExit = c.targetExit;
                }
            }
            applyCurtainState(c, c.currentP, c.currentExit);
        });

        if (closingArtImg && closingWrap) {
            if (reducedMotion.matches || compactCurtain.matches || !finePointer.matches) {
                closingArtImg.style.transform = '';
            } else {
                const cRect = closingWrap.getBoundingClientRect();
                const viewH = window.innerHeight || 900;
                if (cRect.bottom > 0 && cRect.top < viewH) {
                    const delta = (cRect.top + cRect.height * 0.5) - (viewH * 0.5);
                    const py = clamp(delta * 0.12, -48, 48);
                    closingArtImg.style.transform = 'translate3d(0, ' + py.toFixed(2) + 'px, 0)';
                }
            }
        }

        if (needsMore) {
            scrollRafId = window.requestAnimationFrame(stepScrub);
        }
    }

    function requestScrub() {
        if (!scrollRafId) {
            scrollRafId = window.requestAnimationFrame(stepScrub);
        }
    }

    function handleScroll() {
        requestScrub();
        scheduleSettle();
        if (spotActive && isSpotlightAllowed() && !spotRafId) {
            spotRafId = window.requestAnimationFrame(stepSpotlight);
        }
    }

    // Cursor-Tracked Soft Accent Spotlight (auto-sleeping rAF, desktop fine pointer only)
    let spotRafId = 0;
    let spotActive = false;
    let spotTargetX = 0;
    let spotTargetY = 0;
    let spotCurX = 0;
    let spotCurY = 0;
    let spotInitialized = false;

    function isSpotlightAllowed() {
        return finePointer.matches && !reducedMotion.matches && !compactCurtain.matches;
    }

    function hideAllSpotlights() {
        spotActive = false;
        if (spotRafId) {
            window.cancelAnimationFrame(spotRafId);
            spotRafId = 0;
        }
        curtains.forEach(function (c) {
            if (c.spotlight) {
                c.spotlight.classList.remove('is-visible');
            }
        });
    }

    function stepSpotlight() {
        spotRafId = 0;
        if (!spotActive || !isSpotlightAllowed()) {
            hideAllSpotlights();
            return;
        }

        const dx = spotTargetX - spotCurX;
        const dy = spotTargetY - spotCurY;
        const settled = Math.abs(dx) < 0.4 && Math.abs(dy) < 0.4;
        if (settled) {
            spotCurX = spotTargetX;
            spotCurY = spotTargetY;
        } else {
            spotCurX += dx * 0.16;
            spotCurY += dy * 0.16;
        }

        curtains.forEach(function (c) {
            if (!c.spotlight) return;
            const visible = c.wrap.classList.contains('is-active');
            c.spotlight.classList.toggle('is-visible', visible);
            if (visible) {
                let localX = spotCurX;
                let localY = spotCurY;
                if (c.isFlow && c.stage) {
                    const sRect = c.stage.getBoundingClientRect();
                    localX = spotCurX - sRect.left;
                    localY = spotCurY - sRect.top;
                }
                c.spotlight.style.transform =
                    'translate3d(' + localX.toFixed(1) + 'px, ' + localY.toFixed(1) + 'px, 0) translate(-50%, -50%)';
            }
        });

        if (!settled) {
            spotRafId = window.requestAnimationFrame(stepSpotlight);
        }
    }

    function handlePointerMove(e) {
        if (!isSpotlightAllowed()) return;
        spotTargetX = e.clientX;
        spotTargetY = e.clientY;
        if (!spotInitialized) {
            spotCurX = spotTargetX;
            spotCurY = spotTargetY;
            spotInitialized = true;
        }
        spotActive = true;
        if (!spotRafId) {
            spotRafId = window.requestAnimationFrame(stepSpotlight);
        }
    }

    window.addEventListener('scroll', handleScroll, { passive: true });
    window.addEventListener('resize', function () {
        cancelSettle();
        if (!isSpotlightAllowed()) hideAllSpotlights();
        requestScrub();
    }, { passive: true });
    window.addEventListener('pointermove', handlePointerMove, { passive: true });
    document.addEventListener('pointerleave', hideAllSpotlights, { passive: true });
    window.addEventListener('blur', hideAllSpotlights, { passive: true });
    window.addEventListener('wheel', cancelSettle, { passive: true });
    window.addEventListener('touchstart', cancelSettle, { passive: true });
    window.addEventListener('pointerdown', cancelSettle, { passive: true });
    window.addEventListener('keydown', cancelSettle, { passive: true });

    [reducedMotion, compactCurtain, finePointer].forEach(function (mq) {
        if (typeof mq.addEventListener === 'function') {
            mq.addEventListener('change', function () {
                cancelSettle();
                if (!isSpotlightAllowed()) hideAllSpotlights();
                requestScrub();
            });
        }
    });

    stepScrub();
})();
