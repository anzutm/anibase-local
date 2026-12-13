---
status: completed
---

# About Surface — WebGL2 3D Scroll Parallax & Curtain-Reveal Closing Plan

Date: 13 December 2026
Status: `completed` — disetujui secara visual oleh user dan dikunci ke Locked v2 Surfaces di `AGENTS.md`. Arsitektur final mengadopsi Borderless v2 Curtain-Reveal (`clip-path` + `position: fixed`), dinding poster 3 kolom nyata di Hero, atmospheric directional glow + mouse spotlight + rich theme accents (M11), serta `scroll-snap-type: y proximity` + magnetic idle-settle; eksperimen WebGL2 cosmos (`about-canvas.js`) dihapus sesuai preferensi visual user.
Target Surface:
- **Template:** `templates/project-overview.html` (`/about`)
- **Stylesheet:** `static/css/about.css` (`?v=7`)
- **Scripts:** `static/js/about-canvas.js` (baru — mesin WebGL2 3D murni tanpa dependency), `static/js/about.js` (`?v=2` — scroll progress HUD, chapter scrub, split-char entrance, curtain parallax, magnetic pills)
- **Build Manifest & Tests:** `scripts/build_arch_linux.py` (`REQUIRED_ASSETS`), `tests/test_about.py`
- **Backend:** Tidak ada perubahan backend wajib — tetap memakai `_build_about_context()` dari M8 Batch A (`app_version`, `anime_count`, `library_paths_count`, `poster_wall_columns`, `lan_enabled`, `is_local_client`, `active_theme_label`, `mal_connected`, `ffmpeg_ready`, `discord_enabled`).

---

## 1. Adaptasi Referensi ke Arsitektur AniBase (`AGENTS.md`)

Kedua referensi (Ref 1: Three.js + GSAP 3D Horizon Journey; Ref 2: GSAP Curtain-Reveal Cinematic Footer) diadaptasi penuh ke arsitektur **local-first, zero-CDN, Vanilla WebGL2 + Vanilla ES6+ + `--v2-*` tokens** seperti pola [studio-canvas.js](file:///home/anzu/Documents/Coding%20Project/anibase-local/static/js/studio-canvas.js):

| Elemen Referensi | Versi Referensi (Ditolak / Diganti) | Adaptasi AniBase v2 (Offline & Patuh `AGENTS.md`) |
| --- | --- | --- |
| **3D Engine** | `three` + `EffectComposer` + `UnrealBloomPass` (~700 KB, React/npm) | **Pure Vanilla WebGL2 (`#version 300 es`)** di `static/js/about-canvas.js` (< 12 KB, 0 dependency, 100% offline): 3 layer starfield/dust berputar sesuai kedalaman, bidang nebula bergelombang (vertex + fragment shader), 4 siluet horizon/pegunungan berlapis dengan fog eksponensial ke `--v2-canvas`, atmospheric rim glow, dan soft additive glow tanpa overhead multi-pass bloom berat. |
| **Scroll Engine & Timeline** | `gsap` + `ScrollTrigger` (npm/React) | **Pure Vanilla JS Scroll-Scrub Engine** di `static/js/about.js`: kamera 3D teredam inersia (`lerp 0.06`, floating halus saat diam), scroll progress bar real-time (`SCROLL` + fill track + counter `01 / 04` `tabular-nums`), split-char entrance `AniBase` via WAAPI (tanpa meninggalkan `fill: forwards`), curtain scroll scrub, dan magnetic pill pull (`lerp` + spring return). |
| **Warna & Tema** | Hardcoded `0x0033ff`, `0xff0066`, `0x1a1a2e`, `oklch` Tailwind | **100% dinamis dari `--v2-*` (`core.css`)**: `about-canvas.js` membaca `--v2-canvas`, `--v2-surface`, `--v2-accent`, `--v2-accent-bright`, `--v2-ink` via `getComputedStyle` + `MutationObserver` pada `data-theme`, sehingga nebula, atmosfer, bintang aksen, dan grid beradaptasi otomatis ke **4 tema** (Dark Blue, Dark Green, Dark Orange, Crimson Rose). |
| **Tipografi** | Google Fonts `Plus Jakarta Sans` CDN | **Offline `Neue Montreal` (`--font-sans`)** yang sudah dibundel lokal di `static/fonts/neue-montreal/`. |
| **Copy & Slogan** | `HORIZON / COSMOS / INFINITY`, `Where vision meets reality`, `SOBERS`, `Accountability Redefined`, `Download iOS`, `Crafted with ❤ by Volvox` | **100% copy faktual terverifikasi dari M8** (Capabilities `01`–`07`, Local & Privacy 3 pernyataan terverifikasi, Architecture 6 baris stack nyata, `MIT License`, tanpa emoji OS, tanpa slogan slop). |
| **Poster Library** | Tidak ada di Ref 1/2 | **Opsional (pilihan desain §6):** Dinding/kartu poster nyata library (dari `poster_wall_columns` `/poster/...`) dapat melayang halus dalam kedalaman 3D di atas horizon atau dipakai sebagai strip aksen di Act 2, dengan fallback murni cosmos/horizon saat library kosong. |

---

## 2. Arsitektur 3 Babak (3-Act Cinematic Scroll Experience)

```
#anibaseTopbar (fixed/floating global shell — "About" tersembunyi)
────────────────────────────────────────────────────────────────────────────────

[FIXED LAYER 0] <canvas id="aboutWebglCanvas"> (position: fixed; inset: 0; z-index: 0)
  WebGL2 3D Perspective Camera (FOV 65°) — terbang maju sepanjang sumbu Z saat scroll:
  • 3-layer twinkling starfield (3.000 partikel desktop, rotasi halus per depth)
  • Undulating nebula wave shader (warna dari --v2-accent & --v2-accent-bright)
  • 4 layered horizon / mountain ridge silhouettes (z = -60, -110, -165, -230)
    dengan fog eksponensial menyatu mulus ke var(--v2-canvas)
  • Atmospheric dome rim glow halus di cakrawala
  • Auto-pause saat tab tersembunyi / saat tertutup penuh oleh Act 2 / reduced-motion

[FIXED HUD] .about-scroll-hud (kiri/bawah layar — tampil saat Act 1–2, memudar di Act 3)
  • Kiri vertikal (desktop >1024px): label halus "ANIBASE" + titik/garis indeks aktif
  • Bawah kanan/tengah: "SCROLL" + progress track (fill var(--v2-accent-bright)) + "01 / 04" (tabular-nums)

════════════════════════════════════════════════════════════════════════════════
ACT 1 — 3D DEPTH JOURNEY (.about-journey, z-index: 2, transparan di atas WebGL2)
════════════════════════════════════════════════════════════════════════════════
  ├── Beat 01 (.about-beat, min-height: 100svh) — Camera Z: +120 → +35
  │     • Eyebrow: ABOUT
  │     • Giant Split-Char Wordmark: <h1 class="about-wordmark">AniBase</h1> + v1.6.0
  │       (clamp(64px, 10vw, 152px), entrance stagger per huruf lewat WAAPI)
  │     • Lead (2 kalimat terverifikasi M8)
  │     • Actions (>=44px): [Open Library (solid --v2-ink)]   Settings → (localhost only)
  │     • Runtime & Library Stat Strip (var(--v2-glass-bg-strong), 4 kolom tabular-nums,
  │       status MAL & FFmpeg netral tanpa amber)
  │     • Bottom viewport cue: "Scroll down ↓" (#aboutScrollCue, memudar saat scroll)
  │
  └── Beat 02 (.about-beat-depth, min-height: 95svh) — Camera Z: +35 → -120
        (Kamera menukik melewati lapisan pegunungan/cakrawala & nebula!)
        • Eyebrow: LOCAL & PRIVACY  /  <h2>Local by default</h2>
        • 3 pernyataan besar terverifikasi (No account / LAN optional / Sign-ins stay local)
          tampil bersih di atas ruang 3D yang dalam (readability dijaga soft radial scrim)

════════════════════════════════════════════════════════════════════════════════
ACT 2 — SOLID EDITORIAL SHEET (.about-editorial-sheet, z-index: 3, bg: var(--v2-canvas))
  (Lembar solid menggeser naik menutup kanvas 3D dengan edge fade atas yang halus;
   rAF WebGL2 otomatis tidur/pause penuh ketika lembar ini menutupi seluruh viewport!)
════════════════════════════════════════════════════════════════════════════════
  ├── Capabilities (#about-capabilities) — 2-kolom: kiri sticky, kanan daftar hairline 01–07
  └── Architecture (#about-architecture) — 2-kolom: kiri sticky, kanan tabel key-value 6 baris

════════════════════════════════════════════════════════════════════════════════
ACT 3 — CURTAIN-REVEAL CINEMATIC CLOSING (Ref 2, .about-curtain-wrap, z-index: 4)
  (Wrapper flow 100svh dengan clip-path: polygon(0 0, 100% 0, 100% 100%, 0 100%);
   saat Act 2 berakhir dan bergerak ke atas, jendela clip-path membuka stage fixed di bawahnya!)
════════════════════════════════════════════════════════════════════════════════
  <footer class="about-curtain-stage"> (position: fixed; inset: 0; bg: var(--v2-canvas))
  ├── Subtle theme-adaptive grid (60px × 60px, masked top/bottom, --v2-ink @ 4%)
  ├── Controlled breathing accent glow (color-mix --v2-accent 11%, tanpa neon berlebihan)
  ├── Giant stroked background wordmark "ANIBASE" (20vw, transparent + stroke + top gradient)
  │     scroll-scrub: translate3d(0, 10vh -> 0, 0) scale(0.86 -> 1) opacity(0.25 -> 1)
  ├── Subtle factual ticker band di atas curtain (sedikit miring -1.5deg, pause on hover,
  │     berhenti di reduced-motion):
  │     "LOCAL-FIRST · ANILIST · PLYR · FFMPEG · ANISKIP · MYANIMELIST · LAN STREAMING"
  ├── Center Stage:
  │     • Metallic-gradient heading: "Your library, ready." (gradient --v2-ink -> 42% ink)
  │     • Magnetic Glass Pills (.about-magnetic-pill, >=44px, pull & spring return di desktop):
  │       [Open Library]  [Settings (localhost only)]  [Movies]  [Schedule]
  └── Bottom Colophon Bar:
        • Kiri: "AniBase · v1.6.0 · MIT License" (tabular-nums)
        • Kanan: Magnetic Circular Button [↑] ("Back to top", href="#aboutTop", 48×48px)
```

---

## 3. Detail Teknis & Kontrol Kualitas

### 3.1 Mesin WebGL2 (`static/js/about-canvas.js`)
- **Zero external library:** `#version 300 es` (fallback graceful ke CSS gradient halus bila WebGL2 tidak tersedia atau context lost).
- **4 Pass Ringan dalam 1 WebGL2 Context (tanpa FBO bloom berat, 60fps mulus):**
  1. **Nebula Wave Plane:** Grid vertex bergelombang pelan (`sin/cos` time + camera Z), warna gradient 2-stop dari `--v2-accent` & `--v2-accent-bright` di atas `--v2-canvas` (opacity terkendali ~0.24 agar tidak menyilaukan atau merusak kontras teks).
  2. **Atmospheric Horizon Rim:** Quad/dome glow tipis tepat di garis cakrawala yang berdenyut sangat pelan.
  3. **3-Layer Starfield (`gl.POINTS`):** 3 kedalaman (near/mid/far) dengan ukuran perspektif, soft circular falloff + subtle twinkle, mayoritas putih hangat/dingin (`--v2-ink`) + ~15% aksen halus (`--v2-accent-bright`).
  4. **4-Layer Parallax Mountain / Horizon Ridges:** 4 mesh poligon prosedural deterministik (seeded PRNG — bukan `Math.random()` liar sehingga bentuk cakrawala selalu estetis setiap load!) pada kedalaman Z berbeda (`-60`, `-110`, `-165`, `-230`), diwarnai bertahap antara `--v2-surface`, `--v2-canvas`, dan sedikit tint `--v2-accent` di punggung bukit terjauh, plus jarak fog eksponensial ke `--v2-canvas`.
- **Kamera Smooth Inertia:**
  - `targetCamZ` dan `targetCamY` dihitung dari progres scroll Act 1 (`0.0` → `1.0`), lalu diredam tiap frame (`cam += (target - cam) * 0.06`) dengan subtle float (`sin(t * 0.18)`).
  - **Smart Power Sleep:** Jika `scrollY` sudah masuk penuh ke Act 2 (kanvas tertutup lembar solid `--v2-canvas`) atau `document.hidden === true`, loop `requestAnimationFrame` **berhenti total** (`0% GPU/CPU`) dan langsung bangun lagi saat user scroll kembali ke atas!
- **Live 4-Theme Sync:** `MutationObserver` memantau atribut `data-theme` pada `<html>` dan langsung memperbarui warna uniform WebGL (`uCanvas`, `uSurface`, `uAccent`, `uAccentBright`, `uInk`) tanpa reload halaman.

### 3.2 Scroll HUD, Curtain Scrub & Magnetic Pills (`static/js/about.js`)
- **Split-Char Entrance:** Membungkus huruf `AniBase` (`aria-label="AniBase"`, span `aria-hidden="true"` agar screen reader membacanya sebagai satu kata utuh!) dan menganimasikan kemunculan naik satu kali dengan WAAPI tanpa meninggalkan `fill: forwards` pada elemen ancestor glass.
- **Scroll Progress HUD:** Menghitung `progress = clamp(scrollY / maxScroll, 0, 1)` dan section aktif (`01 / 04`..`04 / 04`: Overview, Privacy, Capabilities, Stack), memperbarui bar fill lewat `transform: scaleX(...)` (GPU-only, nol layout thrash).
- **Curtain Reveal Scrub (Act 3):** Saat `.about-curtain-wrap` mulai masuk viewport, hitung progres `0..1` dan gerakkan `.about-curtain-giant` (`translate3d` + `scale`) serta `.about-curtain-content` secara halus.
- **Magnetic Pills (Desktop Fine Pointer Only):** Listener `pointermove` / `pointerleave` pada `[data-magnetic]` memakai `lerp` + damped spring pada `transform: translate3d(x, y, 0)` (tanpa GSAP, tanpa `rotationX/Y` berlebihan agar teks tetap tajam), otomatis mati pada touch devices & `prefers-reduced-motion: reduce`.
- **Smooth Scroll:** Tetap memakai CSS `scroll-behavior: smooth` di dalam `@media (prefers-reduced-motion: no-preference)`.

### 3.3 Responsif, Touch, & `prefers-reduced-motion`
- **Desktop (`> 1024px`):** Pengalaman penuh 3 babak: WebGL2 3D camera flight + HUD kiri/bawah + Act 2 sticky editorial + Act 3 curtain reveal + magnetic pills.
- **Tablet (`<= 1024px`):** WebGL2 aktif dengan jumlah partikel lebih hemat (1.500 bintang), HUD kiri disembunyikan (hanya bar bawah ringkas), stat strip 2×2. Magnetic pull otomatis mati di layar sentuh `(hover: none)`.
- **Mobile (`<= 760px`):**
  - WebGL2 merender 1 frame horizon statis atau mode ringan (tanpa scroll camera scrub berat), atau fallback CSS gradient halus untuk menghemat baterai.
  - Curtain reveal beralih ke flow normal (`position: relative; clip-path: none; min-height: auto`) supaya footer tidak pernah terpotong pada layar pendek/landscape mobile.
  - Semua tombol & pill tetap `>= 44px`, nol overflow horizontal (`overflow-x: clip`), ticker/marquee horizontal dipotong rapi di dalam wrappernya.
- **`prefers-reduced-motion: reduce`:**
  - WebGL2 merender 1 frame statis yang rapi lalu **tidak menjalankan rAF loop**.
  - Split-char entrance langsung tampil penuh, nudge `Scroll down` mati, marquee berhenti, magnetic pull mati, CSS smooth scroll mati, curtain reveal tampil statis tanpa scrub.

### 3.4 Kontrak `AGENTS.md` yang Dijaga
- **Satu Primary CTA solid:** Hanya `Open Library` di Beat 01 yang memakai solid `var(--v2-ink)` / `var(--v2-ink-dark)`; seluruh CTA di Act 3 Curtain memakai **dark glass magnetic pills** (`var(--v2-glass-bg)` + `--v2-glass-border`) sehingga selaras dengan Ref 2 dan mematuhi batas 1 solid Primary CTA (`AGENTS.md` §3).
- **No nested `backdrop-filter`:** Stat strip dan glass pills berada di atas kanvas/grid tanpa dibungkus ancestor yang punya `backdrop-filter` atau `opacity < 1`.
- **Status netral MAL & FFmpeg:** Tetap ikon + teks netral (`--v2-muted` / `--v2-ink`), **tanpa amber `#f59e0b`**.
- **Privasi LAN:** `Settings` tetap disembunyikan untuk klien LAN di Act 1 maupun Act 3, nol path disk / `USER_DATA_DIR` bocor.
- **Nol inline `<script>` / `style="..."` / `onclick`**, nol token v1 legacy, nol hardcoded hex di CSS.

---

## 4. Pecahan Batch Eksekusi

| Batch | Fokus | File yang Disentuh | Menyentuh Backend? | Risiko |
| --- | --- | --- | --- | --- |
| **Batch 1** | **WebGL2 3D Parallax Engine (`about-canvas.js`) + Build Manifest** — Implementasi mesin WebGL2 `#version 300 es` (3-layer starfield, 4-layer procedural horizon ridges, nebula wave shader, atmospheric glow, damped Z-camera flight, 4-theme CSS variable sync + `MutationObserver`, auto-sleep rAF saat di Act 2/hidden, `webglcontextlost` recovery & static reduced-motion frame). Daftarkan `static/js/about-canvas.js` ke `REQUIRED_ASSETS` di `scripts/build_arch_linux.py`. | `static/js/about-canvas.js` (new), `scripts/build_arch_linux.py` | **Tidak** | Rendah — fallback CSS otomatis jika WebGL2 tidak didukung; rAF berhenti saat tidak terlihat. |
| **Batch 2** | **Template 3-Babak + CSS v2 + Scroll/Curtain/Magnetic Controller** — Perbarui `templates/project-overview.html` ke struktur 3 babak (Act 1 WebGL Journey Beat 01–02, Act 2 Solid Editorial Sheet Capabilities & Architecture, Act 3 Curtain-Reveal Closing + Scroll HUD). Tulis ulang `static/css/about.css` (`?v=7`, 100% `--v2-*` tokens, nol hardcoded hex, nol legacy token) & perbarui `static/js/about.js` (`?v=2`: koneksi kamera scroll ke `about-canvas.js`, split-char WAAPI, Scroll HUD `01 / 04`, curtain scrub, magnetic pills, touch/mobile/reduced-motion guards). | `templates/project-overview.html`, `static/css/about.css`, `static/js/about.js` | **Tidak** | Sedang — perlu memastikan `clip-path` curtain & `position: sticky` Act 2 bekerja mulus tanpa overlap dengan `#anibaseTopbar` atau scroll glitch di mobile. |
| **Batch 3** | **Tests & Verifikasi Penuh** — Perbarui `tests/test_about.py` (cek `#aboutWebglCanvas`, `#aboutScrollHud`, `.about-curtain-wrap`, `about-canvas.js` di HTML & `REQUIRED_ASSETS`, audit CSS nol hex/legacy token & balanced braces), jalankan `node --check` pada `about-canvas.js` & `about.js`, jalankan `test_about`, `test_seo_meta`, `test_security_b2`, `test_routes_and_hygiene_b8`, dan `scripts/release_check.py --project-only`. Update status plan ke `implemented`. | `tests/test_about.py`, `docs/m10-about-webgl-curtain-plan.md` | **Tidak** | Sangat rendah. |

---

## 5. Yang Sengaja TIDAK Diubah
- Backend `_build_about_context()` di `anibase/web/routes_pages.py` (sudah lengkap, aman, read-only, dan teruji di M8 Batch A).
- Seluruh copy faktual terverifikasi dari M8 (Capabilities `01`–`07`, Local & Privacy 3 pernyataan, Architecture 6 baris stack nyata, `MIT License`).
- Global topbar (`base.html`), `support-pages.css` decoupling, dan tidak menambahkan dependency eksternal (`three`, `gsap`, `tailwindcss`, Google Fonts).

---

## 6. Pilihan Desain (Terkonfirmasi User) & Progres

1. **Elemen Visual di Ruang 3D Act 1:** **Opsi A — Pure Cosmos + Horizon Ridges + Nebula** (starfield 3 lapis + nebula tema + 4 siluet pegunungan berlapis dengan kamera terbang maju).
2. **Marquee / Ticker di Act 3 Curtain Closing:** **Opsi A — Sertakan strip ticker faktual halus** (`LOCAL-FIRST · ANILIST · PLYR · FFMPEG · ANISKIP · MYANIMELIST · LAN STREAMING · 4 ACCENT THEMES`, miring halus `-1.5deg`, pause saat hover, berhenti di `prefers-reduced-motion`).

### Progres Implementasi (Revisi Final — Full-Page Curtain-Reveal)
- **Pivot atas arahan user:** Mengganti WebGL2 cosmos (`about-canvas.js` dihapus & dilepas dari `REQUIRED_ASSETS`) dengan rangkaian penuh **Curtain-Reveal (`clip-path` + `position: fixed`)** bergaya `CinematicFooter` di seluruh halaman About:
  - **Curtain 01 (Opening Hero):** Breathing theme aurora + 60px hairline grid + giant stroked `ANIBASE` + metallic-glow wordmark `AniBase` + stat strip `var(--v2-glass-bg-strong)` + `Scroll down ↓` cue.
  - **Curtain 02 (Local & Privacy):** Terbuka tepat di bawah Hero dengan giant stroked `LOCAL`, aurora, grid, dan 3 kartu pernyataan terverifikasi dengan stagger scroll scrub.
  - **Editorial Sheet (Capabilities `01`–`07` & Architecture):** Lembar solid `var(--v2-canvas)` dengan `body.about-body { overflow-x: clip; }` sehingga `position: sticky` kolom kiri bekerja penuh.
  - **Curtain 03 (Cinematic Closing Footer):** Giant stroked `ANIBASE` (`25vw`), diagonal sleek glass marquee (`-rotate-2`), metallic-glow `Your library, ready.`, **3D-tilting Elastic Spring Magnetic Glass Pills** (`perspective` + `rotateX`/`rotateY` + elastic bounce-back murni Vanilla JS), dan bottom bar 3 bagian (`© 2026 AniBase · MIT License` | pill `[AniBase SVG] AniBase · vX.Y.Z` | tombol circular magnetic `Back to top ↑`).
- **Cache-busters & Verifikasi:** `about.css?v=8` (100% `--v2-*`, 0 hex, 0 rgb/rgba, 0 legacy token), `about.js?v=3` (`node --check` lulus), `tests/test_about.py` + `scripts/release_check.py --project-only` lulus.
