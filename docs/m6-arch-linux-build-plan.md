---
status: completed
---

# Arch Linux Build Pipeline Audit & Improvement Plan

Date: 13 December 2026 (completed 14 December 2026)
Status: `completed` — **Batch M6-A, M6-B, M6-C, dan M6-D `implemented` & `verified`**
Target:
- Build & Release scripts: `scripts/build_arch_linux.py`, `scripts/release_check.py`, `scripts/setup_dev.sh`
- Runtime helpers: `anibase/utils.py` (`get_media_tool_path`), `anibase/constants.py`
- Launchers & Docs: `run_tray.sh`, `run_server.sh`, `README.md` (hapus tautan mati ke `docs/cachyos-gnome-testing-guide.md`)
- Tests: `tests/test_build.py`, `tests/test_arch_linux_build_m6.py` (baru, terisolasi dengan `TemporaryDirectory`)
Reference: `AGENTS.md`, `docs/m0-backend-audit.md` (Batch B7–B8)

---

## 1. Kondisi Lingkungan & Artefak Build Saat Ini (Audit Read-Only)

### 1.1 Lingkungan Host Arch Linux Saat Ini
Hasil pemeriksaan read-only pada `.venv` dan sistem host:
- **Python host & `.venv`:** `3.14.10` (`GCC 16.2.1`)
- **Dependensi build & desktop di `.venv`:** `PyInstaller 6.22.3`, `PySide6 6.12.1`, `pywebview`, `PyGObject (gi) 3.58.1`, `Flask 3.1.3`, `requests 2.34.2`, `watchdog`, `pypresence 4.6.2`, `qrcode`, `ziglang` — **semua terpasang**.
- **GI Typelibs sistem:** `Gtk 3.0`, `WebKit2 4.1`, `Soup 3.0`, `AyatanaAppIndicator3 0.1` — **semua tersedia**.
- **Utilitas sistem:** `/usr/bin/ffmpeg`, `/usr/bin/ffprobe`, `/usr/bin/ffplay`, `/usr/bin/zenity`, `/usr/bin/notify-send`, `/usr/bin/rsync`, `/usr/bin/gh` — **semua tersedia**.
- **Catatan repo:** Direktori `.github/` (workflow remote CI) tidak ada di repo; `static/fonts/Noto_Serif_JP/` tidak ada di repo.

### 1.2 Inspeksi Artefak Rilis Existing (`releases/AniBase v1.6.0/`)
- Ukuran folder ekstrak: **373 MB** (`AniBase-v1.6.0-arch-linux-x86_64.zip`: **153 MB**, 2.044 file).
- Dibangun dengan `libpython3.14.so.1.0` (terbukti PyInstaller 6.22 + PySide6 6.12 dapat membangun biner Arch Linux berjalan).
- `find "releases/AniBase v1.6.0/_internal" -type l | wc -l` → **`0`** (seluruh symlink `.so` terduplikasi menjadi salinan penuh!).
- `releases/AniBase v1.6.0/tools/` berisi:
  - `ffmpeg` (439 KB), `ffprobe` (207 KB), `ffplay` (203 KB) — ketiganya **binary dinamis** (`ldd` menaut ke `/usr/lib/libavcodec.so.63`, `libavformat.so.63`, `libavfilter.so.12`, `libavutil.so.61`, `libswscale.so.10`, `libraw1394.so.11`, `libjack.so.0`, dll.).
  - `zenity` (5.7 KB) & `vlc` (15 KB) — keduanya **skrip Python** (`#!/usr/bin/env python3`).

---

## 2. Daftar Temuan Audit (Semua Terbukti)

| ID | Tingkat | Lokasi | Bukti & Skenario Kegagalan |
| --- | :---: | --- | --- |
| **L-01** | **Kritis** | `scripts/build_arch_linux.py:607-646`, `anibase/utils.py:121-126` | **Bundled `tools/ffmpeg`, `tools/ffprobe`, & `tools/ffplay` adalah binary dinamis Arch host tanpa `.so`.** Saat frozen, `get_media_tool_path()` selalu mengembalikan `tools/ffmpeg` jika file ada. Begitu Arch melakukan `pacman -Syu` yang menaikkan soname `libavcodec.so.XX` (atau paket dijalankan di mesin Arch/Linux lain dengan versi FFmpeg berbeda), `tools/ffmpeg` langsung gagal `error while loading shared libraries` sehingga thumbnail, hero frame, subtitle ASS, dan durasi video mati total — padahal `/usr/bin/ffmpeg` sistem berfungsi normal. |
| **L-02** | **Tinggi** | `scripts/build_arch_linux.py:104-105, 929, 1333-1345` | **Flag `--allow-python` patah total.** `main()` baris 1333 memanggil `ensure_supported_build_python(allow_current=args.allow_python)`, tetapi baris 1345 memanggil `preflight(source_only=True)` dan baris 929 `build_exe_release()` memanggil `preflight()` yang memanggil `ensure_supported_build_python()` **tanpa** meneruskan `allow_current=args.allow_python`. Akibatnya menjalankan `build_arch_linux.py --allow-python` di Python 3.14.10 selalu langsung crash `RuntimeError`. |
| **L-03** | **Tinggi** | `scripts/build_arch_linux.py:624-639`, `anibase/constants.py:61`, `tools/zenity:1-40`, `tools/vlc:1-40` | **`tools/zenity` & `tools/vlc` yang disalin ke paket frozen adalah skrip Python yang butuh `PySide6` sistem (`QtMultimedia` untuk `vlc`, padahal di-exclude di `QT_EXCLUDED_MODULES`).** Keduanya mencoba `os.execv(".venv/bin/python")` (tidak ada di paket frozen) lalu jatuh ke `/usr/bin/python3` sistem yang umumnya tidak memasang PySide6. Lebih parah lagi, `constants.py:61` meletakkan `tools/` di depan `$PATH` sehingga membajak `/usr/bin/zenity` asli sistem. |
| **L-04** | **Tinggi** | `scripts/build_arch_linux.py:736`, `L1038-1050` | **Duplikasi shared library ~65 MB akibat `symlinks=False` dan ZIP tanpa pelestarian symlink.** `copy_exe_release_files()` memanggil `shutil.copytree(source_dir, release_dir)` tanpa `symlinks=True`, sehingga symlink PyInstaller antara `_internal/libQt6*.so.6` / `_internal/libicudata.so.73` dan `_internal/PySide6/Qt/lib/*` disalin dua kali penuh (`32 MB + 12 MB + 8 MB + 7.7 MB + ...`). Di `releases/AniBase v1.6.0`, jumlah symlink = `0` dan ukuran membengkak ke 373 MB (153 MB ZIP). |
| **L-05** | **Sedang** | `scripts/build_arch_linux.py:763-777` | **`anibase.desktop` memakai `Exec="AniBase"` (relatif) & `Icon=anibase` (tidak terpasang).** File `.desktop` tersebut tidak dapat langsung dijalankan oleh GNOME/KDE saat disalin ke `~/.local/share/applications/` tanpa disunting manual. Tidak ada skrip helper instalasi/uninstalasi launcher desktop. |
| **L-06** | **Sedang** | `scripts/build_arch_linux.py:36-70`, `scripts/release_check.py:139-147` | **`REQUIRED_ASSETS` tertinggal 26 file v2 aktif** (`templates/base.html`, `movies.html`, `schedule.html`, `settings.html`, `studio.html`, `seiyuu.html`, `mal_profile.html`, `external_anime.html`, `external_anime_error.html`, `project-overview.html`, `_topbar_notifications.html`, `static/js/{home,movies,movie-detail,schedule,seiyuu,settings,studio,studio-canvas,page-transitions,topbar-notifications}.js`, `static/css/{about,anime-not-found,seiyuu,studio-redesign,support-pages}.css`). Selain itu `release_check.py` belum memeriksa apakah biner `AniBase` benar-benar executable & sehat, maupun apakah `SHA256SUMS.txt` tersedia. |
| **L-07** | **Tinggi** | `scripts/build_arch_linux.py:1131-1265, 1301-1310, 1401-1410`, `README.md:93` | (1) `build_arch_linux.py` masih menyimpan jalur remote build via GitHub Actions (`gh workflow run build-release.yml` / `build-windows.yml`, `_find_matching_ci_run`, `build_remote_platform_zip`, flag `--force-remote`, `--remote-ref`), padahal build harus **100% lokal** (tidak ada workflow `.github/` dan Windows portable sudah dibangun lokal oleh `scripts/build_windows.py`). (2) `README.md:93` merujuk `docs/cachyos-gnome-testing-guide.md` yang sudah dihapus. |
| **L-08** | **Rendah** | `scripts/build_arch_linux.py:470-563` | **Tidak ada smoke-test otomatis pasca-build biner Linux.** Setelah PyInstaller selesai, builder tidak memverifikasi bahwa biner `AniBase` dapat memuat modul inti / tidak kehilangan shared library (`ldd` check) atau bahwa `tools/ffmpeg -version` & `tools/ffprobe -version` benar-benar bisa dieksekusi dengan bersih di lingkungan tanpa `LD_LIBRARY_PATH` PyInstaller. |

---

## 3. Keputusan Desain Build Arch Linux

1. **FFmpeg Portabel & Anti-Patah (`L-01`) — Strategi Berlapis (Pasti Jalan):**
   - **Lapis 1 (Build-time, default):** Sediakan dukungan mengunduh & memverifikasi **static FFmpeg Linux x86_64** (build statis BtbN `ffmpeg-n7.1-latest-linux64-gpl-7.1.tar.xz` / versi ter-pin dengan cache di `.cache/linux_build/` + opsi SHA-256 `ANIBASE_FFMPEG_LINUX_SHA256`), dengan flag opsional `--system-ffmpeg` jika builder ingin memakai `/usr/bin/ffmpeg` lokal saat offline.
   - **Lapis 2 (Runtime, wajib):** Perkuat `anibase/utils.py:get_media_tool_path(name)` di Linux frozen agar mengecek (sekali & di-cache) apakah `tools/<name>` benar-benar bisa dijalankan (`-version` exit 0 dengan `build_clean_host_env()`). Jika `tools/<name>` gagal (mis. `.so` mismatch), otomatis fallback ke `shutil.which(name)` sistem — sehingga **tidak mungkin lagi mati karena soname Arch berubah**.
2. **Kompatibilitas Python 3.14.10 & 3.12.x (`L-02`):**
   - Pertahankan kebijakan default `3.12.x` di `ensure_supported_build_python()` sesuai `AGENTS.md`, namun perbaiki penuh propagasi `allow_python` ke `preflight()` dan `build_exe_release()` agar `--allow-python` (dan `ANIBASE_ALLOW_BUILD_PYTHON=1`) bekerja mulus dari ujung ke ujung di Arch Linux Python 3.14.10.
3. **Paket Rilis Bersih & Ringkas (`L-03`, `L-04`):**
   - Hapus bundling skrip Python `tools/zenity` dan `tools/vlc` dari rilis frozen Linux (`bundle_media_tools`); biarkan Linux menggunakan `QFileDialog` internal / `zenity` sistem dan deteksi player asli (`mpv`, `vlc`, `ffplay`).
   - Aktifkan `symlinks=True` di `copy_exe_release_files()` dan tambahkan deduplikasi symlink yang aman di `prune_unused_qt_artifacts()` / pengarsipan (menghilangkan ~65 MB duplikasi `libQt6*`/`libicudata*`).
   - Pastikan arsip `.zip` menjaga permission executable (`0o755` pada `AniBase`, `tools/ffmpeg`, `tools/ffprobe`, `install-desktop.sh`) dan bila `--tar` dipakai, `.tar.gz` menjaga symlink native penuh.
4. **Integrasi Desktop Arch/GNOME/KDE (`L-05`):**
   - Tambahkan skrip `install-desktop.sh` & `uninstall-desktop.sh` ke dalam paket rilis Linux yang menulis `~/.local/share/applications/anibase.desktop` dengan path absolut `Exec="<INSTALL_DIR>/AniBase"` dan `Icon="<INSTALL_DIR>/anibase.png"` (tanpa perlu edit manual), sementara `anibase.desktop` tetap dipertahankan sebagai template standar.
5. **100% Local Build — Nol GitHub Actions / Remote CI (`L-07`):**
   - Hapus seluruh kode remote build via GitHub Actions (`_find_matching_ci_run()`, `build_remote_platform_zip()`, flag CLI `--force-remote` & `--remote-ref`, serta ketergantungan `gh`) dari `scripts/build_arch_linux.py`.
   - Saat `--all-platforms` dijalankan di Linux, langsung panggil `scripts/build_windows.py:build_windows_portable(version)` secara **100% lokal** untuk menghasilkan `AniBase-v<ver>-win64.zip` + `SHA256SUMS.txt` di samping build Arch Linux — tanpa menyentuh GitHub Actions sama sekali.
   - Pastikan `scripts/build_windows.py` juga tetap 100% lokal (tidak ada pemanggilan `gh` / GitHub Actions).
6. **Verifikasi Otomatis Pasca-Build (`L-06`, `L-08`):**
   - Lengkapi seluruh 26 file v2 yang hilang ke `REQUIRED_ASSETS`.
   - Tambahkan `verify_linux_release_binaries(release_dir)` di `build_arch_linux.py` dan `release_check.py`: cek executable bit `AniBase`, jalankan `tools/ffmpeg -version` & `tools/ffprobe -version` (dengan env bersih), cek `ldd` tidak memiliki `not found` untuk `AniBase`, serta cek keberadaan `SHA256SUMS.txt`.

---

## 4. Rencana Eksekusi Bertahap (Batch Kecil)

| Batch | Fokus | File Disentuh | Risiko | Status |
| :---: | --- | --- | :---: | :---: |
| **M6-A** | **100% Local Build (hapus remote GitHub CI + arahkan `--all-platforms` ke `build_windows.py` lokal) + Fix `--allow-python` + Lengkapi `REQUIRED_ASSETS` (26 file v2) + Hapus `tools/zenity` & `tools/vlc` dari frozen + Fix `default_version()` `sys.path` + Rapikan `README.md`** (`L-02`, `L-03`, `L-06`, `L-07`) | `scripts/build_arch_linux.py`, `scripts/build_windows.py`, `README.md`, `tests/test_build.py` | Rendah | **`implemented` & `verified`** |
| **M6-B** | **FFmpeg Portabel Linux & Fallback Runtime Anti-Patah** (`L-01`): static FFmpeg Linux x86_64 cached (`download_static_linux_ffmpeg` + `extract_linux_ffmpeg_tarball` + SHA-256) + opsi `--system-ffmpeg` + runtime probe fallback di `get_media_tool_path()` | `scripts/build_arch_linux.py`, `anibase/utils.py`, `tests/test_arch_linux_build_m6.py` | Sedang | **`implemented` & `verified`** |
| **M6-C** | **Optimasi Ukuran (`symlinks=True` + ZIP preserving `0o755` tanpa `S_IFLNK` agar kompatibel dengan auto-updater) + `install-desktop.sh` / `uninstall-desktop.sh` + Verifikasi Binary/SHA-256** (`L-04`, `L-05`, `L-08`) | `scripts/build_arch_linux.py`, `scripts/release_check.py`, `tests/test_arch_linux_build_m6.py` | Sedang | **`implemented` & `verified`** |
| **M6-D** | **Build Penuh Arch Linux & Validasi End-to-End** | Menjalankan build Arch Linux penuh (`releases/AniBase v<ver>/` + `.zip` + `SHA256SUMS.txt`), `scripts/release_check.py`, serta smoke-test startup binary `AniBase`, `install-desktop.sh`, dan `tools/ffmpeg` | Rendah | **`implemented` & `verified`** |

### Verifikasi Batch M6-A s.d. M6-C (13 December 2026)
- `.venv/bin/python scripts/build_arch_linux.py --check --allow-python` → `Checks passed. No build or output modified.`
- `.venv/bin/python scripts/build_windows.py --check` → `Checks passed (zig: ...). Target: AniBase-v1.6.0-win64.zip. No output modified.`
- `tests/test_arch_linux_build_m6.py` (8 test baru terisolasi dengan `TemporaryDirectory`) + `test_build.py` + `test_updater_build_b7.py` + `test_updater.py`: **72/72 test lulus (`OK`)**.

### Verifikasi Batch M6-D (14 December 2026)
- Build penuh Arch Linux (`v2.0.0-beta.1`) berhasil menghasilkan folder rilis `AniBase v2.0.0-beta.1/`, arsip `AniBase-v2.0.0-beta.1-arch-linux-x86_64.zip`, `SHA256SUMS.txt`, dan skrip `install-desktop.sh` / `uninstall-desktop.sh`.
- Binary `AniBase` diuji langsung di Arch Linux + Hyprland/Wayland (Chromium App mode default dengan fallback WebKit2GTK, ikon desktop & system tray terverifikasi).

---

## 5. Yang Sengaja TIDAK Diubah

- **Tidak memigrasi ke AppImage / Flatpak / PKGBUILD di tahap ini:** Tetap mempertahankan format portable onedir + `.zip` (`AniBase-v<ver>-arch-linux-x86_64.zip`) karena kontrak **1-click Auto-Updater** (`anibase/desktop/updater.py`) mengharapkan format ZIP dengan biner `AniBase` di root dan `SHA256SUMS.txt` di GitHub Releases.
- **Tidak mengubah mekanisme inti `scripts/build_windows.py`:** Builder Windows sudah 100% lokal (cross-compile `AniBase.exe` + Python 3.12 embeddable + wheels) dan sudah di-hardening di Batch B7; di M6-A hanya disambungkan agar bisa dipanggil lokal dari `build_arch_linux.py --all-platforms` menggantikan jalur GitHub Actions.
- **Tidak memaksa turun versi Python lokal user:** Tetap mendukung eksekusi build lokal Arch Linux di Python `3.14.10` via `--allow-python` / `ANIBASE_ALLOW_BUILD_PYTHON=1`, sambil menjaga default guard `3.12.x` sesuai `AGENTS.md`.
- **Tidak menyentuh template/CSS/JS frontend:** Seluruh surface v2 terkunci dan tidak terpengaruh.

---

## 6. Kriteria Selesai (Definition of Done)

1. `.venv/bin/python scripts/build_arch_linux.py --check --allow-python` lulus `exit 0` di Python 3.14.10.
2. Seluruh test unit (`tests/test_build.py`, `tests/test_arch_linux_build_m6.py`, dan `scripts/release_check.py --project-only`) lulus 100%.
3. Build Arch Linux penuh (`.venv/bin/python scripts/build_arch_linux.py --allow-python`) berhasil menghasilkan:
   - `releases/AniBase v<ver>/` (bebas file runtime sensitif, bebas skrip Python `tools/zenity`/`tools/vlc`, bebas duplikasi `.so` berlebihan, lengkap dengan `install-desktop.sh` & FFmpeg statis/terverifikasi).
   - `releases/AniBase-v<ver>-arch-linux-x86_64.zip`, `.zip.sha256`, dan `SHA256SUMS.txt`.
4. `.venv/bin/python scripts/release_check.py` (mode rilis penuh) melaporkan **`SUMMARY: PASS`** (termasuk verifikasi binary `AniBase`, `tools/ffmpeg`, `tools/ffprobe`, dan SHA-256).
