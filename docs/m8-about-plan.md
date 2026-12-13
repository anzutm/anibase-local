---
status: completed
---

# About Surface Audit & v2 Redesign Plan

Date: 13 December 2026
Status: `completed` — Batch A & B selesai, disempurnakan dengan Curtain-Reveal + Glow/Accent (M10/M11), dikonfirmasi secara visual oleh user, dan dipindahkan ke Locked v2 di `AGENTS.md`
Surface:
- **About (`/about`):** `templates/project-overview.html`, `static/css/about.css` (full delete & rewrite from scratch in v2), `static/js/about.js` (new — ringan, khusus parallax dinding poster hero & fade-out `Scroll down`)
- **Related Shell / Legacy Cleanup:** `templates/base.html` (`support-pages.css` guard L82), `static/css/support-pages.css` (L181 `.support-page.about-body > main` cleanup)
- **Backend:** `anibase/web/routes_pages.py` (`about()` at L280–281)
- **Tests & Build:** `tests/test_about.py` (new, di Batch A), `tests/test_seo_meta.py`, `tests/test_security_b2.py`, `tests/test_routes_and_hygiene_b8.py`, `scripts/build_arch_linux.py` (`REQUIRED_ASSETS` — tambahkan `static/js/about.js`)

> **Catatan konteks:** Rencana ini menarget halaman **About** (`templates/project-overview.html`, `static/css/about.css`, route `/about`), satu-satunya surface v1 yang tersisa di `AGENTS.md` §5.

---

## Scope & Design Decisions

- **Full CSS rewrite:** Seluruh **1.104 baris** `static/css/about.css` (0 token `--v2-*`, 4 referensi token v1 terlarang `--primary-hover`/`--cyan`, 35 hardcoded hex termasuk `#06080d !important` yang menabrak Palette D `#141414`, 55 hardcoded `rgba()`) dihapus total dan ditulis ulang dari nol memakai token `--v2-*` (`static/css/core.css`).
- **Full copy rewrite (anti-slop & terverifikasi di kode):** Seluruh teks di `templates/project-overview.html` dirombak total berdasarkan fakta yang sudah diverifikasi langsung di kode (§3.1) — menghapus seluruh frasa marketing generik, em-dash berlebihan, 4 fake UI mockups, ambient glow blob, 22 decorative dots/chips, fakta usang (`"3 Obsidian Themes"`), penyebutan istilah internal (`action token`), nama situs provider unduhan, serta duplikasi primary CTA.
- **Full-Viewport Hero Opening dengan Dinding Poster Nyata (`min-height: 100svh`):**
  - Latar hero menampilkan **12–18 poster nyata** dari library pengguna dalam **3 kolom redup** (URL dikirim backend lewat helper poster yang sama dengan Home: `get_anime()` → `url_for("poster", anime_name=...)`, tanpa path disk), dengan **parallax khusus di hero saja** (`~0.12x / 0.22x / 0.32x` per kolom memakai GPU `translate3d` dalam auto-sleeping `requestAnimationFrame` di `static/js/about.js`), dan **mask gradien** halus ke `var(--v2-canvas)` di tepi kiri/kanan serta bawah.
  - **Library kosong fallback:** Tanpa kolom poster — hanya wordmark + konten masthead bersih di atas `var(--v2-canvas)`.
  - **Wordmark & Versi:** `<h1>AniBase</h1>` tampil sebagai wordmark besar `clamp(64px, 9vw, 140px)` dalam `Neue Montreal` (`--font-sans`), dengan label versi kecil (`v{{ app_version }}`, `tabular-nums`) di sampingnya.
  - **CTA Hero:** Tepat **1 primary CTA solid** (`Open Library`, `var(--v2-ink)` + `var(--v2-ink-dark)`) + **1 tautan teks sekunder** (`Settings`). `Schedule` dan `MAL Profile` dihapus dari hero karena sudah ada di `#anibaseTopbar`.
  - **Runtime & Library Stat Strip:** Memakai permukaan `var(--v2-glass-bg-strong)` agar tetap terbaca tajam di atas dinding poster redup, dengan `tabular-nums` pada angka dan versi.
  - **`Scroll down` cue:** Tautan anchor `<a href="#about-capabilities" id="aboutScrollCue">` di bagian paling bawah layar pertama (`Scroll down` + panah bawah SVG `14×14`, `stroke="currentColor"`), memudar halus saat user mulai scroll, dengan nudge vertikal lembut yang mati otomatis pada `prefers-reduced-motion: reduce`. **Smooth scroll** dilakukan murni lewat CSS (`html { scroll-behavior: smooth; }` di dalam `@media (prefers-reduced-motion: no-preference)`), **bukan** lewat JavaScript.
- **Section Bawah (Sticky Left + Content Right, Tanpa Parallax):**
  - **Capabilities (`01`–`07`), Local & Privacy (3 pernyataan besar), dan Architecture (tabel key-value kecil)** memakai struktur 2 kolom di desktop: **eyebrow + `<h2>` sticky** di kolom kiri, isi di kolom kanan.
  - **Parallax HANYA di hero.** Section bawah tidak memiliki pergeseran parallax maupun scatter reveal.
- **Status Netral & Token Aksen Teks:**
  - Status `FFmpeg missing` / `MAL not connected` memakai **ikon SVG + teks netral** (`var(--v2-muted)` atau `var(--v2-ink)`), **BUKAN amber `#f59e0b`** (karena amber `#f59e0b` identik dengan warna aksen tema **Dark Orange**).
  - Teks aksen kecil memakai **`--v2-accent-text`** (dari Batch B warna), bukan `--v2-accent`. *(Catatan verifikasi: `--v2-accent-text` belum didefinisikan di `static/css/core.css` saat ini — lihat §5.1).*
- **Responsif & Aksesibilitas Penuh:**
  - Mendukung desktop, tablet (`<= 1024px`), dan mobile (`<= 760px`) termasuk perangkat layar sentuh.
  - Di `<= 760px`: dinding poster turun ke **1 kolom tanpa parallax** (atau wordmark saja jika poster/viewport sempit) tanpa overflow horizontal.
  - Parallax dimatikan otomatis pada layar sentuh/kecil (`(hover: none)` / `(pointer: coarse)` / `<= 768px`) dan saat `prefers-reduced-motion: reduce`.
  - Semua tombol dan tautan interaktif memiliki area sentuh minimal **`44px`**.
  - *Catatan kontrak `AGENTS.md` §3:* Pengecualian parallax khusus hero About dilakukan atas permintaan eksplisit user dan akan dicatat di `AGENTS.md` saat surface `About` dipindahkan ke Locked setelah konfirmasi visual.

---

## 1. Pre-Deletion Inventory (`about.css`, `project-overview.html`, `routes_pages.py`)

### 1.1 Cross-File / Cross-Page Selector & Asset Audit

Diverifikasi lewat grep menyeluruh di `templates/`, `static/`, `anibase/`, `scripts/`, dan `tests/`:

- **Zero selector `.about-*` dari `static/css/about.css` yang dipakai oleh template atau JS halaman lain.**
  - Catatan: `static/js/anime-hero-motion.js:197` mencari `.cinema-about-link` (milik `anime.html`), bukan bagian dari `about.css`.
- **Keterkaitan legacy `support-pages.css` (harus diputus):**
  - `templates/base.html:82` memuat `static/css/support-pages.css` untuk `request.endpoint in ['studio_page', 'seiyuu_page', 'schedule', 'about']`.
  - `templates/project-overview.html:2` memasang `{% block body_class %}support-page about-body{% endblock %}`.
  - `static/css/support-pages.css:4,12,170,176,181` menarget `.support-page` dan `.support-page.about-body > main` (memasang `--bg2: #03050a`, `--text`, dan `padding-top: 40px` legacy).
  - **Tindakan:** Hapus `'about'` dari `templates/base.html:82`, hapus kelas `support-page` dari `templates/project-overview.html`, dan hapus selector yatim `.support-page.about-body > main` di `static/css/support-pages.css:181`.
- **Build manifest (`scripts/build_arch_linux.py`):**
  - `templates/project-overview.html` (L53) dan `static/css/about.css` (L56) sudah tercatat di `REQUIRED_ASSETS`. File baru `static/js/about.js` ditambahkan ke `REQUIRED_ASSETS` di Batch B.

### 1.2 Current v1 Debt Summary

| File | Lines | `--v2-*` Tokens | Legacy Tokens | Hardcoded Hex | Hardcoded `rgba()` | Masalah Utama |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `static/css/about.css` | 1,104 | 0 | 4 (`--primary-hover`, `--cyan`) | 35 (`#06080d !important`, `#080b12`, `#080c15`, `#0b101d`, `#0f172a`, `#131c31`, `#38bdf8`, `#f1f5f9`, `#f8fafc`, `#ffffff`) | 55 | Menimpa kanvas Palette D `#141414` menjadi navy-black `#06080d`; membatasi outer shell `max-width: 1380px`; CTA primer memakai aksen bukan `var(--v2-ink)`; ~400+ baris khusus fake mockups & orbital diagram |
| `templates/project-overview.html` | 320 | — | — | — | — | 4 fake UI mockups + fake orbital diagram; 1 ambient glow blob; 22 decorative static dots/chips; fakta salah `"3 Obsidian Themes"`; klaim "files stay untouched" yang tidak akurat untuk fitur rename/import/delete; 2 primary CTA; copy penuh AI slop |
| `anibase/web/routes_pages.py` | 2 (`L280-281`) | — | — | — | — | `def about(): return render_template("project-overview.html")` — tidak mengirim data nyata aplikasi, poster library, ataupun status lokal |

### 1.3 IDs, Routes, Classes, & Test Contracts

| Hook / Contract | Referenced By | Must Preserve? | Notes |
| --- | --- | --- | --- |
| Route `GET /about` (endpoint `about`) | `routes_pages.py:280`, `base.html:116`, `page-transitions.js:54`, `test_security_b2.py:106,116`, `test_routes_and_hygiene_b8.py:132` | **Ya** | Route, nama endpoint, dan respons HTTP 200 tetap utuh. |
| Template path `templates/project-overview.html` | `routes_pages.py:281`, `test_seo_meta.py:66,83`, `scripts/build_arch_linux.py:53` | **Ya** | Isi dirombak total, nama file dipertahankan. |
| Stylesheet path `static/css/about.css` | `project-overview.html:8`, `scripts/build_arch_linux.py:56` | **Ya** | Isi dihapus & ditulis ulang dari nol, nama file dipertahankan (`?v=6`). |
| Poster image route `/poster/<path:anime_name>` (endpoint `poster`) | `routes_api.py:446`, `library_routes.py:362`, `routes_pages.py:231`, `helpers.py:1127` | **Ya** | Dipakai ulang untuk dinding poster hero (sama seperti Home & Settings), tanpa mengirim path disk lokal. |
| `{% block meta_description %}` & `<h1` | `tests/test_seo_meta.py:66,75,83,94` | **Ya** | Wajib ada `{% block meta_description %}` dan minimal satu `<h1>`. |
| Topbar active-page omission (`request.path != '/about'`) | `templates/base.html:116` | **Ya** | Sudah sesuai `AGENTS.md` §3 (link `About` disembunyikan saat di `/about`). |
| Global template context (`current_theme`, `mal_authenticated`, `os_platform`, `is_linux`, `action_token`) | `anibase/web/helpers.py:154,328,343,353` | **Ya** | Tersedia otomatis di semua template yang extends `base.html`. |
| Selector lama `.about-*` & `.support-page` di `project-overview.html` | Hanya internal `project-overview.html` & `about.css` | **Tidak** | Aman dihapus seluruhnya saat rewrite v2. |

### 1.4 Reusable v2 Patterns vs New About-Specific Components

| Component | Reuse Pattern From | Implementation Approach |
| --- | --- | --- |
| Full-bleed outer shell + equal edges | `settings.css`, `mal-profile.css`, `movies-redesign.css` | `width: 100%`, `padding-inline: clamp(24px, 4.5vw, 64px)`, sejajar tepi kiri/kanan `#anibaseTopbar`; tanpa `max-width` cap di outer shell. |
| Primary CTA + ghost/text link | `settings.css`, `mal-profile.css`, `external-anime.css` | 1 solid `var(--v2-ink)` + `var(--v2-ink-dark)` (`Open Library`) + 1 tautan teks tenang (`Settings`), minimal `44px` area sentuh. |
| Full-width stat strip on strong glass | `settings.html:19-39`, `mal_profile.html` stat strip | 4 kolom dipisah hairline `color-mix(in srgb, var(--v2-glass-border) 60%, transparent)`, latar `var(--v2-glass-bg-strong)` agar terbaca jelas di atas poster hero; `tabular-nums` pada angka dan versi. |
| Sticky left heading + right editorial stream | `seiyuu.css` / `settings.css` sticky rail pattern | Eyebrow + `<h2>` sticky (`position: sticky; top: 96px`) di kolom kiri; konten di kolom kanan (daftar hairline bernomor `01`–`07`, 3 pernyataan besar Local & Privacy, tabel key-value kecil Architecture). |
| Poster defensive CSS | `AGENTS.md` §3, `home.css`, `movies-redesign.css` | Frame `overflow: hidden; contain: layout paint; aspect-ratio: 2/3; background: var(--v2-surface)`, `<img>` `font-size: 0; color: transparent;` + fallback `.is-broken` bersih. |
| Quiet colophon footer | `mal_profile.html:368-374`, `movies.html`, `external_anime.html` | Baris colophon di bawah hairline: kiri `AniBase · v{{ app_version }} · MIT License`, kanan anchor `Back to top ↑` (`href="#aboutTop"`). |
| **New (About-specific)** | — | **1) Full-Viewport Hero Poster Wall (`min-height: 100svh`):** 12–18 poster nyata dalam 3 kolom redup, parallax khusus hero `~0.12 / 0.22 / 0.32x` (GPU `translate3d`, rAF auto-sleep di `static/js/about.js`), mask gradien ke `var(--v2-canvas)` di tepi dan bawah; fallback wordmark-only saat library kosong; 1 kolom tanpa parallax (atau wordmark-only) di `<= 760px`.<br>**2) Giant Editorial Wordmark (`<h1>AniBase</h1>`):** `clamp(64px, 9vw, 140px)` di `Neue Montreal` dengan versi kecil `tabular-nums` di sampingnya.<br>**3) `Scroll down` Anchor Cue (`#aboutScrollCue`):** Di tepi bawah hero, memudar saat scroll, smooth scroll lewat CSS `scroll-behavior` berguard `prefers-reduced-motion`. |

---

## 2. Complete UI States Matrix

Halaman About adalah server-rendered (SSR) read-only dan tidak melakukan request jaringan eksternal saat dimuat.

| State | Kondisi Pemicu | Tampilan yang Diharapkan | Catatan Keamanan / Fallback |
| --- | --- | --- | --- |
| **1. Data penuh (Host / Localhost)** | Library sudah diindeks (`anime_count > 0`), akses dari `127.0.0.1` / Desktop App | Hero menampilkan dinding 12–18 poster nyata dalam 3 kolom redup + parallax (`0.12 / 0.22 / 0.32x`), wordmark `AniBase` + `v1.6.0`, CTA `Open Library` + tautan `Settings`, stat strip di atas `var(--v2-glass-bg-strong)` (`Version`, `Library`, `Runtime`, `Integrations`), dan `Scroll down ↓` di tepi bawah viewport pertama. | Poster dimuat lewat `/poster/<anime_name>`, bukan path disk. Tidak ada API eksternal saat render. |
| **2. Library kosong / baru setup** | `anime_count == 0` atau `poster_wall` kosong | **Fallback wordmark saja** di atas `var(--v2-canvas)` tanpa elemen kolom poster kosong. Stat strip menampilkan `0 anime` (dan `No folders configured` bila `library_paths_count == 0`). Tautan `Settings` tetap terlihat jelas. | Tidak menampilkan kotak poster rusak atau placeholder palsu. |
| **3. Akses dari klien LAN (`not is_local_request()`)** | Perangkat lain di jaringan lokal membuka `http://<ip>:5000/about` | Stat strip menampilkan `Runtime: LAN Client` dan jumlah anime tanpa membocorkan jumlah/path folder host atau `USER_DATA_DIR`. Poster tetap hanya lewat route `/poster/<anime_name>` yang sudah ada. Tautan `Settings` dapat disembunyikan atau ditandai host-only karena `/settings` diproteksi `@host_only`. | **Privasi LAN wajib:** Tidak boleh ada path filesystem host atau `USER_DATA_DIR` di HTML/context. |
| **4. Integrasi belum terhubung / FFmpeg belum terpasang** | `mal_authenticated == False` dan/atau `ffmpeg_ready == False` | Stat strip menampilkan **ikon SVG + teks netral** (`var(--v2-muted)` atau `var(--v2-ink)`), misalnya `MAL not connected`, `FFmpeg not found` — **BUKAN warna amber `#f59e0b`** agar tidak bertabrakan dengan aksen tema Dark Orange. | Tidak memblokir render halaman. |
| **5. Error baca DB / Settings / Diagnostics (Fallback)** | `get_anime()`, `load_settings()`, atau `get_media_dependency_diagnostics()` melempar exception | `about()` menangkap error per sumber dengan `try/except`, mencatat warning lewat `app_log`, fallback `poster_wall = []` (wordmark-only), dan tetap merender HTTP 200 dengan nilai `—` (`stats_unavailable=True`). | `/about` tidak boleh 500 karena DB terkunci atau file settings rusak. |
| **6. Mobile (`<= 760px`), Layar Sentuh, & Reduced Motion** | `max-width: 760px`, `(hover: none)`, `(pointer: coarse)`, atau `prefers-reduced-motion: reduce` | Parallax `translate3d` dimatikan otomatis di `static/js/about.js`. Di `<= 760px`: dinding poster turun ke **1 kolom redup tanpa parallax** (atau wordmark-only bila kosong/ringan), tanpa overflow horizontal, kolom section bawah tumpuk 1 kolom (sticky dimatikan), semua tombol/tautan `>= 44px`. Pada `prefers-reduced-motion: reduce`: nudge `Scroll down` & CSS `scroll-behavior: smooth` ikut dimatikan. | Menjaga kenyamanan sentuh dan aksesibilitas. |
| **7. Loading** | — (SSR) | Tidak diperlukan spinner/skeleton untuk teks; poster hero memakai `loading="lazy"`/`decoding="async"` dan frame `aspect-ratio: 2/3` berlatar `var(--v2-surface)` agar nol layout shift (CLS = 0). | Render instan di offline maupun online. |

---

## 3. Factual Verification & Full Copy Audit (`templates/project-overview.html`)

### 3.1 Hasil Verifikasi Fakta di Kode

Setiap klaim yang akan ditulis di halaman About diverifikasi langsung di kode sebelum masuk ke tabel copy:

| Klaim yang Diverifikasi | Status | Bukti File & Baris | Keputusan Copy |
| --- | --- | --- | --- |
| **Apakah AniBase me-rename, memindahkan, atau menghapus file video?** | **YA (TERBUKTI)** | • `anibase/watcher.py:331-347` (`_move_file_atomically`): Auto Import memindahkan/rename file ke folder anime (`os.rename` L334; lintas-filesystem `shutil.copy2` + `os.replace` + `os.unlink` L343–347).<br>• `anibase/download_manager.py:968, 1025`: Download Hub menaruh file via `os.replace(temp_path, save_path)` L968 dan `os.remove(save_path)` saat gagal/batal L1025.<br>• `anibase/web/api/library_routes.py:524, 588-590`: Hapus movie (`os.remove` L524) dan hapus folder anime (`shutil.rmtree` L588–590) atas tindakan eksplisit pengguna. | **DILARANG** memakai `"read-only"` atau `"tanpa mengubah file"`. Pakai: *"AniBase never re-encodes or alters video content. Renaming and importing happen only when you start them."* |
| **Apakah token MAL benar terenkripsi?** | **YA (TERBUKTI)** | • `anibase/integrations/mal.py:51-53, 66-76`: `save_mal_auth()` memanggil `encrypt_auth_payload(auth_data)` L75 lalu `atomic_write_json_file(..., private=True)` L76; token plaintext lama otomatis dimigrasi saat dibaca L51–53.<br>• `anibase/crypto.py:79-108, 268-277`: Windows memakai DPAPI (`dpapi_v1`, `CryptProtectData`).<br>• `anibase/crypto.py:142-231, 282-290`: Linux/non-Windows memakai `portable_v2` (PBKDF2-HMAC-SHA256 + HMAC-SHA256 CTR + Encrypt-then-MAC) dengan master key 256-bit lokal di `USER_DATA_DIR/.vault_key` permission `0600`. | Terbukti terenkripsi di Windows & Linux. Kalimat final Local & Privacy #3: *"MyAnimeList tokens are encrypted on this computer (Windows DPAPI on Windows, local vault key on Linux) and stored with private file permissions."* |
| **Apakah LAN access default mati atau hidup?** | **MATI (`False`) (TERBUKTI)** | • `anibase/settings.py:40`: `"lan_access_enabled": False` pada `get_default_settings()`. | Tulis eksplisit sesuai kenyataan: *"LAN access is optional and off by default. Phones, tablets, and other computers on your network can watch when enabled. Settings and folder changes stay on this computer."* |
| **Sumber versi (`APP_VERSION`)** | **TERBUKTI** | • `anibase/constants.py:10`: `APP_VERSION = "1.6.0"`. | Tampilkan `v{{ app_version }}` langsung dari `APP_VERSION` (jangan hardcode). |
| **Keberadaan `MIT License`** | **TERBUKTI** | • `LICENSE:1-21`: File `LICENSE` ada di root repo berisi `MIT License` (`Copyright (c) 2026 Fajar Adillah.`). | Sah menampilkan `MIT License` di colophon footer. |
| **Helper poster Home** | **TERBUKTI** | • `anibase/web/routes_pages.py:1141` (`index()` → `get_anime()`) & `routes_pages.py:230-231` / `helpers.py:1127` (`url_for("poster", anime_name=...)` → `/poster/<path:anime_name>` di `routes_api.py:446` & `library_routes.py:362`). | `about()` mengambil 12–18 anime dari `get_anime()` dan membentuk URL poster lewat `url_for("poster", anime_name=...)`. |
| **Teknologi Desktop Shell, Tray, & Integrations** | **TERBUKTI** | • Desktop window: `pywebview` (`Edge WebView2` di Windows, `GTK / WebKit2GTK` atau `Qt` di Linux) — `anibase/desktop/shell.py:10, 57-70, 719-740`.<br>• System tray: `GTK AppIndicator3 / AyatanaAppIndicator3` & `PySide6 QSystemTrayIcon` — `tray_ui.py:526-528, 760, 1030-1091`.<br>• Updater: GitHub Releases updater — `anibase/desktop/updater.py`.<br>• Discord RPC: `pypresence` — `anibase/integrations/discord.py:50-54`, `requirements.txt:5`.<br>• Subtitles: `FFmpeg / ffprobe` + `SubtitlesOctopus` (WASM) — `anibase/ffmpeg.py`, `static/vendor/subtitles-octopus/`. | Semua baris tabel **Architecture** ditulis persis sesuai modul nyata di atas. |
| **Token `--v2-accent-text` di `static/css/core.css`** | **BELUM ADA (PERLU CATATAN)** | • `static/css/core.css:364-462` dan `docs/m0color-inventory.md` hanya mendefinisikan `--v2-accent`, `--v2-accent-bright`, `--v2-accent-soft`, `--v2-accent-border`. Token `--v2-accent-text` dari Batch B warna belum ditambahkan ke `core.css`. | Lihat §5.1: definisikan `--v2-accent-text` lewat Batch B warna terlebih dahulu, atau gunakan fallback aman `var(--v2-accent-text, var(--v2-accent-bright))` jika About dikerjakan sebelum Batch B warna. |

### 3.2 Tabel Audit & Penggantian Copy Lengkap

| Lokasi Lama (Baris) | Teks Lama (Bermasalah) | Masalah | Usulan Pengganti Final (v2 Plain English) |
| --- | --- | --- | --- |
| L4 `<title>` | `Project Overview - AniBase` | Tidak konsisten dengan label nav `About` | `About - AniBase` |
| L5 `meta_description` | `AniBase turns your local video files into a private, cinematic anime streaming experience with smart metadata, MAL sync, download automation, and a floating mini player.` | AI slop (`cinematic anime streaming experience`, `smart metadata`) | `Local anime library manager and player with AniList metadata, subtitle support, MyAnimeList sync, and optional LAN streaming.` |
| L18–21 Eyebrow pill | `[•] Local-First Anime Cinema` | Static glowing dot melanggar `AGENTS.md` §3; slogan marketing | `ABOUT` (eyebrow uppercase polos, tanpa pill & tanpa dot) |
| L22 `<h1>` | `Your anime library, made cinematic.` | Slogan marketing + `<em>` gaya SaaS | Wordmark besar: `AniBase` + versi `v{{ app_version }}` (`tabular-nums`) di sampingnya |
| L23–25 Lede | `AniBase transforms the folders on your drive into a private, obsidian-glass streaming workspace—complete with...` | Hype (`transforms`, `obsidian-glass`), em-dash, terlalu panjang | `Local anime library manager and player for desktop and LAN. AniBase never re-encodes or alters video content. Renaming and importing happen only when you start them.` |
| L27–36 Hero buttons | `Explore Library` / `Airing Schedule` / `Open Settings` | `Explore` terasa promosi; `Schedule` sudah ada di topbar | 1 Primary solid: `Open Library` · 1 Text link: `Settings` (hapus `Schedule` & `MAL Profile`) |
| L40–78 Fake browser mockup | `Pick up your story.` / `Seamless episode switching...` / `Episode 08 • 14:40` / `Zero cloud lock-in` | **Dilarang** (`AGENTS.md` §4: no fake mockups) | **Hapus seluruh blok.** Ganti dengan **Dinding Poster Nyata** (12–18 poster dari library, 3 kolom redup parallax) + **Stat Strip** di atas `var(--v2-glass-bg-strong)` + cue **`Scroll down`** di bawah layar pertama. |
| L82–139 Principles + Everyday Flow | `From folder to screen, without the friction.` / `polish of a modern streaming platform` | Klise AI & redundan | **Hapus seluruh section redundan ini.** |
| L143–235 Capabilities Bento (6 kartu + 3 fake demos + 22 chip dots + `"3 Obsidian Themes"`) | `Everything important, nothing in the way.` / `Cinema Playback` / `8 of 12 episodes` / `MON TUE WED THU FRI` / `3 Obsidian Themes` | Fake mockups, chip-dot spam, fakta salah (`3` padahal `4` tema) | **Capabilities** (eyebrow `CAPABILITIES`, `<h2>What AniBase includes</h2>` sticky di kiri; daftar hairline bernomor **`01`–`07`** di kanan — satu kalimat + maks 3 label):<br>• **`01` Library & Playback:** *"Reads your anime and movie folders as they are. Plays with subtitles, intro and ending skip, a mini player, and handoff to VLC or mpv."* · Label: `Plyr · FFmpeg · AniSkip`<br>• **`02` Metadata & Discovery:** *"Posters, synopses, cast, studios, and trailers from AniList, with Jikan and Tenrai as fallbacks. Studio, Seiyuu, Movies, and External Anime pages, plus Ctrl+K search."* · Label: `AniList · Jikan · Tenrai`<br>• **`03` MyAnimeList Sync:** *"Optional. Updates your episode progress as you watch, holds updates while offline, and matches your list against local folders."* · Label: `OAuth 2.0 · Offline queue`<br>• **`04` Schedule & Alerts:** *"Weekly airing times in your timezone, with countdowns, library matching, a watchlist, and new-episode notifications."*<br>• **`05` Download Hub:** *"Searches configured providers, downloads episodes, and files them into matching anime folders. A folder watcher imports files you add yourself."*<br>• **`06` Backup & Maintenance:** *"Cache cleanup, database vacuum, and JSON export and restore for settings, history, mappings, and reviews."*<br>• **`07` Desktop & Appearance:** *"Native window for Linux and Windows with tray and update checks. Four accent themes. Optional Discord Rich Presence."* |
| L238–259 Private LAN (fake orbital + `action token` + em-dash) | `Private by design` / `Your home network. Your collection.` / `crafted...—never public cloud hosting` / `protected action tokens` | Fake orbital diagram, hype marketing, menyebut istilah internal `action tokens` | **Local & Privacy** (eyebrow `LOCAL & PRIVACY`, `<h2>Local by default</h2>` sticky di kiri; **3 pernyataan besar** di kanan):<br>1. **No account, no AniBase server.** *"Library data, thumbnails, and watch history live in the AniBase data folder on this computer. Outside requests are metadata lookups, update checks, and services you turn on."*<br>2. **LAN access is optional.** *"LAN access is off by default. Phones, tablets, and other computers on your network can watch when enabled. Settings and folder changes stay on this computer."*<br>3. **Sign-ins stay local.** *"MyAnimeList tokens are encrypted on this computer (Windows DPAPI on Windows, local vault key on Linux) and stored with private file permissions."* |
| L262–302 Architecture (6 boxed cards) | `Under the surface` / `Pragmatic stack, modular architecture.` | Klise AI & box-in-box | **Architecture** (eyebrow `ARCHITECTURE`, `<h2>Technical stack</h2>` sticky di kiri; **tabel key-value kecil** di kanan, 100% sesuai kode):<br>• `Backend` — `Python, Flask, Jinja2`<br>• `Database` — `SQLite, FTS5`<br>• `Playback & Subtitles` — `Plyr, FFmpeg, ffprobe, SubtitlesOctopus, AniSkip`<br>• `Metadata` — `AniList, Jikan, Tenrai`<br>• `Integrations` — `MyAnimeList OAuth 2.0, Discord Rich Presence (pypresence)`<br>• `Desktop & Tray` — `pywebview (Edge WebView2 on Windows, WebKit2GTK / Qt on Linux), GTK AppIndicator3 / PySide6 tray, GitHub Releases updater` |
| L305–318 Closing CTA | `A personal screening room. Not another platform.` + 2nd primary CTA `Enter AniBase` | AI slop ekstrem; melanggar aturan 1 primary CTA | **Hapus seluruh Closing CTA.** Ganti dengan **Quiet Colophon Footer**: kiri `AniBase · v{{ app_version }} · MIT License`, kanan `<a href="#aboutTop">Back to top ↑</a>`. |

---

## 4. Proposed New Page Structure & Execution Batches

### 4.1 Visual Structure (1-Page Hero Poster Wall Parallax + Sticky Editorial Sections)

```
#anibaseTopbar (fixed/floating global shell — link "About" otomatis disembunyikan)
────────────────────────────────────────────────────────────────────────────────
.about-page (#aboutTop, width: 100%)
│
├── 1. FULL-VIEWPORT HERO OPENING (.about-hero, min-height: 100svh)
│     [Backdrop: .about-poster-wall (jika poster_wall ada; jika kosong -> wordmark-only)]
│       ├── 3 kolom poster redup (12–18 poster nyata dari /poster/<anime_name>)
│       │     Col 1: data-parallax="0.12" · Col 2: data-parallax="0.22" · Col 3: data-parallax="0.32"
│       │     (GPU translate3d dalam auto-sleeping rAF; mati di <=768px / touch / reduced-motion)
│       │     (Di <=760px: 1 kolom redup tanpa parallax, atau wordmark-only)
│       └── Mask gradien halus ke var(--v2-canvas) di tepi kiri/kanan & bawah
│
│     [Foreground: .about-hero-inner, padding-inline: clamp(24px, 4.5vw, 64px)]
│       ├── Masthead (.about-header)
│       │     Eyebrow: ABOUT
│       │     Wordmark row: <h1 class="about-wordmark">AniBase</h1>  <span class="about-version">v1.6.0</span>
│       │                   (clamp(64px, 9vw, 140px) Neue Montreal)   (kecil, tabular-nums)
│       │     Lead (max-width: 60ch): 2–3 kalimat faktual
│       │     Actions (min-height 44px): [Open Library (solid --v2-ink)]   Settings → (text link)
│       │
│       ├── Runtime & Library Strip (.about-stat-strip, bg: var(--v2-glass-bg-strong))
│       │     Version    | Library                 | Runtime               | Integrations
│       │     v1.6.0     | 142 anime · 3 folders   | Localhost · LAN Off   | MAL Connected · FFmpeg Ready
│       │     (tabular-nums; status missing/disconnected netral --v2-muted/--v2-ink + SVG icon, BUKAN amber)
│       │
│       └── Bottom Viewport Cue (.about-scroll-cue, min-height 44px, margin-top: auto)
│             <a href="#about-capabilities" id="aboutScrollCue">
│               <span>Scroll down</span>  [↓ inline SVG 14×14, stroke="currentColor"]
│             </a>
│             (memudar halus saat scroll > 100px; nudge mati di reduced-motion; smooth scroll via CSS)
│
├── 2. SCROLL-DOWN EDITORIAL SECTIONS (.about-sections, padding-inline: clamp(24px, 4.5vw, 64px))
│     (TANPA PARALLAX — hanya hero yang punya parallax)
│     │
│     ├── Capabilities (#about-capabilities, 2-kolom: kiri sticky, kanan daftar hairline 01–07)
│     │     Left (sticky):  Eyebrow CAPABILITIES  +  <h2>What AniBase includes</h2>
│     │     Right:          01..07 borderless hairline rows (1 kalimat + maks 3 label)
│     │
│     ├── Local & Privacy (.about-section, 2-kolom: kiri sticky, kanan 3 pernyataan besar)
│     │     Left (sticky):  Eyebrow LOCAL & PRIVACY  +  <h2>Local by default</h2>
│     │     Right:          3 pernyataan besar (No account / LAN optional / Sign-ins local)
│     │
│     ├── Architecture (.about-section, 2-kolom: kiri sticky, kanan tabel key-value kecil)
│     │     Left (sticky):  Eyebrow ARCHITECTURE  +  <h2>Technical stack</h2>
│     │     Right:          6 baris key-value kecil (Backend / Database / Playback / Metadata / Integrations / Desktop)
│     │
│     └── Colophon Footer (.about-colophon — hairline top)
│           Left: AniBase · v1.6.0 · MIT License
│           Right: Back to top ↑ (anchor #aboutTop, min 44px touch target, smooth scroll via CSS)
```

### 4.2 Execution Batches (2 Batch Ringkas, Backend & Tes Terpisah di Batch A)

| Batch | Fokus | File yang Disentuh | Menyentuh Backend / Kontrak? | Risiko |
| --- | --- | --- | --- | --- |
| **Batch A** | **Backend read-only context untuk `/about` + unit tests (`tests/test_about.py`)** — Tambahkan helper aman di `anibase/web/routes_pages.py` untuk mengirim `app_version` (`APP_VERSION`), `anime_count`, `library_paths_count`, `poster_wall_columns` (12–18 URL poster nyata via `get_anime()` → `url_for("poster", anime_name=...)`, dibagi 3 kolom; kosong jika library kosong; tanpa path disk), `lan_enabled`, `is_local_client`, `active_theme_label`, `mal_connected`, `ffmpeg_ready`, `discord_enabled`, `stats_unavailable`. *(Tanpa `python_version`.)* `try/except` terpisah per sumber, tanpa panggilan jaringan, dan masking data host untuk klien LAN. Tambah `tests/test_about.py` yang menguji semua state backend, privasi LAN, poster `/poster/` tanpa path disk, dan fallback error. | `anibase/web/routes_pages.py`, `tests/test_about.py` (new) | **Ya (Backend + Tes)** — additive template context; route `/about` & HTTP 200 tidak berubah. | Rendah — fallback aman ke `—` dan `poster_wall_columns = []` jika DB/settings/diagnostics error. |
| **Batch B** | **Template + CSS + JS + Cleanup + Verifikasi (gabungan B & C)** —<br>1. Rombak total `templates/project-overview.html` sesuai struktur §4.1 dan tabel copy §3.2 (wordmark besar, 3-kolom poster wall + fallback wordmark, 1 primary CTA + 1 link `Settings`, stat strip `--v2-glass-bg-strong`, `Scroll down` cue, 3 section sticky-kiri, colophon `MIT License`).<br>2. Hapus `'about'` dari guard `templates/base.html:82`, hapus selector yatim `.support-page.about-body > main` di `static/css/support-pages.css:181`, naikkan cache-buster (`about.css?v=6`, `support-pages.css?v=9`, `about.js?v=1`).<br>3. Hapus seluruh 1.104 baris `static/css/about.css` dan tulis ulang dari nol (~300–360 baris v2 murni, 100% token `--v2-*`, CSS `scroll-behavior: smooth` dengan guard reduced-motion, `>= 44px` touch target, sticky left sections, responsif tablet & mobile).<br>4. Buat `static/js/about.js` (parallax khusus 3 kolom poster hero `~0.12 / 0.22 / 0.32x` via GPU `translate3d` + auto-sleeping rAF + fade-out `#aboutScrollCue`; mati di touch/`<=768px` & `prefers-reduced-motion: reduce`; **tanpa** JS smooth scroll & **tanpa** parallax di section bawah).<br>5. Daftarkan `static/js/about.js` ke `REQUIRED_ASSETS` di `scripts/build_arch_linux.py`.<br>6. Jalankan verifikasi (`node --check`, keseimbangan `{`/`}` CSS, `test_about`, `test_seo_meta`, `test_security_b2`, `test_routes_and_hygiene_b8`, dan inspeksi visual desktop/tablet/mobile di 4 tema). Update `docs/m8-about-plan.md` ke `completed` (dan pindahkan About ke Locked di `AGENTS.md` hanya setelah konfirmasi visual user). | `templates/project-overview.html`, `templates/base.html`, `static/css/support-pages.css`, `static/css/about.css`, `static/js/about.js` (new), `scripts/build_arch_linux.py`, `docs/m8-about-plan.md` | **Tidak** (kontrak `{% block meta_description %}`, `<h1>`, `/about`, dan `support-pages.css` untuk halaman lain tetap utuh). | Rendah — nol selector lintas halaman; auto-sleeping rAF tidur saat idle; tidak ada `fill: forwards` pada ancestor glass. |

---

## 5. Token `--v2-*`, 4-Theme Parity, Responsive & Test Plan

### 5.1 Token Mapping (`static/css/core.css`)

- **Kanvas & Permukaan:**
  - `var(--v2-canvas)` (`#141414`) untuk dasar halaman dan mask gradien tepi/bawah dinding poster hero.
  - `var(--v2-surface)` (`#1c1c1e`) untuk latar frame poster sebelum dimuat/fallback dan hover halus baris editorial.
  - `var(--v2-glass-bg-strong)` (`rgba(24, 24, 26, 0.88)`) untuk **stat strip** di hero agar kontras dan terbaca tajam di atas dinding poster redup.
- **Teks:**
  - `var(--v2-ink)` (`#f4f4f5`) untuk wordmark `<h1>`, heading, nilai utama, dan latar Primary CTA.
  - `var(--v2-ink-dark)` (`#09090b`) untuk teks Primary CTA di atas `var(--v2-ink)`.
  - `var(--v2-muted)` (`#98a2b3`) untuk eyebrow, deskripsi sekunder, metadata label `·`, dan teks status netral (`MAL not connected`, `FFmpeg not found`).
- **Teks Aksen Kecil & Aksen Interaktif:**
  - Teks aksen kecil (nomor indeks `01`–`07`, label versi/aksen halus, hover tautan) memakai **`var(--v2-accent-text)`** (dari Batch B warna), **bukan** `var(--v2-accent)`.
  - **Prasyarat verifikasi (`core.css`):** Saat ini `static/css/core.css:364-462` belum mendefinisikan `--v2-accent-text`. Jika Batch B warna dijalankan lebih dulu, `about.css` langsung memakai `var(--v2-accent-text)`. Jika About dieksekusi sebelum Batch B warna, gunakan `var(--v2-accent-text, var(--v2-accent-bright))` sementara agar keempat tema langsung berfungsi tanpa menciptakan token baru di `core.css` secara sepihak.
  - Focus ring (`:focus-visible`): `var(--v2-accent)` / `var(--v2-accent-bright)`.
- **Garis / Hairline:** `var(--v2-glass-border)` dan `color-mix(in srgb, var(--v2-glass-border) 60%, transparent)` — tidak membuat token border baru.
- **Status `FFmpeg not found` / `MAL not connected`:** **Ikon SVG + teks netral** (`var(--v2-muted)` atau `var(--v2-ink)`), **BUKAN amber `#f59e0b`**, karena amber sama persis dengan `--v2-accent` pada tema **Dark Orange**.
- **Zero legacy tokens & zero hardcoded surface/accent hex** di seluruh `static/css/about.css`.

### 5.2 4-Theme Parity Checklist

Semua 4 tema di `static/css/core.css` diverifikasi tanpa override per-tema di `about.css`:
1. **Dark Blue** (`:root`)
2. **Dark Green** (`[data-theme="dark-green"]`)
3. **Dark Orange** (`[data-theme="dark-orange"]`)
4. **Crimson Rose** (`[data-theme="dark-rose"]`)

Fokus cek visual & kontras di keempat tema:
- Primary CTA (`#09090b` di atas `#f4f4f5`) — rasio > 18:1.
- Stat strip di atas `var(--v2-glass-bg-strong)` tetap terbaca jelas di atas dinding poster hero.
- Status `FFmpeg not found` / `MAL not connected` tampil netral (ikon + teks) dan tidak tertukar dengan warna aksen tema Dark Orange maupun Crimson Rose.
- Teks aksen kecil memakai `--v2-accent-text` dengan kontras `>= 4.5:1`.

### 5.3 Responsive Breakpoints & Touch Devices

- **Desktop (`> 1024px`):**
  - `.about-hero`: `min-height: 100svh`, 3 kolom dinding poster redup dengan parallax `0.12 / 0.22 / 0.32x` + mask gradien ke `var(--v2-canvas)` di tepi kiri/kanan dan bawah.
  - `.about-hero-inner` & `.about-sections`: `width: 100%`, `padding-inline: clamp(24px, 4.5vw, 64px)` rata tepi `#anibaseTopbar`.
  - `.about-wordmark`: `clamp(64px, 9vw, 140px)` dengan versi kecil `tabular-nums` sejajar baseline/top.
  - `.about-stat-strip`: 4 kolom (`repeat(4, minmax(0, 1fr))`) berlatar `var(--v2-glass-bg-strong)`.
  - `.about-section` (Capabilities, Local & Privacy, Architecture): 2 kolom (`minmax(240px, 0.34fr) minmax(0, 1fr)`), kolom kiri `position: sticky; top: 96px; align-self: start`, **tanpa parallax**.
- **Tablet (`<= 1024px`):**
  - `.about-hero`: `min-height: 100svh`, padding `96px clamp(24px, 4.5vw, 48px) 24px`.
  - `.about-stat-strip`: 2×2 grid dengan hairline horizontal antar baris.
  - `.about-section`: tetap 2 kolom sedikit lebih rapat (`minmax(200px, 0.34fr) minmax(0, 1fr)`) dengan sticky kiri (atau turun ke 1 kolom jika tinggi viewport sempit).
  - Parallax dimatikan otomatis bila perangkat bertipe layar sentuh (`(hover: none)` / `(pointer: coarse)`).
- **Mobile (`<= 760px`):**
  - `.about-hero`: `min-height: 100svh`, `padding: 88px 20px 24px`, `overflow-x: clip`.
  - `.about-poster-wall`: turun ke **1 kolom poster redup tanpa parallax** (atau disembunyikan ke wordmark-only bila layar sangat sempit/berat), nol overflow horizontal.
  - `.about-stat-strip`: 2 kolom (1 kolom di `< 480px`) di atas `var(--v2-glass-bg-strong)`.
  - `.about-section`: tumpuk 1 kolom (`1fr`), `position: static` (sticky dimatikan agar tidak memakan ruang layar).
  - Semua tombol dan tautan (`Open Library`, `Settings`, `Scroll down`, `Back to top`) minimal **`44px`** tinggi/area sentuh.
- **Reduced Motion (`prefers-reduced-motion: reduce`):**
  - CSS `scroll-behavior: smooth` hanya aktif di dalam `@media (prefers-reduced-motion: no-preference)`.
  - Animasi nudge `Scroll down` dan seluruh transform parallax di `static/js/about.js` dimatikan otomatis.

### 5.4 Test & Verification Plan

1. **Unit tests baru (`tests/test_about.py`, dikerjakan di Batch A):**
   - `GET /about` dari localhost dengan library terisi: HTTP 200, merender `APP_VERSION`, jumlah anime terindeks, daftar URL poster lewat `/poster/...` (tanpa path disk lokal), status MAL & FFmpeg, satu primary CTA (`Open Library`) + tautan `Settings`, indikator `Scroll down` (`#aboutScrollCue` → `#about-capabilities`), dan `MIT License`.
   - `GET /about` dengan library kosong: HTTP 200, tidak merender elemen dinding poster (fallback wordmark-only), menampilkan `0 anime`.
   - `GET /about` dari klien LAN (`REMOTE_ADDR = 192.168.1.50`): menampilkan `LAN Client`, **tidak membocorkan** path folder library maupun `USER_DATA_DIR`, dan poster hanya berupa URL `/poster/...`.
   - `GET /about` saat DB/settings/diagnostics melempar exception: tetap HTTP 200 dengan fallback aman (`—`) dan tanpa crash.
   - Audit statis `static/css/about.css` (diaktifkan/diverifikasi di Batch B): keseimbangan kurung kurawal `{`/`}`, nol token v1 terlarang (`--bg`, `--bg2`, `--primary`, `--primary-hover`, `--cyan`, `--surface-glass`), memakai token `--v2-*`.
   - *(Sengaja tidak membuat test berbasis blacklist string AI slop lama karena rapuh dan tidak bernilai jangka panjang.)*
2. **Static JS check & Test regresi existing:**
   - `node --check static/js/about.js`
   - `.venv/bin/python -m unittest tests.test_about tests.test_seo_meta tests.test_security_b2 tests.test_routes_and_hygiene_b8 -v`
3. **Verifikasi visual lintas perangkat & tema:**
   - Cek **desktop, tablet (`<=1024px`), dan mobile (`<=760px`)** pada **4 tema** (Dark Blue, Dark Green, Dark Orange, Crimson Rose): pastikan hero pas 1 layar penuh dengan `Scroll down`, dinding poster ter-mask halus ke `var(--v2-canvas)`, stat strip terbaca jelas, sticky left bekerja rapi tanpa overlap, nol horizontal scroll, `>= 44px` target sentuh, dan `support-pages.css` tidak lagi dimuat di `/about`.

---

## 6. Explicitly NOT Changed & Rationale

| Item | Alasan Tidak Diubah |
| --- | --- |
| URL `/about` & nama endpoint `about` | Dipakai oleh `base.html`, `page-transitions.js`, `test_security_b2.py`, dan `test_routes_and_hygiene_b8.py`. |
| Nama file `templates/project-overview.html` & `static/css/about.css` | Tercatat di `scripts/build_arch_linux.py` (`REQUIRED_ASSETS`) dan `tests/test_seo_meta.py`. |
| Route `/poster/<path:anime_name>` | Sudah ada dan aman untuk penyajian poster lokal maupun LAN tanpa membocorkan path disk. |
| Logika topbar di `templates/base.html:116` (`{% if request.path != '/about' %}`) & `static/js/page-transitions.js:54` | Sudah mematuhi `AGENTS.md` §3 (halaman aktif tidak diulang di topbar, transisi halaman sudah terdaftar). |
| Tidak ada parallax di section bawah & tidak ada scatter reveal | Parallax dibatasi hanya pada 3 kolom poster hero agar fokus, tenang, dan ringan; section bawah tetap editorial sticky statis. |
| Tidak memakai JavaScript untuk smooth scroll | Smooth scroll ditangani CSS `scroll-behavior: smooth` di dalam `@media (prefers-reduced-motion: no-preference)`; `static/js/about.js` hanya menangani parallax hero & fade-out `#aboutScrollCue`. |
| Tidak mengirim `python_version` di konteks backend | Tidak ditampilkan di UI sehingga tidak perlu menambah field konteks yang tidak terpakai. |
| Tidak melakukan request jaringan saat `GET /about` | Update check GitHub & lookup metadata tetap di luar render `/about` agar halaman selalu instan saat offline maupun online. |
| Tidak menghapus `static/css/support-pages.css` secara keseluruhan | Masih dipakai oleh `studio_page`, `seiyuu_page`, dan `schedule` di `base.html:82` (surface terkunci). Hanya `'about'` dan selector `.support-page.about-body > main` yang dilepas. |

---

## 7. Progress

- **Batch A (done):** Ditambahkan `_build_about_context()` dan diperbarui `about()` di `anibase/web/routes_pages.py` (tanpa `python_version`, 12–18 poster nyata dalam 3 kolom lewat `/poster/<anime_name>`, masking `library_paths_count` untuk klien LAN, fallback aman per sumber data). Ditambahkan `tests/test_about.py` (4 test baru); seluruh 30 test (`test_about`, `test_seo_meta`, `test_security_b2`, `test_routes_and_hygiene_b8`) lulus.
- **Batch B (done):**
  - `templates/project-overview.html` ditulis ulang total (dinding 12–18 poster nyata 3 kolom + fallback wordmark-only, wordmark `clamp(64px, 9vw, 140px)` + versi `tabular-nums`, 1 primary CTA `Open Library` + 1 link `Settings` khusus localhost, stat strip di `var(--v2-glass-bg-strong)` dengan status MAL/FFmpeg netral, `#aboutScrollCue` `Scroll down`, 3 section sticky-kiri tanpa parallax, colophon `MIT License`).
  - `templates/base.html:82` & `static/css/support-pages.css:180-181`: melepas `'about'` dari `support-pages.css` (cache-buster `support-pages.css?v=9`, `about.css?v=6`, `about.js?v=1`).
  - `static/css/about.css` dihapus total (1.104 baris lama) dan ditulis ulang dari nol memakai 100% token `--v2-*` (`var(--v2-accent-text, var(--v2-accent-bright))`, nol hardcoded hex, nol legacy token v1, CSS `scroll-behavior: smooth` berguard `prefers-reduced-motion`, target sentuh `>=44px`, responsif desktop/tablet/mobile).
  - `static/js/about.js` (baru) menangani parallax 3 kolom poster hero saja (`0.12 / 0.22 / 0.32x`, `translate3d` auto-sleeping rAF, mati otomatis di touch/`<=768px`/reduced-motion), fade-out `#aboutScrollCue`, dan handler poster broken tanpa inline JS. Didaftarkan ke `REQUIRED_ASSETS` di `scripts/build_arch_linux.py`.
  - Verifikasi: `node --check static/js/about.js`, keseimbangan `{`/`}` CSS, 32/32 unit test (`test_about`, `test_seo_meta`, `test_security_b2`, `test_routes_and_hygiene_b8`), live SSR check `/about` (18 poster nyata `/poster/...` HTTP 200, tanpa `support-pages.css`), dan `scripts/release_check.py --project-only`. Catatan: verifikasi visual browser otomatis terblokir karena Chrome remote debugging belum aktif; menunggu pengecekan visual langsung oleh user pada 4 tema & responsif sebelum mengunci surface di `AGENTS.md`.
