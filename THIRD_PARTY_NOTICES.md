# Third-Party Notices

This project includes third-party software and assets that remain under their
respective licenses.

## Plyr 3.7.8

Plyr is distributed under the MIT License. The bundled files are
`static/js/plyr.js`, `static/css/plyr.css`, and `static/img/plyr.svg`.

[Upstream license](https://github.com/sampotts/plyr/blob/v3.7.8/LICENSE.md)

```text
The MIT License (MIT)

Copyright (c) 2017 Sam Potts

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## FFmpeg and FFprobe

Windows and Linux executable packages can include FFmpeg and FFprobe as
separate command-line tools under `tools/`. Some Linux builds also include
FFplay. See `tools/FFMPEG_LICENSE.txt` for the license and
`tools/FFMPEG_BUILD_INFO.txt`, when present, for upstream build information
or the system binary's reported configuration.

- The Windows builder defaults to Gyan's FFmpeg 9.1 Essentials package,
  licensed under GPLv3. Its upstream README identifies
  [FFmpeg revision 74e4393595](https://github.com/FFmpeg/FFmpeg/commit/74e4393595)
  and records versions for many bundled libraries. The corresponding source
  for the full set of statically linked dependencies has not been verified.
  A newer or overridden package can have a different revision and configuration.
- The public v2.0.0 Linux ZIP contains the tools from signed CachyOS package
  `ffmpeg 2:9.1-3.1 (x86_64_v3)`. Its build recipe matches
  [Arch's 2:9.1-3 packaging revision](https://gitlab.archlinux.org/archlinux/packaging/packages/ffmpeg/-/tree/6980c33c335e81b8e4dc40d3f39932129c20cb57)
  with `pkgrel=3.1`. The recipe uses the [FFmpeg n9.1 source tag](https://github.com/FFmpeg/FFmpeg/tree/n9.1)
  and the Chromium first-DTS patch in that packaging revision. The Linux
  builder can also use BtbN or other system builds. Match those builds to
  their own source and recipe.

[FFmpeg licensing and source guidance](https://ffmpeg.org/legal.html) ·
[Gyan Windows builds](https://www.gyan.dev/ffmpeg/builds/#about-these-builds) ·
[BtbN Linux builds](https://github.com/BtbN/FFmpeg-Builds)

## Qt, PySide6 and Shiboken6

AniBase desktop packages can include Qt libraries and the Qt for Python
bindings. These components retain their upstream terms. PySide6 and Shiboken6
offer LGPLv3 as an open-source option. Individual Qt modules and bundled
components have their own terms. See the [Qt third-party notices](https://doc.qt.io/qt-6/licenses-used-in-qt.html)
and the license files carried by the distribution.

Copies of the LGPLv3 and GPLv3 are available at
`static/vendor/licenses/LGPL-3.0.txt` and `static/vendor/licenses/GPL-3.0.txt`.
In Linux executable packages these paths are relative to `_internal/`.

Source archive directories for the Qt 6.12.1 builds referenced here:

- [Qt for Python 6.12.1, including PySide6 and Shiboken6](https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.1-src/)
- [Qt 6.12.1](https://download.qt.io/official_releases/qt/6.12/6.12.1/single/)

If another version or distributor build is used, match the source archive and
any distributor patches to the actual binaries. See
[Qt's GPL and LGPL obligations](https://www.qt.io/development/open-source-lgpl-obligations).

## Microsoft WebView2 SDK

The bundled WebView2 loader and .NET assemblies in v2.0.0 match files in
[Microsoft.Web.WebView2 SDK 1.0.3856.49](https://www.nuget.org/packages/Microsoft.Web.WebView2/1.0.3856.49).
Their upstream license and third-party notice are in
`static/vendor/licenses/WebView2-LICENSE.txt` and
`static/vendor/licenses/WebView2-NOTICE.txt`.

## JavascriptSubtitlesOctopus / libass-wasm 4.1.0

Files: `static/vendor/subtitles-octopus/` (unmodified WebAssembly renderer,
worker, and browser integration from the upstream npm distribution).
`default.woff2` is the fallback font from the same upstream release's `assets/`.
The legacy asm.js build is not included; unsupported browsers use WebVTT.

The JavaScript integration is MIT licensed. The WebAssembly bundle includes
libass, FreeType, Fontconfig, HarfBuzz, FriBidi, Expat, Brotli and Liberation
Fonts, under their respective licenses, including LGPL-2.1-or-later.
Full copyright and license texts are in that directory's `COPYRIGHT` and
`LICENSE` files. The renderer is loaded separately and can be replaced there.

Upstream source and build instructions (including dependency revisions):
https://github.com/libass/JavascriptSubtitlesOctopus/tree/4.1.0

Distribution: https://www.npmjs.com/package/libass-wasm/v/4.1.0

## Inter

`static/vendor/subtitles-octopus/InterVariable.woff2` is used only when an
ASS subtitle does not provide its own font. It is Inter Variable from the
official Inter project, licensed under the SIL Open Font License 1.1. The
complete license text is in `static/vendor/subtitles-octopus/INTER-OFL.txt`.

Project: https://github.com/rsms/inter
