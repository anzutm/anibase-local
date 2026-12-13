/* AniBase v2 Anime Detail Motion & Parallax Engine:
 * - Layer A: Hero multi-depth scroll parallax (backdrop + editorial title drift, Movie poster tilt)
 * - Layer B: Inner image window parallax on Episode thumbnails & More Like This posters
 * - Layer C: Subtle column depth drift on More Like This (Cast stays strictly horizontally aligned)
 * - Layer D: Home-matched Progressive Center-Scatter Reveal:
 *     * More Like This (Recommended & Related): full Home List-mode center-scatter on scroll & tab switch
 *     * Episodes: softer, calmer center-scatter on progressive scroll & filter/sort/view switches
 *     * Cast: calm vertical fade-in (no scatter, keeping typography steady)
 * - Auto-detected expandable synopsis ("Read more" / "Show less")
 * - Auto-sleeps rAF when idle; respects prefers-reduced-motion & mobile touch devices.
 * Exposes window.initAnimeHeroMotion(), window.scatterRevealDiscovery(), window.scatterRevealEpisodes().
 */
(function () {
    const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
    const finePointer = matchMedia('(hover: hover) and (pointer: fine)');
    const isMobile = matchMedia('(max-width: 768px)');
    const isWebKitGtk =
        document.documentElement.classList.contains('is-webkitgtk-shell') ||
        (/Linux/i.test(navigator.userAgent || '') &&
            /AppleWebKit\//i.test(navigator.userAgent || '') &&
            !/Chrome|Chromium|Edg|Firefox|Android|OPR/i.test(navigator.userAgent || ''));

    const SCATTER_PRESETS = {
        discovery: {
            pullX: 0.84,
            pullY: 0.68,
            maxTravelX: 520,
            maxTravelY: 260,
            startScale: 0.88,
            duration: 820,
            stepDelay: 28,
            maxDelay: 340,
        },
        episodes: {
            pullX: 0.36,
            pullY: 0.28,
            maxTravelX: 210,
            maxTravelY: 115,
            startScale: 0.94,
            duration: 600,
            stepDelay: 22,
            maxDelay: 240,
        },
    };

    let teardownCurrent = null;
    const activeScatterAnims = new WeakMap();

    function clamp(val, min, max) {
        return Math.max(min, Math.min(max, val));
    }

    function getGridColumns(gridEl) {
        if (!gridEl) return 1;
        const tpl = getComputedStyle(gridEl).gridTemplateColumns || '';
        const count = tpl.split(/\s+/).filter(Boolean).length;
        return Math.max(1, count);
    }

    function canAnimateMotion() {
        return !reducedMotion.matches && !isMobile.matches && finePointer.matches;
    }

    function cancelCardAnim(el) {
        const prev = activeScatterAnims.get(el);
        if (prev) {
            try { prev.cancel(); } catch (_) {}
            activeScatterAnims.delete(el);
        }
    }

    /**
     * Animate a batch of grid cards blooming smoothly from the visible center of their grid
     * into their natural CSS Grid cells (100% GPU transform + opacity, zero CLS).
     */
    function scatterRevealBatch(cards, gridEl, presetName = 'discovery', { fromCenter = false } = {}) {
        const list = Array.from(cards).filter((el) => el && !el.hidden && !el.closest('[hidden]'));
        if (!list.length) return;

        if (!canAnimateMotion() || typeof list[0].animate !== 'function') {
            list.forEach((el) => {
                el.classList.remove('px-ep-pending');
                el.classList.add('is-revealed', 'is-settled');
            });
            return;
        }

        const cfg = SCATTER_PRESETS[presetName] || SCATTER_PRESETS.discovery;
        const vh = window.innerHeight || 900;
        const gridRect = gridEl ? gridEl.getBoundingClientRect() : null;

        let originX = (window.innerWidth || 1280) * 0.5;
        let originY = vh * 0.52;
        if (gridRect && gridRect.width > 0) {
            originX = gridRect.left + gridRect.width * 0.5;
            const visTop = Math.max(gridRect.top, 0);
            const visBottom = Math.min(gridRect.bottom, vh);
            if (visBottom > visTop + 40) {
                originY = fromCenter
                    ? visTop + (visBottom - visTop) * 0.5
                    : visTop + (visBottom - visTop) * 0.62;
            } else {
                originY = gridRect.top + Math.min(gridRect.height * 0.5, 220);
            }
        }

        // Measure all card rects before starting animations to prevent layout thrash
        const measured = list.map((el) => {
            cancelCardAnim(el);
            const rect = el.getBoundingClientRect();
            const cx = rect.left + rect.width * 0.5;
            const cy = rect.top + rect.height * 0.5;
            const dx = clamp((originX - cx) * cfg.pullX, -cfg.maxTravelX, cfg.maxTravelX);
            const dy = clamp((originY - cy) * cfg.pullY, -cfg.maxTravelY, cfg.maxTravelY);
            return { el, dx, dy };
        });

        measured.forEach(({ el, dx, dy }, k) => {
            el.classList.remove('px-ep-pending');
            el.classList.add('is-revealed', 'is-settled');

            const delay = Math.min(k * cfg.stepDelay, cfg.maxDelay);
            const anim = el.animate(
                [
                    {
                        opacity: 0,
                        transform: `translate3d(${dx.toFixed(1)}px, ${dy.toFixed(1)}px, 0) scale(${cfg.startScale})`,
                    },
                    {
                        opacity: 1,
                        offset: 0.34,
                    },
                    {
                        opacity: 1,
                        transform: 'translate3d(0, 0, 0) scale(1)',
                    },
                ],
                {
                    duration: cfg.duration,
                    delay,
                    easing: 'cubic-bezier(0.16, 1, 0.3, 1)',
                    fill: 'backwards',
                },
            );
            activeScatterAnims.set(el, anim);
            anim.onfinish = () => {
                if (activeScatterAnims.get(el) === anim) activeScatterAnims.delete(el);
            };
        });
    }

    /** Public trigger when switching Recommended <-> Related panels */
    function scatterRevealDiscovery(panelEl) {
        if (!panelEl) return;
        const grid = panelEl.querySelector('[data-parallax-grid="discovery"]') || panelEl.querySelector('.discovery-grid');
        if (!grid) return;
        const cards = Array.from(grid.querySelectorAll('.related-card'));
        const vh = window.innerHeight || 900;
        const visible = cards.filter((c) => {
            const r = c.getBoundingClientRect();
            return r.bottom >= -40 && r.top <= vh + 80;
        });
        const targets = visible.length ? visible : cards.slice(0, 16);
        cards.forEach((c) => c.classList.add('is-revealed', 'is-settled'));
        scatterRevealBatch(targets, grid, 'discovery', { fromCenter: true });
    }

    /** Public trigger for Episodes (on initial load, filter, sort, or Grid<->List switch) */
    function scatterRevealEpisodes(gridEl) {
        const grid = gridEl || document.getElementById('episodeGrid');
        if (!grid) return;
        const cards = Array.from(grid.querySelectorAll('.episode-card')).filter((c) => !c.hidden);
        if (!cards.length) return;
        const vh = window.innerHeight || 900;
        const inView = cards.filter((c) => {
            const r = c.getBoundingClientRect();
            return r.bottom >= -40 && r.top <= vh + 60;
        });
        cards.forEach((c) => c.classList.remove('px-ep-pending'));
        if (inView.length) {
            scatterRevealBatch(inView, grid, 'episodes', { fromCenter: true });
        }
    }

    function initAnimeHeroMotion() {
        if (typeof teardownCurrent === 'function') {
            teardownCurrent();
            teardownCurrent = null;
        }

        const hero = document.querySelector('.anime-detail-body .hero, .movie-detail-body .cinema-hero');
        const banner = hero ? hero.querySelector('.hero-banner, .cinema-backdrop') : null;
        const sceneBanner = hero ? hero.querySelector('#heroSceneBanner') : null;
        const sceneCycleBtn = hero ? hero.querySelector('#heroSceneCycleBtn') : null;
        const isLayeredHero = Boolean(hero && hero.hasAttribute('data-parallax-layers'));
        const posterShell = hero ? hero.querySelector('.cinema-poster') : null;
        const heroPlayBtn = hero ? hero.querySelector('.cinema-hero-play-btn') : null;
        const details = hero ? hero.querySelector('.hero-details, .cinema-intro') : null;
        const synopsisRoot = hero || document;
        const synopsis = synopsisRoot.querySelector('.hero-synopsis');
        const synopsisToggle = synopsisRoot.querySelector('.hero-synopsis-toggle');
        const episodesAnchor = hero ? hero.querySelector('.cinema-about-link') : null;

        const cleanups = [];

        // 0. Instant Episode-Thumbnail Hero Switcher with Seamless 1080p HD Upgrade:
        //    - Immediately shows the episode's cached thumbnail (0ms instant switch)
        //    - Upgrades seamlessly in-place to the exact same frame at Full HD (1920px) via /hero-frame?scene=0
        //    - Picks a fresh random episode on every open/refresh; Change Hero button steps through episodes cleanly
        if (sceneBanner) {
            const framePrefix = sceneBanner.dataset.heroFramePrefix || '';
            const ghostMark = hero ? hero.querySelector('.hero-px-ghost-mark') : null;
            const animeKey = (hero && hero.dataset.animeKey) || window.location.pathname;
            const lastSceneKey = `anibase_hero_last_ep:${animeKey}`;
            let loadSeq = 0;
            let activeIndex = -1; // -1 = Official Banner, 0..N-1 = episodePool index

            function encodePathSegments(relPath) {
                return String(relPath || '')
                    .split('/')
                    .map((seg) => encodeURIComponent(seg))
                    .join('/');
            }

            function buildEpisodeThumbPool() {
                const epCards = Array.from(document.querySelectorAll('#episodeGrid .episode-card'));
                const pool = [];
                epCards.forEach((card, i) => {
                    const thumbEl = card.querySelector('.episode-thumbnail');
                    const thumbUrl = thumbEl ? (thumbEl.dataset.thumbnailSrc || thumbEl.getAttribute('src') || '') : '';
                    const epFile = card.dataset.episodeFile || '';
                    const hdUrl = (framePrefix && epFile)
                        ? `${framePrefix.replace('__EP_PLACEHOLDER__', encodePathSegments(epFile))}?scene=0`
                        : '';
                    if ((!thumbUrl || thumbUrl.startsWith('data:')) && !hdUrl) return;
                    const epIdx = Number(card.dataset.episodeIndex || i + 1);
                    const nameEl = card.querySelector('.episode-display-name');
                    const label = nameEl ? nameEl.textContent.trim() : `Episode ${epIdx}`;
                    pool.push({
                        key: `ep:${epIdx}:${epFile || thumbUrl}`,
                        thumbUrl: thumbUrl && !thumbUrl.startsWith('data:') ? thumbUrl : '',
                        hdUrl,
                        epIdx,
                        label,
                    });
                });
                return pool;
            }

            const episodePool = buildEpisodeThumbPool();

            function showOfficialBanner() {
                loadSeq += 1;
                activeIndex = -1;
                sceneBanner.classList.add('is-banner-mode');
                if (sceneCycleBtn) {
                    sceneCycleBtn.classList.remove('is-loading');
                    sceneCycleBtn.title = 'Hero: Official Banner (click for Episode 1 HD scene)';
                }
                if (ghostMark) {
                    ghostMark.textContent = '';
                }
            }

            function commitSceneImage(url, safeIdx, item, { crossfade = false } = {}) {
                if (crossfade) {
                    sceneBanner.classList.remove('is-loaded');
                    requestAnimationFrame(() => {
                        sceneBanner.src = url;
                        sceneBanner.dataset.sceneIndex = String(safeIdx);
                        sceneBanner.classList.remove('is-banner-mode');
                        sceneBanner.classList.add('is-loaded');
                    });
                } else {
                    sceneBanner.src = url;
                    sceneBanner.dataset.sceneIndex = String(safeIdx);
                    sceneBanner.classList.remove('is-banner-mode');
                    sceneBanner.classList.add('is-loaded');
                }
                if (ghostMark && Number.isFinite(item.epIdx) && item.epIdx > 0) {
                    ghostMark.textContent = `EP ${String(item.epIdx).padStart(2, '0')}`;
                }
            }

            function showEpisodeThumb(index, retriesLeft = 2) {
                if (!episodePool.length) {
                    showOfficialBanner();
                    return;
                }
                const safeIdx = ((index % episodePool.length) + episodePool.length) % episodePool.length;
                const item = episodePool[safeIdx];
                const seq = ++loadSeq;
                activeIndex = safeIdx;
                try { sessionStorage.setItem(lastSceneKey, item.key); } catch (_) {}

                if (sceneCycleBtn) {
                    sceneCycleBtn.classList.add('is-loading');
                    sceneCycleBtn.title = `Hero: ${item.label} HD (${safeIdx + 1}/${episodePool.length}) · click to switch`;
                }

                let hdLoaded = false;

                // Step 1: Fast preview from existing episode thumbnail (0ms if cached)
                if (item.thumbUrl) {
                    const thumbProbe = new Image();
                    thumbProbe.decoding = 'async';
                    thumbProbe.onload = () => {
                        if (seq !== loadSeq || hdLoaded) return;
                        commitSceneImage(item.thumbUrl, safeIdx, item, { crossfade: true });
                    };
                    thumbProbe.src = item.thumbUrl;
                }

                // Step 2: Seamless 1080p HD upgrade of the exact same frame
                if (item.hdUrl) {
                    const hdProbe = new Image();
                    hdProbe.decoding = 'async';
                    hdProbe.onload = () => {
                        if (seq !== loadSeq) return;
                        hdLoaded = true;
                        const needsCrossfade = !sceneBanner.classList.contains('is-loaded');
                        commitSceneImage(item.hdUrl, safeIdx, item, { crossfade: needsCrossfade });
                        if (sceneCycleBtn) sceneCycleBtn.classList.remove('is-loading');
                    };
                    hdProbe.onerror = () => {
                        if (seq !== loadSeq) return;
                        if (sceneCycleBtn) sceneCycleBtn.classList.remove('is-loading');
                        if (!sceneBanner.classList.contains('is-loaded') && retriesLeft > 0 && episodePool.length > 1) {
                            showEpisodeThumb(safeIdx + 1, retriesLeft - 1);
                        }
                    };
                    hdProbe.src = item.hdUrl;
                } else if (sceneCycleBtn) {
                    sceneCycleBtn.classList.remove('is-loading');
                }
            }

            if (sceneCycleBtn && episodePool.length) {
                const onCycle = () => {
                    const nextIdx = activeIndex < 0 ? 0 : (activeIndex + 1) % episodePool.length;
                    showEpisodeThumb(nextIdx);
                };
                sceneCycleBtn.addEventListener('click', onCycle);
                cleanups.push(() => sceneCycleBtn.removeEventListener('click', onCycle));
            }

            if (episodePool.length) {
                let lastShownKey = '';
                try { lastShownKey = sessionStorage.getItem(lastSceneKey) || ''; } catch (_) {}
                const candidateIndices = episodePool
                    .map((item, idx) => ({ item, idx }))
                    .filter(({ item }) => episodePool.length <= 1 || item.key !== lastShownKey)
                    .map(({ idx }) => idx);
                const pickIdx = candidateIndices.length
                    ? candidateIndices[Math.floor(Math.random() * candidateIndices.length)]
                    : 0;
                showEpisodeThumb(pickIdx);
            }
        }

        // 1. Expandable synopsis (only shown when text genuinely overflows clamp)
        function syncSynopsisOverflow() {
            if (!synopsis || !synopsisToggle) return;
            const wasExpanded = synopsis.classList.contains('is-expanded');
            if (wasExpanded) synopsis.classList.remove('is-expanded');
            const overflows = synopsis.scrollHeight > synopsis.clientHeight + 2;
            if (wasExpanded) synopsis.classList.add('is-expanded');
            synopsisToggle.hidden = !overflows && !wasExpanded;
            synopsisToggle.textContent = wasExpanded ? 'Show less' : 'Read more';
            synopsisToggle.setAttribute('aria-expanded', wasExpanded ? 'true' : 'false');
        }

        if (synopsis && synopsisToggle) {
            const onToggle = () => {
                const expanded = synopsis.classList.toggle('is-expanded');
                synopsisToggle.textContent = expanded ? 'Show less' : 'Read more';
                synopsisToggle.setAttribute('aria-expanded', expanded ? 'true' : 'false');
            };
            synopsisToggle.addEventListener('click', onToggle);
            cleanups.push(() => synopsisToggle.removeEventListener('click', onToggle));
            syncSynopsisOverflow();
            if (document.fonts && document.fonts.ready) {
                document.fonts.ready.then(syncSynopsisOverflow);
            }
        }

        // 2. Smooth anchor scroll (Movie "Explore the story ↓" if present)
        if (episodesAnchor) {
            const onAnchorClick = (event) => {
                const targetId = (episodesAnchor.getAttribute('href') || '').replace(/^#/, '');
                const target = targetId ? document.getElementById(targetId) : null;
                if (!target) return;
                event.preventDefault();
                target.scrollIntoView({
                    behavior: reducedMotion.matches ? 'auto' : 'smooth',
                    block: 'start',
                });
            };
            episodesAnchor.addEventListener('click', onAnchorClick);
            cleanups.push(() => episodesAnchor.removeEventListener('click', onAnchorClick));
        }

        const castSection = document.getElementById('castSection');
        const discoverySection = document.getElementById('discoverySection');
        const episodeSection = document.getElementById('episodeSection');
        const episodeGrid = document.getElementById('episodeGrid');
        const discoveryGrids = discoverySection
            ? Array.from(discoverySection.querySelectorAll('[data-parallax-grid="discovery"]'))
            : [];

        // Keep More Like This grids to a single clean row on desktop & prevent footer jump on tab switch
        const syncDiscoverySingleRow = () => {
            const isMobile = window.innerWidth <= 640;
            let activeCols = 0;
            discoveryGrids.forEach((grid) => {
                const panel = grid.closest('.discovery-panel');
                if (!panel || !panel.hidden) {
                    activeCols = getGridColumns(grid);
                }
            });
            discoveryGrids.forEach((grid) => {
                const cards = Array.from(grid.querySelectorAll('.related-card'));
                const panel = grid.closest('.discovery-panel');
                const cols = (panel && panel.hidden) ? activeCols : getGridColumns(grid);
                cards.forEach((card, idx) => {
                    card.hidden = !isMobile && cols > 1 && idx >= cols;
                });
            });
            if (discoverySection) {
                const visiblePanel = discoverySection.querySelector('.discovery-panel:not([hidden])');
                if (!isMobile && visiblePanel && visiblePanel.querySelector('.related-grid')) {
                    const h = Math.ceil(visiblePanel.getBoundingClientRect().height);
                    if (h > 0) {
                        discoverySection.querySelectorAll('.discovery-panel').forEach((p) => {
                            p.style.minHeight = `${h}px`;
                        });
                    }
                } else if (isMobile) {
                    discoverySection.querySelectorAll('.discovery-panel').forEach((p) => {
                        p.style.minHeight = '';
                    });
                }
            }
        };
        if (discoveryGrids.length) {
            syncDiscoverySingleRow();
            const onDiscoveryResize = () => syncDiscoverySingleRow();
            window.addEventListener('resize', onDiscoveryResize, { passive: true });
            cleanups.push(() => window.removeEventListener('resize', onDiscoveryResize));
            const discoverySwitcher = document.getElementById('discoverySwitcher');
            if (discoverySwitcher) {
                const onTabSwitch = () => requestAnimationFrame(syncDiscoverySingleRow);
                discoverySwitcher.addEventListener('click', onTabSwitch);
                cleanups.push(() => discoverySwitcher.removeEventListener('click', onTabSwitch));
            }
        }

        // 3. Progressive Scroll Reveals:
        //    - Cast: calm vertical fade-in (no horizontal scatter)
        //    - More Like This: full Home List-mode center-scatter per entering scroll batch
        //    - Episodes: soft center-scatter for below-the-fold rows as user scrolls down
        const castRevealNodes = castSection ? Array.from(castSection.querySelectorAll('.character-card.px-reveal')) : [];
        const discRevealNodes = discoverySection ? Array.from(discoverySection.querySelectorAll('.related-card.px-reveal')) : [];
        const epCards = episodeGrid ? Array.from(episodeGrid.querySelectorAll('.episode-card')) : [];

        if (!canAnimateMotion() || typeof IntersectionObserver === 'undefined') {
            document.body.classList.remove('anime-motion-ready');
            [...castRevealNodes, ...discRevealNodes].forEach((n) => n.classList.add('is-revealed', 'is-settled'));
            epCards.forEach((c) => c.classList.remove('px-ep-pending'));
        } else {
            document.body.classList.add('anime-motion-ready');
            const timers = [];

            // 3a. Cast calm vertical fade-in
            if (castRevealNodes.length) {
                const castObs = new IntersectionObserver(
                    (entries) => {
                        entries.forEach((entry) => {
                            if (!entry.isIntersecting) return;
                            const el = entry.target;
                            castObs.unobserve(el);
                            const idx = Number(el.dataset.pxIndex || 0);
                            const cols = getGridColumns(el.closest('[data-parallax-grid]'));
                            const delay = Math.min((idx % cols) * 32, 140);
                            const t1 = setTimeout(() => {
                                el.classList.add('is-revealed');
                                const t2 = setTimeout(() => el.classList.add('is-settled'), 620);
                                timers.push(t2);
                            }, delay);
                            timers.push(t1);
                        });
                    },
                    { rootMargin: '0px 0px -4% 0px', threshold: 0.04 },
                );
                castRevealNodes.forEach((node) => {
                    if (node.classList.contains('is-revealed')) {
                        node.classList.add('is-settled');
                    } else {
                        castObs.observe(node);
                    }
                });
                cleanups.push(() => castObs.disconnect());
            }

            // 3b. More Like This progressive center-scatter (batched per scroll frame)
            if (discRevealNodes.length) {
                let pendingDiscBatch = [];
                let pendingDiscGrid = null;
                let discBatchRaf = null;

                const flushDiscBatch = () => {
                    discBatchRaf = null;
                    if (!pendingDiscBatch.length) return;
                    const batch = pendingDiscBatch;
                    const grid = pendingDiscGrid;
                    pendingDiscBatch = [];
                    pendingDiscGrid = null;
                    batch.sort((a, b) => Number(a.dataset.pxIndex || 0) - Number(b.dataset.pxIndex || 0));
                    scatterRevealBatch(batch, grid, 'discovery', { fromCenter: false });
                };

                const discObs = new IntersectionObserver(
                    (entries) => {
                        entries.forEach((entry) => {
                            if (!entry.isIntersecting) return;
                            const el = entry.target;
                            discObs.unobserve(el);
                            if (el.classList.contains('is-revealed')) return;
                            pendingDiscBatch.push(el);
                            pendingDiscGrid = el.closest('[data-parallax-grid="discovery"]') || pendingDiscGrid;
                        });
                        if (pendingDiscBatch.length && discBatchRaf === null) {
                            discBatchRaf = requestAnimationFrame(flushDiscBatch);
                        }
                    },
                    { rootMargin: '0px 0px 30px 0px', threshold: 0.02 },
                );

                discRevealNodes.forEach((node) => {
                    if (node.closest('[hidden]')) return;
                    if (node.classList.contains('is-revealed')) {
                        node.classList.add('is-settled');
                    } else {
                        discObs.observe(node);
                    }
                });

                cleanups.push(() => {
                    discObs.disconnect();
                    if (discBatchRaf !== null) cancelAnimationFrame(discBatchRaf);
                });
            }

            // 3c. Episodes soft progressive center-scatter for below-the-fold rows
            if (episodeGrid && epCards.length) {
                const vh = window.innerHeight || 900;
                const belowFold = [];
                epCards.forEach((card) => {
                    if (card.hidden) return;
                    const rect = card.getBoundingClientRect();
                    if (rect.top > vh + 40) {
                        card.classList.add('px-ep-pending');
                        belowFold.push(card);
                    }
                });

                if (belowFold.length) {
                    let pendingEpBatch = [];
                    let epBatchRaf = null;

                    const flushEpBatch = () => {
                        epBatchRaf = null;
                        if (!pendingEpBatch.length) return;
                        const batch = pendingEpBatch;
                        pendingEpBatch = [];
                        batch.sort((a, b) => Number(a.dataset.episodeIndex || 0) - Number(b.dataset.episodeIndex || 0));
                        scatterRevealBatch(batch, episodeGrid, 'episodes', { fromCenter: false });
                    };

                    const epObs = new IntersectionObserver(
                        (entries) => {
                            entries.forEach((entry) => {
                                if (!entry.isIntersecting) return;
                                const el = entry.target;
                                epObs.unobserve(el);
                                if (!el.classList.contains('px-ep-pending')) return;
                                pendingEpBatch.push(el);
                            });
                            if (pendingEpBatch.length && epBatchRaf === null) {
                                epBatchRaf = requestAnimationFrame(flushEpBatch);
                            }
                        },
                        { rootMargin: '0px 0px 36px 0px', threshold: 0.02 },
                    );

                    belowFold.forEach((card) => epObs.observe(card));
                    cleanups.push(() => {
                        epObs.disconnect();
                        if (epBatchRaf !== null) cancelAnimationFrame(epBatchRaf);
                    });
                }
            }

            cleanups.push(() => timers.forEach((id) => clearTimeout(id)));
        }

        // 4. Native Lenis-Style Smooth Inertia Scroll + Unified rAF Parallax Engine
        //    When smooth wheel inertia is active, Hero 4-layer parallax runs at scrub: 0
        //    locked directly to the silky interpolated scroll position (zero double-lag).
        const SCROLL_LERP = 0.11;
        const TILT_LERP = 0.12;
        const LENIS_WHEEL_MULT = 1.45;
        const LENIS_DAMPING = 7.8; // velvety Lenis glide (responsive launch, silky momentum stop)
        const DISC_WEIGHTS = [-0.9, 0.7, -0.5, 0.85, -0.75, 0.6, -0.8, 0.55];

        let rafId = null;
        let lastFrameTs = 0;
        let curHeroP = 0;
        let curRx = 0;
        let curRy = 0;
        let targetRx = 0;
        let targetRy = 0;

        let lenisActive = false;
        let lenisRunning = false;
        let lenisCurrentY = window.scrollY || 0;
        let lenisTargetY = lenisCurrentY;
        let lastAppliedScrollY = -1;

        function maxScrollY() {
            return Math.max(0, document.documentElement.scrollHeight - (window.innerHeight || 900));
        }

        function isInsideScrollableOverlay(target) {
            if (!(target instanceof Element)) return false;
            if (
                document.body.classList.contains('metadata-modal-open') ||
                document.querySelector('.spotlight-overlay.open, #spotlightOverlay.active')
            ) {
                return true;
            }
            let node = target;
            while (node && node !== document.body && node !== document.documentElement) {
                const style = getComputedStyle(node);
                const ovY = style.overflowY;
                if ((ovY === 'auto' || ovY === 'scroll') && node.scrollHeight > node.clientHeight + 2) {
                    return true;
                }
                node = node.parentElement;
            }
            return false;
        }

        const onWheel = (event) => {
            if (!canAnimateMotion() || event.ctrlKey || event.metaKey || event.defaultPrevented) return;
            if (Math.abs(event.deltaX) > Math.abs(event.deltaY) * 1.15) return;
            if (isInsideScrollableOverlay(event.target)) return;

            // Normalize deltaMode (0: pixel, 1: line, 2: page)
            let delta = event.deltaY;
            if (event.deltaMode === 1) delta *= 32;
            else if (event.deltaMode === 2) delta *= (window.innerHeight || 900) * 0.85;

            // Let ultra-fine trackpad micro-deltas use native smooth feel if tiny, or smooth-boost all wheel flicks
            event.preventDefault();

            if (!lenisRunning) {
                lenisCurrentY = window.scrollY || 0;
                lenisTargetY = lenisCurrentY;
                lenisRunning = true;
            }
            lenisTargetY = clamp(lenisTargetY + delta * LENIS_WHEEL_MULT, 0, maxScrollY());
            wake();
        };

        if (canAnimateMotion() && !isWebKitGtk) {
            lenisActive = true;
            document.documentElement.classList.add('anibase-lenis-active');
            window.addEventListener('wheel', onWheel, { passive: false });
            cleanups.push(() => {
                lenisActive = false;
                lenisRunning = false;
                document.documentElement.classList.remove('anibase-lenis-active');
                window.removeEventListener('wheel', onWheel);
            });
        }

        const sectionState = {
            discovery: { cur: 0, target: 0 },
        };

        const imageDrift = new WeakMap();

        function getActiveDiscoveryGrid() {
            return discoveryGrids.find((g) => !g.closest('[hidden]')) || null;
        }

        function resetVisuals() {
            if (hero && isLayeredHero) {
                hero.style.setProperty('--px-l1-y', '0px');
                hero.style.setProperty('--px-l1-s', '1');
                hero.style.setProperty('--px-l2-y', '0px');
                hero.style.setProperty('--px-l3-y', '0px');
                hero.style.setProperty('--px-l3-o', '1');
                hero.style.setProperty('--px-l4-y', '0px');
            }
            if (banner) {
                banner.style.setProperty('--hero-bg-y', '0px');
                banner.style.setProperty('--hero-bg-scale', '1');
            }
            if (posterShell) {
                posterShell.style.setProperty('--hero-poster-y', '0px');
                posterShell.style.setProperty('--poster-rx', '0deg');
                posterShell.style.setProperty('--poster-ry', '0deg');
                posterShell.style.setProperty('--sheen-o', '0');
            }
            if (details) {
                details.style.setProperty('--hero-details-y', '0px');
                details.style.setProperty('--hero-details-opacity', '1');
            }
            document.querySelectorAll('.related-card').forEach((el) => {
                el.style.setProperty('--px-col-y', '0px');
            });
            document.querySelectorAll('.episode-thumbnail, .rel-poster-wrapper img').forEach((el) => {
                el.style.setProperty('--px-img-y', '0px');
            });
        }

        function sectionProgress(el) {
            if (!el) return 0;
            const rect = el.getBoundingClientRect();
            const vh = window.innerHeight || 900;
            const center = rect.top + rect.height * 0.5;
            const norm = (center - vh * 0.5) / Math.max(1, vh * 0.85);
            return clamp(norm, -1, 1);
        }

        function updateImageWindowParallax(selector, maxPx) {
            const vh = window.innerHeight || 900;
            const imgs = document.querySelectorAll(selector);
            let maxDelta = 0;

            imgs.forEach((img) => {
                if (img.closest('[hidden]')) return;
                const parent = img.parentElement;
                if (!parent) return;
                const rect = parent.getBoundingClientRect();
                if (rect.bottom < -120 || rect.top > vh + 120) return;

                const norm = ((rect.top + rect.height * 0.5) - vh * 0.5) / Math.max(1, vh * 0.65);
                const clamped = clamp(norm, -1, 1);
                const targetY = -clamped * maxPx;
                const prevY = imageDrift.has(img) ? imageDrift.get(img) : targetY;
                const nextY = prevY + (targetY - prevY) * SCROLL_LERP;
                imageDrift.set(img, nextY);
                img.style.setProperty('--px-img-y', `${nextY.toFixed(2)}px`);

                const delta = Math.abs(targetY - nextY);
                if (delta > maxDelta) maxDelta = delta;
            });

            return maxDelta;
        }

        function applyColumnDrift(gridEl, progress, weights, maxPx) {
            if (!gridEl || gridEl.closest('[hidden]')) return;
            const cols = getGridColumns(gridEl);
            if (cols <= 1) return;
            const items = gridEl.children;
            for (let i = 0; i < items.length; i++) {
                const col = i % cols;
                const w = weights[col % weights.length];
                const y = progress * w * maxPx;
                items[i].style.setProperty('--px-col-y', `${y.toFixed(2)}px`);
            }
        }

        function tick(now) {
            rafId = null;
            if (!canAnimateMotion() || document.hidden) {
                lenisRunning = false;
                lastFrameTs = 0;
                resetVisuals();
                return;
            }

            const ts = typeof now === 'number' ? now : performance.now();
            const dt = lastFrameTs ? Math.min(0.05, Math.max(0.001, (ts - lastFrameTs) / 1000)) : 0.016;
            lastFrameTs = ts;

            let stillMoving = false;

            // Step Lenis-style smooth inertia scroll first so parallax locks directly to live frame position
            if (lenisActive && lenisRunning) {
                const maxY = maxScrollY();
                lenisTargetY = clamp(lenisTargetY, 0, maxY);
                const alpha = 1 - Math.exp(-dt * LENIS_DAMPING);
                lenisCurrentY += (lenisTargetY - lenisCurrentY) * alpha;
                const remaining = Math.abs(lenisTargetY - lenisCurrentY);

                if (remaining < 0.4) {
                    lenisCurrentY = lenisTargetY;
                    lenisRunning = false;
                } else {
                    stillMoving = true;
                }

                lastAppliedScrollY = lenisCurrentY;
                window.scrollTo({ top: lenisCurrentY, behavior: 'instant' });
            }

            if (hero) {
                const rect = hero.getBoundingClientRect();
                const h = Math.max(1, rect.height);
                const targetHeroP = clamp(-rect.top / h, 0, 1);
                // Tight scrub:0 feel while Lenis inertia glides; gentle lerp fallback for scrollbar drag
                curHeroP = lenisRunning
                    ? targetHeroP
                    : curHeroP + (targetHeroP - curHeroP) * SCROLL_LERP;
                curRx += (targetRx - curRx) * TILT_LERP;
                curRy += (targetRy - curRy) * TILT_LERP;

                if (isLayeredHero) {
                    // Full Osmo 4-Layer Parallax (70% / 55% / 36% / 10% across 100svh Hero)
                    const l1Y = curHeroP * h * 0.68;
                    const l1Scale = 1 + curHeroP * 0.08;
                    const l2Y = curHeroP * h * 0.52;
                    const l3Y = curHeroP * h * 0.34;
                    const l3Opacity = clamp(1 - Math.max(0, curHeroP - 0.55) / 0.45, 0.08, 1);
                    const l4Y = curHeroP * h * 0.10;
                    hero.style.setProperty('--px-l1-y', `${l1Y.toFixed(2)}px`);
                    hero.style.setProperty('--px-l1-s', l1Scale.toFixed(4));
                    hero.style.setProperty('--px-l2-y', `${l2Y.toFixed(2)}px`);
                    hero.style.setProperty('--px-l3-y', `${l3Y.toFixed(2)}px`);
                    hero.style.setProperty('--px-l3-o', l3Opacity.toFixed(3));
                    hero.style.setProperty('--px-l4-y', `${l4Y.toFixed(2)}px`);
                } else {
                    if (banner) {
                        const bgY = curHeroP * h * 0.56;
                        const bgScale = 1 + curHeroP * 0.08;
                        banner.style.setProperty('--hero-bg-y', `${bgY.toFixed(2)}px`);
                        banner.style.setProperty('--hero-bg-scale', bgScale.toFixed(4));
                    }
                    if (posterShell) {
                        const posterY = curHeroP * h * 0.16;
                        posterShell.style.setProperty('--hero-poster-y', `${posterY.toFixed(2)}px`);
                        posterShell.style.setProperty('--poster-rx', `${curRx.toFixed(2)}deg`);
                        posterShell.style.setProperty('--poster-ry', `${curRy.toFixed(2)}deg`);
                    }
                    if (details) {
                        const detailsY = curHeroP * h * 0.24;
                        const detailsOpacity = clamp(1 - Math.max(0, curHeroP - 0.52) / 0.48, 0.12, 1);
                        details.style.setProperty('--hero-details-y', `${detailsY.toFixed(2)}px`);
                        details.style.setProperty('--hero-details-opacity', detailsOpacity.toFixed(3));
                    }
                    if (heroPlayBtn) {
                        const playY = curHeroP * h * 0.28;
                        const playOpacity = clamp(1 - curHeroP * 1.4, 0, 1);
                        heroPlayBtn.style.setProperty('--hero-play-y', `${playY.toFixed(2)}px`);
                        heroPlayBtn.style.setProperty('--hero-play-o', playOpacity.toFixed(3));
                    }
                }

                if (
                    Math.abs(targetHeroP - curHeroP) > 0.0008 ||
                    Math.abs(targetRx - curRx) > 0.03 ||
                    Math.abs(targetRy - curRy) > 0.03
                ) {
                    stillMoving = true;
                }
            }

            // Layer C: Discovery subtle column depth drift
            const activeDiscGrid = getActiveDiscoveryGrid();
            if (discoverySection && activeDiscGrid) {
                const t = sectionProgress(discoverySection);
                sectionState.discovery.target = t;
                sectionState.discovery.cur += (t - sectionState.discovery.cur) * SCROLL_LERP;
                applyColumnDrift(activeDiscGrid, sectionState.discovery.cur, DISC_WEIGHTS, 12);
                if (Math.abs(t - sectionState.discovery.cur) > 0.0015) stillMoving = true;
            }

            // Layer B: Inner image window parallax
            let imgDelta = 0;
            if (episodeSection) {
                imgDelta = Math.max(imgDelta, updateImageWindowParallax('#episodeGrid:not(.is-compact-view) .episode-thumbnail', 10));
            }
            if (activeDiscGrid) {
                imgDelta = Math.max(imgDelta, updateImageWindowParallax('#discoverySection .rel-poster-wrapper img', 14));
            }
            if (imgDelta > 0.08) stillMoving = true;

            if (stillMoving) {
                rafId = requestAnimationFrame(tick);
            } else {
                lastFrameTs = 0;
            }
        }

        function wake() {
            if (rafId !== null || document.hidden) return;
            rafId = requestAnimationFrame(tick);
        }

        // Optional Movie Hero poster tilt/sheen
        if (posterShell && finePointer.matches && !reducedMotion.matches) {
            const onMove = (event) => {
                const rect = posterShell.getBoundingClientRect();
                if (!rect.width || !rect.height) return;
                const nx = clamp((event.clientX - rect.left) / rect.width, 0, 1);
                const ny = clamp((event.clientY - rect.top) / rect.height, 0, 1);
                targetRy = (nx - 0.5) * 8;
                targetRx = (0.5 - ny) * 8;
                posterShell.style.setProperty('--sheen-x', `${(nx * 100).toFixed(1)}%`);
                posterShell.style.setProperty('--sheen-y', `${(ny * 100).toFixed(1)}%`);
                posterShell.style.setProperty('--sheen-o', '1');
                wake();
            };
            const onLeave = () => {
                targetRx = 0;
                targetRy = 0;
                posterShell.style.setProperty('--sheen-o', '0');
                wake();
            };
            posterShell.addEventListener('pointermove', onMove);
            posterShell.addEventListener('pointerleave', onLeave);
            cleanups.push(() => {
                posterShell.removeEventListener('pointermove', onMove);
                posterShell.removeEventListener('pointerleave', onLeave);
            });
        }

        // Cast Grid & More Like This Cursor-Tracked Spotlight (delegated, zero per-card listener overhead)
        const castGrid = document.querySelector('.anime-detail-body .character-grid');
        if (castGrid && finePointer.matches && !reducedMotion.matches) {
            const onCastMove = (event) => {
                const card = event.target instanceof Element ? event.target.closest('.character-card') : null;
                if (!card) return;
                const rect = card.getBoundingClientRect();
                if (!rect.width || !rect.height) return;
                card.style.setProperty('--mx', `${(event.clientX - rect.left).toFixed(1)}px`);
                card.style.setProperty('--my', `${(event.clientY - rect.top).toFixed(1)}px`);
            };
            castGrid.addEventListener('pointermove', onCastMove, { passive: true });
            cleanups.push(() => {
                castGrid.removeEventListener('pointermove', onCastMove);
            });
        }

        const spotlightDiscoveryGrids = Array.from(document.querySelectorAll('.anime-detail-body .discovery-grid'));
        if (spotlightDiscoveryGrids.length && finePointer.matches && !reducedMotion.matches) {
            const onDiscMove = (event) => {
                const poster = event.target instanceof Element ? event.target.closest('.rel-poster-wrapper') : null;
                if (!poster) return;
                const rect = poster.getBoundingClientRect();
                if (!rect.width || !rect.height) return;
                poster.style.setProperty('--mx', `${(event.clientX - rect.left).toFixed(1)}px`);
                poster.style.setProperty('--my', `${(event.clientY - rect.top).toFixed(1)}px`);
            };
            spotlightDiscoveryGrids.forEach((g) => g.addEventListener('pointermove', onDiscMove, { passive: true }));
            cleanups.push(() => {
                spotlightDiscoveryGrids.forEach((g) => g.removeEventListener('pointermove', onDiscMove));
            });
        }

        // Episode Thumbnail Cursor Sheen + Magnetic Frosted Play Circle (delegated)
        const episodeSpotlightGrid = document.getElementById('episodeGrid');
        if (episodeSpotlightGrid && finePointer.matches && !reducedMotion.matches) {
            let activeThumb = null;
            const resetThumbMagnet = (thumb) => {
                if (!thumb) return;
                thumb.style.setProperty('--mag-x', '0px');
                thumb.style.setProperty('--mag-y', '0px');
            };
            const onEpMove = (event) => {
                const thumb = event.target instanceof Element ? event.target.closest('.thumbnail-wrapper') : null;
                if (activeThumb && activeThumb !== thumb) {
                    resetThumbMagnet(activeThumb);
                }
                activeThumb = thumb;
                if (!thumb) return;
                const rect = thumb.getBoundingClientRect();
                if (!rect.width || !rect.height) return;
                const x = event.clientX - rect.left;
                const y = event.clientY - rect.top;
                const nx = clamp(x / rect.width, 0, 1) - 0.5;
                const ny = clamp(y / rect.height, 0, 1) - 0.5;
                thumb.style.setProperty('--mx', `${x.toFixed(1)}px`);
                thumb.style.setProperty('--my', `${y.toFixed(1)}px`);
                thumb.style.setProperty('--mag-x', `${(nx * 14).toFixed(1)}px`);
                thumb.style.setProperty('--mag-y', `${(ny * 10).toFixed(1)}px`);
            };
            const onEpLeave = () => {
                resetThumbMagnet(activeThumb);
                activeThumb = null;
            };
            episodeSpotlightGrid.addEventListener('pointermove', onEpMove, { passive: true });
            episodeSpotlightGrid.addEventListener('pointerleave', onEpLeave);
            cleanups.push(() => {
                resetThumbMagnet(activeThumb);
                episodeSpotlightGrid.removeEventListener('pointermove', onEpMove);
                episodeSpotlightGrid.removeEventListener('pointerleave', onEpLeave);
            });
        }

        // Minimal Colophon Back-to-Top button (integrates seamlessly with Lenis smooth scroll)
        const backToTopBtn = document.getElementById('detailBackToTop');
        if (backToTopBtn) {
            const onBackToTop = () => {
                if (lenisActive && canAnimateMotion()) {
                    lenisCurrentY = window.scrollY || 0;
                    lenisTargetY = 0;
                    lenisRunning = true;
                    wake();
                } else {
                    window.scrollTo({
                        top: 0,
                        behavior: reducedMotion.matches ? 'auto' : 'smooth',
                    });
                }
            };
            backToTopBtn.addEventListener('click', onBackToTop);
            cleanups.push(() => backToTopBtn.removeEventListener('click', onBackToTop));
        }

        const onScroll = () => {
            const actualY = window.scrollY || 0;
            // Ignore asynchronous scroll events triggered by our own window.scrollTo()
            if (lenisRunning && lastAppliedScrollY >= 0 && Math.abs(actualY - lastAppliedScrollY) <= 3) {
                return;
            }
            if (!lenisRunning || Math.abs(actualY - lenisCurrentY) > 4) {
                lenisCurrentY = actualY;
                lenisTargetY = actualY;
                lenisRunning = false;
                lastAppliedScrollY = -1;
            }
            wake();
        };
        const onResize = () => {
            syncSynopsisOverflow();
            wake();
        };
        const onMotionPrefChange = () => {
            if (!canAnimateMotion()) {
                document.body.classList.remove('anime-motion-ready');
                [...castRevealNodes, ...discRevealNodes].forEach((n) => n.classList.add('is-revealed', 'is-settled'));
                epCards.forEach((c) => c.classList.remove('px-ep-pending'));
                resetVisuals();
            } else {
                wake();
            }
        };

        window.addEventListener('scroll', onScroll, { passive: true });
        window.addEventListener('resize', onResize, { passive: true });
        if (reducedMotion.addEventListener) {
            reducedMotion.addEventListener('change', onMotionPrefChange);
            isMobile.addEventListener('change', onMotionPrefChange);
        }

        cleanups.push(() => {
            if (rafId !== null) cancelAnimationFrame(rafId);
            window.removeEventListener('scroll', onScroll);
            window.removeEventListener('resize', onResize);
            if (reducedMotion.removeEventListener) {
                reducedMotion.removeEventListener('change', onMotionPrefChange);
                isMobile.removeEventListener('change', onMotionPrefChange);
            }
        });

        wake();

        teardownCurrent = () => {
            cleanups.forEach((fn) => {
                try { fn(); } catch (_) {}
            });
        };
    }

    window.initAnimeHeroMotion = initAnimeHeroMotion;
    window.scatterRevealDiscovery = scatterRevealDiscovery;
    window.scatterRevealEpisodes = scatterRevealEpisodes;

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initAnimeHeroMotion);
    } else {
        initAnimeHeroMotion();
    }
})();
