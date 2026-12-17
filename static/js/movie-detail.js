(function () {
    'use strict';

    document.querySelectorAll('.cinema-progress-fill[data-progress]').forEach((fill) => {
        const pct = Math.max(0, Math.min(100, Number(fill.dataset.progress) || 0));
        fill.style.width = `${pct}%`;
    });

    // Clickable Movie Hero Banner (Desktop Only) — excludes text, controls, poster, navbar & text selection
    const cinemaHero = document.getElementById('movieCinemaHero');
    if (cinemaHero && cinemaHero.dataset.playUrl) {
        const isDesktop = () => window.innerWidth > 960;
        const isExcludedTarget = (target) => {
            if (!(target instanceof Element)) return true;
            return Boolean(
                target.closest('.cinema-intro, .cinema-poster, #anibaseTopbar, a, button, input, textarea, select')
            );
        };

        cinemaHero.addEventListener('pointermove', (e) => {
            if (!isDesktop() || e.pointerType === 'touch') {
                cinemaHero.classList.remove('is-banner-hover');
                return;
            }
            const onEmptyBanner = !isExcludedTarget(e.target);
            cinemaHero.classList.toggle('is-banner-hover', onEmptyBanner);
        });

        cinemaHero.addEventListener('pointerleave', () => {
            cinemaHero.classList.remove('is-banner-hover');
        });

        cinemaHero.addEventListener('click', (e) => {
            if (!isDesktop()) return;
            if (isExcludedTarget(e.target)) return;
            const selection = window.getSelection ? window.getSelection().toString().trim() : '';
            if (selection.length > 0) return;
            window.location.href = cinemaHero.dataset.playUrl;
        });
    }

    const vlcBtn = document.getElementById('movieVlcBtn');
    if (!vlcBtn) return;

    vlcBtn.addEventListener('click', async () => {
        const playUrl = vlcBtn.dataset.playUrl;
        if (!playUrl) return;

        const headers = { 'Content-Type': 'application/json' };
        if (window.ANIBASE_ACTION_TOKEN) {
            headers['X-AniBase-Action-Token'] = window.ANIBASE_ACTION_TOKEN;
        }

        try {
            vlcBtn.disabled = true;
            const res = await fetch(playUrl, { method: 'POST', headers });
            const data = await res.json().catch(() => ({}));
            if (data.status === 'playing') {
                window.AniBaseUI?.toast('Opening movie in Media Player...', { type: 'success' });
            } else {
                window.AniBaseUI?.toast(data.message || 'Unable to open Media Player', { type: 'error' });
            }
        } catch (_err) {
            window.AniBaseUI?.toast('Unable to contact server', { type: 'error' });
        } finally {
            vlcBtn.disabled = false;
        }
    });
})();
