---
status: reference
---

# AniBase Full Backend Audit (Read-Only)

Date: 12 December 2026
Status: `reference` — audit baca-saja penuh atas seluruh kode Python di `anibase/`, `main.py`, `tray_ui.py`, `scripts/`, `tests/`, `requirements.txt`, `run_*.sh`, serta penyimpanan data lokal. HTML, CSS, dan JS di `templates/` dan `static/` dikecualikan sesuai ruang lingkup.
Acuan: `AGENTS.md`

---

## Ringkasan Eksekutif (10 Baris)

1. **Kondisi Umum:** Arsitektur backend AniBase cukup terstruktur (modular di `anibase/`, 81 file Python bebas error sintaks AST, `debug=False`, bebas `shell=True`, memiliki guard `@host_only`, `@require_action_token`, WAL SQLite, dan `atomic_write_json_file`).
2. **Kelemahan Utama:** Terdapat celah serius pada integritas pembaruan otomatis, isolasi LAN saat `lan_access_enabled=True`, pembatalan sinkronisasi saat shutdown, eksekusi player eksternal, serta pemblokiran HTTP synchronous oleh unduhan gambar N+1.
3. **Risiko #1 (Kritis — Keamanan/Build):** Auto-updater (`anibase/desktop/updater.py`) mengunduh, mengekstrak, menimpa instalasi, dan menjalankan biner `AniBase`/`AniBase.exe` tanpa verifikasi checksum SHA-256 maupun tanda tangan kriptografis, dengan penggantian non-atomik tanpa rollback.
4. **Risiko #2 (Kritis — Keamanan):** `vlc_path` menerima sembarang file (termasuk `.bat`/`.cmd` di Windows) dan ikut diimpor dari file backup JSON tanpa validasi; memicu eksekusi biner arbitrer atau command injection lewat metakarakter nama file video di Windows (`player.py:48`, `backup_routes.py:210`, `media_routes.py:519`).
5. **Risiko #3 (Kritis — Kebenaran/Data):** Penghentian aplikasi di tengah `sync_all_library()` (`anibase/scanner.py:911-1058`) keluar dari loop dengan `can_delete_stale=True`, lalu menghapus seluruh anime yang belum sempat dipindai dari `anime_library`, `anime_fts`, serta menghapus semua cache-nya.
6. **Risiko #4 (Kritis — Performa/Ketahanan):** `get_cached_anilist_info()` (`anibase/metadata.py:1039-1105`) mengunduh 30–60+ gambar karakter/relasi/rekomendasi secara synchronous (`timeout=15`) di setiap panggilan—termasuk saat cache hit jika file gagal diunduh—membuat halaman macet berlama-lama saat offline/404.
7. **Risiko #5 (Tinggi — Keamanan LAN):** Saat LAN Access aktif, `inject_action_token()` membocorkan `action_token` statis di setiap HTML ke klien LAN, memungkinkan klien LAN mana pun mengubah watch history/status, membaca review pribadi, memicu scrobble ke akun MAL pemilik (`tracking_routes.py:563`), mengakses `/profile?refresh=1`, serta memenuhi disk lewat `/image-proxy` dan menembus symlink via `safe_join_media_path()`.
8. **Hasil Test Suite:** `.venv/bin/python -m unittest discover -s tests -v` menjalankan **656 test dalam 56.631 detik** — **GAGAL (`15 failures, 4 skipped`)**: 14 kegagalan adalah assertion usang pasca-redesign v2/migrasi teks Inggris/perpindahan aset `static/`, dan 1 kegagalan (`test_schedule_keeps_valid_empty_anilist_window`) adalah kebocoran global state `ANILIST_UNAVAILABLE_UNTIL` antar test (lulus 0.000s saat dijalankan terisolasi).
9. **Cakupan & Kualitas Test:** `coverage`, `pip-audit`, `bandit`, `ruff`, dan `mypy` tidak terpasang di `.venv` maupun sistem; **27 dari 119 route** (termasuk `/image-proxy` dan `/api/desktop/update/install`) serta **3 modul/skrip** (`jikan.py`, `build_windows.py`, `release_check.py`) tidak memiliki test sama sekali; beberapa test menyentuh `~/.local/share/AniBase/` asli.
10. **Kondisi Build & Dependensi:** Build belum reproduktif penuh (`requirements.txt` tidak di-pin, `build_windows.py` mengunduh FFmpeg `latest` tanpa checksum), guard Python 3.12 di `build_arch_linux.py:291` terbypass secara default (`"1"`), runtime `.venv` aktif di Python 3.14.10, dan rilis source membocorkan `__pycache__/*.pyc` serta folder `docs/`.

---

## Fase 1: Peta Backend

### 1.1 Daftar Modul & Tanggung Jawab

| Modul / File | Baris | Tanggung Jawab Utama |
| --- | ---: | --- |
| `main.py` | 239 | Entry point web server langsung (`app.run`), fasad kompatibilitas `_MainModuleProxy` (sinkronisasi 37 global & 25 submodul); menjalankan migrasi runtime, logging, `init_db()`, dan `apply_settings()` saat di-import. |
| `tray_ui.py` | 1,529 | Entry point aplikasi desktop & rilis standalone; single-instance lock (`fcntl.flock`/Win32 Mutex), server Werkzeug `make_server(threaded=True)`, orchestrator worker latar, `pywebview`/Chromium `--app`, tray Qt (`PySide6`) & GTK3 helper (`--tray-helper`), shutdown handler. |
| `anibase/__init__.py` | 512 | Fasad publik paket; re-export konstanta dan fungsi dari seluruh submodul. |
| `anibase/constants.py` | 434 | Metadata versi (`APP_VERSION = "1.6.0"`), direktori data/cache/log, URL API, TTL, ekstensi video, definisi shortcut, seluruh primitive sinkronisasi (`Lock`/`RLock`/`Event`/`BoundedSemaphore`), dan state global mutable. |
| `anibase/settings.py` | 343 | Load/save `settings.json` (dengan cache berbasis `mtime_ns`/`size`), normalisasi preferensi, manajemen `action_token`, dan penerapan konfigurasi runtime (`apply_settings`). |
| `anibase/crypto.py` | 348 | Enkripsi kredensial lokal: Windows DPAPI (`dpapi_v1`), fallback POSIX custom HMAC-SHA256 CTR (`portable_v2` dengan `.vault_key`), serta fallback darurat Base64 (`portable_v1`). |
| `anibase/db.py` | 601 | Context manager SQLite (`db_connection`), inisialisasi & migrasi kolom skema (`init_db`), FTS5 (`anime_fts`), dan CRUD `ongoing_watchlist` / `episode_release_notifications`. |
| `anibase/scanner.py` | 1,113 | Resolusi path anime/movie (LRU cache), sinkronisasi DB penuh (`sync_all_library`) dan satuan (`sync_anime_to_db`), setup metadata job, kalkulasi ukuran cache, `VACUUM`/`ANALYZE`, dan pembersihan cache. |
| `anibase/watch.py` | 571 | Penyimpanan ganda watch history & episode watch status (SQLite utama + backup JSON/``.bak``), penanganan JSON korup, dan migrasi JSON ke SQLite. |
| `anibase/watcher.py` | 889 | Watchdog filesystem observer rekursif (`LibraryHandler`), debounce timer 3 detik per anime, worker periodic sync 15 menit + flush MAL scrobble, worker auto-import downloads, dan `join_background_workers`. |
| `anibase/media.py` | 591 | Probing media via `ffprobe` (durasi, resolusi, codec/audio/sub), parser identitas episode/batch/special, dan cache metadata episode JSON. |
| `anibase/ffmpeg.py` | 428 | Eksekusi FFmpeg terkontrol (`BoundedSemaphore(2)` + per-key media lock), failure cache 60 detik, diagnostik tool, dan probing GPU `-hwaccel`. |
| `anibase/thumbnails.py` | 513 | Generasi thumbnail episode (`640px`), 4 slot HD hero frame (`1920px`), dan sprite sheet seek preview (`10x10` JPEG + `manifest.json`). |
| `anibase/subtitles.py` | 710 | Penemuan sidecar eksternal, enumerasi stream subtitle `ffprobe`, ekstraksi & pembersihan WebVTT, serta ekstraksi raw ASS + font attachment (`ass-v1`). |
| `anibase/player.py` | 182 | Validasi `vlc_path` (`diagnose_vlc_path`) dan deteksi otomatis media player eksternal lintas OS. |
| `anibase/metadata.py` | 1,664 | Orkestrasi metadata anime/season/external/studio/seiyuu/schedule (cache disk, fallback AniList -> Tenrai), mapping manual AniList, dan unduhan aset gambar lokal. |
| `anibase/download_manager.py` | 1,479 | Antrean unduhan video latar belakang (single & batch, pause/resume/cancel, HTTP Range), pencocokan folder library, dan pemicu scan pasca-unduh. |
| `anibase/watchlist_tracker.py` | 773 | Pemantau otomatis rilis episode baru anime ongoing dari Samehadaku, notifikasi rilis di SQLite, dan quick-download. |
| `anibase/utils.py` | 1,142 | Wrapper subprocess, resolusi & migrasi direktori runtime, `udisksctl` auto-mount Linux, `safe_join_media_path`, `atomic_write_json_file`, filter SSRF (`validate_external_provider_url`, `safe_provider_get`), sanitasi deskripsi AniList, QR SVG, dan konversi ICO. |
| `anibase/logging.py` | 141 | Konfigurasi `RotatingFileHandler` (`3 MiB × 3`) + stderr, `app_log`/`debug_log`, dan startup summary. |
| `anibase/integrations/anilist.py` | 857 | Klien GraphQL AniList (info anime, pencarian, studio, seiyuu, recovery latar, circuit breaker 60 detik). |
| `anibase/integrations/tenrai.py` | 772 | Klien fallback REST Tenrai (anime, pencarian, studio, seiyuu, schedule, external detail) dengan pacing 0.25 detik. |
| `anibase/integrations/jikan.py` | 127 | Klien Jikan v4 (helper `build_seiyuu_role_from_jikan` dipakai `tenrai.py`; `fetch_jikan_seiyuu_detail` tidak terhubung ke rantai fallback). |
| `anibase/integrations/mal.py` | 1,283 | OAuth2 PKCE MyAnimeList, refresh token, profil & animelist, scrobble otomatis, antrean pending scrobble SQLite, serta rating/review. |
| `anibase/integrations/aniskip.py` | 131 | Klien AniSkip v2 untuk timestamp OP/ED + cache disk. |
| `anibase/integrations/discord.py` | 355 | Discord Rich Presence via `pypresence`, monitor sesi, exponential backoff, dan pemantauan proses player eksternal. |
| `anibase/integrations/samehadaku.py` | 619 | Scraper HTML Samehadaku (latest, search, detail episode, link download) + resolver Pixeldrain & Mediafire. |
| `anibase/integrations/lendrive.py` | 619 | Scraper HTML Lendrive (latest, search, detail, link download) dengan dukungan cookie WAF & deteksi challenge. |
| `anibase/desktop/shell.py` | 1,698 | Jendela `pywebview` frameless, bridge JS `DesktopApi`, Win32 DWM/Snap, GTK/KWin rule Linux, hibernasi WebKit2, persistensi geometri, dan autostart OS. |
| `anibase/desktop/updater.py` | 1,001 | Pemeriksa rilis GitHub, notifikasi desktop, dan auto-updater 1-klik (download -> extract -> helper `.bat`/`.sh` -> self-exit & restart). |
| `anibase/web/__init__.py` | 187 | `create_app()` & `setup_web_app()`: hook `before_request`, `after_request`, context processor, Jinja filter, dan registrasi route. |
| `anibase/web/helpers.py` | 1,338 | Decorator `@host_only`, `@require_action_token`, validasi `Host` & LAN, security/cache/gzip headers, native file/folder picker, query library & spotlight. |
| `anibase/web/routes_pages.py` | 1,884 | 18 route halaman HTML (setup, settings, home, anime/movie detail, player, schedule, studio, seiyuu, external anime, MAL profile, about). |
| `anibase/web/routes_api.py` + `api/*.py` | 3,855 | Registry 101 route API/media/RPC yang dibagi ke 8 modul: `backup_routes`, `desktop_tracker_routes`, `downloads_routes`, `library_routes`, `media_routes`, `path_routes`, `settings_routes`, `tracking_routes` (+ `_compat.py`). |
| `scripts/*` & `run_*.sh` | 2,340 | Packaging Linux/PyInstaller (`build_arch_linux.py`), cross-build Windows portable + launcher C (`build_windows.py`), pre-release verifier (`release_check.py`), bootstrap venv (`setup_dev.{sh,ps1}`), dan launcher dev. |

### 1.2 Inventaris Lengkap Route / Endpoint (119 Non-Static URL Rules)

Legenda Guard: `H` = `@host_only` (loopback only), `T` = `@require_action_token` / `validate_action_token()`, `H-in` = cek `is_local_request()` di dalam handler, `LAN` = dapat diakses klien LAN saat `lan_access_enabled=True`.

#### A. Page Routes (`anibase/web/routes_pages.py:1865-1884` — 18 rules)

| URL Rule | Methods | Handler | Lokasi | Guard | Mengubah Data / Efek Samping |
| --- | --- | --- | --- | --- | --- |
| `/setup` | GET, POST | `setup_page` | `routes_pages.py:128` | H, T (POST) | Ya (POST: `settings.json`, watcher) |
| `/settings` | GET | `settings_page` | `routes_pages.py:181` | H | Ya (refresh cache diagnostik bila `?diagnostics_refreshed=1`) |
| `/about` | GET | `about` | `routes_pages.py:280` | LAN | Tidak |
| `/schedule` | GET | `schedule` | `routes_pages.py:284` | LAN | Ya (fetch AniList/Tenrai + cache) |
| `/studio/<path:studio_name>` | GET | `studio_page` | `routes_pages.py:427` | LAN | Ya (fetch AniList/Tenrai + cache) |
| `/seiyuu/<int:staff_id>` | GET | `seiyuu_page` | `routes_pages.py:675` | LAN | Ya (fetch AniList/Tenrai + cache) |
| `/anime/external/<int:anilist_id>` | GET | `external_anime_detail` | `routes_pages.py:838` | LAN | Ya (fetch eksternal + cache JSON) |
| `/anime/external/mal/<int:mal_id>` | GET | `external_anime_detail` | `routes_pages.py:838` | LAN | Ya (fetch eksternal + cache JSON) |
| `/movies` | GET | `movies` | `routes_pages.py:997` | LAN | Ya (trigger bg metadata refresh) |
| `/movie/<path:filename>` | GET | `movie_detail_page` | `routes_pages.py:1032` | LAN | Ya (cache episode/metadata + `ffprobe`) |
| `/` | GET | `index` | `routes_pages.py:1136` | LAN | Ya (trigger bg metadata refresh) |
| `/anime/<anime_name>` | GET | `anime_detail` | `routes_pages.py:1259` | LAN | Ya (cache episode/metadata + `ffprobe`) |
| `/player/<anime_name>/<path:episode>` | GET | `player` | `routes_pages.py:1466` | LAN | Ya (cache episode + `ffprobe`) |
| `/profile` | GET | `mal_profile_page` | `routes_pages.py:1763` | LAN | Ya (fetch MAL API + cache; `?refresh=1` paksa live) |
| `/mal/profile` | GET | `mal_profile_page` | `routes_pages.py:1763` | LAN | Ya (alias `/profile`) |
| `/anime/<anime_name>/seasons` | GET | `season_list` | `routes_pages.py:1834` | LAN | Tidak (redirect) |
| `/anime/<anime_name>/<season_name>` | GET | `season_detail` | `routes_pages.py:1839` | LAN | Tidak (redirect; clear path cache saat 404) |
| `/favicon.ico` | GET | `favicon` | `routes_pages.py:1855` | LAN | Tidak |

#### B. API, Media & RPC Routes (`anibase/web/routes_api.py:380-482` — 101 rules)

| URL Rule | Methods | Handler | Lokasi | Guard | Mengubah Data / Efek Samping |
| --- | --- | --- | --- | --- | --- |
| `/setup/sync` | GET, POST | `setup_sync` | `settings_routes.py:22` | H, T | Ya (POST: sync DB + bg metadata) |
| `/settings/backup/export` | GET, POST | `export_settings_backup` | `backup_routes.py:17` | H, T | Tidak |
| `/api/settings/backup/inspect` | POST | `inspect_settings_backup` | `backup_routes.py:111` | H, T | Tidak |
| `/settings/backup/import` | POST | `import_settings_backup` | `backup_routes.py:182` | H, T | Ya (`settings.json`, watch JSON, SQLite) |
| `/settings/media-diagnostics/check` | POST | `refresh_media_diagnostics_settings` | `settings_routes.py:84` | H, T | Ya (probe ulang tool media) |
| `/settings` | POST | `update_settings` | `settings_routes.py:92` | H, T | Ya (`settings.json`, watcher, startup, bg sync) |
| `/settings/auto-import/scan` | POST | `scan_auto_import_settings` | `settings_routes.py:272` | H, T | Ya (memindah file, DB, settings) |
| `/settings/auto-import/resolve` | POST | `resolve_auto_import_settings` | `settings_routes.py:286` | H, T | Ya (memindah file, DB, settings) |
| `/settings/auto-import/dismiss` | POST | `dismiss_auto_import_unmatched` | `settings_routes.py:349` | H, T | Ya (`settings.json`) |
| `/settings/auto-import/dismiss-all` | POST | `dismiss_all_auto_import_unmatched` | `settings_routes.py:394` | H, T | Ya (`settings.json`, mem state) |
| `/settings/cleanup-cache` | POST | `cleanup_cache_settings` | `settings_routes.py:407` | H, T | Ya (hapus cache / SQLite `VACUUM`) |
| `/api/settings/cache-size` | GET | `api_get_cache_size` | `settings_routes.py:461` | H | Tidak |
| `/settings/pick-folder` | POST | `pick_settings_folder` | `path_routes.py:17` | H, T | Ya (spawn GUI dialog subprocess) |
| `/settings/pick-file` | POST | `pick_settings_file` | `path_routes.py:23` | H, T | Ya (spawn GUI dialog subprocess) |
| `/api/settings/validate-paths` | GET, POST | `api_settings_validate_paths` | `path_routes.py:192` | H, T | Tidak (membaca daftar direktori host) |
| `/api/settings/validate-path` | GET, POST | `api_settings_validate_path` | `path_routes.py:250` | H, T | Tidak (membaca direktori host) |
| `/api/settings/detect-players` | GET, POST | `api_settings_detect_players` | `settings_routes.py:471` | H (tanpa T) | Tidak |
| `/api/settings/lan-info` | GET | `api_settings_lan_info` | `settings_routes.py:483` | H | Tidak |
| `/api/settings/lan-qr` | GET | `api_settings_lan_qr` | `settings_routes.py:504` | H | Tidak |
| `/api/settings/test-discord` | POST | `api_settings_test_discord` | `settings_routes.py:516` | H, T | Ya (buka koneksi IPC Discord) |
| `/api/settings/test-lendrive` | POST | `api_settings_test_lendrive` | `settings_routes.py:596` | H, T | Ya (HTTP GET ke URL input) |
| `/api/schedule-alerts` | GET | `schedule_alerts` | `settings_routes.py:724` | LAN | Ya (fetch schedule + cache) |
| `/api/search/spotlight` | GET | `api_spotlight_search` | `library_routes.py:102` | H | Ya (trigger bg metadata refresh) |
| `/api/anilist/search` | GET | `api_anilist_search` | `library_routes.py:69` | H | Ya (fetch AniList/Tenrai) |
| `/api/samehadaku/{latest,search,episodes,downloads}` | GET | `api_samehadaku_*` (4) | `downloads_routes.py:47-95` | H | Ya (scrape eksternal + cache) |
| `/api/samehadaku/download{,/batch}` | POST | `api_samehadaku_start_*` (2) | `downloads_routes.py:100-148` | H, T | Ya (unduh file ke disk) |
| `/api/samehadaku/download/{status,batch/status}` | GET | `api_samehadaku_*_status` (2) | `downloads_routes.py:152-190` | H | Tidak |
| `/api/samehadaku/download/{pause,resume,cancel,clear,batch/cancel,queue/settings}` | POST | `api_samehadaku_*` (6) | `downloads_routes.py:166-280` | H, T | Ya (ubah antrean / hapus `.part` / `settings.json`) |
| `/api/lendrive/{latest,search,episodes,downloads}` | GET | `api_lendrive_*` (4) | `downloads_routes.py:284-375` | H | Ya (scrape eksternal + cache) |
| `/api/lendrive/cookie` | POST | `api_lendrive_set_cookie` | `downloads_routes.py:307` | H, T | Ya (`settings.json` cookie plaintext) |
| `/api/lendrive/download` | POST | `api_lendrive_start_download` | `downloads_routes.py:379` | H, T | Ya (unduh file ke disk) |
| `/api/lendrive/download/{batch,batch/cancel,pause,resume,cancel,clear,queue/settings}` | POST | alias `api_samehadaku_*` (7) | `routes_api.py:426-434` | H, T | Ya (alias kontrol antrean unduhan) |
| `/api/lendrive/download/{status,batch/status}` | GET | alias `api_samehadaku_*` (2) | `routes_api.py:427,429` | H | Tidak |
| `/api/ongoing-tracker/list` | GET | `api_ongoing_tracker_list` | `desktop_tracker_routes.py:137` | H | Ya (scan library + upsert tracker DB) |
| `/api/ongoing-tracker/notifications` | GET | `api_ongoing_tracker_notifications` | `desktop_tracker_routes.py:212` | H | Tidak |
| `/api/ongoing-tracker/{check,toggle,delete,notifications/read,quick-download}` | POST | `api_ongoing_tracker_*` (5) | `desktop_tracker_routes.py:154-272` | H, T | Ya (scrape / DB / start download) |
| `/api/anime/metadata-match` | POST | `api_update_anime_metadata_match` | `library_routes.py:114` | H, T | Ya (`settings.json`, cache JSON, SQLite/FTS) |
| `/api/episode/display-name` | POST | `api_update_episode_display_name` | `library_routes.py:243` | H, T | Ya (`settings.json`) |
| `/api/library/refresh` | POST | `refresh_library` | `library_routes.py:284` | H, T | Ya (sync SQLite + bg metadata thread) |
| `/poster/<path:anime_name>` | GET | `poster` | `library_routes.py:319` | LAN | Ya (bg AniList fetch + tulis `POSTER_CACHE`) |
| `/banner/<anime_name>` | GET | `banner` | `library_routes.py:333` | LAN | Ya (bg AniList fetch + tulis `BANNER_CACHE`) |
| `/seek-preview/<anime_name>/<path:episode>` | GET | `seek_preview` | `media_routes.py:113` | LAN | Ya (spawn FFmpeg sprite ke disk) |
| `/thumbnail/<anime_name>/<path:episode>` | GET | `thumbnail` | `media_routes.py:178` | LAN | Ya (spawn FFmpeg thumbnail ke disk) |
| `/hero-frame/<anime_name>/<path:episode>` | GET | `hero_frame` | `media_routes.py:199` | LAN | Ya (spawn FFmpeg hero frame ke disk) |
| `/stream/<anime_name>/<path:episode>` | GET | `stream_video` | `media_routes.py:226` | LAN | Tidak (streaming file video) |
| `/character_img/<anime_name>/<filename>` | GET | `character_img` | `library_routes.py:352` | LAN | Tidak |
| `/image-proxy` | GET | `image_proxy` | `library_routes.py:360` | LAN | Ya (HTTP GET eksternal + tulis `IMAGE_PROXY_CACHE`) |
| `/subtitle/<anime_name>/<path:episode>` | GET | `get_subtitle` | `media_routes.py:325` | LAN | Ya (FFmpeg/ffprobe + tulis `SUBTITLE_CACHE`) |
| `/api/media/<anime_name>/<path:episode>/subtitles` | GET | `get_media_subtitles` | `media_routes.py:407` | LAN | Tidak (`ffprobe`) |
| `/api/media/<anime_name>/<path:episode>/skip-times` | GET | `get_episode_skip_times` | `media_routes.py:431` | LAN | Ya (fetch AniSkip + cache + `ffprobe`) |
| `/api/mal/login` | GET, POST | `mal_oauth_login` | `tracking_routes.py:25` | H, T (POST) | Ya (mem OAuth session; POST `settings.json`) |
| `/api/mal/callback` | GET | `mal_oauth_callback` | `tracking_routes.py:72` | H (state) | Ya (token exchange, `mal_auth.json`, `settings.json`) |
| `/api/mal/{status,recent-scrobbles}` | GET | `mal_status`, `mal_recent_scrobbles` | `tracking_routes.py:155,217` | H | Tidak |
| `/api/mal/{disconnect,refresh-profile,update-progress,rate-review,resync-pending,test-connection}` | POST | `mal_*` / `api_mal_rate_review` (6) | `tracking_routes.py:149-390` | H, T | Ya (hapus/ubah `mal_auth.json`, SQLite, MAL API) |
| `/play/<anime_name>/<path:episode>` | POST | `play_episode` | `media_routes.py:480` | H, T | Ya (jalankan player eksternal, history, Discord RPC) |
| `/screenshot` | POST | `save_screenshot` | `media_routes.py:561` | H, T | Ya (tulis file ke `screenshot_folder`) |
| `/update_progress` | POST | `update_progress` | `tracking_routes.py:394` | **LAN**, T | Ya (`watch_history.json` + SQLite) |
| `/api/discord/presence` | POST | `discord_presence_event` | `tracking_routes.py:443` | H-in, T | Ya (ubah state Discord RPC jika lokal) |
| `/api/watch-status/mark-watched` | POST | `api_mark_episode_watched` | `tracking_routes.py:458` | **LAN**, T | Ya (`watch_status.json` + SQLite + scrobble) |
| `/api/watch-status/mark-unwatched` | POST | `api_mark_episode_unwatched` | `tracking_routes.py:476` | **LAN**, T | Ya (`watch_status.json` + SQLite) |
| `/api/watch-status/progress` | POST | `api_update_watch_status_progress` | `tracking_routes.py:494` | **LAN**, T | Ya (`watch_status.json`, SQLite, **MAL scrobble**) |
| `/api/watch-history/remove` | POST | `api_remove_watch_history_entry` | `tracking_routes.py:592` | H, T | Ya (`watch_history.json` + SQLite) |
| `/api/anime/delete` | POST | `api_delete_anime` | `library_routes.py:434` | H, T | Ya (hapus folder/file, cache, SQLite, settings) |
| `/api/desktop/{activate,reset-window,shutdown,update/install}` | POST | `api_desktop_*` (4) | `desktop_tracker_routes.py:23-126` | H, T | Ya (GUI / `SIGTERM` / timpa instalasi) |
| `/api/desktop/{status,update/status}` | GET | `api_desktop_*` (2) | `desktop_tracker_routes.py:62,130` | H | Tidak |
| `/api/desktop/check-update` | GET, POST | `api_desktop_check_update` | `desktop_tracker_routes.py:96` | H, T (POST) | Ya (fetch GitHub API + `version_state.json`) |
| `/clear_rpc` | POST | `clear_rpc_route` | `tracking_routes.py:606` | H, T | Ya (clear Discord RPC) |

### 1.3 Integrasi Eksternal

| Integrasi | Base URL / Transport | Auth | Timeout | Retry / Rate-Limit | Urutan Fallback |
| --- | --- | --- | --- | --- | --- |
| **AniList GraphQL** | `https://graphql.anilist.co` | Tidak | 10–20s; gambar 15s | Tidak ada retry/429 `Retry-After`/pacing; circuit breaker global 60s | Anime/External/Schedule: AniList -> Tenrai -> stale cache. Studio: AniList -> Tenrai -> lokal. |
| **Tenrai REST** | `https://api.tenrai.org/v1` | Tidak | `(5, 20)` | Pacing 0.25s (sleep dibatasi maks 3s); 429 catat `Retry-After` lalu return `None` tanpa retry | Fallback sekunder di belakang AniList |
| **Jikan v4** | `https://api.jikan.moe/v4` | Tidak | 15s | Tidak ada pacing, retry, atau 429 handling | Helper role dipakai `tenrai.py`; fetch standalone tidak dipakai di route |
| **MyAnimeList v2** | `https://api.myanimelist.net/v2`, `myanimelist.net/v1/oauth2/*` | OAuth2 PKCE (`plain`) + refresh token | 10–15s | Hanya `scrobble_episode_to_mal` retry 3x (`5xx`/network) + queue SQLite (`408/429/5xx`) | Stale disk cache (`mal_profile_cache.json`, `mal_animelist_*.json`) |
| **AniSkip v2** | `https://api.aniskip.com/v2` | Tidak | 10s | 2 percobaan (sleep 1s hanya pada exception; 0s pada non-200/404) | Disk cache -> `{"found": False}` |
| **Discord RPC** | Local IPC (`pypresence`) | `DISCORD_CLIENT_ID` | Default pypresence | Exponential backoff `2s -> 60s`; throttle payload `>=30s` | Tidak ada (retry via monitor) |
| **Samehadaku** | `https://v2.samehadaku.how` | Tidak | 10–12s | Tidak ada retry; search fallback `/daftar-anime-2/?title=` -> `/?s=` | Disk cache 1 jam -> live scrape |
| **Lendrive** | `https://lendrive.web.id` / custom setting | Cookie WAF opsional | 15s | Tidak ada retry; flag `_LAST_LENDRIVE_CHALLENGE` | Disk cache 1 jam -> live scrape |
| **Pixeldrain / Mediafire / DL** | `pixeldrain.com`, `mediafire.com`, atau URL publik | Tidak | 8s / 10s / 20s stream | Tidak ada auto-retry; resume manual via HTTP `Range` | PD -> MF -> direct |
| **GitHub Releases** | `https://api.github.com/repos/anzutm/anibase-local/releases/latest` | Tidak | 5s API / 30s ZIP | Tidak ada retry; cek otomatis tiap 4 jam | Cache `version_state.json` |

### 1.4 Proses Latar Belakang (Background Workers & Threads)

| Worker / Thread | Lokasi Spawn | Interval / Pemicu | Mekanisme Shutdown / Join |
| --- | --- | --- | --- |
| `library-watchdog` (`Observer`) | `main.py:204`, `tray_ui.py:305`, `watcher.py:794` | Rekursif real-time + debounce timer 3s (`LIBRARY_SYNC_TIMERS`) | `stop_library_observer()` + `join_background_workers()` di `tray_ui.py` (**tidak ada di `main.py`**) |
| `periodic-sync` | `main.py:211`, `tray_ui.py:312` | Tiap 15 menit (sync penuh + flush pending MAL scrobbles) | `wait_for_shutdown(900)` |
| `auto-import` | `watcher.py:564` | Tiap `max(5, interval)` detik (default 15s) | `wait_for_shutdown()` + join |
| `ongoing-tracker` | `watchlist_tracker.py:757` | Delay awal 10s, lalu tiap `max(5, interval)` menit (default 30m) | `wait_for_shutdown()` |
| `update-checker-service` | `tray_ui.py:328`, `updater.py:557` | Tiap 4 jam (hanya di mode `tray_ui.py`) | `wait_for_shutdown()` |
| `tray-server` / `qt-tray` / `tray-helper-monitor` / `sigterm-watcher` | `tray_ui.py:1240,1319,1409,1415,1462` | Lifecycle server & desktop tray | `perform_graceful_shutdown()` |
| `discord-presence-monitor` & `discord-rpc-worker` | `discord.py:259,344` | Monitor tiap 5s; worker on-demand; player exit monitor (`media_routes.py:533`) | Monitor cek `SHUTDOWN_EVENT`; worker tidak di-join |
| `anilist-recovery-*` / `poster-cache-warm` / `manual-metadata-sync` / `setup-metadata-sync` / `settings-sync` | `anilist.py:208`, `library_routes.py:65,305`, `settings_routes.py:63,257` | On-demand daemon | Tidak di-join saat shutdown |
| `mal-scrobble-*` | `mal.py:1275` | On-demand daemon per trigger (tanpa cap/dedup) | Tidak cek `SHUTDOWN_EVENT` / tidak di-join |
| `DownloadWorker-*` & `BatchDownloadWorker-*` | `download_manager.py:131,1286` | Pool 1–10 (default 2) + per batch | Cek cancel/pause event; **abaikan `SHUTDOWN_EVENT`** |
| `seek-preview` | `thumbnails.py:507` | On-demand daemon (serialized oleh `SEEK_PREVIEW_ACTIVE`) | Tidak di-track / tidak di-join |

### 1.5 Lokasi Penyimpanan Data & Izin Teramati

Lokasi dasar pada Linux (`USER_DATA_DIR`, `anibase/constants.py:30-58`): `/home/anzu/.local/share/AniBase` (`0o755`), Windows: `%LOCALAPPDATA%\AniBase`.

| Artefak | Path Aktual (Linux) | Mode Teramati | Keterangan |
| --- | --- | --- | --- |
| SQLite DB | `<USER_DATA_DIR>/cache/library.db` (+ `-wal`, `-shm`) | `0o644` | 7 tabel (`anime_library`, `watch_history`, `episode_watch_status`, `mal_pending_scrobbles`, `anime_user_reviews`, `ongoing_watchlist`, `episode_release_notifications`) + FTS5 `anime_fts` |
| Settings | `<USER_DATA_DIR>/cache/settings.json` | `0o600` | Berisi preferensi, path library, `action_token`, `lendrive_cookie` (plaintext) |
| MAL Auth | `<USER_DATA_DIR>/cache/mal_auth.json` | `0o600` | Envelope `dpapi_v1` (Win) / `portable_v2` (POSIX) / fallback `portable_v1` |
| Vault Key | `<USER_DATA_DIR>/.vault_key` | `0o600` (code) | Master key 256-bit mentah di folder induk yang sama dengan `cache/mal_auth.json` |
| Watch JSON | `<USER_DATA_DIR>/cache/watch_{history,status}.json` (+ `.bak`) | `0o644` | Backup/mirror JSON di samping SQLite |
| MAL Cache | `<USER_DATA_DIR>/cache/mal_{profile,scrobble}_cache.json`, `mal_animelist_*.json` | — | Profil TTL 30m, animelist 15m, scrobble tanpa TTL |
| Cache Media/API | `<USER_DATA_DIR>/cache/{posters,banners,metadata,characters,episodes,seiyuu,studios,subtitles,thumbnails,image_proxy,aniskip,samehadaku,lendrive}/` | `0o755` | Tidak memiliki batas ukuran disk global (kecuali `temp/` > 1 jam) |
| Updater & Lock | `<USER_DATA_DIR>/version_state.json`, `updates/`, `runtime/anibase.lock` | `0o755` | Staging ZIP & script helper updater |
| Logs | `<USER_DATA_DIR>/logs/anibase.log` (rotasi 3 MiB × 3) | `0o644` | Logging UTF-8 + stderr |

---

## Fase 2: Audit Terperinci per Area

### Area A — Kebenaran

- **[AUD-01] `Kritis` | `TERBUKTI` — Shutdown di tengah `sync_all_library()` menghapus anime yang belum dipindai beserta cache-nya**
  - **Lokasi:** `anibase/scanner.py:911-917, 949-950, 1008-1058`
  - **Kutipan:**
    ```python
    for root_info in scan_roots:
        if is_shutdown_requested():
            break
    ...
    if can_delete_stale and found_names:
        conn.execute(f"DELETE FROM anime_library WHERE name NOT IN ({placeholders})", found_names)
    ```
  - **Skenario kegagalan:** Aplikasi dimatikan saat `sync_all_library()` baru memindai 10 dari 100 folder anime -> loop `break` dengan `found_names` tidak kosong dan `can_delete_stale == True` -> 90 anime yang belum dipindai dihapus dari `anime_library`, `anime_fts`, dan seluruh cache poster/banner/metadata/karakter/subtitle/thumbnail-nya dihapus oleh `cleanup_anime_cache()`.

- **[AUD-02] `Tinggi` | `TERBUKTI` — `NameError` pada `url_for` yang tidak diimpor di fallback Tenrai External Anime**
  - **Lokasi:** `anibase/integrations/tenrai.py:643-648`
  - **Kutipan:**
    ```python
    if not poster_url:
        try:
            poster_url = url_for("static", filename="img/arcana.jpg")
        except RuntimeError:
            poster_url = "/static/img/arcana.jpg"
    ```
  - **Skenario kegagalan:** AniList sedang down/rate-limited dan halaman `/anime/external/mal/<id>` jatuh ke Tenrai untuk anime dengan field `images` kosong -> `url_for` belum diimpor di `tenrai.py` -> memicu `NameError` yang tidak tertangkap `except RuntimeError` -> HTTP 500.

- **[AUD-03] `Tinggi` | `TERBUKTI` — Self-deadlock pada `_TASKS_LOCK` non-reentrant di `pause_download()`**
  - **Lokasi:** `anibase/download_manager.py:47, 102, 965-979`
  - **Kutipan:**
    ```python
    _TASKS_LOCK = threading.Lock()
    ...
    with _TASKS_LOCK:
        if task.get("status") == "downloading":
            ...
            _process_download_queue()  # line 978 -> acquires _TASKS_LOCK again at line 102
    ```
  - **Skenario kegagalan:** Task berstatus `"downloading"` yang `_PAUSE_EVENTS`-nya tidak ada/sudah dibersihkan dijeda -> `pause_download()` memanggil `_process_download_queue()` sambil menahan `threading.Lock()` -> thread macet permanen dan mengunci seluruh endpoint status/antrean unduhan.

- **[AUD-04] `Tinggi` | `TERBUKTI` — `refresh_anilist_metadata()` menulis nama file mentah tidak tersanitasi (infinite recovery loop & gagal di Windows)**
  - **Lokasi:** `anibase/integrations/anilist.py:180-181` (serta `anibase/metadata.py:391`)
  - **Kutipan:**
    ```python
    cache_file = os.path.join(_constants.METADATA_CACHE, f"{anime_name}.json")
    atomic_write_json_file(cache_file, metadata, "AniList recovery metadata", ensure_ascii=False)
    ```
  - **Skenario kegagalan:** Folder anime bernama `"Re:Zero"` -> `get_cached_anilist_info()` membaca `Re_Zero.json` (`safe_cache_name`), sedangkan `refresh_anilist_metadata()` menulis `Re:Zero.json` -> di Linux loop recovery AniList terus berulang di setiap request; di Windows `:` memicu `OSError` dan mengaktifkan cooldown global 60 detik AniList.

- **[AUD-05] `Tinggi` | `TERBUKTI` — Pencocokan folder unduhan & auto-import tanpa guard season/part (Season 2 masuk ke folder Season 1)**
  - **Lokasi:** `anibase/download_manager.py:241-254, 274-290`; `anibase/watcher.py:37-76, 118-127`; `anibase/metadata.py:1531-1538`
  - **Kutipan:**
    ```python
    # download_manager.py:241-247
    fts_matches = search_anime_fts(fts_query, limit=3)
    for m in fts_matches: ... return {"name": m_name, "path": path, "score": 0.98, "method": "fts"}
    # watcher.py:42, 66-67
    value = re.sub(r'(?i)(?:^|[\s._-])(?:s\d{1,2})?\d{1,3}(?:v\d+)?(?:$|[\s._-])', ' ', value)
    if short_key in folder_key: return 0.94
    ```
  - **Skenario kegagalan:** (1) Library punya `"Jujutsu Kaisen"`; user mengunduh `"Jujutsu Kaisen Season 2"` -> FTS5 atau substring match memilih folder Season 1 dan menimpa/mencampur file episode. (2) Auto-import judul numerik/CJK (`"86 - 01.mkv"`, `"Steins;Gate 0 - 01.mkv"`, `"進撃の巨人 - 01.mkv"`) menghapus angka/non-ASCII -> `"Steins;Gate 0"` masuk ke `"Steins;Gate"` dan `"86"` gagal dicocokkan. (3) `/schedule` mencocokkan `"Oshi no Ko Season 3"` ke folder `"Oshi no Ko"`.

- **[AUD-06] `Tinggi` | `TERBUKTI` — Akses field `None`/dict tanpa guard di `anilist.py` & `metadata.py` memicu HTTP 500 atau outage global 60 detik**
  - **Lokasi:** `anibase/integrations/anilist.py:385-450, 634, 830`; `anibase/metadata.py:1286, 1479`
  - **Kutipan:**
    ```python
    "type": edge.get("relationType").replace("_", " ").title(),  # anilist.py:412
    page_data = data.get("data", {}).get("Page")  # metadata.py:1479 (AttributeError jika data==None)
    tags = sorted(tags, key=lambda t: t.get("rank", 0), reverse=True)[:8]  # metadata.py:1286
    ```
  - **Skenario kegagalan:** Respons GraphQL valid dengan `"characters": null`, `"coverImage": null`, `"relationType": null`, `"data": null`, atau tag dengan `"rank": null` -> `AttributeError`/`TypeError` -> memicu HTTP 500 atau `mark_anilist_unavailable()` (60 detik downtime seluruh app).

- **[AUD-07] `Tinggi` | `TERBUKTI` — `get_anilist_poster()` menyimpan respons HTTP error (404/429/503 HTML) sebagai file `.jpg` permanen**
  - **Lokasi:** `anibase/metadata.py:1113, 1127-1135`
  - **Kutipan:**
    ```python
    poster_image = requests.get(poster_url, timeout=15)
    with open(poster_path, "wb") as f:
        f.write(poster_image.content)
    ```
  - **Skenario kegagalan:** CDN poster mengembalikan HTTP 429/503 body HTML -> tidak ada pemeriksaan `status_code == 200` maupun `Content-Type` -> HTML ditulis ke `cache/posters/<name>.jpg` dan pada kunjungan berikutnya `os.path.exists(poster_path)` selalu mengembalikan gambar korup permanen.

- **[AUD-08] `Tinggi` | `TERBUKTI` — `mark_episode_watched/unwatched` diam-diam melewati MAL scrobble saat dijalankan lewat `python main.py`**
  - **Lokasi:** `anibase/watch.py:297-315`
  - **Kutipan:**
    ```python
    main_mod = sys.modules.get("main")
    if main_mod and hasattr(main_mod, "trigger_mal_scrobble_if_enabled"):
    ```
  - **Skenario kegagalan:** Saat server dijalankan lewat `python main.py` (`__name__ == "__main__"`), `sys.modules.get("main")` bernilai `None` -> menandai episode watched/unwatched tidak pernah memicu auto-scrobble MAL tanpa pesan error apa pun.

- **[AUD-09] `Tinggi` | `TERBUKTI` — Race condition pada `settings.py` (TOCTOU cache poisoning & lost update), `watch.py` (resurrection), `samehadaku`/`lendrive` (`.tmp` bersama), `mal.py` (token clobbering), dan `download_manager.py`**
  - **Lokasi:** `anibase/settings.py:104-125, 243-258`; `anibase/watch.py:107-110, 481-537`; `anibase/integrations/samehadaku.py:59-62`; `anibase/integrations/lendrive.py:134-137`; `anibase/integrations/mal.py:269-273, 413-419`; `anibase/download_manager.py:649, 872-884`; `anibase/watcher.py:165-186`
  - **Kutipan:**
    ```python
    # samehadaku.py:59-62
    tmp_file = f"{cache_file}.tmp"
    with open(tmp_file, "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False)
    os.replace(tmp_file, cache_file)
    # settings.py:243-247 (re-lock setelah read lama -> stat file v2 tapi cache isi v1!)
    with constants.SETTINGS_LOCK:
        st = os.stat(constants.SETTINGS_FILE)
        _SETTINGS_CACHE_KEY = (os.path.abspath(constants.SETTINGS_FILE), st.st_mtime_ns, st.st_size)
        _SETTINGS_CACHE_VALUE = json.loads(json.dumps(merged))
    ```
  - **Skenario kegagalan:** (1) `load_settings()` concurrent dengan `save_settings()` menaruh data lama v1 di bawah kunci `(mtime_ns, size)` milik v2 sehingga pembacaan berikutnya mengembalikan konfigurasi basi permanen. (2) `cleanup_watch_data_for_anime()` tanpa `WATCH_DATA_LOCK` menimpa heartbeat player dan gagal menghapus kunci SQLite yang berbeda normalisasi (`Re:Zero` vs `Re_Zero`), sehingga data terhapus hidup kembali. (3) Dua request paralel ke Samehadaku/Lendrive saling menimpa `*.tmp` yang sama. (4) `get_mal_user_full_profile()` menulis ulang `mal_auth.json` di luar `MAL_AUTH_LOCK`, berisiko menimpa token baru hasil refresh. (5) `cancel_download()` + `resume_download()` sebelum worker lama selesai membuat worker lama menghapus `.part` milik unduhan baru.

- **[AUD-10] `Tinggi` | `TERBUKTI` — Event sinkronisasi Watchdog/Auto-Import dibuang diam-diam saat `LIBRARY_SYNC_LOCK` sedang terpakai**
  - **Lokasi:** `anibase/scanner.py:788-803`; `anibase/watcher.py:667-674, 723-725`
  - **Kutipan:**
    ```python
    if _constants.LIBRARY_SYNC_LOCK.acquire(blocking=False):
        return True
    app_log(f"{trigger_label} skipped because another library sync is already running.", "WARN")
    return False
    ```
  - **Skenario kegagalan:** Rename folder memicu 2 timer 3 detik bersamaan (`src` dan `dest`), atau file baru masuk saat `sync_all_library()` sedang fetch AniList -> event kedua langsung gagal `acquire(blocking=False)` dan tidak diantrekan ulang -> DB tidak sinkron sampai periodic sync 15 menit berikutnya. Hal yang sama terjadi pada `run_setup_metadata_job()` (`scanner.py:1093-1105`) yang tetap menandai setup `"complete"` walau sync dilewati.

- **[AUD-11] `Sedang` | `TERBUKTI` — Bug pencocokan season/part minor di `watchlist_tracker.py`, `mal.py`, `metadata.py`, dan `db.py`**
  - **Lokasi:** `anibase/watchlist_tracker.py:73-86, 119-132`; `anibase/integrations/mal.py:754-761`; `anibase/metadata.py:334-346`; `anibase/db.py:468, 567-579`; `anibase/download_manager.py:1341-1350`; `anibase/integrations/samehadaku.py:270`
  - **Skenario kegagalan:**
    1. `watchlist_tracker.py:119-132` menyatukan `Season N`, `Part N`, dan `Cour N` menjadi satu angka -> `"Season 2 Part 1"` dan `"Season 2 Part 2"` sama-sama mengembalikan `2`.
    2. `watchlist_tracker.py:81` menangkap angka pertama pada judul (`"86 - 05.mkv"` -> episode `86.0`).
    3. `mal.py:759` mengizinkan `or cand_sig == (None, None)` sehingga sinonim tanpa marker season dapat menandai season lain sebagai `in_library: True`.
    4. `metadata.py:334-346` regex `(?:season|s)\s*([0-9]+)` tanpa `\b` mencocokkan `"Macross 7"` sebagai Season 7 -> invalidasi cache tak berujung.
    5. `db.py:567-579` memotong episode desimal (`12.5` -> `12`), memakai `LIKE '%Overlord%'` tanpa `ESCAPE`, dan menolak Episode `0`.
    6. `download_manager.py:1350` menghasilkan ekstensi `...mkv (x265 hevc).mkv` untuk batch Lendrive; `samehadaku.py:270` hardcode `v2.samehadaku.how` sehingga mirror sah `samehadaku.email` mengembalikan 0 episode.

- **[AUD-12] `Sedang` | `TERBUKTI` — Bug cache basi, timezone/DST, socket leak 416, dan penanganan payload `None`/malformed**
  - **Lokasi:** `anibase/metadata.py:977-978, 1353, 1406-1411, 1504`; `anibase/integrations/mal.py:308-319, 467-471, 1232-1256`; `anibase/integrations/aniskip.py:43, 51, 75-76, 122`; `anibase/integrations/tenrai.py:187`; `anibase/download_manager.py:761-775`; `anibase/watch.py:80, 157`
  - **Skenario kegagalan:** (1) `get_cached_external_anime_info()` tanpa TTL (status ongoing beku selamanya), sedangkan `RELEASING` tanpa `next_airing` (`metadata.py:977`) selalu cache-miss di setiap hit. (2) `get_mal_user_animelist()` tidak memasukkan `limit`/`offset` ke nama file cache; `scrobble_episode_to_mal()` tidak menginvalidasi `mal_profile_cache`. (3) `get_cached_airing_schedule()` memakai wall-clock `time.time()` dan `local_tz` fixed-offset (bergeser 1 jam saat transisi DST), serta meng-cache hasil error kosong selama 5 menit. (4) `download_manager.py:761-775` rebind `resp` di dalam `with` pada HTTP 416 membocorkan socket. (5) `aniskip.py:75` `float(None)` -> `TypeError` tidak tertangkap; `mal.py:317` mengembalikan `access_token` kedaluwarsa saat refresh gagal. (6) `watch.py` menyimpan timestamp lokal naive yang terbalik urutannya saat DST fall-back.

- **[AUD-13] `Sedang` | `TERBUKTI` — Ketidakkonsistenan direktori tulis `watch.py`, `chmod 0o200` di Linux, dan batas variabel SQLite `NOT IN`**
  - **Lokasi:** `anibase/watch.py:68-69, 107-110`; `anibase/web/api/library_routes.py:505-512`; `anibase/scanner.py:1010-1044`; `anibase/web/api/library_routes.py:321-340, 439`
  - **Skenario kegagalan:** (1) `save_watch_history`/`status` tidak mengecek guard isolasi direktori seperti `load_*`, sehingga menulis ke `DB_PATH` produksi saat path JSON diarahkan ke direktori lain. (2) `handle_remove_readonly` menjalankan `os.chmod(path, stat.S_IWRITE)` (`0o200`) yang mencabut bit `r`/`x` direktori di Linux sehingga `rmtree` gagal `PermissionError`. (3) `NOT IN (?, ...)` gagal bila jumlah anime melampaui batas variabel SQLite; `is_movie="false"` via form dievaluasi `True`; `poster`/`banner` tidak menolak `\x00` atau nama terlalu panjang (HTTP 500).

---

### Area B — Keamanan (Asumsi LAN Access Aktif: `0.0.0.0:5000`)

- **[AUD-14] `Kritis` | `TERBUKTI` — Eksekusi biner arbitrer via `vlc_path` (termasuk dari Backup JSON) & Command Injection `.bat`/`.cmd` di Windows**
  - **Lokasi:** `anibase/player.py:10-63` (`L48`), `anibase/web/api/media_routes.py:517-519`, `anibase/web/api/backup_routes.py:208-226`, `anibase/web/api/settings_routes.py:131`
  - **Kutipan:**
    ```python
    # player.py:48
    if os.name == "nt" and os.path.splitext(path)[1].lower() not in {".exe", ".bat", ".cmd"}:
    # media_routes.py:519
    player_process = popen_gui_subprocess([effective_player, episode_path])
    # backup_routes.py:210-211
    allowed_keys = set(defaults.keys()) - {"action_token", "lendrive_cookie"}
    imported = {k: v for k, v in payload["settings"].items() if k in allowed_keys}
    ```
  - **Skenario kegagalan:** (a) Mengimpor file `anibase-backup-*.json` tak tepercaya yang berisi `"vlc_path": "/bin/sh"` atau biner/skrip lain langsung menimpa `vlc_path` tanpa validasi allowlist player, lalu dijalankan saat user menekan Play External. (b) Di Windows, mengizinkan `.bat`/`.cmd` membuat OS memanggil `cmd.exe` sehingga karakter `&`, `|`, `^`, `%VAR%` pada nama folder/file video `episode_path` dieksekusi sebagai perintah shell meski tanpa `shell=True`.

- **[AUD-15] `Kritis` | `TERBUKTI` — Auto-updater mengeksekusi arsip unduhan tanpa verifikasi SHA-256 atau tanda tangan kriptografis**
  - **Lokasi:** `anibase/desktop/updater.py:669-742, 955-975` (rincian penuh pada Area G `[AUD-32]`).
  - **Skenario kegagalan:** Aset rilis GitHub yang disusupi/dimodifikasi atau redirect ke host tak terverifikasi (`updater.py:692` menghilangkan `allowed_hosts` saat redirect) langsung diekstrak ke `install_dir` dan dijalankan -> RCE di mesin host.

- **[AUD-16] `Tinggi` | `TERBUKTI` — `action_token` statis dibocorkan ke setiap klien LAN -> Mutasi Watch Status, Kebocoran Review, dan Pemicuan MAL Scrobble Tanpa Autentikasi**
  - **Lokasi:** `anibase/web/helpers.py:135-138`, `anibase/settings.py:259-294`, `anibase/web/api/tracking_routes.py:393-587`
  - **Kutipan:**
    ```python
    # helpers.py:135-138
    def inject_action_token():
        return {"action_token": get_action_token()}
    # tracking_routes.py:562-563, 585-586
    if watched and not was_watched:
        scrobbled = api.trigger_mal_scrobble_if_enabled(anime_name, episode)
    ```
  - **Skenario kegagalan:** Dari 66 route POST, 61 dibatasi `@host_only`, namun 4 endpoint mutasi (`update_progress`, `api_mark_episode_watched`, `api_mark_episode_unwatched`, `api_update_watch_status_progress`) terbuka untuk LAN. Klien mana pun di LAN cukup membuka `GET /` (HTTP plaintext), mengambil `ANIBASE_ACTION_TOKEN` statis yang sama dengan host, lalu mengirim POST untuk merusak riwayat tontonan, membaca `user_score`/`user_comments` pribadi, dan men-scrobble episode palsu ke akun MyAnimeList pemilik. Selain itu, `POST /api/settings/detect-players` (`settings_routes.py:471`) tanpa `@require_action_token`, serta `GET /api/mal/login` & `GET /api/desktop/check-update` bermutasi/memanggil API pada GET.

- **[AUD-17] `Tinggi` | `TERBUKTI` — Symlink Escape pada `safe_join_media_path` (Arbitrary File Read/Stream di LAN)**
  - **Lokasi:** `anibase/utils.py:483-507`
  - **Kutipan:**
    ```python
    candidate_path = os.path.abspath(os.path.normpath(os.path.join(base_path, relative_path)))
    if os.path.commonpath([base_path, candidate_path]) != base_path:
        return None
    ```
  - **Skenario kegagalan:** `safe_join_media_path` hanya melakukan `abspath`/`normpath` tanpa `os.path.realpath`. Jika ada symlink di dalam folder anime/movie yang menunjuk keluar root (mis. `clip.mp4 -> /etc/passwd` atau `settings.json`), `GET /stream/<anime>/clip.mp4` membocorkan file host tersebut ke klien LAN.

- **[AUD-18] `Tinggi` | `TERBUKTI` — Path Traversal pada Direktori Unduhan & Cache Metadata/Karakter/AniSkip/Subtitle**
  - **Lokasi:** `anibase/download_manager.py:348-406` (`anibase/watcher.py:52-54`); `anibase/integrations/anilist.py:180`; `anibase/metadata.py:391, 735, 1041-1042`; `anibase/integrations/aniskip.py:35`; `anibase/subtitles.py:32-46`; `anibase/web/api/library_routes.py:124-136, 197-198`
  - **Kutipan:**
    ```python
    # download_manager.py:352, 367-368
    folder_basename = clean_auto_import_folder_name(clean_no_ep or clean_raw) or "Unknown Anime"
    target = os.path.join(ongoing, folder_basename)
    # aniskip.py:35 (sebelum int(mal_id) di baris 51)
    cache_file = os.path.join(_constants.ANISKIP_CACHE, f"{mal_id}_{int(episode_num)}.json")
    ```
  - **Skenario kegagalan:** (1) `anime_name=".."` melewati `clean_auto_import_folder_name` -> file unduhan ditulis ke direktori induk di luar library. (2) `movie_filename="../../user/Movies/film.mkv"` pada `api_update_anime_metadata_match` lolos `safe_join_media_path` & `clean_movie_title` lalu menulis JSON di luar `METADATA_CACHE`. (3) `anime_name=".."` pada `metadata.py:1041` dan `subtitles.py:33` menembus keluar `CHARACTER_CACHE`/`SUBTITLE_CACHE`; `mal_id="../../x"` pada `aniskip.py:35` membaca file di luar `ANISKIP_CACHE`.

- **[AUD-19] `Tinggi` | `TERBUKTI` — `DesktopApi.open_external(url)` mengeksekusi sembarang skema URL/file lokal**
  - **Lokasi:** `anibase/desktop/shell.py:174-179`
  - **Kutipan:**
    ```python
    def open_external(self, url):
        try:
            webbrowser.open(str(url))
        except Exception:
            pass
    ```
  - **Skenario kegagalan:** Tidak ada validasi skema `http://`/`https://` sebelum memanggil `webbrowser.open()` (`ShellExecuteW` di Windows, `xdg-open` di Linux). Jika XSS atau tautan jahat memanggil `open_external("file:///...")` atau UNC `\\attacker\share\evil.exe`, OS langsung mengeksekusi berkas/protokol tersebut.

- **[AUD-20] `Tinggi` | `TERBUKTI` — Celah SSRF: DNS Rebinding TOCTOU, Fail-Open `socket.gaierror`, dan `requests.get()` tanpa validasi di `metadata.py`**
  - **Lokasi:** `anibase/utils.py:843-861, 903-960`; `anibase/metadata.py:1051-1135`; `anibase/web/api/settings_routes.py:606, 647`; `anibase/download_manager.py:561, 595, 747-756`; `anibase/integrations/samehadaku.py:549, 583`
  - **Kutipan:**
    ```python
    # utils.py:843-846
    try:
        addr_info = socket.getaddrinfo(clean_host, None, type=socket.SOCK_STREAM)
    except socket.gaierror:
        return True
    ```
  - **Skenario kegagalan:** (1) `validate_external_provider_url()` melakukan DNS lookup terpisah dari `requests.get()` tanpa IP pinning (rentan DNS rebinding TTL=0 ke `127.0.0.1`/LAN/metadata cloud) dan fail-open saat `gaierror`. (2) `metadata.py:1051-1132` memanggil `requests.get()` mentah dengan `allow_redirects=True` dan tanpa batas ukuran body. (3) Cek domain berbasis substring (`"mediafire.com" in url`, `"pixeldrain.com" in url`) dapat dibypass oleh `https://evil.tld/pixeldrain.com/u/x`; `api_settings_test_lendrive` dan `start_download` mengizinkan sembarang host/port publik.

- **[AUD-21] `Tinggi` | `TERBUKTI` — Silent Downgrade `crypto.py` ke Base64 Plaintext (`portable_v1`) dengan bendera `"encrypted": True`**
  - **Lokasi:** `anibase/crypto.py:149-180, 275-284`
  - **Kutipan:**
    ```python
    except Exception as e:
        portable_str = base64.b64encode(raw_bytes).decode("ascii")
        return {"_format": "portable_v1", "encrypted": True, "payload": portable_str, ...}
    ```
  - **Skenario kegagalan:** Jika `portable_encrypt()` gagal, token OAuth MAL disimpan dalam Base64 polos namun ditandai `"encrypted": True` sehingga tidak pernah dimigrasikan ulang. Selain itu, `_get_or_create_vault_master_key()` memakai `O_CREAT | O_TRUNC` tanpa lock (race condition hilangnya kunci) dan mengembalikan kunci ephemeral walau penulisan file gagal; `.vault_key` disimpan tepat di folder induk yang sama dengan `cache/mal_auth.json`.

- **[AUD-22] `Sedang` | `TERBUKTI` — Eksposur LAN pada `/profile`, Penghapusan File Non-Video di `MOVIE_PATH`, DoS Disk via `/image-proxy`, dan Header/Transport Keamanan**
  - **Lokasi:** `anibase/web/routes_pages.py:1763-1831`; `anibase/web/api/library_routes.py:319-419, 453-458`; `anibase/web/api/media_routes.py:331-344, 571-603`; `anibase/subtitles.py:378-384, 622-624`; `anibase/web/helpers.py:1240-1281`; `main.py:224-239`; `tray_ui.py:271-276`
  - **Skenario kegagalan:**
    1. `GET /profile?refresh=1` tidak memakai `@host_only` -> klien LAN dapat membaca daftar anime/profil MAL pemilik dan memicu live API refresh berulang.
    2. `GET /image-proxy` dan `/poster/<random>` terbuka di LAN tanpa batas kuota disk/validasi anime -> klien LAN dapat memenuhi disk (8 MB per query string unik) dan menghabiskan kuota AniList.
    3. `api_delete_anime(is_movie=True)` tidak memverifikasi `VIDEO_EXTENSIONS` sebelum `os.remove()`; `get_subtitle` menerima `track=sidecar:<file_lain_di_folder>` dan `stream_map` non-integer.
    4. Transport LAN berjalan di HTTP plaintext memakai Werkzeug dev server (`threaded=True` tanpa batas koneksi/worker); CSP mengizinkan `script-src 'unsafe-inline'` dan `connect-src http: https:` tanpa `form-action 'self'`; HTML pembawa `action_token` tidak diberi `Cache-Control: no-store`.
    5. `save_screenshot` tidak mengecek magic bytes PNG dan mengembalikan path lokal penuh; `settings.json` menyimpan `action_token` & `lendrive_cookie` plaintext; beberapa API mengembalikan `str(e)` mentah.
    - *Catatan positif terverifikasi:* `debug=False` di seluruh entry point, CORS default same-origin (tanpa `ACAO: *`), `Host` header divalidasi (`block_untrusted_host_header`), dan tidak ada `shell=True` pada seluruh `subprocess`.

---

### Area C — Ketahanan

- **[AUD-23] `Tinggi` | `TERBUKTI` — Drive/Mountpoint Sekunder Tidak Terpasang Memicu Penghapusan Cache & Baris DB**
  - **Lokasi:** `anibase/scanner.py:59-96, 628-637, 890-909, 975-981`
  - **Kutipan:**
    ```python
    # cleanup_orphan_cache (scanner.py:628-637):
    available_base_paths = [path for path in get_valid_anime_paths()]
    if not available_base_paths: return summary
    ```
  - **Skenario kegagalan:** (1) User punya 2 folder library (`rootA` terpasang, `rootB` dilepas). `cleanup_orphan_cache()` hanya mengecek `available_base_paths` tidak kosong (tidak mengecek `failed_roots`), lalu menghapus seluruh cache anime milik `rootB`. (2) Di Linux, jika mountpoint `rootB` ada sebagai folder kosong (`/mnt/hdd/Anime`) saat HDD tidak ter-mount sementara `rootA` berisi anime, `sync_all_library()` menganggap `failed_roots=[]` dan menghapus seluruh anime `rootB` dari DB dan cache.

- **[AUD-24] `Tinggi` | `TERBUKTI` — `cleanup_orphan_cache()` menghapus seluruh cache subtitle `ass-v1` aktif & prefix match menghapus cache anime lain**
  - **Lokasi:** `anibase/scanner.py:429-466, 672-678, 734`; `anibase/subtitles.py:396-399`
  - **Skenario kegagalan:** (1) `clean_orphan_subtitles()` hanya mengecualikan folder `"movies"` di `SUBTITLE_CACHE`, sehingga folder `ass-v1` berisi seluruh cache ASS+font anime aktif ikut dihapus total. (2) Pencocokan awalan `stem_lower.startswith(f"{v}_")` saat menghapus `"Overlord"` ikut menghapus cache `"Overlord II"` (`Overlord_II.json`).

- **[AUD-25] `Tinggi` | `TERBUKTI` — Bug kunci error pada `get_hero_frame_result()` memicu badai retry 10x & membuang pesan error FFmpeg**
  - **Lokasi:** `anibase/thumbnails.py:350-355`
  - **Kutipan:**
    ```python
    last_error = result.get("error") or last_error
    last_status = result.get("status") or last_status
    if last_status in {"missing_binary", "shutting_down", "timeout"}:
        break
    ```
  - **Skenario kegagalan:** `make_media_generation_result()` (`ffmpeg.py:51-57`) mengembalikan kunci `"message"` (bukan `"error"`) dan status `"ffmpeg_unavailable"` (bukan `"missing_binary"`). Saat FFmpeg hilang atau `"busy"`, loop tidak berhenti dan mengulang 10 titik seek (~10 detik × 4 hero slot) sembari membuang stderr.

- **[AUD-26] `Tinggi` | `TERBUKTI` — Ketiadaan handling 429 `Retry-After` AniList, loop paginasi tak terbatas, dan `os.kill(SIGTERM)` keras di Windows**
  - **Lokasi:** `anibase/integrations/anilist.py:336-360, 600-655, 791-848`; `anibase/metadata.py:1447-1493`; `anibase/integrations/tenrai.py:255-287`; `anibase/desktop/updater.py:897-902`; `anibase/web/api/desktop_tracker_routes.py:54-57`; `tray_ui.py:266-282, 1415`
  - **Skenario kegagalan:** (1) HTTP 429 AniList tidak membaca `Retry-After`, paginasi studio/seiyuu/schedule menembak request tanpa jeda, dan `get_airing_schedule()` memakai `while True:` tanpa batas halaman; `fetch_anilist_seiyuu_detail()` tidak mengecek `can_attempt_anilist()`. (2) Rate limiter Tenrai membatasi sleep maksimal 3 detik sehingga `Retry-After: 30` langsung dilanggar. (3) `os.kill(os.getpid(), signal.SIGTERM)` di Windows memanggil `TerminateProcess` yang memutus WAL checkpoint dan `perform_graceful_shutdown()`. (4) Di `tray_ui.py`, kegagalan bind port 5000 tertelan diam-diam namun UI tetap membuka `http://127.0.0.1:5000/` dan menampilkan status `"Server Running"`.

- **[AUD-27] `Sedang` | `TERBUKTI` — Penanganan disk penuh (`ENOSPC`), leak file temp font ASS, auto-import loop duplikat, dan cache thumbnail tak pernah diinvalidasi**
  - **Lokasi:** `anibase/metadata.py:1037`; `anibase/integrations/mal.py:119, 1238, 1256`; `anibase/download_manager.py:835, 937`; `anibase/subtitles.py:478-510`; `anibase/watcher.py:301-321`; `anibase/thumbnails.py:97-118, 254-276`; `anibase/logging.py:26-86`
  - **Skenario kegagalan:** (1) `ENOSPC` pada `record_mal_scrobble()` memicu retry 3x PATCH ganda ke MAL; pada `metadata.py:1037` menyebabkan HTTP 500; pada `download_manager.py` meninggalkan `.part` penuh di disk. (2) Kegagalan ekstraksi font ASS membocorkan hingga 64 MiB `.font-*` per request karena `staged_fonts` baru diisi setelah FFmpeg sukses. (3) Jika `os.unlink(source_path)` gagal pasca-copy lintas filesystem di auto-import, file diduplikasi setiap 15 detik hingga disk penuh. (4) Thumbnail/hero frame tidak mengecek `mtime`/`size` video setelah file diganti. (5) `ANIBASE_VERBOSE_LOGS=1` tanpa `ANIBASE_LOG_LEVEL=DEBUG` membuat seluruh `debug_log()` terbuang.

---

### Area D — Performa

- **[AUD-28] `Kritis` | `TERBUKTI` — Unduhan gambar N+1 secara synchronous (30–60+ HTTP calls × 15s) di dalam `get_cached_anilist_info()`**
  - **Lokasi:** `anibase/metadata.py:1039-1105` (dan `anibase/metadata.py:698-706` pada `build_local_studio_fallback_projects()`)
  - **Kutipan:**
    ```python
    if "characters" in info: ... requests.get(char["image_url"], timeout=15) ...
    if "relations" in info: ... requests.get(rel_poster_url, timeout=15)
    if "recommendations" in info: ... requests.get(rec_poster_url, timeout=15)
    ```
  - **Skenario kegagalan:** Dijalankan synchronous di dalam request thread setiap kali `get_cached_anilist_info()` dipanggil (bahkan pada cache hit bila salah satu gambar gagal/404). Saat offline atau CDN lambat, satu halaman anime detail atau studio fallback memblokir thread server hingga beberapa menit.

- **[AUD-29] `Tinggi` | `TERBUKTI` — Operasi blocking di hot path request (`load_settings`, `udisksctl`, `ffprobe`/`ffmpeg`, `WATCHLIST_TRACKER_STATE_LOCK`)**
  - **Lokasi:** `anibase/settings.py:144-160, 236`; `anibase/utils.py:372-418`; `anibase/watchlist_tracker.py:459-584`; `anibase/thumbnails.py:164-198, 322-355`; `anibase/subtitles.py:428-486`; `anibase/web/routes_pages.py:1347`; `anibase/web/helpers.py:567-725`
  - **Skenario kegagalan:** (1) Setiap cache miss `settings.json` (dipanggil dari `before_request`) menjalankan `udisksctl` (hingga 5s per path tidak ter-mount) dan DNS `socket.getaddrinfo("lendrive.web.id")` tanpa timeout. (2) `check_ongoing_releases()` menahan `WATCHLIST_TRACKER_STATE_LOCK` sepanjang seluruh scrape jaringan sehingga membekukan `/api/ongoing-tracker/list`. (3) Video rusak/audio-only memblokir request thumbnail/hero/ASS hingga 105–300 detik di thread Flask; seek preview menahan slot `FFMPEG_SEMAPHORE(2)` hingga 180–360 detik saat timeout antrean hanya 1 detik.

- **[AUD-30] `Tinggi` | `TERBUKTI` — Penulisan progress tontonan O(N) + 2× `fsync` + full-table SQLite rewrite di setiap heartbeat, serta O(N²) FTS5 saat sync**
  - **Lokasi:** `anibase/watch.py:151-168, 264-282, 398-431`; `anibase/db.py:199`; `anibase/scanner.py:1029-1039`; `anibase/integrations/mal.py:656-810`
  - **Skenario kegagalan:** (1) Setiap heartbeat player membaca seluruh tabel SQLite, menulis & `fsync` penuh `watch_*.json` + `.bak`, me-`INSERT OR REPLACE` seluruh tabel SQLite, lalu membuka koneksi kedua untuk menulis baris yang sama lagi. (2) `DELETE FROM anime_fts WHERE name = ?` melakukan full virtual-table scan untuk setiap anime di dalam transaksi `sync_all_library` (O(N²)). (3) `enrich_mal_list_with_local_library()` melakukan `os.listdir` seluruh folder anime+season dan `load_settings()` berulang di setiap load `/profile`.

- **[AUD-31] `Sedang` | `TERBUKTI` — Cache memori & disk tanpa batas ukuran, kebocoran `_PAUSE_EVENTS`, thread tidak di-join, dan tidak ada HTTP connection pooling**
  - **Lokasi:** `anibase/download_manager.py:154-155, 1093-1108`; `anibase/watcher.py:272, 685, 857-883`; `anibase/media.py:400`; `anibase/web/helpers.py:68`; `anibase/thumbnails.py:507-509`; `anibase/web/api/library_routes.py:382, 417`; `anibase/integrations/aniskip.py:13-26, 68`
  - **Skenario kegagalan:** (1) `_PAUSE_EVENTS`, `_BATCH_TASKS`, `AUTO_IMPORT_FILE_STATE`, `_MOVIE_TECH_CACHE`, `_BG_META_LAST_ATTEMPT`, `MAL_OAUTH_SESSIONS`, dan seluruh direktori cache disk (`image_proxy`, `metadata`, `posters`, `thumbnails`, `samehadaku`, `lendrive`) tumbuh tanpa batas/eviction. (2) `seek-preview`, `DownloadWorker`, `BatchDownloadWorker`, dan `mal-scrobble` tidak di-join pada shutdown; `FFmpeg` yang sedang berjalan tidak diinterupsi oleh `SHUTDOWN_EVENT`. (3) Seluruh klien HTTP memakai `requests.get/post` mentah tanpa `requests.Session` (termasuk `aniskip.py` yang membuat `_ANISKIP_SESSION` namun tidak memakainya).

---

### Area E — Data, Migrasi, Backup & Restore

- **[AUD-32] `Tinggi` | `TERBUKTI` — Restore backup tidak atomik, tanpa validasi versi/tipe, tanpa rollback, dan data backup belum mencakup seluruh state**
  - **Lokasi:** `anibase/web/api/backup_routes.py:45-96, 182-316`
  - **Skenario kegagalan:** Format backup adalah JSON (`format: "anibase-settings-backup"`, `version: 2`, bukan ZIP sehingga bebas zip-slip). Namun: (1) `import_settings_backup()` tidak pernah memeriksa `version` maupun skema tiap field; (2) Mutasi `settings.json`, `watch_history`, `watch_status`, dan `anime_user_reviews` dilakukan berurutan tanpa snapshot/rollback—kegagalan di tengah meninggalkan state terbelah; (3) Error validasi di baris 186/190/192 selalu mengembalikan `redirect` meski klien meminta JSON; (4) `export_settings_backup()` menelan error query review (baris 92-95) dan tetap melabeli `"reviews"` berhasil diekspor; (5) Tabel `ongoing_watchlist`, `episode_release_notifications`, `mal_pending_scrobbles`, dan `mal_scrobble_cache.json` belum tercakup dalam backup.

- **[AUD-33] `Tinggi` | `TERBUKTI` — `migrate_legacy_runtime_data()` dapat menyalin `-wal`/`-shm` basi ke atas `library.db` baru**
  - **Lokasi:** `anibase/utils.py:245-259`
  - **Skenario kegagalan:** Jika `library.db` baru sudah ada tanpa `-wal`/`-shm` (tertutup bersih), sementara direktori legacy masih memiliki `library.db-wal` lama, `copy_file_if_missing` melewati `library.db` namun menyalin `-wal` lama -> korupsinya frame WAL SQLite. Selain itu `mal_auth.json`, `mal_*_cache.json`, `image_proxy`, dan `aniskip` tidak ikut dimigrasikan.

- **[AUD-34] `Sedang` | `TERBUKTI` — Penulisan non-atomik pada `image_proxy`, `aniskip`, `subtitles`, `utils` dan ketiadaan `PRAGMA foreign_keys`**
  - **Lokasi:** `anibase/web/api/library_routes.py:417-418`; `anibase/integrations/aniskip.py:100, 113`; `anibase/subtitles.py:167-168`; `anibase/utils.py:1137-1138`; `anibase/db.py:16-23`
  - **Skenario kegagalan:** Penulisan langsung `open(..., "wb"/"w")` tanpa temp+`os.replace` pada `image_proxy` (disajikan paralel dengan `max-age=86400`), `aniskip`, `clean_generated_subtitle_vtt`, dan `export_ico_to_png` berisiko menyajikan/meninggalkan file korup terpotong saat race atau crash. Ketiadaan `PRAGMA foreign_keys` meninggalkan baris yatim di `ongoing_watchlist`, `episode_release_notifications`, dan `mal_pending_scrobbles` saat anime dihapus.

---

### Area F — Test Suite

#### Hasil Eksekusi Penuh
- **Perintah:** `.venv/bin/python -m unittest discover -s tests -v`
- **Hasil:** **656 test dijalankan dalam 56.631 detik** (`real 57.348s`) — **`FAILED (failures=15, skipped=4)`**
- **Coverage:** Tool `coverage` / `pytest` tidak terpasang di `.venv` maupun sistem (tidak diinstal sesuai aturan read-only).

#### Klasifikasi 4 Test yang Di-skip
Seluruh 4 skip adalah test integrasi browser Playwright opt-in (`ANIBASE_BROWSER_TESTS=1`):
1. `test_ass_browser.AssBrowserTests.test_position_resize_cc_seek_switch_and_fallback`
2. `test_discord_presence.DiscordPresenceBrowserTests.test_only_playback_publishes_and_lifecycle_is_ordered`
3. `test_episode_thumbnails.EpisodeThumbnailBrowserTests.test_queue_limits_requests_and_recovers_without_reload`
4. `test_seek_preview.SeekPreviewTests.test_browser_hover_touch_switch_and_failed_preview`

#### Klasifikasi 15 Test yang Gagal (`TERBUKTI`)
1. **Kebocoran state global antar test (1 kegagalan):**
   - `test_watch_history.TenraiAdapterTests.test_schedule_keeps_valid_empty_anilist_window` — gagal di full suite karena test sebelumnya meninggalkan `_constants.ANILIST_UNAVAILABLE_UNTIL` aktif; **lulus (`0.000s`)** saat dijalankan terisolasi.
2. **Assertion usang pasca-redesign v2 / migrasi teks Inggris / reorganisasi `static/` (14 kegagalan):**
   - `test_caching_compression.py:89` (mencari `filename='core.css'`, aktual `css/core.css`)
   - `test_image_lcp_cls.py:31, 57, 72, 84` (4 test: `font-display: swap;`, markup lama Movies/External, path `fonts/...` vs `../fonts/...`)
   - `test_desktop.py:524` (mencari `.desktop-titlebar-spacer`)
   - `test_home.py:77, 188` (2 test: `this.classList.add('is-broken')` inline; hero reroll per sesi vs rotasi 30 menit saat ini)
   - `test_samehadaku.py:410` & `test_get_samehadaku_latest_episodes` (2 test: mengharapkan teks Indonesia `"terputus"` dan `"2 Jam yang lalu"`, aktual sudah Inggris)
   - `test_watch_history.py:1634, 1701, 1802, 2738` (4 test: markup/label v1 lama `Season%202.jpg`, `Match this movie`, `Episode 5 (1 of 2 available)`, `Media Player Not Set`)

- **[AUD-35] `Tinggi` | `TERBUKTI` — Test menyentuh data mesin asli (`~/.local/share/AniBase/`), path OS hardcoded, dan test browser rusak**
  - **Lokasi:** `tests/test_spotlight.py:13-50, 66`; `tests/test_crypto.py:28, 70, 95`; `main.py:187-197` (diimpor 19 file test); `tests/test_discord_presence.py:223`; `tests/test_episode_thumbnails.py:36, 42, 68`; `tests/test_seek_preview.py:165, 215`; `tests/test_ass_browser.py:30, 102`; `tests/test_external_anime.py:395`
  - **Skenario kegagalan:** (1) `test_spotlight.py` membaca `library.db`/`settings.json` asli mesin; `test_crypto.py` membaca/menulis `~/.local/share/AniBase/.vault_key` asli; `import main` mengeksekusi `init_db()` & migrasi di direktori data asli. (2) 3 test browser hardcode `channel='msedge'` (gagal di Linux) dan 2 test merujuk path aset lama `static/player.js` & `static/episode-thumbnails.js` (sudah pindah ke `static/js/`). (3) `test_external_anime.py:395` memakai `datetime.now().timestamp() + 3600` (berisiko flaky menjelang tengah malam). Tidak ditemukan test yang melakukan HTTP live ke internet tanpa mock.

- **[AUD-36] `Tinggi` | `TERBUKTI` — 3 Modul/Skrip dan 27 Route Penting Tanpa Test Sama Sekali**
  - **Modul/Skrip (0 test):** `anibase/integrations/jikan.py`, `scripts/build_windows.py`, `scripts/release_check.py`; serta fungsi auto-update inti di `anibase/desktop/updater.py` (`_download_release_archive`, `_write_and_launch_update_helper`, `start_auto_update`, `get_auto_update_status`, `start_update_checker_service`).
  - **27 dari 119 route tanpa test:**
    - Media/Page (5): `GET /image-proxy` (sensitif SSRF/disk!), `GET /banner/<anime_name>`, `GET /hero-frame/<anime_name>/<path:episode>`, `GET /about`, `GET /mal/profile`.
    - Desktop Auto-Updater (2): `POST /api/desktop/update/install`, `GET /api/desktop/update/status`.
    - Schedule & Watch Status (3): `GET /api/schedule-alerts`, `POST /api/watch-status/mark-watched`, `POST /api/watch-status/mark-unwatched`.
    - Settings Auto-Import (3): `POST /settings/auto-import/{scan,dismiss,dismiss-all}`.
    - MAL (2): `POST /api/mal/disconnect`, `POST /api/mal/resync-pending`.
    - Samehadaku & Lendrive Download Controls (12): `POST /api/samehadaku/download/{cancel,clear,batch/cancel}`, `POST /api/lendrive/cookie`, serta seluruh kontrol `POST/GET /api/lendrive/download/{cancel,clear,pause,resume,status,batch/cancel,batch/status,queue/settings}`.

---

### Area G — Build, Packaging & Dependensi

- **[AUD-37] `Kritis` | `TERBUKTI` — Auto-Updater Tanpa Checksum/Signature, Redirect Tanpa Allowlist, Zip-Bomb, Non-Atomik, & TOCTOU**
  - **Lokasi:** `anibase/desktop/updater.py:631-645, 690-695, 707-740, 756-798, 839-853, 907-975`
  - **Kutipan:**
    ```python
    # updater.py:692 (tidak meneruskan allowed_hosts=_ALLOWED_ASSET_DOWNLOAD_HOSTS)
    ok, safe_next, err = validate_external_provider_url(next_url)
    # updater.py:851-852 (fallback Linux tanpa rsync -> tidak mengecualikan data user!)
    "else\n" f"  cp -a {src_q}/. {dst_q}/\n"
    ```
  - **Skenario kegagalan:** (1) Tidak ada verifikasi SHA-256, tidak ada verifikasi tanda tangan, dan tidak ada cek `downloaded == expected_size`. (2) Redirect 3xx melepas allowlist domain GitHub. (3) Ekstraksi ZIP tidak membatasi total uncompressed size (rentan zip-bomb). (4) Penggantian file dilakukan in-place tanpa backup/rollback, dan fallback Linux `cp -a` tidak mengecualikan file data portabel serta tidak membersihkan file `_internal` lama; `_bat_escape` di Windows hanya escape `%`. (5) `start_auto_update()` melepas `_AUTO_UPDATE_LOCK` sebelum cek jaringan sehingga 2 klik paralel menimpa file ZIP yang sama.

- **[AUD-38] `Tinggi` | `TERBUKTI` — Guard Versi Python 3.12 Terbypass Default (`"1"`) & Kebijakan Versi Tidak Konsisten**
  - **Lokasi:** `scripts/build_arch_linux.py:276-298`; `scripts/setup_dev.ps1:23-26`; `scripts/setup_dev.sh:89-105`; `scripts/build_windows.py:114-126`
  - **Kutipan:**
    ```python
    # scripts/build_arch_linux.py:291
    if allow_current or os.environ.get("ANIBASE_ALLOW_BUILD_PYTHON", "1") in ("1", "true", "True"):
        return
    ```
  - **Skenario kegagalan:** Menjalankan build rilis pada `.venv` saat ini (Python 3.14.10) diam-diam melewati syarat Python 3.12.x (`AGENTS.md` §1) karena default env adalah `"1"`; `build_windows.py` membangun wheel `proxy-tools` memakai Python host (3.14) untuk paket Windows `cp312`; `setup_dev.ps1` menolak dev Python selain 3.12 (bertentangan dengan `setup_dev.sh` & `AGENTS.md`).

- **[AUD-39] `Tinggi` | `TERBUKTI` — Build Tidak Reproduktif: Dependensi Tidak Di-pin, `FFmpeg` `latest` Tanpa Checksum, & Celah Paket Rilis**
  - **Lokasi:** `requirements.txt:1-10`; `scripts/build_windows.py:35-38, 67-80, 107, 122, 492-493`; `scripts/build_arch_linux.py:624-640, 798-826, 893, 904`; `scripts/release_check.py:26-32`
  - **Skenario kegagalan:**
    1. Seluruh 10 paket di `requirements.txt` memakai range longgar tanpa lockfile/hash; `PyInstaller` & `ziglang` (~150 MB+ build-only) dipaksa masuk ke `requirements.txt` runtime.
    2. `build_windows.py` mengunduh `ffmpeg-master-latest-win64-gpl.zip` (floating `latest`) & Python embeddable tanpa SHA-256, mengekstrak Python ZIP dengan `zf.extractall()` tanpa zip-slip guard, dan membiarkan 6 dependensi Windows tanpa batas versi.
    3. `build_arch_linux.py:801,805,812` membocorkan `__pycache__/*.cpython-314.pyc` (memuat path lokal `/home/anzu/...`), folder internal `docs/`, dan skrip dev `tools/probe_tenrai.py` ke rilis source; launcher source Linux tidak memakai `--system-site-packages` (mematahkan `gi`/GTK); biner `tools/vlc` & `tools/zenity` di rilis standalone butuh system `PySide6` + `QtMultimedia` yang sengaja di-exclude.
    4. `release_check.py:26-32` (`PRIVATE_RUNTIME_FILES`) melewatkan `mal_auth.json`, `.vault_key`, `library.db-wal`, `library.db-shm`, dan `version_state.json`.
    5. `build_arch_linux.py:1120-1175` merujuk workflow `.github/workflows/build-release.yml` & `build-windows.yml` yang tidak ada di repo; `launcher.c` (`build_windows.py:281-289`) memakai `lstrcatW` tanpa batas ukuran.
    - *Catatan CVE:* `pip-audit`, `bandit`, `ruff`, dan `mypy` tidak terpasang sehingga pemindaian CVE otomatis tidak dapat dijalankan (lihat Bagian 3.3).

---

### Area H — Kualitas Kode

- **[AUD-40] `Sedang` | `TERBUKTI` — Exception Ditelan Diam-Diam (`except Exception: pass`) di 100+ Lokasi**
  - **Lokasi:** `anibase/desktop/shell.py` (45 blok), `tray_ui.py` (38 blok), `anibase/watch.py` (13 blok), `anibase/metadata.py:999-1000, 1055-1103`, `anibase/integrations/mal.py:829, 887, 1106, 1167`, `anibase/media.py:41, 112, 334, 543`, `anibase/settings.py:314, 321, 342`, `anibase/db.py:22-23`, `anibase/download_manager.py:601`. (Tidak ditemukan bare `except:` maupun komentar `TODO`/`FIXME`/`HACK`/`XXX` di seluruh repo.)
  - **Skenario kegagalan:** Kegagalan SQLite PRAGMA/write, kegagalan simpan state jendela, kegagalan registrasi startup OS, atau error `ffprobe` (yang kemudian meng-cache dict kosong permanen di `_MOVIE_TECH_CACHE`) lenyap tanpa jejak log.

- **[AUD-41] `Sedang` | `TERBUKTI` — Duplikasi Logika Kritis yang Sudah / Berisiko Divergen & Cabang Produksi `"MagicMock"`**
  - **Lokasi:**
    - 5 parser season/part berbeda (`metadata.py:31, 327, 386, 518`, `watchlist_tracker.py:114`).
    - 2 loop FFmpeg thumbnail vs hero (`thumbnails.py:108` vs `266` — sudah divergen menjadi bug `[AUD-25]`).
    - 3 loop redirect SSRF (`utils.py:903`, `settings_routes.py:643`, `download_manager.py:744`).
    - 4 salinan pembersihan `LD_LIBRARY_PATH` (`main.py:18`, `tray_ui.py:12`, `shell.py:13`, `updater.py:864`).
    - 2 helper cache non-atomik (`samehadaku.py:32`, `lendrive.py:55`), 2 daftar dependensi (`requirements.txt` vs `build_windows.py:67`), 8 cabang `type(...).__name__ == "MagicMock"` di kode produksi `anibase/desktop/shell.py:84-1568`.
  - **Skenario kegagalan:** Perbaikan pada satu salinan (mis. SSRF, season parser, atau FFmpeg error key) tidak ikut memperbaiki salinan lainnya; cabang `MagicMock` membuat unit test desktop melewati jalur GTK/threading asli.

- **[AUD-42] `Rendah` | `TERBUKTI` — Dead Code, Logging Respons Mentah, dan String Bahasa Indonesia di Backend**
  - **Dead code:** `anibase/player.py:66-80` (`_linux_xdg_data_dirs`), `anibase/media.py:53-113` (`get_video_resolution`, `get_video_duration`), `anibase/integrations/aniskip.py:13-26` (`_ANISKIP_SESSION`), `anibase/integrations/jikan.py:35` (`fetch_jikan_seiyuu_detail` tidak terpakai), `tray_ui.py:33` (`APP_HOST`), `anibase/desktop/shell.py:693` (cabang duplikat), `anibase/web/helpers.py:543, 789` (alias legacy), `anibase/__init__.py` (4 re-export tertimpa).
  - **Logging & Copy:** `mal.py:315,503,1252`, `tracking_routes.py:114`, `anilist.py:359`, `subtitles.py:682` mencatat body respons/stderr mentah tanpa truncating/sanitasi newline; puluhan pesan error/notifikasi di `updater.py`, `mal.py`, `utils.py`, `scanner.py`, `tray_ui.py`, `download_manager.py`, `watchlist_tracker.py` masih berbahasa Indonesia (melanggar kontrak English-only `AGENTS.md` §4).

---

## Fase 3: Tabel Master Temuan, Batch Perbaikan & Batasan Audit

### 3.1 Tabel Master Temuan

| ID | Tingkat | Area | `file:baris` | Deskripsi Singkat | Status | Saran Perbaikan | Usaha |
| --- | --- | --- | --- | --- | --- | --- | :---: |
| AUD-01 | Kritis | A | `anibase/scanner.py:911-1058` | Shutdown di tengah `sync_all_library` menghapus seluruh anime belum terpindai & cache-nya | SELESAI (B3) | Set `can_delete_stale = False` jika `is_shutdown_requested()` / `wait_for_shutdown()` memutus loop scan | S |
| AUD-14 | Kritis | B | `anibase/player.py:48`, `backup_routes.py:210`, `media_routes.py:519` | `vlc_path` arbitrer dari backup JSON + `.bat`/`.cmd` command injection di Windows | SELESAI (B1) | Kecualikan `vlc_path` saat export/import backup; tolak `.bat`/`.cmd` & skrip lain di `diagnose_vlc_path` | M |
| AUD-15 / AUD-37 | Kritis | B, G | `anibase/desktop/updater.py:631-975` | Auto-updater tanpa SHA-256/signature, redirect lepas allowlist, tanpa batas zip-bomb, non-atomik tanpa rollback, TOCTOU lock | SELESAI (B7) | Publikasikan & verifikasi manifest SHA-256 (`SHA256SUMS.txt` / `.sha256` / GitHub `digest`), kunci allowlist pada setiap redirect, tambah batas uncompressed & entry-count & anti-symlink, tambah backup/rollback & pengecualian data portabel pada helper Windows/Linux, validasi karakter `.bat`, serta tahan `_AUTO_UPDATE_LOCK` hingga transisi `"checking"` | L |
| AUD-28 | Kritis | D | `anibase/metadata.py:1039-1105, 698-706` | 30–60+ HTTP download gambar synchronous di setiap `get_cached_anilist_info()` & N+1 studio fallback | SELESAI (B4) | Pindahkan unduhan gambar karakter/relasi/rekomendasi ke worker pool async terbatasi + negative cache 10m; set `allow_fetch_missing=False` di studio fallback | M |
| AUD-16 | Tinggi | B | `anibase/web/helpers.py:135-138`, `tracking_routes.py:393-587` | `action_token` statis bocor ke LAN -> mutasi watch status, baca review, & pemicuan MAL scrobble oleh klien LAN | SELESAI (B2) | Pisahkan `get_lan_action_token()` untuk klien LAN; blokir MAL scrobble & review pribadi dari LAN; wajibkan token pada `POST /api/settings/detect-players` | M |
| AUD-17 | Tinggi | B | `anibase/utils.py:483-507` | `safe_join_media_path` tidak memanggil `os.path.realpath()` (symlink escape di `/stream` dsb.) | SELESAI (B1) | Resolve `os.path.realpath` pada `base_path` dan `candidate_path` + tolak `\x00` & empty/`.` | S |
| AUD-18 | Tinggi | B | `download_manager.py:348-406`, `anilist.py:180`, `library_routes.py:197`, `aniskip.py:35`, `subtitles.py:33`, `metadata.py:1041` | Path traversal via `..` / path relatif pada destinasi download & penulisan/pembacaan cache | SELESAI (B1) | Validasi `is_resolved_path_inside()` di semua path cache & download; gunakan `safe_cache_name()` seragam; cast `int(mal_id)` sebelum bangun path | M |
| AUD-19 | Tinggi | B | `anibase/desktop/shell.py:174-179` | `DesktopApi.open_external()` meneruskan skema URL arbitrer ke `webbrowser.open()` | SELESAI (B1) | Hanya izinkan skema `http`/`https` dengan `netloc` valid | S |
| AUD-20 | Tinggi | B | `anibase/utils.py:843-861, 903-960`, `metadata.py:1051-1135`, `settings_routes.py:606`, `download_manager.py:561,595` | DNS rebinding TOCTOU, fail-open `gaierror`, `requests.get()` mentah di `metadata.py`, cek host substring | SELESAI (B2) | Fail-closed pada `gaierror`, IP pinning di `_PinnedPublicAdapter`, unduhan gambar `metadata.py` via `safe_provider_get` + batas ukuran, konsolidasi redirect loop, `host_matches_allowlist` | L |
| AUD-21 | Tinggi | B | `anibase/crypto.py:149-180, 275-284` | Silent downgrade ke Base64 plaintext (`encrypted: True`), race `O_TRUNC` `.vault_key`, key ephemeral | SELESAI (B2) | Hapus silent Base64 downgrade (angkat `RuntimeError`), gunakan `_VAULT_KEY_LOCK` + `O_CREAT \| O_EXCL` + `fsync` saat membuat `.vault_key` | M |
| AUD-02 | Tinggi | A | `anibase/integrations/tenrai.py:643-648` | `url_for` tidak diimpor -> `NameError` HTTP 500 saat Tenrai tanpa gambar | SELESAI (B5) | Ganti langsung ke `"/static/img/arcana.jpg"` | S |
| AUD-03 | Tinggi | A | `anibase/download_manager.py:47, 102, 965-979` | Self-deadlock `_TASKS_LOCK` di `pause_download()` | SELESAI (B5) | Panggil `_process_download_queue()` di luar blok `with _TASKS_LOCK:` | S |
| AUD-04 | Tinggi | A | `anibase/integrations/anilist.py:180-181`, `metadata.py:391` | `refresh_anilist_metadata()` menulis `<anime_name>.json` mentah -> loop recovery tak berujung / error Windows | SELESAI (B1) | Gunakan `safe_cache_name(anime_name)` konsisten dengan pembaca | S |
| AUD-05 | Tinggi | A | `download_manager.py:241-290`, `watcher.py:37-127`, `metadata.py:1531-1538` | Pencocokan download/auto-import/schedule tanpa guard season/part & merusak judul numerik/CJK | SELESAI (B5) | Terapkan `titles_have_season_part_conflict()` + `extract_season_part_signature()` seragam dan jaga judul numerik/CJK di `watcher.py` | M |
| AUD-06 | Tinggi | A | `anilist.py:385-450, 634, 830`, `metadata.py:1286, 1479` | Field `None` valid dari GraphQL AniList memicu `AttributeError`/`TypeError` & outage 60s | SELESAI (B5) | Gunakan `(obj.get("k") or {})` / guard `None` dan `(t.get("rank") or 0)` di seluruh parser GraphQL | S |
| AUD-07 | Tinggi | A | `anibase/metadata.py:1113, 1127-1135` | `get_anilist_poster()` menulis HTML error 404/429/503 ke `.jpg` permanen | SELESAI (B4) | Validasi `status_code == 200`, `Content-Type: image/*`, magic bytes gambar (`_is_valid_image_bytes`), non-empty, dan tulis atomik | S |
| AUD-08 | Tinggi | A | `anibase/watch.py:297-315` | Cek `sys.modules.get("main")` gagal saat dijalankan sebagai `__main__` -> MAL scrobble terlewat | SELESAI (B5) | Fallback impor langsung `trigger_mal_scrobble_if_enabled` & `clear_mal_scrobble_record` dari `anibase.integrations.mal` | S |
| AUD-09 | Tinggi | A, E | `settings.py:104-258`, `watch.py:481-537`, `samehadaku.py:59`, `lendrive.py:134`, `mal.py:413`, `download_manager.py:649,872` | Race condition: TOCTOU cache `settings.py`, lost-update RMW, `.tmp` bersama, token MAL tertimpa, watch resurrection | SELESAI (B5) | Verifikasi `read_cache_key == current_key` di `settings.py`; pakai `atomic_write_json_file` di scraper; kunci `WATCH_DATA_LOCK` di `cleanup_watch_data_for_anime` & `MAL_AUTH_LOCK` di `get_mal_user_full_profile`; pakai `run_id` & `O_CREAT \| O_EXCL` untuk `.part` | L |
| AUD-10 | Tinggi | A, C | `anibase/scanner.py:788-803, 1093`, `anibase/watcher.py:667-725` | Event Watchdog/sync dibuang permanen saat `LIBRARY_SYNC_LOCK` sibuk; setup selesai walau sync skipped | SELESAI (B3) | Tambahkan queue `LIBRARY_SYNC_PENDING_ANIMES` + drain thread setelah lock dilepas; tunggu/retry & cek return `sync_all_library` di `run_setup_metadata_job` | M |
| AUD-23 | Tinggi | C | `anibase/scanner.py:59-96, 628-637, 890-981` | Drive sekunder dilepas / mountpoint kosong menghapus cache & baris DB anime di drive tersebut | SELESAI (B3) | Fallback `get_configured_anime_paths()` ke settings, deteksi mountpoint kosong tak ter-mount (`is_likely_unmounted_mountpoint`), & tolak `cleanup_orphan_cache` jika ada `failed_roots` | M |
| AUD-24 | Tinggi | C | `anibase/scanner.py:429-466, 672-678, 734` | `cleanup_orphan_cache` menghapus folder `ass-v1` aktif; prefix match menghapus cache anime lain | SELESAI (B3) | Lindungi `ass-v1` bersama `movies`, terapkan longest-prefix owner check untuk mencegah tabrakan prefix antar-anime, & perbaiki ekstraksi nama anime bergaris bawah di `clean_orphan_thumbnails` | M |
| AUD-25 | Tinggi | C | `anibase/thumbnails.py:350-355` | `get_hero_frame_result` cek key `"error"` & `"missing_binary"` yang salah -> badai 10x retry | SELESAI (B4) | Konsolidasikan ke `_generate_video_frame_result` bersama (`"message"`, `"ffmpeg_unavailable"`, break cepat saat `"busy"`/`"error"`, cap seek attempts) | S |
| AUD-26 | Tinggi | C | `anilist.py:336-848`, `metadata.py:1447`, `tenrai.py:255`, `updater.py:897`, `tray_ui.py:266-282` | Tanpa 429 `Retry-After` AniList, `while True` tanpa cap, `os.kill(SIGTERM)` keras di Windows, silent port bind failure | SELESAI (B6) | Hormati `Retry-After` di AniList & Tenrai, batasi `max_pages`, tambah guard cooldown di seiyuu, graceful exit Windows tanpa `TerminateProcess`, cek bind port Flask via `flask_ready_event` di `tray_ui.py` | M |
| AUD-29 | Tinggi | D | `settings.py:144,236`, `utils.py:393`, `watchlist_tracker.py:459`, `thumbnails.py:164`, `routes_pages.py:1347` | Blocking `udisksctl` + DNS di `load_settings()`, lock ditahan saat network I/O, FFmpeg synchronous lama | SELESAI (B4) | Tanpa DNS di `load_settings()`, cooldown 60s & timeout 2s pada `udisksctl`, lepas `WATCHLIST_TRACKER_STATE_LOCK` saat HTTP scrape, cap percobaan seek FFmpeg | M |
| AUD-30 | Tinggi | D | `watch.py:151-282, 398-431`, `db.py:199`, `scanner.py:1029`, `mal.py:656-810` | Heartbeat O(N) full rewrite + 2× `fsync`, O(N²) FTS5 delete per baris saat sync, scan FS berulang di `/profile` | SELESAI (B4) | Tulis 1 baris SQLite per heartbeat + debounced JSON backup flush (di-flush saat shutdown); batch FTS5 O(N) (`sync_anime_fts_batch`); cache TTL indeks lokal di `/profile` | M |
| AUD-32 | Tinggi | E | `anibase/web/api/backup_routes.py:45-316` | Restore tidak atomik, abaikan `version`, tanpa rollback, error review ditelan saat export, tabel tracker tidak di-backup | SELESAI (B6) | Validasi `version` & skema sebelum tulis; snapshot pre-restore & rollback penuh (settings/watch/DB) saat gagal; kembalikan JSON error jika `want_json`; jangan klaim `reviews` saat query DB gagal; sertakan tabel tracker opsional | M |
| AUD-33 | Tinggi | E | `anibase/utils.py:245-259` | Migrasi legacy menyalin `-wal`/`-shm` lama ke atas `library.db` baru | SELESAI (B3) | Salin `-wal`/`-shm` hanya jika `library.db` baru disalin pada migrasi yang sama; tambahkan `mal_auth.json` (`0o600`), `mal_scrobble_cache.json`, `mal_profile_cache.json`, `image_proxy`, dan `aniskip` | S |
| AUD-35 | Tinggi | F | `tests/test_spotlight.py`, `test_crypto.py`, `test_caching_compression.py`, `test_image_lcp_cls.py`, `test_watch_history.py`, dll. | 15 test gagal (14 stale + 1 state leak), beberapa test menyentuh `~/.local/share/AniBase/` asli & hardcode `msedge` | SELESAI (B8) | Perbaiki seluruh assertion usang v2/Inggris/Samehadaku, reset `ANILIST_UNAVAILABLE_UNTIL` di `test_watch_history.py`, isolasi `USER_DATA_DIR`/`.vault_key` di `test_spotlight.py` & `test_crypto.py` ke `TemporaryDirectory`, pin tanggal di `test_external_anime.py`, pakai `PLAYWRIGHT_CHANNEL` & path `static/js/` pada test browser | M |
| AUD-36 | Tinggi | F | 27 route + `jikan.py`, `build_windows.py`, `release_check.py`, `updater.py` | 27 route (termasuk `/image-proxy`, `/api/desktop/update/install`) dan 3 modul/skrip memiliki 0 test | SELESAI (B8) | Seluruh 27 route, `jikan.py`, `build_windows.py`, `release_check.py`, dan inti `updater.py` kini tercakup oleh test terisolasi (`test_security_b2`, `test_backup_shutdown_cache_b6`, `test_updater_build_b7`, `test_routes_and_hygiene_b8`) | L |
| AUD-38 | Tinggi | G | `scripts/build_arch_linux.py:291`, `scripts/setup_dev.{sh,ps1}`, `scripts/build_windows.py:114` | Default `ANIBASE_ALLOW_BUILD_PYTHON="1"` membypass guard Python 3.12; kebijakan versi bertentangan | SELESAI (B7) | Ubah default `ANIBASE_ALLOW_BUILD_PYTHON` ke `"0"` agar build rilis menegakkan Python 3.12.x, samakan aturan 3.10+ dev / 3.12.x release di `setup_dev.sh` & `setup_dev.ps1` | S |
| AUD-39 | Tinggi | G | `requirements.txt`, `scripts/build_windows.py:35-493`, `scripts/build_arch_linux.py:624-904`, `scripts/release_check.py:26-32` | Dependensi tidak di-pin, FFmpeg `latest` tanpa checksum/zip-slip guard, bocor `.pyc`/`docs/`, `PRIVATE_RUNTIME_FILES` kurang | SELESAI (B7) | Pisahkan `PyInstaller`/`ziglang` ke `requirements-build.txt`, pin versi wheel Windows & FFmpeg `7.1.1` + SHA-256 + `safe_extract_zip()` + `append_wstr` terbatasi di `launcher.c`, tulis `SHA256SUMS.txt` di kedua builder, exclude `__pycache__`/`*.pyc`/`docs/`/`tools/*.py`, tambah `--system-site-packages` pada launcher source Linux, lengkapi `PRIVATE_RUNTIME_FILES` + cek bytecode di `release_check.py` | L |
| AUD-22 | Sedang | B | `routes_pages.py:1763`, `library_routes.py:319-458`, `media_routes.py:331-603`, `helpers.py:1240-1281`, `main.py:224` | `/profile?refresh=1` terbuka di LAN, disk-fill `/image-proxy`, delete non-video, CSP `'unsafe-inline'`, HTTP plaintext + Werkzeug dev server | SEBAGIAN (B2: `/profile` `@host_only`, `/image-proxy` LRU + atomik, `no-store` HTML, `form-action 'self'`) | Tambah `@host_only` pada `/profile`, cap LRU `/image-proxy`, set `no-store` HTML & `form-action 'self'`; WSGI produksi opsional di tahap lanjutan | M |
| AUD-11 | Sedang | A | `watchlist_tracker.py:73-132`, `mal.py:759`, `metadata.py:334`, `db.py:468,567`, `samehadaku.py:270`, `download_manager.py:1350` | Bug season/part minor, `Macross 7` regex tanpa `\b`, `LIKE` tanpa escape, Episode `0` ditolak, mirror `samehadaku.email` patah | SELESAI (B5) | Unifikasi `(season, part)` & `titles_have_season_part_conflict`, tambah `\b` pada regex season, perbaiki query SQLite exact match & Episode `0`/desimal, regex host dinamis Samehadaku, sanitasi ekstensi Lendrive | M |
| AUD-12 | Sedang | A, C | `metadata.py:977,1353,1406,1504`, `mal.py:308,467,1232`, `aniskip.py:43,75`, `download_manager.py:761`, `watch.py:80` | Cache external tanpa TTL, `RELEASING` cache-miss loop, `animelist` cache abaikan offset, DST fixed-offset, socket leak HTTP 416 | SELESAI (B5) | Tambah TTL external cache (6j ongoing / 7h finished) & cooldown 6j `RELEASING` tanpa `next_airing`, masukkan `offset`/`limit` ke cache key MAL + invalidasi pasca-scrobble + tolak token kedaluwarsa, pakai `time.monotonic()` & `.astimezone()`, tutup response 416 dengan benar, guard `None` di AniSkip | M |
| AUD-13 | Sedang | A, E | `watch.py:68-110`, `library_routes.py:321,439,505`, `scanner.py:1010` | `watch.py` write abaikan isolasi dir, `chmod 0o200` rusak di Linux, `NOT IN` batas SQLite, `is_movie="false"` truthy | SELESAI (B1/B4/B8) | Guard direktori `_use_sqlite_watch_store` di `watch.py`, `0o700`/`0o600` (+ parent dir) di `handle_remove_readonly`, chunk `IN` 400-baris di `scanner.py`, dan parse bool ketat `is_movie` | S |
| AUD-27 | Sedang | C | `metadata.py:1037`, `mal.py:119,1238`, `subtitles.py:478`, `watcher.py:301`, `thumbnails.py:97,254`, `logging.py:26` | Crash/duplikat saat `ENOSPC`, leak temp font ASS, loop copy auto-import, thumbnail basi, `debug_log()` terbuang | SELESAI (B6) | Tangkap `OSError` penulisan cache metadata/MAL scrobble & hapus `.part` pada `ENOSPC`, bersihkan `font_candidates` di `finally`, cegah loop re-copy auto-import pasca gagal unlink, validasi mtime thumbnail, sinkronkan level `ANIBASE_VERBOSE_LOGS` | M |
| AUD-31 | Sedang | D | `download_manager.py:154,1105`, `watcher.py:272,685,857`, `media.py:400`, `thumbnails.py:507`, `aniskip.py:13` | Cache memori & disk tanpa cap, `_PAUSE_EVENTS` bocor, worker tidak di-join saat shutdown, tanpa `requests.Session` | SELESAI (B6) | Bersihkan `_PAUSE_EVENTS`/`_CANCEL_EVENTS` saat selesai, prune `AUTO_IMPORT_FILE_STATE` berbatas 1024, aktifkan `_ANISKIP_SESSION` di `aniskip.py`, bersihkan cache profil saat `/api/mal/disconnect` | M |
| AUD-34 | Sedang | E | `library_routes.py:417`, `aniskip.py:100,113`, `subtitles.py:167`, `utils.py:1137`, `db.py:16-23` | Penulisan cache non-atomik & ketiadaan `PRAGMA foreign_keys` | SELESAI (B6) | Penulisan atomik temp+`os.replace` di `subtitles.py` (`clean_generated_subtitle_vtt`) & `utils.py` (`export_ico_to_png`) (melengkapi `image_proxy` B2 & `aniskip` B5) + `delete_anime_related_rows()` saat anime dihapus | S |
| AUD-40 | Sedang | H | `shell.py` (45), `tray_ui.py` (38), `watch.py` (13), `media.py`, `metadata.py`, `mal.py`, `db.py` | 100+ `except Exception: pass` menelan kegagalan operasional diam-diam (termasuk cache kosong permanen `_MOVIE_TECH_CACHE`) | SELESAI (B8 — core media/db/cache) | Cegah caching hasil gagal `ffprobe` & batasi ukuran `_MOVIE_TECH_CACHE` (512) di `media.py`; ganti `except` diam di `media.py` & `db.py` dengan `debug_log()` | M |
| AUD-41 | Sedang | H | `thumbnails.py`, `metadata.py`, `utils.py`, `shell.py` (8 `MagicMock` branches), `main.py`/`tray_ui.py` | Duplikasi logika kritis (5 parser season, 3 loop SSRF, 4 `LD_LIBRARY_PATH`) + cabang produksi `MagicMock` | SELESAI (B2/B4/B5/B8) | Konsolidasi parser season/part (B5), SSRF `safe_provider_get` (B2), helper FFmpeg frame (B4), dan `build_clean_host_env()` untuk sanitasi `LD_LIBRARY_PATH` (B8) | M |
| AUD-42 | Rendah | H | `player.py:66`, `media.py:53-113`, `aniskip.py:13`, `jikan.py:35`, `updater.py`, `mal.py`, `utils.py`, `scanner.py` | Dead code, raw response/stderr logging tanpa sanitasi, dan string error backend berbahasa Indonesia | SELESAI (B8) | Hapus dead code (`_linux_xdg_data_dirs`, `get_video_resolution`, `get_video_duration`, `APP_HOST`), tambah `sanitize_log_text()` di `mal.py`, `aniskip.py`, & `tracking_routes.py` | S |

---

### 3.2 Urutan Perbaikan yang Disarankan (Batch Kecil)

1. **Batch B1 — Pengamanan Kritis Host & Path (Keamanan Kritis/Tinggi)** — **Status: `implemented` & `verified` (13 December 2026)**
   - **Cakupan:** AUD-14 (`vlc_path` & `.bat`/`.cmd` + backup export/import filter), AUD-17 (`safe_join_media_path` `realpath`), AUD-18 & AUD-04 (path traversal cache/download/aniskip/subtitles/seiyuu/movie metadata match), AUD-19 (`DesktopApi.open_external` scheme allowlist), AUD-13 (`is_movie` bool & `VIDEO_EXTENSIONS` pada delete movie).
   - **File diubah:** `anibase/utils.py`, `anibase/player.py`, `anibase/web/helpers.py`, `anibase/web/api/backup_routes.py`, `anibase/watcher.py`, `anibase/download_manager.py`, `anibase/integrations/anilist.py`, `anibase/metadata.py`, `anibase/integrations/aniskip.py`, `anibase/subtitles.py`, `anibase/desktop/shell.py`, `anibase/web/routes_api.py`, `anibase/web/api/library_routes.py`.
   - **Test ditambah & verifikasi:** `tests/test_security_b1.py` (11 test terisolasi dengan `TemporaryDirectory`: symlink escape `/stream`, traversal download/metadata/subtitle/aniskip/seiyuu/movie-match, penolakan `.bat`/`.cmd` & `vlc_path` di backup, `open_external` scheme allowlist, dan `api_delete_anime` non-video + `is_movie="false"`). Total 150 targeted test (`test_security_b1`, `test_settings_paths`, `test_movie_player`, `test_aniskip`, `test_ass_subtitles`, `test_subtitle_improvements`, `test_season_matching`, `test_external_anime`, `test_lendrive`, `test_desktop.DesktopApiTests`, VLC diagnostics) lulus 100% (`OK`).

2. **Batch B2 — Isolasi LAN, Kriptografi & SSRF (Keamanan Tinggi/Sedang)** — **Status: `implemented` & `verified` (13 December 2026)**
   - **Cakupan:** AUD-16 (pisahkan `get_lan_action_token()` untuk klien LAN, cegah MAL scrobble & bocornya review pribadi dari LAN, validasi `math.isfinite`, wajibkan token pada `POST /api/settings/detect-players`), AUD-20 (fail-closed `gaierror`, IP pinning anti-DNS-rebinding via `_PinnedPublicAdapter`, unduhan gambar `metadata.py` lewat `safe_provider_get` + cap ukuran + atomic write, konsolidasi redirect loop di `settings_routes` & `download_manager`, `host_matches_allowlist` & validasi ID Pixeldrain), AUD-21 (hapus silent Base64 downgrade `portable_v1`, tambah `_VAULT_KEY_LOCK` + `O_CREAT | O_EXCL` + `fsync` pada `.vault_key`), AUD-22 (`@host_only` pada `/profile` & `/mal/profile`, kuota LRU + atomic write `/image-proxy`, `Cache-Control: no-store` HTML & CSP `form-action 'self'`).
   - **File diubah:** `anibase/settings.py`, `anibase/web/helpers.py`, `anibase/watch.py`, `anibase/web/api/tracking_routes.py`, `anibase/web/routes_pages.py`, `anibase/web/api/library_routes.py`, `anibase/web/api/settings_routes.py`, `anibase/utils.py`, `anibase/crypto.py`, `anibase/metadata.py`, `anibase/download_manager.py`, `anibase/integrations/samehadaku.py`, `anibase/integrations/lendrive.py`.
   - **Test ditambah & verifikasi:** `tests/test_security_b2.py` (11 test terisolasi dengan `TemporaryDirectory`: isolasi token LAN vs host, pemblokiran MAL scrobble & review pribadi dari LAN, `/profile` 403 di LAN, `/image-proxy` SSRF/atomic/LRU eviction, SSRF fail-closed DNS & IP pinning DNS rebinding, batas ukuran gambar metadata, validasi Pixeldrain/host ketat, serta `crypto.py` dengan `USER_DATA_DIR` terisolasi, `O_EXCL` paralel, dan tanpa downgrade Base64). Total 159 targeted test (`test_security_b2`, `test_security_b1`, `test_crypto`, `test_settings_paths`, `test_mal_profile`, `test_mal_scrobble`, `test_mal_rate_review`, `test_lendrive`, `test_watch_history.NetworkAccessTests`, `test_watch_history.LanHostOnlyAccessTests`) lulus 100% (`OK`).

3. **Batch B3 — Perlindungan Data & Stabilitas Sinkronisasi (Kritis/Tinggi)** — **Status: `implemented` & `verified` (13 December 2026)**
   - **Cakupan:** AUD-01 (shutdown di tengah `sync_all_library` menandai `aborted_for_shutdown=True` dan menonaktifkan `can_delete_stale` agar baris DB, FTS, dan cache belum terpindai tidak terhapus), AUD-23 (`get_configured_anime_paths()` fallback ke settings saat runtime kosong, deteksi mountpoint kosong tak ter-mount via `is_likely_unmounted_mountpoint()` untuk `/mnt`/`/media`/`/run/media`/`/Volumes` & `/etc/fstab`, dan `cleanup_orphan_cache()` batal jika ada `failed_roots`), AUD-24 (`PROTECTED_SUBTITLE_CACHE_DIRS` melindungi `ass-v1` bersama `movies`, longest-prefix owner check mencegah `cleanup_anime_cache("Overlord")` menghapus cache `"Overlord II"`, dan perbaikan resolusi nama anime ber-underscore di `clean_orphan_thumbnails`), AUD-10 (antrean `LIBRARY_SYNC_PENDING_ANIMES` + drain thread setelah `LIBRARY_SYNC_LOCK` dilepas, serta retry & validasi hasil `sync_all_library` di `run_setup_metadata_job`), AUD-33 (migrasi legacy `migrate_legacy_runtime_data` hanya menyalin `-wal`/`-shm` bila `library.db` baru ikut dimigrasi, sekaligus memigrasikan `mal_auth.json` dengan izin `0o600`, `mal_scrobble_cache.json`, `mal_profile_cache.json`, `cache/image_proxy`, dan `cache/aniskip`).
   - **File diubah:** `anibase/constants.py`, `anibase/scanner.py`, `anibase/watcher.py`, `anibase/utils.py`.
   - **Test ditambah & verifikasi:** `tests/test_data_sync_b3.py` (14 test terisolasi dengan `TemporaryDirectory`: shutdown mid-sync & `wait_for_shutdown`, secondary root hilang & empty unmounted mountpoint di `sync_all_library`/`cleanup_orphan_cache`, `is_likely_unmounted_mountpoint`, fallback `get_configured_anime_paths`, proteksi `ass-v1`, anti-tabrakan prefix `Overlord` vs `Overlord II`, orphan thumbnail anime bergaris bawah, antrean pending re-sync saat lock sibuk, status error & retry `run_setup_metadata_job`, serta migrasi legacy `-wal`/`-shm` + MAL files). Total 103 targeted test (`test_data_sync_b3`, `test_security_b1`, `test_security_b2`, `test_settings_paths`, `test_fts5_hwaccel`, `test_ass_subtitles`, `test_watch_history.LibrarySyncStaleSafetyTests`) lulus 100% (`OK`).

4. **Batch B4 — Performa Request Path & Ketahanan Media/Watch (Kritis/Tinggi)** — **Status: `implemented` & `verified` (13 December 2026)**
   - **Cakupan:** AUD-28 (unduhan gambar karakter/VA/relasi/rekomendasi di `get_cached_anilist_info()` dipindah ke worker pool async terbatasi `enqueue_metadata_image_download()` dengan deduplikasi in-flight + negative cache 10 menit, dan `build_local_studio_fallback_projects()` default `allow_fetch_missing=False` di `metadata.py` & `routes_pages.py`), AUD-07 (`_download_metadata_image()` memvalidasi `status_code == 200`, `Content-Type: image/*` (tolak HTML/JSON/SVG), serta magic bytes gambar `_is_valid_image_bytes()` sebelum tulis atomik, dan `get_anilist_poster()` menolak file cache kosong), AUD-25 (`get_thumbnail_result()` & `get_hero_frame_result()` dikonsolidasi ke `_generate_video_frame_result()` memakai kunci `"message"` + stop cepat pada `busy`/`ffmpeg_unavailable`/`timeout`/`error`/`shutting_down` + cap 6 seek attempts), AUD-29 (`load_settings()` bebas DNS, `ensure_linux_path_mounted()` menambahkan cooldown 60s per device & timeout 2s pada `udisksctl`, dan `check_ongoing_releases()` melepas `WATCHLIST_TRACKER_STATE_LOCK` sepanjang seluruh scrape jaringan Samehadaku), AUD-30 (`update_watch_history()`, `remove_watch_history_entry()`, dan `update_episode_watch_status()` melakukan 1-baris SQLite O(1) + debounced JSON backup flush dengan flush otomatis di `join_background_workers()`, `sync_anime_fts_batch()` di `db.py`/`scanner.py` mengganti O(N²) per-row delete FTS5 menjadi batch O(N), serta `_build_local_mal_library_index()` meng-cache indeks folder lokal + membaca `anilist_mappings` 1x per build).
   - **File diubah:** `anibase/metadata.py`, `anibase/web/routes_pages.py`, `anibase/utils.py`, `anibase/watchlist_tracker.py`, `anibase/thumbnails.py`, `anibase/watch.py`, `anibase/db.py`, `anibase/scanner.py`, `anibase/integrations/mal.py`, `anibase/watcher.py`.
   - **Test ditambah & verifikasi:** `tests/test_perf_resilience_b4.py` (10 test terisolasi dengan `TemporaryDirectory`: non-blocking `get_cached_anilist_info` + negative cache, studio fallback non-fetching, `get_anilist_poster` menolak HTTP 503 HTML / 200 HTML / body non-gambar & menerima JPEG valid, `get_hero_frame_result` stop cepat pada `ffmpeg_unavailable`/`busy`, `load_settings` tanpa DNS, cooldown `udisksctl`, `check_ongoing_releases` bebas lock saat HTTP, heartbeat O(1) + debounced JSON flush, batch FTS5 di `sync_all_library`, serta cache indeks lokal MAL `/profile`). Total 100 targeted test (`test_perf_resilience_b4`, `test_data_sync_b3`, `test_security_b2`, `test_security_b1`, `test_fts5_hwaccel`, `test_mal_profile`, `test_episode_thumbnails`, `test_watch_history.SQLiteWatchDataMigrationTests`, `WatchHistoryRemovalTests`, `LibrarySyncStaleSafetyTests`): **99 lulus, 1 opt-in Playwright skip (`OK`)**.

5. **Batch B5 — Kebenaran Integrasi, Concurrency & Pencocokan Season/Part (Tinggi/Sedang)** — **Status: `implemented` & `verified` (13 December 2026)**
   - **Cakupan:** AUD-02 (`tenrai.py` fallback langsung `"/static/img/arcana.jpg"` tanpa `url_for`), AUD-03 (`pause_download()` memanggil `_process_download_queue()` di luar `_TASKS_LOCK`), AUD-04 (sudah diselesaikan di Batch B1), AUD-05 & AUD-11 (`titles_have_season_part_conflict()` terpadu di `metadata.py`, `download_manager.py`, `watcher.py`, `watchlist_tracker.py`, & `mal.py`; pelestarian judul numerik/CJK `"86"`/`"Steins;Gate 0"`/`"進撃の巨人"` di `watcher.py`; perbaikan `"86 - 05.mkv"` di `watchlist_tracker.py`; `\b` pada regex season `Macross 7`; exact match + Episode `0` + desimal `12.5` di `db.py`; host regex dinamis mirror Samehadaku `samehadaku.email`; sanitasi ekstensi batch Lendrive), AUD-06 (guard `None`/`null` di seluruh parser GraphQL `anilist.py` & `metadata.py`), AUD-08 (impor langsung `trigger_mal_scrobble_if_enabled` & `clear_mal_scrobble_record` di `watch.py` saat `main` dijalankan sebagai `__main__`), AUD-09 (pencegahan TOCTOU cache `settings.py`, kunci `WATCH_DATA_LOCK` di `cleanup_watch_data_for_anime`, `MAL_AUTH_LOCK` di `get_mal_user_full_profile`, `atomic_write_json_file` di `samehadaku.py`/`lendrive.py`/`aniskip.py`, serta `run_id` & `O_CREAT | O_EXCL` untuk `.part` di `download_manager.py`), AUD-12 (TTL 6j/7h pada `get_cached_external_anime_info`, batas 6j `RELEASING` tanpa `next_airing`, `time.monotonic()` + backoff error singkat + `.astimezone()` di `get_cached_airing_schedule`, `limit`/`offset` di cache key MAL animelist + invalidasi pasca-scrobble + tolak token kedaluwarsa saat refresh gagal, penutupan bersih kedua respons HTTP 416, serta guard `None` di `aniskip.py`).
   - **File diubah:** `anibase/integrations/tenrai.py`, `anibase/download_manager.py`, `anibase/integrations/anilist.py`, `anibase/integrations/aniskip.py`, `anibase/watch.py`, `anibase/metadata.py`, `anibase/watcher.py`, `anibase/watchlist_tracker.py`, `anibase/db.py`, `anibase/integrations/samehadaku.py`, `anibase/integrations/lendrive.py`, `anibase/settings.py`, `anibase/integrations/mal.py`.
   - **Test ditambah & verifikasi:** `tests/test_integrations_concurrency_b5.py` (17 test terisolasi dengan `TemporaryDirectory`: Tenrai tanpa gambar, `pause_download` bebas deadlock, season/part guard download/watcher/schedule/tracker/MAL, judul numerik/CJK, `Macross 7`, Episode `0`/desimal/exact DB, mirror `samehadaku.email`, GraphQL `null`, MAL scrobble tanpa `sys.modules["main"]`, TOCTOU `settings.py`, HTTP 416 close, AniSkip `null` interval, MAL expired token & animelist offset key, serta TTL external/ongoing cache). Total 182 targeted test (`test_integrations_concurrency_b5`, `test_perf_resilience_b4`, `test_data_sync_b3`, `test_security_b2`, `test_security_b1`, `test_season_matching`, `test_watchlist_tracker`, `test_mal_profile`, `test_mal_scrobble`, `test_aniskip`, `test_lendrive`, `test_external_anime`) lulus 100% (`OK`).

6. **Batch B6 — Backup Atomik, Shutdown Bersih & Kebersihan Cache (Tinggi/Sedang)** — **Status: `implemented` & `verified` (13 December 2026)**
   - **Cakupan:** AUD-32 (validasi versi & skema backup sebelum mutasi, snapshot & rollback penuh settings/watch/DB pada kegagalan restore, respons error JSON konsisten jika `want_json`, `export_warnings` tanpa klaim palsu saat query review gagal, dukungan tabel tracker opsional di export/restore), AUD-26 (hormati `Retry-After` 429 di AniList & Tenrai, batas `max_pages` studio/schedule, guard `can_attempt_anilist()` di seiyuu, graceful exit Windows tanpa hard `TerminateProcess` via `request_tray_shutdown()`, serta `flask_ready_event` & `flask_startup_error` untuk deteksi gagal bind port 5000 di `tray_ui.py`), AUD-27 (penanganan `ENOSPC` pada metadata cache, MAL scrobble tanpa retry 3x PATCH ganda, & pembersihan `.part` download; cleanup seluruh `font_candidates` di `finally` ASS; guard anti-loop re-copy auto-import saat unlink gagal; invalidasi thumbnail basi lewat perbandingan mtime video; sinkronisasi `ANIBASE_VERBOSE_LOGS=1` dengan level `DEBUG`), AUD-31 & AUD-34 (pembersihan `_PAUSE_EVENTS`/`_CANCEL_EVENTS`, pruning `AUTO_IMPORT_FILE_STATE`, penggunaan `_ANISKIP_SESSION`, pembersihan cache profil saat `/api/mal/disconnect`, penulisan atomik `clean_generated_subtitle_vtt` & `export_ico_to_png`, serta `delete_anime_related_rows()` saat anime dihapus).
   - **File diubah:** `anibase/web/api/backup_routes.py`, `anibase/integrations/anilist.py`, `anibase/integrations/tenrai.py`, `anibase/metadata.py`, `anibase/desktop/updater.py`, `anibase/web/api/desktop_tracker_routes.py`, `tray_ui.py`, `anibase/integrations/mal.py`, `anibase/download_manager.py`, `anibase/subtitles.py`, `anibase/watcher.py`, `anibase/thumbnails.py`, `anibase/logging.py`, `anibase/utils.py`, `anibase/db.py`, `anibase/scanner.py`, `anibase/integrations/aniskip.py`, `anibase/web/api/tracking_routes.py`.
   - **Test ditambah & verifikasi:** `tests/test_backup_shutdown_cache_b6.py` (15 test terisolasi dengan `TemporaryDirectory`: validasi versi/skema backup JSON 400, rollback penuh settings & watch history saat restore gagal, export tracker & peringatan error review, AniList 429 `Retry-After` + seiyuu cooldown, Tenrai 429 skip, deteksi gagal bind port `tray_ui.py`, MAL scrobble `ENOSPC` 1x PATCH, download `ENOSPC` hapus `.part`, cleanup temp font ASS gagal, invalidasi thumbnail mtime, `ANIBASE_VERBOSE_LOGS=1`, `delete_anime_related_rows`, serta route `/api/desktop/update/install`, `/api/mal/disconnect`, dan `/api/lendrive/cookie`). Total 159 targeted test (`test_backup_shutdown_cache_b6`, `test_integrations_concurrency_b5`, `test_perf_resilience_b4`, `test_data_sync_b3`, `test_security_b2`, `test_security_b1`, `test_ass_subtitles`, `test_subtitle_improvements`, `test_aniskip`, `test_mal_scrobble`, `test_settings_paths`) lulus 100% (`OK`).

7. **Batch B7 — Hardening Auto-Updater, Build Reproduktif & Packaging (Kritis/Tinggi)** — **Status: `implemented` & `verified` (13 December 2026)**
   - **Cakupan:** AUD-15 / AUD-37 (dukungan & penegakan verifikasi SHA-256 di `updater.py` via GitHub asset `digest`, `<asset>.sha256`, `SHA256SUMS.txt`, atau release notes dengan blokir otomatis bila tidak ada checksum kecuali `ANIBASE_ALLOW_UNVERIFIED_UPDATE=1`; validasi `expected_size` & `Content-Length`; penguncian `allowed_hosts=_ALLOWED_ASSET_DOWNLOAD_HOSTS` di setiap redirect hop; batas zip-bomb `MAX_UPDATE_UNCOMPRESSED_BYTES` + `MAX_UPDATE_ZIP_ENTRIES` + anti-symlink di `safe_extract_update_zip()`; backup & rollback + pengecualian data portabel pada helper Linux non-`rsync` dan Windows `.bat` + validasi metakarakter `_validate_bat_path()`; serta transisi atomik `state="checking"` di dalam `_AUTO_UPDATE_LOCK` pada `start_auto_update()`), AUD-38 (default `ANIBASE_ALLOW_BUILD_PYTHON="0"` di `scripts/build_arch_linux.py` dan penyeragaman kebijakan Python 3.10+ dev / 3.12.x release di `scripts/setup_dev.sh` & `scripts/setup_dev.ps1`), AUD-39 (pemisahan `PyInstaller` & `ziglang` ke `requirements-build.txt`; pin versi wheel Windows & FFmpeg `7.1.1` + verifikasi SHA-256 di `download_cached()` + `safe_extract_zip()` anti Zip-Slip/symlink + penggantian `lstrcatW` dengan `append_wstr` berbatas ukuran di `launcher.c`; penerbitan otomatis `SHA256SUMS.txt` & `<archive>.sha256` di `build_arch_linux.py` & `build_windows.py`; pengecualian `__pycache__`, `*.pyc`, `docs/`, dan `tools/*.py` dari source release; penambahan `--system-site-packages` pada `run_server.sh`/`run_tray.sh` source Linux; serta perluasan `PRIVATE_RUNTIME_FILES` dan deteksi bytecode bocor di `scripts/release_check.py`).
   - **File diubah:** `anibase/desktop/updater.py`, `requirements.txt`, `requirements-build.txt` (baru), `scripts/build_arch_linux.py`, `scripts/build_windows.py`, `scripts/setup_dev.sh`, `scripts/setup_dev.ps1`, `scripts/release_check.py`, `tests/test_build.py`.
   - **Test ditambah & verifikasi:** `tests/test_updater_build_b7.py` (14 test terisolasi dengan `TemporaryDirectory`: parsing manifest SHA-256 & seleksi aset checksum, pembacaan GitHub `digest`, verifikasi SHA-256 pass/fail, pemblokiran redirect di luar allowlist GitHub, validasi redirect + size + SHA-256 + cleanup `.part`, proteksi zip-bomb/entry-limit/symlink, rollback & pengecualian data user di helper Linux/Windows + penolakan metakarakter `.bat`, blokir update tanpa checksum & anti-TOCTOU lock `start_auto_update`, guard Python 3.12 default & override, isolasi source release tanpa `.pyc`/`docs/`/`tools/*.py` + `--system-site-packages`, penerbitan & verifikasi `SHA256SUMS.txt`, `download_cached` SHA-256 & `safe_extract_zip` & `append_wstr` di `build_windows.py`, pemisahan `requirements-build.txt`, serta deteksi file sensitif & bytecode di `release_check.py`). Total 142 targeted test (`test_updater_build_b7`, `test_updater`, `test_build`, `test_security_b1`, `test_security_b2`, `test_data_sync_b3`, `test_perf_resilience_b4`, `test_integrations_concurrency_b5`, `test_backup_shutdown_cache_b6`) + `py_compile` lulus 100% (`OK`).

8. **Batch B8 — Perbaikan Test Suite & Kebersihan Kode (Tinggi/Rendah)** — **Status: `implemented` & `verified` (13 December 2026)**
   - **Cakupan:** AUD-35 (perbaikan seluruh assertion usang di `test_caching_compression.py`, `test_desktop.py`, `test_home.py`, `test_image_lcp_cls.py`, `test_samehadaku.py`, `test_watch_history.py`; perbaikan regex subdomain `_build_samehadaku_host_regex()` di `samehadaku.py` agar `v2.samehadaku.how` cocok; reset `ANILIST_UNAVAILABLE_UNTIL` di `TenraiAdapterTests`; isolasi `USER_DATA_DIR`/`.vault_key`/`DB_PATH` ke `TemporaryDirectory` di `test_spotlight.py` & `test_crypto.py`; pin waktu tengah hari di `test_external_anime.py`; dukungan `PLAYWRIGHT_CHANNEL` & perbaikan path `static/js/` di 4 test Playwright), AUD-36 (cakupan test penuh untuk `anibase/integrations/jikan.py` dan seluruh sisa route tak teruji: `/about`, `/mal/profile`, `/banner/<anime_name>`, `/hero-frame/<anime_name>/<episode>`, `/api/desktop/update/status`, `/api/schedule-alerts`, `/api/watch-status/mark-{watched,unwatched}`, `/settings/auto-import/{scan,dismiss,dismiss-all}`, `/api/mal/resync-pending`, `/api/samehadaku/download/{cancel,clear,batch/cancel}`, serta seluruh `/api/lendrive/download/*`), AUD-13 (perbaikan `handle_remove_readonly` di `library_routes.py` menggunakan `0o700`/`0o600` termasuk direktori induk di Linux), AUD-40 (tidak meng-cache hasil `ffprobe` gagal & batas 512 entri pada `_MOVIE_TECH_CACHE` + `debug_log` di `media.py` & `db.py`), AUD-41 (konsolidasi sanitasi `LD_LIBRARY_PATH` ke `build_clean_host_env()` di `utils.py` & `updater.py`), AUD-42 (penghapusan dead code `_linux_xdg_data_dirs`, `get_video_resolution`, `get_video_duration`, `APP_HOST`, serta sanitasi log respons HTTP via `sanitize_log_text()` di `mal.py`, `aniskip.py`, & `tracking_routes.py`).
   - **File diubah:** `anibase/integrations/samehadaku.py`, `anibase/utils.py`, `anibase/web/api/library_routes.py`, `anibase/media.py`, `anibase/player.py`, `anibase/__init__.py`, `anibase/db.py`, `anibase/desktop/updater.py`, `anibase/integrations/mal.py`, `anibase/integrations/aniskip.py`, `anibase/web/api/tracking_routes.py`, `tray_ui.py`, `tests/test_caching_compression.py`, `tests/test_desktop.py`, `tests/test_home.py`, `tests/test_image_lcp_cls.py`, `tests/test_samehadaku.py`, `tests/test_watch_history.py`, `tests/test_spotlight.py`, `tests/test_crypto.py`, `tests/test_external_anime.py`, `tests/test_discord_presence.py`, `tests/test_episode_thumbnails.py`, `tests/test_seek_preview.py`, `tests/test_ass_browser.py`.
   - **Test ditambah & verifikasi:** `tests/test_routes_and_hygiene_b8.py` (10 test terisolasi dengan `TemporaryDirectory`: `jikan.py`, seluruh sisa route `AUD-36`, hapus folder read-only di Linux, non-caching `ffprobe` gagal di `_MOVIE_TECH_CACHE`, `sanitize_log_text`, `build_clean_host_env`, dan verifikasi penghapusan dead code). Verifikasi penuh `scripts/release_check.py --project-only` **PASS (3/3)**: `py_compile` PASS, seluruh **758 unit test** (`-W error::ResourceWarning -m unittest discover -s tests -v`) lulus 100% (**0 failures, 0 errors, 4 opt-in Playwright skips**), dan validasi aset runtime proyek PASS.

---

### 3.3 Daftar Hal yang Tidak Sempat / Tidak Dapat Diperiksa & Alasannya

1. **Pemindaian CVE dependensi & SAST/Linter otomatis (`pip-audit`, `bandit`, `ruff`, `mypy`, `flake8`) serta pengukuran line/branch coverage (`coverage` / `pytest`):** Tidak satu pun dari tool tersebut terpasang di `.venv` maupun sistem, dan aturan audit baca-saja melarang menginstal paket baru.
2. **Eksekusi runtime khusus Windows (DPAPI `CryptProtectData`, Win32 DWM/Mutex, Edge WebView2, `.bat` updater helper, dan kompilasi `launcher.c` end-to-end):** Host audit adalah Linux (`Python 3.14.10`); jalur Windows diaudit melalui inspeksi kode statis.
3. **4 test integrasi browser Playwright (`ANIBASE_BROWSER_TESTS=1`):** Di-skip secara default, 3 di antaranya meng-hardcode `channel='msedge'` (tidak terpasang di Linux) dan 2 lainnya merujuk path aset `static/player.js` / `static/episode-thumbnails.js` yang sudah dipindah ke `static/js/`.
4. **Pengujian jaringan langsung (live) terhadap API/scraper eksternal (AniList, Tenrai, MAL, Samehadaku, Lendrive, GitHub Releases):** Tidak dilakukan demi menjaga mode audit deterministik, baca-saja, dan tidak memodifikasi akun/rate-limit eksternal.
5. **Pengujian muatan (load/stress test) konkurensi nyata pada Werkzeug server dan SQLite WAL:** Temuan race condition dan bottleneck dibuktikan melalui analisis kode dan kunci sinkronisasi, bukan benchmark beban langsung.
