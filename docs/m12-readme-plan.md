# M12 — README.md Copy Cleanup, Linux Setup Update & Contributors Removal Plan

- **Status:** `completed` (Batch A `README.md` & Batch B `scripts/setup_dev.sh` selesai)
- **Mode:** Audit read-only; belum ada perubahan pada `README.md` atau skrip.
- **Target utama:** `README.md`
- **Target opsional (terpisah di Batch B):** `scripts/setup_dev.sh` (jika ingin ikut membersihkan label `CachyOS` dan `gnome-shell-extension-appindicator` di output terminal skrip setup).
- **Acuan:** `AGENTS.md` (§1, §4, §6–§7), fakta terverifikasi dari `anibase/constants.py`, `anibase/settings.py`, `anibase/crypto.py`, `scripts/setup_dev.sh`, `scripts/build_arch_linux.py`, dan `scripts/build_windows.py`.

---

## 1. Keputusan Struktur & Layout (Tetap Dipertahankan)

Layout `README.md` saat ini **tidak diubah**:
- Header tengah: logo `static/favicon.ico` (`width="112"`), `# AniBase`, subjudul, 1 deskripsi singkat, 3 badge (`Releases`, `MIT`, `Python 3.12`), tautan navigasi cepat, dan 1 baris ringkasan `<sub>`.
- `## Preview`: 1 gambar utama (`Home.png`) + `<details>` berisi 2 tabel 2-kolom untuk 4 tangkapan layar lainnya.
- `## Features`: tabel 2-kolom (5 baris) + 1 baris ringkasan `<sub>`.
- `## Get started`: 3 langkah bernomor + 2 paragraf ringkas + `<details>` tips playback & lokasi data.
- `## Run from source`: `<details>` berisi subbagian `### On Linux (Arch Linux recommended)` dan `### On Windows`.
- `## Build a release`: `<details>` berisi perintah build lokal, output, pemulihan packaging, dan tabel opsi.
- **Dihapus:** seluruh section `## Contributors` (L163–188) beserta pemisah `---` gandanya.
- Footer tengah: hanya lisensi MIT & tautan `THIRD_PARTY_NOTICES.md` (tanpa slogan penutup).

---

## 2. Audit Teks AI Slop & Fakta Usang (`README.md`)

| Baris | Teks Saat Ini | Masalah | Usulan Pengganti (Plain English, Faktual) |
| --- | --- | --- | --- |
| L7 | `### Your collection. Your own cinema.` | Slogan marketing / klise AI ("cinema") | `### Local anime library manager and player` |
| L9–10 | `Turn local anime and movies into a private streaming library.<br>Browse, press play, and pick up right where you left off.` | Bahasa promosi generik | `Scans your local anime and movie folders, fetches metadata from AniList,<br>plays with ASS subtitles, and optionally syncs progress to MyAnimeList.` |
| L20 | `<sub>Local media · Windows & Linux (Arch Linux supported) · Fansub ASS playback</sub>` | Perlu diselaraskan ke `(Arch Linux recommended)` | `<sub>Local media · Windows & Linux (Arch Linux recommended) · ASS/SSA subtitles</sub>` |
| L28 | `![AniBase Home — your private screening room](static/assets/v1/Home.png)` | Alt text AI slop + em-dash | `![AniBase Home](static/assets/v1/Home.png)` |
| L33, L37 | `Cinema & Movies` · `Explore the story` · `Enjoy the episode` | Judul kolom bergaya promosi | `Movies` · `Anime Detail` · `Player` · `MyAnimeList Profile` |
| L45 | `Your library, organized` · `Cinematic playback & styling` | Klise marketing ("Cinematic") | `Library & discovery` · `Playback & privacy` |
| L47 | `dedicated movies theater`, `Resumes right where you left off` | Istilah hiperbola | `**Unified library.** Anime series and movie folders, multi-season grouping, and an optional background folder watcher.` \| `**Built-in & external playback.** Plyr player with resume tracking, seek thumbnails, mini player, and handoff to VLC or mpv.` |
| L48 | `Rich metadata & discovery`, `Advanced ASS/SSA...`, melewatkan `Jikan` | Adjektiva hype (`Rich`, `Advanced`), fakta fallback kurang `Jikan` | `**Metadata & discovery.** Posters, synopses, cast, studios, relations, and airing schedules from AniList, with Jikan and Tenrai as fallbacks.` \| `**ASS/SSA subtitles.** SubtitlesOctopus (WebAssembly) rendering with embedded MKV fonts and Inter fallback.` |
| L49 | `Instant fuzzy command palette` | Buzzword | `**Spotlight search (Ctrl+K).** Search titles, studios, voice actors, and quick actions from any page.` \| `**AniSkip.** Optional opening and ending skip using AniSkip timestamps.` |
| L50 | `resilient offline watch scrobbling`, `Watch your way`, `cinema web player` | Bahasa promosi | `**MyAnimeList sync.** Optional OAuth 2.0 progress sync, profile statistics, and an offline queue that replays updates later.` \| `**Schedule & alerts.** Weekly airing times in your timezone, countdowns, watchlist, and new-episode notifications.` |
| L51 | `Make it yours`, `Curated themes`, `mobile-optimized GPU throttling`, `Local-first privacy` | Slogan + istilah pemasaran | `**Desktop & themes.** Native OS window for Linux and Windows, tray app, four accent themes (Cobalt Blue, Amber Gold, Emerald Jade, Crimson Rose), and optional Discord Rich Presence.` \| `**Local & private.** No account or AniBase server. MyAnimeList tokens are encrypted locally (Windows DPAPI or a local Linux vault key), and LAN access is off by default.` |
| L53 | `Tenrai fallback ... & mobile throttled` | Kurang `Jikan` + frasa fluff | `<sub>Metadata: AniList with Jikan & Tenrai fallbacks · Subtitles: SubtitlesOctopus (WASM) & Inter fallback · Sync: MyAnimeList OAuth 2.0 & Discord RPC · Storage: SQLite + FTS5</sub>` |
| L59 | `**Connect your folders**, choose a theme, and explore your collection.` | `explore your collection` bernada promosi | `**Add your folders** during setup, pick a theme, and open your library.` |
| L84–91 | `### On Linux (CachyOS / Arch / GNOME)` + `# CachyOS / Arch Linux:` + `gnome-shell-extension-appindicator` | Menyebut CachyOS & GNOME | Ubah ke `### On Linux (Arch Linux recommended)`, hapus semua referensi CachyOS, GNOME, dan KDE; tampilkan perintah paket untuk Arch Linux (recommended), Debian/Ubuntu, dan Fedora. |
| L135–150 | `v1.5.7` pada contoh perintah build, tag bahasa blok `powershell` untuk perintah Linux | Versi contoh tertinggal dari `APP_VERSION` (`1.6.0`) | Perbarui contoh ke `v1.6.0` dan gunakan blok `bash` (untuk Linux) / `powershell` (untuk Windows) atau blok netral yang akurat. |
| L163–188 | `## Contributors` (tabel avatar + `---`) | Diminta dihapus | **Hapus seluruh section `## Contributors`** dan garis `---` duplikatnya. |
| L192 | `**A little escape. A whole new world.**` | Slogan AI slop | **Hapus total.** Sisakan hanya baris lisensi MIT & `Third-Party Notices`. |

---

## 3. Rencana Pembaruan Section Setup Linux (`README.md:84-110`)

Seluruh penyebutan **CachyOS**, **GNOME**, dan **KDE** dihapus total. Struktur tetap ringkas di dalam `<details>`:

```markdown
### On Linux (Arch Linux recommended)

Install system dependencies:

```bash
# Arch Linux (recommended):
sudo pacman -S --needed python python-pip ffmpeg vlc mpv webkit2gtk-4.1 python-gobject zenity libnotify

# Debian / Ubuntu:
sudo apt-get install python3 python3-pip ffmpeg zenity python3-gi python3-gi-cairo gir1.2-webkit2-4.1 libnotify-bin

# Fedora:
sudo dnf install python3 python3-pip ffmpeg zenity python3-gobject webkit2gtk4.1 libnotify
```

Clone and run the setup script:

```bash
git clone https://github.com/anzutm/anibase-local.git
cd anibase-local
chmod +x scripts/setup_dev.sh run_tray.sh run_server.sh
./scripts/setup_dev.sh
```

Launch AniBase:

```bash
# Tray + Desktop window (recommended):
./run_tray.sh

# Or web server only:
./run_server.sh
```
```

*(Catatan: `scripts/setup_dev.sh` di baris 3, 54, dan 56 juga masih menyebut `CachyOS` dan `gnome-shell-extension-appindicator`. Ini dipisah ke Batch B opsional agar perubahan `README.md` tetap terisolasi.)*

---

## 4. Pecahan Batch Eksekusi

| Batch | Ruang Lingkup | File Disentuh | Risiko |
| --- | --- | --- | --- |
| **Batch A — Pembaruan `README.md`** | Terapkan seluruh perbaikan copy anti-slop §2, pembaruan setup Linux `(Arch Linux recommended)` tanpa CachyOS/GNOME/KDE §3, update contoh versi `v1.6.0`, dan hapus section `## Contributors` serta slogan penutup. | `README.md` | **Sangat rendah** (dokumentasi saja, nol perubahan kode) |
| **Batch B — Pembersihan Label CachyOS/GNOME di `scripts/setup_dev.sh` (Opsional)** | Hapus `CachyOS` dan `gnome-shell-extension-appindicator` dari komentar & pesan echo `scripts/setup_dev.sh:3,54,56` agar konsisten dengan `README.md`. | `scripts/setup_dev.sh` | **Rendah** (hanya komentar & teks echo) |

---

## 5. Yang Sengaja TIDAK Diubah

- Layout visual `README.md` (header tengah, badge, tautan cepat, struktur `<details>`, tabel 2-kolom Features, dan tangkapan layar di `static/assets/v1/`).
- Petunjuk setup Windows (`scripts/setup_dev.ps1`) dan seluruh flag build di `Build a release` (hanya merapikan versi contoh ke `v1.6.0`).
- Tidak mengubah kode aplikasi atau test.
