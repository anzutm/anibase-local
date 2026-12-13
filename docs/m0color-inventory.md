---
status: reference
---

# AniBase Color Inventory (Read-Only Audit)

Date: 12 December 2026
Status: `reference` — read-only inventory across CSS (`static/css/`, excluding vendor `plyr.css`), Templates (`templates/`), JavaScript (`static/js/`, excluding vendor `plyr.js`), and Python (`anibase/`, `main.py`, `tray_ui.py`)
Acuan: `AGENTS.md` §2 (`static/css/core.css`)

## 1. Inventaris Token Warna

### 1.1 Token Global v2 (`--v2-*` di `static/css/core.css`)

| Token | Dark Blue (`:root`) | Dark Orange | Dark Green | Crimson Rose | Definisi (`file:baris`) | Pemakaian | Fungsi |
| --- | --- | --- | --- | --- | --- | ---: | --- |
| `--v2-accent` | `#3b82f6` | `#f59e0b` | `#10b981` | `#e11d48` | `static/css/core.css:382` | 65 | Aksen |
| `--v2-accent-border` | `rgba(59, 130, 246, 0.42)` | `rgba(245, 158, 11, 0.42)` | `rgba(16, 185, 129, 0.42)` | `rgba(225, 29, 72, 0.42)` | `static/css/core.css:385` | 97 | Garis / border |
| `--v2-accent-bright` | `#60a5fa` | `#fbbf24` | `#34d399` | `#fb7185` | `static/css/core.css:383` | 194 | Aksen |
| `--v2-accent-soft` | `rgba(59, 130, 246, 0.14)` | `rgba(245, 158, 11, 0.14)` | `rgba(16, 185, 129, 0.14)` | `rgba(225, 29, 72, 0.14)` | `static/css/core.css:384` | 59 | Aksen |
| `--v2-canvas` | `#141414` | `= Dark Blue` | `= Dark Blue` | `= Dark Blue` | `static/css/core.css:364` | 169 | Latar / surface |
| `--v2-flow-hover-ink` | `#ffffff` | `#09090b` | `= Dark Blue` | `= Dark Blue` | `static/css/core.css:1650` | 1 | Teks |
| `--v2-glass-bg` | `rgba(28, 28, 30, 0.58)` | `= Dark Blue` | `= Dark Blue` | `= Dark Blue` | `static/css/core.css:366` | 15 | Latar / surface |
| `--v2-glass-bg-strong` | `rgba(24, 24, 26, 0.88)` | `= Dark Blue` | `= Dark Blue` | `= Dark Blue` | `static/css/core.css:367` | 6 | Latar / surface |
| `--v2-glass-border` | `rgba(255, 255, 255, 0.10)` | `= Dark Blue` | `= Dark Blue` | `= Dark Blue` | `static/css/core.css:368` | 103 | Garis / border |
| `--v2-ink` | `#f4f4f5` | `= Dark Blue` | `= Dark Blue` | `= Dark Blue` | `static/css/core.css:379` | 309 | Teks |
| `--v2-ink-dark` | `#09090b` | `= Dark Blue` | `= Dark Blue` | `= Dark Blue` | `static/css/core.css:380` | 28 | Teks |
| `--v2-modal-backdrop` | `rgba(10, 10, 10, 0.56)` | `= Dark Blue` | `= Dark Blue` | `= Dark Blue` | `static/css/core.css:370` | 5 | Backdrop modal |
| `--v2-modal-bg` | `rgba(22, 22, 24, 0.78)` | `= Dark Blue` | `= Dark Blue` | `= Dark Blue` | `static/css/core.css:372` | 16 | Latar / surface |
| `--v2-modal-border` | `color-mix(in srgb, var(--v2-accent-border) 34%, rgba(255, 255, 255, 0.11))` | `= Dark Blue` | `= Dark Blue` | `= Dark Blue` | `static/css/core.css:374` | 11 | Garis / border |
| `--v2-muted` | `#98a2b3` | `= Dark Blue` | `= Dark Blue` | `= Dark Blue` | `static/css/core.css:381` | 246 | Teks |
| `--v2-surface` | `#1c1c1e` | `= Dark Blue` | `= Dark Blue` | `= Dark Blue` | `static/css/core.css:365` | 96 | Latar / surface |

### 1.2 Token Lokal / Halaman & Legacy Non-`--v2-*`

| Token | Dark Blue / Default | Dark Orange | Dark Green | Crimson Rose | Definisi (`file:baris`) | Pemakaian | Fungsi | Status |
| --- | --- | --- | --- | --- | --- | ---: | --- | --- |
| `--about-accent` | `var(--primary-hover, var(--cyan, #38bdf8))` | `—` | `—` | `—` | `static/css/about.css:7` | 45 | Aksen | Aktif |
| `--about-accent-line` | `color-mix(in srgb, var(--about-accent) 42%` | `—` | `—` | `—` | `static/css/about.css:9` | 9 | Garis / border | Aktif |
| `--about-accent-soft` | `color-mix(in srgb, var(--about-accent) 14%` | `—` | `—` | `—` | `static/css/about.css:8` | 7 | Aksen | Aktif |
| `--about-border` | `rgba(255, 255, 255, 0.085)` | `—` | `—` | `—` | `static/css/about.css:11` | 4 | Garis / border | Aktif |
| `--about-border-strong` | `rgba(255, 255, 255, 0.14)` | `—` | `—` | `—` | `static/css/about.css:12` | 1 | Garis / border | Aktif |
| `--about-muted` | `rgba(148, 163, 184, 0.9)` | `—` | `—` | `—` | `static/css/about.css:13` | 8 | Teks | Aktif |
| `--about-surface` | `rgba(10, 14, 24, 0.92)` | `—` | `—` | `—` | `static/css/about.css:10` | 2 | Latar / surface | Aktif |
| `--anime-accent` | `var(--v2-accent, #3b82f6)` | `#f59e0b` | `#10b981` | `#e11d48` | `static/css/anime-redesign.css:20` | 26 | Aksen | Aktif |
| `--anime-accent-border` | `var(--v2-accent-border, rgba(59, 130, 246,` | `rgba(245, 158, 11, .40)` | `rgba(16, 185, 129, .40)` | `rgba(225, 29, 72, .40)` | `static/css/anime-redesign.css:23` | 1 | Garis / border | Aktif |
| `--anime-accent-bright` | `var(--v2-accent-bright, #60a5fa)` | `#fbbf24` | `#34d399` | `#fb7185` | `static/css/anime-redesign.css:21` | 20 | Aksen | Aktif |
| `--anime-accent-soft` | `var(--v2-accent-soft, rgba(59, 130, 246, .` | `rgba(245, 158, 11, .14)` | `rgba(16, 185, 129, .14)` | `rgba(225, 29, 72, .14)` | `static/css/anime-redesign.css:22` | 1 | Aksen | Aktif |
| `--anime-canvas` | `var(--v2-canvas)` | `—` | `—` | `—` | `static/css/anime-redesign.css:13` | 7 | Latar / surface | Aktif |
| `--anime-cta-hover-bg` | `var(--primary-hover, #60a5fa)` | `var(--primary-hover, #f59e0b` | `var(--primary-hover, #22c55e` | `var(--primary-hover, #fb7185` | `static/css/anime-redesign.css:24` | 4 | Aksen | Aktif |
| `--anime-cta-hover-ink` | `#041022` | `#1a0c02` | `#031a0c` | `#1a040a` | `static/css/anime-redesign.css:25` | 2 | Aksen | Aktif |
| `--anime-ink` | `#f4f4f5` | `—` | `—` | `—` | `static/css/anime-redesign.css:17` | 5 | Teks | Aktif |
| `--anime-ink-dark` | `#09090b` | `—` | `—` | `—` | `static/css/anime-redesign.css:18` | 1 | Teks | Aktif |
| `--anime-line` | `rgba(255, 255, 255, .07)` | `—` | `—` | `—` | `static/css/anime-redesign.css:16` | 1 | Garis / border | Aktif |
| `--anime-muted` | `#98a2b3` | `—` | `—` | `—` | `static/css/anime-redesign.css:19` | 2 | Teks | Aktif |
| `--anime-surface` | `var(--v2-surface)` | `—` | `—` | `—` | `static/css/anime-redesign.css:14` | 2 | Latar / surface | Aktif |
| `--bg2` | `var(--v2-canvas)` | `—` | `—` | `—` | `static/css/anime-redesign.css:12` | 4 | Latar / surface | Aktif |
| `--border` | `rgba(255, 255, 255, 0.10)` | `—` | `—` | `—` | `static/css/core.css:390` | 1 | Garis / border | Aktif |
| `--cyan` | `#38bdf8` | `#fbbf24` | `#34d399` | `#fb7185` | `static/css/core.css:395` | 7 | Aksen | Aktif |
| `--ext-hairline` | `color-mix(in srgb, var(--v2-glass-border) ` | `—` | `—` | `—` | `static/css/external-anime.css:13` | 14 | Garis / border | Aktif |
| `--ext-ok` | `#10b981` | `—` | `—` | `—` | `static/css/external-anime.css:14` | 3 | Status | Aktif |
| `--glass` | `blur(18px) saturate(150%)` | `—` | `—` | `—` | `static/css/core.css:413` | 2 | Latar / surface | Aktif |
| `--glass-border` | `rgba(255, 255, 255, 0.10)` | `—` | `—` | `—` | `static/css/core.css:409` | 6 | Garis / border | Aktif |
| `--glow-cyan` | `rgba(56, 189, 248, 0.24)` | `rgba(251, 191, 36, 0.24)` | `rgba(16, 185, 129, 0.24)` | `rgba(251, 113, 133, 0.24)` | `static/css/core.css:396` | 1 | Aksen | Aktif |
| `--gmp-accent` | `var(--v2-accent, #3b82f6)` | `—` | `—` | `—` | `static/css/global-mini-player.css:14` | 1 | Aksen | Aktif |
| `--gmp-accent-border` | `var(--v2-accent-border, rgba(59, 130, 246,` | `—` | `—` | `—` | `static/css/global-mini-player.css:15` | 2 | Garis / border | Aktif |
| `--gmp-border` | `rgba(255, 255, 255, 0.11)` | `—` | `—` | `—` | `static/css/global-mini-player.css:10` | 1 | Garis / border | Aktif |
| `--gmp-border-hover` | `rgba(255, 255, 255, 0.2)` | `—` | `—` | `—` | `static/css/global-mini-player.css:11` | 1 | Garis / border | Aktif |
| `--gmp-dock-bg` | `rgba(8, 10, 14, 0.72)` | `—` | `—` | `—` | `static/css/global-mini-player.css:8` | 1 | Latar / surface | Aktif |
| `--gmp-ink` | `#f4f4f5` | `—` | `—` | `—` | `static/css/global-mini-player.css:12` | 1 | Teks | Aktif |
| `--gmp-muted` | `rgba(244, 244, 245, 0.68)` | `—` | `—` | `—` | `static/css/global-mini-player.css:13` | 1 | Teks | Aktif |
| `--gmp-pill-bg` | `rgba(8, 10, 14, 0.62)` | `—` | `—` | `—` | `static/css/global-mini-player.css:9` | 1 | Latar / surface | Aktif |
| `--home-accent` | `var(--v2-accent)` | `—` | `—` | `—` | `static/css/home.css:17` | 34 | Aksen | Aktif |
| `--home-accent-border` | `var(--v2-accent-border)` | `—` | `—` | `—` | `static/css/home.css:19` | 1 | Garis / border | Aktif |
| `--home-accent-bright` | `var(--v2-accent-bright)` | `—` | `—` | `—` | `static/css/home.css:18` | 11 | Aksen | Aktif |
| `--home-canvas` | `var(--v2-canvas)` | `—` | `—` | `—` | `static/css/home.css:8` | 4 | Latar / surface | Aktif |
| `--home-cta-hover-bg` | `var(--v2-accent-bright)` | `—` | `—` | `—` | `static/css/home.css:22` | 6 | Aksen | Aktif |
| `--home-cta-hover-ink` | `var(--v2-ink-dark)` | `—` | `—` | `—` | `static/css/home.css:23` | 2 | Aksen | Aktif |
| `--home-danger` | `#f97316` | `—` | `—` | `—` | `static/css/home.css:21` | 5 | Status | Aktif |
| `--home-glass-bg` | `var(--v2-glass-bg)` | `—` | `—` | `—` | `static/css/home.css:10` | 1 | Latar / surface | Aktif |
| `--home-glass-bg-strong` | `var(--v2-glass-bg-strong)` | `—` | `—` | `—` | `static/css/home.css:11` | 4 | Latar / surface | Aktif |
| `--home-glass-border` | `1px solid var(--v2-glass-border)` | `—` | `—` | `—` | `static/css/home.css:13` | 4 | Garis / border | Aktif |
| `--home-ink` | `var(--v2-ink)` | `—` | `—` | `—` | `static/css/home.css:16` | 8 | Teks | Aktif |
| `--home-muted` | `var(--v2-muted)` | `—` | `—` | `—` | `static/css/home.css:14` | 5 | Teks | Aktif |
| `--home-surface` | `var(--v2-surface)` | `—` | `—` | `—` | `static/css/home.css:9` | 4 | Latar / surface | Aktif |
| `--mal-err` | `#f97316` | `—` | `—` | `—` | `static/css/mal-profile.css:28` | 3 | Status | Aktif |
| `--mal-hairline` | `color-mix(in srgb, var(--v2-glass-border) ` | `—` | `—` | `—` | `static/css/mal-profile.css:25` | 10 | Garis / border | Aktif |
| `--mal-ok` | `#10b981` | `—` | `—` | `—` | `static/css/mal-profile.css:26` | 1 | Status | Aktif |
| `--mal-warn` | `#f59e0b` | `—` | `—` | `—` | `static/css/mal-profile.css:27` | 7 | Status | Aktif |
| `--movies-accent` | `var(--v2-accent, #3b82f6)` | `—` | `—` | `—` | `static/css/movies-redesign.css:17` | 15 | Aksen | Aktif |
| `--movies-accent-border` | `var(--v2-accent-border, rgba(59, 130, 246,` | `—` | `—` | `—` | `static/css/movies-redesign.css:20` | 1 | Garis / border | Aktif |
| `--movies-accent-bright` | `var(--v2-accent-bright, #60a5fa)` | `—` | `—` | `—` | `static/css/movies-redesign.css:18` | 14 | Aksen | Aktif |
| `--movies-accent-soft` | `var(--v2-accent-soft, rgba(59, 130, 246, 0` | `—` | `—` | `—` | `static/css/movies-redesign.css:19` | 1 | Aksen | Aktif |
| `--movies-canvas` | `var(--v2-canvas)` | `—` | `—` | `—` | `static/css/movies-redesign.css:13` | 2 | Latar / surface | Aktif |
| `--movies-hairline` | `rgba(255, 255, 255, 0.06)` | `—` | `—` | `—` | `static/css/movies-redesign.css:21` | 5 | Garis / border | Aktif |
| `--movies-ink` | `var(--v2-ink, #f4f4f5)` | `—` | `—` | `—` | `static/css/movies-redesign.css:15` | 4 | Teks | Aktif |
| `--movies-muted` | `var(--v2-muted, #98a2b3)` | `—` | `—` | `—` | `static/css/movies-redesign.css:16` | 1 | Teks | Aktif |
| `--player-accent` | `var(--v2-accent, #3b82f6)` | `#f59e0b` | `#10b981` | `#e11d48` | `static/css/player-redesign.css:17` | 14 | Aksen | Aktif |
| `--player-accent-border` | `var(--v2-accent-border, rgba(59, 130, 246,` | `rgba(245, 158, 11, 0.40)` | `rgba(16, 185, 129, 0.40)` | `rgba(225, 29, 72, 0.40)` | `static/css/player-redesign.css:20` | 7 | Garis / border | Aktif |
| `--player-accent-bright` | `var(--v2-accent-bright, #60a5fa)` | `#fbbf24` | `#34d399` | `#fb7185` | `static/css/player-redesign.css:18` | 29 | Aksen | Aktif |
| `--player-accent-soft` | `var(--v2-accent-soft, rgba(59, 130, 246, 0` | `rgba(245, 158, 11, 0.14)` | `rgba(16, 185, 129, 0.14)` | `rgba(225, 29, 72, 0.14)` | `static/css/player-redesign.css:19` | 7 | Aksen | Aktif |
| `--player-canvas` | `var(--v2-canvas)` | `—` | `—` | `—` | `static/css/player-redesign.css:9` | 1 | Latar / surface | Aktif |
| `--player-cta-hover-bg` | `var(--primary-hover, #60a5fa)` | `var(--primary-hover, #f59e0b` | `var(--primary-hover, #22c55e` | `var(--primary-hover, #fb7185` | `static/css/player-redesign.css:21` | 6 | Aksen | Aktif |
| `--player-cta-hover-ink` | `#041022` | `#1a0c02` | `#031a0c` | `#1a040a` | `static/css/player-redesign.css:22` | 3 | Aksen | Aktif |
| `--player-glass` | `rgba(15, 18, 22, 0.72)` | `—` | `—` | `—` | `static/css/player-redesign.css:10` | 1 | Latar / surface | Aktif |
| `--player-ink` | `#f4f4f5` | `—` | `—` | `—` | `static/css/player-redesign.css:14` | 1 | Teks | Aktif |
| `--player-ink-dark` | `#09090b` | `—` | `—` | `—` | `static/css/player-redesign.css:15` | 5 | Teks | Aktif |
| `--player-line` | `rgba(255, 255, 255, 0.08)` | `—` | `—` | `—` | `static/css/player-redesign.css:12` | 1 | Garis / border | Aktif |
| `--player-line-strong` | `rgba(255, 255, 255, 0.14)` | `—` | `—` | `—` | `static/css/player-redesign.css:13` | 1 | Garis / border | Aktif |
| `--player-muted` | `#98a2b3` | `—` | `—` | `—` | `static/css/player-redesign.css:16` | 9 | Teks | Aktif |
| `--prep-err` | `#f97316` | `—` | `—` | `—` | `static/css/setup-loading.css:14` | 6 | Status | Aktif |
| `--prep-hairline` | `color-mix(in srgb, var(--v2-glass-border) ` | `—` | `—` | `—` | `static/css/setup-loading.css:13` | 5 | Garis / border | Aktif |
| `--primary` | `#3b82f6` | `#d97706` | `#10b981` | `#e11d48` | `static/css/core.css:393` | 2 | Aksen | Aktif |
| `--primary-hover` | `#60a5fa` | `#f59e0b` | `#34d399` | `#fb7185` | `static/css/core.css:394` | 10 | Aksen | Aktif |
| `--setup-err` | `#f97316` | `—` | `—` | `—` | `static/css/setup.css:14` | 3 | Status | Aktif |
| `--setup-hairline` | `color-mix(in srgb, var(--v2-glass-border) ` | `—` | `—` | `—` | `static/css/setup.css:13` | 5 | Garis / border | Aktif |
| `--st-err` | `#f97316` | `—` | `—` | `—` | `static/css/settings.css:16` | 35 | Status | Aktif |
| `--st-hairline` | `color-mix(in srgb, var(--v2-glass-border) ` | `—` | `—` | `—` | `static/css/settings.css:12` | 20 | Garis / border | Aktif |
| `--st-ok` | `#34d399` | `—` | `—` | `—` | `static/css/settings.css:13` | 24 | Status | Aktif |
| `--st-warn` | `#fbbf24` | `—` | `—` | `—` | `static/css/settings.css:14` | 27 | Status | Aktif |
| `--support-border` | `var(--glass-border, rgba(255, 255, 255, 0.` | `—` | `—` | `—` | `static/css/support-pages.css:7` | 2 | Garis / border | Aktif |
| `--support-muted` | `var(--text-secondary, #a8b2c4)` | `—` | `—` | `—` | `static/css/support-pages.css:6` | 1 | Teks | Aktif |
| `--support-surface` | `var(--surface-glass, rgba(17, 23, 34, 0.72` | `—` | `—` | `—` | `static/css/support-pages.css:5` | 1 | Latar / surface | Aktif |
| `--surface-glass` | `var(--v2-glass-bg)` | `—` | `—` | `—` | `static/css/core.css:407` | 3 | Latar / surface | Aktif |
| `--surface-glass-strong` | `var(--v2-glass-bg-strong)` | `—` | `—` | `—` | `static/css/core.css:408` | 2 | Latar / surface | Aktif |
| `--swatch-accent` | `var(--v2-accent)` | `—` | `—` | `—` | `static/css/settings.css:1415` | 2 | Aksen | Aktif |
| `--swatch-border` | `var(--v2-accent-border)` | `—` | `—` | `—` | `static/css/settings.css:1418` | 4 | Garis / border | Aktif |
| `--text` | `#f4f4f5` | `—` | `—` | `—` | `static/css/core.css:391` | 10 | Teks | Aktif |
| `--text-secondary` | `#98a2b3` | `#c9b59c` | `#a2b8ac` | `#cbb1b8` | `static/css/core.css:392` | 2 | Teks | Aktif |
| `--topbar-accent` | `var(--anime-accent)` | `—` | `—` | `—` | `static/css/anime-redesign.css:95` | 12 | Aksen | Aktif |
| `--topbar-accent-border` | `var(--v2-accent-border, rgba(59, 130, 246,` | `—` | `—` | `—` | `static/css/topbar.css:7` | 4 | Garis / border | Aktif |
| `--topbar-accent-bright` | `var(--v2-accent-bright, #60a5fa)` | `—` | `—` | `—` | `static/css/topbar.css:5` | 4 | Aksen | Aktif |
| `--topbar-accent-soft` | `var(--v2-accent-soft, rgba(59, 130, 246, .` | `—` | `—` | `—` | `static/css/topbar.css:6` | 3 | Aksen | Aktif |
| `--topbar-ink` | `#f4f4f5` | `—` | `—` | `—` | `static/css/topbar.css:8` | 3 | Teks | Aktif |

### 1.3 Token Tidak Terpakai & Token Dipakai Tanpa Definisi

#### A. Token Warna Internal Tidak Pernah Dipakai (`0` referensi `var()`)

| Token | Definisi (`file:baris`) | Catatan |
| --- | --- | --- |

> [!NOTE] Terdapat **15** variabel override `--plyr-*` di `static/css/player-redesign.css:386-404` yang tidak direferensikan oleh CSS internal AniBase, tetapi dikonsumsi langsung oleh library vendor `static/css/plyr.css`.

#### B. Variabel Dipakai via `var()` Namun Tidak Didefinisikan di Codebase

| Token | Pemakaian | Contoh Lokasi (`file:baris`) | Catatan |
| --- | ---: | --- | --- |
| `--desktop-titlebar-offset` | 1 | `static/css/movies-redesign.css:74` | Variabel layout (bukan warna); tidak ada definisi token warna yang hilang |

## 2. Inventaris Warna Hardcode (Per File)

Seluruh nilai warna literal di luar definisi `--token:` dikelompokkan per file (hex, `rgb`/`rgba`, `hsl`/`hsla`, dan nama warna CSS). Warna `rgba(...)` turut dikonversi ke hex efektif di atas kanvas `#040607`.

### `static/css/player-redesign.css` (321 pemakaian)

| Nilai Asli | Hex Efektif | Contoh `file:baris` | Konteks / Selector | Jumlah | Rekomendasi Token |
| --- | --- | --- | --- | ---: | --- |
| `#ffffff` | `#ffffff` | `static/css/player-redesign.css:167, static/css/player-redesign.css:185, static/css/player-redesign.css:259 (+40)` | `body.player-body.player-v2 .player-back:hover` | 43 | Ganti → `--v2-ink` |
| `#34d399` | `#34d399` | `static/css/player-redesign.css:418, static/css/player-redesign.css:429, static/css/player-redesign.css:616 (+23)` | `body.player-body .plyr--video .plyr__control--overla` | 26 | Ganti → `--v2-accent` / `--v2-accent-bright` |
| `rgba(255, 255, 255, 0.12)` | `#303030` | `static/css/player-redesign.css:458, static/css/player-redesign.css:637, static/css/player-redesign.css:833 (+21)` | `body.player-body .plyr--video .plyr__controls` | 24 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.10)` | `#2c2c2c` | `static/css/player-redesign.css:221, static/css/player-redesign.css:229, static/css/player-redesign.css:274 (+15)` | `body.player-body.player-v2 .player-header-meta` | 18 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.11)` | `#2e2e2e` | `static/css/player-redesign.css:215, static/css/player-redesign.css:739, static/css/player-redesign.css:1279 (+10)` | `body.player-body.player-v2 .player-header-meta` | 13 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, 0.62)` | `#080808` | `static/css/player-redesign.css:421, static/css/player-redesign.css:457, static/css/player-redesign.css:1345 (+8)` | `body.player-body .plyr--video .plyr__control--overla` | 11 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(14, 17, 21, 0.74)` | `#101215` | `static/css/player-redesign.css:452, static/css/player-redesign.css:1340, static/css/player-redesign.css:1374 (+7)` | `body.player-body .plyr--video .plyr__controls` | 10 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, 0.08)` | `#272727` | `static/css/player-redesign.css:165, static/css/player-redesign.css:258, static/css/player-redesign.css:1035 (+6)` | `body.player-body.player-v2 .player-back:hover` | 9 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `#10b981` | `#10b981` | `static/css/player-redesign.css:287, static/css/player-redesign.css:423, static/css/player-redesign.css:617 (+6)` | `body.player-body.player-v2 .player-vlc-dot` | 9 | Ganti → `--v2-accent` / `--v2-accent-bright` |
| `#98a2b3` | `#98a2b3` | `static/css/player-redesign.css:1058, static/css/player-redesign.css:1081, static/css/player-redesign.css:1123 (+5)` | `body.player-body .sub-item-meta` | 8 | Ganti → `--v2-muted` |
| `rgba(255, 255, 255, 0.05)` | `#202020` | `static/css/player-redesign.css:1160, static/css/player-redesign.css:1280, static/css/player-redesign.css:1618 (+5)` | `body.player-body .player-zoom-step` | 8 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.90)` | `#dedede` | `static/css/player-redesign.css:149, static/css/player-redesign.css:1161, static/css/player-redesign.css:1281 (+4)` | `body.player-body.player-v2 .player-back` | 7 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.14)` | `#353535` | `static/css/player-redesign.css:662, static/css/player-redesign.css:694, static/css/player-redesign.css:830 (+4)` | `body.player-body .plyr__preview-thumb` | 7 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.07)` | `#242424` | `static/css/player-redesign.css:800, static/css/player-redesign.css:948, static/css/player-redesign.css:2025 (+3)` | `body.player-body .plyr--video .plyr__controls .playe` | 6 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.06)` | `#222222` | `static/css/player-redesign.css:154, static/css/player-redesign.css:1134, static/css/player-redesign.css:1743 (+2)` | `body.player-body.player-v2 .player-back` | 5 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `#09090b` | `#09090b` | `static/css/player-redesign.css:1304, static/css/player-redesign.css:1484, static/css/player-redesign.css:1499 (+2)` | `body.player-body .nav-btn.next:not(.v2-flow-btn)` | 5 | Ganti → `--v2-ink-dark` |
| `rgba(244, 244, 245, 0.78)` | `#c3c3c4` | `static/css/player-redesign.css:161, static/css/player-redesign.css:1065, static/css/player-redesign.css:1240` | `body.player-body.player-v2 .player-back.player-home` | 3 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(0, 0, 0, 0.45)` | `#0b0b0b` | `static/css/player-redesign.css:220, static/css/player-redesign.css:1673, static/css/player-redesign.css:2239` | `body.player-body.player-v2 .player-header-meta` | 3 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(255, 255, 255, 0.045)` | `#1f1f1f` | `static/css/player-redesign.css:275, static/css/player-redesign.css:2397, static/css/player-redesign.css:2435` | `body.player-body.player-v2 .player-header-pill kbd` | 3 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `#000000` | `#000000` | `static/css/player-redesign.css:335, static/css/player-redesign.css:352, static/css/player-redesign.css:360` | `body.player-body.player-v2 .video-player` | 3 | Ganti → `--v2-canvas` |
| `rgba(255, 255, 255, 0.20)` | `#434343` | `static/css/player-redesign.css:580, static/css/player-redesign.css:1287, static/css/player-redesign.css:1433` | `body.player-body .plyr--video .plyr__progress input[` | 3 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, 0.55)` | `#090909` | `static/css/player-redesign.css:589, static/css/player-redesign.css:699, static/css/player-redesign.css:717` | `body.player-body .plyr--video .plyr__progress input[` | 3 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(255, 255, 255, 0.04)` | `#1d1d1d` | `static/css/player-redesign.css:799, static/css/player-redesign.css:1239, static/css/player-redesign.css:2563` | `body.player-body .plyr--video .plyr__controls .playe` | 3 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(16, 185, 129, 0.14)` | `#132b23` | `static/css/player-redesign.css:1040, static/css/player-redesign.css:1774, static/css/player-redesign.css:2632` | `body.player-body .player-sub-item.active` | 3 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, 0.22)` | `#484848` | `static/css/player-redesign.css:1175, static/css/player-redesign.css:1901, static/css/player-redesign.css:2505` | `body.player-body .player-zoom-step:hover:not(:disabl` | 3 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `#031a0c` | `#031a0c` | `static/css/player-redesign.css:1310, static/css/player-redesign.css:1613, static/css/player-redesign.css:2620` | `body.player-body .nav-btn.next:not(.v2-flow-btn):hov` | 3 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, 0.16)` | `#3a3a3a` | `static/css/player-redesign.css:1465, static/css/player-redesign.css:1801, static/css/player-redesign.css:2137` | `body.player-body .player-skip-btn` | 3 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.86)` | `#d5d5d6` | `static/css/player-redesign.css:1619, static/css/player-redesign.css:2436, static/css/player-redesign.css:2602` | `body.player-body .player-next-cancel` | 3 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.28)` | `#565656` | `static/css/player-redesign.css:418, static/css/player-redesign.css:596` | `body.player-body .plyr--video .plyr__control--overla` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.68)` | `#acacad` | `static/css/player-redesign.css:936, static/css/player-redesign.css:2107` | `body.player-body .player-sub-btn` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(11, 14, 18, 0.96)` | `#0b0e12` | `static/css/player-redesign.css:1005, static/css/player-redesign.css:1104` | `body.player-body .player-sub-menu` | 2 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(0, 0, 0, 0.82)` | `#040404` | `static/css/player-redesign.css:1009, static/css/player-redesign.css:1108` | `body.player-body .player-sub-menu` | 2 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(255, 255, 255, 0.18)` | `#3e3e3e` | `static/css/player-redesign.css:1194, static/css/player-redesign.css:1195` | `body.player-body .player-zoom-slider-row input[type=` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, 0.65)` | `#070707` | `static/css/player-redesign.css:1209, static/css/player-redesign.css:1224` | `body.player-body .player-zoom-slider-row input[type=` | 2 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(244, 244, 245, 0.92)` | `#e2e2e3` | `static/css/player-redesign.css:1347, static/css/player-redesign.css:2398` | `body.player-body .player-fs-badge` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(0, 0, 0, 0.68)` | `#060606` | `static/css/player-redesign.css:1522, static/css/player-redesign.css:1525` | `0%, 100%` | 2 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(16, 185, 129, 0.45)` | `#125e45` | `static/css/player-redesign.css:1772, static/css/player-redesign.css:2574` | `body.player-body .player-drawer-search-input:focus-v` | 2 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(16, 185, 129, 0.16)` | `#132e25` | `static/css/player-redesign.css:1959, static/css/player-redesign.css:2808` | `body.player-body .player-drawer-now-playing` | 2 | Evaluasi → `--v2-*` / `color-mix()` |
| `#60a5fa` | `#60a5fa` | `static/css/player-redesign.css:2268, static/css/player-redesign.css:2444` | `body.player-body .modal-kicker` | 2 | Ganti → `--v2-accent` / `--v2-accent-bright` |
| `rgba(13, 16, 20, 0.80)` | `#0e1114` | `static/css/player-redesign.css:216` | `body.player-body.player-v2 .player-header-meta` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(244, 244, 245, 0.80)` | `#c7c7c8` | `static/css/player-redesign.css:242` | `body.player-body.player-v2 .player-header-pill` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.66)` | `#a8a8a9` | `static/css/player-redesign.css:276` | `body.player-body.player-v2 .player-header-pill kbd` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(16, 185, 129, 0.72)` | `#118b62` | `static/css/player-redesign.css:288` | `body.player-body.player-v2 .player-vlc-dot` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `#f59e0b` | `#f59e0b` | `static/css/player-redesign.css:293` | `body.player-body.player-v2 .vlc-quick-btn.is-warning` | 1 | Ganti → `--v2-accent` / `--v2-accent-bright` |
| `rgba(245, 158, 11, 0.65)` | `#a66e0e` | `static/css/player-redesign.css:294` | `body.player-body.player-v2 .vlc-quick-btn.is-warning` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, 0.085)` | `#282828` | `static/css/player-redesign.css:336` | `body.player-body.player-v2 .video-player` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, 0.88)` | `#020202` | `static/css/player-redesign.css:338` | `body.player-body.player-v2 .video-player` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(0, 0, 0, 0.5)` | `#0a0a0a` | `static/css/player-redesign.css:339` | `body.player-body.player-v2 .video-player` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(12, 16, 21, 0.52)` | `#101215` | `static/css/player-redesign.css:415` | `body.player-body .plyr--video .plyr__control--overla` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, 0.26)` | `#515151` | `static/css/player-redesign.css:422` | `body.player-body .plyr--video .plyr__control--overla` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(16, 20, 26, 0.68)` | `#111418` | `static/css/player-redesign.css:428` | `body.player-body .plyr--video .plyr__control--overla` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, 0.36)` | `#696969` | `static/css/player-redesign.css:429` | `body.player-body .plyr--video .plyr__control--overla` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.92)` | `#ececec` | `static/css/player-redesign.css:494` | `body.player-body .plyr--video .plyr__controls .plyr_` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.66)` | `#afafaf` | `static/css/player-redesign.css:517` | `body.player-body .plyr--video .plyr__controls .plyr_` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, 0.35)` | `#0d0d0d` | `static/css/player-redesign.css:564` | `body.player-body .plyr--video .plyr__progress input[` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(0, 0, 0, 0.6)` | `#080808` | `static/css/player-redesign.css:564` | `body.player-body .plyr--video .plyr__progress input[` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(0, 0, 0, 0.80)` | `#040404` | `static/css/player-redesign.css:663` | `body.player-body .plyr__preview-thumb` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(6, 9, 12, 0.86)` | `#080b0d` | `static/css/player-redesign.css:693` | `body.player-body .plyr__preview-thumb__time-containe` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(11, 14, 18, 0.92)` | `#0c0e12` | `static/css/player-redesign.css:712` | `body.player-body .plyr__tooltip` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, 0.90)` | `#e8e8e8` | `static/css/player-redesign.css:733` | `body.player-body .plyr--video .plyr__controls .plyr_` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.68)` | `#b4b4b4` | `static/css/player-redesign.css:810` | `body.player-body .plyr--video .plyr__controls .playe` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.88)` | `#d9d9da` | `static/css/player-redesign.css:1022` | `body.player-body .player-sub-item` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.42)` | `#777777` | `static/css/player-redesign.css:1325` | `body.player-body .player-fs-veil` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(9, 9, 11, 0.12)` | `#131313` | `static/css/player-redesign.css:1513` | `body.player-body .player-skip-btn:hover .player-skip` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(7, 9, 13, 0.78)` | `#0a0b0f` | `static/css/player-redesign.css:1667` | `body.player-body .player-drawer-panel` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(0, 0, 0, 0.72)` | `#060606` | `static/css/player-redesign.css:1672` | `body.player-body .player-drawer-panel` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(244, 244, 245, 0.85)` | `#d2d2d3` | `static/css/player-redesign.css:1725` | `body.player-body .player-drawer-close-btn` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.09)` | `#292929` | `static/css/player-redesign.css:1773` | `body.player-body .player-drawer-search-input:focus-v` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `#0c1014` | `#0c1014` | `static/css/player-redesign.css:1832` | `body.player-body .player-drawer-thumb-wrap` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(12, 16, 21, 0.62)` | `#0f1215` | `static/css/player-redesign.css:1898` | `body.player-body .player-drawer-play-icon svg` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(16, 185, 129, 0.38)` | `#12533d` | `static/css/player-redesign.css:1960` | `body.player-body .player-drawer-now-playing` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(152, 162, 179, 0.72)` | `#737a86` | `static/css/player-redesign.css:1977` | `body.player-body .player-drawer-submeta` | 1 | Ganti → `--v2-muted` / `color-mix(--v2-muted)` |
| `rgba(255, 255, 255, 0.02)` | `#191919` | `static/css/player-redesign.css:2024` | `body.player-body .player-placeholder` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, 0.85)` | `#030303` | `static/css/player-redesign.css:2045` | `body.player-body .video-player-container.is-mini-flo` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(12, 15, 20, 0.78)` | `#0e1014` | `static/css/player-redesign.css:2126` | `body.player-body .mini-player-action-btn` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(239, 68, 68, 0.85)` | `#ce3d3d` | `static/css/player-redesign.css:2142` | `body.player-body .mini-player-action-btn.mini-player` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(239, 68, 68, 0.9)` | `#d93f3f` | `static/css/player-redesign.css:2143` | `body.player-body .mini-player-action-btn.mini-player` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(0, 0, 0, 0.78)` | `#040404` | `static/css/player-redesign.css:2238` | `body.player-body .player-shortcuts-modal-card` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(255, 255, 255, 0.055)` | `#212121` | `static/css/player-redesign.css:2353` | `body.player-body .modal-shortcut-row` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.82)` | `#cccccc` | `static/css/player-redesign.css:2469` | `body.player-body .rating-modal-intro` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.03)` | `#1b1b1b` | `static/css/player-redesign.css:2485` | `body.player-body .rating-stars-wrapper` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.065)` | `#232323` | `static/css/player-redesign.css:2486` | `body.player-body .rating-stars-wrapper` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `#fbbf24` | `#fbbf24` | `static/css/player-redesign.css:2516` | `body.player-body .rating-star-btn.is-active` | 1 | Ganti → `--v2-accent` / `--v2-accent-bright` |
| `rgba(244, 244, 245, 0.56)` | `#919192` | `static/css/player-redesign.css:2523` | `body.player-body .rating-star-num` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(16, 185, 129, 0.34)` | `#134c39` | `static/css/player-redesign.css:2633` | `body.player-body .rating-modal-status.is-success` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `#6ee7b7` | `#6ee7b7` | `static/css/player-redesign.css:2634` | `body.player-body .rating-modal-status.is-success` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(239, 68, 68, 0.14)` | `#331b1b` | `static/css/player-redesign.css:2638` | `body.player-body .rating-modal-status.is-error` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(239, 68, 68, 0.34)` | `#5e2424` | `static/css/player-redesign.css:2639` | `body.player-body .rating-modal-status.is-error` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `#fca5a5` | `#fca5a5` | `static/css/player-redesign.css:2640` | `body.player-body .rating-modal-status.is-error` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(245, 158, 11, 0.28)` | `#533b11` | `static/css/player-redesign.css:2711` | `body.player-body .subtitle-renderer-notice` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(245, 158, 11, 0.09)` | `#282013` | `static/css/player-redesign.css:2712` | `body.player-body .subtitle-renderer-notice` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `#fcd34d` | `#fcd34d` | `static/css/player-redesign.css:2713` | `body.player-body .subtitle-renderer-notice` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(16, 185, 129, 0.42)` | `#125942` | `static/css/player-redesign.css:2807` | `body.player-body .toast-action-btn` | 1 | Evaluasi → `--v2-*` / `color-mix()` |

### `static/css/samehadaku-downloader.css` (170 pemakaian)

| Nilai Asli | Hex Efektif | Contoh `file:baris` | Konteks / Selector | Jumlah | Rekomendasi Token |
| --- | --- | --- | --- | ---: | --- |
| `#ffffff` | `#ffffff` | `static/css/samehadaku-downloader.css:141, static/css/samehadaku-downloader.css:203, static/css/samehadaku-downloader.css:251 (+27)` | `.samehadaku-provider-btn.active` | 30 | Ganti → `--v2-ink` |
| `#f4f4f5` | `#f4f4f5` | `static/css/samehadaku-downloader.css:53, static/css/samehadaku-downloader.css:607, static/css/samehadaku-downloader.css:608 (+7)` | `.samehadaku-dialog` | 10 | Ganti → `--v2-ink` |
| `rgba(255, 255, 255, 0.08)` | `#272727` | `static/css/samehadaku-downloader.css:250, static/css/samehadaku-downloader.css:469, static/css/samehadaku-downloader.css:666 (+4)` | `.samehadaku-close-btn:hover` | 7 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.045)` | `#1f1f1f` | `static/css/samehadaku-downloader.css:658, static/css/samehadaku-downloader.css:744, static/css/samehadaku-downloader.css:807 (+4)` | `.samehadaku-series-card:hover` | 7 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.11)` | `#2e2e2e` | `static/css/samehadaku-downloader.css:45, static/css/samehadaku-downloader.css:1131, static/css/samehadaku-downloader.css:1242 (+3)` | `.samehadaku-dialog` | 6 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.12)` | `#303030` | `static/css/samehadaku-downloader.css:52, static/css/samehadaku-downloader.css:372, static/css/samehadaku-downloader.css:1091 (+3)` | `.samehadaku-dialog` | 6 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.56)` | `#919192` | `static/css/samehadaku-downloader.css:127, static/css/samehadaku-downloader.css:915, static/css/samehadaku-downloader.css:945 (+3)` | `.samehadaku-provider-btn` | 6 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.10)` | `#2c2c2c` | `static/css/samehadaku-downloader.css:225, static/css/samehadaku-downloader.css:318, static/css/samehadaku-downloader.css:742 (+3)` | `.samehadaku-header-sep` | 6 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.04)` | `#1d1d1d` | `static/css/samehadaku-downloader.css:468, static/css/samehadaku-downloader.css:597, static/css/samehadaku-downloader.css:667 (+3)` | `.samehadaku-latest-thumb-wrap` | 6 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.05)` | `#202020` | `static/css/samehadaku-downloader.css:773, static/css/samehadaku-downloader.css:1232, static/css/samehadaku-downloader.css:1489 (+2)` | `.samehadaku-tracker-group-head` | 5 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `#09090b` | `#09090b` | `static/css/samehadaku-downloader.css:609, static/css/samehadaku-downloader.css:896, static/css/samehadaku-downloader.css:1551 (+1)` | `.samehadaku-btn-download-ep:hover` | 4 | Ganti → `--v2-ink-dark` |
| `rgba(244, 244, 245, 0.86)` | `#d5d5d6` | `static/css/samehadaku-downloader.css:852, static/css/samehadaku-downloader.css:1233, static/css/samehadaku-downloader.css:1255 (+1)` | `.samehadaku-tracker-row.is-compact .samehadaku-track` | 4 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.06)` | `#222222` | `static/css/samehadaku-downloader.css:264, static/css/samehadaku-downloader.css:627, static/css/samehadaku-downloader.css:924` | `.samehadaku-search-row` | 3 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.84)` | `#d0d0d1` | `static/css/samehadaku-downloader.css:321, static/css/samehadaku-downloader.css:745, static/css/samehadaku-downloader.css:1463` | `.samehadaku-search-row button` | 3 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.94)` | `#e7e7e7` | `static/css/samehadaku-downloader.css:517, static/css/samehadaku-downloader.css:679, static/css/samehadaku-downloader.css:1417` | `.samehadaku-latest-title` | 3 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.09)` | `#292929` | `static/css/samehadaku-downloader.css:114, static/css/samehadaku-downloader.css:595` | `.samehadaku-provider-tabs` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.90)` | `#dedede` | `static/css/samehadaku-downloader.css:136, static/css/samehadaku-downloader.css:1539` | `.samehadaku-provider-btn:hover` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.88)` | `#d9d9da` | `static/css/samehadaku-downloader.css:199, static/css/samehadaku-downloader.css:598` | `.samehadaku-modal-tab-btn:hover` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.42)` | `#727272` | `static/css/samehadaku-downloader.css:274, static/css/samehadaku-downloader.css:793` | `.samehadaku-search-icon` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.055)` | `#212121` | `static/css/samehadaku-downloader.css:320, static/css/samehadaku-downloader.css:647` | `.samehadaku-search-row button` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.16)` | `#3a3a3a` | `static/css/samehadaku-downloader.css:343, static/css/samehadaku-downloader.css:351` | `.samehadaku-body` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.72)` | `#b5b5b6` | `static/css/samehadaku-downloader.css:431, static/css/samehadaku-downloader.css:1752` | `.samehadaku-back-to-series` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.68)` | `#acacad` | `static/css/samehadaku-downloader.css:572, static/css/samehadaku-downloader.css:1815` | `.samehadaku-badge-hevc` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.5)` | `#848484` | `static/css/samehadaku-downloader.css:618, static/css/samehadaku-downloader.css:783` | `.samehadaku-btn-view-series` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `#f59e0b` | `#f59e0b` | `static/css/samehadaku-downloader.css:716, static/css/samehadaku-downloader.css:1787` | `.samehadaku-series-score .score-star` | 2 | Ganti → `--v2-accent` / `--v2-accent-bright` |
| `rgba(244, 244, 245, 0.92)` | `#e2e2e3` | `static/css/samehadaku-downloader.css:841, static/css/samehadaku-downloader.css:1094` | `.samehadaku-tracker-row-title` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `#fca5a5` | `#fca5a5` | `static/css/samehadaku-downloader.css:950, static/css/samehadaku-downloader.css:1831` | `.samehadaku-tracker-row-remove:hover` | 2 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(244, 244, 245, 0.82)` | `#cccccc` | `static/css/samehadaku-downloader.css:1174, static/css/samehadaku-downloader.css:1659` | `.samehadaku-dd-option` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.065)` | `#232323` | `static/css/samehadaku-downloader.css:1185, static/css/samehadaku-downloader.css:1626` | `.samehadaku-dd-option:hover` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `#4ade80` | `#4ade80` | `static/css/samehadaku-downloader.css:1436, static/css/samehadaku-downloader.css:1783` | `.samehadaku-ep-badge-local` | 2 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, 0.07)` | `#242424` | `static/css/samehadaku-downloader.css:1721, static/css/samehadaku-downloader.css:1751` | `.samehadaku-batch-tray-card` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, 0.78)` | `#040404` | `static/css/samehadaku-downloader.css:50` | `.samehadaku-dialog` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(0, 0, 0, 0.45)` | `#0b0b0b` | `static/css/samehadaku-downloader.css:51` | `.samehadaku-dialog` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(255, 255, 255, 0.035)` | `#1c1c1c` | `static/css/samehadaku-downloader.css:115` | `.samehadaku-provider-tabs` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.52)` | `#888889` | `static/css/samehadaku-downloader.css:176` | `.samehadaku-modal-tab-btn` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.54)` | `#8d8d8e` | `static/css/samehadaku-downloader.css:241` | `.samehadaku-close-btn` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.14)` | `#353535` | `static/css/samehadaku-downloader.css:270` | `.samehadaku-search-row:focus-within` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.34)` | `#606061` | `static/css/samehadaku-downloader.css:306` | `.samehadaku-search-row input::placeholder` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.44)` | `#777777` | `static/css/samehadaku-downloader.css:420` | `.samehadaku-section-badge` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.16)` | `#383838` | `static/css/samehadaku-downloader.css:483` | `.samehadaku-thumb-placeholder` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.24)` | `#4a4a4a` | `static/css/samehadaku-downloader.css:564` | `.samehadaku-meta-dot` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(0, 0, 0, 0.40)` | `#0c0c0c` | `static/css/samehadaku-downloader.css:668` | `.samehadaku-series-thumb` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(244, 244, 245, 0.78)` | `#c3c3c4` | `static/css/samehadaku-downloader.css:712` | `.samehadaku-series-score` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.032)` | `#1c1c1c` | `static/css/samehadaku-downloader.css:816` | `.samehadaku-tracker-row:hover` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.28)` | `#535353` | `static/css/samehadaku-downloader.css:934` | `.samehadaku-tracker-row-remove` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(239, 68, 68, 0.16)` | `#371c1c` | `static/css/samehadaku-downloader.css:949` | `.samehadaku-tracker-row-remove:hover` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, 0.028)` | `#1b1b1b` | `static/css/samehadaku-downloader.css:1010` | `.samehadaku-batch-strip` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.085)` | `#282828` | `static/css/samehadaku-downloader.css:1105` | `.samehadaku-dd.is-open .samehadaku-dd-trigger` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.22)` | `#484848` | `static/css/samehadaku-downloader.css:1106` | `.samehadaku-dd.is-open .samehadaku-dd-trigger` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(11, 14, 19, 0.94)` | `#0c0e13` | `static/css/samehadaku-downloader.css:1128` | `.samehadaku-dd-menu` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(0, 0, 0, 0.8)` | `#040404` | `static/css/samehadaku-downloader.css:1133` | `.samehadaku-dd-menu` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(0, 0, 0, 0.48)` | `#0a0a0a` | `static/css/samehadaku-downloader.css:1134` | `.samehadaku-dd-menu` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(74, 222, 128, 0.24)` | `#21442e` | `static/css/samehadaku-downloader.css:1253` | `.samehadaku-all-synced-banner` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(74, 222, 128, 0.06)` | `#17201a` | `static/css/samehadaku-downloader.css:1254` | `.samehadaku-all-synced-banner` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, 0.24)` | `#4c4c4c` | `static/css/samehadaku-downloader.css:1316` | `.samehadaku-batch-checkbox-custom` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.03)` | `#1b1b1b` | `static/css/samehadaku-downloader.css:1567` | `.samehadaku-fallback-box` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(7, 9, 13, 0.72)` | `#0b0c0f` | `static/css/samehadaku-downloader.css:1627` | `.samehadaku-downloads-tray` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, 0.15)` | `#373737` | `static/css/samehadaku-downloader.css:1711` | `#samehadakuTasksList` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.025)` | `#1a1a1a` | `static/css/samehadaku-downloader.css:1722` | `.samehadaku-batch-tray-card` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `#f87171` | `#f87171` | `static/css/samehadaku-downloader.css:1791` | `.samehadaku-progress-bar-fill.error` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(14, 17, 21, 0.78)` | `#0f1215` | `static/css/samehadaku-downloader.css:1844` | `.samehadaku-ongoing-toast` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(0, 0, 0, 0.68)` | `#060606` | `static/css/samehadaku-downloader.css:1848` | `.samehadaku-ongoing-toast` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(244, 244, 245, 0.50)` | `#848484` | `static/css/samehadaku-downloader.css:1890` | `.samehadaku-toast-close` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |

### `static/css/movies-redesign.css` (127 pemakaian)

| Nilai Asli | Hex Efektif | Contoh `file:baris` | Konteks / Selector | Jumlah | Rekomendasi Token |
| --- | --- | --- | --- | ---: | --- |
| `#ffffff` | `#ffffff` | `static/css/movies-redesign.css:369, static/css/movies-redesign.css:476, static/css/movies-redesign.css:592 (+13)` | `.movies-v2 .tgh-nav-btn:hover` | 16 | Ganti → `--v2-ink` |
| `rgba(255, 255, 255, 0.08)` | `#272727` | `static/css/movies-redesign.css:310, static/css/movies-redesign.css:797, static/css/movies-redesign.css:949 (+3)` | `.movies-v2 .tgh-slice--placeholder` | 6 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.12)` | `#303030` | `static/css/movies-redesign.css:346, static/css/movies-redesign.css:367, static/css/movies-redesign.css:1260 (+3)` | `.movies-v2 .tgh-nav-btn` | 6 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.06)` | `#222222` | `static/css/movies-redesign.css:851, static/css/movies-redesign.css:874, static/css/movies-redesign.css:1064 (+2)` | `.movies-v2 .movies-control-pill` | 5 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.10)` | `#2c2c2c` | `static/css/movies-redesign.css:687, static/css/movies-redesign.css:774, static/css/movies-redesign.css:847 (+1)` | `.movies-v2 .movies-archive-divider` | 4 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.56)` | `#919192` | `static/css/movies-redesign.css:155, static/css/movies-redesign.css:414, static/css/movies-redesign.css:1717` | `.movies-v2 .movies-eyebrow` | 3 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.80)` | `#c7c7c8` | `static/css/movies-redesign.css:183, static/css/movies-redesign.css:350, static/css/movies-redesign.css:1006` | `.movies-v2 .movies-rotating-phrase` | 3 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.05)` | `#202020` | `static/css/movies-redesign.css:311, static/css/movies-redesign.css:764, static/css/movies-redesign.css:1209` | `.movies-v2 .tgh-slice--placeholder` | 3 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.14)` | `#353535` | `static/css/movies-redesign.css:581, static/css/movies-redesign.css:1135, static/css/movies-redesign.css:1621` | `.movies-v2 .movies-action--secondary` | 3 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.11)` | `#2e2e2e` | `static/css/movies-redesign.css:590, static/css/movies-redesign.css:796, static/css/movies-redesign.css:1817` | `.movies-v2 .movies-action--secondary:hover` | 3 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.16)` | `#3a3a3a` | `static/css/movies-redesign.css:971, static/css/movies-redesign.css:977, static/css/movies-redesign.css:1766` | `.movies-v2 .movies-sort-menu` | 3 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `#0b0f14` | `#0b0f14` | `static/css/movies-redesign.css:1196, static/css/movies-redesign.css:1198, static/css/movies-redesign.css:1206` | `.movies-v2 .movie-still-frame.is-loading` | 3 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(152, 162, 179, 0.76)` | `#78808d` | `static/css/movies-redesign.css:1350, static/css/movies-redesign.css:1364, static/css/movies-redesign.css:1487` | `.movies-v2 .movie-grid-meta` | 3 | Ganti → `--v2-muted` / `color-mix(--v2-muted)` |
| `#000` | `#000000` | `static/css/movies-redesign.css:92, static/css/movies-redesign.css:93` | `.movies-v2 .movies-stage-bleed` | 2 | Ganti → `--v2-canvas` |
| `rgba(255, 255, 255, 0.025)` | `#1a1a1a` | `static/css/movies-redesign.css:283, static/css/movies-redesign.css:285` | `.movies-v2 .tgh-tile.is-loading .tgh-slice` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.26)` | `#515151` | `static/css/movies-redesign.css:368, static/css/movies-redesign.css:591` | `.movies-v2 .tgh-nav-btn:hover` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.88)` | `#d9d9da` | `static/css/movies-redesign.css:428, static/css/movies-redesign.css:674` | `.movies-v2 .movies-odo-wrap` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(152, 162, 179, 0.84)` | `#838b9a` | `static/css/movies-redesign.css:518, static/css/movies-redesign.css:1702` | `.movies-v2 .movies-now-meta` | 2 | Ganti → `--v2-muted` / `color-mix(--v2-muted)` |
| `rgba(244, 244, 245, 0.90)` | `#dedede` | `static/css/movies-redesign.css:585, static/css/movies-redesign.css:829` | `.movies-v2 .movies-action--secondary` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(0, 0, 0, 0.78)` | `#040404` | `static/css/movies-redesign.css:850, static/css/movies-redesign.css:976` | `.movies-v2 .movies-control-pill` | 2 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(244, 244, 245, 0.78)` | `#c3c3c4` | `static/css/movies-redesign.css:938, static/css/movies-redesign.css:1583` | `.movies-v2 .movies-sort-trigger` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.13)` | `#333333` | `static/css/movies-redesign.css:1069, static/css/movies-redesign.css:1777` | `.movies-v2 .movies-view-btn[aria-pressed="true"]` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `#0c1014` | `#0c1014` | `static/css/movies-redesign.css:1116, static/css/movies-redesign.css:1504` | `.movies-v2 .movies-grid[data-view-mode="grid"] .movi` | 2 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, 0.02)` | `#191919` | `static/css/movies-redesign.css:1136, static/css/movies-redesign.css:1460` | `.movies-v2 .movies-grid[data-view-mode="grid"] .movi` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.028)` | `#1b1b1b` | `static/css/movies-redesign.css:129` | `.movies-v2 .movies-stage-watermark` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.042)` | `#1e1e1e` | `static/css/movies-redesign.css:130` | `.movies-v2 .movies-stage-watermark` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.075)` | `#262626` | `static/css/movies-redesign.css:284` | `.movies-v2 .tgh-tile.is-loading .tgh-slice` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.055)` | `#212121` | `static/css/movies-redesign.css:305` | `.movies-v2 .tgh-slice--placeholder` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.015)` | `#181818` | `static/css/movies-redesign.css:306` | `.movies-v2 .tgh-slice--placeholder` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.04)` | `#1d1d1d` | `static/css/movies-redesign.css:307` | `.movies-v2 .tgh-slice--placeholder` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `#0a0e13` | `#0a0e13` | `static/css/movies-redesign.css:309` | `.movies-v2 .tgh-slice--placeholder` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(11, 14, 18, 0.62)` | `#0e1013` | `static/css/movies-redesign.css:347` | `.movies-v2 .tgh-nav-btn` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(0, 0, 0, 0.72)` | `#060606` | `static/css/movies-redesign.css:575` | `.movies-v2 .movies-action--primary` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(255, 255, 255, 0.20)` | `#434343` | `static/css/movies-redesign.css:626` | `.movies-v2 .movies-stage-tick::after` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.56)` | `#989898` | `static/css/movies-redesign.css:631` | `.movies-v2 .movies-stage-tick:hover::after` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(152, 162, 179, 0.78)` | `#7b8390` | `static/css/movies-redesign.css:765` | `.movies-v2 .movies-result-count` | 1 | Ganti → `--v2-muted` / `color-mix(--v2-muted)` |
| `rgba(255, 255, 255, 0.09)` | `#292929` | `static/css/movies-redesign.css:795` | `.movies-v2 .movies-filter-slider` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.50)` | `#848484` | `static/css/movies-redesign.css:819` | `.movies-v2 .movies-filter-btn` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(14, 17, 21, 0.78)` | `#0f1215` | `static/css/movies-redesign.css:848` | `.movies-v2 .movies-control-pill` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(244, 244, 245, 0.66)` | `#a8a8a9` | `static/css/movies-redesign.css:883` | `.movies-v2 .movies-search-trigger` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(152, 162, 179, 0.56)` | `#5e646d` | `static/css/movies-redesign.css:919` | `.movies-v2 .movies-search-input::placeholder` | 1 | Ganti → `--v2-muted` / `color-mix(--v2-muted)` |
| `rgba(11, 14, 18, 0.58)` | `#0f1113` | `static/css/movies-redesign.css:972` | `.movies-v2 .movies-sort-menu` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(244, 244, 245, 0.52)` | `#888889` | `static/css/movies-redesign.css:1054` | `.movies-v2 .movies-view-btn` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.085)` | `#282828` | `static/css/movies-redesign.css:1115` | `.movies-v2 .movies-grid[data-view-mode="grid"] .movi` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, 0.88)` | `#020202` | `static/css/movies-redesign.css:1119` | `.movies-v2 .movies-grid[data-view-mode="grid"] .movi` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(255, 255, 255, 0.18)` | `#3e3e3e` | `static/css/movies-redesign.css:1171` | `.movies-v2 .movies-grid[data-view-mode="grid"] .movi` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, 0.92)` | `#020202` | `static/css/movies-redesign.css:1173` | `.movies-v2 .movies-grid[data-view-mode="grid"] .movi` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `#151c24` | `#151c24` | `static/css/movies-redesign.css:1197` | `.movies-v2 .movie-still-frame.is-loading` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(244,244,245,0.22)` | `#454546` | `static/css/movies-redesign.css:1208` | `.movies-v2 .movies-preview-media.is-broken` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(8, 11, 15, 0.56)` | `#0d0f11` | `static/css/movies-redesign.css:1261` | `.movies-v2 .movie-wide-score` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(244, 244, 245, 0.72)` | `#b5b5b6` | `static/css/movies-redesign.css:1275` | `.movies-v2 .movie-wide-badge` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.24)` | `#4c4c4c` | `static/css/movies-redesign.css:1284` | `.movies-v2 .movies-grid[data-view-mode="grid"] .movi` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(10, 14, 19, 0.76)` | `#0c0f13` | `static/css/movies-redesign.css:1285` | `.movies-v2 .movies-grid[data-view-mode="grid"] .movi` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(10, 14, 19, 0.78)` | `#0c0f13` | `static/css/movies-redesign.css:1291` | `.movies-v2 .movies-grid[data-view-mode="grid"] .movi` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(244, 244, 245, 0.94)` | `#e7e7e7` | `static/css/movies-redesign.css:1328` | `.movies-v2 .movies-grid[data-view-mode="grid"] .movi` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.64)` | `#a3a3a4` | `static/css/movies-redesign.css:1370` | `.movies-v2 .movie-meta-watched` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.045)` | `#1f1f1f` | `static/css/movies-redesign.css:1434` | `.movies-v2 .movies-grid[data-view-mode="list"] .movi` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.014)` | `#171717` | `static/css/movies-redesign.css:1435` | `.movies-v2 .movies-grid[data-view-mode="list"] .movi` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.92)` | `#e2e2e3` | `static/css/movies-redesign.css:1532` | `.movies-v2 .movies-grid[data-view-mode="list"] .movi` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.84)` | `#d0d0d1` | `static/css/movies-redesign.css:1555` | `.movies-v2 .movies-grid[data-view-mode="list"] .movi` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(152, 162, 179, 0.80)` | `#7e8693` | `static/css/movies-redesign.css:1559` | `.movies-v2 .movie-index-timing` | 1 | Ganti → `--v2-muted` / `color-mix(--v2-muted)` |
| `rgba(0, 0, 0, 0.86)` | `#030303` | `static/css/movies-redesign.css:1626` | `.movies-v2 .movies-index-preview` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `#0d1117` | `#0d1117` | `static/css/movies-redesign.css:1648` | `.movies-v2 .movies-preview-media` | 1 | Ganti → `--v2-surface` / `--v2-glass-bg` |
| `rgba(8, 11, 15, 0.82)` | `#0a0d10` | `static/css/movies-redesign.css:1669` | `.movies-v2 .movies-preview-score` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(11, 14, 17, 0.52)` | `#0f1112` | `static/css/movies-redesign.css:1734` | `.movies-v2 .movies-empty` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, 0.28)` | `#565656` | `static/css/movies-redesign.css:1778` | `.movies-v2 .movies-reset-btn:hover` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(152, 162, 179, 0.52)` | `#595e67` | `static/css/movies-redesign.css:1792` | `.movies-v2 .movies-colophon-brand` | 1 | Ganti → `--v2-muted` / `color-mix(--v2-muted)` |
| `rgba(244, 244, 245, 0.62)` | `#9f9fa0` | `static/css/movies-redesign.css:1806` | `.movies-v2 .movies-back-top` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |

### `static/css/anime-redesign.css` (123 pemakaian)

| Nilai Asli | Hex Efektif | Contoh `file:baris` | Konteks / Selector | Jumlah | Rekomendasi Token |
| --- | --- | --- | --- | ---: | --- |
| `#ffffff` | `#ffffff` | `static/css/anime-redesign.css:377, static/css/anime-redesign.css:489, static/css/anime-redesign.css:514 (+13)` | `body.anime-detail-body.anime-v2 .hero-foreground > h` | 16 | Ganti → `--v2-ink` |
| `rgba(255, 255, 255, .06)` | `#222222` | `static/css/anime-redesign.css:784, static/css/anime-redesign.css:1079, static/css/anime-redesign.css:1319 (+4)` | `body.anime-detail-body.anime-v2 .episode-search-wrap` | 7 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, .14)` | `#353535` | `static/css/anime-redesign.css:472, static/css/anime-redesign.css:828, static/css/anime-redesign.css:1006 (+3)` | `body.anime-detail-body.anime-v2 .hero-secondary-cta` | 6 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(152, 162, 179, .76)` | `#78808d` | `static/css/anime-redesign.css:675, static/css/anime-redesign.css:849, static/css/anime-redesign.css:915 (+2)` | `body.anime-detail-body.anime-v2 .detail-section-coun` | 5 | Ganti → `--v2-muted` / `color-mix(--v2-muted)` |
| `rgba(255, 255, 255, .12)` | `#303030` | `static/css/anime-redesign.css:502, static/css/anime-redesign.css:728, static/css/anime-redesign.css:785 (+1)` | `body.anime-detail-body.anime-v2 .hero-icon-btn` | 4 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, .10)` | `#2c2c2c` | `static/css/anime-redesign.css:721, static/css/anime-redesign.css:762, static/css/anime-redesign.css:926 (+1)` | `body.anime-detail-body.anime-v2 .episode-filter-btn.` | 4 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, .74)` | `#bababa` | `static/css/anime-redesign.css:394, static/css/anime-redesign.css:506, static/css/anime-redesign.css:1123` | `body.anime-detail-body.anime-v2 .hero-fact-strip` | 3 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, .26)` | `#515151` | `static/css/anime-redesign.css:513, static/css/anime-redesign.css:1165, static/css/anime-redesign.css:1396` | `body.anime-detail-body.anime-v2 .hero-icon-btn:hover` | 3 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, .05)` | `#202020` | `static/css/anime-redesign.css:716, static/css/anime-redesign.css:922, static/css/anime-redesign.css:1998` | `body.anime-detail-body.anime-v2 .episode-filter-btn:` | 3 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, .07)` | `#242424` | `static/css/anime-redesign.css:879, static/css/anime-redesign.css:1254, static/css/anime-redesign.css:1448` | `body.anime-detail-body.anime-v2 .season-switcher-tab` | 3 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, .86)` | `#030303` | `static/css/anime-redesign.css:1048, static/css/anime-redesign.css:1749, static/css/anime-redesign.css:1820` | `body.anime-detail-body.anime-v2 .episode-card:focus-` | 3 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(255, 255, 255, .02)` | `#191919` | `static/css/anime-redesign.css:1078, static/css/anime-redesign.css:1080, static/css/anime-redesign.css:1445` | `body.anime-detail-body.anime-v2 .episode-thumbnail[d` | 3 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, .94)` | `#e7e7e7` | `static/css/anime-redesign.css:369, static/css/anime-redesign.css:1237` | `body.anime-detail-body.anime-v2 .hero-eyebrow-score` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, .9)` | `#dedede` | `static/css/anime-redesign.css:413, static/css/anime-redesign.css:1860` | `body.anime-detail-body.anime-v2 .hero-studio-link` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, .11)` | `#2e2e2e` | `static/css/anime-redesign.css:487, static/css/anime-redesign.css:512` | `body.anime-detail-body.anime-v2 .hero-secondary-cta:` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, .28)` | `#565656` | `static/css/anime-redesign.css:488, static/css/anime-redesign.css:1157` | `body.anime-detail-body.anime-v2 .hero-secondary-cta:` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, .24)` | `#4c4c4c` | `static/css/anime-redesign.css:593, static/css/anime-redesign.css:1523` | `body.anime-detail-body.anime-v2 .overview-inline-met` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, .08)` | `#272727` | `static/css/anime-redesign.css:750, static/css/anime-redesign.css:869` | `body.anime-detail-body.anime-v2 .episode-tool-icon:h` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(152, 162, 179, .68)` | `#6e7580` | `static/css/anime-redesign.css:815, static/css/anime-redesign.css:1264` | `body.anime-detail-body.anime-v2 .episode-search-inpu` | 2 | Ganti → `--v2-muted` / `color-mix(--v2-muted)` |
| `rgba(0, 0, 0, .82)` | `#040404` | `static/css/anime-redesign.css:991, static/css/anime-redesign.css:1563` | `body.anime-detail-body.anime-v2 .thumbnail-wrapper` | 2 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(244, 244, 245, .90)` | `#dedede` | `static/css/anime-redesign.css:1104, static/css/anime-redesign.css:1917` | `body.anime-detail-body.anime-v2 .resolution-badge` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, .09)` | `#292929` | `static/css/anime-redesign.css:1555, static/css/anime-redesign.css:1747` | `body.anime-detail-body.anime-v2 .character-image-wra` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, .18)` | `#3e3e3e` | `static/css/anime-redesign.css:1782, static/css/anime-redesign.css:1876` | `body.anime-detail-body.anime-v2 .rel-poster-wrapper:` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, .03)` | `#1b1b1b` | `static/css/anime-redesign.css:226` | `body.anime-detail-body.anime-v2 .hero-px-ghost-mark` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, .08)` | `#262626` | `static/css/anime-redesign.css:227` | `body.anime-detail-body.anime-v2 .hero-px-ghost-mark` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, .86)` | `#d5d5d6` | `static/css/anime-redesign.css:334` | `body.anime-detail-body.anime-v2 .hero-provider-tag` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, .3)` | `#575758` | `static/css/anime-redesign.css:345` | `body.anime-detail-body.anime-v2 .hero-status-row > *` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `#38bdf8` | `#38bdf8` | `static/css/anime-redesign.css:359` | `body.anime-detail-body.anime-v2 .hero-status-pill.fi` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(56, 189, 248, .75)` | `#2f93bf` | `static/css/anime-redesign.css:360` | `body.anime-detail-body.anime-v2 .hero-status-pill.fi` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(0, 0, 0, .62)` | `#080808` | `static/css/anime-redesign.css:385` | `body.anime-detail-body.anime-v2 .hero-foreground > h` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(244, 244, 245, .32)` | `#5c5c5c` | `static/css/anime-redesign.css:409` | `body.anime-detail-body.anime-v2 .hero-fact-item + .h` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(0, 0, 0, .42)` | `#0c0c0c` | `static/css/anime-redesign.css:444` | `body.anime-detail-body.anime-v2 .hero-play-cta` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(0, 0, 0, .48)` | `#0a0a0a` | `static/css/anime-redesign.css:461` | `body.anime-detail-body.anime-v2 .hero-play-cta:not(.` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(239, 68, 68, .16)` | `#371c1c` | `static/css/anime-redesign.css:519` | `body.anime-detail-body.anime-v2 .hero-delete-btn:hov` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(239, 68, 68, .44)` | `#742929` | `static/css/anime-redesign.css:520` | `body.anime-detail-body.anime-v2 .hero-delete-btn:hov` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `#fecaca` | `#fecaca` | `static/css/anime-redesign.css:521` | `body.anime-detail-body.anime-v2 .hero-delete-btn:hov` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(244, 244, 245, .80)` | `#c7c7c8` | `static/css/anime-redesign.css:534` | `body.anime-detail-body.anime-v2 .hero-synopsis` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(0, 0, 0, .55)` | `#090909` | `static/css/anime-redesign.css:543` | `body.anime-detail-body.anime-v2 .hero-synopsis` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(255, 255, 255, .20)` | `#434343` | `static/css/anime-redesign.css:554` | `body.anime-detail-body.anime-v2 .hero-synopsis.is-ex` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, .64)` | `#a3a3a4` | `static/css/anime-redesign.css:584` | `body.anime-detail-body.anime-v2 .overview-inline-met` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, .52)` | `#888889` | `static/css/anime-redesign.css:705` | `body.anime-detail-body.anime-v2 .episode-filter-btn` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, .88)` | `#d9d9da` | `static/css/anime-redesign.css:715` | `body.anime-detail-body.anime-v2 .episode-filter-btn:` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, .58)` | `#969696` | `static/css/anime-redesign.css:744` | `body.anime-detail-body.anime-v2 .episode-tool-icon` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, .68)` | `#acacad` | `static/css/anime-redesign.css:871` | `body.anime-detail-body.anime-v2 .season-switcher-tab` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, .54)` | `#8d8d8e` | `static/css/anime-redesign.css:906` | `body.anime-detail-body.anime-v2 .discovery-tab-btn` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `#0c1014` | `#0c1014` | `static/css/anime-redesign.css:989` | `body.anime-detail-body.anime-v2 .thumbnail-wrapper` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, .075)` | `#262626` | `static/css/anime-redesign.css:990` | `body.anime-detail-body.anime-v2 .thumbnail-wrapper` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, .025)` | `#1a1a1a` | `static/css/anime-redesign.css:1007` | `body.anime-detail-body.anime-v2 .thumbnail-wrapper::` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, .15)` | `#373737` | `static/css/anime-redesign.css:1045` | `body.anime-detail-body.anime-v2 .episode-card:focus-` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(6, 9, 12, .76)` | `#090c0e` | `static/css/anime-redesign.css:1103` | `body.anime-detail-body.anime-v2 .resolution-badge` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(12, 16, 21, .46)` | `#101214` | `static/css/anime-redesign.css:1154` | `body.anime-detail-body.anime-v2 .play-circle` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, .96)` | `#f6f6f6` | `static/css/anime-redesign.css:1158` | `body.anime-detail-body.anime-v2 .play-circle` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, .56)` | `#090909` | `static/css/anime-redesign.css:1164` | `body.anime-detail-body.anime-v2 .play-circle` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(0, 0, 0, .45)` | `#0b0b0b` | `static/css/anime-redesign.css:1174` | `body.anime-detail-body.anime-v2 .play-circle svg` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(255, 255, 255, .055)` | `#212121` | `static/css/anime-redesign.css:1421` | `body.anime-detail-body.anime-v2 .character-card` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, .045)` | `#1f1f1f` | `static/css/anime-redesign.css:1444` | `body.anime-detail-body.anime-v2 .character-card::bef` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, .92)` | `#e2e2e3` | `static/css/anime-redesign.css:1603` | `body.anime-detail-body.anime-v2 .va-name` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, .03)` | `#1b1b1b` | `static/css/anime-redesign.css:1783` | `body.anime-detail-body.anime-v2 .rel-poster-wrapper:` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(9, 12, 15, .78)` | `#0b0e10` | `static/css/anime-redesign.css:1858` | `body.anime-detail-body.anime-v2 .rel-type-badge` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(11, 14, 17, .82)` | `#0d0f12` | `static/css/anime-redesign.css:1877` | `body.anime-detail-body.anime-v2 .rel-quick-dl-icon` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(244, 244, 245, .82)` | `#cccccc` | `static/css/anime-redesign.css:1947` | `body.anime-detail-body.anime-v2 .related-card:focus-` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, .065)` | `#232323` | `static/css/anime-redesign.css:1962` | `body.anime-detail-body.anime-v2 .detail-colophon` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(152, 162, 179, .46)` | `#51555d` | `static/css/anime-redesign.css:1966` | `body.anime-detail-body.anime-v2 .detail-colophon-bra` | 1 | Ganti → `--v2-muted` / `color-mix(--v2-muted)` |
| `rgba(152, 162, 179, .74)` | `#767d8a` | `static/css/anime-redesign.css:1982` | `body.anime-detail-body.anime-v2 .detail-back-to-top` | 1 | Ganti → `--v2-muted` / `color-mix(--v2-muted)` |

### `static/css/core.css` (111 pemakaian)

| Nilai Asli | Hex Efektif | Contoh `file:baris` | Konteks / Selector | Jumlah | Rekomendasi Token |
| --- | --- | --- | --- | ---: | --- |
| `#ffffff` | `#ffffff` | `static/css/core.css:703, static/css/core.css:825, static/css/core.css:977 (+9)` | `.mal-scrobble-badge` | 12 | Ganti → `--v2-ink` |
| `rgba(255, 255, 255, 0.14)` | `#353535` | `static/css/core.css:232, static/css/core.css:556, static/css/core.css:671 (+5)` | `html.v2-curtain-enter .v2-cinema-curtain::before` | 8 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.08)` | `#272727` | `static/css/core.css:976, static/css/core.css:983, static/css/core.css:1134 (+3)` | `.metadata-match-close:hover` | 6 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.12)` | `#303030` | `static/css/core.css:378, static/css/core.css:674, static/css/core.css:1304 (+2)` | `:root` | 5 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.10)` | `#2c2c2c` | `static/css/core.css:568, static/css/core.css:591, static/css/core.css:1043 (+1)` | `.toast` | 4 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `#fff` | `#ffffff` | `static/css/core.css:592, static/css/core.css:675, static/css/core.css:731` | `.toast-action-btn` | 3 | Ganti → `--v2-ink` |
| `rgba(255, 255, 255, 0.055)` | `#212121` | `static/css/core.css:1045, static/css/core.css:1305, static/css/core.css:1537` | `.metadata-search-row button` | 3 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.04)` | `#1d1d1d` | `static/css/core.css:1135, static/css/core.css:1391, static/css/core.css:1586` | `.metadata-result-poster` | 3 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.16)` | `#3a3a3a` | `static/css/core.css:507, static/css/core.css:589` | `::-webkit-scrollbar-thumb` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, 0.68)` | `#060606` | `static/css/core.css:567, static/css/core.css:673` | `.toast` | 2 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `#6ee7b7` | `#6ee7b7` | `static/css/core.css:740, static/css/core.css:779` | `.mal-scrobble-status-pill` | 2 | Evaluasi → `--v2-*` / `color-mix()` |
| `#10b981` | `#10b981` | `static/css/core.css:753, static/css/core.css:754` | `.mal-scrobble-dot` | 2 | Ganti → `--v2-accent` / `--v2-accent-bright` |
| `#000` | `#000000` | `static/css/core.css:830, static/css/core.css:841` | `.plyr__captions .plyr__caption span` | 2 | Ganti → `--v2-canvas` |
| `rgba(244, 244, 245, 0.56)` | `#919192` | `static/css/core.css:965, static/css/core.css:1273` | `.metadata-match-close` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.07)` | `#242424` | `static/css/core.css:1067, static/css/core.css:1577` | `.metadata-current-match` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.06)` | `#222222` | `static/css/core.css:1113, static/css/core.css:1605` | `.metadata-result-card` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.045)` | `#1f1f1f` | `static/css/core.css:1124, static/css/core.css:1567` | `.metadata-result-card:hover` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.24)` | `#4c4c4c` | `static/css/core.css:1328, static/css/core.css:1501` | `.metadata-auto-match-btn:hover` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.05)` | `#202020` | `static/css/core.css:1429, static/css/core.css:1451` | `.episode-rename-form input` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.30)` | `#5a5a5a` | `static/css/core.css:1576, static/css/core.css:1627` | `.ui-search-input:focus` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, 0.78)` | `#040404` | `static/css/core.css:376` | `:root` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(0, 0, 0, 0.45)` | `#0b0b0b` | `static/css/core.css:377` | `:root` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(255, 255, 255, 0.02)` | `#191919` | `static/css/core.css:503` | `::-webkit-scrollbar-track` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.28)` | `#565656` | `static/css/core.css:512` | `::-webkit-scrollbar-thumb:hover` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(11, 14, 17, 0.92)` | `#0c0e11` | `static/css/core.css:553` | `.toast` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, 0.18)` | `#3e3e3e` | `static/css/core.css:602` | `.toast-action-btn:hover` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(11, 14, 17, 0.90)` | `#0c0f11` | `static/css/core.css:608` | `.plyr .toast` | 1 | Ganti → `--v2-surface` / `--v2-glass-bg` |
| `rgba(11, 14, 17, 0.95)` | `#0b0e11` | `static/css/core.css:668` | `.mal-scrobble-toast` | 1 | Ganti → `--v2-surface` / `--v2-glass-bg` |
| `#2e51a2` | `#2e51a2` | `static/css/core.css:701` | `.mal-scrobble-badge` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `#1c3574` | `#1c3574` | `static/css/core.css:701` | `.mal-scrobble-badge` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, 0.22)` | `#484848` | `static/css/core.css:702` | `.mal-scrobble-badge` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(46, 81, 162, 0.42)` | `#1f2e50` | `static/css/core.css:710` | `.mal-scrobble-badge` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(16, 185, 129, 0.16)` | `#132e25` | `static/css/core.css:738` | `.mal-scrobble-status-pill` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(16, 185, 129, 0.34)` | `#134c39` | `static/css/core.css:739` | `.mal-scrobble-status-pill` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(244, 244, 245, 0.94)` | `#e7e7e7` | `static/css/core.css:766` | `.mal-scrobble-title` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(16, 185, 129, 0.14)` | `#132b23` | `static/css/core.css:777` | `.mal-scrobble-check` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(16, 185, 129, 0.30)` | `#134635` | `static/css/core.css:778` | `.mal-scrobble-check` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(0, 0, 0, 0.85)` | `#030303` | `static/css/core.css:833` | `.plyr__captions .plyr__caption span` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(0, 0, 0, 0.80)` | `#040404` | `static/css/core.css:834` | `.plyr__captions .plyr__caption span` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(0, 0, 0, 0.8)` | `#040404` | `static/css/core.css:842` | `.plyr__captions .plyr__caption span` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `white` | `#ffffff` | `static/css/core.css:848` | `video::cue` | 1 | Ganti → `--v2-ink` |
| `black` | `#000000` | `static/css/core.css:849` | `video::cue` | 1 | Ganti → `--v2-canvas` |
| `rgba(244, 244, 245, 0.24)` | `#4a4a4a` | `static/css/core.css:945` | `.metadata-match-slash` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.44)` | `#777777` | `static/css/core.css:999` | `.metadata-search-icon` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.34)` | `#606061` | `static/css/core.css:1032` | `.metadata-search-row input::placeholder` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.84)` | `#d0d0d1` | `static/css/core.css:1046` | `.metadata-search-row button` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.15)` | `#373737` | `static/css/core.css:1103` | `.metadata-search-results` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, 0.40)` | `#0c0c0c` | `static/css/core.css:1138` | `.metadata-result-poster` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(244, 244, 245, 0.50)` | `#848484` | `static/css/core.css:1189` | `.metadata-result-facts span` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.26)` | `#4e4e4e` | `static/css/core.css:1199` | `.metadata-result-facts span::after` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.015)` | `#181818` | `static/css/core.css:1254` | `.metadata-match-footer` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `#fca5a5` | `#fca5a5` | `static/css/core.css:1269` | `.metadata-match-status[data-kind="error"]` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(244, 244, 245, 0.38)` | `#69696a` | `static/css/core.css:1291` | `.metadata-match-hints` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.68)` | `#acacad` | `static/css/core.css:1306` | `.metadata-match-hints kbd` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.72)` | `#b5b5b6` | `static/css/core.css:1318` | `.metadata-auto-match-btn` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.34)` | `#646464` | `static/css/core.css:1436` | `.episode-rename-form input:focus` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.82)` | `#cccccc` | `static/css/core.css:1452` | `.episode-rename-actions button` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(152, 162, 179, 0.68)` | `#6e7580` | `static/css/core.css:1468` | `.episode-rename-form small` | 1 | Ganti → `--v2-muted` / `color-mix(--v2-muted)` |
| `#04130c` | `#04130c` | `static/css/core.css:1532` | `.ui-btn-primary:hover` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, 0.11)` | `#2e2e2e` | `static/css/core.css:1543` | `.ui-btn-secondary:hover` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.26)` | `#515151` | `static/css/core.css:1544` | `.ui-btn-secondary:hover` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.13)` | `#333333` | `static/css/core.css:1609` | `.ui-filter-chip.active` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, 0.56)` | `#090909` | `static/css/core.css:1690` | `.v2-flow-btn:focus-visible:not(:disabled)` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |

### `static/css/schedule-redesign.css` (103 pemakaian)

| Nilai Asli | Hex Efektif | Contoh `file:baris` | Konteks / Selector | Jumlah | Rekomendasi Token |
| --- | --- | --- | --- | ---: | --- |
| `#ffffff` | `#ffffff` | `static/css/schedule-redesign.css:102, static/css/schedule-redesign.css:128, static/css/schedule-redesign.css:285 (+9)` | `.sch-title` | 12 | Ganti → `--v2-ink` |
| `#60a5fa` | `#60a5fa` | `static/css/schedule-redesign.css:235, static/css/schedule-redesign.css:311, static/css/schedule-redesign.css:358 (+8)` | `.sch-spotlight-badge` | 11 | Ganti → `--v2-accent` / `--v2-accent-bright` |
| `rgba(244, 244, 245, 0.50)` | `#848484` | `static/css/schedule-redesign.css:142, static/css/schedule-redesign.css:354, static/css/schedule-redesign.css:428 (+5)` | `.sch-clock-meta` | 8 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `#f4f4f5` | `#f4f4f5` | `static/css/schedule-redesign.css:822, static/css/schedule-redesign.css:841, static/css/schedule-redesign.css:878 (+3)` | `.sch-row:hover .sch-row-title` | 6 | Ganti → `--v2-ink` |
| `#98a2b3` | `#98a2b3` | `static/css/schedule-redesign.css:833, static/css/schedule-redesign.css:841, static/css/schedule-redesign.css:878 (+2)` | `.sch-row-meta` | 5 | Ganti → `--v2-muted` |
| `#4ade80` | `#4ade80` | `static/css/schedule-redesign.css:240, static/css/schedule-redesign.css:249, static/css/schedule-redesign.css:747 (+1)` | `.sch-spotlight.is-live .sch-spotlight-badge` | 4 | Evaluasi → `--v2-*` / `color-mix()` |
| `#3b82f6` | `#3b82f6` | `static/css/schedule-redesign.css:389, static/css/schedule-redesign.css:697, static/css/schedule-redesign.css:698` | `.sch-day-index-item::before` | 3 | Ganti → `--v2-accent` / `--v2-accent-bright` |
| `rgba(255, 255, 255, 0.06)` | `#222222` | `static/css/schedule-redesign.css:118, static/css/schedule-redesign.css:119` | `.sch-studio-clock` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.36)` | `#656565` | `static/css/schedule-redesign.css:132, static/css/schedule-redesign.css:520` | `.sch-clock-sec` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.1)` | `#2c2c2c` | `static/css/schedule-redesign.css:161, static/css/schedule-redesign.css:797` | `.sch-spotlight` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.08)` | `#272727` | `static/css/schedule-redesign.css:164, static/css/schedule-redesign.css:348` | `.sch-spotlight` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.12)` | `#303030` | `static/css/schedule-redesign.css:230, static/css/schedule-redesign.css:1170` | `.sch-spotlight-badge` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.86)` | `#d5d5d6` | `static/css/schedule-redesign.css:268, static/css/schedule-redesign.css:301` | `.sch-spotlight-countdown` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.035)` | `#1c1c1c` | `static/css/schedule-redesign.css:321, static/css/schedule-redesign.css:560` | `.sch-scope-switch` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.56)` | `#919192` | `static/css/schedule-redesign.css:335, static/css/schedule-redesign.css:647` | `.sch-scope-btn` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.58)` | `#969696` | `static/css/schedule-redesign.css:377, static/css/schedule-redesign.css:742` | `.sch-day-index-item` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.055)` | `#212121` | `static/css/schedule-redesign.css:400, static/css/schedule-redesign.css:657` | `.sch-day-index-item.is-active` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.04)` | `#1d1d1d` | `static/css/schedule-redesign.css:492, static/css/schedule-redesign.css:1121` | `.sch-search-field` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.085)` | `#282828` | `static/css/schedule-redesign.css:493, static/css/schedule-redesign.css:572` | `.sch-search-field` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(59, 130, 246, 0.42)` | `#244273` | `static/css/schedule-redesign.css:499, static/css/schedule-redesign.css:897` | `.sch-search-field:focus-within` | 2 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(244, 244, 245, 0.46)` | `#7b7b7c` | `static/css/schedule-redesign.css:527, static/css/schedule-redesign.css:663` | `.sch-search-clear` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.24)` | `#4a4a4a` | `static/css/schedule-redesign.css:51` | `.sch-dot` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.5)` | `#848484` | `static/css/schedule-redesign.css:108` | `.sch-subinfo` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `#0a0d11` | `#0a0d11` | `static/css/schedule-redesign.css:160` | `.sch-spotlight` | 1 | Ganti → `--v2-surface` / `--v2-glass-bg` |
| `rgba(0, 0, 0, 0.6)` | `#080808` | `static/css/schedule-redesign.css:163` | `.sch-spotlight` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(59, 130, 246, 0.45)` | `#26467a` | `static/css/schedule-redesign.css:177` | `a.sch-spotlight[href]:hover` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(8, 10, 14, 0.68)` | `#0c0d10` | `static/css/schedule-redesign.css:227` | `.sch-spotlight-badge` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(74, 222, 128, 0.3)` | `#245134` | `static/css/schedule-redesign.css:241` | `.sch-spotlight.is-live .sch-spotlight-badge` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(74, 222, 128, 0.85)` | `#42c070` | `static/css/schedule-redesign.css:250` | `.sch-spotlight.is-live .sch-spotlight-badge::before` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(8, 10, 14, 0.62)` | `#0d0e10` | `static/css/schedule-redesign.css:262` | `.sch-spotlight-countdown` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(0, 0, 0, 0.55)` | `#090909` | `static/css/schedule-redesign.css:286` | `.sch-spotlight-title` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(255, 255, 255, 0.075)` | `#262626` | `static/css/schedule-redesign.css:322` | `.sch-scope-switch` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.09)` | `#292929` | `static/css/schedule-redesign.css:345` | `.sch-scope-btn.active` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.038)` | `#1d1d1d` | `static/css/schedule-redesign.css:395` | `.sch-day-index-item:hover` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.065)` | `#232323` | `static/css/schedule-redesign.css:498` | `.sch-search-field:focus-within` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.42)` | `#727272` | `static/css/schedule-redesign.css:503` | `.sch-search-icon` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.095)` | `#2a2a2a` | `static/css/schedule-redesign.css:559` | `.sch-ghost-btn` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.78)` | `#c3c3c4` | `static/css/schedule-redesign.css:561` | `.sch-ghost-btn` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.2)` | `#434343` | `static/css/schedule-redesign.css:573` | `.sch-ghost-btn:hover` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(59, 130, 246, 0.14)` | `#192334` | `static/css/schedule-redesign.css:578` | `.sch-ghost-btn[aria-pressed="true"]` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(59, 130, 246, 0.4)` | `#24406e` | `static/css/schedule-redesign.css:579` | `.sch-ghost-btn[aria-pressed="true"]` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, 0.026)` | `#1a1a1a` | `static/css/schedule-redesign.css:646` | `.sch-earlier-strip` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.94)` | `#e7e7e7` | `static/css/schedule-redesign.css:814` | `.sch-row-title` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.34)` | `#606061` | `static/css/schedule-redesign.css:927` | `.sch-row-arrow-slot` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.54)` | `#8d8d8e` | `static/css/schedule-redesign.css:954` | `.sch-empty-state` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.10)` | `#2c2c2c` | `static/css/schedule-redesign.css:1118` | `.sch-preview-card` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, 0.85)` | `#030303` | `static/css/schedule-redesign.css:1120` | `.sch-preview-card` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |

### `static/css/topbar.css` (85 pemakaian)

| Nilai Asli | Hex Efektif | Contoh `file:baris` | Konteks / Selector | Jumlah | Rekomendasi Token |
| --- | --- | --- | --- | ---: | --- |
| `#ffffff` | `#ffffff` | `static/css/topbar.css:98, static/css/topbar.css:164, static/css/topbar.css:171 (+5)` | `#anibaseTopbar .home-brand-word b` | 8 | Ganti → `--v2-ink` |
| `rgba(255, 255, 255, .1)` | `#2c2c2c` | `static/css/topbar.css:162, static/css/topbar.css:163, static/css/topbar.css:181 (+3)` | `#anibaseTopbar .home-micro-btn:hover` | 6 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, .08)` | `#272727` | `static/css/topbar.css:442, static/css/topbar.css:532, static/css/topbar.css:609 (+3)` | `#anibaseTopbar .notification-panel-bar` | 6 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `#000` | `#000000` | `static/css/topbar.css:560, static/css/topbar.css:560, static/css/topbar.css:561 (+1)` | `#anibaseTopbar .notification-list` | 4 | Ganti → `--v2-canvas` |
| `rgba(255, 255, 255, .11)` | `#2e2e2e` | `static/css/topbar.css:60, static/css/topbar.css:122, static/css/topbar.css:422` | `#anibaseTopbar .home-micro-brand` | 3 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `#4ade80` | `#4ade80` | `static/css/topbar.css:307, static/css/topbar.css:344, static/css/topbar.css:358` | `#anibaseTopbar .topbar-dl-check` | 3 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, .13)` | `#333333` | `static/css/topbar.css:54, static/css/topbar.css:169` | `#anibaseTopbar .home-micro-brand` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(9, 11, 13, .76)` | `#0c0d0f` | `static/css/topbar.css:55, static/css/topbar.css:123` | `#anibaseTopbar .home-micro-brand` | 2 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(0, 0, 0, .58)` | `#080808` | `static/css/topbar.css:59, static/css/topbar.css:127` | `#anibaseTopbar .home-micro-brand` | 2 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(244, 244, 245, .84)` | `#d0d0d1` | `static/css/topbar.css:93, static/css/topbar.css:148` | `#anibaseTopbar .home-brand-word` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, .12)` | `#303030` | `static/css/topbar.css:170, static/css/topbar.css:428` | `#anibaseTopbar .home-micro-link[aria-current="page"]` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, .52)` | `#888889` | `static/css/topbar.css:183, static/css/topbar.css:466` | `#anibaseTopbar .home-micro-btn kbd` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, .82)` | `#cccccc` | `static/css/topbar.css:216, static/css/topbar.css:688` | `#anibaseTopbar .home-micro-icon` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `#3b82f6` | `#3b82f6` | `static/css/topbar.css:293, static/css/topbar.css:323` | `#anibaseTopbar .topbar-dl-ring-arc` | 2 | Ganti → `--v2-accent` / `--v2-accent-bright` |
| `rgba(255, 255, 255, .055)` | `#212121` | `static/css/topbar.css:573, static/css/topbar.css:741` | `#anibaseTopbar .ongoing-notif-item` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, .04)` | `#1d1d1d` | `static/css/topbar.css:584, static/css/topbar.css:755` | `#anibaseTopbar .ongoing-notif-item:hover` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `#0a0d0f` | `#0a0d0f` | `static/css/topbar.css:610, static/css/topbar.css:764` | `#anibaseTopbar .ongoing-notif-thumb` | 2 | Ganti → `--v2-surface` / `--v2-glass-bg` |
| `rgba(0, 0, 0, .38)` | `#0c0c0c` | `static/css/topbar.css:612, static/css/topbar.css:765` | `#anibaseTopbar .ongoing-notif-thumb` | 2 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(244, 244, 245, .94)` | `#e7e7e7` | `static/css/topbar.css:624, static/css/topbar.css:777` | `#anibaseTopbar .ongoing-notif-title` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, .48)` | `#808080` | `static/css/topbar.css:641, static/css/topbar.css:787` | `#anibaseTopbar .ongoing-notif-meta` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, .44)` | `#777777` | `static/css/topbar.css:707, static/css/topbar.css:855` | `#anibaseTopbar .ongoing-notif-saved` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, .24)` | `#4c4c4c` | `static/css/topbar.css:68` | `#anibaseTopbar .home-micro-brand:hover` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(13, 16, 19, .86)` | `#0e1113` | `static/css/topbar.css:69` | `#anibaseTopbar .home-micro-brand:hover` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, .09)` | `#292929` | `static/css/topbar.css:128` | `#anibaseTopbar .home-micro-pill::before` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, .05)` | `#202020` | `static/css/topbar.css:182` | `#anibaseTopbar .home-micro-btn kbd` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, .14)` | `#353535` | `static/css/topbar.css:195` | `#anibaseTopbar .home-micro-sep` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `#090b0d` | `#090b0d` | `static/css/topbar.css:245` | `#anibaseTopbar .home-micro-notif-badge` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `#04101c` | `#04101c` | `static/css/topbar.css:247` | `#anibaseTopbar .home-micro-notif-badge` | 1 | Ganti → `--v2-ink-dark` |
| `rgba(255, 255, 255, 0.14)` | `#353535` | `static/css/topbar.css:287` | `#anibaseTopbar .topbar-dl-ring-track` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `#60a5fa` | `#60a5fa` | `static/css/topbar.css:322` | `#anibaseTopbar .home-micro-icon[data-samehadaku-trig` | 1 | Ganti → `--v2-accent` / `--v2-accent-bright` |
| `rgba(74, 222, 128, 0.12)` | `#1a2c21` | `static/css/topbar.css:345` | `#anibaseTopbar .home-micro-icon[data-samehadaku-trig` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, .22)` | `#484848` | `static/css/topbar.css:386` | `#anibaseTopbar .home-micro-avatar` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, .78)` | `#040404` | `static/css/topbar.css:426` | `#anibaseTopbar .notification-panel` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(0, 0, 0, .45)` | `#0b0b0b` | `static/css/topbar.css:427` | `#anibaseTopbar .notification-panel` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(244, 244, 245, .86)` | `#d5d5d6` | `static/css/topbar.css:491` | `#anibaseTopbar .notif-tab-btn:hover` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, .50)` | `#848484` | `static/css/topbar.css:523` | `#anibaseTopbar .notif-refresh-icon-btn` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, .15)` | `#373737` | `static/css/topbar.css:559` | `#anibaseTopbar .notification-list` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, .03)` | `#1b1b1b` | `static/css/topbar.css:592` | `#anibaseTopbar .ongoing-notif-item.unread:hover` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, .32)` | `#5c5c5c` | `static/css/topbar.css:657` | `#anibaseTopbar .ongoing-notif-sep` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, .10)` | `#2c2c2c` | `static/css/topbar.css:685` | `#anibaseTopbar .ongoing-notif-btn-dl` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, .045)` | `#1f1f1f` | `static/css/topbar.css:687` | `#anibaseTopbar .ongoing-notif-btn-dl` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, .42)` | `#727272` | `static/css/topbar.css:717` | `#anibaseTopbar .ongoing-notif-btn-dismiss` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, .56)` | `#919192` | `static/css/topbar.css:810` | `#anibaseTopbar .notification-item-countdown` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, .46)` | `#7b7b7c` | `static/css/topbar.css:836` | `#anibaseTopbar .notification-empty` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, .015)` | `#181818` | `static/css/topbar.css:850` | `#anibaseTopbar .notification-panel-footer` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, .68)` | `#acacad` | `static/css/topbar.css:866` | `#anibaseTopbar .notif-footer-action` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |

### `static/css/about.css` (84 pemakaian)

| Nilai Asli | Hex Efektif | Contoh `file:baris` | Konteks / Selector | Jumlah | Rekomendasi Token |
| --- | --- | --- | --- | ---: | --- |
| `#ffffff` | `#ffffff` | `static/css/about.css:107, static/css/about.css:163, static/css/about.css:213 (+12)` | `.about-closing h2` | 15 | Ganti → `--v2-ink` |
| `rgba(255, 255, 255, 0.08)` | `#272727` | `static/css/about.css:63, static/css/about.css:201, static/css/about.css:333 (+5)` | `.about-hero` | 8 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `#080b12` | `#080b12` | `static/css/about.css:170, static/css/about.css:178, static/css/about.css:317 (+2)` | `.about-button--primary` | 5 | Ganti → `--v2-canvas` |
| `#080c15` | `#080c15` | `static/css/about.css:197, static/css/about.css:335, static/css/about.css:341 (+1)` | `.about-preview-frame` | 4 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, 0.09)` | `#292929` | `static/css/about.css:161, static/css/about.css:265, static/css/about.css:580` | `.about-button:hover` | 3 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `#0b101d` | `#0b101d` | `static/css/about.css:279, static/css/about.css:336, static/css/about.css:342` | `.about-preview-hero` | 3 | Evaluasi → `--v2-*` / `color-mix()` |
| `#f8fafc` | `#f8fafc` | `static/css/about.css:16, static/css/about.css:29` | `body.about-body` | 2 | Ganti → `--v2-ink` |
| `rgba(255, 255, 255, 0.1)` | `#2c2c2c` | `static/css/about.css:226, static/css/about.css:718` | `.about-preview-bar` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(10, 14, 24, 0.94)` | `#0b0e18` | `static/css/about.css:349, static/css/about.css:911` | `.about-preview-float` | 2 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, 0.045)` | `#1f1f1f` | `static/css/about.css:579, static/css/about.css:785` | `.about-step-tag` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(6, 8, 13, 0.72)` | `#0a0b0f` | `static/css/about.css:710, static/css/about.css:753` | `.about-progress-demo` | 2 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(226, 232, 240, 0.88)` | `#c9cfd6` | `static/css/about.css:787, static/css/about.css:843` | `.about-chip-list li` | 2 | Evaluasi → `--v2-*` / `color-mix()` |
| `#06080d` | `#06080d` | `static/css/about.css:15` | `body.about-body` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(56, 189, 248, 0.08)` | `#172226` | `static/css/about.css:39` | `.about-ambient` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(15, 21, 36, 0.82)` | `#101521` | `static/css/about.css:151` | `.about-button` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `#f1f5f9` | `#f1f5f9` | `static/css/about.css:153` | `.about-button` | 1 | Ganti → `--v2-ink` |
| `rgba(255, 255, 255, 0.13)` | `#333333` | `static/css/about.css:198` | `.about-preview-frame` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, 0.62)` | `#080808` | `static/css/about.css:200` | `.about-preview-frame` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(10, 14, 24, 0.88)` | `#0b0f18` | `static/css/about.css:225` | `.about-preview-bar` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(148, 163, 184, 0.82)` | `#7d899a` | `static/css/about.css:250` | `.about-preview-nav span` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, 0.06)` | `#222222` | `static/css/about.css:264` | `.about-preview-search` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.07)` | `#242424` | `static/css/about.css:275` | `.about-preview-hero` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(6, 8, 13, 0.96)` | `#07080d` | `static/css/about.css:277` | `.about-preview-hero` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(6, 8, 13, 0.68)` | `#0a0c0f` | `static/css/about.css:277` | `.about-preview-hero` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(6, 8, 13, 0.2)` | `#111213` | `static/css/about.css:277` | `.about-preview-hero` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `#070b14` | `#070b14` | `static/css/about.css:279` | `.about-preview-hero` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(203, 213, 225, 0.8)` | `#a6aeb8` | `static/css/about.css:304` | `.about-preview-copy > span` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `#0f172a` | `#0f172a` | `static/css/about.css:336` | `.about-preview-row i` | 1 | Ganti → `--v2-surface` / `--v2-glass-bg` |
| `#131c31` | `#131c31` | `static/css/about.css:342` | `.about-preview-row i:nth-child(2n)` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(0, 0, 0, 0.56)` | `#090909` | `static/css/about.css:350` | `.about-preview-float` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(255, 255, 255, 0.12)` | `#303030` | `static/css/about.css:384` | `.about-preview-float--progress i` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(10, 14, 24, 0.82)` | `#0c0f17` | `static/css/about.css:447` | `.about-principles article` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(203, 213, 225, 0.84)` | `#aeb6c0` | `static/css/about.css:581` | `.about-step-tag` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(13, 19, 33, 0.94)` | `#0d1320` | `static/css/about.css:618` | `.about-bento-card` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(9, 13, 23, 0.96)` | `#090d17` | `static/css/about.css:618` | `.about-bento-card` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(0, 0, 0, 0.34)` | `#0d0d0d` | `static/css/about.css:621` | `.about-bento-card` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(255, 255, 255, 0.05)` | `#202020` | `static/css/about.css:622` | `.about-bento-card` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.7)` | `#b8b8b8` | `static/css/about.css:633` | `.about-bento-card::before` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, 0.44)` | `#0b0b0b` | `static/css/about.css:641` | `.about-bento-card:hover` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(148, 163, 184, 0.8)` | `#7a8697` | `static/css/about.css:755` | `.about-schedule-demo i` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, 0.085)` | `#282828` | `static/css/about.css:786` | `.about-chip-list li` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(13, 19, 33, 0.95)` | `#0d1320` | `static/css/about.css:812` | `.about-local` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(9, 13, 23, 0.97)` | `#090d17` | `static/css/about.css:812` | `.about-local` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, 0.11)` | `#2e2e2e` | `static/css/about.css:813` | `.about-local` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, 0.48)` | `#0a0a0a` | `static/css/about.css:814` | `.about-local` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(0, 0, 0, 0.4)` | `#0c0c0c` | `static/css/about.css:914` | `.about-node` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |

### `static/css/home.css` (82 pemakaian)

| Nilai Asli | Hex Efektif | Contoh `file:baris` | Konteks / Selector | Jumlah | Rekomendasi Token |
| --- | --- | --- | --- | ---: | --- |
| `rgba(255, 255, 255, .1)` | `#2c2c2c` | `static/css/home.css:687, static/css/home.css:729, static/css/home.css:786 (+5)` | `.home-page .home-dock-seg-indicator` | 8 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, .12)` | `#303030` | `static/css/home.css:488, static/css/home.css:498, static/css/home.css:685 (+3)` | `.home-page .home-spotlight-pagination` | 6 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, .08)` | `#272727` | `static/css/home.css:437, static/css/home.css:659, static/css/home.css:996 (+2)` | `.home-page .home-secondary-action:hover` | 5 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, .75)` | `#050505` | `static/css/home.css:289, static/css/home.css:338, static/css/home.css:1243 (+1)` | `.home-page .home-feature-label` | 4 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(244, 244, 245, .82)` | `#cccccc` | `static/css/home.css:858, static/css/home.css:1035, static/css/home.css:1933 (+1)` | `.home-page .home-dock-icon-btn` | 4 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, .14)` | `#353535` | `static/css/home.css:1397, static/css/home.css:1859, static/css/home.css:1864 (+1)` | `.home-page .scatter-ep-progress` | 4 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, .55)` | `#090909` | `static/css/home.css:323, static/css/home.css:1370, static/css/home.css:1790` | `.home-page .parallax__empty-copy h1` | 3 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(255, 255, 255, .15)` | `#373737` | `static/css/home.css:686, static/css/home.css:727, static/css/home.css:784` | `.home-page .home-dock-seg-indicator` | 3 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, .72)` | `#060606` | `static/css/home.css:384, static/css/home.css:524` | `.home-page .home-primary-action` | 2 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(255, 255, 255, .06)` | `#222222` | `static/css/home.css:490, static/css/home.css:1965` | `.home-page .home-spotlight-pagination` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, .18)` | `#3e3e3e` | `static/css/home.css:532, static/css/home.css:2036` | `.home-page .home-spotlight-pagination .dot::after` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, .82)` | `#040404` | `static/css/home.css:658, static/css/home.css:1964` | `.home-page .home-dock::before` | 2 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(255, 255, 255, .04)` | `#1d1d1d` | `static/css/home.css:675, static/css/home.css:967` | `.home-page .home-dock-segment` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, .42)` | `#0c0c0c` | `static/css/home.css:794, static/css/home.css:1612` | `.home-page .home-dock-btn--accent` | 2 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(226, 232, 240, .82)` | `#bdc2c8` | `static/css/home.css:1313, static/css/home.css:1640` | `.home-page .scatter-poster-badge[data-status-kind="n` | 2 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(0, 0, 0, .6)` | `#080808` | `static/css/home.css:1384, static/css/home.css:1810` | `.home-page .scatter-poster-title` | 2 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(244, 244, 245, .86)` | `#d5d5d6` | `static/css/home.css:1686, static/css/home.css:1917` | `.home-page #animeCollectionGrid .anime-airing-countd` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, .025)` | `#1a1a1a` | `static/css/home.css:185` | `.home-page .parallax__index-mark` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, .065)` | `#232323` | `static/css/home.css:186` | `.home-page .parallax__index-mark` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, .88)` | `#d9d9da` | `static/css/home.css:288` | `.home-page .home-feature-label` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, .32)` | `#5c5c5c` | `static/css/home.css:307` | `.home-page .home-feature-label .home-feature-slash` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, .2)` | `#434343` | `static/css/home.css:423` | `.home-page .home-secondary-action` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, .44)` | `#7b7b7b` | `static/css/home.css:436` | `.home-page .home-secondary-action:hover` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, .68)` | `#060606` | `static/css/home.css:490` | `.home-page .home-spotlight-pagination` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(255, 255, 255, .32)` | `#5f5f5f` | `static/css/home.css:518` | `.home-page .home-spotlight-pagination .dot:hover` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, .36)` | `#696969` | `static/css/home.css:523` | `.home-page .home-spotlight-pagination .dot.active` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, .66)` | `#a8a8a9` | `static/css/home.css:711` | `.home-page .home-dock-seg-btn` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, .11)` | `#2e2e2e` | `static/css/home.css:741` | `.home-page .home-dock-sep` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, .84)` | `#d0d0d1` | `static/css/home.css:766` | `.home-page .home-dock-btn` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, .07)` | `#242424` | `static/css/home.css:778` | `.home-page .home-dock-btn:hover` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(152, 162, 179, .86)` | `#868e9d` | `static/css/home.css:949` | `.home-page .home-dock-pop-label` | 1 | Ganti → `--v2-muted` / `color-mix(--v2-muted)` |
| `rgba(244, 244, 245, .8)` | `#c7c7c8` | `static/css/home.css:968` | `.home-page .home-dock-chip` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(12, 12, 14, .95)` | `#0c0c0e` | `static/css/home.css:1065` | `.home-page .home-dock-toast` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(0, 0, 0, .92)` | `#020202` | `static/css/home.css:1234` | `.home-page .scatter-poster-frame` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(0, 0, 0, .96)` | `#010101` | `static/css/home.css:1239` | `.home-page .scatter-poster-card[data-depth="fg"] .sc` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(0, 0, 0, .65)` | `#070707` | `static/css/home.css:1239` | `.home-page .scatter-poster-card[data-depth="fg"] .sc` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(0, 0, 0, .86)` | `#030303` | `static/css/home.css:1538` | `.home-page #animeCollectionGrid .card` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(0, 0, 0, .78)` | `#040404` | `static/css/home.css:1554` | `.home-page #animeCollectionGrid .card:focus-within` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(244, 244, 245, .42)` | `#727272` | `static/css/home.css:1798` | `.home-page .index-collection-section > #animeCollect` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, .64)` | `#a3a3a4` | `static/css/home.css:1828` | `.home-page .index-collection-section > #animeCollect` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, .72)` | `#b5b5b6` | `static/css/home.css:1839` | `.home-page .index-collection-section > #animeCollect` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, .09)` | `#292929` | `static/css/home.css:1960` | `.home-page .home-resume-card` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(20, 24, 28, .84)` | `#14171b` | `static/css/home.css:1975` | `.home-page .home-resume-card:hover` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(9, 11, 13, .82)` | `#0b0d0e` | `static/css/home.css:2105` | `.home-page .home-resume-remove` | 1 | Evaluasi → `--v2-*` / `color-mix()` |

### `static/css/spotlight.css` (51 pemakaian)

| Nilai Asli | Hex Efektif | Contoh `file:baris` | Konteks / Selector | Jumlah | Rekomendasi Token |
| --- | --- | --- | --- | ---: | --- |
| `rgba(255, 255, 255, 0.12)` | `#303030` | `static/css/spotlight.css:48, static/css/spotlight.css:459, static/css/spotlight.css:509 (+1)` | `.spotlight-modal` | 4 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.08)` | `#272727` | `static/css/spotlight.css:64, static/css/spotlight.css:138, static/css/spotlight.css:264 (+1)` | `.spotlight-header` | 4 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `#000` | `#000000` | `static/css/spotlight.css:152, static/css/spotlight.css:152, static/css/spotlight.css:153 (+1)` | `.spotlight-results` | 4 | Ganti → `--v2-canvas` |
| `#ffffff` | `#ffffff` | `static/css/spotlight.css:96, static/css/spotlight.css:139, static/css/spotlight.css:329` | `.spotlight-input` | 3 | Ganti → `--v2-ink` |
| `rgba(255, 255, 255, 0.04)` | `#1d1d1d` | `static/css/spotlight.css:242, static/css/spotlight.css:246, static/css/spotlight.css:263` | `.spotlight-item:hover` | 3 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.72)` | `#b5b5b6` | `static/css/spotlight.css:280, static/css/spotlight.css:350, static/css/spotlight.css:374` | `.spotlight-action-icon` | 3 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.44)` | `#777777` | `static/css/spotlight.css:78, static/css/spotlight.css:384` | `.spotlight-search-icon` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.40)` | `#6e6e6e` | `static/css/spotlight.css:201, static/css/spotlight.css:480` | `.spotlight-section-count` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.11)` | `#2e2e2e` | `static/css/spotlight.css:41` | `.spotlight-modal` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, 0.78)` | `#040404` | `static/css/spotlight.css:46` | `.spotlight-modal` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(0, 0, 0, 0.45)` | `#0b0b0b` | `static/css/spotlight.css:47` | `.spotlight-modal` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(255, 255, 255, 0.14)` | `#353535` | `static/css/spotlight.css:71` | `.spotlight-header:focus-within` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.34)` | `#606061` | `static/css/spotlight.css:111` | `.spotlight-input::placeholder` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.50)` | `#848484` | `static/css/spotlight.css:128` | `.spotlight-clear-btn` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.15)` | `#373737` | `static/css/spotlight.css:151` | `.spotlight-results` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.16)` | `#3a3a3a` | `static/css/spotlight.css:161` | `.spotlight-results::-webkit-scrollbar-thumb` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.28)` | `#565656` | `static/css/spotlight.css:166` | `.spotlight-results::-webkit-scrollbar-thumb:hover` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.07)` | `#242424` | `static/css/spotlight.css:171` | `.spotlight-section` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.05)` | `#202020` | `static/css/spotlight.css:212` | `.spotlight-item` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, 0.42)` | `#0c0c0c` | `static/css/spotlight.css:266` | `.spotlight-item-poster` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `#0c1014` | `#0c1014` | `static/css/spotlight.css:271` | `.spotlight-item-poster.is-broken` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(244,244,245,0.24)` | `#4a4a4a` | `static/css/spotlight.css:271` | `.spotlight-item-poster.is-broken` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.045)` | `#1f1f1f` | `static/css/spotlight.css:278` | `.spotlight-action-icon` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.09)` | `#292929` | `static/css/spotlight.css:279` | `.spotlight-action-icon` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.92)` | `#e2e2e3` | `static/css/spotlight.css:321` | `.spotlight-item-title` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.36)` | `#656565` | `static/css/spotlight.css:359` | `.spotlight-meta-status::before` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.78)` | `#c3c3c4` | `static/css/spotlight.css:417` | `.spotlight-item-score` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `#f59e0b` | `#f59e0b` | `static/css/spotlight.css:422` | `.spotlight-item-score .spotlight-score-star` | 1 | Ganti → `--v2-accent` / `--v2-accent-bright` |
| `rgba(255, 255, 255, 0.015)` | `#181818` | `static/css/spotlight.css:478` | `.spotlight-footer` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.22)` | `#454546` | `static/css/spotlight.css:497` | `.spotlight-hint-sep` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.055)` | `#212121` | `static/css/spotlight.css:510` | `.spotlight-hint kbd` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.68)` | `#acacad` | `static/css/spotlight.css:511` | `.spotlight-hint kbd` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.42)` | `#727272` | `static/css/spotlight.css:519` | `.spotlight-footer-brand` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.06)` | `#222222` | `static/css/spotlight.css:537` | `.search-box-shortcut` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |

### `static/css/global-mini-player.css` (34 pemakaian)

| Nilai Asli | Hex Efektif | Contoh `file:baris` | Konteks / Selector | Jumlah | Rekomendasi Token |
| --- | --- | --- | --- | ---: | --- |
| `#ffffff` | `#ffffff` | `static/css/global-mini-player.css:220, static/css/global-mini-player.css:298, static/css/global-mini-player.css:344 (+1)` | `.global-mini-win-btn:hover` | 4 | Ganti → `--v2-ink` |
| `rgba(255, 255, 255, 0.08)` | `#272727` | `static/css/global-mini-player.css:30, static/css/global-mini-player.css:192, static/css/global-mini-player.css:255` | `.global-mini-player` | 3 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.11)` | `#2e2e2e` | `static/css/global-mini-player.css:189, static/css/global-mini-player.css:219, static/css/global-mini-player.css:252` | `.global-mini-actions` | 3 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.78)` | `#c3c3c4` | `static/css/global-mini-player.css:212, static/css/global-mini-player.css:337, static/css/global-mini-player.css:379` | `.global-mini-win-btn` | 3 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.12)` | `#303030` | `static/css/global-mini-player.css:57, static/css/global-mini-player.css:199` | `.global-mini-player:hover` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, 0.9)` | `#020202` | `static/css/global-mini-player.css:160, static/css/global-mini-player.css:173` | `.global-mini-title` | 2 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `#f4f4f5` | `#f4f4f5` | `static/css/global-mini-player.css:285, static/css/global-mini-player.css:356` | `.global-mini-progress-fill` | 2 | Ganti → `--v2-ink` |
| `rgba(0, 0, 0, 0.78)` | `#040404` | `static/css/global-mini-player.css:28` | `.global-mini-player` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(0, 0, 0, 0.48)` | `#0a0a0a` | `static/css/global-mini-player.css:29` | `.global-mini-player` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(0, 0, 0, 0.86)` | `#030303` | `static/css/global-mini-player.css:55` | `.global-mini-player:hover` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(0, 0, 0, 0.54)` | `#090909` | `static/css/global-mini-player.css:56` | `.global-mini-player:hover` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(0, 0, 0, 0.92)` | `#020202` | `static/css/global-mini-player.css:69` | `.global-mini-player.is-dragging` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(0, 0, 0, 0.42)` | `#0c0c0c` | `static/css/global-mini-player.css:191` | `.global-mini-actions` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(239, 68, 68, 0.24)` | `#492020` | `static/css/global-mini-player.css:224` | `.global-mini-win-btn.global-mini-close-btn:hover` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `#fecaca` | `#fecaca` | `static/css/global-mini-player.css:225` | `.global-mini-win-btn.global-mini-close-btn:hover` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(0, 0, 0, 0.56)` | `#090909` | `static/css/global-mini-player.css:254` | `.global-mini-dock` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(255, 255, 255, 0.2)` | `#434343` | `static/css/global-mini-player.css:264` | `.global-mini-progress-track` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.28)` | `#565656` | `static/css/global-mini-player.css:278` | `.global-mini-progress-track:hover` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, 0.65)` | `#070707` | `static/css/global-mini-player.css:300` | `.global-mini-progress-fill::after` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(255, 255, 255, 0.1)` | `#2c2c2c` | `static/css/global-mini-player.css:343` | `.global-mini-ctrl-btn:hover` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `#090b0f` | `#090b0f` | `static/css/global-mini-player.css:357` | `.global-mini-ctrl-btn.global-mini-play-btn` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(0, 0, 0, 0.4)` | `#0c0c0c` | `static/css/global-mini-player.css:358` | `.global-mini-ctrl-btn.global-mini-play-btn` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |

### `static/css/desktop-titlebar.css` (31 pemakaian)

| Nilai Asli | Hex Efektif | Contoh `file:baris` | Konteks / Selector | Jumlah | Rekomendasi Token |
| --- | --- | --- | --- | ---: | --- |
| `#ffffff` | `#ffffff` | `static/css/desktop-titlebar.css:101, static/css/desktop-titlebar.css:260, static/css/desktop-titlebar.css:269 (+1)` | `.desktop-titlebar-appname b` | 4 | Ganti → `--v2-ink` |
| `#f4f4f5` | `#f4f4f5` | `static/css/desktop-titlebar.css:83, static/css/desktop-titlebar.css:343, static/css/desktop-titlebar.css:390` | `.desktop-titlebar-left` | 3 | Ganti → `--v2-ink` |
| `rgba(0, 0, 0, 0.18)` | `#101010` | `static/css/desktop-titlebar.css:184, static/css/desktop-titlebar.css:189, static/css/desktop-titlebar.css:194` | `.macos-btn.macos-close` | 3 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(244, 244, 245, 0.44)` | `#777777` | `static/css/desktop-titlebar.css:119, static/css/desktop-titlebar.css:362` | `.desktop-titlebar-title` | 2 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.1)` | `#2c2c2c` | `static/css/desktop-titlebar.css:370, static/css/desktop-titlebar.css:389` | `.desktop-splash-spinner` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.06)` | `#222222` | `static/css/desktop-titlebar.css:14` | `.desktop-titlebar` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.72)` | `#b5b5b6` | `static/css/desktop-titlebar.css:94` | `.desktop-titlebar-appname` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `#ff5f56` | `#ff5f56` | `static/css/desktop-titlebar.css:183` | `.macos-btn.macos-close` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `#ffbd2e` | `#ffbd2e` | `static/css/desktop-titlebar.css:188` | `.macos-btn.macos-min` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `#27c93f` | `#27c93f` | `static/css/desktop-titlebar.css:193` | `.macos-btn.macos-max` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(244, 244, 245, 0.54)` | `#8d8d8e` | `static/css/desktop-titlebar.css:246` | `.desktop-control-btn` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.07)` | `#242424` | `static/css/desktop-titlebar.css:259` | `.desktop-control-btn:hover` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.12)` | `#303030` | `static/css/desktop-titlebar.css:264` | `.desktop-control-btn:active` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `#e81123` | `#e81123` | `static/css/desktop-titlebar.css:268` | `.desktop-control-btn.btn-close:hover` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `#bf0f1d` | `#bf0f1d` | `static/css/desktop-titlebar.css:273` | `.desktop-control-btn.btn-close:active` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, 0.035)` | `#1c1c1c` | `static/css/desktop-titlebar.css:341` | `.desktop-splash-logo` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.09)` | `#292929` | `static/css/desktop-titlebar.css:342` | `.desktop-splash-logo` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, 0.65)` | `#070707` | `static/css/desktop-titlebar.css:344` | `.desktop-splash-logo` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(244, 244, 245, 0.78)` | `#c3c3c4` | `static/css/desktop-titlebar.css:350` | `.desktop-splash-appname` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `#3b82f6` | `#3b82f6` | `static/css/desktop-titlebar.css:371` | `.desktop-splash-spinner` | 1 | Ganti → `--v2-accent` / `--v2-accent-bright` |
| `rgba(0, 0, 0, 0.62)` | `#080808` | `static/css/desktop-titlebar.css:399` | `.desktop-zoom-toast` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(255, 255, 255, 0.08)` | `#272727` | `static/css/desktop-titlebar.css:400` | `.desktop-zoom-toast` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |

### `static/css/anime-not-found.css` (26 pemakaian)

| Nilai Asli | Hex Efektif | Contoh `file:baris` | Konteks / Selector | Jumlah | Rekomendasi Token |
| --- | --- | --- | --- | ---: | --- |
| `#f4f4f5` | `#f4f4f5` | `static/css/anime-not-found.css:9, static/css/anime-not-found.css:79, static/css/anime-not-found.css:139 (+1)` | `body.anibase-error-body` | 4 | Ganti → `--v2-ink` |
| `#ffffff` | `#ffffff` | `static/css/anime-not-found.css:63, static/css/anime-not-found.css:145, static/css/anime-not-found.css:146 (+1)` | `.v2-error-title` | 4 | Ganti → `--v2-ink` |
| `rgba(255, 255, 255, 0.09)` | `#292929` | `static/css/anime-not-found.css:28, static/css/anime-not-found.css:78` | `.v2-error-card` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.06)` | `#222222` | `static/css/anime-not-found.css:77, static/css/anime-not-found.css:89` | `.v2-error-desc code` | 2 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0, 0, 0, 0.78)` | `#040404` | `static/css/anime-not-found.css:30` | `.v2-error-card` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(255, 255, 255, 0.07)` | `#242424` | `static/css/anime-not-found.css:31` | `.v2-error-card` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `#60a5fa` | `#60a5fa` | `static/css/anime-not-found.css:45` | `.v2-error-eyebrow` | 1 | Ganti → `--v2-accent` / `--v2-accent-bright` |
| `#3b82f6` | `#3b82f6` | `static/css/anime-not-found.css:53` | `.v2-error-eyebrow::before` | 1 | Ganti → `--v2-accent` / `--v2-accent-bright` |
| `rgba(244, 244, 245, 0.66)` | `#a8a8a9` | `static/css/anime-not-found.css:70` | `.v2-error-desc` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.055)` | `#212121` | `static/css/anime-not-found.css:97` | `.v2-error-hints li` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.58)` | `#969696` | `static/css/anime-not-found.css:100` | `.v2-error-hints li` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(244, 244, 245, 0.42)` | `#727272` | `static/css/anime-not-found.css:111` | `.v2-error-hints svg` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `#09090b` | `#09090b` | `static/css/anime-not-found.css:140` | `.v2-error-btn-primary` | 1 | Ganti → `--v2-ink-dark` |
| `rgba(255, 255, 255, 0.045)` | `#1f1f1f` | `static/css/anime-not-found.css:151` | `.v2-error-btn-secondary` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(244, 244, 245, 0.86)` | `#d5d5d6` | `static/css/anime-not-found.css:152` | `.v2-error-btn-secondary` | 1 | Ganti → `color-mix(in srgb, var(--v2-ink) X%, transparent)` |
| `rgba(255, 255, 255, 0.11)` | `#2e2e2e` | `static/css/anime-not-found.css:153` | `.v2-error-btn-secondary` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.095)` | `#2a2a2a` | `static/css/anime-not-found.css:157` | `.v2-error-btn-secondary:hover` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(255, 255, 255, 0.22)` | `#484848` | `static/css/anime-not-found.css:158` | `.v2-error-btn-secondary:hover` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |

### `tray_ui.py` (26 pemakaian)

| Nilai Asli | Hex Efektif | Contoh `file:baris` | Konteks / Selector | Jumlah | Rekomendasi Token |
| --- | --- | --- | --- | ---: | --- |
| `#141414` | `#141414` | `tray_ui.py:644, tray_ui.py:770` | `background: #141414;` | 2 | Pengecualian (ikon tray / jendela desktop native) |
| `rgba(255, 255, 255, 0.10)` | `#2c2c2c` | `tray_ui.py:645, tray_ui.py:683` | `border: 1px solid rgba(255, 255, 255, 0.10);` | 2 | Pengecualian (ikon tray / jendela desktop native) |
| `#eef3ff` | `#eef3ff` | `tray_ui.py:649, tray_ui.py:771` | `color: #eef3ff;` | 2 | Pengecualian (ikon tray / jendela desktop native) |
| `rgba(255, 255, 255, 0.12)` | `#303030` | `tray_ui.py:663, tray_ui.py:788` | `border: 1px solid rgba(255, 255, 255, 0.12);` | 2 | Pengecualian (ikon tray / jendela desktop native) |
| `#74f2a6` | `#74f2a6` | `tray_ui.py:667, tray_ui.py:784` | `color: #74f2a6;` | 2 | Pengecualian (ikon tray / jendela desktop native) |
| `#20283a` | `#20283a` | `tray_ui.py:681, tray_ui.py:783` | `background: #20283a;` | 2 | Pengecualian (ikon tray / jendela desktop native) |
| `#8fa0c0` | `#8fa0c0` | `tray_ui.py:658` | `color: #8fa0c0;` | 1 | Pengecualian (ikon tray / jendela desktop native) |
| `rgba(255, 255, 255, 0.08)` | `#272727` | `tray_ui.py:662` | `background: rgba(255, 255, 255, 0.08);` | 1 | Pengecualian (ikon tray / jendela desktop native) |
| `#9ba8c7` | `#9ba8c7` | `tray_ui.py:671` | `color: #9ba8c7;` | 1 | Pengecualian (ikon tray / jendela desktop native) |
| `rgba(87, 114, 255, 0.14)` | `#1d2135` | `tray_ui.py:674` | `background: rgba(87, 114, 255, 0.14);` | 1 | Pengecualian (ikon tray / jendela desktop native) |
| `#cbd5ff` | `#cbd5ff` | `tray_ui.py:675` | `color: #cbd5ff;` | 1 | Pengecualian (ikon tray / jendela desktop native) |
| `rgba(124, 147, 255, 0.28)` | `#313856` | `tray_ui.py:676` | `border: 1px solid rgba(124, 147, 255, 0.28);` | 1 | Pengecualian (ikon tray / jendela desktop native) |
| `#f4f7ff` | `#f4f7ff` | `tray_ui.py:682` | `color: #f4f7ff;` | 1 | Pengecualian (ikon tray / jendela desktop native) |
| `#2a3650` | `#2a3650` | `tray_ui.py:691` | `background: #2a3650;` | 1 | Pengecualian (ikon tray / jendela desktop native) |
| `#6f7890` | `#6f7890` | `tray_ui.py:694` | `color: #6f7890;` | 1 | Pengecualian (ikon tray / jendela desktop native) |
| `#1c1c1e` | `#1c1c1e` | `tray_ui.py:695` | `background: #1c1c1e;` | 1 | Pengecualian (ikon tray / jendela desktop native) |
| `#ffd5d8` | `#ffd5d8` | `tray_ui.py:698` | `color: #ffd5d8;` | 1 | Pengecualian (ikon tray / jendela desktop native) |
| `#3a2028` | `#3a2028` | `tray_ui.py:699` | `background: #3a2028;` | 1 | Pengecualian (ikon tray / jendela desktop native) |
| `#4b2631` | `#4b2631` | `tray_ui.py:702` | `background: #4b2631;` | 1 | Pengecualian (ikon tray / jendela desktop native) |
| `rgba(255, 255, 255, 0.15)` | `#373737` | `tray_ui.py:772` | `border: 1px solid rgba(255, 255, 255, 0.15);` | 1 | Pengecualian (ikon tray / jendela desktop native) |

### `static/js/samehadaku-downloader.js` (13 pemakaian)

| Nilai Asli | Hex Efektif | Contoh `file:baris` | Konteks / Selector | Jumlah | Rekomendasi Token |
| --- | --- | --- | --- | ---: | --- |
| `#f87171` | `#f87171` | `static/js/samehadaku-downloader.js:1395, static/js/samehadaku-downloader.js:1402, static/js/samehadaku-downloader.js:2039 (+1)` | `detailsDiv.innerHTML = `<span style="font-size:12px;` | 4 | Evaluasi → `--v2-*` / `color-mix()` |
| `#ef4444` | `#ef4444` | `static/js/samehadaku-downloader.js:431, static/js/samehadaku-downloader.js:2122` | `<div class="samehadaku-status-box" style="${isError ` | 2 | Semantik error (standarkan ke `#f97316` agar kontras dgn Crimson Rose) |
| `#4ade80` | `#4ade80` | `static/js/samehadaku-downloader.js:2027, static/js/samehadaku-downloader.js:2071` | `batchStatusText = `<span style="color:#4ade80; font-` | 2 | Evaluasi → `--v2-*` / `color-mix()` |
| `#94a3b8` | `#94a3b8` | `static/js/samehadaku-downloader.js:2029, static/js/samehadaku-downloader.js:2108` | `batchStatusText = `<span style="color:var(--v2-muted` | 2 | Ganti → `--v2-muted` |
| `#f4f4f5` | `#f4f4f5` | `static/js/samehadaku-downloader.js:787` | `<p style="font-size: 14.5px; font-weight: 600; color` | 1 | Ganti → `--v2-ink` |
| `#fbbf24` | `#fbbf24` | `static/js/samehadaku-downloader.js:2091` | `statusLabel = `<span style="color:#fbbf24; font-weig` | 1 | Ganti → `--v2-accent` / `--v2-accent-bright` |
| `#fb923c` | `#fb923c` | `static/js/samehadaku-downloader.js:2096` | `statusLabel = '<span style="color:#fb923c; font-weig` | 1 | Evaluasi → `--v2-*` / `color-mix()` |

### `static/css/support-pages.css` (11 pemakaian)

| Nilai Asli | Hex Efektif | Contoh `file:baris` | Konteks / Selector | Jumlah | Rekomendasi Token |
| --- | --- | --- | --- | ---: | --- |
| `cyan` | `#00ffff` | `static/css/support-pages.css:138, static/css/support-pages.css:151, static/css/support-pages.css:154 (+1)` | `.support-page .studio-grid .poster-card-meta span + ` | 4 | Evaluasi → `--v2-*` / `color-mix()` |
| `#f5f7ff` | `#f5f7ff` | `static/css/support-pages.css:9, static/css/support-pages.css:88` | `:is(.support-page, .setup-body)` | 2 | Evaluasi → `--v2-*` / `color-mix()` |
| `#03050a` | `#03050a` | `static/css/support-pages.css:8` | `:is(.support-page, .setup-body)` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, 0.08)` | `#272727` | `static/css/support-pages.css:78` | `.support-page .studio-grid .card:focus-within .poste` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(12, 17, 24, 0.92)` | `#0d1118` | `static/css/support-pages.css:79` | `.support-page .studio-grid .card:focus-within .poste` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, 0.5)` | `#8a8a8a` | `static/css/support-pages.css:138` | `.support-page .studio-grid .poster-card-meta span + ` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `#fff` | `#ffffff` | `static/css/support-pages.css:167` | `.support-page .studio-grid .play-hover-btn:hover` | 1 | Ganti → `--v2-ink` |

### `static/css/setup.css` (8 pemakaian)

| Nilai Asli | Hex Efektif | Contoh `file:baris` | Konteks / Selector | Jumlah | Rekomendasi Token |
| --- | --- | --- | --- | ---: | --- |
| `#3b82f6` | `#3b82f6` | `static/css/setup.css:417` | `.theme-preset-card[data-theme-choice="dark-blue"] .s` | 1 | Pengecualian (`AGENTS.md` §2 swatch pratinjau tema) |
| `#60a5fa` | `#60a5fa` | `static/css/setup.css:418` | `.theme-preset-card[data-theme-choice="dark-blue"] .s` | 1 | Pengecualian (`AGENTS.md` §2 swatch pratinjau tema) |
| `#f59e0b` | `#f59e0b` | `static/css/setup.css:419` | `.theme-preset-card[data-theme-choice="dark-orange"] ` | 1 | Pengecualian (`AGENTS.md` §2 swatch pratinjau tema) |
| `#fbbf24` | `#fbbf24` | `static/css/setup.css:420` | `.theme-preset-card[data-theme-choice="dark-orange"] ` | 1 | Pengecualian (`AGENTS.md` §2 swatch pratinjau tema) |
| `#10b981` | `#10b981` | `static/css/setup.css:421` | `.theme-preset-card[data-theme-choice="dark-green"] .` | 1 | Pengecualian (`AGENTS.md` §2 swatch pratinjau tema) |
| `#34d399` | `#34d399` | `static/css/setup.css:422` | `.theme-preset-card[data-theme-choice="dark-green"] .` | 1 | Pengecualian (`AGENTS.md` §2 swatch pratinjau tema) |
| `#e11d48` | `#e11d48` | `static/css/setup.css:423` | `.theme-preset-card[data-theme-choice="dark-rose"] .s` | 1 | Pengecualian (`AGENTS.md` §2 swatch pratinjau tema) |
| `#fb7185` | `#fb7185` | `static/css/setup.css:424` | `.theme-preset-card[data-theme-choice="dark-rose"] .s` | 1 | Pengecualian (`AGENTS.md` §2 swatch pratinjau tema) |

### `static/js/spotlight.js` (7 pemakaian)

| Nilai Asli | Hex Efektif | Contoh `file:baris` | Konteks / Selector | Jumlah | Rekomendasi Token |
| --- | --- | --- | --- | ---: | --- |
| `#f87171` | `#f87171` | `static/js/spotlight.js:193` | `<p class="spotlight-empty-text" style="color: #f8717` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `#03050a` | `#03050a` | `static/js/spotlight.js:533` | `background: color-mix(in srgb, var(--bg2, #03050a) 9` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `#f8fafc` | `#f8fafc` | `static/js/spotlight.js:534` | `color: var(--text, #f8fafc);` | 1 | Ganti → `--v2-ink` |
| `#00d8ff` | `#00d8ff` | `static/js/spotlight.js:535` | `border: 1px solid color-mix(in srgb, var(--cyan, #00` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `rgba(255, 255, 255, 0.15)` | `#373737` | `static/js/spotlight.js:535` | `border: 1px solid color-mix(in srgb, var(--cyan, #00` | 1 | Ganti → `--v2-glass-border` / `color-mix(--v2-ink)` |
| `rgba(0,0,0,0.5)` | `#0a0a0a` | `static/js/spotlight.js:538` | `box-shadow: 0 10px 30px rgba(0,0,0,0.5), 0 0 20px va` | 1 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |
| `rgba(0, 216, 255, 0.18)` | `#10373e` | `static/js/spotlight.js:538` | `box-shadow: 0 10px 30px rgba(0,0,0,0.5), 0 0 20px va` | 1 | Evaluasi → `--v2-*` / `color-mix()` |

### `templates/_desktop_titlebar.html` (6 pemakaian)

| Nilai Asli | Hex Efektif | Contoh `file:baris` | Konteks / Selector | Jumlah | Rekomendasi Token |
| --- | --- | --- | --- | ---: | --- |
| `#3b82f6` | `#3b82f6` | `templates/_desktop_titlebar.html:6, templates/_desktop_titlebar.html:75` | `<circle class="desktop-titlebar-dot" cx="6.4" cy="7.` | 2 | Ganti → `--v2-accent` / `--v2-accent-bright` |
| `#024302` | `#024302` | `templates/_desktop_titlebar.html:34, templates/_desktop_titlebar.html:37` | `<path d="M2.5 4.5l4-2.5v5zM9.5 7.5l-4 2.5v-5z" fill=` | 2 | Evaluasi → `--v2-*` / `color-mix()` |
| `#5a3800` | `#5a3800` | `templates/_desktop_titlebar.html:29` | `<path d="M2 6h8" stroke="#5a3800" stroke-width="1.3"` | 1 | Evaluasi → `--v2-*` / `color-mix()` |
| `#4c0002` | `#4c0002` | `templates/_desktop_titlebar.html:42` | `<path d="M2.2 2.2l7.6 7.6M9.8 2.2L2.2 9.8" stroke="#` | 1 | Evaluasi → `--v2-*` / `color-mix()` |

### `templates/base.html` (5 pemakaian)

| Nilai Asli | Hex Efektif | Contoh `file:baris` | Konteks / Selector | Jumlah | Rekomendasi Token |
| --- | --- | --- | --- | ---: | --- |
| `#141414` | `#141414` | `templates/base.html:44, templates/base.html:56, templates/base.html:73` | `background-color: #141414;` | 3 | Evaluasi → `--v2-*` / `color-mix()` |
| `#F3F4F5` | `#f3f4f5` | `templates/base.html:45` | `color: #F3F4F5;` | 1 | Ganti → `--v2-ink` |
| `#3b82f6` | `#3b82f6` | `templates/base.html:99` | `<circle class="home-brand-dot" cx="6.4" cy="7.5" r="` | 1 | Ganti → `--v2-accent` / `--v2-accent-bright` |

### `templates/anime.html` (4 pemakaian)

| Nilai Asli | Hex Efektif | Contoh `file:baris` | Konteks / Selector | Jumlah | Rekomendasi Token |
| --- | --- | --- | --- | ---: | --- |
| `#141414` | `#141414` | `templates/anime.html:55, templates/anime.html:57, templates/anime.html:72` | `html,body{background-color:#141414;color:#f4f4f5;fon` | 3 | Evaluasi → `--v2-*` / `color-mix()` |
| `#f4f4f5` | `#f4f4f5` | `templates/anime.html:55` | `html,body{background-color:#141414;color:#f4f4f5;fon` | 1 | Ganti → `--v2-ink` |

### `templates/player.html` (4 pemakaian)

| Nilai Asli | Hex Efektif | Contoh `file:baris` | Konteks / Selector | Jumlah | Rekomendasi Token |
| --- | --- | --- | --- | ---: | --- |
| `#141414` | `#141414` | `templates/player.html:35, templates/player.html:37, templates/player.html:52` | `html,body{background-color:#141414;color:#f4f4f5;fon` | 3 | Evaluasi → `--v2-*` / `color-mix()` |
| `#f4f4f5` | `#f4f4f5` | `templates/player.html:35` | `html,body{background-color:#141414;color:#f4f4f5;fon` | 1 | Ganti → `--v2-ink` |

### `anibase/desktop/shell.py` (2 pemakaian)

| Nilai Asli | Hex Efektif | Contoh `file:baris` | Konteks / Selector | Jumlah | Rekomendasi Token |
| --- | --- | --- | --- | ---: | --- |
| `#1e232d` | `#1e232d` | `anibase/desktop/shell.py:853` | `# 3. Subtle Dark Border (DWMWA_BORDER_COLOR = 34, 0x` | 1 | Pengecualian (ikon tray / jendela desktop native) |
| `#141414` | `#141414` | `anibase/desktop/shell.py:1656` | `background_color="#141414",` | 1 | Pengecualian (ikon tray / jendela desktop native) |

### `static/css/seiyuu.css` (2 pemakaian)

| Nilai Asli | Hex Efektif | Contoh `file:baris` | Konteks / Selector | Jumlah | Rekomendasi Token |
| --- | --- | --- | --- | ---: | --- |
| `rgba(0, 0, 0, 0.9)` | `#020202` | `static/css/seiyuu.css:64, static/css/seiyuu.css:65` | `.sy-ambient` | 2 | Ganti → `color-mix(in srgb, var(--v2-canvas) X%, transparent)` |

### `static/js/movies.js` (2 pemakaian)

| Nilai Asli | Hex Efektif | Contoh `file:baris` | Konteks / Selector | Jumlah | Rekomendasi Token |
| --- | --- | --- | --- | ---: | --- |
| `#000` | `#000000` | `static/js/movies.js:383, static/js/movies.js:383` | `const maskExpr = `linear-gradient(90deg, transparent` | 2 | Ganti → `--v2-canvas` |

### `anibase/metadata.py` (1 pemakaian)

| Nilai Asli | Hex Efektif | Contoh `file:baris` | Konteks / Selector | Jumlah | Rekomendasi Token |
| --- | --- | --- | --- | ---: | --- |
| `#3b82f6` | `#3b82f6` | `anibase/metadata.py:1318` | `"cover_color": cover.get("color") or "#3b82f6",` | 1 | Ganti → `--v2-accent` / `--v2-accent-bright` |

### `static/css/settings.css` (1 pemakaian)

| Nilai Asli | Hex Efektif | Contoh `file:baris` | Konteks / Selector | Jumlah | Rekomendasi Token |
| --- | --- | --- | --- | ---: | --- |
| `#ffffff` | `#ffffff` | `static/css/settings.css:2347` | `.lan-qr-box` | 1 | Pengecualian (`AGENTS.md` §2 quiet-zone QR LAN) |

### `static/css/studio-redesign.css` (1 pemakaian)

| Nilai Asli | Hex Efektif | Contoh `file:baris` | Konteks / Selector | Jumlah | Rekomendasi Token |
| --- | --- | --- | --- | ---: | --- |
| `#f4f4f5` | `#f4f4f5` | `static/css/studio-redesign.css:8` | `body.studio-v2-body` | 1 | Ganti → `--v2-ink` |

### `static/js/page-transitions.js` (1 pemakaian)

| Nilai Asli | Hex Efektif | Contoh `file:baris` | Konteks / Selector | Jumlah | Rekomendasi Token |
| --- | --- | --- | --- | ---: | --- |
| `#040607` | `#040607` | `static/js/page-transitions.js:376` | `// Wait 1 paint frame after curtain hits 0,0 so Geck` | 1 | Ganti → `--v2-canvas` |

### `templates/schedule.html` (1 pemakaian)

| Nilai Asli | Hex Efektif | Contoh `file:baris` | Konteks / Selector | Jumlah | Rekomendasi Token |
| --- | --- | --- | --- | ---: | --- |
| `#040607` | `#040607` | `templates/schedule.html:169` | `<!-- Sticky Leak-Proof Top Toolbar (Solid #040607 ma` | 1 | Ganti → `--v2-canvas` |

## 3. Warna Turunan (`color-mix()` & Alpha `rgba()`)

Komposit akhir dihitung secara matematis di atas kanvas utama `--v2-canvas` (`#040607`) menggunakan mode default Dark Blue (`--v2-accent: #3b82f6`, `--v2-accent-bright: #60a5fa`, `--v2-ink: #f4f4f5`, `--v2-muted: #98a2b3`).

### 3.1 Pola `color-mix()` (261 pola unik, 418 total pemakaian — Top 40)

| Ekspresi `color-mix()` | Hasil Hex (atas `#040607`) | Pemakaian | Contoh `file:baris` |
| --- | --- | ---: | --- |
| `color-mix(in srgb, var(--v2-canvas) 0%, transparent)` | `#040607` | 16 | `static/css/anime-redesign.css:162` |
| `color-mix(in srgb, var(--v2-ink) 78%, var(--v2-muted))` | `#e0e2e6` | 8 | `static/css/seiyuu.css:366` |
| `color-mix(in srgb, var(--v2-ink) 6%, transparent)` | `#121415` | 7 | `static/css/external-anime.css:1038` |
| `color-mix(in srgb, var(--v2-ink) 8%, transparent)` | `#17191a` | 6 | `static/css/mal-profile.css:189` |
| `color-mix(in srgb, var(--v2-muted) 92%, var(--v2-ink))` | `#9fa9b8` | 6 | `static/css/studio-redesign.css:135` |
| `color-mix(in srgb, var(--v2-canvas) 78%, transparent)` | `#101111` | 5 | `static/css/external-anime.css:81` |
| `color-mix(in srgb, var(--v2-canvas) 74%, transparent)` | `#101011` | 5 | `static/css/external-anime.css:82` |
| `color-mix(in srgb, var(--v2-canvas) 82%, transparent)` | `#111112` | 5 | `static/css/external-anime.css:293` |
| `color-mix(in srgb, var(--v2-ink) 4%, transparent)` | `#0e1011` | 5 | `static/css/external-anime.css:626` |
| `color-mix(in srgb, var(--v2-canvas) 54%, transparent)` | `#0d0e0e` | 4 | `static/css/anime-redesign.css:242` |
| `color-mix(in srgb, var(--v2-canvas) 92%, transparent)` | `#131313` | 4 | `static/css/anime-redesign.css:243` |
| `color-mix(in srgb, var(--v2-canvas) 42%, transparent)` | `#0b0c0c` | 4 | `static/css/anime-redesign.css:262` |
| `color-mix(in srgb, var(--anime-accent) 85%, transparent)` | `#336fd2` | 4 | `static/css/anime-redesign.css:1030` |
| `color-mix(in srgb, var(--v2-canvas) 62%, transparent)` | `#0e0f0f` | 4 | `static/css/anime-redesign.css:1786` |
| `color-mix(in srgb, var(--v2-ink) 9%, transparent)` | `#1a1b1c` | 4 | `static/css/home.css:1583` |
| `color-mix(in srgb, var(--v2-canvas) 72%, transparent)` | `#101010` | 4 | `static/css/movie-detail.css:74` |
| `color-mix(in srgb, var(--v2-muted) 50%, transparent)` | `#4e545d` | 4 | `static/css/settings.css:105` |
| `color-mix(in srgb, var(--v2-ink) 20%, transparent)` | `#343637` | 4 | `static/css/settings.css:989` |
| `color-mix(in srgb, var(--v2-canvas) 88%, transparent)` | `#121212` | 3 | `static/css/anime-redesign.css:259` |
| `color-mix(in srgb, var(--v2-canvas) 46%, transparent)` | `#0b0c0d` | 3 | `static/css/anime-redesign.css:259` |
| `color-mix(in srgb, var(--v2-accent-border) 55%, rgba(255, 255, 255, 0.14))` | `—` | 3 | `static/css/core.css:988` |
| `color-mix(in srgb, var(--v2-ink) 80%, transparent)` | `#c4c4c5` | 3 | `static/css/external-anime.css:111` |
| `color-mix(in srgb, var(--v2-ink) 86%, transparent)` | `#d2d3d4` | 3 | `static/css/external-anime.css:162` |
| `color-mix(in srgb, var(--home-accent) 45%, transparent)` | `—` | 3 | `static/css/home.css:829` |
| `color-mix(in srgb, var(--v2-ink) 88%, transparent)` | `#d7d7d8` | 3 | `static/css/home.css:1517` |
| `color-mix(in srgb, var(--v2-glass-border) 72%, transparent)` | `#202121` | 3 | `static/css/movie-detail.css:280` |
| `color-mix(in srgb, var(--movies-accent) 72%, transparent)` | `#2c5fb3` | 3 | `static/css/movies-redesign.css:167` |
| `color-mix(in srgb, var(--v2-canvas) 56%, transparent)` | `#0d0e0e` | 3 | `static/css/player-redesign.css:2202` |
| `color-mix(in srgb, var(--st-err) 8%, transparent)` | `—` | 3 | `static/css/settings.css:424` |
| `color-mix(in srgb, var(--st-err) 45%, transparent)` | `—` | 3 | `static/css/settings.css:983` |
| `color-mix(in srgb, var(--v2-accent) 18%, var(--v2-accent-soft))` | `—` | 3 | `static/css/settings.css:1010` |
| `color-mix(in srgb, var(--st-ok) 36%, transparent)` | `—` | 3 | `static/css/settings.css:2112` |
| `color-mix(in srgb, var(--st-err) 36%, transparent)` | `—` | 3 | `static/css/settings.css:2122` |
| `color-mix(in srgb, var(--v2-ink) 7%, transparent)` | `#151718` | 3 | `static/css/studio-redesign.css:170` |
| `color-mix(in srgb, var(--v2-surface) 84%, transparent)` | `#18181a` | 2 | `static/css/anime-not-found.css:25` |
| `color-mix(in srgb, var(--v2-canvas) 80%, transparent)` | `#111111` | 2 | `static/css/anime-redesign.css:163` |
| `color-mix(in srgb, var(--anime-accent) 18%, transparent)` | `#0e1c32` | 2 | `static/css/anime-redesign.css:1049` |
| `color-mix(in srgb, var(--v2-canvas) 40%, transparent)` | `#0a0c0c` | 2 | `static/css/anime-redesign.css:1135` |
| `color-mix(in srgb, var(--v2-canvas) 58%, transparent)` | `#0d0e0f` | 2 | `static/css/anime-redesign.css:1196` |
| `color-mix(in srgb, var(--anime-accent) 82%, transparent)` | `#316ccb` | 2 | `static/css/anime-redesign.css:1468` |

### 3.2 Pola Alpha `rgba()` (293 pola unik, 997 total pemakaian — Top 40)

| Ekspresi `rgba()` | Dasar Hex | Alpha | Hasil Hex (atas `#040607`) | Pemakaian | Contoh `file:baris` |
| --- | --- | ---: | --- | ---: | --- |
| `rgba(255, 255, 255, 0.12)` | `#ffffff` | `0.12` | `#222425` | 53 | `static/css/about.css:384` |
| `rgba(255, 255, 255, 0.08)` | `#ffffff` | `0.08` | `#181a1b` | 48 | `static/css/about.css:63` |
| `rgba(255, 255, 255, 0.10)` | `#ffffff` | `0.10` | `#1d1f20` | 35 | `static/css/core.css:568` |
| `rgba(255, 255, 255, 0.11)` | `#ffffff` | `0.11` | `#202122` | 29 | `static/css/about.css:813` |
| `rgba(255, 255, 255, 0.06)` | `#ffffff` | `0.06` | `#131516` | 22 | `static/css/about.css:264` |
| `rgba(255, 255, 255, 0.14)` | `#ffffff` | `0.14` | `#27292a` | 21 | `static/css/core.css:232` |
| `rgba(255, 255, 255, 0.05)` | `#ffffff` | `0.05` | `#111213` | 20 | `static/css/about.css:622` |
| `rgba(255, 255, 255, 0.04)` | `#ffffff` | `0.04` | `#0e1011` | 18 | `static/css/core.css:1135` |
| `rgba(255, 255, 255, 0.045)` | `#ffffff` | `0.04` | `#0f1112` | 17 | `static/css/about.css:579` |
| `rgba(255, 255, 255, 0.07)` | `#ffffff` | `0.07` | `#161718` | 14 | `static/css/about.css:275` |
| `rgba(244, 244, 245, 0.56)` | `#f4f4f5` | `0.56` | `#8a8b8c` | 14 | `static/css/core.css:965` |
| `rgba(255, 255, 255, .1)` | `#ffffff` | `0.10` | `#1d1f20` | 14 | `static/css/home.css:687` |
| `rgba(0, 0, 0, 0.62)` | `#000000` | `0.62` | `#020203` | 13 | `static/css/about.css:200` |
| `rgba(255, 255, 255, .08)` | `#ffffff` | `0.08` | `#181a1b` | 13 | `static/css/anime-redesign.css:750` |
| `rgba(255, 255, 255, 0.09)` | `#ffffff` | `0.09` | `#1b1c1d` | 12 | `static/css/about.css:161` |
| `rgba(255, 255, 255, .12)` | `#ffffff` | `0.12` | `#222425` | 12 | `static/css/anime-redesign.css:502` |
| `rgba(244, 244, 245, 0.50)` | `#f4f4f5` | `0.50` | `#7c7d7e` | 12 | `static/css/core.css:1189` |
| `rgba(244, 244, 245, 0.78)` | `#f4f4f5` | `0.78` | `#bfc0c1` | 12 | `static/css/desktop-titlebar.css:350` |
| `rgba(255, 255, 255, 0.055)` | `#ffffff` | `0.06` | `#121415` | 11 | `static/css/anime-not-found.css:97` |
| `rgba(255, 255, 255, .14)` | `#ffffff` | `0.14` | `#27292a` | 11 | `static/css/anime-redesign.css:472` |
| `rgba(255, 255, 255, 0.16)` | `#ffffff` | `0.16` | `#2c2e2f` | 11 | `static/css/core.css:507` |
| `rgba(244, 244, 245, 0.90)` | `#f4f4f5` | `0.90` | `#dcdcdd` | 11 | `static/css/movies-redesign.css:585` |
| `rgba(244, 244, 245, 0.86)` | `#f4f4f5` | `0.86` | `#d2d3d4` | 10 | `static/css/anime-not-found.css:152` |
| `rgba(14, 17, 21, 0.74)` | `#0e1115` | `0.74` | `#0b0e11` | 10 | `static/css/player-redesign.css:452` |
| `rgba(255, 255, 255, .06)` | `#ffffff` | `0.06` | `#131516` | 9 | `static/css/anime-redesign.css:784` |
| `rgba(0, 0, 0, 0.78)` | `#000000` | `0.78` | `#010102` | 8 | `static/css/anime-not-found.css:30` |
| `rgba(244, 244, 245, 0.72)` | `#f4f4f5` | `0.72` | `#b1b1b2` | 8 | `static/css/core.css:1318` |
| `rgba(255, 255, 255, 0.1)` | `#ffffff` | `0.10` | `#1d1f20` | 7 | `static/css/about.css:226` |
| `rgba(244, 244, 245, .82)` | `#f4f4f5` | `0.82` | `#c9c9ca` | 7 | `static/css/anime-redesign.css:1947` |
| `rgba(255, 255, 255, 0.085)` | `#ffffff` | `0.09` | `#191b1c` | 6 | `static/css/about.css:786` |
| `rgba(255, 255, 255, 0.22)` | `#ffffff` | `0.22` | `#3b3d3e` | 6 | `static/css/anime-not-found.css:158` |
| `rgba(255, 255, 255, .11)` | `#ffffff` | `0.11` | `#202122` | 6 | `static/css/anime-redesign.css:487` |
| `rgba(0, 0, 0, 0.45)` | `#000000` | `0.45` | `#020304` | 6 | `static/css/core.css:377` |
| `rgba(255, 255, 255, 0.28)` | `#ffffff` | `0.28` | `#4a4c4c` | 6 | `static/css/core.css:512` |
| `rgba(244, 244, 245, 0.94)` | `#f4f4f5` | `0.94` | `#e6e6e7` | 6 | `static/css/core.css:766` |
| `rgba(244, 244, 245, 0.44)` | `#f4f4f5` | `0.44` | `#6e6f70` | 6 | `static/css/core.css:999` |
| `rgba(244, 244, 245, 0.68)` | `#f4f4f5` | `0.68` | `#a7a8a9` | 6 | `static/css/core.css:1306` |
| `rgba(244, 244, 245, 0.92)` | `#f4f4f5` | `0.92` | `#e1e1e2` | 6 | `static/css/movies-redesign.css:1532` |
| `rgba(244, 244, 245, 0.42)` | `#f4f4f5` | `0.42` | `#696a6b` | 5 | `static/css/anime-not-found.css:111` |
| `rgba(152, 162, 179, .76)` | `#98a2b3` | `0.76` | `#747d8a` | 5 | `static/css/anime-redesign.css:675` |

## 4. Audit Rasio Kontras (WCAG 2.1)

Latar pembanding: **Kanvas** `--v2-canvas` (`#141414`), **Surface** `--v2-surface` (`#1c1c1e`), **Glass** `--v2-glass-bg` (`rgba(28,28,30,0.58)` → `#19191a`), dan **Hover Glass** (`6%` ink di atas surface → `#2a2a2c`). Ambang batas WCAG AA untuk teks kecil adalah **4.5:1**.

| Tema | Foreground | Hex | vs Kanvas (`#141414`) | vs Surface (`#1c1c1e`) | vs Glass (`#19191a`) | vs Hover Glass (`#2a2a2c`) | Status AA (< 4.5:1) |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| Dark Blue (`:root`) | `--v2-ink` | `#f4f4f5` | 16.76:1 | 15.48:1 | 15.98:1 | 13.03:1 | ✅ Lulus (≥ 4.5:1) |
| Dark Blue (`:root`) | `--v2-muted` | `#98a2b3` | 7.15:1 | 6.61:1 | 6.82:1 | 5.56:1 | ✅ Lulus (≥ 4.5:1) |
| Dark Blue (`:root`) | `--v2-accent` | `#3b82f6` | 5.01:1 | 4.63:1 | 4.78:1 | **3.89:1** ⚠️ | ⚠️ **Di bawah 4.5:1** (pakai `--v2-accent-bright` utk teks kecil) |
| Dark Blue (`:root`) | `--v2-accent-bright` | `#60a5fa` | 7.25:1 | 6.69:1 | 6.91:1 | 5.63:1 | ✅ Lulus (≥ 4.5:1) |
| Dark Blue (`:root`) | Warning (`#f59e0b`) | `#f59e0b` | 8.58:1 | 7.92:1 | 8.18:1 | 6.67:1 | ✅ Lulus (≥ 4.5:1) |
| Dark Blue (`:root`) | Error (`#f97316`) | `#f97316` | 6.57:1 | 6.07:1 | 6.27:1 | 5.11:1 | ✅ Lulus (≥ 4.5:1) |
| Dark Blue (`:root`) | Success (`#10b981`) | `#10b981` | 7.26:1 | 6.71:1 | 6.93:1 | 5.65:1 | ✅ Lulus (≥ 4.5:1) |
| Dark Orange | `--v2-ink` | `#f4f4f5` | 16.76:1 | 15.48:1 | 15.98:1 | 13.03:1 | ✅ Lulus (≥ 4.5:1) |
| Dark Orange | `--v2-muted` | `#98a2b3` | 7.15:1 | 6.61:1 | 6.82:1 | 5.56:1 | ✅ Lulus (≥ 4.5:1) |
| Dark Orange | `--v2-accent` | `#f59e0b` | 8.58:1 | 7.92:1 | 8.18:1 | 6.67:1 | ✅ Lulus (≥ 4.5:1) |
| Dark Orange | `--v2-accent-bright` | `#fbbf24` | 11.04:1 | 10.19:1 | 10.52:1 | 8.58:1 | ✅ Lulus (≥ 4.5:1) |
| Dark Orange | Warning (`#f59e0b`) | `#f59e0b` | 8.58:1 | 7.92:1 | 8.18:1 | 6.67:1 | ✅ Lulus (≥ 4.5:1) |
| Dark Orange | Error (`#f97316`) | `#f97316` | 6.57:1 | 6.07:1 | 6.27:1 | 5.11:1 | ✅ Lulus (≥ 4.5:1) |
| Dark Orange | Success (`#10b981`) | `#10b981` | 7.26:1 | 6.71:1 | 6.93:1 | 5.65:1 | ✅ Lulus (≥ 4.5:1) |
| Dark Green | `--v2-ink` | `#f4f4f5` | 16.76:1 | 15.48:1 | 15.98:1 | 13.03:1 | ✅ Lulus (≥ 4.5:1) |
| Dark Green | `--v2-muted` | `#98a2b3` | 7.15:1 | 6.61:1 | 6.82:1 | 5.56:1 | ✅ Lulus (≥ 4.5:1) |
| Dark Green | `--v2-accent` | `#10b981` | 7.26:1 | 6.71:1 | 6.93:1 | 5.65:1 | ✅ Lulus (≥ 4.5:1) |
| Dark Green | `--v2-accent-bright` | `#34d399` | 9.58:1 | 8.85:1 | 9.14:1 | 7.45:1 | ✅ Lulus (≥ 4.5:1) |
| Dark Green | Warning (`#f59e0b`) | `#f59e0b` | 8.58:1 | 7.92:1 | 8.18:1 | 6.67:1 | ✅ Lulus (≥ 4.5:1) |
| Dark Green | Error (`#f97316`) | `#f97316` | 6.57:1 | 6.07:1 | 6.27:1 | 5.11:1 | ✅ Lulus (≥ 4.5:1) |
| Dark Green | Success (`#10b981`) | `#10b981` | 7.26:1 | 6.71:1 | 6.93:1 | 5.65:1 | ✅ Lulus (≥ 4.5:1) |
| Crimson Rose | `--v2-ink` | `#f4f4f5` | 16.76:1 | 15.48:1 | 15.98:1 | 13.03:1 | ✅ Lulus (≥ 4.5:1) |
| Crimson Rose | `--v2-muted` | `#98a2b3` | 7.15:1 | 6.61:1 | 6.82:1 | 5.56:1 | ✅ Lulus (≥ 4.5:1) |
| Crimson Rose | `--v2-accent` | `#e11d48` | **3.92:1** ⚠️ | **3.62:1** ⚠️ | **3.74:1** ⚠️ | **3.05:1** ⚠️ | ⚠️ **Di bawah 4.5:1** (pakai `--v2-accent-bright` utk teks kecil) |
| Crimson Rose | `--v2-accent-bright` | `#fb7185` | 6.84:1 | 6.32:1 | 6.53:1 | 5.32:1 | ✅ Lulus (≥ 4.5:1) |
| Crimson Rose | Warning (`#f59e0b`) | `#f59e0b` | 8.58:1 | 7.92:1 | 8.18:1 | 6.67:1 | ✅ Lulus (≥ 4.5:1) |
| Crimson Rose | Error (`#f97316`) | `#f97316` | 6.57:1 | 6.07:1 | 6.27:1 | 5.11:1 | ✅ Lulus (≥ 4.5:1) |
| Crimson Rose | Success (`#10b981`) | `#10b981` | 7.26:1 | 6.71:1 | 6.93:1 | 5.65:1 | ✅ Lulus (≥ 4.5:1) |

## 5. Duplikasi Warna Hampir Sama (Jarak RGB ≤ 18)

Klaster warna hex yang berdekatan secara visual namun ditulis terpisah di codebase, beserta saran penggabungan ke satu token `--v2-*`:

| Klaster | Daftar Hex (Jumlah & Contoh `file:baris`) | Saran Penggabungan |
| ---: | --- | --- |
| #1 | `#040404` (20×, `static/css/anime-not-found.css:30`), `#080808` (20×, `static/css/about.css:200`), `#000000` (19×, `static/css/core.css:830`), `#09090b` (14×, `static/css/anime-not-found.css:140`), `#090909` (13×, `static/css/about.css:350`), `#060606` (10×, `static/css/core.css:567`) *(+10 lainnya)* | Evaluasi → `--v2-*` / `color-mix()` |
| #2 | `#0c0c0c` (11×, `static/css/about.css:914`), `#101215` (11×, `static/css/player-redesign.css:415`), `#0b0b0b` (9×, `static/css/about.css:641`), `#031a0c` (5×, `static/css/anime-redesign.css:42`), `#080b12` (5×, `static/css/about.css:170`), `#0c1014` (5×, `static/css/anime-redesign.css:989`) *(+43 lainnya)* | Evaluasi → `--v2-*` / `color-mix()` |
| #3 | `#0b101d` (3×, `static/css/about.css:279`), `#041022` (2×, `static/css/anime-redesign.css:25`), `#090d17` (2×, `static/css/about.css:618`), `#0b0e18` (2×, `static/css/about.css:349`), `#0d1320` (2×, `static/css/about.css:618`), `#04101c` (1×, `static/css/topbar.css:247`) *(+6 lainnya)* | Evaluasi → `--v2-*` / `color-mix()` |
| #4 | `#0f172a` (1×, `static/css/about.css:336`), `#131c31` (1×, `static/css/about.css:342`), `#151c24` (1×, `static/css/movies-redesign.css:1197`), `#172226` (1×, `static/css/about.css:39`) | Ganti → `--v2-surface` / `--v2-glass-bg` |
| #5 | `#10373e` (1×, `static/js/spotlight.js:538`), `#134635` (1×, `static/css/core.css:778`) | Evaluasi → `--v2-*` / `color-mix()` |
| #6 | `#125e45` (2×, `static/css/player-redesign.css:1772`), `#134c39` (2×, `static/css/core.css:739`), `#12533d` (1×, `static/css/player-redesign.css:1960`), `#125942` (1×, `static/css/player-redesign.css:2807`) | Evaluasi → `--v2-*` / `color-mix()` |
| #7 | `#222222` (31×, `static/css/about.css:264`), `#202020` (24×, `static/css/about.css:622`), `#1f1f1f` (19×, `static/css/about.css:579`), `#212121` (14×, `static/css/anime-not-found.css:97`), `#232323` (6×, `static/css/anime-redesign.css:1962`), `#132b23` (4×, `static/css/core.css:777`) *(+5 lainnya)* | Evaluasi → `--v2-*` / `color-mix()` |
| #8 | `#1d1d1d` (23×, `static/css/core.css:1135`), `#141414` (13×, `static/css/core.css:364`), `#191919` (7×, `static/css/anime-redesign.css:1078`), `#1b1b1b` (7×, `static/css/anime-redesign.css:226`), `#1a1a1a` (6×, `static/css/anime-redesign.css:1007`), `#1c1c1c` (5×, `static/css/desktop-titlebar.css:341`) *(+3 lainnya)* | Evaluasi → `--v2-*` / `color-mix()` |
| #9 | `#20283a` (2×, `tray_ui.py:681`), `#192334` (1×, `static/css/schedule-redesign.css:578`), `#1d2135` (1×, `tray_ui.py:674`) | Evaluasi → `--v2-*` / `color-mix()` |
| #10 | `#1a040a` (2×, `static/css/anime-redesign.css:60`), `#1a0c02` (2×, `static/css/anime-redesign.css:51`) | Ganti → `--v2-ink-dark` |
| #11 | `#244273` (2×, `static/css/schedule-redesign.css:499`), `#1c3574` (1×, `static/css/core.css:701`), `#24406e` (1×, `static/css/schedule-redesign.css:579`) | Evaluasi → `--v2-*` / `color-mix()` |
| #12 | `#1f2e50` (1×, `static/css/core.css:710`), `#2a3650` (1×, `tray_ui.py:691`) | Evaluasi → `--v2-*` / `color-mix()` |
| #13 | `#21442e` (1×, `static/css/samehadaku-downloader.css:1253`), `#245134` (1×, `static/css/schedule-redesign.css:241`) | Evaluasi → `--v2-*` / `color-mix()` |
| #14 | `#272727` (61×, `static/css/about.css:63`), `#2c2c2c` (61×, `static/css/about.css:226`), `#2e2e2e` (35×, `static/css/about.css:813`), `#242424` (18×, `static/css/about.css:275`), `#292929` (16×, `static/css/about.css:161`), `#282828` (6×, `static/css/about.css:786`) *(+3 lainnya)* | Evaluasi → `--v2-*` / `color-mix()` |
| #15 | `#303030` (65×, `static/css/about.css:384`), `#353535` (32×, `static/css/anime-redesign.css:472`), `#3a3a3a` (11×, `static/css/core.css:507`), `#373737` (10×, `static/css/anime-redesign.css:1045`), `#333333` (6×, `static/css/about.css:198`), `#383838` (1×, `static/css/samehadaku-downloader.css:483`) | Evaluasi → `--v2-*` / `color-mix()` |
| #16 | `#371c1c` (2×, `static/css/anime-redesign.css:519`), `#331b1b` (1×, `static/css/player-redesign.css:2638`), `#3a2028` (1×, `tray_ui.py:699`) | Evaluasi → `--v2-*` / `color-mix()` |
| #17 | `#3e3e3e` (8×, `static/css/anime-redesign.css:1782`), `#434343` (8×, `static/css/anime-redesign.css:554`), `#484848` (7×, `static/css/anime-not-found.css:158`), `#454546` (2×, `static/css/movies-redesign.css:1208`) | Evaluasi → `--v2-*` / `color-mix()` |
| #18 | `#4c4c4c` (7×, `static/css/anime-redesign.css:593`), `#515151` (7×, `static/css/anime-redesign.css:513`), `#4a4a4a` (4×, `static/css/core.css:945`), `#4e4e4e` (1×, `static/css/core.css:1199`), `#535353` (1×, `static/css/samehadaku-downloader.css:934`) | Evaluasi → `--v2-*` / `color-mix()` |
| #19 | `#565656` (8×, `static/css/anime-redesign.css:488`), `#5c5c5c` (3×, `static/css/anime-redesign.css:409`), `#5a5a5a` (2×, `static/css/core.css:1576`), `#51555d` (1×, `static/css/anime-redesign.css:1966`), `#575758` (1×, `static/css/anime-redesign.css:345`), `#595e67` (1×, `static/css/movies-redesign.css:1792`) *(+1 lainnya)* | Evaluasi → `--v2-*` / `color-mix()` |
| #20 | `#606061` (4×, `static/css/core.css:1032`), `#656565` (3×, `static/css/schedule-redesign.css:132`), `#696969` (2×, `static/css/home.css:523`), `#5e646d` (1×, `static/css/movies-redesign.css:919`), `#646464` (1×, `static/css/core.css:1436`), `#69696a` (1×, `static/css/core.css:1291`) | Evaluasi → `--v2-*` / `color-mix()` |
| #21 | `#777777` (9×, `static/css/core.css:999`), `#727272` (7×, `static/css/anime-not-found.css:111`), `#6e6e6e` (2×, `static/css/spotlight.css:201`) | Evaluasi → `--v2-*` / `color-mix()` |
| #22 | `#6e7580` (3×, `static/css/anime-redesign.css:815`), `#7b7b7c` (3×, `static/css/schedule-redesign.css:527`), `#6f7890` (1×, `tray_ui.py:694`), `#737a86` (1×, `static/css/player-redesign.css:1977`), `#767d8a` (1×, `static/css/anime-redesign.css:1982`), `#7b7b7b` (1×, `static/css/home.css:436`) | Evaluasi → `--v2-*` / `color-mix()` |
| #23 | `#848484` (16×, `static/css/core.css:1189`), `#78808d` (8×, `static/css/anime-redesign.css:675`), `#808080` (2×, `static/css/topbar.css:641`), `#7a8697` (1×, `static/css/about.css:755`), `#7b8390` (1×, `static/css/movies-redesign.css:765`), `#7d899a` (1×, `static/css/about.css:250`) *(+1 lainnya)* | Evaluasi → `--v2-*` / `color-mix()` |
| #24 | `#919192` (15×, `static/css/core.css:965`), `#888889` (5×, `static/css/anime-redesign.css:705`), `#8d8d8e` (4×, `static/css/anime-redesign.css:906`), `#838b9a` (2×, `static/css/movies-redesign.css:518`), `#868e9d` (1×, `static/css/home.css:949`), `#8a8a8a` (1×, `static/css/support-pages.css:138`) | Evaluasi → `--v2-*` / `color-mix()` |
| #25 | `#98a2b3` (18×, `static/css/anime-redesign.css:19`), `#94a3b8` (2×, `static/js/samehadaku-downloader.js:2029`), `#8fa0c0` (1×, `tray_ui.py:658`), `#9ba8c7` (1×, `tray_ui.py:671`) | Ganti → `--v2-muted` |
| #26 | `#969696` (4×, `static/css/anime-not-found.css:100`), `#989898` (1×, `static/css/movies-redesign.css:631`), `#9f9fa0` (1×, `static/css/movies-redesign.css:1806`) | Evaluasi → `--v2-*` / `color-mix()` |
| #27 | `#acacad` (8×, `static/css/anime-redesign.css:871`), `#a8a8a9` (4×, `static/css/anime-not-found.css:70`), `#a2b8ac` (1×, `static/css/core.css:445`), `#a6aeb8` (1×, `static/css/about.css:304`), `#afafaf` (1×, `static/css/player-redesign.css:517`) | Evaluasi → `--v2-*` / `color-mix()` |
| #28 | `#a8b2c4` (1×, `static/css/support-pages.css:6`), `#aeb6c0` (1×, `static/css/about.css:581`) | Evaluasi → `--v2-*` / `color-mix()` |
| #29 | `#b5b5b6` (9×, `static/css/core.css:1318`), `#bababa` (3×, `static/css/anime-redesign.css:394`), `#b4b4b4` (1×, `static/css/player-redesign.css:810`), `#b8b8b8` (1×, `static/css/about.css:633`) | Evaluasi → `--v2-*` / `color-mix()` |
| #30 | `#c3c3c4` (12×, `static/css/desktop-titlebar.css:350`), `#c7c7c8` (6×, `static/css/anime-redesign.css:534`), `#bdc2c8` (2×, `static/css/home.css:1313`) | Evaluasi → `--v2-*` / `color-mix()` |
| #31 | `#d5d5d6` (14×, `static/css/anime-not-found.css:152`), `#cccccc` (11×, `static/css/anime-redesign.css:1947`), `#d0d0d1` (8×, `static/css/core.css:1046`), `#c9cfd6` (2×, `static/css/about.css:787`), `#d2d2d3` (1×, `static/css/player-redesign.css:1725`) | Evaluasi → `--v2-*` / `color-mix()` |
| #32 | `#ce3d3d` (1×, `static/css/player-redesign.css:2142`), `#d93f3f` (1×, `static/css/player-redesign.css:2143`) | Evaluasi → `--v2-*` / `color-mix()` |
| #33 | `#dedede` (15×, `static/css/anime-redesign.css:413`), `#d9d9da` (7×, `static/css/anime-redesign.css:715`), `#e2e2e3` (7×, `static/css/anime-redesign.css:1603`) | Evaluasi → `--v2-*` / `color-mix()` |
| #34 | `#e7e7e7` (10×, `static/css/anime-redesign.css:369`), `#e8e8e8` (1×, `static/css/player-redesign.css:733`), `#ececec` (1×, `static/css/player-redesign.css:494`) | Evaluasi → `--v2-*` / `color-mix()` |
| #35 | `#f4f4f5` (37×, `static/css/anime-not-found.css:9`), `#f8fafc` (3×, `static/css/about.css:16`), `#eef3ff` (2×, `tray_ui.py:649`), `#f5f7ff` (2×, `static/css/support-pages.css:9`), `#f1f5f9` (1×, `static/css/about.css:153`), `#f3f4f5` (1×, `templates/base.html:45`) *(+2 lainnya)* | Ganti → `--v2-ink` |
| #36 | `#fbbf24` (8×, `static/css/anime-redesign.css:47`), `#ffbd2e` (1×, `static/css/desktop-titlebar.css:188`) | Ganti → `--v2-accent` / `--v2-accent-bright` |
| #37 | `#fecaca` (2×, `static/css/anime-redesign.css:521`), `#ffd5d8` (1×, `tray_ui.py:698`) | Evaluasi → `--v2-*` / `color-mix()` |

## 6. Ringkasan

| Metrik | Nilai |
| --- | ---: |
| Total warna hex unik (termasuk komposit `rgba()`) | **272** |
| Total token warna terdefinisi (CSS custom properties) | **128** |
| Total pemakaian warna hardcode (di luar definisi token) | **1443** |
| Jumlah file yang masih memiliki warna hardcode | **30** |
| Total warna turunan (`color-mix()` + `rgba()`) | **1415** |
| Token warna internal tidak dipakai (`0` referensi) | **0** |

### Top 10 Warna Paling Sering Dipakai

| Peringkat | Kode Hex | Jumlah Pemakaian | Contoh Lokasi (`file:baris`) | Pemetaan v2 |
| ---: | --- | ---: | --- | --- |
| 1 | `#ffffff` | 177 | `static/css/about.css:107` | Ganti → `--v2-ink` |
| 2 | `#303030` | 65 | `static/css/about.css:384` | Evaluasi → `--v2-*` / `color-mix()` |
| 3 | `#272727` | 61 | `static/css/about.css:63` | Evaluasi → `--v2-*` / `color-mix()` |
| 4 | `#2c2c2c` | 61 | `static/css/about.css:226` | Evaluasi → `--v2-*` / `color-mix()` |
| 5 | `#f4f4f5` | 37 | `static/css/anime-not-found.css:9` | Ganti → `--v2-ink` |
| 6 | `#2e2e2e` | 35 | `static/css/about.css:813` | Evaluasi → `--v2-*` / `color-mix()` |
| 7 | `#34d399` | 33 | `static/css/anime-redesign.css:38` | Ganti → `--v2-accent` / `--v2-accent-bright` |
| 8 | `#353535` | 32 | `static/css/anime-redesign.css:472` | Evaluasi → `--v2-*` / `color-mix()` |
| 9 | `#222222` | 31 | `static/css/about.css:264` | Evaluasi → `--v2-*` / `color-mix()` |
| 10 | `#202020` | 24 | `static/css/about.css:622` | Evaluasi → `--v2-*` / `color-mix()` |
