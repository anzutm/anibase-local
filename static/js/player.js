// Hydrate player configuration from #player-data-container without inline <script>
(function hydratePlayerConfig() {
    const container = document.getElementById('player-data-container');
    if (container) {
        const config = container.dataset;
        window.ANIME_NAME = config.animeName;
        window.IS_MOVIE = config.isMovie === '1';
        window.DISPLAY_TITLE = config.displayTitle || config.animeName;
        window.EPISODE_PATH = config.episodePath;
        window.CURRENT_EP_NUM = config.currentEp;
        window.CURRENT_EP_LABEL = config.currentEpLabel || config.currentEp;
        window.CURRENT_EP_DISPLAY_NAME = config.currentEpDisplayName || (window.IS_MOVIE ? window.DISPLAY_TITLE : `Episode ${window.CURRENT_EP_LABEL}`);
        window.CURRENT_POSITION = config.currentPosition;
        window.TOTAL_EPISODES = config.totalEp;
        window.NEXT_EP_PATH = (config.nextEp && config.nextEp !== 'None') ? config.nextEp : null;
        window.RESUME_TIME = parseFloat(config.resumeTime || 0);
        window.INITIAL_SEEK_TIME = (config.initialSeek !== undefined && config.initialSeek !== '') ? parseFloat(config.initialSeek) : null;
        window.VLC_AVAILABLE = config.vlcAvailable === '1';
        window.PLAYER_AUTO_NEXT = config.autoNext === '1';
        window.PLAYER_DEFAULT_AUDIO = config.defaultAudio || 'jpn';
        window.PLAYER_DEFAULT_SUB = config.defaultSub || 'ind';
        window.PLYR_ICON_URL = config.plyrIconUrl || '/static/img/plyr.svg';
        window.ANIBASE_ACTION_TOKEN = config.actionToken || window.ANIBASE_ACTION_TOKEN || '';
        window.PLAYER_URL_TEMPLATE = config.playerUrlTemplate;
        window.STREAM_URL_TEMPLATE = config.streamUrlTemplate;
        window.SUBTITLE_URL_TEMPLATE = config.subtitleUrlTemplate;
        window.SUBTITLES_LIST_URL_TEMPLATE = config.subtitlesListUrlTemplate;
        window.SKIP_TIMES_URL_TEMPLATE = config.skipTimesUrlTemplate;
        window.PREVIEW_URL_TEMPLATE = config.previewUrlTemplate;
        window.PLAY_URL_TEMPLATE = config.playUrlTemplate;
        try {
            window.PLAYER_SHORTCUTS = JSON.parse(config.shortcuts || '{}');
        } catch (_) {
            window.PLAYER_SHORTCUTS = {};
        }
    }

    document.querySelectorAll('.player-episode-resume-progress[data-progress]').forEach((bar) => {
        const value = Math.max(0, Math.min(100, Number(bar.dataset.progress) || 0));
        const fill = bar.querySelector('span');
        if (fill) fill.style.width = `${value}%`;
    });

    const vlcTrigger = document.querySelector('[data-action="play-vlc"]');
    if (vlcTrigger) {
        vlcTrigger.addEventListener('click', () => {
            if (typeof playInVLC === 'function') playInVLC();
        });
    }
})();

const videoElement = document.getElementById('player');
const sourceElement = videoElement.querySelector('source');
let subtitleTrack = videoElement.querySelector('track');
const episodeLine = document.getElementById('playerEpisodeLine');
const prevEpisodeLink = document.getElementById('prevEpisodeLink');
const nextEpisodeLink = document.getElementById('nextEpisodeLink');
const openMxPlayerBtn = document.getElementById('openMxPlayerBtn');
const episodeSwitchNotice = document.getElementById('episodeSwitchNotice');
const vlcToastActionBtn = document.getElementById('vlcToastActionBtn');
const MX_PLAYER_PACKAGE = 'com.mxtech.videoplayer.pro';
let isSoftSwitching = false;
const RPC_SESSION_ID = (window.crypto && window.crypto.randomUUID)
    ? window.crypto.randomUUID()
    : `player-${Date.now()}-${Math.random().toString(16).slice(2)}`;

function actionHeaders(extra = {}) {
    const headers = { ...extra };
    if (window.ANIBASE_ACTION_TOKEN) {
        headers['X-AniBase-Action-Token'] = window.ANIBASE_ACTION_TOKEN;
    }
    return headers;
}

// 1. Inisialisasi Plyr
const player = new Plyr(videoElement, {
    title: window.DISPLAY_TITLE || window.ANIME_NAME,
    autoplay: true,
    seekTime: 5,
    iconUrl: window.PLYR_ICON_URL || '/static/img/plyr.svg',
    keyboard: { focused: false, global: false },
    listeners: { seek: handleTimelineSeek },
    captions: { active: true, update: true, language: 'und' },
    invertTime: false,
    controls: [
        'play-large',
        'play',
        'progress',
        'current-time',
        'duration',
        'mute',
        'volume',
        'fullscreen'
    ]
});

// Phase 2: Floating Glass Dock 2-row break + Inline Quick Speed Pills (0.5x, 1x, 1.5x, 2x)
(function initFloatingDockControls() {
    const controls = player.elements && player.elements.controls;
    if (!controls || controls.querySelector('.player-speed-group')) return;

    const rowBreak = document.createElement('div');
    rowBreak.className = 'player-dock-row-break';
    rowBreak.setAttribute('aria-hidden', 'true');
    controls.appendChild(rowBreak);

    const speedGroup = document.createElement('div');
    speedGroup.className = 'player-speed-group';
    speedGroup.setAttribute('role', 'group');
    speedGroup.setAttribute('aria-label', 'Playback speed');

    const speeds = [0.5, 1, 1.5, 2];
    const buttons = speeds.map((spd) => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'player-speed-pill';
        btn.dataset.speed = String(spd);
        btn.textContent = `${spd}x`;
        btn.title = `Playback speed ${spd}x`;
        btn.setAttribute('aria-pressed', spd === 1 ? 'true' : 'false');
        btn.addEventListener('click', (event) => {
            event.stopPropagation();
            player.speed = spd;
            syncSpeedPills();
        });
        speedGroup.appendChild(btn);
        return btn;
    });

    function syncSpeedPills() {
        const current = Number(player.speed || videoElement.playbackRate || 1);
        buttons.forEach((btn) => {
            const val = Number(btn.dataset.speed);
            const active = Math.abs(current - val) < 0.01;
            btn.classList.toggle('is-active', active);
            btn.setAttribute('aria-pressed', active ? 'true' : 'false');
        });
    }

    controls.appendChild(speedGroup);
    syncSpeedPills();
    player.on('ratechange', syncSpeedPills);
    player.on('ready', syncSpeedPills);
    videoElement.addEventListener('ratechange', syncSpeedPills);
})();

const DEFAULT_SHORTCUTS = {
    toggle_play: 'Space',
    toggle_fullscreen: 'f',
    toggle_mute: 'm',
    toggle_subtitles: 'c',
    toggle_pip: 'p',
    toggle_mini_player: 'i',
    seek_backward: 'ArrowLeft',
    seek_forward: 'ArrowRight',
    seek_backward_large: 'Ctrl+ArrowLeft',
    seek_forward_large: 'Ctrl+ArrowRight',
    previous_episode: 'Shift+B',
    next_episode: 'Shift+N',
    volume_up: 'ArrowUp',
    volume_down: 'ArrowDown',
    speed_up: '+',
    speed_down: '-',
    aniskip: 'Shift+S',
    screenshot: 's',
    shortcut_help: '?',
    toggle_playlist: 'q'
};

const userShortcuts = Object.assign({}, DEFAULT_SHORTCUTS, window.PLAYER_SHORTCUTS || {});
if (
    String(userShortcuts.aniskip || '').trim().toLowerCase() === 's'
    && String(userShortcuts.screenshot || '').trim().toLowerCase() === 's'
) {
    userShortcuts.aniskip = 'Shift+S';
}

function parseShortcutString(str) {
    if (!str || typeof str !== 'string') return null;
    str = str.trim();
    if (!str) return null;

    let key = '';
    let hasCtrl = false;
    let hasAlt = false;
    let hasShift = false;
    let hasMeta = false;

    if (str === '+' || str.endsWith('++')) {
        key = '+';
        const modParts = str.slice(0, str.lastIndexOf('+')).split('+').map(p => p.trim()).filter(Boolean);
        for (const p of modParts) {
            const lower = p.toLowerCase();
            if (lower === 'ctrl' || lower === 'control') hasCtrl = true;
            if (lower === 'alt') hasAlt = true;
            if (lower === 'shift') hasShift = true;
            if (lower === 'meta' || lower === 'cmd') hasMeta = true;
        }
    } else {
        const parts = str.split('+').map(p => p.trim()).filter(Boolean);
        if (!parts.length) return null;
        key = parts[parts.length - 1];
        for (let i = 0; i < parts.length - 1; i++) {
            const p = parts[i].toLowerCase();
            if (p === 'ctrl' || p === 'control') hasCtrl = true;
            if (p === 'alt') hasAlt = true;
            if (p === 'shift') hasShift = true;
            if (p === 'meta' || p === 'cmd') hasMeta = true;
        }
    }

    return { key, hasCtrl, hasAlt, hasShift, hasMeta };
}

function matchesShortcut(event, shortcutStr) {
    if (!shortcutStr) return false;
    const parsed = parseShortcutString(shortcutStr);
    if (!parsed) return false;

    if (Boolean(event.ctrlKey) !== parsed.hasCtrl) return false;
    if (Boolean(event.altKey) !== parsed.hasAlt) return false;
    if (Boolean(event.metaKey) !== parsed.hasMeta) return false;

    if (parsed.key === '?' || parsed.key === '+') {
        // Shift modifier accepted for characters naturally requiring shift
    } else {
        if (Boolean(event.shiftKey) !== parsed.hasShift) return false;
    }

    const targetKey = parsed.key.toLowerCase();
    const eventKey = (event.key || '').toLowerCase();
    const eventCode = event.code || '';

    if (targetKey === 'space') {
        return eventKey === ' ' || eventKey === 'space' || eventCode === 'Space';
    }
    if (targetKey === '+') {
        return event.key === '+' || eventCode === 'NumpadAdd' || (event.key === '=' && event.shiftKey);
    }
    if (targetKey === '-') {
        return event.key === '-' || eventCode === 'NumpadSubtract';
    }
    if (targetKey === 'arrowleft' || targetKey === 'left') {
        return eventKey === 'arrowleft';
    }
    if (targetKey === 'arrowright' || targetKey === 'right') {
        return eventKey === 'arrowright';
    }
    if (targetKey === 'arrowup' || targetKey === 'up') {
        return eventKey === 'arrowup';
    }
    if (targetKey === 'arrowdown' || targetKey === 'down') {
        return eventKey === 'arrowdown';
    }
    if (targetKey === '?') {
        return event.key === '?';
    }

    return eventKey === targetKey || eventCode.toLowerCase() === `key${targetKey}`;
}

function isShortcutPressed(event, actionId) {
    const keyStr = userShortcuts[actionId];
    return matchesShortcut(event, keyStr);
}
const fansubSubtitles = new window.AniBaseSubtitles(videoElement, player);
if (window.AniBaseDiscordPresence) new window.AniBaseDiscordPresence(videoElement, () => ({
    anime_name: window.ANIME_NAME, episode: window.EPISODE_PATH,
    title: window.DISPLAY_TITLE || window.ANIME_NAME,
    label: (window.IS_MOVIE || window.ANIME_NAME === 'Movies') ? 'Movie' : window.CURRENT_EP_DISPLAY_NAME
}));

// Preview data arrives independently of playback and subtitle preparation.
let previewGeneration = 0;
let previewTimer = null;
let previewRequest = null;
let previewStarted = false;

function resetSeekPreview() {
    previewGeneration += 1;
    clearTimeout(previewTimer);
    previewRequest?.abort();
    previewRequest = null;
    previewStarted = false;
    player.setPreviewThumbnails({ enabled: false });
    if (player.elements.display.seekTooltip) {
        player.elements.display.seekTooltip.hidden = false;
    }
}

async function loadSeekPreview(generation, attempts = 0) {
    if (generation !== previewGeneration || attempts >= 70) return;
    const controller = new AbortController();
    previewRequest = controller;
    const timeout = setTimeout(() => controller.abort(), 10000);
    try {
        const url = buildEpisodeRoute(window.PREVIEW_URL_TEMPLATE,
            '/seek-preview/__ANIME__/__EPISODE__', window.ANIME_NAME, window.EPISODE_PATH);
        const response = await fetch(url, { signal: controller.signal });
        if (generation !== previewGeneration) return;
        if (response.status === 202 || response.status === 503) {
            const delay = response.status === 503 ? 10000 : 3000;
            previewTimer = setTimeout(() => loadSeekPreview(generation, attempts + 1), delay);
            return;
        }
        if (!response.ok) return;
        const data = await response.json();
        if (data.status !== 'ready' || !data.frames?.length) return;
        // Resolve images before handing data to Plyr. Its URL loader does not
        // handle failed images or cancel an in-flight load on episode changes.
        const images = await Promise.all([...new Set(data.frames.map(frame => frame.text))]
            .map(src => new Promise((resolve, reject) => {
                const img = new Image();
                const timer = setTimeout(() => reject(new Error('Preview image timeout')), 10000);
                img.onload = () => { clearTimeout(timer); resolve(img); };
                img.onerror = () => { clearTimeout(timer); reject(new Error('Preview image unavailable')); };
                img.src = src;
            })));
        if (generation !== previewGeneration) return;
        player.setPreviewThumbnails({ enabled: true, src: done => done([{
            frames: data.frames, urlPrefix: '',
            width: images[0].naturalWidth, height: images[0].naturalHeight
        }]) });
        // The bundled Plyr destroy() removes DOM but does not unregister these
        // listeners. Install equivalent shared handlers once below instead.
        player.previewThumbnails.listeners = () => {};
    } catch (error) {
        // A transient fetch/image failure must not disable previews until reload.
        if (generation === previewGeneration) {
            previewTimer = setTimeout(() => loadSeekPreview(generation, attempts + 1), 10000);
        }
    } finally {
        clearTimeout(timeout);
        if (previewRequest === controller) previewRequest = null;
    }
}

function startSeekPreview(delayMs = 0) {
    if (previewStarted) return;
    previewStarted = true;
    const generation = previewGeneration;
    clearTimeout(previewTimer);
    if (delayMs > 0) {
        previewTimer = setTimeout(() => {
            if (!_seekingActive && !videoElement.paused) loadSeekPreview(generation);
        }, delayMs);
    } else {
        loadSeekPreview(generation);
    }
}

function hookSeekPreviewEvents() {
    const container = player.elements?.container || videoElement.closest('.video-player');
    if (!container) return;
    const progressBar = container.querySelector('input[data-plyr="seek"]') || container.querySelector('.plyr__progress');
    if (progressBar) {
        progressBar.addEventListener('pointerenter', () => startSeekPreview(0), { once: true });
        progressBar.addEventListener('touchstart',   () => startSeekPreview(0), { once: true, passive: true });
    }
}
player.on('ready', hookSeekPreviewEvents);
// Fallback ramah-I/O: Hanya muat thumbnail seekbar setelah pemutaran stabil >45 detik tanpa interupsi seek
player.on('playing', () => {
    if (!previewStarted) startSeekPreview(45000);
});
player.on('play seeked', () => {
    const preview = player.previewThumbnails;
    if (preview?.loaded) preview.toggleThumbContainer(false, true);
});
player.on('timeupdate', () => {
    const preview = player.previewThumbnails;
    if (preview?.loaded) preview.lastTime = videoElement.currentTime;
});
window.addEventListener('pagehide', resetSeekPreview);

const SEEK_STEP_SECONDS = 5;
const SEEK_FEEDBACK_RESET_MS = 700;
const seekFeedbackState = {
    direction: null,
    total: 0,
    targetTime: null,
    seekTimer: null,
    hideTimer: null,
    resetTimer: null
};

function createSeekFeedback(container, direction) {
    const feedback = document.createElement('div');
    feedback.className = `player-seek-feedback player-seek-feedback--${direction}`;
    feedback.setAttribute('aria-hidden', 'true');
    feedback.innerHTML = direction === 'forward'
        ? '<strong>+5</strong><span aria-hidden="true">&#8250;</span>'
        : '<span aria-hidden="true">&#8249;</span><strong>-5</strong>';
    container.appendChild(feedback);
    return feedback;
}

function getSeekFeedback(direction) {
    const container = player.elements && player.elements.container;
    if (!container) return null;

    const selector = `.player-seek-feedback--${direction}`;
    return container.querySelector(selector) || createSeekFeedback(container, direction);
}

function showSeekFeedback(direction, stepSeconds = SEEK_STEP_SECONDS) {
    const feedback = getSeekFeedback(direction);
    if (!feedback) return;

    const oppositeDirection = direction === 'forward' ? 'backward' : 'forward';
    const oppositeFeedback = getSeekFeedback(oppositeDirection);
    if (oppositeFeedback) oppositeFeedback.classList.remove('is-visible');

    if (seekFeedbackState.direction !== direction) {
        seekFeedbackState.total = 0;
    }
    seekFeedbackState.direction = direction;
    seekFeedbackState.total += stepSeconds;

    const amount = direction === 'forward'
        ? `+${seekFeedbackState.total}`
        : `-${seekFeedbackState.total}`;
    feedback.querySelector('strong').textContent = amount;
    feedback.classList.remove('is-pulsing');
    void feedback.offsetWidth;
    feedback.classList.add('is-visible', 'is-pulsing');

    clearTimeout(seekFeedbackState.hideTimer);
    clearTimeout(seekFeedbackState.resetTimer);
    seekFeedbackState.hideTimer = setTimeout(() => {
        feedback.classList.remove('is-visible', 'is-pulsing');
    }, SEEK_FEEDBACK_RESET_MS);
    seekFeedbackState.resetTimer = setTimeout(() => {
        seekFeedbackState.direction = null;
        seekFeedbackState.total = 0;
    }, SEEK_FEEDBACK_RESET_MS + 180);
}

function isSeekTargetBuffered(targetTime) {
    const ranges = videoElement.buffered;
    if (!ranges || !ranges.length) return false;
    for (let index = 0; index < ranges.length; index += 1) {
        if (targetTime >= ranges.start(index) && targetTime <= ranges.end(index) - 0.1) {
            return true;
        }
    }
    return false;
}

function applyMediaSeek(targetTime) {
    if (videoElement) {
        videoElement.currentTime = targetTime;
    } else if (player) {
        player.currentTime = targetTime;
    }
}

let timelineDragging = false;
let timelineTarget = null;
function handleTimelineSeek(event) {
    const input = event.currentTarget;
    const duration = Number(player.duration);
    if (!Number.isFinite(duration) || duration <= 0) return false;
    input.removeAttribute('seek-value');
    timelineTarget = Math.max(0, Math.min(duration, Number(input.value) / Number(input.max) * duration));
    clearTimeout(seekFeedbackState.seekTimer);
    seekFeedbackState.targetTime = null;
    if (!timelineDragging) commitTimelineSeek();
    return false; // Suppress Plyr's per-input media seek, preserving its UI.
}
function commitTimelineSeek() {
    timelineDragging = false;
    if (timelineTarget === null) return;
    applyMediaSeek(timelineTarget);
    timelineTarget = null;
}
window.addEventListener('pointerdown', event => {
    if (event.target.matches?.('input[data-plyr="seek"]')) {
        timelineDragging = true;
        timelineTarget = null;
        cancelRecoveryTimer();
    }
}, true);
window.addEventListener('pointerup', commitTimelineSeek, true);
window.addEventListener('pointercancel', commitTimelineSeek, true);
window.addEventListener('blur', commitTimelineSeek);

function seekByShortcut(direction, stepSeconds = SEEK_STEP_SECONDS) {
    const duration = Number(player.duration || videoElement.duration || 0);
    const currentTime = seekFeedbackState.targetTime === null
        ? Number(videoElement?.currentTime || player.currentTime || 0)
        : seekFeedbackState.targetTime;
    const delta = direction === 'forward' ? stepSeconds : -stepSeconds;
    seekFeedbackState.targetTime = Math.max(
        0,
        duration ? Math.min(duration, currentTime + delta) : currentTime + delta
    );

    showSeekFeedback(direction, stepSeconds);

    const targetIsBuffered = isSeekTargetBuffered(seekFeedbackState.targetTime);
    clearTimeout(seekFeedbackState.seekTimer);
    // Jika target sudah ada di dalam buffer, eksekusi instan (10ms).
    // Jika belum di-buffer, debounce sangat singkat (35ms) agar ketukan beruntun terkumpul tanpa terasa lag.
    seekFeedbackState.seekTimer = setTimeout(() => {
        if (seekFeedbackState.targetTime !== null) {
            applyMediaSeek(seekFeedbackState.targetTime);
            seekFeedbackState.targetTime = null;
        }
    }, targetIsBuffered ? 10 : 35);
}

// Saat tombol seek dilepas (keyup), segera eksekusi seek instan tanpa menunggu sisa timer
window.addEventListener('keyup', (event) => {
    if (seekFeedbackState.targetTime === null) return;
    if (['ArrowLeft', 'ArrowRight', 'j', 'l', 'J', 'L'].includes(event.key) || event.key.startsWith('Arrow')) {
        clearTimeout(seekFeedbackState.seekTimer);
        applyMediaSeek(seekFeedbackState.targetTime);
        seekFeedbackState.targetTime = null;
    }
});

// Recover one stalled media connection without restarting the server. A second
// stall in the same episode is left visible rather than entering a reload loop.
let recoveryTimer = null;
let recoveryUsed = false;
let mediaLoadController = new AbortController();
function cancelRecoveryTimer() {
    clearTimeout(recoveryTimer);
    recoveryTimer = null;
}

// Jangan arm recovery saat seeking — seek normal selalu menyebabkan "waiting" sesaat.
// Recovery hanya untuk stall sejati (bukan seek) di luar periode seeking aktif.
let _seekingActive = false;
videoElement.addEventListener('seeking', () => { _seekingActive = true; cancelRecoveryTimer(); });
videoElement.addEventListener('seeked',  () => { _seekingActive = false; });

function armStreamRecovery() {
    // Jangan recovery saat sedang seeking, paused, ended, atau error
    if (_seekingActive || recoveryUsed || videoElement.paused || videoElement.ended || videoElement.error) return;
    cancelRecoveryTimer();
    const episode = window.EPISODE_PATH;
    const position = videoElement.currentTime;
    // Gunakan timeout lebih panjang (20 detik) agar seek ke bagian yang belum di-buffer punya waktu cukup
    recoveryTimer = setTimeout(() => {
        if (episode !== window.EPISODE_PATH || videoElement.paused || videoElement.ended
            || videoElement.error || Math.abs(videoElement.currentTime - position) > .5
            || _seekingActive) return;
        recoveryUsed = true;
        const target = seekFeedbackState.targetTime ?? videoElement.currentTime;
        clearTimeout(seekFeedbackState.seekTimer);
        seekFeedbackState.targetTime = null;
        const signal = mediaLoadController.signal;
        videoElement.addEventListener('loadedmetadata', () => {
            const duration = videoElement.duration;
            videoElement.currentTime = Math.max(0, Number.isFinite(duration)
                ? Math.min(target, Math.max(0, duration - .1)) : target);
            videoElement.play().catch(() => {});
        }, { once: true, signal });
        showScreenshotToast('Reconnecting video…', { duration: 2500 });
        videoElement.load();
    }, 20000);
}
videoElement.addEventListener('waiting', armStreamRecovery);
videoElement.addEventListener('stalled', armStreamRecovery);
videoElement.addEventListener('playing', cancelRecoveryTimer);
videoElement.addEventListener('play', () => {
    if (!_seekingActive && videoElement.readyState < 3) armStreamRecovery();
});
videoElement.addEventListener('pause', cancelRecoveryTimer);
window.addEventListener('pagehide', cancelRecoveryTimer);

// Pindahkan toast ke dalam kontainer Plyr agar terlihat saat fullscreen
player.on('ready', () => {
    const plyrContainer = document.querySelector('.plyr');
    const toast = document.getElementById('screenshotToast');
    const malToast = document.getElementById('malScrobbleToast');
    const ratingModalEl = document.getElementById('completionRatingModal');
    if (plyrContainer && toast) {
        plyrContainer.appendChild(toast);
    }
    if (plyrContainer && malToast) {
        plyrContainer.appendChild(malToast);
    }
    if (plyrContainer && ratingModalEl) {
        plyrContainer.appendChild(ratingModalEl);
    }
    if (plyrContainer) {
        getSeekFeedback('backward');
        getSeekFeedback('forward');
    }
    createEpisodesDrawer();

    // Studio-Grade Cinema Aperture Enter / Exit Fullscreen Choreography
    // Uses GPU-composited clip-path, transform, opacity, and blur (zero conflict with --video-zoom)
    const activeFsAnims = [];
    let fsVeilEl = null;
    let fsBadgeEl = null;

    function ensureFsChoreographyNodes() {
        const container = player.elements && player.elements.container;
        if (!container) return;
        if (!fsVeilEl || !container.contains(fsVeilEl)) {
            fsVeilEl = document.createElement('div');
            fsVeilEl.className = 'player-fs-veil';
            fsVeilEl.setAttribute('aria-hidden', 'true');
            container.appendChild(fsVeilEl);
        }
        if (!fsBadgeEl || !container.contains(fsBadgeEl)) {
            fsBadgeEl = document.createElement('div');
            fsBadgeEl.className = 'player-fs-badge';
            fsBadgeEl.setAttribute('aria-hidden', 'true');
            fsBadgeEl.innerHTML = '<span class="player-fs-badge-dot"></span><span class="player-fs-badge-text">THEATER MODE</span>';
            container.appendChild(fsBadgeEl);
        }
    }

    function cancelFsAnims() {
        while (activeFsAnims.length) {
            const anim = activeFsAnims.pop();
            try { anim.cancel(); } catch (_) {}
        }
    }

    function runFsAnim(el, keyframes, options) {
        if (!el || typeof el.animate !== 'function') return;
        const anim = el.animate(keyframes, options);
        activeFsAnims.push(anim);
        const cleanup = () => {
            const idx = activeFsAnims.indexOf(anim);
            if (idx >= 0) activeFsAnims.splice(idx, 1);
        };
        anim.onfinish = cleanup;
        anim.oncancel = cleanup;
    }

    function animateFullscreenTransition(entering) {
        if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
            return;
        }
        cancelFsAnims();
        ensureFsChoreographyNodes();

        const expoOut = 'cubic-bezier(0.19, 1, 0.22, 1)';
        const springEase = 'cubic-bezier(0.22, 1, 0.36, 1)';

        requestAnimationFrame(() => {
            if (entering) {
                const videoWrap = player.elements?.container?.querySelector('.plyr__video-wrapper');
                const controlsEl = player.elements?.controls;

                // 1. Anamorphic Cinema Aperture Open (clip-path iris + optical exposure lift)
                runFsAnim(
                    videoWrap,
                    [
                        {
                            clipPath: 'inset(9% 7% 9% 7% round 28px)',
                            transform: 'scale(0.955)',
                            filter: 'brightness(0.72) saturate(0.82)',
                        },
                        {
                            clipPath: 'inset(0% 0% 0% 0% round 0px)',
                            transform: 'scale(1)',
                            filter: 'brightness(1) saturate(1)',
                        },
                    ],
                    { duration: 480, easing: expoOut }
                );

                // 2. Theme-Tinted Rim Light Aperture Sweep
                runFsAnim(
                    fsVeilEl,
                    [
                        { opacity: 0, clipPath: 'inset(9% 7% 9% 7% round 28px)' },
                        { opacity: 1, clipPath: 'inset(3% 2.5% 3% 2.5% round 14px)', offset: 0.32 },
                        { opacity: 0, clipPath: 'inset(0% 0% 0% 0% round 0px)' },
                    ],
                    { duration: 540, easing: expoOut }
                );

                // 3. Editorial "THEATER MODE" Micro Stamp (brief blur-in & dissolve)
                if (fsBadgeEl) {
                    const labelEl = fsBadgeEl.querySelector('.player-fs-badge-text');
                    if (labelEl) {
                        const epLabel = window.IS_MOVIE
                            ? 'CINEMA · FULLSCREEN'
                            : `${(window.CURRENT_EP_DISPLAY_NAME || 'THEATER').toUpperCase()} · FULLSCREEN`;
                        labelEl.textContent = epLabel;
                    }
                    runFsAnim(
                        fsBadgeEl,
                        [
                            { opacity: 0, transform: 'translate3d(-50%, -10px, 0) scale(0.94)', filter: 'blur(8px)' },
                            { opacity: 1, transform: 'translate3d(-50%, 0, 0) scale(1)', filter: 'blur(0px)', offset: 0.24 },
                            { opacity: 1, transform: 'translate3d(-50%, 0, 0) scale(1)', filter: 'blur(0px)', offset: 0.72 },
                            { opacity: 0, transform: 'translate3d(-50%, -6px, 0) scale(0.98)', filter: 'blur(6px)' },
                        ],
                        { duration: 1150, easing: springEase }
                    );
                }

                // 4. Floating Glass Control Dock choreographed arrival
                if (controlsEl && !player.elements.container.classList.contains('plyr--hide-controls')) {
                    runFsAnim(
                        controlsEl,
                        [
                            { transform: 'translate3d(-50%, 20px, 0) scale(0.96)', opacity: 0, filter: 'blur(8px)' },
                            { transform: 'translate3d(-50%, 0, 0) scale(1)', opacity: 1, filter: 'blur(0px)' },
                        ],
                        { duration: 420, delay: 75, easing: springEase, fill: 'backwards' }
                    );
                }
            } else {
                const stage = document.querySelector('.video-player');
                const headerActions = document.querySelector('.player-header-actions');
                const titleStack = document.querySelector('.player-title-stack');
                const headerMeta = document.querySelector('.player-header-meta');
                const statusLeft = document.querySelector('.player-status-bar .status-left');
                const statusNav = document.querySelector('.player-status-bar .player-navigation');

                // 1. Reverse Cinema Aperture Settle back into the rounded 16:9 frame
                runFsAnim(
                    stage,
                    [
                        {
                            transform: 'scale(1.038)',
                            filter: 'brightness(1.08)',
                            borderRadius: '4px',
                        },
                        {
                            transform: 'scale(1)',
                            filter: 'brightness(1)',
                            borderRadius: '16px',
                        },
                    ],
                    { duration: 420, easing: expoOut }
                );

                // Soft edge settle light pulse
                runFsAnim(
                    fsVeilEl,
                    [
                        { opacity: 0.85, clipPath: 'inset(0% 0% 0% 0% round 4px)' },
                        { opacity: 0, clipPath: 'inset(0% 0% 0% 0% round 16px)' },
                    ],
                    { duration: 420, easing: expoOut }
                );

                // 2. Staggered Blur-Spring Screening Room Reassembly
                runFsAnim(
                    headerActions,
                    [
                        { opacity: 0, transform: 'translate3d(-12px, -4px, 0)', filter: 'blur(6px)' },
                        { opacity: 1, transform: 'translate3d(0, 0, 0)', filter: 'blur(0px)' },
                    ],
                    { duration: 360, delay: 20, easing: springEase, fill: 'backwards' }
                );
                runFsAnim(
                    titleStack,
                    [
                        { opacity: 0, transform: 'translate3d(0, -10px, 0)', filter: 'blur(6px)' },
                        { opacity: 1, transform: 'translate3d(0, 0, 0)', filter: 'blur(0px)' },
                    ],
                    { duration: 380, delay: 45, easing: springEase, fill: 'backwards' }
                );
                runFsAnim(
                    headerMeta,
                    [
                        { opacity: 0, transform: 'translate3d(12px, -4px, 0)', filter: 'blur(6px)' },
                        { opacity: 1, transform: 'translate3d(0, 0, 0)', filter: 'blur(0px)' },
                    ],
                    { duration: 380, delay: 65, easing: springEase, fill: 'backwards' }
                );
                runFsAnim(
                    statusLeft,
                    [
                        { opacity: 0, transform: 'translate3d(0, 12px, 0)', filter: 'blur(6px)' },
                        { opacity: 1, transform: 'translate3d(0, 0, 0)', filter: 'blur(0px)' },
                    ],
                    { duration: 380, delay: 80, easing: springEase, fill: 'backwards' }
                );
                runFsAnim(
                    statusNav,
                    [
                        { opacity: 0, transform: 'translate3d(0, 12px, 0)', filter: 'blur(6px)' },
                        { opacity: 1, transform: 'translate3d(0, 0, 0)', filter: 'blur(0px)' },
                    ],
                    { duration: 380, delay: 110, easing: springEase, fill: 'backwards' }
                );
            }
        });
    }

    // Sinkronisasi Fullscreen Desktop App + Cinema Animation
    player.on('enterfullscreen', () => {
        document.body.classList.add('is-desktop-fullscreen');
        if (window.pywebview && window.pywebview.api && window.pywebview.api.set_fullscreen) {
            window.pywebview.api.set_fullscreen(true);
        }
        animateFullscreenTransition(true);
    });

    player.on('exitfullscreen', () => {
        document.body.classList.remove('is-desktop-fullscreen');
        if (window.pywebview && window.pywebview.api && window.pywebview.api.set_fullscreen) {
            window.pywebview.api.set_fullscreen(false);
        }
        animateFullscreenTransition(false);
    });

    // Fitur Resume + Bulletproof Initial Autoplay (Chromium, Zen/Firefox, & Desktop App)
    try {
        const urlParams = new URLSearchParams(window.location.search);
        const rawT = urlParams.get('t');
        if (rawT !== null && rawT !== '') {
            const paramT = parseFloat(rawT);
            if (Number.isFinite(paramT) && paramT >= 0) {
                window.INITIAL_SEEK_TIME = paramT;
            }
        }
        sessionStorage.removeItem('anibase_persistent_mini_player');
    } catch (_) {}

    const hasExplicitStartSeek = Number.isFinite(window.INITIAL_SEEK_TIME) && window.INITIAL_SEEK_TIME >= 0;
    const initialSeekTarget = hasExplicitStartSeek ? window.INITIAL_SEEK_TIME : window.RESUME_TIME;
    window.__anibaseHasPlayedAfterSeek = !hasExplicitStartSeek;

    let userManuallyPaused = false;
    let autoplayStarted = false;
    let resumeApplied = !(initialSeekTarget > 0);
    const initialSignal = mediaLoadController.signal;

    const markManualPause = () => {
        if (autoplayStarted) userManuallyPaused = true;
    };
    videoElement.addEventListener('pause', markManualPause, { signal: initialSignal });

    function attemptInitialAutoplay() {
        if (userManuallyPaused || !videoElement.paused || videoElement.ended) {
            autoplayStarted = true;
            return;
        }
        const playPromise = videoElement.play();
        if (playPromise && typeof playPromise.then === 'function') {
            playPromise.then(() => {
                autoplayStarted = true;
            }).catch(() => {});
        } else {
            autoplayStarted = true;
        }
    }

    function applyResumeAndPlay() {
        if (!resumeApplied && initialSeekTarget > 0) {
            resumeApplied = true;
            try {
                player.currentTime = initialSeekTarget;
            } catch (_) {}
        }
        attemptInitialAutoplay();
    }

    if (videoElement.readyState >= 1) {
        applyResumeAndPlay();
    } else {
        videoElement.addEventListener('loadedmetadata', applyResumeAndPlay, {
            once: true,
            signal: initialSignal,
        });
    }
    // Safety retry once first frame can play (covers streams whose metadata arrives before playable buffer)
    videoElement.addEventListener('canplay', () => {
        if (!autoplayStarted && !userManuallyPaused && videoElement.paused) {
            attemptInitialAutoplay();
        }
    }, { once: true, signal: initialSignal });
});

// Master Keyboard Shortcut Dispatcher
const shortcutsModal = document.getElementById('playerShortcutsModal');
const shortcutsBtn = document.getElementById('playerShortcutsBtn');
const closeShortcutsModalBtn = document.getElementById('closeShortcutsModalBtn');

function toggleShortcutsModal(show) {
    if (!shortcutsModal) return;
    const shouldOpen = (typeof show === 'boolean') ? show : shortcutsModal.hidden;
    shortcutsModal.hidden = !shouldOpen;
}

if (shortcutsBtn) {
    shortcutsBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        toggleShortcutsModal(true);
    });
}

if (closeShortcutsModalBtn) {
    closeShortcutsModalBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        toggleShortcutsModal(false);
    });
}

if (shortcutsModal) {
    shortcutsModal.addEventListener('click', (e) => {
        if (e.target === shortcutsModal) {
            toggleShortcutsModal(false);
        }
    });
}

// Post-Completion Quick Rating & Review Modal
const ratingModal = document.getElementById('completionRatingModal');
const closeRatingModalBtn = document.getElementById('closeRatingModalBtn');
const skipRatingModalBtn = document.getElementById('skipRatingModalBtn');
const completionRatingForm = document.getElementById('completionRatingForm');
const ratingStarsList = document.getElementById('ratingStarsList');
const ratingLabelDisplay = document.getElementById('ratingLabelDisplay');
const selectedRatingScoreInput = document.getElementById('selectedRatingScore');
const ratingCommentInput = document.getElementById('ratingCommentInput');
const submitRatingModalBtn = document.getElementById('submitRatingModalBtn');
const submitRatingBtnText = document.getElementById('submitRatingBtnText');
const ratingModalStatus = document.getElementById('ratingModalStatus');
const ratingModalAnimeTitle = document.getElementById('ratingModalAnimeTitle');
const ratingSyncHint = document.getElementById('ratingSyncHint');

const MAL_SCORE_LABELS = {
    1: '1 - Appalling',
    2: '2 - Horrible',
    3: '3 - Very Bad',
    4: '4 - Bad',
    5: '5 - Average',
    6: '6 - Fine',
    7: '7 - Good',
    8: '8 - Very Good',
    9: '9 - Great',
    10: '10 - Masterpiece'
};

let currentRatingModalMalId = null;
let currentRatingModalMetadataName = null;

function setModalRatingScore(score) {
    if (!selectedRatingScoreInput) return;
    const num = Math.max(0, Math.min(10, parseInt(score, 10) || 0));
    selectedRatingScoreInput.value = num;
    updateRatingStarsVisual(num);
}

function updateRatingStarsVisual(score) {
    if (!ratingStarsList) return;
    const buttons = ratingStarsList.querySelectorAll('.rating-star-btn');
    buttons.forEach((btn) => {
        const btnScore = parseInt(btn.dataset.score, 10) || 0;
        if (score > 0 && btnScore <= score) {
            btn.classList.add('is-active');
        } else {
            btn.classList.remove('is-active');
        }
    });
    if (ratingLabelDisplay) {
        if (score > 0 && MAL_SCORE_LABELS[score]) {
            ratingLabelDisplay.textContent = MAL_SCORE_LABELS[score];
        } else {
            ratingLabelDisplay.textContent = 'Select your score (1 - 10)';
        }
    }
}

if (ratingStarsList) {
    const starButtons = ratingStarsList.querySelectorAll('.rating-star-btn');
    starButtons.forEach((btn) => {
        btn.addEventListener('mouseenter', () => {
            const hoverScore = parseInt(btn.dataset.score, 10) || 0;
            starButtons.forEach((b) => {
                const bScore = parseInt(b.dataset.score, 10) || 0;
                if (hoverScore > 0 && bScore <= hoverScore) {
                    b.classList.add('is-active');
                } else {
                    b.classList.remove('is-active');
                }
            });
            if (ratingLabelDisplay && MAL_SCORE_LABELS[hoverScore]) {
                ratingLabelDisplay.textContent = MAL_SCORE_LABELS[hoverScore];
            }
        });
        btn.addEventListener('click', (e) => {
            e.preventDefault();
            const score = parseInt(btn.dataset.score, 10) || 0;
            setModalRatingScore(score);
        });
    });

    ratingStarsList.addEventListener('mouseleave', () => {
        const currentScore = parseInt(selectedRatingScoreInput ? selectedRatingScoreInput.value : 0, 10) || 0;
        updateRatingStarsVisual(currentScore);
    });
}

function openCompletionRatingModal(data = {}) {
    if (!ratingModal) return;
    const movieTitle = window.IS_MOVIE ? (window.DISPLAY_TITLE || window.CURRENT_EP_DISPLAY_NAME) : null;
    const animeKey = (data.metadata_name || movieTitle || window.ANIME_NAME || '').trim();
    if (!animeKey) return;
    const sessionKey = 'rated_prompt_seen_' + animeKey;
    if (sessionStorage.getItem(sessionKey)) return;

    const displayTitle = data.anime_title || movieTitle || data.metadata_name || window.ANIME_NAME;
    if (ratingModalAnimeTitle && displayTitle) {
        ratingModalAnimeTitle.textContent = displayTitle;
    }
    currentRatingModalMalId = data.mal_id || null;
    currentRatingModalMetadataName = data.metadata_name || movieTitle || window.ANIME_NAME;

    if (data.mal_authenticated) {
        if (ratingSyncHint) ratingSyncHint.textContent = '(Saved locally & synced to MyAnimeList)';
        if (submitRatingBtnText) submitRatingBtnText.textContent = 'Save & Sync to MyAnimeList';
    } else {
        if (ratingSyncHint) ratingSyncHint.textContent = '(Saved locally. Connect MAL in Settings to sync)';
        if (submitRatingBtnText) submitRatingBtnText.textContent = 'Save Rating & Review';
    }

    const prefillScore = parseInt(data.user_score, 10) || 0;
    setModalRatingScore(prefillScore);

    if (ratingCommentInput && typeof data.user_comments === 'string') {
        ratingCommentInput.value = data.user_comments;
    }

    if (ratingModalStatus) {
        ratingModalStatus.hidden = true;
        ratingModalStatus.className = 'rating-modal-status';
        ratingModalStatus.textContent = '';
    }

    if (submitRatingModalBtn) {
        submitRatingModalBtn.disabled = false;
    }

    ratingModal.hidden = false;
}

function closeCompletionRatingModal(markDismissed = true) {
    if (!ratingModal) return;
    ratingModal.hidden = true;
    if (markDismissed) {
        const animeKey = (currentRatingModalMetadataName || window.ANIME_NAME || '').trim();
        sessionStorage.setItem('rated_prompt_seen_' + animeKey, '1');
    }
}

if (closeRatingModalBtn) {
    closeRatingModalBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        closeCompletionRatingModal(true);
    });
}

if (skipRatingModalBtn) {
    skipRatingModalBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        closeCompletionRatingModal(true);
    });
}

if (ratingModal) {
    ratingModal.addEventListener('click', (e) => {
        if (e.target === ratingModal) {
            closeCompletionRatingModal(true);
        }
    });
}

if (completionRatingForm) {
    completionRatingForm.addEventListener('submit', (e) => {
        e.preventDefault();
        const score = parseInt(selectedRatingScoreInput ? selectedRatingScoreInput.value : 0, 10) || 0;
        const comments = ratingCommentInput ? ratingCommentInput.value.trim() : '';

        if (score < 1 || score > 10) {
            if (ratingModalStatus) {
                ratingModalStatus.hidden = false;
                ratingModalStatus.className = 'rating-modal-status is-error';
                ratingModalStatus.textContent = 'Please select a score from 1 to 10.';
            }
            return;
        }

        if (submitRatingModalBtn) submitRatingModalBtn.disabled = true;
        if (submitRatingBtnText) submitRatingBtnText.textContent = 'Saving...';
        if (ratingModalStatus) ratingModalStatus.hidden = true;

        fetch('/api/mal/rate-review', {
            method: 'POST',
            headers: actionHeaders({ 'Content-Type': 'application/json' }),
            body: JSON.stringify({
                anime_name: window.ANIME_NAME,
                metadata_name: currentRatingModalMetadataName || (window.IS_MOVIE ? window.DISPLAY_TITLE : window.ANIME_NAME),
                episode: window.EPISODE_PATH,
                mal_id: currentRatingModalMalId,
                score: score,
                comments: comments,
                status: 'completed'
            })
        }).then((response) => {
            return response.json().then((json) => {
                if (!response.ok || !json.ok) {
                    throw new Error(json.error || 'Failed to submit rating & review');
                }
                return json;
            });
        }).then((data) => {
            if (ratingModalStatus) {
                ratingModalStatus.hidden = false;
                ratingModalStatus.className = 'rating-modal-status is-success';
                ratingModalStatus.textContent = 'Rating & review saved successfully!';
            }
            if (submitRatingBtnText) submitRatingBtnText.textContent = 'Saved!';
            const animeKey = (window.ANIME_NAME || '').trim();
            sessionStorage.setItem('rated_prompt_seen_' + animeKey, '1');
            setTimeout(() => {
                closeCompletionRatingModal(false);
                showMalScrobbleToast(`Rated ${score}/10 on MyAnimeList`, { duration: 4000 });
            }, 1200);
        }).catch((err) => {
            if (submitRatingModalBtn) submitRatingModalBtn.disabled = false;
            if (submitRatingBtnText) submitRatingBtnText.textContent = 'Save Rating & Review';
            if (ratingModalStatus) {
                ratingModalStatus.hidden = false;
                ratingModalStatus.className = 'rating-modal-status is-error';
                ratingModalStatus.textContent = err.message || 'Error saving review.';
            }
        });
    });
}


// --- Centered Volume HUD Overlay (OSD) ---
let volumeHudTimer = null;
let volumeHudEl = null;

function getVolumeHUD() {
    if (!volumeHudEl && player.elements && player.elements.container) {
        volumeHudEl = document.createElement('div');
        volumeHudEl.className = 'player-hud-volume';
        volumeHudEl.hidden = true;
        volumeHudEl.setAttribute('aria-hidden', 'true');
        volumeHudEl.innerHTML = `
            <span class="player-hud-vol-icon" aria-hidden="true"></span>
            <div class="player-hud-vol-track">
                <div class="player-hud-vol-fill"></div>
            </div>
            <span class="player-hud-vol-text"></span>
        `;
        player.elements.container.appendChild(volumeHudEl);
    }
    return volumeHudEl;
}

function showVolumeHUD(percent, isMuted = false) {
    const hud = getVolumeHUD();
    if (!hud) return;

    const fill = hud.querySelector('.player-hud-vol-fill');
    const text = hud.querySelector('.player-hud-vol-text');
    const icon = hud.querySelector('.player-hud-vol-icon');

    const displayPercent = isMuted ? 0 : Math.max(0, Math.min(100, Math.round(percent)));
    if (fill) fill.style.width = `${displayPercent}%`;
    if (text) text.textContent = isMuted ? 'Muted' : `${displayPercent}%`;

    if (icon) {
        if (isMuted || displayPercent === 0) {
            icon.innerHTML = `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 5L6 9H2v6h4l5 4V5z"></path><line x1="23" y1="9" x2="17" y2="15"></line><line x1="17" y1="9" x2="23" y2="15"></line></svg>`;
        } else if (displayPercent < 40) {
            icon.innerHTML = `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 5L6 9H2v6h4l5 4V5z"></path><path d="M15.54 8.46a5 5 0 0 1 0 7.07"></path></svg>`;
        } else {
            icon.innerHTML = `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 5L6 9H2v6h4l5 4V5z"></path><path d="M19.07 4.93a10 10 0 0 1 0 14.14"></path><path d="M15.54 8.46a5 5 0 0 1 0 7.07"></path></svg>`;
        }
    }

    hud.hidden = false;
    hud.classList.remove('is-fading-out');
    void hud.offsetWidth;
    hud.classList.add('is-visible');

    clearTimeout(volumeHudTimer);
    volumeHudTimer = setTimeout(() => {
        hud.classList.remove('is-visible');
        hud.classList.add('is-fading-out');
        setTimeout(() => {
            if (!hud.classList.contains('is-visible')) {
                hud.hidden = true;
                hud.classList.remove('is-fading-out');
            }
        }, 220);
    }, 1200);
}

// --- Centered Speed HUD Overlay (OSD) ---
let speedHudTimer = null;
let speedHudEl = null;

function getSpeedHUD() {
    if (!speedHudEl && player.elements && player.elements.container) {
        speedHudEl = document.createElement('div');
        speedHudEl.className = 'player-hud-speed';
        speedHudEl.hidden = true;
        speedHudEl.setAttribute('aria-hidden', 'true');
        speedHudEl.innerHTML = `
            <span class="player-hud-speed-icon" aria-hidden="true">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                    <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"></polygon>
                </svg>
            </span>
            <span class="player-hud-speed-text"></span>
        `;
        player.elements.container.appendChild(speedHudEl);
    }
    return speedHudEl;
}

function showSpeedHUD(speed) {
    const hud = getSpeedHUD();
    if (!hud) return;

    const text = hud.querySelector('.player-hud-speed-text');
    if (text) text.textContent = `${speed}x`;

    hud.hidden = false;
    hud.classList.remove('is-fading-out');
    void hud.offsetWidth;
    hud.classList.add('is-visible');

    clearTimeout(speedHudTimer);
    speedHudTimer = setTimeout(() => {
        hud.classList.remove('is-visible');
        hud.classList.add('is-fading-out');
        setTimeout(() => {
            if (!hud.classList.contains('is-visible')) {
                hud.hidden = true;
                hud.classList.remove('is-fading-out');
            }
        }, 220);
    }, 900);
}

function adjustVolume(delta) {
    if (delta > 0 && player.muted) {
        player.muted = false;
    }
    const newVol = Math.max(0, Math.min(1, (player.volume || 1) + delta));
    player.volume = newVol;
    const volPercent = Math.round(newVol * 100);
    showVolumeHUD(volPercent, player.muted);
}

function toggleSubtitlesShortcut() {
    if (typeof currentSubtitleTrackId !== 'undefined' && typeof disableSubtitles === 'function') {
        if (currentSubtitleTrackId !== 'off') {
            disableSubtitles();
            showScreenshotToast('Subtitles: Off', { icon: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="5" width="20" height="14" rx="2"></rect><path d="M7 15h4M15 15h2M7 11h2M13 11h4"></path></svg>', duration: 1500 });
        } else {
            const preferredLang = typeof getPreferredSubtitleLang === 'function' ? getPreferredSubtitleLang() : null;
            const track = (preferredLang && availableSubtitleTracks.find(t => t.language === preferredLang)) ||
                          availableSubtitleTracks.find(t => t.is_default) ||
                          availableSubtitleTracks[0];
            if (track && typeof selectSubtitleTrack === 'function') {
                selectSubtitleTrack(track.id, track.language);
                showScreenshotToast(`Subtitles: ${track.title || track.language || 'On'}`, { icon: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="5" width="20" height="14" rx="2"></rect><path d="M7 15h4M15 15h2M7 11h2M13 11h4"></path></svg>', duration: 1500 });
            } else {
                player.toggleCaptions();
            }
        }
    } else {
        player.toggleCaptions();
    }
}

function navigateEpisodeShortcut(direction) {
    const state = getEpisodeState(window.EPISODE_PATH);
    const destination = direction === 'next' ? state.next : state.previous;
    const directionLabel = direction === 'next' ? 'next' : 'previous';
    if (!destination || !destination.dataset.episodePath) {
        showScreenshotToast(`No ${directionLabel} episode available`, {
            icon: direction === 'next' ? '&#8250;' : '&#8249;',
            duration: 1800
        });
        return;
    }
    if (!switchEpisode(destination.dataset.episodePath)) {
        window.location.href = destination.href;
    }
}

function takeScreenshotShortcut() {
    const canvas = document.createElement('canvas');
    canvas.width = videoElement.videoWidth;
    canvas.height = videoElement.videoHeight;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(videoElement, 0, 0, canvas.width, canvas.height);
    const imageData = canvas.toDataURL('image/png');

    fetch('/screenshot', {
        method: 'POST',
        headers: actionHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({ image: imageData })
    })
    .then(async res => {
        const data = await res.json().catch(() => ({}));
        if (!res.ok) throw data;
        return data;
    })
    .then(data => {
        if (data.status === 'success') {
            showScreenshotToast('Screenshot saved', { icon: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"></path><circle cx="12" cy="13" r="4"></circle></svg>' });
        } else {
            showScreenshotToast(data.message || 'Unable to save screenshot');
        }
    })
    .catch(err => {
        showScreenshotToast(err && err.message ? err.message : 'Unable to save screenshot', { isError: true });
    });
}

window.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
        if (ratingModal && !ratingModal.hidden) {
            event.preventDefault();
            closeCompletionRatingModal(true);
            return;
        }
        if (typeof isEpisodesDrawerOpen === 'function' && isEpisodesDrawerOpen()) {
            event.preventDefault();
            toggleEpisodesDrawer(false);
            return;
        }
        if (typeof isMiniFloating !== 'undefined' && isMiniFloating) {
            event.preventDefault();
            closeMiniPlayer();
            return;
        }
        if (shortcutsModal && !shortcutsModal.hidden) {
            event.preventDefault();
            toggleShortcutsModal(false);
            return;
        }
    }

    const target = event.target;
    const isTyping = target && (
        target.isContentEditable ||
        (target.matches && target.matches('input, textarea, select'))
    );
    if (isTyping) return;

    if (isShortcutPressed(event, 'shortcut_help')) {
        event.preventDefault();
        event.stopImmediatePropagation();
        toggleShortcutsModal();
        return;
    }

    if (isShortcutPressed(event, 'toggle_play')) {
        event.preventDefault();
        event.stopImmediatePropagation();
        player.togglePlay();
        return;
    }

    if (isShortcutPressed(event, 'toggle_fullscreen')) {
        event.preventDefault();
        event.stopImmediatePropagation();
        player.fullscreen.toggle();
        return;
    }

    if (isShortcutPressed(event, 'toggle_mute')) {
        event.preventDefault();
        event.stopImmediatePropagation();
        player.muted = !player.muted;
        showVolumeHUD(Math.round(player.volume * 100), player.muted);
        return;
    }

    if (isShortcutPressed(event, 'toggle_subtitles')) {
        event.preventDefault();
        event.stopImmediatePropagation();
        toggleSubtitlesShortcut();
        return;
    }

    if (isShortcutPressed(event, 'toggle_pip')) {
        event.preventDefault();
        event.stopImmediatePropagation();
        togglePictureInPicture();
        return;
    }

    if (isShortcutPressed(event, 'toggle_mini_player')) {
        event.preventDefault();
        event.stopImmediatePropagation();
        if (isMiniFloating) {
            isManualMini = false;
            toggleMiniPlayer(false);
        } else {
            toggleMiniPlayer(true, true);
        }
        return;
    }

    if (isShortcutPressed(event, 'seek_backward_large')) {
        event.preventDefault();
        event.stopImmediatePropagation();
        seekByShortcut('backward', 30);
        return;
    }
    if (isShortcutPressed(event, 'seek_forward_large')) {
        event.preventDefault();
        event.stopImmediatePropagation();
        seekByShortcut('forward', 30);
        return;
    }
    if (isShortcutPressed(event, 'seek_backward')) {
        event.preventDefault();
        event.stopImmediatePropagation();
        seekByShortcut('backward', 5);
        return;
    }
    if (isShortcutPressed(event, 'seek_forward')) {
        event.preventDefault();
        event.stopImmediatePropagation();
        seekByShortcut('forward', 5);
        return;
    }

    if (isShortcutPressed(event, 'volume_up')) {
        event.preventDefault();
        event.stopImmediatePropagation();
        adjustVolume(0.05);
        return;
    }
    if (isShortcutPressed(event, 'volume_down')) {
        event.preventDefault();
        event.stopImmediatePropagation();
        adjustVolume(-0.05);
        return;
    }

    if (isShortcutPressed(event, 'speed_up')) {
        event.preventDefault();
        event.stopImmediatePropagation();
        changePlaybackSpeed(1);
        return;
    }
    if (isShortcutPressed(event, 'speed_down')) {
        event.preventDefault();
        event.stopImmediatePropagation();
        changePlaybackSpeed(-1);
        return;
    }

    if (isShortcutPressed(event, 'next_episode')) {
        event.preventDefault();
        event.stopImmediatePropagation();
        navigateEpisodeShortcut('next');
        return;
    }
    if (isShortcutPressed(event, 'previous_episode')) {
        event.preventDefault();
        event.stopImmediatePropagation();
        navigateEpisodeShortcut('previous');
        return;
    }

    if (isShortcutPressed(event, 'toggle_playlist')) {
        event.preventDefault();
        event.stopImmediatePropagation();
        toggleEpisodesDrawer();
        return;
    }

    const isAniSkipKey = isShortcutPressed(event, 'aniskip');
    const isScreenshotKey = isShortcutPressed(event, 'screenshot');
    if (isAniSkipKey && typeof currentActiveSkipInterval !== 'undefined' && currentActiveSkipInterval && typeof skipOverlay !== 'undefined' && !skipOverlay.hidden) {
        event.preventDefault();
        event.stopImmediatePropagation();
        performSkip();
        return;
    }
    if (isScreenshotKey) {
        event.preventDefault();
        event.stopImmediatePropagation();
        takeScreenshotShortcut();
        return;
    }

    // Number keys 0 - 9 percentage seeking
    if (!event.ctrlKey && !event.altKey && !event.metaKey && !event.shiftKey && event.key >= '0' && event.key <= '9') {
        const pct = parseInt(event.key, 10) * 10;
        if (player.duration) {
            player.currentTime = (player.duration * pct) / 100;
            showScreenshotToast(`Seek: ${pct}%`, { icon: '&#9201;', duration: 1200 });
        }
    }
}, true);

videoElement.addEventListener('error', () => {
    const error = videoElement.error;
    console.error('Video Error Code:', error ? error.code : 'unknown', 'Message:', error ? error.message : '');
    hideEpisodeSwitchNotice();

    const toastOptions = window.VLC_AVAILABLE
        ? { actionLabel: 'Open in Media Player', onAction: playInVLC, duration: 6000 }
        : { actionLabel: 'Settings', onAction: openSettingsPage, duration: 6000 };
    const message = window.VLC_AVAILABLE
        ? 'Browser cannot play this codec. Try Media Player.'
        : 'Browser cannot play this codec. Configure Media Player in Settings.';

    showVlcToast(message, toastOptions);

    const playerContainer = document.querySelector('.video-player-container');
    if (playerContainer) {
        playerContainer.style.borderColor = 'var(--primary-hover)';
    }
});

// Countdown follows media time, so pausing/buffering never skips the ending.
const nextOverlay = document.createElement('section');
nextOverlay.className = 'player-next-overlay';
nextOverlay.hidden = true;
nextOverlay.setAttribute('aria-label', 'Next episode');
nextOverlay.innerHTML = '<span class="player-next-label">UP NEXT</span><strong class="player-next-title"></strong><span class="player-next-countdown"></span><div class="player-next-actions"><button type="button" class="player-next-play v2-flow-btn v2-flow-btn--sm"><svg class="v2-flow-arr v2-flow-arr--left" viewBox="0 0 24 24" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"></path><path d="m12 5 7 7-7 7"></path></svg><span class="v2-flow-text">Play next</span><span class="v2-flow-circle" aria-hidden="true"></span><svg class="v2-flow-arr v2-flow-arr--right" viewBox="0 0 24 24" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"></path><path d="m12 5 7 7-7 7"></path></svg></button><button type="button" class="player-next-cancel">Cancel</button></div>';
player.elements.container.appendChild(nextOverlay);
let nextEpisodeCancelled = false;
const nextTitle = nextOverlay.querySelector('.player-next-title');
const nextCountdown = nextOverlay.querySelector('.player-next-countdown');
function updateNextOverlay() {
    const duration = Number(videoElement.duration);
    const remaining = Math.max(0, duration - videoElement.currentTime);
    const next = getEpisodeState(window.EPISODE_PATH).next;
    const show = !nextEpisodeCancelled && next && Number.isFinite(duration) && duration > 0
        && remaining <= Math.min(10, duration / 4);
    nextOverlay.hidden = !show;
    if (!show) return;
    nextTitle.textContent = next.dataset.episodeDisplayName || `Episode ${next.dataset.episodeLabel || next.dataset.episodeNum || ''}`;
    const autoNextEnabled = window.PLAYER_AUTO_NEXT !== false;
    if (!autoNextEnabled) {
        nextCountdown.textContent = videoElement.ended || remaining <= 0.25
            ? 'Episode finished · Auto-next is off'
            : 'Auto-next is off in Settings';
        return;
    }
    if (videoElement.ended || remaining <= 0.25) {
        nextCountdown.textContent = 'Starting next episode...';
        return;
    }
    nextCountdown.textContent = `Starts in ${Math.ceil(remaining)}s${videoElement.paused ? ' · Paused' : ''}`;
}
nextOverlay.addEventListener('click', event => event.stopPropagation());
nextOverlay.addEventListener('keydown', event => event.stopPropagation());
nextOverlay.querySelector('.player-next-play').addEventListener('click', () => {
    const next = getEpisodeState(window.EPISODE_PATH).next;
    if (next) switchEpisode(next.dataset.episodePath, { autoplay: true });
});
nextOverlay.querySelector('.player-next-cancel').addEventListener('click', () => {
    nextEpisodeCancelled = true;
    nextOverlay.hidden = true;
});
player.on('timeupdate seeking play pause ended loadedmetadata', updateNextOverlay);

// Auto Next
player.on('ended', () => {
    const isAutoNextAllowed = window.PLAYER_AUTO_NEXT !== false && !nextEpisodeCancelled;
    const nextPath = (window.NEXT_EP_PATH && window.NEXT_EP_PATH !== 'None')
        ? window.NEXT_EP_PATH
        : (getEpisodeState(window.EPISODE_PATH).next?.dataset.episodePath || null);
    if (isAutoNextAllowed && nextPath) {
        switchEpisode(nextPath, { autoplay: true });
    } else {
        updateNextOverlay();
        sendWatchProgress();
    }
});

let rpcInterval;
let watchProgressInterval;

function formatTime(seconds) {
    if (isNaN(seconds)) return "00:00";
    if (seconds < 0) return "00:00"; // Handle negative values or NaN
    const h = Math.floor(seconds / 3600);
    const m = Math.floor((seconds % 3600) / 60);
    const s = Math.floor(seconds % 60);
    if (h > 0) {
        return `${h}:${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
    }
    return `${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
}

function updateStatus() {
    if (window.__anibaseHasPlayedAfterSeek === false) {
        return;
    }
    const currentTime = player.currentTime;
    const duration = player.duration;
    const timeStr = `${formatTime(currentTime)} / ${formatTime(duration)}`;

    fetch('/update_progress', {
        method: 'POST',
        headers: actionHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({
            anime_name: window.ANIME_NAME,
            episode: window.EPISODE_PATH,
            episode_num: window.CURRENT_EP_NUM,
            episode_display_name: window.CURRENT_EP_DISPLAY_NAME,
            time_str: timeStr,
            last_seconds: currentTime,
            duration: duration,
            rpc_session_id: RPC_SESSION_ID
        })
    }).then((response) => {
        if (!response.ok) {
            throw new Error('Progress update failed');
        }
    }).catch(() => {});
}

function sendWatchProgress(useKeepalive = false) {
    if (window.__anibaseHasPlayedAfterSeek === false) {
        return;
    }
    const currentTime = player.currentTime || 0;
    const duration = player.duration || 0;

    if (!window.ANIME_NAME || !window.EPISODE_PATH || !duration || isNaN(duration)) {
        return;
    }

    const progress = Math.round((currentTime / duration) * 100);
    const payload = {
        anime_name: window.ANIME_NAME,
        episode: window.EPISODE_PATH,
        progress: Math.max(0, Math.min(100, progress)),
        duration: duration,
        current_seconds: currentTime
    };

    fetch('/api/watch-status/progress', {
        method: 'POST',
        headers: actionHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify(payload),
        keepalive: useKeepalive
    }).then((response) => {
        if (!response.ok) {
            throw new Error('Watch progress update failed');
        }
        return response.json();
    }).then((data) => {
        if (data && data.scrobbled) {
            const epLabel = window.CURRENT_EP_LABEL || window.CURRENT_EP_NUM;
            const detailText = epLabel ? `Episode ${epLabel} marked as watched` : 'Marked as watched';
            showMalScrobbleToast(detailText, { duration: 4500 });
        }
        if (data && data.is_completed && data.watched) {
            openCompletionRatingModal(data);
        }
    }).catch(() => {});
}

function encodeEpisodePath(path) {
    return path.split('/').map(encodeURIComponent).join('/');
}

function buildEpisodeRoute(template, fallbackTemplate, animeName, episodePath) {
    const routeTemplate = template || fallbackTemplate;
    return routeTemplate
        .replace('__ANIME__', encodeURIComponent(animeName))
        .replace('__EPISODE__', encodeEpisodePath(episodePath));
}

function getPlayerUrl(episodePath) {
    return buildEpisodeRoute(
        window.PLAYER_URL_TEMPLATE,
        '/player/__ANIME__/__EPISODE__',
        window.ANIME_NAME,
        episodePath
    );
}

function getStreamUrl(episodePath) {
    return buildEpisodeRoute(
        window.STREAM_URL_TEMPLATE,
        '/stream/__ANIME__/__EPISODE__',
        window.ANIME_NAME,
        episodePath
    );
}

function getSubtitleUrl(episodePath, trackId = null) {
    let url = buildEpisodeRoute(
        window.SUBTITLE_URL_TEMPLATE,
        '/subtitle/__ANIME__/__EPISODE__',
        window.ANIME_NAME,
        episodePath
    );
    if (trackId) {
        const separator = url.includes('?') ? '&' : '?';
        url += `${separator}track=${encodeURIComponent(trackId)}`;
    }
    return url;
}

function getSubtitlesListUrl(episodePath) {
    return buildEpisodeRoute(
        window.SUBTITLES_LIST_URL_TEMPLATE,
        '/api/media/__ANIME__/__EPISODE__/subtitles',
        window.ANIME_NAME,
        episodePath
    );
}

function getSkipTimesUrl(episodePath, duration = null) {
    let url = buildEpisodeRoute(
        window.SKIP_TIMES_URL_TEMPLATE,
        '/api/media/__ANIME__/__EPISODE__/skip-times',
        window.ANIME_NAME,
        episodePath
    );
    if (duration && duration > 0) {
        const separator = url.includes('?') ? '&' : '?';
        url += `${separator}episodeLength=${encodeURIComponent(Math.round(duration))}`;
    }
    return url;
}

function getPlayUrl(episodePath) {
    return buildEpisodeRoute(
        window.PLAY_URL_TEMPLATE,
        '/play/__ANIME__/__EPISODE__',
        window.ANIME_NAME,
        episodePath
    );
}

function isAndroidDevice() {
    return /Android/i.test(navigator.userAgent || '');
}

function getActiveStreamUrl() {
    const sourceUrl = sourceElement && sourceElement.getAttribute('src');
    const streamUrl = sourceUrl || getStreamUrl(window.EPISODE_PATH);
    return new URL(streamUrl, window.location.href).href;
}

function buildMxPlayerIntentUrl(streamUrl) {
    const parsedUrl = new URL(streamUrl);
    const scheme = parsedUrl.protocol.replace(':', '');
    const intentPath = parsedUrl.href.replace(`${parsedUrl.protocol}//`, '');

    return `intent://${intentPath}#Intent;scheme=${scheme};package=${MX_PLAYER_PACKAGE};action=android.intent.action.VIEW;type=video/*;S.browser_fallback_url=${encodeURIComponent(streamUrl)};end`;
}

function openInMxPlayer() {
    const streamUrl = getActiveStreamUrl();
    const intentUrl = buildMxPlayerIntentUrl(streamUrl);

    window.location.href = intentUrl;
}

function getEpisodeCards() {
    return Array.from(document.querySelectorAll('.player-episode-card[data-episode-path]'));
}

function getEpisodeState(episodePath) {
    const cards = getEpisodeCards();
    const index = cards.findIndex(card => card.dataset.episodePath === episodePath);
    const card = index >= 0 ? cards[index] : null;

    return {
        cards,
        index,
        card,
        previous: index > 0 ? cards[index - 1] : null,
        next: index >= 0 && index < cards.length - 1 ? cards[index + 1] : null
    };
}

function updateEpisodeLink(link, card) {
    if (!link) return;

    if (!card) {
        link.hidden = true;
        link.setAttribute('aria-disabled', 'true');
        link.href = '#';
        link.dataset.episodePath = '';
        return;
    }

    link.hidden = false;
    link.removeAttribute('aria-disabled');
    link.href = card.href;
    link.dataset.episodePath = card.dataset.episodePath;
}

function updatePlayerEpisodeState(episodePath, options = {}) {
    const state = getEpisodeState(episodePath);

    if (!state.card) {
        return null;
    }

    state.cards.forEach(card => card.classList.remove('active'));
    state.card.classList.add('active');

    const episodeGrid = state.card.closest('.player-episode-grid');
    if (episodeGrid) {
        const centeredLeft = state.card.offsetLeft
            - ((episodeGrid.clientWidth - state.card.offsetWidth) / 2);
        episodeGrid.scrollTo({
            left: Math.max(0, centeredLeft),
            behavior: options.scrollBehavior || 'smooth'
        });
    }

    window.EPISODE_PATH = episodePath;
    window.CURRENT_EP_NUM = state.card.dataset.episodeNum || '';
    window.CURRENT_EP_LABEL = state.card.dataset.episodeLabel || window.CURRENT_EP_NUM || 'Unknown';
    window.CURRENT_EP_DISPLAY_NAME = state.card.dataset.episodeDisplayName || `Episode ${window.CURRENT_EP_LABEL}`;
    window.CURRENT_POSITION = state.card.dataset.listPosition || String(state.index + 1);
    window.NEXT_EP_PATH = state.next ? state.next.dataset.episodePath : null;
    if (typeof updateMiniPlayerSubtitle === 'function') {
        updateMiniPlayerSubtitle(window.CURRENT_EP_DISPLAY_NAME);
    }
    // Each card carries its persisted playback position. Keeping this value is
    // essential on first load and when switching episodes without a reload.
    window.RESUME_TIME = Math.max(0, Number(state.card.dataset.resumeSeconds || 0));

    if (episodeLine) {
        if (window.IS_MOVIE) {
            episodeLine.textContent = `Movie · ${window.CURRENT_POSITION} of ${window.TOTAL_EPISODES || state.cards.length} in collection`;
            const headingTitle = document.querySelector('.player-title-stack h1');
            if (headingTitle) {
                headingTitle.textContent = window.CURRENT_EP_DISPLAY_NAME;
            }
            window.DISPLAY_TITLE = window.CURRENT_EP_DISPLAY_NAME;
            document.title = `${window.CURRENT_EP_DISPLAY_NAME} - AniBase`;
            const backLink = document.querySelector('.player-header-actions a.player-back:not(.player-home)');
            if (backLink) {
                backLink.href = `/movie/${encodeURIComponent(episodePath)}`;
            }
        } else {
            episodeLine.textContent = `${window.CURRENT_EP_DISPLAY_NAME} (${window.CURRENT_POSITION} of ${window.TOTAL_EPISODES || state.cards.length} available)`;
        }
    }

    updateEpisodeLink(prevEpisodeLink, state.previous);
    updateEpisodeLink(nextEpisodeLink, state.next);

    if (typeof updateDrawerActiveState === 'function') {
        updateDrawerActiveState(episodePath);
    }

    return state;
}

function replaceSubtitleTrack(src) {
    if (!subtitleTrack) return;

    const newTrack = subtitleTrack.cloneNode(false);
    newTrack.src = 'data:text/vtt,WEBVTT%0A%0A';
    newTrack.dataset.subtitleSrc = src;
    subtitleTrack.remove();
    videoElement.appendChild(newTrack);
    subtitleTrack = newTrack;
    fansubSubtitles.load(src);
}

function showEpisodeSwitchNotice(message) {
    if (!episodeSwitchNotice) return;

    episodeSwitchNotice.textContent = message;
    episodeSwitchNotice.hidden = false;
}

function hideEpisodeSwitchNotice() {
    if (!episodeSwitchNotice) return;

    episodeSwitchNotice.hidden = true;
}

function switchEpisode(episodePath, options = {}) {
    if (!episodePath || episodePath === window.EPISODE_PATH || !sourceElement) {
        return false;
    }

    const state = getEpisodeState(episodePath);
    if (!state.card) {
        return false;
    }

    const shouldPushState = options.pushState !== false;
    const shouldAutoplay = options.autoplay !== undefined ? options.autoplay : !player.paused;
    const playerUrl = getPlayerUrl(episodePath);

    sendWatchProgress();
    if (rpcInterval) clearInterval(rpcInterval);
    if (watchProgressInterval) clearInterval(watchProgressInterval);

    isSoftSwitching = true;
    nextEpisodeCancelled = false;
    nextOverlay.hidden = true;
    timelineDragging = false;
    timelineTarget = null;
    cancelRecoveryTimer();
    recoveryUsed = false;
    _seekingActive = false;
    mediaLoadController.abort();
    mediaLoadController = new AbortController();
    clearTimeout(seekFeedbackState.seekTimer);
    seekFeedbackState.targetTime = null;
    resetSeekPreview();
    updatePlayerEpisodeState(episodePath);
    showEpisodeSwitchNotice(`Loading ${window.CURRENT_EP_DISPLAY_NAME || `Episode ${window.CURRENT_EP_LABEL || window.CURRENT_EP_NUM}`}...`);

    const resumeTime = window.RESUME_TIME;
    videoElement.addEventListener('loadedmetadata', () => {
        if (resumeTime > 0) player.currentTime = resumeTime;
        if (shouldAutoplay) player.play().catch(() => {});
    }, { once: true, signal: mediaLoadController.signal });
    videoElement.addEventListener('canplay', () => {
        isSoftSwitching = false;
        hideEpisodeSwitchNotice();
        const playerContainer = document.querySelector('.video-player-container');
        if (playerContainer) {
            playerContainer.style.borderColor = '';
        }
        updateStatus();
        sendWatchProgress();

        if (shouldAutoplay) {
            player.play().catch(() => {});
        }
    }, { once: true, signal: mediaLoadController.signal });

    sourceElement.src = getStreamUrl(episodePath);
    if (isSubtitleExplicitlyDisabled()) {
        disableSubtitles(false);
    } else {
        const preferredLang = getPreferredSubtitleLang();
        let targetTrackId = null;
        if (preferredLang && availableSubtitleTracks?.length) {
            const matched = availableSubtitleTracks.find(t => t.language === preferredLang);
            if (matched) targetTrackId = matched.id;
        }
        replaceSubtitleTrack(getSubtitleUrl(episodePath, targetTrackId));
    }
    fetchSubtitleTracks(episodePath);
    fetchSkipTimes(episodePath);
    videoElement.load();

    const switchingEpisode = episodePath;
    window.setTimeout(() => {
        if (window.EPISODE_PATH !== switchingEpisode) return;
        isSoftSwitching = false;
        hideEpisodeSwitchNotice();
    }, 15000);

    if (shouldPushState) {
        history.pushState({ episodePath }, '', playerUrl);
    }

    return true;
}

// Manage Discord status on playback
player.on('play', () => {
    window.__anibaseHasPlayedAfterSeek = true;
    updateStatus();
    sendWatchProgress();
    if (rpcInterval) clearInterval(rpcInterval);
    if (watchProgressInterval) clearInterval(watchProgressInterval);
    // Save the resume position independently of Discord presence.
    rpcInterval = setInterval(updateStatus, 15000);
    watchProgressInterval = setInterval(sendWatchProgress, 30000);
});

player.on('pause', () => {
    if (isSoftSwitching) {
        return;
    }

    if (rpcInterval) clearInterval(rpcInterval);
    if (watchProgressInterval) clearInterval(watchProgressInterval);
    sendWatchProgress();
});

// Clear Discord status when user closes the tab or navigates away
window.addEventListener('beforeunload', () => {
    sendWatchProgress(true);
});

history.replaceState({ episodePath: window.EPISODE_PATH }, '', window.location.href);

// Bring the episode being played into view on the initial Player load.
requestAnimationFrame(() => {
    updatePlayerEpisodeState(window.EPISODE_PATH, { scrollBehavior: 'auto' });
});

if (openMxPlayerBtn && isAndroidDevice()) {
    openMxPlayerBtn.hidden = false;
    openMxPlayerBtn.addEventListener('click', openInMxPlayer);
}

document.addEventListener('click', (event) => {
    const link = event.target.closest('[data-player-nav]');
    if (!link || link.getAttribute('aria-disabled') === 'true') {
        return;
    }

    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0) {
        return;
    }

    const episodePath = link.dataset.episodePath;
    if (!episodePath) {
        return;
    }

    event.preventDefault();

    if (!switchEpisode(episodePath)) {
        window.location.href = link.href;
    }
});

window.addEventListener('popstate', (event) => {
    const episodePath = event.state && event.state.episodePath;
    if (episodePath) {
        switchEpisode(episodePath, {
            pushState: false,
            autoplay: false
        });
    }
});

function playInVLC() {
    const url = getPlayUrl(window.EPISODE_PATH);

    fetch(url, {
        method: 'POST',
        headers: actionHeaders()
    })
        .then(async res => {
            const data = await res.json().catch(() => ({}));
            if (!res.ok) {
                throw data;
            }
            return data;
        })
        .then(data => {
            if(data.status === 'playing') {
                player.pause();
                showVlcToast('Opening video in Media Player...');
            } else if (data.message) {
                const needsSettings = data.status === 'vlc_not_configured' || data.status === 'vlc_not_found';
                showVlcToast(data.message, needsSettings ? {
                    actionLabel: 'Settings',
                    onAction: openSettingsPage,
                    duration: 6000
                } : {});
            } else {
                showVlcToast('Unable to open Media Player');
            }
        })
        .catch((error) => {
            showVlcToast(error && error.message ? error.message : 'Unable to contact server');
        });
}

function openSettingsPage() {
    window.location.href = '/settings';
}

function showToast(toastId, messageId, actionButton, message, options = {}) {
    const toast = document.getElementById(toastId);
    const msg = document.getElementById(messageId);
    if (!toast || !msg) return;

    msg.textContent = message;

    if (actionButton) {
        actionButton.hidden = true;
        actionButton.onclick = null;

        if (options.actionLabel && typeof options.onAction === 'function') {
            actionButton.textContent = options.actionLabel;
            actionButton.onclick = options.onAction;
            actionButton.hidden = false;
        }
    }

    // Dynamic icon support
    const iconSpan = toast.querySelector('.toast-icon');
    if (iconSpan) {
        if (options.icon) {
            iconSpan.innerHTML = options.icon;
        } else if (toastId === 'screenshotToast') {
            iconSpan.innerHTML = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"></path><circle cx="12" cy="13" r="4"></circle></svg>';
        }
    }

    toast.classList.add('show');

    if (toast.hideTimer) {
        clearTimeout(toast.hideTimer);
    }
    
    // Hide notification after specified duration or default 3 seconds
    toast.hideTimer = setTimeout(() => {
        toast.classList.remove('show');
    }, options.duration || 3000);
}

function showScreenshotToast(message, options = {}) {
    showToast('screenshotToast', 'screenshotToastMessage', null, message, options);
}

function showVlcToast(message, options = {}) {
    showToast('vlcToast', 'vlcToastMessage', vlcToastActionBtn, message, options);
}

function showMalScrobbleToast(message, options = {}) {
    const toast = document.getElementById('malScrobbleToast');
    if (!toast) {
        showScreenshotToast(message || 'Scrobbled to MyAnimeList', { icon: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="20 6 9 17 4 12"></polyline></svg>', duration: 3500 });
        return;
    }
    const epEl = document.getElementById('malScrobbleEpisode');
    if (epEl && message) {
        epEl.textContent = message;
    }
    toast.classList.add('show');
    if (toast.hideTimer) {
        clearTimeout(toast.hideTimer);
    }
    toast.hideTimer = setTimeout(() => {
        toast.classList.remove('show');
    }, options.duration || 4500);
}

const PLAYBACK_SPEED_STEPS = [1, 1.25, 1.5, 1.75, 2];

const VIDEO_ZOOM_MIN = 100;
const VIDEO_ZOOM_MAX = 200;
const VIDEO_ZOOM_STEP = 5;
const videoZoomRange = document.getElementById('videoZoomRange');
const videoZoomValue = document.getElementById('videoZoomValue');
const zoomOutBtn = document.getElementById('zoomOutBtn');
const zoomInBtn = document.getElementById('zoomInBtn');
const videoZoomControl = document.querySelector('.player-zoom-control');
const zoomToggleBtn = document.getElementById('playerZoomToggleBtn');
const zoomToggleLabel = document.getElementById('playerZoomToggleLabel');
const zoomMenu = document.getElementById('playerZoomMenu');
const zoomPresetButtons = Array.from(document.querySelectorAll('[data-zoom-preset]'));

function closeZoomMenu() {
    if (!zoomMenu || zoomMenu.hidden) return;
    zoomMenu.hidden = true;
    if (zoomToggleBtn) zoomToggleBtn.setAttribute('aria-expanded', 'false');
}

function setVideoZoom(value, announce = false) {
    const numericValue = Number(value);
    const zoom = Math.max(
        VIDEO_ZOOM_MIN,
        Math.min(VIDEO_ZOOM_MAX, Number.isFinite(numericValue) ? numericValue : VIDEO_ZOOM_MIN)
    );
    const roundedZoom = Math.round(zoom / VIDEO_ZOOM_STEP) * VIDEO_ZOOM_STEP;

    const zoomScale = String(roundedZoom / 100);
    const progressPct = ((roundedZoom - VIDEO_ZOOM_MIN) / (VIDEO_ZOOM_MAX - VIDEO_ZOOM_MIN)) * 100;
    videoElement.style.setProperty('--video-zoom', zoomScale);
    if (player.elements && player.elements.container) {
        player.elements.container.style.setProperty('--video-zoom', zoomScale);
    }
    if (videoZoomRange) {
        videoZoomRange.value = String(roundedZoom);
        videoZoomRange.style.setProperty('--zoom-pct', `${progressPct}%`);
    }
    if (videoZoomValue) {
        videoZoomValue.textContent = `${roundedZoom}%`;
        videoZoomValue.setAttribute('aria-label', `Video zoom ${roundedZoom} percent. Reset zoom`);
    }
    if (zoomToggleLabel) {
        zoomToggleLabel.textContent = `${roundedZoom}%`;
    }
    if (zoomToggleBtn) {
        zoomToggleBtn.classList.toggle('is-active', roundedZoom > VIDEO_ZOOM_MIN);
    }
    zoomPresetButtons.forEach((btn) => {
        btn.classList.toggle('is-active', Number(btn.dataset.zoomPreset) === roundedZoom);
    });
    if (zoomOutBtn) zoomOutBtn.disabled = roundedZoom <= VIDEO_ZOOM_MIN;
    if (zoomInBtn) zoomInBtn.disabled = roundedZoom >= VIDEO_ZOOM_MAX;
    if (announce) showScreenshotToast(`Video zoom: ${roundedZoom}%`, { icon: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="8"></circle><line x1="21" y1="21" x2="16.65" y2="16.65"></line></svg>', duration: 1400 });
}

function changeVideoZoom(direction) {
    const currentZoom = Number(videoZoomRange?.value || VIDEO_ZOOM_MIN);
    setVideoZoom(currentZoom + direction * VIDEO_ZOOM_STEP, true);
}

zoomToggleBtn?.addEventListener('click', (event) => {
    event.stopPropagation();
    if (!zoomMenu) return;
    const willOpen = zoomMenu.hidden;
    zoomMenu.hidden = !willOpen;
    zoomToggleBtn.setAttribute('aria-expanded', willOpen ? 'true' : 'false');
});
zoomMenu?.addEventListener('click', (event) => event.stopPropagation());
document.addEventListener('click', closeZoomMenu);
document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') closeZoomMenu();
});
zoomPresetButtons.forEach((btn) => {
    btn.addEventListener('click', () => {
        setVideoZoom(Number(btn.dataset.zoomPreset || VIDEO_ZOOM_MIN), true);
    });
});
videoZoomRange?.addEventListener('input', () => setVideoZoom(videoZoomRange.value));
videoZoomRange?.addEventListener('change', () => setVideoZoom(videoZoomRange.value, true));
zoomOutBtn?.addEventListener('click', () => changeVideoZoom(-1));
zoomInBtn?.addEventListener('click', () => changeVideoZoom(1));
videoZoomValue?.addEventListener('click', () => setVideoZoom(VIDEO_ZOOM_MIN, true));
videoZoomControl?.addEventListener('keydown', event => {
    const isPlus = event.key === '+' || event.code === 'NumpadAdd';
    const isMinus = event.key === '-' || event.code === 'NumpadSubtract';
    if (!isPlus && !isMinus) return;

    // +/- belongs to zoom while one of its controls is focused. Elsewhere,
    // the existing global shortcut continues to adjust playback speed.
    event.preventDefault();
    event.stopPropagation();
    changeVideoZoom(isPlus ? 1 : -1);
});
setVideoZoom(VIDEO_ZOOM_MIN);

function changePlaybackSpeed(direction) {
    const currentSpeed = Number(player.speed || videoElement.playbackRate || 1);
    const epsilon = 0.001;
    let nextSpeed;

    if (direction > 0) {
        nextSpeed = PLAYBACK_SPEED_STEPS.find(speed => speed > currentSpeed + epsilon);
        nextSpeed = nextSpeed === undefined ? PLAYBACK_SPEED_STEPS.at(-1) : nextSpeed;
    } else {
        nextSpeed = [...PLAYBACK_SPEED_STEPS].reverse().find(speed => speed < currentSpeed - epsilon);
        nextSpeed = nextSpeed === undefined ? PLAYBACK_SPEED_STEPS[0] : nextSpeed;
    }

    player.speed = nextSpeed;
    showSpeedHUD(nextSpeed);
}

// Mouse wheel controls volume inside the video, including fullscreen.
let volumeScrollDelta = 0;
let volumeScrollTime = 0;
player.elements.container.addEventListener('wheel', event => {
    if (event.ctrlKey || event.metaKey || event.altKey || event.shiftKey
        || !event.deltaY || Math.abs(event.deltaX) > Math.abs(event.deltaY)
        || event.target.closest('#playerEpisodesDrawer, .player-drawer-panel, .player-drawer-list, .player-shortcuts-modal-overlay, .plyr__menu__container, textarea, select, [contenteditable="true"]')) return;
    event.preventDefault();
    const direction = event.deltaY < 0 ? 1 : -1;
    const now = performance.now();
    // Touchpads emit many small pixel deltas. Accumulate a gesture before
    // applying a 5% step; conventional wheel ticks still respond immediately.
    if (now - volumeScrollTime > 200 || Math.sign(volumeScrollDelta) !== Math.sign(event.deltaY)) {
        volumeScrollDelta = 0;
    }
    volumeScrollTime = now;
    if (event.deltaMode === 0 && Math.abs(event.deltaY) < 40) {
        volumeScrollDelta += event.deltaY;
        if (Math.abs(volumeScrollDelta) < 40) return;
        volumeScrollDelta -= Math.sign(volumeScrollDelta) * 40;
    } else {
        volumeScrollDelta = 0;
    }
    const percent = Math.max(0, Math.min(100, Math.round(player.volume * 100) + direction * 5));
    if (direction > 0 && player.muted) player.muted = false;
    player.volume = percent / 100;
    showVolumeHUD(percent, player.muted);
}, { passive: false });

const grid = document.getElementById("episodeGrid");

document.getElementById("scrollLeft").onclick = function() {
    const scrollAmount = grid.clientWidth * 0.8;
    grid.scrollBy({
        left: -scrollAmount,
        behavior: "smooth"
    });
};

document.getElementById("scrollRight").onclick = function() {
    const scrollAmount = grid.clientWidth * 0.8;
    grid.scrollBy({
        left: scrollAmount,
        behavior: "smooth"
    });
};

// --- Subtitle Track Picker ---
const subtitlePickerBtn = document.getElementById('playerSubtitleBtn');
const subtitlePickerLabel = document.getElementById('playerSubtitleLabel');
const subtitlePickerMenu = document.getElementById('playerSubtitleMenu');

let availableSubtitleTracks = [];
let currentSubtitleTrackId = null;
let subtitleFetchController = null;

function isSubtitleExplicitlyDisabled() {
    const local = localStorage.getItem('anibase_subtitle_disabled');
    if (local !== null) {
        return local === 'true';
    }
    return window.PLAYER_DEFAULT_SUB === 'off';
}

function getPreferredSubtitleLang() {
    return localStorage.getItem('anibase_preferred_subtitle_lang') || window.PLAYER_DEFAULT_SUB || 'ind';
}

function updateSubtitlePickerButton(label) {
    if (subtitlePickerLabel) {
        subtitlePickerLabel.textContent = label;
    }
}

function toggleSubtitleMenu(show) {
    if (!subtitlePickerMenu || !subtitlePickerBtn) return;
    const shouldOpen = show !== undefined ? Boolean(show) : subtitlePickerMenu.hidden;
    subtitlePickerMenu.hidden = !shouldOpen;
    subtitlePickerBtn.setAttribute('aria-expanded', String(shouldOpen));
}

function renderSubtitleMenu() {
    if (!subtitlePickerMenu) return;
    subtitlePickerMenu.innerHTML = '';

    if (!availableSubtitleTracks || availableSubtitleTracks.length === 0) {
        const empty = document.createElement('div');
        empty.className = 'player-sub-empty';
        empty.textContent = 'No subtitles available';
        subtitlePickerMenu.appendChild(empty);
        updateSubtitlePickerButton('No Subtitles');
        return;
    }

    // 1. Off option
    const offItem = document.createElement('button');
    offItem.type = 'button';
    offItem.className = `player-sub-item ${currentSubtitleTrackId === 'off' ? 'active' : ''}`;
    offItem.setAttribute('role', 'menuitem');
    offItem.innerHTML = `
        <span class="sub-item-meta">
            <span class="sub-item-title">Off</span>
        </span>
        ${currentSubtitleTrackId === 'off' ? '<span class="sub-item-check" aria-hidden="true">&#10003;</span>' : ''}
    `;
    offItem.addEventListener('click', () => {
        disableSubtitles(true);
        toggleSubtitleMenu(false);
    });
    subtitlePickerMenu.appendChild(offItem);

    // 2. Track items
    availableSubtitleTracks.forEach(track => {
        const isActive = currentSubtitleTrackId === track.id;
        const item = document.createElement('button');
        item.type = 'button';
        item.className = `player-sub-item ${isActive ? 'active' : ''}`;
        item.setAttribute('role', 'menuitem');
        const badge = track.format ? `<span class="sub-item-badge">${track.format}</span>` : '';
        item.innerHTML = `
            <span class="sub-item-meta">
                <span class="sub-item-title">${escapeHtml(track.title)}</span>
                ${badge}
            </span>
            ${isActive ? '<span class="sub-item-check" aria-hidden="true">&#10003;</span>' : ''}
        `;
        item.addEventListener('click', () => {
            selectSubtitleTrack(track.id, track.language, true);
            toggleSubtitleMenu(false);
        });
        subtitlePickerMenu.appendChild(item);
    });

    // Update button label
    if (currentSubtitleTrackId === 'off') {
        updateSubtitlePickerButton('Sub: Off');
    } else {
        const activeTrack = availableSubtitleTracks.find(t => t.id === currentSubtitleTrackId);
        if (activeTrack) {
            const shortName = activeTrack.language && activeTrack.language !== 'und'
                ? activeTrack.language.toUpperCase()
                : (activeTrack.format ? activeTrack.format.toUpperCase() : 'Track');
            updateSubtitlePickerButton(`Sub: ${shortName}`);
        } else {
            updateSubtitlePickerButton('Subtitle');
        }
    }
}

function escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
}

function disableSubtitles(persist = true) {
    if (persist) {
        localStorage.setItem('anibase_subtitle_disabled', 'true');
    }
    currentSubtitleTrackId = 'off';
    fansubSubtitles.releaseRenderer();
    if (subtitleTrack) {
        subtitleTrack.src = 'data:text/vtt,WEBVTT%0A%0A';
        subtitleTrack.dataset.subtitleSrc = '';
    }
    for (const track of videoElement.textTracks) {
        track.mode = 'disabled';
    }
    if (player.captions) {
        player.captions.active = false;
    }
    renderSubtitleMenu();
}

function selectSubtitleTrack(trackId, trackLang = null, persist = true) {
    if (!trackId || trackId === 'off') {
        disableSubtitles(persist);
        return;
    }

    if (persist) {
        localStorage.removeItem('anibase_subtitle_disabled');
        if (trackLang && trackLang !== 'und') {
            localStorage.setItem('anibase_preferred_subtitle_lang', trackLang);
        }
    }

    currentSubtitleTrackId = trackId;
    if (player.captions) {
        player.captions.active = true;
    }

    const subUrl = getSubtitleUrl(window.EPISODE_PATH, trackId);
    replaceSubtitleTrack(subUrl);
    renderSubtitleMenu();
}

async function fetchSubtitleTracks(episodePath) {
    subtitleFetchController?.abort();
    subtitleFetchController = new AbortController();

    if (subtitlePickerMenu) {
        subtitlePickerMenu.innerHTML = '<div class="player-sub-loading">Loading subtitles...</div>';
    }

    try {
        const url = getSubtitlesListUrl(episodePath);
        const response = await fetch(url, { signal: subtitleFetchController.signal });
        if (!response.ok) throw new Error('Subtitles endpoint failed');
        const data = await response.json();
        
        availableSubtitleTracks = Array.isArray(data.tracks) ? data.tracks : [];
        const defaultTrackId = data.default_track_id;

        if (availableSubtitleTracks.length === 0) {
            currentSubtitleTrackId = null;
            renderSubtitleMenu();
            return;
        }

        // Determine which track to select
        if (isSubtitleExplicitlyDisabled()) {
            disableSubtitles(false);
            return;
        }

        const preferredLang = getPreferredSubtitleLang();
        let targetTrack = null;

        if (preferredLang) {
            targetTrack = availableSubtitleTracks.find(t => t.language === preferredLang);
        }
        if (!targetTrack && defaultTrackId) {
            targetTrack = availableSubtitleTracks.find(t => t.id === defaultTrackId);
        }
        if (!targetTrack) {
            targetTrack = availableSubtitleTracks[0];
        }

        if (targetTrack) {
            currentSubtitleTrackId = targetTrack.id;
            renderSubtitleMenu();
            // If the user's preferred track is different from the currently loaded subtitle track, switch it
            const currentSubSrc = subtitleTrack?.dataset?.subtitleSrc || '';
            const desiredSubUrl = getSubtitleUrl(episodePath, targetTrack.id);
            if (currentSubSrc && currentSubSrc !== desiredSubUrl) {
                replaceSubtitleTrack(desiredSubUrl);
            }
        }
    } catch (err) {
        if (err.name === 'AbortError') return;
        renderSubtitleMenu();
    }
}

function initSubtitlePicker() {
    if (subtitlePickerBtn) {
        subtitlePickerBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            toggleSubtitleMenu();
        });
    }

    document.addEventListener('click', (e) => {
        if (subtitlePickerMenu && !subtitlePickerMenu.hidden) {
            if (!subtitlePickerMenu.contains(e.target) && !subtitlePickerBtn?.contains(e.target)) {
                toggleSubtitleMenu(false);
            }
        }
    });

    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && subtitlePickerMenu && !subtitlePickerMenu.hidden) {
            toggleSubtitleMenu(false);
        }
    });

    // Listen for Plyr caption toggle to keep state synchronized
    player.on('captionsenabled', () => {
        if (currentSubtitleTrackId === 'off') {
            const preferredLang = getPreferredSubtitleLang();
            const track = (preferredLang && availableSubtitleTracks.find(t => t.language === preferredLang)) ||
                          availableSubtitleTracks.find(t => t.is_default) ||
                          availableSubtitleTracks[0];
            if (track) {
                selectSubtitleTrack(track.id, track.language, true);
            }
        }
    });

    player.on('captionsdisabled', () => {
        if (currentSubtitleTrackId !== 'off') {
            disableSubtitles(true);
        }
    });

    if (window.EPISODE_PATH) {
        fetchSubtitleTracks(window.EPISODE_PATH);
    }
}

initSubtitlePicker();

// --- AniSkip (Skip Opening / Ending / Recap) ---
let episodeSkipIntervals = [];
let currentActiveSkipInterval = null;
let autoSkippedInterval = null;
let skipTimesFetchController = null;
let timelineMarkersContainer = null;

const autoSkipBtn = document.getElementById('playerAutoSkipBtn');
const autoSkipLabel = document.getElementById('playerAutoSkipLabel');

// Create the floating skip button overlay inside Plyr's container
const skipOverlay = document.createElement('div');
skipOverlay.className = 'player-skip-overlay';
skipOverlay.hidden = true;
skipOverlay.innerHTML = `
    <button type="button" class="player-skip-btn" title="Skip (Press ${userShortcuts.aniskip || 'Shift+S'})">
        <span class="player-skip-icon" aria-hidden="true">&#9197;</span>
        <span class="player-skip-text">Skip Opening</span>
        <kbd class="player-skip-key">${userShortcuts.aniskip || 'Shift+S'}</kbd>
    </button>
`;
player.elements.container.appendChild(skipOverlay);

const skipBtn = skipOverlay.querySelector('.player-skip-btn');
const skipText = skipOverlay.querySelector('.player-skip-text');

function isAutoSkipEnabled() {
    return localStorage.getItem('anibase_auto_skip') === 'true';
}

function updateAutoSkipUI() {
    const enabled = isAutoSkipEnabled();
    if (autoSkipBtn) {
        autoSkipBtn.classList.toggle('active', enabled);
    }
    if (autoSkipLabel) {
        autoSkipLabel.textContent = `Auto-Skip: ${enabled ? 'ON' : 'OFF'}`;
    }
}

function performSkip() {
    if (!currentActiveSkipInterval) return;
    const targetTime = Math.min(player.duration || Infinity, currentActiveSkipInterval.end + 0.5);
    player.currentTime = targetTime;
    skipOverlay.hidden = true;
    showEpisodeSwitchNotice(`Skipped ${currentActiveSkipInterval.name} \u23ED`);
    window.setTimeout(() => hideEpisodeSwitchNotice(), 2500);
}

skipBtn.addEventListener('click', (e) => {
    e.stopPropagation();
    performSkip();
});

function initTimelineMarkerHover() {
    const progressTrack = player.elements.container?.querySelector('.plyr__progress');
    if (!progressTrack || progressTrack.dataset.markersHoverBound) return;
    progressTrack.dataset.markersHoverBound = 'true';

    progressTrack.addEventListener('mousemove', (e) => {
        const duration = player.duration || videoElement.duration || 0;
        if (!duration || !episodeSkipIntervals.length) return;

        const rect = progressTrack.getBoundingClientRect();
        if (rect.width <= 0) return;
        const pct = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
        const hoverTime = pct * duration;

        const activeInterval = episodeSkipIntervals.find(i => hoverTime >= i.start && hoverTime <= i.end);
        const tooltip = progressTrack.querySelector('.plyr__tooltip');
        if (tooltip && activeInterval) {
            const cleanText = tooltip.textContent.replace(/\s*•\s*(Opening|Ending|Recap).*/gi, '').trim();
            tooltip.textContent = `${cleanText} • ${activeInterval.name}`;
        }
    });
}

function renderTimelineMarkers() {
    const progressTrack = player.elements.container?.querySelector('.plyr__progress');
    if (!progressTrack) return;
    if (!timelineMarkersContainer) {
        timelineMarkersContainer = document.createElement('div');
        timelineMarkersContainer.className = 'player-timeline-markers';
        progressTrack.appendChild(timelineMarkersContainer);
    }
    initTimelineMarkerHover();
    timelineMarkersContainer.innerHTML = '';
    const duration = player.duration || videoElement.duration || 0;
    if (!duration || duration <= 0 || !episodeSkipIntervals.length) return;

    episodeSkipIntervals.forEach(interval => {
        if (interval.end <= interval.start) return;
        const marker = document.createElement('div');
        const isEd = interval.type.includes('ed');
        const isRecap = interval.type.includes('recap');
        const typeClass = isEd ? 'marker-ed' : (isRecap ? 'marker-recap' : 'marker-op');
        const tagText = isEd ? 'ED' : (isRecap ? 'RECAP' : 'OP');

        marker.className = `player-timeline-marker ${typeClass}`;
        marker.title = `${interval.name}: ${Math.floor(interval.start / 60)}:${String(Math.floor(interval.start % 60)).padStart(2, '0')} - ${Math.floor(interval.end / 60)}:${String(Math.floor(interval.end % 60)).padStart(2, '0')}`;
        const leftPct = (interval.start / duration) * 100;
        const widthPct = ((interval.end - interval.start) / duration) * 100;
        marker.style.left = `${Math.max(0, Math.min(100, leftPct))}%`;
        marker.style.width = `${Math.max(0, Math.min(100 - leftPct, widthPct))}%`;

        const tag = document.createElement('span');
        tag.className = 'player-timeline-marker-tag';
        tag.textContent = tagText;
        marker.appendChild(tag);

        timelineMarkersContainer.appendChild(marker);
    });
}

async function fetchSkipTimes(episodePath) {
    skipTimesFetchController?.abort();
    skipTimesFetchController = new AbortController();
    episodeSkipIntervals = [];
    currentActiveSkipInterval = null;
    autoSkippedInterval = null;
    skipOverlay.hidden = true;
    if (timelineMarkersContainer) {
        timelineMarkersContainer.innerHTML = '';
    }

    try {
        const duration = player.duration || 0;
        const url = getSkipTimesUrl(episodePath, duration);
        const response = await fetch(url, { signal: skipTimesFetchController.signal });
        if (!response.ok) return;
        const data = await response.json();
        if (data.status === 'success' && data.found && Array.isArray(data.results)) {
            episodeSkipIntervals = data.results;
            renderTimelineMarkers();
            checkSkipIntervals();
        }
    } catch (err) {
        if (err.name === 'AbortError') return;
    }
}

function checkSkipIntervals() {
    if (!episodeSkipIntervals.length) {
        skipOverlay.hidden = true;
        currentActiveSkipInterval = null;
        return;
    }

    const currentTime = player.currentTime;
    const active = episodeSkipIntervals.find(i => currentTime >= i.start && currentTime < (i.end - 0.5));

    if (active) {
        currentActiveSkipInterval = active;
        if (isAutoSkipEnabled()) {
            if (autoSkippedInterval !== active) {
                autoSkippedInterval = active;
                performSkip();
                return;
            }
        }
        skipText.textContent = `Skip ${active.name}`;
        skipOverlay.hidden = false;
    } else {
        skipOverlay.hidden = true;
        currentActiveSkipInterval = null;
    }
}

function initAniSkip() {
    updateAutoSkipUI();

    if (autoSkipBtn) {
        autoSkipBtn.addEventListener('click', () => {
            const nextState = !isAutoSkipEnabled();
            localStorage.setItem('anibase_auto_skip', String(nextState));
            updateAutoSkipUI();
            if (nextState && currentActiveSkipInterval) {
                performSkip();
            }
        });
    }

    player.on('timeupdate', checkSkipIntervals);
    player.on('loadedmetadata durationchange', () => {
        renderTimelineMarkers();
        if ((!episodeSkipIntervals || episodeSkipIntervals.length === 0) && window.EPISODE_PATH) {
            fetchSkipTimes(window.EPISODE_PATH);
        }
    });

    if (window.EPISODE_PATH) {
        fetchSkipTimes(window.EPISODE_PATH);
    }
}

initAniSkip();

// --- In-Player Quick Episode Drawer (Slide-Over Playlist) ---
let episodesDrawerEl = null;
let episodesDrawerListEl = null;
let episodesDrawerSearchInput = null;
let episodesDrawerClearBtn = null;
let episodesDrawerOpen = false;

function isEpisodesDrawerOpen() {
    return episodesDrawerOpen;
}

function filterDrawerEpisodes(query) {
    if (!episodesDrawerListEl) return;
    const q = (query || '').trim().toLowerCase();
    const items = episodesDrawerListEl.querySelectorAll('.player-drawer-item');
    let matchCount = 0;

    items.forEach(item => {
        const text = item.dataset.searchFilter || '';
        const matches = !q || text.includes(q);
        item.style.display = matches ? '' : 'none';
        if (matches) matchCount++;
    });

    let emptyNotice = episodesDrawerListEl.querySelector('.player-drawer-empty');
    if (matchCount === 0) {
        if (!emptyNotice) {
            emptyNotice = document.createElement('div');
            emptyNotice.className = 'player-drawer-empty';
            emptyNotice.textContent = 'No episodes match your search';
            episodesDrawerListEl.appendChild(emptyNotice);
        }
        emptyNotice.hidden = false;
    } else if (emptyNotice) {
        emptyNotice.hidden = true;
    }
}

function scrollDrawerToActive(behavior = 'auto') {
    if (!episodesDrawerListEl) return;
    const activeItem = episodesDrawerListEl.querySelector('.player-drawer-item.active');
    if (!activeItem) return;

    const targetTop = activeItem.offsetTop - (episodesDrawerListEl.clientHeight / 2) + (activeItem.offsetHeight / 2);
    episodesDrawerListEl.scrollTo({
        top: Math.max(0, targetTop),
        behavior: behavior
    });
}

function updateDrawerActiveState(episodePath) {
    if (!episodesDrawerListEl) return;
    const targetPath = episodePath || window.EPISODE_PATH;
    const items = episodesDrawerListEl.querySelectorAll('.player-drawer-item');

    items.forEach(item => {
        const isCurrent = item.dataset.episodePath === targetPath;
        item.classList.toggle('active', isCurrent);
        const statusSlot = item.querySelector('.player-drawer-status-row');
        if (statusSlot) {
            let playingTag = statusSlot.querySelector('.player-drawer-now-playing');
            if (isCurrent && !playingTag) {
                playingTag = document.createElement('span');
                playingTag.className = 'player-drawer-now-playing';
                playingTag.textContent = 'Now Playing';
                statusSlot.prepend(playingTag);
            } else if (!isCurrent && playingTag) {
                playingTag.remove();
            }
        }
    });

    if (episodesDrawerOpen) {
        scrollDrawerToActive('smooth');
    }
}

function populateDrawerEpisodes() {
    if (!episodesDrawerListEl) return;
    episodesDrawerListEl.innerHTML = '';
    const cards = getEpisodeCards();

    if (!cards.length) {
        episodesDrawerListEl.innerHTML = '<div class="player-drawer-empty">No episodes in queue</div>';
        return;
    }

    const titleEl = episodesDrawerEl ? episodesDrawerEl.querySelector('.player-drawer-title') : null;
    if (titleEl) {
        titleEl.textContent = `${window.IS_MOVIE ? 'Movie Collection' : 'Episodes'} (${cards.length})`;
    }

    cards.forEach((card, index) => {
        const path = card.dataset.episodePath;
        const num = card.dataset.episodeNum || '';
        const label = card.dataset.episodeLabel || num || String(index + 1);
        const defaultLabel = window.IS_MOVIE ? `Movie ${index + 1}` : `Episode ${label}`;
        const displayName = (card.dataset.episodeDisplayName || defaultLabel).trim();
        const hasCustomTitle = displayName.toLowerCase() !== defaultLabel.toLowerCase();
        const thumbImg = card.querySelector('.player-thumb');
        const thumbSrc = (thumbImg && (thumbImg.dataset.thumbnailSrc || thumbImg.src)) || '';
        const duration = card.querySelector('.duration-badge')?.textContent.trim() || '';
        const progressEl = card.querySelector('.player-episode-resume-progress');
        const progress = progressEl ? Math.max(0, Math.min(100, parseFloat(progressEl.dataset.progress || '0'))) : 0;
        const isWatched = Boolean(card.querySelector('.watch-status-badge'));
        const isActive = path === window.EPISODE_PATH;

        const item = document.createElement('div');
        item.className = `player-drawer-item ${isActive ? 'active' : ''}`;
        item.dataset.episodePath = path;
        item.dataset.searchFilter = `${label} ${displayName}`.toLowerCase();
        item.setAttribute('role', 'listitem');
        item.tabIndex = 0;

        const safeDisplayName = escapeHtml(displayName);
        const safeDefaultLabel = escapeHtml(defaultLabel);
        const safeDuration = escapeHtml(duration || '');
        const subMetaText = !isActive
            ? (progress > 0 ? `${Math.round(progress)}% watched` : (isWatched ? 'Watched' : ''))
            : '';

        item.innerHTML = `
            <div class="player-drawer-thumb-wrap">
                <img class="player-drawer-thumb" src="${thumbSrc || 'data:image/gif;base64,R0lGODlhAQABAAD/ACwAAAAAAQABAAACADs='}" alt="${safeDisplayName}" loading="lazy">
                ${safeDuration ? `<span class="player-drawer-duration">${safeDuration}</span>` : ''}
                ${progress > 0 && !isActive ? `<div class="player-drawer-progress" title="Saved progress: ${Math.round(progress)}% watched"><span style="width: ${progress}%"></span></div>` : ''}
                <div class="player-drawer-play-icon" aria-hidden="true">
                    <svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M7.5 4.86c0-1.08 1.18-1.74 2.1-1.18l11.2 6.84c.88.54.88 1.82 0 2.36L9.6 19.72c-.92.56-2.1-.1-2.1-1.18V4.86z"></path></svg>
                </div>
            </div>
            <div class="player-drawer-meta">
                ${hasCustomTitle ? `<div class="player-drawer-ep-label">${safeDefaultLabel}</div>` : ''}
                <div class="player-drawer-ep-title" title="${safeDisplayName}">${safeDisplayName}</div>
                <div class="player-drawer-status-row">
                    ${isActive ? '<span class="player-drawer-now-playing">Now Playing</span>' : ''}
                    ${subMetaText ? `<span class="player-drawer-submeta" title="${isWatched ? 'Watched' : `Saved progress: ${Math.round(progress)}% watched`}">${escapeHtml(subMetaText)}</span>` : ''}
                </div>
            </div>
        `;

        item.addEventListener('click', (e) => {
            e.stopPropagation();
            if (path !== window.EPISODE_PATH) {
                switchEpisode(path, { autoplay: true });
                updateDrawerActiveState(path);
                if (player.fullscreen && player.fullscreen.active) {
                    window.setTimeout(() => toggleEpisodesDrawer(false), 250);
                }
            }
        });

        item.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                item.click();
            }
        });

        episodesDrawerListEl.appendChild(item);
    });
}

function createEpisodesDrawer() {
    if (episodesDrawerEl || !player.elements || !player.elements.container) return;

    episodesDrawerEl = document.createElement('div');
    episodesDrawerEl.id = 'playerEpisodesDrawer';
    episodesDrawerEl.className = 'player-episodes-drawer';
    episodesDrawerEl.hidden = true;
    episodesDrawerEl.setAttribute('aria-hidden', 'true');

    episodesDrawerEl.innerHTML = `
        <div class="player-drawer-backdrop" data-drawer-close></div>
        <div class="player-drawer-panel" role="dialog" aria-label="Episode List">
            <div class="player-drawer-header">
                <div class="player-drawer-title-group">
                    <span class="player-drawer-eyebrow">Episode List</span>
                    <h3 class="player-drawer-title">${window.IS_MOVIE ? 'Movie Collection' : 'Episodes'}</h3>
                </div>
                <button type="button" class="player-drawer-close-btn" data-drawer-close title="Close Episode List (Esc)" aria-label="Close">
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                        <line x1="18" y1="6" x2="6" y2="18"></line>
                        <line x1="6" y1="6" x2="18" y2="18"></line>
                    </svg>
                </button>
            </div>
            <div class="player-drawer-search-wrap">
                <svg class="drawer-search-icon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2">
                    <circle cx="11" cy="11" r="8"></circle>
                    <line x1="21" y1="21" x2="16.65" y2="16.65"></line>
                </svg>
                <input type="text" class="player-drawer-search-input" placeholder="Search episode or title..." aria-label="Search episodes">
                <button type="button" class="player-drawer-clear-search" hidden aria-label="Clear search">&times;</button>
            </div>
            <div class="player-drawer-list" id="playerDrawerList" role="list"></div>
        </div>
    `;

    player.elements.container.appendChild(episodesDrawerEl);

    episodesDrawerListEl = episodesDrawerEl.querySelector('#playerDrawerList');
    episodesDrawerSearchInput = episodesDrawerEl.querySelector('.player-drawer-search-input');
    episodesDrawerClearBtn = episodesDrawerEl.querySelector('.player-drawer-clear-search');

    episodesDrawerEl.querySelectorAll('[data-drawer-close]').forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.stopPropagation();
            toggleEpisodesDrawer(false);
        });
    });

    const drawerPanel = episodesDrawerEl.querySelector('.player-drawer-panel');
    if (drawerPanel) {
        drawerPanel.addEventListener('click', (e) => e.stopPropagation());
    }

    if (episodesDrawerSearchInput) {
        episodesDrawerSearchInput.addEventListener('input', (e) => {
            const query = e.target.value;
            if (episodesDrawerClearBtn) {
                episodesDrawerClearBtn.hidden = !query;
            }
            filterDrawerEpisodes(query);
        });
        episodesDrawerSearchInput.addEventListener('keydown', (e) => {
            e.stopPropagation();
            if (e.key === 'Escape') {
                toggleEpisodesDrawer(false);
            }
        });
    }

    if (episodesDrawerClearBtn) {
        episodesDrawerClearBtn.addEventListener('click', () => {
            if (episodesDrawerSearchInput) {
                episodesDrawerSearchInput.value = '';
                episodesDrawerSearchInput.focus();
            }
            episodesDrawerClearBtn.hidden = true;
            filterDrawerEpisodes('');
        });
    }

    // Insert quick playlist button into Plyr's control bar for fullscreen ease
    if (player.elements.controls) {
        const plyrDrawerBtn = document.createElement('button');
        plyrDrawerBtn.type = 'button';
        plyrDrawerBtn.className = 'plyr__control plyr__control--playlist';
        plyrDrawerBtn.setAttribute('data-plyr', 'playlist');
        plyrDrawerBtn.title = `Episode Queue (${userShortcuts.toggle_playlist || 'Q'})`;
        plyrDrawerBtn.setAttribute('aria-label', 'Toggle Episode Queue');
        plyrDrawerBtn.innerHTML = `
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <line x1="8" y1="6" x2="21" y2="6"></line>
                <line x1="8" y1="12" x2="21" y2="12"></line>
                <line x1="8" y1="18" x2="21" y2="18"></line>
                <line x1="3" y1="6" x2="3.01" y2="6"></line>
                <line x1="3" y1="12" x2="3.01" y2="12"></line>
                <line x1="3" y1="18" x2="3.01" y2="18"></line>
            </svg>
            <span class="plyr__sr-only">Playlist</span>
        `;
        plyrDrawerBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            toggleEpisodesDrawer();
        });

        const fullscreenBtn = player.elements.controls.querySelector('[data-plyr="fullscreen"]');
        if (fullscreenBtn) {
            fullscreenBtn.parentNode.insertBefore(plyrDrawerBtn, fullscreenBtn);
        } else {
            player.elements.controls.appendChild(plyrDrawerBtn);
        }
    }

    populateDrawerEpisodes();
}

const headerEpisodesTriggerBtn = document.getElementById('playerEpisodesTriggerBtn');
if (headerEpisodesTriggerBtn) {
    headerEpisodesTriggerBtn.addEventListener('click', () => {
        toggleEpisodesDrawer();
    });
}

function toggleEpisodesDrawer(forceState) {
    if (!episodesDrawerEl) {
        createEpisodesDrawer();
    }
    if (!episodesDrawerEl) return;

    const shouldOpen = typeof forceState === 'boolean' ? forceState : !episodesDrawerOpen;
    if (shouldOpen === episodesDrawerOpen) return;

    episodesDrawerOpen = shouldOpen;

    if (episodesDrawerOpen) {
        episodesDrawerEl.hidden = false;
        episodesDrawerEl.setAttribute('aria-hidden', 'false');

        // Pre-scroll list vertically before slide-in without horizontal layout shift
        scrollDrawerToActive('auto');

        void episodesDrawerEl.offsetWidth;
        episodesDrawerEl.classList.add('is-open');

        if (episodesDrawerSearchInput) {
            episodesDrawerSearchInput.focus({ preventScroll: true });
        }
    } else {
        episodesDrawerEl.classList.remove('is-open');
        episodesDrawerEl.setAttribute('aria-hidden', 'true');
        window.setTimeout(() => {
            if (!episodesDrawerOpen && episodesDrawerEl) {
                episodesDrawerEl.hidden = true;
                if (episodesDrawerSearchInput) {
                    episodesDrawerSearchInput.value = '';
                    if (episodesDrawerClearBtn) episodesDrawerClearBtn.hidden = true;
                    filterDrawerEpisodes('');
                }
            }
        }, 280);
    }
}

// --- Picture-in-Picture (PiP) & In-Page Mini Floating Player ---
const pipBtn = document.getElementById('playerPipBtn');
const miniFloatBtn = document.getElementById('playerMiniFloatBtn');
const videoPlayerContainer = document.getElementById('videoPlayerContainer') || document.querySelector('.video-player-container');
const playerPlaceholder = document.getElementById('playerPlaceholder');
const miniPlayerOverlay = document.getElementById('miniPlayerOverlay');
const miniPlayerExpandBtn = document.getElementById('miniPlayerExpandBtn');
const miniPlayerCloseBtn = document.getElementById('miniPlayerCloseBtn');
const miniPlayerSubtitle = document.getElementById('miniPlayerSubtitle');
const miniPlayerBrowseBtn = document.getElementById('miniPlayerBrowseBtn');

let isMiniFloating = false;
let userDismissedMini = false;
let isManualMini = false;
let isActivelyPlaying = false;
let isNavigatingAway = false;

if (videoElement) {
    videoElement.addEventListener('play', () => { isActivelyPlaying = true; });
    videoElement.addEventListener('playing', () => { isActivelyPlaying = true; });
    videoElement.addEventListener('pause', () => {
        if (!isNavigatingAway) {
            isActivelyPlaying = false;
        }
    });
}

function savePersistentMiniPlayerState(active = true) {
    try {
        if (!window.ANIME_NAME || !window.EPISODE_PATH || !videoElement) return;
        const curTime = Number(videoElement.currentTime || (player && player.currentTime) || 0);
        const dur = Number(videoElement.duration || (player && player.duration) || 0);
        let streamSrc = (sourceElement && sourceElement.src) || (videoElement && videoElement.currentSrc) || (videoElement && videoElement.src) || '';
        if (!streamSrc && window.STREAM_URL_TEMPLATE && window.ANIME_NAME && window.EPISODE_PATH) {
            streamSrc = window.STREAM_URL_TEMPLATE
                .replace('__ANIME__', encodeURIComponent(window.ANIME_NAME))
                .replace('__EPISODE__', encodeEpisodePath(window.EPISODE_PATH));
        }
        let subSrc = (subtitleTrack && subtitleTrack.dataset.subtitleSrc) || '';
        if (!subSrc && window.SUBTITLE_URL_TEMPLATE && window.ANIME_NAME && window.EPISODE_PATH) {
            subSrc = window.SUBTITLE_URL_TEMPLATE
                .replace('__ANIME__', encodeURIComponent(window.ANIME_NAME))
                .replace('__EPISODE__', encodeEpisodePath(window.EPISODE_PATH));
        }
        const wasPlaying = isActivelyPlaying || (!videoElement.paused && !videoElement.ended);
        const state = {
            active: Boolean(active),
            animeName: window.ANIME_NAME,
            isMovie: Boolean(window.IS_MOVIE),
            displayTitle: window.DISPLAY_TITLE || window.ANIME_NAME,
            episodePath: window.EPISODE_PATH,
            episodeDisplayName: window.CURRENT_EP_DISPLAY_NAME || '',
            episodeNum: window.CURRENT_EP_NUM || '',
            currentTime: curTime,
            duration: dur,
            paused: !wasPlaying,
            volume: typeof videoElement.volume === 'number' ? videoElement.volume : 1,
            muted: Boolean(videoElement.muted),
            streamUrl: streamSrc,
            subtitleUrl: subSrc,
            playerUrl: window.location.href,
            updatedAt: Date.now()
        };
        sessionStorage.setItem('anibase_persistent_mini_player', JSON.stringify(state));
    } catch (_) {}
}

function clearPersistentMiniPlayerState() {
    try {
        sessionStorage.removeItem('anibase_persistent_mini_player');
    } catch (_) {}
}

function isStandardPipSupported() {
    return Boolean(
        videoElement
        && document.pictureInPictureEnabled
        && typeof videoElement.requestPictureInPicture === 'function'
        && !videoElement.disablePictureInPicture
    );
}

function isWebkitPipSupported() {
    return Boolean(
        videoElement
        && typeof videoElement.webkitSupportsPresentationMode === 'function'
        && typeof videoElement.webkitSetPresentationMode === 'function'
        && videoElement.webkitSupportsPresentationMode('picture-in-picture')
    );
}

function isPipSupported() {
    return isStandardPipSupported() || isWebkitPipSupported();
}

function isPipActive() {
    if (!videoElement) return false;
    if (document.pictureInPictureElement && document.pictureInPictureElement === videoElement) {
        return true;
    }
    if (videoElement.webkitPresentationMode === 'picture-in-picture') {
        return true;
    }
    return false;
}

function updatePipButtonUI() {
    if (!pipBtn) return;
    const isPip = isPipActive();
    pipBtn.classList.toggle('is-active', isPip);
    pipBtn.setAttribute('aria-pressed', isPip ? 'true' : 'false');
    const label = pipBtn.querySelector('span:not(.sub-icon)');
    if (label) label.textContent = isPip ? 'In PiP' : 'PiP';
}

async function togglePictureInPicture() {
    if (!isPipSupported()) {
        showScreenshotToast('Picture-in-Picture not supported in this browser; opening Mini Player instead.', { icon: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="3" width="20" height="14" rx="2"></rect><rect x="12" y="9" width="8" height="6" rx="1"></rect></svg>', duration: 2500 });
        toggleMiniPlayer(true, true);
        return;
    }

    if (isPipActive()) {
        try {
            if (document.pictureInPictureElement) {
                await document.exitPictureInPicture();
            } else if (isWebkitPipSupported()) {
                videoElement.webkitSetPresentationMode('inline');
            }
        } catch (_) {}
        return;
    }

    if (videoElement.readyState < 1) {
        showScreenshotToast('Wait for video metadata to load before entering PiP.', { icon: '&#9888;', duration: 2000 });
        return;
    }

    if (isMiniFloating) {
        toggleMiniPlayer(false);
    }

    if (document.fullscreenElement && typeof document.exitFullscreen === 'function') {
        try {
            await document.exitFullscreen();
        } catch (_) {}
    }

    try {
        if (isStandardPipSupported()) {
            await videoElement.requestPictureInPicture();
        } else if (isWebkitPipSupported()) {
            videoElement.webkitSetPresentationMode('picture-in-picture');
        }
    } catch (err) {
        showScreenshotToast('Unable to enter PiP: ' + ((err && err.message) || 'error'), { icon: '&#9888;', duration: 2500 });
    }
}

if (videoElement) {
    videoElement.addEventListener('enterpictureinpicture', () => {
        updatePipButtonUI();
        showScreenshotToast('Picture-in-Picture active', { icon: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="3" width="20" height="14" rx="2"></rect><rect x="12" y="9" width="8" height="6" rx="1"></rect></svg>', duration: 1800 });
    });

    videoElement.addEventListener('leavepictureinpicture', () => {
        updatePipButtonUI();
        showScreenshotToast('Exited Picture-in-Picture', { icon: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="3" width="20" height="14" rx="2"></rect><rect x="12" y="9" width="8" height="6" rx="1"></rect></svg>', duration: 1400 });
    });

    videoElement.addEventListener('webkitpresentationmodechanged', () => {
        updatePipButtonUI();
    });
}

if (pipBtn) {
    pipBtn.addEventListener('click', (e) => {
        e.preventDefault();
        togglePictureInPicture();
    });
    updatePipButtonUI();
}

function updateMiniPlayerSubtitle(text) {
    if (miniPlayerSubtitle && text) {
        miniPlayerSubtitle.textContent = text;
    }
}

function toggleMiniPlayer(forceState, isManual = false) {
    if (!videoPlayerContainer) return;
    const nextState = typeof forceState === 'boolean' ? forceState : !isMiniFloating;
    if (nextState === isMiniFloating) return;

    if (nextState) {
        if (document.pictureInPictureElement) {
            document.exitPictureInPicture().catch(() => {});
        }

        const rect = videoPlayerContainer.getBoundingClientRect();
        if (playerPlaceholder) {
            playerPlaceholder.style.height = `${rect.height}px`;
            playerPlaceholder.hidden = false;
        }

        videoPlayerContainer.classList.add('is-mini-floating');
        if (miniPlayerOverlay) miniPlayerOverlay.hidden = false;
        if (miniFloatBtn) {
            miniFloatBtn.classList.add('is-active');
            miniFloatBtn.setAttribute('aria-pressed', 'true');
        }
        isMiniFloating = true;
        userDismissedMini = false;
        if (isManual) {
            isManualMini = true;
            savePersistentMiniPlayerState(true);
            showScreenshotToast('Mini Player active. Navigate anywhere to keep watching.', { icon: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="3" width="20" height="14" rx="2"></rect><rect x="12" y="9" width="8" height="6" rx="1"></rect></svg>', duration: 2500 });
        }

        window.dispatchEvent(new Event('resize'));
    } else {
        videoPlayerContainer.classList.remove('is-mini-floating');
        if (playerPlaceholder) {
            playerPlaceholder.hidden = true;
            playerPlaceholder.style.height = '';
        }
        if (miniPlayerOverlay) miniPlayerOverlay.hidden = true;
        if (miniFloatBtn) {
            miniFloatBtn.classList.remove('is-active');
            miniFloatBtn.setAttribute('aria-pressed', 'false');
        }
        isMiniFloating = false;
        isManualMini = false;
        clearPersistentMiniPlayerState();

        window.dispatchEvent(new Event('resize'));
    }
}

function restoreFromMiniPlayer() {
    isManualMini = false;
    toggleMiniPlayer(false);
    const mainSection = document.querySelector('.main-player-section');
    if (mainSection) {
        mainSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
    } else {
        window.scrollTo({ top: 0, behavior: 'smooth' });
    }
}

function closeMiniPlayer() {
    isManualMini = false;
    userDismissedMini = true;
    toggleMiniPlayer(false);
    clearPersistentMiniPlayerState();
}

if (miniFloatBtn) {
    miniFloatBtn.addEventListener('click', (e) => {
        e.preventDefault();
        if (isMiniFloating) {
            isManualMini = false;
            toggleMiniPlayer(false);
        } else {
            toggleMiniPlayer(true, true);
        }
    });
}

if (miniPlayerExpandBtn) {
    miniPlayerExpandBtn.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        restoreFromMiniPlayer();
    });
}

if (miniPlayerCloseBtn) {
    miniPlayerCloseBtn.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        closeMiniPlayer();
    });
}

function initMiniPlayerScrollObserver() {
    if (!('IntersectionObserver' in window)) return;
    const target = playerPlaceholder || videoPlayerContainer;
    if (!target) return;

    const observer = new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
            if (!entry.isIntersecting || entry.intersectionRatio < 0.15) {
                const scrolledPast = (entry.boundingClientRect.top < 0);
                if (scrolledPast && !userDismissedMini && !isMiniFloating && !document.pictureInPictureElement) {
                    toggleMiniPlayer(true, false);
                }
            } else if (entry.intersectionRatio >= 0.5) {
                userDismissedMini = false;
                if (isMiniFloating && !isManualMini) {
                    toggleMiniPlayer(false, false);
                }
            }
        });
    }, {
        threshold: [0, 0.15, 0.5, 1.0]
    });

    observer.observe(target);
}

initMiniPlayerScrollObserver();

document.querySelectorAll('a.player-back, a.player-home, #miniPlayerBrowseBtn').forEach((btn) => {
    btn.addEventListener('click', () => {
        isNavigatingAway = true;
        if (btn.id === 'miniPlayerBrowseBtn') {
            isManualMini = true;
            savePersistentMiniPlayerState(true);
        } else if (isManualMini) {
            savePersistentMiniPlayerState(true);
        } else {
            clearPersistentMiniPlayerState();
        }
    });
});

window.addEventListener('beforeunload', () => {
    if (isManualMini) {
        savePersistentMiniPlayerState(true);
    } else {
        clearPersistentMiniPlayerState();
    }
});

window.addEventListener('pagehide', () => {
    if (isManualMini) {
        savePersistentMiniPlayerState(true);
    } else {
        clearPersistentMiniPlayerState();
    }
});

