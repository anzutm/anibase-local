<div align="center">

<img src="static/favicon.ico" alt="AniBase logo" width="112">

# AniBase

### Your collection. Your own cinema.

Turn local anime and movies into a private streaming library.<br>
Browse, press play, and pick up right where you left off.

<p>
  <a href="https://github.com/anzutm/anibase-local/releases"><img src="https://img.shields.io/badge/Download-Releases-38d878?style=for-the-badge" alt="Download releases"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-30363d?style=for-the-badge" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/Python-3.12-30363d?style=for-the-badge" alt="Python 3.12">
</p>

**[Preview](#preview) · [Features](#features) · [Get started](#get-started) · [Develop](#run-from-source) · [Build](#build-a-release)**

<sub>Local media · Windows & Linux (Arch Linux supported) · Fansub ASS playback</sub>

</div>

---

## Preview

![AniBase Home — your private screening room](static/assets/v1/Home.png)

<details>
<summary><strong>Inside the library: movies, series, player & profile</strong></summary>

| Cinema & Movies | Explore the story |
| :---: | :---: |
| ![Anime Movies](static/assets/v1/AnimeMovies.png) | ![Anime detail](static/assets/v1/Anime.png) |

| Enjoy the episode | MyAnimeList Profile |
| :---: | :---: |
| ![Player](static/assets/v1/Player.png) | ![Profile](static/assets/v1/Profile.png) |

</details>

## Features

| Your library, organized | Cinematic playback & styling |
| :--- | :--- |
| **Unified collection.** Anime series, dedicated movies theater, multi-season grouping, and automatic background imports. | **Keep watching.** Resumes right where you left off with progress tracking and seek thumbnails. |
| **Rich metadata & discovery.** AniList & Tenrai metadata, studio archives, voice actor filmographies, relations, and airing schedules. | **Fansub styling.** Advanced ASS/SSA subtitle engine with precise typography, effects, and embedded MKV fonts via WebAssembly. |
| **Spotlight search (`Ctrl+K`).** Instant fuzzy command palette across titles, voice actors, studios, and quick actions. | **AniSkip integration.** Automatically detect and skip opening/ending sequences. |
| **MyAnimeList sync & scrobble.** OAuth2 integration, personal profile statistics, and resilient offline watch scrobbling. | **Watch your way.** Built-in cinema web player or launch directly in VLC / external media players. |
| **Make it yours.** Curated themes, Discord Rich Presence, mobile-optimized GPU throttling, and local token encryption. | **Local-first privacy.** Hardware-backed encrypted credential vault (DPAPI), token protection, and controlled LAN access. |

<sub>Metadata: AniList primary with Tenrai fallback · Subtitles: Full ASS/SSA via SubtitlesOctopus (WASM) & Inter font fallback · Tracking: MyAnimeList OAuth2 & Discord RPC · Performance: Gzip compressed, HTTP cached, & mobile throttled</sub>

## Get started

1. **Download & extract** a package from [Releases](https://github.com/anzutm/anibase-local/releases).
2. **Launch** `AniBase.exe` on Windows or `./AniBase` on Linux.
3. **Connect your folders**, choose a theme, and explore your collection.

Open the dashboard from the tray or at **http://127.0.0.1:5000/**. Movies, auto-import, external players, and LAN access are configured in Settings.

Executable releases need no separate Python installation. Windows portable packages include FFmpeg/FFprobe. Internet access is needed to fetch metadata; your media stays on your machine.

<details>
<summary><strong>Playback tips & where your data lives</strong></summary>

Browser playback depends on codec support. If a video cannot play, try the external-player option. Native fullscreen/PiP may use basic subtitles instead of full ASS styling.

Settings, cache, database, watch history, logs, and temporary files live in:

- **Windows:** `%LOCALAPPDATA%\AniBase\`
- **Linux:** `$XDG_DATA_HOME/AniBase`, or `~/.local/share/AniBase` by default.

Set `ANIBASE_USE_PROJECT_RUNTIME=1` before launching to use project-local development data. Keep runtime data and media out of Git and release packages. AniBase is for personal/local use; do not expose its server directly to the public internet.

</details>

## Run from source

<details>
<summary><strong>Developer setup · Python 3.10+ (release build: 3.12.x)</strong></summary>

### On Linux (CachyOS / Arch / GNOME)

Install recommended system packages:

```bash
# CachyOS / Arch Linux:
sudo pacman -S --needed python python-pip ffmpeg vlc mpv webkit2gtk-4.1 python-gobject zenity libnotify gnome-shell-extension-appindicator
```

Clone and run the automated setup script:

```bash
git clone https://github.com/anzutm/anibase-local.git
cd anibase-local
chmod +x scripts/setup_dev.sh run_tray.sh run_server.sh
./scripts/setup_dev.sh
```

Launch AniBase:

```bash
# Tray + Desktop UI (Recommended):
./run_tray.sh

# Or Web Server only:
./run_server.sh
```

### On Windows

```powershell
git clone https://github.com/anzutm/anibase-local.git
cd anibase-local
powershell -ExecutionPolicy Bypass -File .\scripts\setup_dev.ps1
.\.venv\Scripts\Activate.ps1
python tray_ui.py
```

The setup script installs dependencies and checks FFmpeg/FFprobe. Development works with Python 3.10+ on both Linux (with system PyGObject for the tray app) and Windows; release packaging requires Python 3.12.x (or `--allow-python` for local builds). Use `python main.py` to run only the web server.

</details>

## Build a release

<details>
<summary><strong>Build, validate & recover a package</strong></summary>

Use the development environment above with Python **3.12.x**, PyInstaller **6.11+ (below 7)**, and FFmpeg/FFprobe on `PATH`. Build on the target operating system.

```powershell
python scripts/build_arch_linux.py --check
python scripts/build_arch_linux.py v1.5.7           # build Arch Linux folder + ZIP
python scripts/build_windows.py v1.5.7              # build standalone Windows AniBase.exe ZIP locally
python scripts/release_check.py
```

Replace `v1.5.7` with your version (or omit it to use `APP_VERSION`). `--check` validates prerequisites without creating output. The release checker inspects the latest executable release; launch it and test playback before distributing.

Output (100% local builds, including `SHA256SUMS.txt` checksum manifests):
- **Arch Linux** (`scripts/build_arch_linux.py`): `releases/AniBase v<version>/` + `releases/AniBase-<version>-arch-linux-x86_64.zip` + `SHA256SUMS.txt`
- **Windows** (`scripts/build_windows.py`): `releases/AniBase-<version>-win64.zip` (native `AniBase.exe` + Python 3.12 Embeddable + FFmpeg/FFprobe) + `SHA256SUMS.txt`

**Compilation succeeded, but packaging failed?** Reuse `dist/AniBase` without compiling again:

```powershell
python scripts/build_arch_linux.py v1.5.7 --package-existing --check
python scripts/build_arch_linux.py v1.5.7 --package-existing
```

| Option | Purpose |
| :--- | :--- |
| `--source-only` | Create a source folder; the destination needs Python and FFmpeg/FFprobe. |
| `--keep-temp` | Retain compilation output. `--package-existing` always preserves `dist`. |
| `python scripts/release_check.py --project-only` | Check source and unit tests without a built release. |

Choose one of `--exe-only`, `--source-only`, or `--package-existing`. Without a mode, failed executable builds fall back to source. Failed packaging retains staging output at the path reported in the terminal.

</details>

## Contributors

<table>
  <tr>
    <td align="center">
      <a href="https://github.com/anzutm">
        <img src="https://avatars.githubusercontent.com/u/134577778?v=4" width="64" height="64" alt="anzutm"><br>
        <sub><b>anzutm</b></sub>
      </a>
    </td>
    <td align="center">
      <a href="https://github.com/gemini-code-assist">
        <img src="https://avatars.githubusercontent.com/u/200291788?v=4" width="64" height="64" alt="gemini-code-assist"><br>
        <sub><b>gemini-code-assist</b></sub>
      </a>
    </td>
    <td align="center">
      <a href="https://github.com/Copilot">
        <img src="https://avatars.githubusercontent.com/u/223556219?v=4" width="64" height="64" alt="Copilot"><br>
        <sub><b>Copilot</b></sub>
      </a>
    </td>
  </tr>
</table>

---

<div align="center">

**A little escape. A whole new world.**

AniBase is [MIT licensed](LICENSE). Bundled software retains its own licenses.<br>
[Third-Party Notices](THIRD_PARTY_NOTICES.md)

</div>
