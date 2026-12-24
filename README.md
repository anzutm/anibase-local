<div align="center">

<img src="static/favicon.ico" alt="AniBase logo" width="112">

# AniBase

### Local anime library manager and player

Scans your local anime and movie folders, fetches metadata from AniList,<br>
plays with ASS subtitles, and optionally syncs progress to MyAnimeList.

<p>
  <a href="https://github.com/anzutm/anibase-local/releases"><img src="https://img.shields.io/badge/Download-Releases-38d878?style=for-the-badge" alt="Download releases"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-30363d?style=for-the-badge" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/Python-3.12-30363d?style=for-the-badge" alt="Python 3.12">
</p>

**[Preview](#preview) · [Features](#features) · [Get started](#get-started) · [Develop](#run-from-source) · [Build](#build-a-release)**

<sub>Local media · Windows & Linux (Arch Linux recommended) · ASS/SSA subtitles</sub>

</div>

---

## Preview

![AniBase Home](static/assets/v2/Home.png)

<details>
<summary><strong>Inside the library: movies, series, player & profile</strong></summary>

|                 Player                 |
| :------------------------------------: |
| ![Player](static/assets/v2/Player.png) |

|                Anime Detail                 |                      Movies                       |
| :-----------------------------------------: | :-----------------------------------------------: |
| ![Anime detail](static/assets/v2/Anime.png) | ![Anime Movies](static/assets/v2/AnimeMovies.png) |

|                     Movie Detail                     |           MyAnimeList Profile            |
| :--------------------------------------------------: | :--------------------------------------: |
| ![Movie Detail](static/assets/v2/AnimeMovieDetail.png) | ![Profile](static/assets/v2/Profile.png) |

</details>

## Features

| Library & discovery                                                                                                                                                                   | Playback & privacy                                                                                                                                                        |
| :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Unified library.** Anime series and movie folders, multi-season grouping, and an optional background folder watcher.                                                                | **Built-in & external playback.** Plyr player with resume tracking, seek thumbnails, mini player, and handoff to VLC or mpv.                                              |
| **Metadata & discovery.** Posters, synopses, cast, studios, relations, and airing schedules from AniList, with Jikan and Tenrai as fallbacks.                                         | **ASS/SSA subtitles.** SubtitlesOctopus (WebAssembly) rendering with embedded MKV fonts and Inter fallback.                                                               |
| **Spotlight search (`Ctrl+K`).** Search titles, studios, voice actors, and quick actions from any page.                                                                               | **AniSkip.** Optional opening and ending skip using AniSkip timestamps.                                                                                                   |
| **MyAnimeList sync.** Optional OAuth 2.0 progress sync, profile statistics, and an offline queue that replays updates later.                                                          | **Schedule & alerts.** Weekly airing times in your timezone, countdowns, watchlist, and new-episode notifications.                                                        |
| **Desktop & themes.** Native OS window for Linux and Windows, tray app, four accent themes (Cobalt Blue, Amber Gold, Emerald Jade, Crimson Rose), and optional Discord Rich Presence. | **Local & private.** No account or AniBase server. MyAnimeList tokens are encrypted locally (Windows DPAPI or a local Linux vault key), and LAN access is off by default. |

<sub>Metadata: AniList with Jikan & Tenrai fallbacks · Subtitles: SubtitlesOctopus (WASM) & Inter fallback · Sync: MyAnimeList OAuth 2.0 & Discord RPC · Storage: SQLite + FTS5</sub>

## Get started

1. **Download & extract** a package from [Releases](https://github.com/anzutm/anibase-local/releases).
2. **Launch** `AniBase.exe` on Windows or `./AniBase` on Linux.
3. **Add your folders** during setup, pick a theme, and open your library.

### Linux desktop launcher (optional)

Inside the extracted Linux release folder, run `install-desktop.sh` once to register AniBase in your application menu and dock with its icon:

```bash
chmod +x AniBase install-desktop.sh uninstall-desktop.sh
./install-desktop.sh
```

This writes `~/.local/share/applications/anibase.desktop` pointing to the current folder (re-run it if you move the folder). To remove the launcher later, run `./uninstall-desktop.sh`.

On Linux, AniBase opens in **Chromium App mode** by default when a Chromium-based browser is installed and falls back automatically to **WebKit2GTK**. You can switch engines anytime in **Settings → Desktop Window Engine** (or pass `--browser-app` / `--webview`).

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

```bash
python -m scripts.build_arch_linux --check
python -m scripts.build_arch_linux v1.6.0           # build Arch Linux folder + ZIP
python scripts/build_windows.py v1.6.0              # build standalone Windows AniBase.exe ZIP locally
python scripts/release_check.py
```

Replace `v1.6.0` with your version (or omit it to use `APP_VERSION`). `--check` validates prerequisites without creating output. The release checker inspects the latest executable release; launch it and test playback before distributing.

Output (100% local builds, including `SHA256SUMS.txt` checksum manifests):

- **Arch Linux** (`scripts/build_arch_linux.py`): `releases/AniBase v<version>/` + `releases/AniBase-<version>-arch-linux-x86_64.zip` + `SHA256SUMS.txt`
- **Windows** (`scripts/build_windows.py`): `releases/AniBase-<version>-win64.zip` (native `AniBase.exe` + Python 3.12 Embeddable + FFmpeg/FFprobe) + `SHA256SUMS.txt`

**Compilation succeeded, but packaging failed?** Reuse `dist/AniBase` without compiling again:

```bash
python -m scripts.build_arch_linux v1.6.0 --package-existing --check
python -m scripts.build_arch_linux v1.6.0 --package-existing
```

| Option                                           | Purpose                                                                  |
| :----------------------------------------------- | :----------------------------------------------------------------------- |
| `--source-only`                                  | Create a source folder; the destination needs Python and FFmpeg/FFprobe. |
| `--keep-temp`                                    | Retain compilation output. `--package-existing` always preserves `dist`. |
| `python scripts/release_check.py --project-only` | Check source and unit tests without a built release.                     |

Choose one of `--exe-only`, `--source-only`, or `--package-existing`. Without a mode, failed executable builds fall back to source. Failed packaging retains staging output at the path reported in the terminal.

</details>

---

## Support my work

I'm an independent developer from Indonesia, where the government sucks, the cost of living keeps rising, and developers still need to eat.

If you enjoy AniBase, consider supporting my work. Your donation keeps me fed, caffeinated, and motivated to build more cool open-source projects.

Every coffee counts.

[Support me on Ko-fi](https://ko-fi.com/anzu483169)

---

<div align="center">

AniBase is [MIT licensed](LICENSE). Bundled software retains its own licenses.<br>
[Third-Party Notices](THIRD_PARTY_NOTICES.md)

</div>
