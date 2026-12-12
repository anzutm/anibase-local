/* External Anime v2 controller: hero parallax, copy title, synopsis toggle, broken-image guard, scatter reveal. */
document.addEventListener('DOMContentLoaded', () => {
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');

    // 1. Hero Backdrop rAF Parallax
    const backdropImg = document.getElementById('extHeroBackdropImg');
    if (backdropImg && !reducedMotion.matches) {
        let rafId = 0;
        function updateParallax() {
            rafId = 0;
            const y = Math.min(window.scrollY || 0, 560);
            backdropImg.style.transform = `translate3d(0, ${(y * 0.24).toFixed(1)}px, 0) scale(1.06)`;
        }
        window.addEventListener('scroll', () => {
            if (!rafId) rafId = requestAnimationFrame(updateParallax);
        }, { passive: true });
        updateParallax();
    }

    // 2. Defensive broken-image handler
    document.querySelectorAll('.ext-poster-img, .ext-card-poster img, .character-image-wrap img').forEach((img) => {
        img.addEventListener('error', () => {
            const frame = img.closest('.ext-poster-frame, .ext-card-poster, .character-image-wrap');
            if (frame) frame.classList.add('is-broken');
        }, { once: true });
    });

    // 3. Copy Title Button (non-blocking inline feedback)
    const copyBtn = document.getElementById('extCopyTitleBtn');
    if (copyBtn) {
        const labelEl = copyBtn.querySelector('span');
        const origLabel = labelEl ? labelEl.textContent : 'Copy Title';
        let resetTimer = 0;

        function markCopied() {
            clearTimeout(resetTimer);
            copyBtn.classList.add('is-copied');
            if (labelEl) labelEl.textContent = 'Copied';
            resetTimer = window.setTimeout(() => {
                copyBtn.classList.remove('is-copied');
                if (labelEl) labelEl.textContent = origLabel;
            }, 2000);
        }

        function fallbackCopy(text) {
            try {
                const ta = document.createElement('textarea');
                ta.value = text;
                ta.setAttribute('readonly', '');
                ta.style.position = 'fixed';
                ta.style.opacity = '0';
                document.body.appendChild(ta);
                ta.select();
                document.execCommand('copy');
                ta.remove();
                markCopied();
            } catch (_) {}
        }

        copyBtn.addEventListener('click', () => {
            const title = copyBtn.dataset.title || '';
            if (!title) return;
            if (navigator.clipboard && navigator.clipboard.writeText) {
                navigator.clipboard.writeText(title).then(markCopied).catch(() => fallbackCopy(title));
            } else {
                fallbackCopy(title);
            }
        });
    }

    // 4. Synopsis Read More Toggle
    const synopsisBody = document.getElementById('extSynopsisBody');
    const synopsisToggle = document.getElementById('extSynopsisToggle');
    if (synopsisBody && synopsisToggle) {
        synopsisToggle.addEventListener('click', () => {
            const expanded = synopsisBody.classList.toggle('is-expanded');
            synopsisToggle.setAttribute('aria-expanded', String(expanded));
            synopsisToggle.textContent = expanded ? 'Show less' : 'Read more';
        });
    }

    // 4b. Lazy-Load Trailer (inject iframe only on click)
    const trailerFrame = document.getElementById('extTrailerFrame');
    const trailerTrigger = document.getElementById('extTrailerTrigger');
    if (trailerFrame && trailerTrigger) {
        trailerTrigger.addEventListener('click', () => {
            const embedUrl = trailerTrigger.dataset.embedUrl;
            if (!embedUrl) return;
            const iframe = document.createElement('iframe');
            iframe.src = embedUrl;
            iframe.title = trailerTrigger.dataset.trailerTitle || 'Anime Trailer';
            iframe.allow = 'accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture';
            iframe.allowFullscreen = true;
            trailerFrame.innerHTML = '';
            trailerFrame.appendChild(iframe);
        }, { once: true });
    }

    // 4c. Cast "Show all N" Toggle & Anime-Detail Spotlight Hover
    const castGrid = document.getElementById('extCastGrid');
    const castToggleBtn = document.getElementById('extCastToggleBtn');
    if (castGrid) {
        if (!reducedMotion.matches) {
            castGrid.addEventListener('pointermove', (e) => {
                const card = e.target.closest('.character-card');
                if (!card) return;
                const rect = card.getBoundingClientRect();
                card.style.setProperty('--mx', `${e.clientX - rect.left}px`);
                card.style.setProperty('--my', `${e.clientY - rect.top}px`);
            }, { passive: true });
        }
        if (castToggleBtn) {
            const totalCast = castToggleBtn.dataset.total || '';
            castToggleBtn.addEventListener('click', () => {
                const expanded = castToggleBtn.getAttribute('aria-expanded') === 'true';
                const nextExpanded = !expanded;
                castGrid.querySelectorAll('.character-card.is-extra').forEach((row) => {
                    row.hidden = !nextExpanded;
                });
                castToggleBtn.setAttribute('aria-expanded', String(nextExpanded));
                castToggleBtn.textContent = nextExpanded ? 'Show less' : `Show all ${totalCast}`;
            });
        }
    }

    // 4d. More Like This "Show more" Toggle
    const recsGrid = document.getElementById('extRecsGrid');
    const recsToggleBtn = document.getElementById('extRecsToggleBtn');
    if (recsGrid && recsToggleBtn) {
        recsToggleBtn.addEventListener('click', () => {
            const expanded = recsToggleBtn.getAttribute('aria-expanded') === 'true';
            const nextExpanded = !expanded;
            recsGrid.querySelectorAll('.ext-poster-card.is-extra').forEach((card) => {
                card.hidden = !nextExpanded;
                if (nextExpanded) {
                    card.classList.remove('ext-scatter-pending');
                    card.dataset.scatterDone = '1';
                }
            });
            recsToggleBtn.setAttribute('aria-expanded', String(nextExpanded));
            recsToggleBtn.textContent = nextExpanded ? 'Show less' : 'Show more';
        });
    }

    // 5. Scatter Reveal on Relations & More Like This Grids
    const scatterCards = Array.from(document.querySelectorAll('.ext-poster-card:not([hidden])'));
    if (scatterCards.length && !reducedMotion.matches && typeof IntersectionObserver !== 'undefined') {
        let queue = [];
        let batchRaf = 0;

        function flushBatch() {
            batchRaf = 0;
            const batch = queue.slice();
            queue = [];
            batch.sort((a, b) => {
                const ra = a.getBoundingClientRect();
                const rb = b.getBoundingClientRect();
                if (Math.abs(ra.top - rb.top) > 12) return ra.top - rb.top;
                return ra.left - rb.left;
            });
            batch.forEach((el, idx) => {
                if (el.dataset.scatterDone === '1') return;
                el.dataset.scatterDone = '1';
                el.classList.remove('ext-scatter-pending');
                if (typeof el.animate !== 'function') return;
                const seed = Number(el.dataset.scatterIdx || idx);
                const dir = seed % 2 === 0 ? 1 : -1;
                const dx = dir * (10 + ((seed * 7) % 12));
                const dy = 16 + ((seed * 5) % 10);
                const rot = dir * (0.4 + ((seed * 3) % 6) * 0.08);
                const anim = el.animate(
                    [
                        { opacity: 0, transform: `translate3d(${dx}px, ${dy}px, 0) rotate(${rot}deg) scale(0.985)` },
                        { opacity: 1, transform: 'translate3d(0, 0, 0) rotate(0deg) scale(1)' },
                    ],
                    {
                        duration: 480,
                        delay: Math.min(200, idx * 32),
                        easing: 'cubic-bezier(0.16, 1, 0.3, 1)',
                        fill: 'backwards',
                    },
                );
                anim.onfinish = () => {
                    el.style.opacity = '';
                    el.style.transform = '';
                };
            });
        }

        const observer = new IntersectionObserver(
            (entries) => {
                let queued = false;
                entries.forEach((entry) => {
                    if (!entry.isIntersecting) return;
                    observer.unobserve(entry.target);
                    if (entry.target.dataset.scatterDone === '1') return;
                    queue.push(entry.target);
                    queued = true;
                });
                if (queued && !batchRaf) batchRaf = requestAnimationFrame(flushBatch);
            },
            { rootMargin: '0px 0px -24px 0px', threshold: 0.04 },
        );

        scatterCards.forEach((card, i) => {
            card.dataset.scatterIdx = String(i);
            card.classList.add('ext-scatter-pending');
            observer.observe(card);
        });
    }

    // 6. Back to Top
    const backToTop = document.getElementById('extBackToTop');
    if (backToTop) {
        backToTop.addEventListener('click', () => {
            window.scrollTo({ top: 0, behavior: reducedMotion.matches ? 'auto' : 'smooth' });
        });
    }
});
