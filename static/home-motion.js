/* Home motion: progressive enhancement; content stays readable without JavaScript. */
document.addEventListener('DOMContentLoaded', () => {
    const reduced = matchMedia('(prefers-reduced-motion: reduce)');
    const hover = matchMedia('(hover: hover) and (pointer: fine)');
    const isMobile = matchMedia('(max-width: 768px)').matches || !hover.matches;
    const animations = new Map();
    function reveal(element, delay = 0) {
        animations.get(element)?.cancel();
        if (!element || reduced.matches || isMobile || document.hidden || !element.animate) return;
        const animation = element.animate([
            { opacity: 0, translate: '0 14px' },
            { opacity: 1, translate: '0 0' }
        ], { duration: 520, delay, easing: 'cubic-bezier(.16,1,.3,1)', fill: 'backwards' });
        animations.set(element, animation);
        animation.onfinish = animation.oncancel = () => {
            if (animations.get(element) === animation) animations.delete(element);
        };
    }
    const targets = document.querySelectorAll('.resume-section-head, .collection-top, .collection-toolbar');
    const seen = new WeakSet();
    const initialVh = window.innerHeight || 900;
    targets.forEach((element) => {
        const rect = element.getBoundingClientRect();
        // Skip opacity-0 flash for elements already in the initial viewport (let page transition own the entrance)
        if (rect.top < initialVh) {
            seen.add(element);
        }
    });
    if ('IntersectionObserver' in window && !isMobile) {
        const observer = new IntersectionObserver(entries => {
            let index = 0;
            entries.forEach(entry => {
                if (!entry.isIntersecting) return;
                observer.unobserve(entry.target);
                if (!seen.has(entry.target)) reveal(entry.target, Math.min(index++ * 45, 180));
                seen.add(entry.target);
            });
        }, { threshold: .08 });
        targets.forEach(element => {
            if (!seen.has(element)) observer.observe(element);
        });
    }
    document.addEventListener('focusin', event => {
        for (const [element, animation] of animations) {
            if (element.contains(event.target)) animation.cancel();
        }
    });

    const hero = document.querySelector('.home-spotlight');
    const slides = [...document.querySelectorAll('.home-spotlight-slide')];
    const backdropSlides = [...document.querySelectorAll('.parallax__backdrop-slide')];
    const posterStages = [...document.querySelectorAll('.parallax__poster-stage')];
    const dots = [...document.querySelectorAll('.home-spotlight-pagination .dot')];
    let index = Math.max(0, slides.findIndex(slide => slide.classList.contains('active')));

    const parallaxRoot = document.querySelector('.parallax');
    const parallaxHeader = parallaxRoot?.querySelector('.parallax__header');
    const heroBackdropLayer = parallaxRoot?.querySelector('[data-parallax-layer="1"]');
    const heroWatermarkLayer = parallaxRoot?.querySelector('[data-parallax-layer="2"]');
    const heroTextLayer = parallaxRoot?.querySelector('[data-parallax-layer="3"]');
    const heroForegroundLayer = parallaxRoot?.querySelector('[data-parallax-layer="4"]');
    let parallaxRaf = null;
    let currentScrollY = 0;
    let targetScrollY = 0;
    let cachedHeroHeight = parallaxHeader ? Math.max(1, parallaxHeader.offsetHeight) : 900;

    function measureHeroHeight() {
        if (parallaxHeader) {
            cachedHeroHeight = Math.max(1, parallaxHeader.offsetHeight);
        }
    }

    function resetParallax() {
        [heroBackdropLayer, heroWatermarkLayer, heroTextLayer, heroForegroundLayer].forEach(el => {
            if (!el) return;
            el.style.transform = '';
            el.style.opacity = '';
        });
    }

    function applyHeroParallax(scrollPx) {
        if (!parallaxHeader) return;
        const height = cachedHeroHeight;
        const clamped = Math.max(0, Math.min(height * 1.15, scrollPx));
        const progress = Math.max(0, Math.min(1, clamped / height));

        // Backdrop moves down slower (0.35 factor)
        if (heroBackdropLayer) {
            heroBackdropLayer.style.transform = clamped > 0.1 ? `translate3d(0, ${(clamped * 0.35).toFixed(2)}px, 0)` : '';
        }
        // Watermark glides subtly behind headline
        if (heroWatermarkLayer) {
            heroWatermarkLayer.style.transform = clamped > 0.1 ? `translate3d(0, ${(clamped * 0.22).toFixed(2)}px, 0)` : '';
        }
        // Hero text rises slightly faster and fades softly on scroll
        if (heroTextLayer) {
            const liftY = -(clamped * 0.18);
            const opacity = Math.max(0, Math.min(1, 1 - progress * 1.15));
            heroTextLayer.style.transform = clamped > 0.1 ? `translate3d(0, ${liftY.toFixed(2)}px, 0)` : '';
            heroTextLayer.style.opacity = progress > 0.002 ? opacity.toFixed(3) : '';
        }
        if (heroForegroundLayer) {
            heroForegroundLayer.style.transform = clamped > 0.1 ? `translate3d(0, ${(clamped * 0.06).toFixed(2)}px, 0)` : '';
        }
    }

    function stepHeroParallax() {
        parallaxRaf = null;
        if (!parallaxHeader || reduced.matches || isMobile || document.hidden || parallaxHeader.style.display === 'none') {
            resetParallax();
            return;
        }
        targetScrollY = window.scrollY || 0;
        const diff = targetScrollY - currentScrollY;
        if (Math.abs(diff) > 0.35) {
            currentScrollY += diff * 0.14;
            applyHeroParallax(currentScrollY);
            parallaxRaf = requestAnimationFrame(stepHeroParallax);
        } else {
            currentScrollY = targetScrollY;
            applyHeroParallax(currentScrollY);
        }
    }

    function scheduleParallax() {
        if (!parallaxHeader) return;
        if (reduced.matches || isMobile || document.hidden) {
            resetParallax();
            return;
        }
        targetScrollY = window.scrollY || 0;
        if (parallaxRaf === null) {
            parallaxRaf = requestAnimationFrame(stepHeroParallax);
        }
    }
    let elapsed = 0;
    let lastTime = null;
    let frame = null;
    let imageMotion = null;
    let hovered = false;
    let inView = true;
    let isScrolling = false;
    let scrollEndTimer = null;
    const duration = 5000;

    function paint() {
        dots[index]?.style.setProperty('--slide-progress', String(elapsed / duration));
        if (imageMotion) imageMotion.currentTime = elapsed;
    }
    function prepareImage() {
        imageMotion?.cancel();
        imageMotion = null;
        const image = backdropSlides[index]?.querySelector('.home-spotlight-image')
            || slides[index]?.querySelector('.home-spotlight-image');
        if (image?.animate && slides.length > 1 && !reduced.matches && !isMobile) {
            imageMotion = image.animate([{ transform: 'scale(1)' }, { transform: 'scale(1.018)' }],
                { duration, fill: 'both', easing: 'linear' });
            imageMotion.pause();
        }
        paint();
    }
    function syncVisualStage(next) {
        backdropSlides.forEach((el, idx) => {
            const active = idx === next;
            el.classList.toggle('active', active);
            el.setAttribute('aria-hidden', active ? 'false' : 'true');
        });
        posterStages.forEach((el, idx) => {
            const active = idx === next;
            el.classList.toggle('active', active);
            el.setAttribute('aria-hidden', active ? 'false' : 'true');
        });
    }
    function showSlide(next) {
        if (next === index) return;
        slides[index].classList.remove('active');
        slides[index].setAttribute('aria-hidden', 'true');
        slides[index].inert = true;
        dots[index]?.classList.remove('active');
        dots[index]?.setAttribute('aria-pressed', 'false');
        dots[index]?.style.removeProperty('--slide-progress');
        index = next;
        elapsed = 0;
        slides[index].classList.add('active');
        slides[index].setAttribute('aria-hidden', 'false');
        slides[index].inert = false;
        dots[index]?.classList.add('active');
        dots[index]?.setAttribute('aria-pressed', 'true');
        syncVisualStage(index);
        prepareImage();
    }
    function canRun() {
        return slides.length > 1 && !reduced.matches && !document.hidden && !window.__ANIBASE_VT_ACTIVE && inView
            && !hovered && !isScrolling && !hero.contains(document.activeElement)
            && hero.style.display !== 'none';
    }
    function tick(time) {
        frame = null;
        if (!canRun()) { lastTime = null; return; }
        if (lastTime !== null) elapsed += time - lastTime;
        lastTime = time;
        if (elapsed >= duration) showSlide((index + 1) % slides.length);
        paint();
        frame = requestAnimationFrame(tick);
    }
    function sync() {
        if (frame !== null) cancelAnimationFrame(frame);
        frame = null;
        lastTime = null;
        if (canRun()) frame = requestAnimationFrame(tick);
    }
    if (hero && slides.length > 1) {
        hero.classList.add('home-motion-ready');
        dots.forEach((dot, next) => dot.addEventListener('click', () => { showSlide(next); sync(); }));
        hero.addEventListener('pointerenter', () => { hovered = hover.matches; sync(); });
        hero.addEventListener('pointerleave', () => { hovered = false; sync(); });
        hero.addEventListener('touchstart', () => { hovered = true; sync(); }, { passive: true });
        hero.addEventListener('touchend', () => { hovered = false; sync(); }, { passive: true });
        hero.addEventListener('focusin', sync);
        hero.addEventListener('focusout', () => queueMicrotask(sync));
        if ('IntersectionObserver' in window) {
            new IntersectionObserver(entries => { inView = entries[0].isIntersecting; sync(); }).observe(hero);
        }
        prepareImage();
        sync();
    }
    window.addEventListener('scroll', () => {
        isScrolling = true;
        scheduleParallax();
        clearTimeout(scrollEndTimer);
        scrollEndTimer = setTimeout(() => {
            isScrolling = false;
            sync();
        }, 150);
    }, { passive: true });
    window.addEventListener('resize', () => {
        measureHeroHeight();
        scheduleParallax();
    }, { passive: true });
    window.addEventListener('anibase:vt-finish', () => {
        sync();
    });
    document.addEventListener('home:filtered', () => {
        scheduleParallax();
        sync();
    });
    document.addEventListener('visibilitychange', () => {
        animations.forEach(animation => document.hidden ? animation.pause() : animation.play());
        scheduleParallax();
        sync();
    });
    reduced.addEventListener('change', () => {
        if (reduced.matches) animations.forEach(animation => animation.cancel());
        prepareImage();
        scheduleParallax();
        sync();
    });
    window.addEventListener('pagehide', () => {
        cancelAnimationFrame(frame);
        frame = null;
        lastTime = null;
        if (parallaxRaf !== null) {
            cancelAnimationFrame(parallaxRaf);
            parallaxRaf = null;
        }
    });
    window.addEventListener('pageshow', () => {
        scheduleParallax();
        sync();
    });
    scheduleParallax();
});
