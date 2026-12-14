---
status: completed
---

# Windows Standalone Build Pipeline Audit & Improvement Plan

Date: 13 December 2026 (completed 14 December 2026)
Status: `completed` — **Batch M7-A, M7-B, M7-C, dan M7-D `implemented` & `verified`** (100% local cross-build dari Linux, nol GitHub Actions)
Target:
- Build & Release scripts: `scripts/build_windows.py`, `scripts/build_arch_linux.py` (`validate_windows_release_zip` / integrasi `build_local_windows_zip`), `scripts/release_check.py`
- Runtime Windows portable compatibility: `anibase/utils.py` (`is_windows_portable_install`, `get_media_tool_path`), `anibase/desktop/shell.py` (`get_windows_startup_command`)
- Tests: `tests/test_windows_build_m7.py` (baru, terisolasi dengan `TemporaryDirectory`), `tests/test_updater_build_b7.py`
Reference: `AGENTS.md`, `docs/m0-backend-audit.md` (Batch B7–B8), `docs/m6-arch-linux-build-plan.md`

---

## 1. Kondisi Lingkungan & Artefak Build Windows Saat Ini (Audit Read-Only)

### 1.1 Lingkungan Cross-Build Lokal (Linux → Windows x64)
- **Host:** Arch Linux (`Python 3.14.10`) — build Windows **100% lokal**, tanpa GitHub Actions / `gh`.
- **Cross-compiler:** `zig` via `.venv/bin/python -m ziglang` (`scripts/build_windows.py --check` → `PASS`, target `AniBase-v1.6.0-win64.zip`).
- **Arsitektur paket:** Self-contained portable folder:
  - Native Windows x64 GUI launcher `AniBase.exe` (cross-compiled dari `launcher.c` dengan embedded icon & `VERSIONINFO`).
  - Official Python `3.12.10` Windows Embeddable (`python/pythonw.exe`, `python/python.exe`, `python312.zip`, `python312._pth`).
  - Binary wheels `win_amd64` `cp312` di `python/Lib/site-packages/`.
  - Windows `tools/ffmpeg.exe` & `tools/ffprobe.exe` (di Batch B7 sudah dipin ke `Gyan.dev ffmpeg-7.1.1-essentials_build.zip` + opsi SHA-256).

### 1.2 Inspeksi Artefak Rilis Existing (`releases/AniBase-v1.6.0-win64.zip`)
- **Ukuran:** **189 MB ZIP** (1.653 file, **472.6 MB uncompressed**).
- **Komposisi terbesar (uncompressed):**
  - `tools/ffmpeg.exe`: **165.07 MB** + `tools/ffprobe.exe`: **164.86 MB** (**329.93 MB**, dari BtbN `master-latest` sebelum dipin ke Gyan.dev 7.1.1 Essentials di B7).
  - `python/Lib/site-packages/`: **113.7 MB**, didominasi `PySide6` (**99.40 MB**), termasuk:
    - `PySide6/opengl32sw.dll` (**19.68 MB** software OpenGL rasterizer)
    - `PySide6/resources/icudtl.dat` (**9.98 MB** ICU WebEngine data — WebEngine sudah dibuang)
    - `PySide6/qmlls.exe` (**3.94 MB** QML language server — QML sudah dibuang)
    - `PySide6/Qt6LabsStyleKit.dll` (**2.99 MB** QML Labs)
    - `PySide6/metatypes/` (**~2+ MB**), file `.pyi` type stubs, `win-arm64`/`win-x86` WebView2Loader & `clr_loader/x86` `.pdb` (~0.28 MB).
  - `AniBase.exe`: **421 KB**, header PE valid (`b'MZ'`).
  - `python312._pth`: `'python312.zip\r\n.\r\n..\r\nLib\\site-packages\r\nimport site\r\n'`.
  - Kebersihan: `0` `__pycache__`, `0` `.pyc`.
  - **Cacat langsung ditemukan:** `tools/FFMPEG_LICENSE.txt` **TIDAK ADA (`False`)**!

---

## 2. Daftar Temuan Audit Build Windows (Semua Terbukti)

| ID | Tingkat | Lokasi | Bukti & Skenario Kegagalan |
| --- | :---: | --- | --- |
| **W-01** | **Kritis** | `scripts/build_windows.py:213-228`, `releases/AniBase-v1.6.0-win64.zip` | **`tools/FFMPEG_LICENSE.txt` hilang dari paket Windows.** `extract_windows_ffmpeg()` hanya mengekstrak `ffmpeg.exe` & `ffprobe.exe`, tidak mengekstrak `LICENSE` / `COPYING.GPLv3` ke `tools/FFMPEG_LICENSE.txt`. Melanggar kewajiban lisensi GPLv3 FFmpeg sekaligus gagal terhadap syarat `REQUIRED_PORTABLE_TOOLS` di `scripts/release_check.py:20-24`. |
| **W-02** | **Tinggi** | `anibase/utils.py:150-156`, `anibase/desktop/shell.py:330-341`, `scripts/build_windows.py:330-425` | **Bug runtime Windows Portable (`sys.frozen == False`).** Karena `AniBase.exe` adalah C launcher yang meluncurkan `python\pythonw.exe tray_ui.py`, di dalam Python **`getattr(sys, "frozen", False)` bernilai `False`**:<br>1. `get_windows_startup_command()` (`shell.py:334`) mendaftarkan `"python\pythonw.exe" "tray_ui.py"` ke Registry `HKCU\...\Run` — **melewati `AniBase.exe`** sehingga `PATH` tidak mengandung `tools\` saat auto-start Windows.<br>2. `get_media_tool_path()` (`utils.py:152`) hanya mencari `tools\ffmpeg.exe` bila `sys.frozen` = `True`, sehingga saat dibuka lewat Startup Registry (atau langsung `pythonw.exe tray_ui.py`), `ffmpeg.exe`/`ffprobe.exe` bawaan **tidak terdeteksi**! |
| **W-03** | **Tinggi** | `scripts/build_windows.py:556-645` | **Tidak ada validasi akhir atas `out_zip` + `README-WINDOWS.txt` berbahasa Indonesia.** Builder tidak memverifikasi bahwa `out_zip` bebas file sensitif runtime, bebas `__pycache__`/`.pyc`, memiliki PE `AniBase.exe` + `python/pythonw.exe` + `python/python312._pth` + `tools/{ffmpeg.exe,ffprobe.exe,FFMPEG_LICENSE.txt}`, lulus `updater.safe_extract_update_zip(..., is_windows=True)`, dan tercatat di `SHA256SUMS.txt`. Selain itu, `README-WINDOWS.txt` (L620-627) masih berbahasa Indonesia (melanggar kontrak English-only `AGENTS.md` §4). |
| **W-04** | **Tinggi** | `scripts/build_windows.py:190-210`, `L588-590` | **Bloat ~38–40 MB tersisa di `PySide6` & non-x64 DLLs.** `prune_windows_pyside6()` melewatkan `opengl32sw.dll` (19.68 MB), `resources/icudtl.dat` (9.98 MB — khusus WebEngine yang sudah dihapus), `qmlls.exe` (3.94 MB), `Qt6LabsStyleKit.dll` (2.99 MB), `metatypes/` (~2 MB), `*.pyi` stubs, serta biner non-`win-x64` (`webview/lib/runtimes/win-arm64`, `win-x86`, `clr_loader/ffi/dlls/x86`, `*.pdb`). Selain itu `SOURCE_RELEASE_DIRS` disalin tanpa `ignore=__pycache__`. |
| **W-05** | **Sedang** | `scripts/build_windows.py:330-425` | **`launcher.c` belum menyetel `PYTHONUTF8=1` & `ANIBASE_PORTABLE_EXE` serta belum menampilkan kode `GetLastError()` saat gagal launch.** Pada Windows dengan locale non-UTF8, Python embeddable default memakai `cp1252` sehingga file I/O tanpa `encoding` eksplisit rentan `UnicodeEncodeError` pada judul anime Jepang; saat antivirus memblokir `pythonw.exe`, pesan error tidak mencantumkan kode error Win32 (`GetLastError()`). |
| **W-06** | **Sedang** | `scripts/build_windows.py:181-198` | **`unpack_wheels()` belum memblokir entri symlink (`S_IFLNK`) & tidak memverifikasi kelengkapan modul inti.** Setelah unpack wheel ke `site-packages/`, builder tidak mengecek bahwa seluruh modul runtime wajib (`flask`, `requests`, `watchdog`, `pypresence`, `qrcode`, `webview`, `PySide6`, `pythonnet`, `clr_loader`, `proxy_tools`, `tzdata`) benar-benar terpasang. |
| **W-07** | **Sedang** | `scripts/build_windows.py:109-115, 648-660` | **Wheel cache dihapus paksa setiap build (`shutil.rmtree(wheels_dir)`).** Mengunduh ulang ~80 MB wheel dari PyPI setiap kali menjalankan build meski spesifikasi paket tidak berubah, dan tidak ada flag `--refresh-wheels` atau manifest cache berbasis hash spesifikasi paket agar build ulang lokal cepat & ramah offline. |
| **W-08** | **Rendah** | `scripts/build_windows.py:630-645`, `anibase/desktop/updater.py` | **Belum ada uji kompatibilitas end-to-end antara output `build_windows.py` dan 1-click Auto-Updater Windows (`updater.py`).** Perlu jaminan teruji bahwa `AniBase-v<ver>-win64.zip` + `SHA256SUMS.txt` lulus `parse_sha256_manifest()`, `verify_archive_sha256()`, dan `safe_extract_update_zip(..., is_windows=True)` (termasuk bebas entri symlink & Zip-Slip). |

---

## 3. Keputusan Desain Build Windows (100% Lokal)

1. **Kompatibilitas Runtime Windows Portable (`W-02`, `W-05`):**
   - Di `launcher.c` (`build_windows.py`): setel `PYTHONUTF8=1` dan `ANIBASE_PORTABLE_EXE=<exe_path>` sebelum `CreateProcessW`, serta format kode `GetLastError()` jika `CreateProcessW` gagal.
   - Di `anibase/utils.py`: tambahkan helper `is_windows_portable_install()` (mendeteksi `os.name == "nt"` dengan `ANIBASE_PORTABLE_EXE` atau keberadaan `AniBase.exe` + `python/pythonw.exe` di `get_application_dir()`), lalu gunakan di `get_media_tool_path()` agar `tools/ffmpeg.exe` & `tools/ffprobe.exe` selalu ditemukan baik saat frozen maupun Windows portable (`sys.frozen == False`).
   - Di `anibase/desktop/shell.py`: `get_windows_startup_command()` memprioritaskan `"<app_dir>\AniBase.exe"` pada instalasi Windows portable sehingga auto-start selalu melewati `AniBase.exe` (PATH `tools\` & `PYTHONUTF8=1` ikut aktif).
2. **Lisensi FFmpeg & Validasi Paket Akhir (`W-01`, `W-03`, `W-06`, `W-08`):**
   - Perbarui `extract_windows_ffmpeg()` untuk mengekstrak `LICENSE` / `LICENSE.txt` / `COPYING.GPLv3` menjadi `tools/FFMPEG_LICENSE.txt` (fallback notice resmi jika tidak ada file lisensi di arsip).
   - Ubah `README-WINDOWS.txt` ke bahasa Inggris yang ringkas & jelas sesuai `AGENTS.md` §4.
   - Tambahkan `verify_windows_site_packages(site_packages)` (cek modul inti wajib) dan `validate_windows_release_zip(zip_path)` (cek PE `MZ` di `AniBase.exe`, `python/pythonw.exe`, `python/python312._pth`, `tools/ffmpeg.exe`, `tools/ffprobe.exe`, `tools/FFMPEG_LICENSE.txt`, nol file runtime sensitif, nol `__pycache__`/`.pyc`, nol symlink `S_IFLNK`, dan manifest `SHA256SUMS.txt` valid).
3. **Pemangkasan Bloat Aman & Cache Wheel Deterministik (`W-04`, `W-07`):**
   - Perluas `prune_windows_pyside6()` (hapus `qmlls.exe`, `Qt6Labs*`, `metatypes/`, `*.pyi`, `resources/icudtl.dat` bila `QtWebEngine` tidak ada, serta `opengl32sw.dll` opsional — *catatan keamanan kompatibilitas:* `opengl32sw.dll` hanya dipakai Qt Widgets jika GPU tidak punya driver OpenGL; untuk menghindari layar kosong di VM/RDP Windows lama, `opengl32sw.dll` **dipertahankan** secara default dan yang dihapus hanya artefak 100% mati: `qmlls.exe`, `Qt6Labs*`, `resources/icudtl.dat`, `metatypes/`, `*.pyi`, `win-arm64`/`win-x86`, `*.pdb` — tetap hemat **~20+ MB** tanpa risiko grafis!).
   - Gunakan `safe_extract_zip()` (anti Zip-Slip + anti symlink) saat `unpack_wheels()` dan `ignore=__pycache__` pada `SOURCE_RELEASE_DIRS`.
   - Tambahkan fingerprint `wheels-manifest.json` di `wheels-py312-win64/` sehingga build ulang lokal menggunakan kembali wheel yang cocok (dengan flag `--refresh-wheels` untuk paksa unduh ulang).

---

## 4. Rencana Eksekusi Bertahap (Batch Kecil)

| Batch | Fokus | File Disentuh | Risiko | Status |
| :---: | --- | --- | :---: | :---: |
| **M7-A** | **Fix Runtime Windows Portable (`W-02`, `W-05`):** `PYTHONUTF8=1` + `ANIBASE_PORTABLE_EXE` + `GetLastError()` di `launcher.c`, `is_windows_portable_install()` di `utils.py` (`get_media_tool_path`), dan `get_windows_startup_command()` di `shell.py` | `scripts/build_windows.py`, `anibase/utils.py`, `anibase/desktop/shell.py` | Rendah | **`implemented` & `verified`** |
| **M7-B** | **Lisensi FFmpeg, Pemangkasan Aman, Wheel Cache & Keamanan Unpack (`W-01`, `W-04`, `W-06`, `W-07`):** ekstrak `tools/FFMPEG_LICENSE.txt`, pangkas artefak mati PySide6/non-x64/PDB (pertahankan `opengl32sw.dll`), `safe_extract_zip` di `unpack_wheels()`, `verify_windows_site_packages()`, cache manifest wheel + `--refresh-wheels`, dan `README-WINDOWS.txt` English-only | `scripts/build_windows.py` | Sedang | **`implemented` & `verified`** |
| **M7-C** | **Validasi Akhir ZIP & Integrasi Auto-Updater (`W-03`, `W-08`):** `validate_windows_release_zip()` (PE `MZ`, struktur Python/FFmpeg, anti-secrets/pyc/symlink, kompatibilitas `updater.safe_extract_update_zip`), plus test isolasi lengkap `tests/test_windows_build_m7.py` (termasuk uji cross-compile `launcher.c` nyata dengan `zig`) | `scripts/build_windows.py`, `tests/test_windows_build_m7.py` | Rendah | **`implemented` & `verified`** |
| **M7-D** | **Build Lokal Penuh Windows (`AniBase-v<ver>-win64.zip`) & Verifikasi End-to-End** | Menjalankan `.venv/bin/python -m scripts.build_windows` secara lokal dari Linux, memverifikasi `AniBase-v1.6.0-win64.zip`, `SHA256SUMS.txt`, ukuran baru, dan ekstraksi lewat `updater.safe_extract_update_zip(..., is_windows=True)` (plus pembaruan pin FFmpeg Gyan.dev `7.1.1` → `9.1` & fallback 404 ke `ffmpeg-release-essentials.zip`) | Rendah | **`implemented` & `verified`** |

### Verifikasi Batch M7-A s.d. M7-C (13 December 2026)
- `py_compile` (`anibase/utils.py`, `anibase/desktop/shell.py`, `scripts/build_windows.py`, `tests/test_windows_build_m7.py`) → PASS.
- `.venv/bin/python scripts/build_windows.py --check` → `Checks passed (zig: ...). Target: AniBase-v1.6.0-win64.zip. No output modified.`
- `.venv/bin/python scripts/build_arch_linux.py --check --allow-python` → `Checks passed. No build or output modified.`
- `tests/test_windows_build_m7.py` (7 test baru terisolasi termasuk cross-compile nyata `AniBase.exe` via `zig` ke `TemporaryDirectory`) + `test_arch_linux_build_m6` + `test_build` + `test_updater_build_b7` + `test_updater` + `test_desktop`: **154/154 test lulus (`OK`)**.

### Verifikasi Batch M7-D (14 December 2026)
- **Fix FFmpeg upstream 404 (`scripts/build_windows.py`):** Gyan.dev merotasi `ffmpeg-7.1.1-essentials_build.zip` (`HTTP 404`); pin diperbarui ke `FFMPEG_WIN_VERSION = "9.1"` dengan fallback otomatis `HTTP 404` ke `https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip` (jika tidak ada override env/SHA-256).
- **Build penuh lokal:** `.venv/bin/python -m scripts.build_windows` → **`releases/AniBase-v1.6.0-win64.zip`** (`198.6 MB` compressed, **`404.4 MB` uncompressed** — turun **68.2 MB** dari `472.6 MB`; `1.598` file).
  - `tools/ff*`: `210.8 MB` (turun **119.1 MB** dari `329.9 MB`), `tools/FFMPEG_LICENSE.txt` ada (`True`).
  - `PySide6`: `72.3 MB` (turun **27.1 MB** dari `99.4 MB`), `opengl32sw.dll` dipertahankan (`True`), `icudtl.dat`/`qmlls.exe` dibuang (`False`).
  - `AniBase.exe`: `421.5 KB` (valid PE `b'MZ'`), `0` symlink, `0` `.pyc`/`__pycache__`, `README-WINDOWS.txt` English-only.
- **Verifikasi Auto-Updater Windows end-to-end:**
  - `build_windows.validate_windows_release_zip()` → **PASS**.
  - `updater.parse_sha256_manifest()` + `updater.verify_archive_sha256()` → **PASS** (`94b781cb2be85676db289bd26c6b8e7b06a7115ae4fb2c55158cdc019dc00d52`).
  - `updater.safe_extract_update_zip(..., is_windows=True)` → **PASS** (root `AniBase v1.6.0`, 8 file inti terverifikasi).
- **Unit tests:** `test_windows_build_m7`, `test_updater_build_b7`, `test_updater`, `test_desktop`, `test_build` → **142/142 OK**.

---

## 5. Yang Sengaja TIDAK Diubah

- **Tetap 100% lokal (nol GitHub Actions / `gh`):** Tidak menambahkan workflow CI atau remote build.
- **Tetap mempertahankan `opengl32sw.dll`:** Meskipun berukuran ~19.7 MB, software OpenGL fallback ini mencegah jendela Qt/tray blank di Windows VM/RDP/driver GPU lama.
- **Tetap memakai Python `3.12.10` Windows Embeddable resmi + `zig`/`mingw` cross-compiler:** Arsitektur portable ZIP + `AniBase.exe` + `SHA256SUMS.txt` tetap 100% kompatibel dengan 1-click Auto-Updater Windows.
- **Tidak menyentuh kode frontend (`templates/`, `static/`).**

---

## 6. Kriteria Selesai (Definition of Done)

1. `.venv/bin/python scripts/build_windows.py --check` lulus dengan target `AniBase-v<APP_VERSION>-win64.zip`.
2. Seluruh test terisolasi baru (`tests/test_windows_build_m7.py`) + `test_updater_build_b7.py` + `test_build.py` + `test_desktop.py` lulus 100%.
3. Output `validate_windows_release_zip()` memastikan `AniBase.exe` valid PE (`MZ`), `tools/FFMPEG_LICENSE.txt` ada, seluruh modul inti terpasang, 0 file runtime sensitif / `.pyc` / symlink, dan `SHA256SUMS.txt` lulus verifikasi `updater.verify_archive_sha256()`.
4. Runtime Windows portable (`sys.frozen == False` + `AniBase.exe`) teruji menemukan `tools/ffmpeg.exe` dan mendaftarkan `"<dir>\AniBase.exe"` di Windows Startup Registry.
