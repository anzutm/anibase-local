(function () {
    'use strict';

    const reducedMotionQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
    const finePointerQuery = window.matchMedia('(hover: hover) and (pointer: fine)');
    const mobileQuery = window.matchMedia('(max-width: 768px)');
    const isWebKitGtk =
        document.documentElement.classList.contains('is-webkitgtk-shell') ||
        (/Linux/i.test(navigator.userAgent || '') &&
            /AppleWebKit\//i.test(navigator.userAgent || '') &&
            !/Chrome|Chromium|Edg|Firefox|Android|OPR/i.test(navigator.userAgent || ''));

    function clamp(val, min, max) {
        return Math.max(min, Math.min(max, val));
    }

    function canRunRichMotion() {
        return !reducedMotionQuery.matches && !mobileQuery.matches && finePointerQuery.matches;
    }

    /* ======================================================================
       1. Rotating Editorial Eyebrow (Vertical Slot-Roll Text)
       ====================================================================== */

    function initRotatingEyebrow() {
        const container = document.getElementById('moviesRotatingPhrase');
        if (!container) return;

        let phrases = [];
        try {
            const parsed = JSON.parse(container.dataset.phrases || '[]');
            if (Array.isArray(parsed)) {
                phrases = parsed.map((p) => String(p || '').trim()).filter(Boolean);
            }
        } catch (_) {
            phrases = [];
        }
        if (phrases.length < 2) return;

        let idx = 0;
        let timer = null;
        let visible = true;

        function rotateOnce() {
            if (reducedMotionQuery.matches || document.hidden || !visible) return;
            const prevEl = container.querySelector('.movies-phrase-slot.is-current');
            idx = (idx + 1) % phrases.length;

            const nextEl = document.createElement('span');
            nextEl.className = 'movies-phrase-slot is-current is-entering';
            nextEl.textContent = phrases[idx];
            container.appendChild(nextEl);

            if (prevEl) {
                prevEl.classList.remove('is-current', 'is-entering');
                prevEl.classList.add('is-leaving');
                window.setTimeout(() => {
                    if (prevEl.parentNode) prevEl.remove();
                }, 480);
            }
            window.setTimeout(() => {
                nextEl.classList.remove('is-entering');
            }, 560);
        }

        function start() {
            if (timer !== null || reducedMotionQuery.matches) return;
            timer = window.setInterval(rotateOnce, 4200);
        }

        function stop() {
            if (timer !== null) {
                window.clearInterval(timer);
                timer = null;
            }
        }

        if ('IntersectionObserver' in window) {
            new IntersectionObserver((entries) => {
                visible = Boolean(entries[0] && entries[0].isIntersecting);
                if (visible && !document.hidden) start();
                else stop();
            }, { threshold: 0.05 }).observe(container);
        }

        document.addEventListener('visibilitychange', () => {
            if (document.hidden) stop();
            else if (visible) start();
        });

        start();
    }

    /* ======================================================================
       2. Kinetic Masked Word-Reveal & Vertical Odometer Helpers
       ====================================================================== */

    function renderKineticTitle(titleEl, text, animate) {
        if (!titleEl) return;
        const cleanText = String(text || '').trim();
        if (!animate || reducedMotionQuery.matches) {
            titleEl.textContent = cleanText;
            return;
        }
        const words = cleanText.split(/\s+/).filter(Boolean);
        const frag = document.createDocumentFragment();
        words.forEach((word, i) => {
            if (i > 0) frag.appendChild(document.createTextNode(' '));
            const mask = document.createElement('span');
            mask.className = 'movies-word-mask';
            const inner = document.createElement('span');
            inner.className = 'movies-word-inner';
            inner.style.setProperty('--word-i', String(i));
            inner.textContent = word;
            mask.appendChild(inner);
            frag.appendChild(mask);
        });
        titleEl.textContent = '';
        titleEl.appendChild(frag);
    }

    function rollOdometer(odoWrap, nextLabel, direction, animate) {
        if (!odoWrap) return;
        const currentEl = odoWrap.querySelector('.movies-odo-val:not(.is-out-up):not(.is-out-down)');
        if (currentEl && currentEl.textContent === nextLabel) return;

        if (!animate || reducedMotionQuery.matches || !currentEl) {
            odoWrap.textContent = '';
            const span = document.createElement('span');
            span.className = 'movies-odo-val';
            span.textContent = nextLabel;
            odoWrap.appendChild(span);
            return;
        }

        const dirUp = direction >= 0;
        currentEl.classList.remove('is-in-up', 'is-in-down');
        currentEl.classList.add(dirUp ? 'is-out-up' : 'is-out-down');

        const nextEl = document.createElement('span');
        nextEl.className = `movies-odo-val ${dirUp ? 'is-in-up' : 'is-in-down'}`;
        nextEl.textContent = nextLabel;
        odoWrap.appendChild(nextEl);

        window.setTimeout(() => {
            if (currentEl.parentNode) currentEl.remove();
            nextEl.classList.remove('is-in-up', 'is-in-down');
        }, 380);
    }

    /* ======================================================================
       3. Interactive Continuous-Glide Curved 3D Theatrical Stage
       ====================================================================== */

    function initTheatricalStage() {
        const hero = document.getElementById('moviesTiltedHero');
        const viewport = document.getElementById('moviesTiltedViewport');
        const stage = document.getElementById('moviesTiltedStage');
        if (!hero || !viewport || !stage) return;

        const SLICES = isWebKitGtk ? 10 : 16;
        const CAMERA = 1.6;
        const MAX_WIDTH = 56;

        const tileHeight = Math.max(24, Number(hero.dataset.tghTileHeight) || 54);
        const aspectRatio = Math.max(0.8, Number(hero.dataset.tghAspect) || (16 / 9));
        const gap = Math.max(2, Number(hero.dataset.tghGap) || 7);
        const axis = Math.max(25, Math.min(75, Number(hero.dataset.tghAxis) || 50));
        const curve = Math.min(84, Math.max(15, Number(hero.dataset.tghCurve) || 70));
        const fade = Math.max(0, Math.min(28, Number(hero.dataset.tghFade) || 13));
        const bend = (curve * Math.PI) / 180;

        let films = [];
        let initialFile = '';
        const dataEl = document.getElementById('moviesHeroStageData');
        if (dataEl && dataEl.textContent) {
            try {
                const parsed = JSON.parse(dataEl.textContent);
                if (parsed && Array.isArray(parsed.films)) {
                    films = parsed.films;
                    initialFile = parsed.initialFile || '';
                }
            } catch (_) {
                films = [];
            }
        }

        // Single-fetch coalesced image cache (prevents 16x duplicate requests & ffmpeg 503 busy locks)
        const resolvedUrlCache = new Map();
        const inFlightImageLoads = new Map();
        const decodedImageRefs = new Map();
        const MAX_DECODED_IMAGE_REFS = 24;

        function retainDecodedImage(url, img) {
            if (!url || !img) return;
            if (decodedImageRefs.has(url)) {
                decodedImageRefs.delete(url);
            }
            decodedImageRefs.set(url, img);
            while (decodedImageRefs.size > MAX_DECODED_IMAGE_REFS) {
                const oldestKey = decodedImageRefs.keys().next().value;
                decodedImageRefs.delete(oldestKey);
            }
        }

        function loadSingleUrl(url, highPriority) {
            return new Promise((resolve) => {
                if (!url) {
                    resolve(null);
                    return;
                }
                const img = new Image();
                img.decoding = 'async';
                if (highPriority && 'fetchPriority' in img) {
                    img.fetchPriority = 'high';
                }
                let settled = false;
                const finish = (ok) => {
                    if (settled) return;
                    settled = true;
                    if (!ok) {
                        resolve(null);
                        return;
                    }
                    retainDecodedImage(url, img);
                    if (typeof img.decode === 'function') {
                        img.decode().catch(() => {}).finally(() => resolve(url));
                    } else {
                        resolve(url);
                    }
                };
                img.onload = () => finish(true);
                img.onerror = () => finish(false);
                img.src = url;
                if (img.complete && img.naturalWidth > 0) {
                    finish(true);
                }
            });
        }

        function loadFilmStill(film, highPriority) {
            if (!film) return Promise.resolve(null);
            const key = film.file || film.stillUrl;
            if (resolvedUrlCache.has(key)) {
                return Promise.resolve(resolvedUrlCache.get(key));
            }
            if (inFlightImageLoads.has(key)) {
                return inFlightImageLoads.get(key);
            }
            const promise = loadSingleUrl(film.stillUrl, highPriority).then((okUrl) => {
                if (okUrl) return okUrl;
                return film.posterUrl ? loadSingleUrl(film.posterUrl, highPriority) : null;
            }).then((finalUrl) => {
                if (finalUrl) resolvedUrlCache.set(key, finalUrl);
                inFlightImageLoads.delete(key);
                return finalUrl;
            });
            inFlightImageLoads.set(key, promise);
            return promise;
        }

        function cssBgUrl(url) {
            return `url("${String(url).replace(/["\\]/g, '\\$&')}")`;
        }

        const bleedImg = document.getElementById('moviesStageBleedImg');
        const ghostMark = document.getElementById('moviesGhostWatermark');
        const stageTicks = Array.from(document.querySelectorAll('[data-stage-tick]'));
        const nowShowingBox = document.getElementById('moviesNowShowing');
        const nowTitle = document.getElementById('nowShowingTitle');
        const nowMeta = document.getElementById('nowShowingMeta');
        const nowOdo = document.getElementById('nowShowingOdo');
        const nowWatchBtn = document.getElementById('nowShowingWatchBtn');
        const nowDetailBtn = document.getElementById('nowShowingDetailBtn');
        const prevBtn = document.getElementById('moviesStagePrev');
        const nextBtn = document.getElementById('moviesStageNext');

        const count = films.length;
        let activeIndex = 0;
        if (count > 0 && initialFile) {
            const idx = films.findIndex((f) => f.file === initialFile);
            if (idx >= 0) activeIndex = idx;
        }

        const GLIDE_SECONDS_PER_TILE = Math.max(2.5, Number(hero.dataset.tghSpeed) || 5.0);
        let targetStep = activeIndex;
        let currentStep = activeIndex;
        let lastRoundedStep = activeIndex;
        let isSnapping = false;
        let glideVelocity = 0;
        let lastFrameTime = 0;
        let rafId = null;
        let isDragging = false;
        let isHovered = false;
        let dragStartX = 0;
        let dragStartStep = 0;
        let dragMoved = false;
        let inView = true;
        let isScrolling = false;
        let scrollTimer = null;

        function mod(n, m) {
            return ((n % m) + m) % m;
        }

        function formatTwo(n) {
            return String(n).padStart(2, '0');
        }

        function updateNowShowing(index, animate, direction) {
            if (!count) return;
            const wrapped = mod(index, count);
            const film = films[wrapped];
            if (!film) return;

            renderKineticTitle(nowTitle, film.title, animate);
            rollOdometer(nowOdo, formatTwo(wrapped + 1), direction, animate);
            if (nowWatchBtn) nowWatchBtn.href = film.watchUrl;
            if (nowDetailBtn) nowDetailBtn.href = film.detailUrl;

            if (nowMeta) {
                const parts = [];
                if (film.year) parts.push(`<span>${film.year}</span>`);
                if (film.duration) parts.push(`<span>${film.duration} min</span>`);
                if (film.score) parts.push(`<span class="movies-now-score">&#9733; ${(Number(film.score) / 10).toFixed(1)}</span>`);
                if (Array.isArray(film.genres) && film.genres.length) {
                    parts.push(`<span>${film.genres.slice(0, 3).join(' / ')}</span>`);
                }
                nowMeta.innerHTML = parts.join('');
                if (animate && !reducedMotionQuery.matches) {
                    nowMeta.classList.remove('is-meta-anim');
                    void nowMeta.offsetWidth;
                    nowMeta.classList.add('is-meta-anim');
                }
            }

            if (bleedImg && film.stillUrl && bleedImg.dataset.src !== film.stillUrl) {
                bleedImg.dataset.src = film.stillUrl;
                bleedImg.src = film.stillUrl;
            }

            if (ghostMark) {
                const nextNum = formatTwo(wrapped + 1);
                if (ghostMark.textContent !== nextNum) {
                    if (animate && !reducedMotionQuery.matches) {
                        ghostMark.classList.add('is-switching');
                        window.setTimeout(() => {
                            ghostMark.textContent = nextNum;
                            ghostMark.classList.remove('is-switching');
                        }, 130);
                    } else {
                        ghostMark.textContent = nextNum;
                    }
                }
            }

            if (stageTicks.length) {
                stageTicks.forEach((tickBtn, idx) => {
                    const isActive = idx === wrapped;
                    tickBtn.classList.toggle('is-active', isActive);
                    tickBtn.setAttribute('aria-selected', String(isActive));
                });
            }
        }

        function arc(rad) {
            return (CAMERA - 1 + Math.cos(rad)) / (2 * CAMERA * Math.sin(rad));
        }

        function measure(width, height) {
            const h = Math.min(
                (tileHeight / 100) * height,
                ((MAX_WIDTH / 100) * width) / aspectRatio
            );
            const radius = width * arc(bend);
            if (!(h > 0) || !(radius > 0)) {
                return { unit: 0, pitch: 24, limit: 80, halfVisible: 2, tilePxW: 320 };
            }
            const deg = (rad) => (rad * 180) / Math.PI;
            const unit = deg(h / radius);
            const pitch = (aspectRatio + gap / 100) * unit;
            const limit = deg(bend) + (aspectRatio * unit) / 2;
            const halfVisible = Math.min(4, Math.max(2, Math.ceil(limit / pitch)));
            return {
                unit: +unit.toFixed(4),
                pitch: +pitch.toFixed(4),
                limit: +limit.toFixed(4),
                halfVisible,
                tilePxW: h * aspectRatio,
            };
        }

        const r = 100 * arc(bend);
        const radiusExpr = `${+r.toFixed(3)}cqw`;
        const maxWidthUnit = +(MAX_WIDTH / aspectRatio).toFixed(4);
        const share = aspectRatio / SLICES;

        function u(n) {
            return `calc(${+n.toFixed(4)} * min(${tileHeight}cqh, ${maxWidthUnit}cqw))`;
        }

        function turn(deg) {
            return `translateZ(${radiusExpr}) rotateY(${+deg.toFixed(4)}deg) translateZ(-${radiusExpr})`;
        }

        const maskExpr = `linear-gradient(90deg, transparent, #000 ${fade}%, #000 ${100 - fade}%, transparent)`;
        stage.style.perspective = `${+(r * CAMERA).toFixed(3)}cqw`;
        stage.style.perspectiveOrigin = `50% ${axis}%`;
        stage.style.maskImage = maskExpr;
        stage.style.webkitMaskImage = maskExpr;

        let layout = null;
        let slotPool = [];

        function setSlotFilm(slot, filmIndex, highPriority) {
            if (!count) return;
            const wrapped = mod(filmIndex, count);
            if (slot.filmIndex === wrapped) return;
            slot.filmIndex = wrapped;
            const film = films[wrapped];
            const key = film.file || film.stillUrl;
            slot.el.dataset.filmIndex = String(wrapped);
            slot.el.setAttribute('aria-label', film.title);

            if (resolvedUrlCache.has(key)) {
                slot.el.style.setProperty('--tile-bg', cssBgUrl(resolvedUrlCache.get(key)));
                slot.el.classList.remove('is-loading');
                slot.el.classList.add('is-loaded');
                return;
            }

            // Synchronous browser-cache probe: paint cached hero stills on frame 0 with zero shimmer flicker
            if (film.stillUrl) {
                const probe = new Image();
                probe.src = film.stillUrl;
                if (probe.complete && probe.naturalWidth > 0) {
                    retainDecodedImage(film.stillUrl, probe);
                    resolvedUrlCache.set(key, film.stillUrl);
                    slot.el.style.setProperty('--tile-bg', cssBgUrl(film.stillUrl));
                    slot.el.classList.remove('is-loading');
                    slot.el.classList.add('is-loaded');
                    return;
                }
            }

            slot.el.classList.remove('is-loaded');
            slot.el.classList.add('is-loading');
            loadFilmStill(film, Boolean(highPriority)).then((finalUrl) => {
                if (slot.filmIndex !== wrapped) return;
                if (finalUrl) {
                    slot.el.style.setProperty('--tile-bg', cssBgUrl(finalUrl));
                    slot.el.classList.add('is-loaded');
                }
                slot.el.classList.remove('is-loading');
            });
        }

        function buildSlots(nextLayout) {
            const { unit, halfVisible } = nextLayout;
            const slotOffsets = [];
            if (count === 1) {
                slotOffsets.push(0);
            } else {
                const span = count > 0 ? Math.min(halfVisible, Math.max(2, Math.floor((count - 1) / 2) + 1)) : 2;
                for (let o = -span; o <= span; o++) slotOffsets.push(o);
            }

            const fragment = document.createDocumentFragment();
            const tileWidth = u(aspectRatio);
            const tileHeightExpr = u(1);
            const tileLeft = `calc(50% - ${u(aspectRatio / 2)})`;
            const tileTop = `calc(${axis}% - ${u(0.5)})`;
            const sliceLeft = u((aspectRatio - share) / 2);

            slotPool = slotOffsets.map((offset) => {
                const tileEl = document.createElement('div');
                tileEl.className = 'tgh-tile';
                tileEl.style.left = tileLeft;
                tileEl.style.top = tileTop;
                tileEl.style.width = tileWidth;
                tileEl.style.height = tileHeightExpr;
                tileEl.tabIndex = count > 1 ? 0 : -1;
                tileEl.setAttribute('role', 'button');

                for (let k = 0; k < SLICES; k++) {
                    const sliceEl = document.createElement('div');
                    let cls = 'tgh-slice';
                    if (k === 0) cls += ' tgh-slice--first';
                    if (k === SLICES - 1) cls += ' tgh-slice--last';
                    if (!count) cls += ' tgh-slice--placeholder';
                    sliceEl.className = cls;
                    sliceEl.style.left = sliceLeft;
                    sliceEl.style.width = k === SLICES - 1 ? u(share) : `calc(${u(share)} + 2px)`;
                    sliceEl.style.height = tileHeightExpr;
                    sliceEl.style.transform = turn((aspectRatio / 2 - (k + 0.5) * share) * unit);

                    if (count > 0) {
                        const bgEl = document.createElement('div');
                        bgEl.className = 'tgh-slice-bg';
                        bgEl.style.left = u(-k * share);
                        bgEl.style.width = tileWidth;
                        bgEl.style.height = tileHeightExpr;
                        sliceEl.appendChild(bgEl);
                    }
                    tileEl.appendChild(sliceEl);
                }

                const slotObj = { offset, el: tileEl, filmIndex: -1 };

                tileEl.addEventListener('click', () => {
                    if (dragMoved || count <= 1) return;
                    const roundedCenter = Math.round(currentStep);
                    const delta = slotObj.offset;
                    if (delta === 0) {
                        const currentFilm = films[mod(roundedCenter, count)];
                        if (currentFilm && currentFilm.detailUrl) {
                            if (typeof window.AniBaseNavigate === 'function') {
                                window.AniBaseNavigate(currentFilm.detailUrl, { dir: 'forward' });
                            } else {
                                window.location.href = currentFilm.detailUrl;
                            }
                        }
                        return;
                    }
                    goToStep(roundedCenter + delta);
                });

                tileEl.addEventListener('keydown', (event) => {
                    if (event.key === 'Enter' || event.key === ' ') {
                        event.preventDefault();
                        tileEl.click();
                    }
                });

                fragment.appendChild(tileEl);
                return slotObj;
            });

            stage.textContent = '';
            stage.appendChild(fragment);
            stage.classList.add('is-ready');
            positionSlots();
        }

        function positionSlots() {
            if (!layout || !slotPool.length) return;
            const { pitch, limit } = layout;
            const baseStep = Math.round(currentStep);

            slotPool.forEach((slot) => {
                const slotStep = baseStep + slot.offset;
                const relSteps = slotStep - currentStep;
                const angle = relSteps * pitch;
                const dist = Math.abs(relSteps);

                if (count > 0) {
                    setSlotFilm(slot, slotStep, dist <= 1.2);
                }

                const isHidden = Math.abs(angle) > limit + pitch * 0.45;
                slot.el.style.visibility = isHidden ? 'hidden' : 'visible';
                slot.el.style.transform = turn(angle);
                slot.el.style.zIndex = String(Math.round(100 - dist * 20));

                const isCenter = dist < 0.42;
                slot.el.classList.toggle('is-active', isCenter);
                slot.el.classList.toggle('is-side', !isCenter);

                // Dim side tiles purely via brightness/saturation on child imgs (preserves pure 3D)
                const focusBrightness = Math.max(0.36, 1.02 - Math.min(1.5, dist) * 0.44);
                const focusSaturate = Math.max(0.74, 1.06 - Math.min(1.4, dist) * 0.22);
                slot.el.style.setProperty('--slot-brightness', focusBrightness.toFixed(3));
                slot.el.style.setProperty('--slot-saturate', focusSaturate.toFixed(3));
            });
        }

        function syncActiveFromStep(animate) {
            if (count <= 0) return;
            const rounded = Math.round(currentStep);
            const centerIdx = mod(rounded, count);
            if (centerIdx !== activeIndex) {
                const direction = rounded >= lastRoundedStep ? 1 : -1;
                lastRoundedStep = rounded;
                activeIndex = centerIdx;
                updateNowShowing(activeIndex, animate, direction);
            }
        }

        function canAutoGlide() {
            return (
                count > 1 &&
                inView &&
                !document.hidden &&
                !window.__ANIBASE_VT_ACTIVE &&
                !reducedMotionQuery.matches &&
                !isDragging &&
                !isHovered &&
                !isSnapping
            );
        }

        function tick(now) {
            rafId = null;
            if (!layout) return;

            const dt = lastFrameTime ? Math.min(0.05, Math.max(0.001, (now - lastFrameTime) / 1000)) : 0.016;
            lastFrameTime = now;

            if (isDragging) {
                positionSlots();
                syncActiveFromStep(true);
                return;
            }

            if (isSnapping) {
                const diff = targetStep - currentStep;
                if (reducedMotionQuery.matches || Math.abs(diff) < 0.0025) {
                    currentStep = targetStep;
                    isSnapping = false;
                    glideVelocity = 0;
                    positionSlots();
                    syncActiveFromStep(true);
                } else {
                    currentStep += diff * Math.min(1, dt * 9.5);
                    positionSlots();
                    syncActiveFromStep(true);
                    rafId = window.requestAnimationFrame(tick);
                    return;
                }
            }

            const desiredVelocity = canAutoGlide() ? (1 / GLIDE_SECONDS_PER_TILE) : 0;
            glideVelocity += (desiredVelocity - glideVelocity) * Math.min(1, dt * 5.5);

            if (glideVelocity > 0.0004 || desiredVelocity > 0) {
                currentStep += glideVelocity * dt;
                targetStep = Math.round(currentStep);
                positionSlots();
                syncActiveFromStep(true);
                rafId = window.requestAnimationFrame(tick);
            } else {
                glideVelocity = 0;
                lastFrameTime = 0;
            }
        }

        function scheduleTick() {
            if (rafId !== null) return;
            lastFrameTime = 0;
            rafId = window.requestAnimationFrame(tick);
        }

        function goToStep(nextStep) {
            if (count <= 1) return;
            const roundedNext = Math.round(nextStep);
            const direction = roundedNext >= lastRoundedStep ? 1 : -1;
            targetStep = roundedNext;
            lastRoundedStep = roundedNext;
            isSnapping = true;
            const nextIndex = mod(targetStep, count);
            if (nextIndex !== activeIndex) {
                activeIndex = nextIndex;
                updateNowShowing(activeIndex, true, direction);
            }
            scheduleTick();
        }

        if (prevBtn) {
            prevBtn.addEventListener('click', () => goToStep((isSnapping ? targetStep : Math.round(currentStep)) - 1));
        }
        if (nextBtn) {
            nextBtn.addEventListener('click', () => goToStep((isSnapping ? targetStep : Math.round(currentStep)) + 1));
        }

        // Interactive Filmstrip Chapter Ticks — shortest-path step jump on the cylinder
        stageTicks.forEach((tickBtn) => {
            tickBtn.addEventListener('click', () => {
                if (count <= 1) return;
                const desiredIdx = Number(tickBtn.dataset.stageTick);
                if (!Number.isFinite(desiredIdx)) return;
                const base = Math.round(currentStep);
                const curIdx = mod(base, count);
                let delta = desiredIdx - curIdx;
                if (delta > count / 2) delta -= count;
                if (delta < -count / 2) delta += count;
                goToStep(base + delta);
            });
        });

        // Pause slideshow ONLY when pointer is directly over a curved hero banner tile (.tgh-tile)
        function setTileHover(overTile) {
            if (isHovered === overTile) return;
            isHovered = overTile;
            if (!isHovered && canAutoGlide()) scheduleTick();
        }

        stage.addEventListener('pointerover', (event) => {
            if (event.pointerType === 'touch') return;
            setTileHover(Boolean(event.target && event.target.closest('.tgh-tile')));
        });

        stage.addEventListener('pointerout', (event) => {
            if (event.pointerType === 'touch') return;
            const nextEl = event.relatedTarget;
            setTileHover(Boolean(nextEl instanceof Element && nextEl.closest('.tgh-tile')));
        });

        viewport.addEventListener('pointerleave', () => {
            setTileHover(false);
        });

        if (count > 1) {
            viewport.addEventListener('pointerdown', (event) => {
                if (event.target.closest('button')) return;
                if (event.button !== 0 && event.pointerType === 'mouse') return;
                isDragging = true;
                isSnapping = false;
                glideVelocity = 0;
                dragMoved = false;
                dragStartX = event.clientX;
                dragStartStep = currentStep;
                viewport.classList.add('is-dragging');
                try {
                    viewport.setPointerCapture(event.pointerId);
                } catch (_) {
                    // Ignore capture errors on synthetic events.
                }
            });

            viewport.addEventListener('pointermove', (event) => {
                if (!isDragging || !layout) return;
                const dx = event.clientX - dragStartX;
                if (Math.abs(dx) > 6) dragMoved = true;
                const stepScale = Math.max(220, layout.tilePxW * 0.92);
                currentStep = dragStartStep - dx / stepScale;
                positionSlots();
                syncActiveFromStep(true);
            });

            const endDrag = (event) => {
                if (!isDragging) return;
                isDragging = false;
                viewport.classList.remove('is-dragging');
                try {
                    if (event && event.pointerId !== undefined) {
                        viewport.releasePointerCapture(event.pointerId);
                    }
                } catch (_) {
                    // Ignore.
                }
                targetStep = Math.round(currentStep);
                isSnapping = true;
                syncActiveFromStep(true);
                scheduleTick();
                window.setTimeout(() => { dragMoved = false; }, 60);
            };

            viewport.addEventListener('pointerup', endDrag);
            viewport.addEventListener('pointercancel', endDrag);

            window.addEventListener('keydown', (event) => {
                if (!inView || isScrolling) return;
                const tag = document.activeElement ? document.activeElement.tagName : '';
                if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
                if (event.key === 'ArrowLeft') {
                    event.preventDefault();
                    goToStep((isSnapping ? targetStep : Math.round(currentStep)) - 1);
                } else if (event.key === 'ArrowRight') {
                    event.preventDefault();
                    goToStep((isSnapping ? targetStep : Math.round(currentStep)) + 1);
                }
            });
        }

        function handleMeasure(width, height) {
            if (!(width > 0) || !(height > 0)) return;
            const next = measure(width, height);
            if (
                layout &&
                layout.unit === next.unit &&
                layout.pitch === next.pitch &&
                layout.halfVisible === next.halfVisible
            ) {
                layout.tilePxW = next.tilePxW;
                return;
            }
            layout = next;
            buildSlots(next);
            if (canAutoGlide()) scheduleTick();
        }

        // Measure & mount 3D curved slots synchronously before first paint (eliminates blank View Transition snapshot!)
        const initialRect = viewport.getBoundingClientRect();
        if (initialRect.width > 0 && initialRect.height > 0) {
            handleMeasure(initialRect.width, initialRect.height);
        }

        if ('ResizeObserver' in window) {
            const ro = new ResizeObserver((entries) => {
                const entry = entries[0];
                if (!entry) return;
                handleMeasure(entry.contentRect.width, entry.contentRect.height);
            });
            ro.observe(viewport);
        } else if (!layout) {
            handleMeasure(initialRect.width || 1200, initialRect.height || 420);
        }

        if ('IntersectionObserver' in window) {
            new IntersectionObserver(
                (entries) => {
                    inView = Boolean(entries[0] && entries[0].isIntersecting);
                    if (canAutoGlide()) scheduleTick();
                },
                { threshold: 0.05 }
            ).observe(hero);
        }

        window.addEventListener('scroll', () => {
            isScrolling = true;
            window.clearTimeout(scrollTimer);
            scrollTimer = window.setTimeout(() => {
                isScrolling = false;
            }, 140);
        }, { passive: true });

        window.addEventListener('anibase:vt-finish', () => {
            if (canAutoGlide() || isSnapping) {
                scheduleTick();
            }
        });

        document.addEventListener('visibilitychange', () => {
            if (document.hidden && rafId !== null) {
                window.cancelAnimationFrame(rafId);
                rafId = null;
                lastFrameTime = 0;
            } else if (!document.hidden && (canAutoGlide() || isSnapping)) {
                scheduleTick();
            }
        });

        if (typeof reducedMotionQuery.addEventListener === 'function') {
            reducedMotionQuery.addEventListener('change', () => {
                if (canAutoGlide()) scheduleTick();
            });
        }

        updateNowShowing(activeIndex, false, 1);

        // Priority Staged Preload: fetch visible center 3 first, then preload remaining 2-by-2 when idle
        if (count > 1) {
            const priorityIndexes = [activeIndex, mod(activeIndex + 1, count), mod(activeIndex - 1, count)];
            const seen = new Set(priorityIndexes);
            const restQueue = [];
            for (let step = 2; step < count; step++) {
                const idx = mod(activeIndex + step, count);
                if (!seen.has(idx)) {
                    seen.add(idx);
                    restQueue.push(idx);
                }
            }

            Promise.all(priorityIndexes.map((idx) => loadFilmStill(films[idx], true))).then(() => {
                let cursor = 0;
                const pumpNextWave = () => {
                    if (cursor >= restQueue.length) return;
                    const batch = restQueue.slice(cursor, cursor + 2);
                    cursor += batch.length;
                    Promise.all(batch.map((idx) => loadFilmStill(films[idx], false))).then(() => {
                        if (cursor >= restQueue.length) return;
                        if ('requestIdleCallback' in window) {
                            window.requestIdleCallback(pumpNextWave, { timeout: 1200 });
                        } else {
                            window.setTimeout(pumpNextWave, 220);
                        }
                    });
                };
                if ('requestIdleCallback' in window) {
                    window.requestIdleCallback(pumpNextWave, { timeout: 800 });
                } else {
                    window.setTimeout(pumpNextWave, 280);
                }
            });
        }
    }

    /* ======================================================================
       4. Center-Scatter Choreography (Grid 16:9 Bloom & Index Cascade)
       ====================================================================== */

    const activeScatterAnims = new WeakMap();

    function cancelScatterAnim(el) {
        const prev = activeScatterAnims.get(el);
        if (prev) {
            try { prev.cancel(); } catch (_) {}
            activeScatterAnims.delete(el);
        }
    }

    function scatterRevealCards(cardList, gridEl, { fromCenter = true } = {}) {
        const visibleCards = Array.from(cardList).filter((el) => el && !el.hidden);
        if (!visibleCards.length) return;

        if (!canRunRichMotion() || typeof visibleCards[0].animate !== 'function') {
            visibleCards.forEach((el) => el.classList.remove('px-scatter-pending'));
            return;
        }

        const mode = gridEl && gridEl.dataset.viewMode === 'list' ? 'list' : 'grid';
        const vh = window.innerHeight || 900;
        const gridRect = gridEl ? gridEl.getBoundingClientRect() : null;

        let originX = (window.innerWidth || 1280) * 0.5;
        let originY = vh * 0.54;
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

        // Batch-read all geometry before mutating/animating to prevent layout thrash
        const measured = visibleCards.map((el, i) => {
            cancelScatterAnim(el);
            const rect = el.getBoundingClientRect();
            const cx = rect.left + rect.width * 0.5;
            const cy = rect.top + rect.height * 0.5;

            if (mode === 'list') {
                const side = i % 2 === 0 ? -1 : 1;
                const dx = side * (24 + (i % 3) * 8);
                const dy = clamp((originY - cy) * 0.16, -42, 42) + 18;
                return { el, dx, dy, rot: 0, startScale: 0.985, duration: 540, delay: Math.min(i * 22, 260) };
            }

            const dx = clamp((originX - cx) * 0.36, -200, 200);
            const dy = clamp((originY - cy) * 0.26, -110, 110);
            const rot = clamp(((cx - originX) / 620) * -1.4, -1.4, 1.4);
            return { el, dx, dy, rot, startScale: 0.94, duration: 660, delay: Math.min(i * 34, 280) };
        });

        measured.forEach(({ el, dx, dy, rot, startScale, duration, delay }) => {
            el.classList.remove('px-scatter-pending');
            const anim = el.animate(
                [
                    {
                        transform: `translate3d(${dx.toFixed(1)}px, ${dy.toFixed(1)}px, 0) rotate(${rot.toFixed(2)}deg) scale(${startScale})`,
                        opacity: 0,
                        filter: 'blur(4px)',
                    },
                    {
                        transform: 'translate3d(0, 0, 0) rotate(0deg) scale(1)',
                        opacity: 1,
                        filter: 'blur(0px)',
                    },
                ],
                {
                    duration,
                    delay,
                    easing: 'cubic-bezier(0.16, 1, 0.3, 1)',
                    fill: 'backwards',
                }
            );
            activeScatterAnims.set(el, anim);
            anim.onfinish = () => {
                if (activeScatterAnims.get(el) === anim) activeScatterAnims.delete(el);
            };
        });
    }

    /* ======================================================================
       5. Cursor-Tracked Glass Sheen (Grid), Tactile Row Spotlight &
          Floating Kinetic Preview Card (Index Mode)
       ====================================================================== */

    const grid = document.getElementById('moviesGrid');
    const previewCard = document.getElementById('moviesIndexPreview');
    const previewImg = document.getElementById('moviesPreviewImg');
    const previewScore = document.getElementById('moviesPreviewScore');
    const previewTitle = document.getElementById('moviesPreviewTitle');
    const previewSynopsis = document.getElementById('moviesPreviewSynopsis');
    const previewMeta = document.getElementById('moviesPreviewMeta');

    document.querySelectorAll('.movie-still-art[data-fallback-src]').forEach((imgEl) => {
        const frame = imgEl.closest('.movie-still-frame');
        const markLoaded = () => {
            if (frame) {
                frame.classList.remove('is-loading');
                frame.classList.remove('is-broken');
            }
        };
        const handleBroken = () => {
            const fallback = imgEl.dataset.fallbackSrc;
            if (fallback && imgEl.dataset.fbTried !== '1') {
                imgEl.dataset.fbTried = '1';
                imgEl.src = fallback;
            } else if (frame) {
                frame.classList.remove('is-loading');
                frame.classList.add('is-broken');
            }
        };

        imgEl.addEventListener('load', () => {
            if (imgEl.naturalWidth > 0) {
                markLoaded();
            } else {
                handleBroken();
            }
        });
        imgEl.addEventListener('error', handleBroken);

        if (imgEl.complete) {
            if (imgEl.naturalWidth > 0) {
                markLoaded();
            } else {
                handleBroken();
            }
        } else if (frame) {
            frame.classList.add('is-loading');
        }
    });

    if (previewImg) {
        const previewMedia = previewImg.closest('.movies-preview-media');
        previewImg.addEventListener('load', () => {
            if (previewMedia && previewImg.naturalWidth > 0) {
                previewMedia.classList.remove('is-broken');
            }
        });
        previewImg.addEventListener('error', () => {
            const fb = previewImg.dataset.fallbackSrc;
            if (fb && previewImg.dataset.fbTried !== '1') {
                previewImg.dataset.fbTried = '1';
                previewImg.src = fb;
            } else if (previewMedia) {
                previewMedia.classList.add('is-broken');
            }
        });
    }

    let previewActiveCard = null;
    let previewVisible = false;
    let previewRaf = null;
    let prevCurX = 0;
    let prevCurY = 0;
    let prevTargetX = 0;
    let prevTargetY = 0;
    let prevTilt = 0;

    function hideIndexPreview() {
        previewActiveCard = null;
        previewVisible = false;
        if (previewCard) previewCard.classList.remove('is-visible');
    }

    function updatePreviewCardData(card) {
        if (!card || !previewCard) return;
        const still = card.dataset.movieStill || '';
        const poster = card.dataset.moviePoster || '';
        const title = card.dataset.movieDisplay || '';
        const synopsis = card.dataset.movieSynopsis || '';
        const year = Number(card.dataset.movieYear) || 0;
        const duration = Number(card.dataset.movieDuration) || 0;
        const score = Number(card.dataset.movieScore) || 0;

        if (previewImg && still && previewImg.dataset.src !== still) {
            previewImg.dataset.src = still;
            previewImg.dataset.fallbackSrc = poster;
            previewImg.dataset.fbTried = '0';
            const pm = previewImg.closest('.movies-preview-media');
            if (pm) pm.classList.remove('is-broken');
            previewImg.src = still;
            previewImg.alt = '';
        }
        if (previewTitle) previewTitle.textContent = title;
        if (previewSynopsis) previewSynopsis.textContent = synopsis;
        if (previewScore) previewScore.textContent = score > 0 ? `★ ${(score / 10).toFixed(1)}` : '';
        if (previewMeta) {
            const bits = [];
            if (year) bits.push(String(year));
            if (duration) bits.push(`${duration} min`);
            previewMeta.textContent = bits.join(' · ');
        }
    }

    function computePreviewTarget(clientX, clientY) {
        const vw = window.innerWidth || 1280;
        const vh = window.innerHeight || 800;
        const cardW = 272;
        const cardH = previewCard ? (previewCard.offsetHeight || 240) : 240;
        const offsetX = 28;
        const offsetY = -cardH * 0.45;
        let x = clientX + offsetX;
        if (x + cardW + 16 > vw) {
            x = Math.max(16, clientX - cardW - 28);
        }
        const y = clamp(clientY + offsetY, 16, Math.max(16, vh - cardH - 16));
        return { x, y };
    }

    function previewTick() {
        previewRaf = null;
        if (!previewCard || !previewVisible) return;

        const dx = prevTargetX - prevCurX;
        const dy = prevTargetY - prevCurY;
        prevCurX += dx * 0.16;
        prevCurY += dy * 0.16;

        const targetTilt = clamp(dx * 0.08, -5.2, 5.2);
        prevTilt += (targetTilt - prevTilt) * 0.18;

        previewCard.style.transform = `translate3d(${prevCurX.toFixed(1)}px, ${prevCurY.toFixed(1)}px, 0) rotate(${prevTilt.toFixed(2)}deg)`;

        if (Math.abs(dx) > 0.35 || Math.abs(dy) > 0.35 || Math.abs(prevTilt) > 0.08) {
            previewRaf = window.requestAnimationFrame(previewTick);
        }
    }

    if (grid && finePointerQuery.matches) {
        grid.addEventListener('pointermove', (event) => {
            if (grid.dataset.viewMode === 'grid') {
                const frame = event.target.closest('.movie-still-frame');
                if (!frame) return;
                const rect = frame.getBoundingClientRect();
                const x = ((event.clientX - rect.left) / rect.width) * 100;
                const y = ((event.clientY - rect.top) / rect.height) * 100;
                frame.style.setProperty('--mx', `${x.toFixed(1)}%`);
                frame.style.setProperty('--my', `${y.toFixed(1)}%`);
                return;
            }

            if (grid.dataset.viewMode === 'list') {
                const row = event.target.closest('.movie-card');
                if (!row || row.hidden) {
                    hideIndexPreview();
                    return;
                }
                const rect = row.getBoundingClientRect();
                const rx = ((event.clientX - rect.left) / rect.width) * 100;
                const ry = ((event.clientY - rect.top) / rect.height) * 100;
                row.style.setProperty('--rx', `${rx.toFixed(1)}%`);
                row.style.setProperty('--ry', `${ry.toFixed(1)}%`);

                if (previewCard && canRunRichMotion()) {
                    const pos = computePreviewTarget(event.clientX, event.clientY);
                    prevTargetX = pos.x;
                    prevTargetY = pos.y;
                    if (!previewVisible) {
                        prevCurX = pos.x;
                        prevCurY = pos.y;
                        prevTilt = 0;
                        previewCard.style.transform = `translate3d(${prevCurX.toFixed(1)}px, ${prevCurY.toFixed(1)}px, 0) rotate(0deg)`;
                    }
                    if (previewActiveCard !== row) {
                        previewActiveCard = row;
                        updatePreviewCardData(row);
                    }
                    if (!previewVisible) {
                        previewVisible = true;
                        previewCard.classList.add('is-visible');
                    }
                    if (previewRaf === null) {
                        previewRaf = window.requestAnimationFrame(previewTick);
                    }
                }
            }
        }, { passive: true });

        grid.addEventListener('pointerleave', hideIndexPreview);
    }

    /* ======================================================================
       6. Expandable Search, Grid/Index Switcher, Filter & Sort + Scatter
       ====================================================================== */

    const searchWrap = document.getElementById('moviesSearchExpand');
    const searchTrigger = document.getElementById('moviesSearchTrigger');
    const searchInput = document.getElementById('moviesSearch');

    function setSearchOpen(open) {
        if (!searchWrap || !searchTrigger || !searchInput) return;
        searchWrap.classList.toggle('is-open', open);
        searchTrigger.setAttribute('aria-expanded', String(open));
        if (open) {
            window.setTimeout(() => searchInput.focus(), 40);
        }
    }

    if (searchWrap && searchTrigger && searchInput) {
        searchTrigger.addEventListener('click', () => {
            const isOpen = searchWrap.classList.contains('is-open');
            if (isOpen && !searchInput.value.trim()) {
                setSearchOpen(false);
            } else {
                setSearchOpen(true);
            }
        });

        searchInput.addEventListener('keydown', (event) => {
            if (event.key === 'Escape') {
                if (searchInput.value) {
                    searchInput.value = '';
                    searchInput.dispatchEvent(new Event('input'));
                } else {
                    setSearchOpen(false);
                    searchTrigger.focus();
                }
            }
        });

        document.addEventListener('click', (event) => {
            if (!searchWrap.contains(event.target) && !searchInput.value.trim()) {
                setSearchOpen(false);
            }
        });
    }

    const VIEW_STORAGE_KEY = 'anibase_movies_view_mode';
    const viewButtons = Array.from(document.querySelectorAll('[data-movies-view]'));
    const cards = Array.from(document.querySelectorAll('#moviesGrid .movie-card[data-movie-title]'));
    const filtersTrack = document.getElementById('moviesFilters');
    const filterSlider = document.getElementById('moviesFilterSlider');
    const filterButtons = Array.from(document.querySelectorAll('[data-movie-filter]'));
    const sortSelect = document.getElementById('moviesSort');
    const sortPicker = document.getElementById('moviesSortPicker');
    const sortTrigger = document.getElementById('moviesSortTrigger');
    const sortMenu = document.getElementById('moviesSortMenu');
    const sortLabelEl = document.getElementById('moviesSortLabel');
    const sortOptions = Array.from(document.querySelectorAll('[data-sort-value]'));
    const resultCount = document.getElementById('moviesResultCount');
    const searchEmpty = document.getElementById('moviesSearchEmpty');
    const resetButton = document.getElementById('moviesReset');

    let statusFilter = 'all';
    let searchTerm = '';
    let sortMode = sortSelect ? sortSelect.value : 'default';
    const libraryOrder = new Map(cards.map((card, index) => [card, index]));
    const sortLabels = {
        default: 'Library order',
        title: 'Title A–Z',
        year: 'Newest release',
        score: 'Top rated',
    };

    function syncFilterSlider() {
        if (!filtersTrack || !filterSlider) return;
        const activeBtn = filtersTrack.querySelector('.movies-filter-btn.is-active');
        if (!activeBtn) return;
        const left = activeBtn.offsetLeft;
        const width = activeBtn.offsetWidth;
        if (width <= 0) return;
        filterSlider.style.width = `${width}px`;
        filterSlider.style.transform = `translate3d(${left}px, 0, 0)`;
        filterSlider.classList.add('is-ready');
    }

    function setSortMenuOpen(open) {
        if (!sortTrigger || !sortMenu) return;
        sortMenu.hidden = !open;
        sortTrigger.setAttribute('aria-expanded', String(open));
    }

    function syncSortUI() {
        if (sortSelect) sortSelect.value = sortMode;
        if (sortLabelEl) sortLabelEl.textContent = sortLabels[sortMode] || sortLabels.default;
        sortOptions.forEach((opt) => {
            const isActive = opt.dataset.sortValue === sortMode;
            opt.classList.toggle('is-active', isActive);
            opt.setAttribute('aria-selected', String(isActive));
        });
    }

    if (sortTrigger && sortMenu) {
        sortTrigger.addEventListener('click', (event) => {
            event.stopPropagation();
            setSortMenuOpen(sortMenu.hidden);
        });

        sortOptions.forEach((opt) => {
            opt.addEventListener('click', () => {
                const nextSort = opt.dataset.sortValue || 'default';
                const changed = nextSort !== sortMode;
                sortMode = nextSort;
                syncSortUI();
                setSortMenuOpen(false);
                if (changed) {
                    applySort();
                    updateResults({ animateScatter: true });
                }
            });
        });

        document.addEventListener('click', (event) => {
            if (sortPicker && !sortPicker.contains(event.target)) {
                setSortMenuOpen(false);
            }
        });

        document.addEventListener('keydown', (event) => {
            if (event.key === 'Escape' && !sortMenu.hidden) {
                setSortMenuOpen(false);
                sortTrigger.focus();
            }
        });
    }

    window.addEventListener('resize', syncFilterSlider, { passive: true });

    function getCurrentCards() {
        return grid ? Array.from(grid.querySelectorAll('.movie-card[data-movie-title]')) : [];
    }

    function setViewMode(mode, persist, animateScatter) {
        if (!grid) return;
        const normalized = mode === 'list' ? 'list' : 'grid';
        const changed = grid.dataset.viewMode !== normalized;
        grid.dataset.viewMode = normalized;
        if (normalized !== 'list') hideIndexPreview();
        viewButtons.forEach((btn) => {
            const isActive = btn.dataset.moviesView === normalized;
            btn.classList.toggle('is-active', isActive);
            btn.setAttribute('aria-pressed', String(isActive));
        });
        if (persist) {
            try {
                window.localStorage.setItem(VIEW_STORAGE_KEY, normalized);
            } catch (_) {
                // Ignore storage restrictions.
            }
        }
        if (animateScatter && changed) {
            scatterRevealCards(getCurrentCards(), grid, { fromCenter: true });
        }
    }

    if (grid && viewButtons.length) {
        let initialView = 'grid';
        try {
            const saved = window.localStorage.getItem(VIEW_STORAGE_KEY);
            if (saved === 'list' || saved === 'grid') initialView = saved;
        } catch (_) {
            initialView = 'grid';
        }
        setViewMode(initialView, false, false);

        viewButtons.forEach((btn) => {
            btn.addEventListener('click', () => {
                setViewMode(btn.dataset.moviesView, true, true);
            });
        });
    }

    function compareTitles(a, b) {
        return (a.dataset.movieTitle || '').localeCompare(b.dataset.movieTitle || '', undefined, {
            sensitivity: 'base',
            numeric: true,
        });
    }

    function applySort() {
        if (!grid || !cards.length) return;
        const ordered = [...cards];
        if (sortMode === 'title') {
            ordered.sort(compareTitles);
        } else if (sortMode === 'year' || sortMode === 'score') {
            const key = sortMode === 'year' ? 'movieYear' : 'movieScore';
            ordered.sort((a, b) => {
                const diff = (Number(b.dataset[key]) || 0) - (Number(a.dataset[key]) || 0);
                return diff || compareTitles(a, b);
            });
        } else {
            ordered.sort((a, b) => libraryOrder.get(a) - libraryOrder.get(b));
        }
        const fragment = document.createDocumentFragment();
        ordered.forEach((card) => fragment.appendChild(card));
        grid.appendChild(fragment);
    }

    function updateResults({ animateScatter = false } = {}) {
        if (!cards.length) return;
        let visible = 0;
        const currentOrder = getCurrentCards();
        const visibleList = [];

        currentOrder.forEach((card) => {
            const title = card.dataset.movieTitle || '';
            const cardStatus = card.dataset.movieStatus || 'not_started';
            const matchesSearch = !searchTerm || title.includes(searchTerm);
            const matchesStatus = statusFilter === 'all' || cardStatus === statusFilter;
            const show = matchesSearch && matchesStatus;
            card.hidden = !show;
            if (show) {
                card.classList.remove('px-scatter-pending');
                visible += 1;
                visibleList.push(card);
                const numEl = card.querySelector('.movie-index-num');
                const wideBadge = card.querySelector('.movie-wide-badge');
                const formatted = String(visible).padStart(2, '0');
                if (numEl) numEl.textContent = formatted;
                if (wideBadge) wideBadge.textContent = formatted;
            }
        });

        if (resultCount) {
            const sortSuffix = sortMode === 'default' ? '' : ` · ${sortLabels[sortMode] || sortMode}`;
            if (visible === cards.length && statusFilter === 'all' && !searchTerm) {
                resultCount.textContent = `${cards.length}${sortSuffix}`;
            } else {
                resultCount.textContent = `${visible} / ${cards.length}${sortSuffix}`;
            }
        }

        if (grid) {
            grid.hidden = visible === 0;
        }

        if (searchEmpty) {
            searchEmpty.hidden = visible > 0;
        }

        filterButtons.forEach((btn) => {
            const isPressed = btn.dataset.movieFilter === statusFilter;
            btn.setAttribute('aria-pressed', String(isPressed));
            btn.classList.toggle('is-active', isPressed);
        });
        syncFilterSlider();

        if (animateScatter && visibleList.length) {
            scatterRevealCards(visibleList, grid, { fromCenter: true });
        }
    }

    if (searchInput) {
        searchInput.addEventListener('input', () => {
            searchTerm = searchInput.value.toLowerCase().trim();
            updateResults({ animateScatter: false });
        });
    }

    filterButtons.forEach((btn) => {
        btn.addEventListener('click', () => {
            const nextStatus = btn.dataset.movieFilter || 'all';
            const changed = nextStatus !== statusFilter;
            statusFilter = nextStatus;
            updateResults({ animateScatter: changed });
        });
    });

    if (sortSelect) {
        sortSelect.addEventListener('change', () => {
            sortMode = sortSelect.value || 'default';
            syncSortUI();
            applySort();
            updateResults({ animateScatter: true });
        });
    }

    if (resetButton) {
        resetButton.addEventListener('click', () => {
            searchTerm = '';
            statusFilter = 'all';
            sortMode = 'default';
            if (searchInput) searchInput.value = '';
            syncSortUI();
            setSortMenuOpen(false);
            setSearchOpen(false);
            applySort();
            updateResults({ animateScatter: true });
        });
    }

    syncSortUI();
    if (cards.length) {
        searchTerm = searchInput ? searchInput.value.toLowerCase().trim() : '';
        updateResults({ animateScatter: false });
        window.requestAnimationFrame(syncFilterSlider);
        if (document.fonts && document.fonts.ready) {
            document.fonts.ready.then(syncFilterSlider);
        }
    }

    /* ======================================================================
       7. Lenis-Style Smooth Inertia Scroll + 4-Layer Hero & Inner Parallax
          + Progressive Below-the-Fold Scatter Reveal
       ====================================================================== */

    function initMotionParallax() {
        const hero = document.getElementById('moviesTiltedHero');
        const toolbar = document.getElementById('moviesToolbar');
        const backToTopBtn = document.getElementById('moviesBackToTop');

        const stillImgs = Array.from(document.querySelectorAll('#moviesGrid .movie-still-art'));

        // Progressive scroll reveal for toolbar + below-the-fold cards
        if (canRunRichMotion()) {
            document.body.classList.add('movies-motion-ready');

            if (toolbar) {
                const tbRect = toolbar.getBoundingClientRect();
                if (tbRect.top < (window.innerHeight || 900) * 0.94) {
                    toolbar.classList.add('is-revealed');
                } else if ('IntersectionObserver' in window) {
                    const tbObs = new IntersectionObserver((entries) => {
                        if (entries[0] && entries[0].isIntersecting) {
                            toolbar.classList.add('is-revealed');
                            tbObs.disconnect();
                        }
                    }, { threshold: 0.05 });
                    tbObs.observe(toolbar);
                } else {
                    toolbar.classList.add('is-revealed');
                }
            }

            if (grid && cards.length && 'IntersectionObserver' in window) {
                const vh = window.innerHeight || 900;
                const belowFold = [];
                getCurrentCards().forEach((card) => {
                    if (card.hidden) return;
                    const rect = card.getBoundingClientRect();
                    if (rect.top > vh + 24) {
                        card.classList.add('px-scatter-pending');
                        belowFold.push(card);
                    }
                });

                if (belowFold.length) {
                    let pendingBatch = [];
                    let batchRaf = null;

                    const flushBatch = () => {
                        batchRaf = null;
                        if (!pendingBatch.length) return;
                        const batch = pendingBatch;
                        pendingBatch = [];
                        batch.sort((a, b) => Number(a.dataset.movieIndex || 0) - Number(b.dataset.movieIndex || 0));
                        scatterRevealCards(batch, grid, { fromCenter: false });
                    };

                    const cardObs = new IntersectionObserver((entries) => {
                        entries.forEach((entry) => {
                            if (!entry.isIntersecting) return;
                            const el = entry.target;
                            cardObs.unobserve(el);
                            if (!el.classList.contains('px-scatter-pending')) return;
                            pendingBatch.push(el);
                        });
                        if (pendingBatch.length && batchRaf === null) {
                            batchRaf = window.requestAnimationFrame(flushBatch);
                        }
                    }, { rootMargin: '0px 0px 40px 0px', threshold: 0.02 });

                    belowFold.forEach((card) => cardObs.observe(card));
                }
            }
        }

        // Lenis-style smooth inertia wheel + 4-layer hero & inner-window image parallax
        const LENIS_WHEEL_MULT = 1.45;
        const LENIS_DAMPING = 7.8;

        let pxRafId = null;
        let lastTs = 0;
        let lenisRunning = false;
        let lenisCurrentY = window.scrollY || 0;
        let lenisTargetY = lenisCurrentY;
        let lastAppliedScrollY = -1;
        let ignoreNextScrollUntil = 0;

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
                const ovY = getComputedStyle(node).overflowY;
                if ((ovY === 'auto' || ovY === 'scroll') && node.scrollHeight > node.clientHeight + 2) {
                    return true;
                }
                node = node.parentElement;
            }
            return false;
        }

        function applyParallaxAt(scrollY) {
            if (!canRunRichMotion()) return;
            const vh = window.innerHeight || 900;

            if (hero) {
                const heroH = Math.max(360, hero.offsetHeight || 680);
                const p = clamp(scrollY / heroH, 0, 1.15);

                hero.style.setProperty('--px-bleed-y', `${(p * 115).toFixed(1)}px`);
                hero.style.setProperty('--px-bleed-scale', (1 + p * 0.14).toFixed(4));
                hero.style.setProperty('--px-mark-y', `${(-p * 78).toFixed(1)}px`);
                hero.style.setProperty('--px-eyebrow-y', `${(-p * 26).toFixed(1)}px`);
                hero.style.setProperty('--px-eyebrow-opacity', clamp(1 - p * 1.45, 0, 1).toFixed(3));
                hero.style.setProperty('--px-stage-y', `${(p * 64).toFixed(1)}px`);
                hero.style.setProperty('--px-stage-scale', (1 - p * 0.055).toFixed(4));
                hero.style.setProperty('--px-now-y', `${(-p * 32).toFixed(1)}px`);
            }

            if (grid && grid.dataset.viewMode === 'grid' && stillImgs.length) {
                stillImgs.forEach((img) => {
                    const card = img.closest('.movie-card');
                    if (!card || card.hidden) return;
                    const rect = card.getBoundingClientRect();
                    if (rect.bottom < -80 || rect.top > vh + 80) return;
                    const norm = ((rect.top + rect.height * 0.5) / vh - 0.5) * 2; // -1..+1
                    const shift = clamp(norm * -14, -15, 15);
                    img.style.setProperty('--px-img-y', `${shift.toFixed(1)}px`);
                });
            }
        }

        function pxTick(ts) {
            pxRafId = null;
            const dt = lastTs ? Math.min(0.05, Math.max(0.001, (ts - lastTs) / 1000)) : 0.016;
            lastTs = ts;

            if (lenisRunning) {
                const diff = lenisTargetY - lenisCurrentY;
                if (Math.abs(diff) < 0.45) {
                    lenisCurrentY = lenisTargetY;
                    lenisRunning = false;
                } else {
                    lenisCurrentY += diff * (1 - Math.exp(-LENIS_DAMPING * dt));
                }
                const roundedY = Math.round(lenisCurrentY);
                if (roundedY !== lastAppliedScrollY) {
                    lastAppliedScrollY = roundedY;
                    ignoreNextScrollUntil = performance.now() + 80;
                    window.scrollTo({ top: roundedY, behavior: 'instant' });
                }
                applyParallaxAt(lenisCurrentY);
                if (lenisRunning) {
                    pxRafId = window.requestAnimationFrame(pxTick);
                } else {
                    lastTs = 0;
                }
            } else {
                applyParallaxAt(window.scrollY || 0);
                lastTs = 0;
            }
        }

        function schedulePx() {
            if (pxRafId !== null) return;
            pxRafId = window.requestAnimationFrame(pxTick);
        }

        if (!isWebKitGtk) {
            window.addEventListener('wheel', (event) => {
                if (!canRunRichMotion() || event.ctrlKey || event.metaKey || event.defaultPrevented) return;
                if (Math.abs(event.deltaX) > Math.abs(event.deltaY) * 1.15) return;
                if (isInsideScrollableOverlay(event.target)) return;

                let delta = event.deltaY;
                if (event.deltaMode === 1) delta *= 32;
                else if (event.deltaMode === 2) delta *= (window.innerHeight || 900) * 0.85;

                event.preventDefault();
                if (!lenisRunning) {
                    lenisCurrentY = window.scrollY || 0;
                    lenisTargetY = lenisCurrentY;
                    lenisRunning = true;
                }
                lenisTargetY = clamp(lenisTargetY + delta * LENIS_WHEEL_MULT, 0, maxScrollY());
                schedulePx();
            }, { passive: false });
        }

        window.addEventListener('scroll', () => {
            if (previewVisible) hideIndexPreview();
            if (performance.now() < ignoreNextScrollUntil) {
                return;
            }
            const cur = window.scrollY || 0;
            if (lenisRunning && Math.abs(cur - lastAppliedScrollY) > 12) {
                // User dragged scrollbar or jumped via anchor — sync Lenis cleanly
                lenisRunning = false;
                lenisCurrentY = cur;
                lenisTargetY = cur;
            }
            schedulePx();
        }, { passive: true });

        if (backToTopBtn) {
            backToTopBtn.addEventListener('click', () => {
                if (!isWebKitGtk && canRunRichMotion()) {
                    lenisCurrentY = window.scrollY || 0;
                    lenisTargetY = 0;
                    lenisRunning = true;
                    schedulePx();
                } else {
                    window.scrollTo({
                        top: 0,
                        behavior: reducedMotionQuery.matches ? 'auto' : 'smooth',
                    });
                }
            });
        }

        applyParallaxAt(window.scrollY || 0);
    }

    initRotatingEyebrow();
    initTheatricalStage();
    initMotionParallax();
})();
