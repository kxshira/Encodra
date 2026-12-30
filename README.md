<div align="center">

# Encodra

**Encode video, simply.**

A fast, modern desktop GUI for FFmpeg — encode, convert, trim, and preview media files without memorizing command-line arguments.

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![PyQt6](https://img.shields.io/badge/PyQt6-6.x-41CD52?style=for-the-badge&logo=qt&logoColor=white)
![FFmpeg](https://img.shields.io/badge/FFmpeg-Required-007808?style=for-the-badge&logo=ffmpeg&logoColor=white)
![Version](https://img.shields.io/badge/Version-v1.0.1-blue?style=for-the-badge)
![Platform](https://img.shields.io/badge/Windows%20%7C%20Linux-555555?style=for-the-badge)

![Encodra main window](assets/screenshot.png)

</div>

---

## Download

Pre-built packages for **Windows** and **Linux** are on the
[Releases page](https://github.com/kxshira/Encodra/releases/latest):

| System | File |
| --- | --- |
| Windows (x86_64) | `Encodra-windows-x86_64.zip` |
| Linux (x86_64) | `Encodra-linux-x86_64.zip` |

Extract the zip and run `Encodra.exe` (Windows) or `Encodra` (Linux).

> ⚠️ **FFmpeg is required and is not bundled** with the builds. Encodra uses the
> system `ffmpeg`/`ffprobe` from your PATH and checks for it on startup.
> Install it first:
>
> - **Windows:** `winget install Gyan.FFmpeg` (or `choco install ffmpeg`)
> - **Linux (Debian/Ubuntu):** `sudo apt install ffmpeg`
> - **Linux (Arch):** `sudo pacman -S ffmpeg`
> - **Linux (Fedora):** `sudo dnf install ffmpeg`

## Features

Encodra guides you through one calm flow — **Source → Preview & Trim → Encode →
Output & Go** — with everything else tucked into a collapsed *Advanced options*
section.

- 🎬 Video preview with playback controls, volume, and an interactive trim timeline (In/Out)
- 📂 Drag & drop file loading, media info via FFprobe (codec, resolution, duration, size)
- 🎛 Built-in encoding presets, plus full manual control
- **Video codecs:** H.264, H.265/HEVC, AV1 (SVT-AV1), AV1 (libaom), VP9, stream copy
- **Quality:** CRF or bitrate encoding, encoder speed presets (applied numerically for SVT-AV1/libaom/VP9 too — e.g. Speed *veryslow* = SVT-AV1 `-preset 2`), resolution scaling (Lanczos), FPS conversion
- 🗂 **Keep all tracks (MKV):** optionally copy every audio/subtitle track and font attachment from the source without re-encoding (on by default)
- **Audio codecs:** AAC, MP3, Opus, FLAC, Vorbis, audio copy, or no audio
- **Output formats:** MP4, MKV, WebM, AVI, MOV, GIF, MP3, FLAC, OGG, WAV
- ⚡ Live FFmpeg command preview — see exactly what will run, copy it if you like
- 📊 Real-time progress with speed, ETA, and bitrate monitoring
- 📦 Encoding queue
- 🔧 Extra custom FFmpeg arguments (video / audio / global) for power users
- 🌙 Clean dark UI that stays out of your way

![Encodra advanced options](assets/screenshot-advanced.png)

## Run from source

Requirements: **Python 3.11+** and **FFmpeg** in PATH (see above).

```bash
git clone https://github.com/kxshira/Encodra.git
cd Encodra

python -m venv .venv
# Windows:  .venv\Scripts\activate
# Linux:    source .venv/bin/activate

pip install -r requirements.txt
python main.py
```

## Build it yourself

Builds are made with [PyInstaller](https://pyinstaller.org/) using the included
`encodra.spec` (onedir layout). FFmpeg is not bundled — see the note above.

```bash
pip install -r requirements.txt pyinstaller
pyinstaller encodra.spec --noconfirm
# Result: dist/Encodra/Encodra(.exe)
```

Official Windows/Linux builds are produced by GitHub Actions
([`.github/workflows/build.yml`](.github/workflows/build.yml)) and attached to
each [release](https://github.com/kxshira/Encodra/releases).

## Project structure

```
main.py              Entry point (python main.py)
encodra/
  app.py             Main window and application wiring
  widgets.py         Drop zone and trim timeline widgets
  worker.py          FFmpeg subprocess worker thread
  media.py           ffprobe parsing, presets, command building
  theme.py           Dark theme stylesheet
assets/              Screenshots
tests/
  test_media.py      Unit tests for command building (no Qt needed)
encodra.spec         PyInstaller build spec
.github/workflows/   CI builds for Windows & Linux + releases
```

Run the tests with:

```bash
python -m unittest discover tests
```

## Built with

- [Python](https://www.python.org/) + [PyQt6](https://www.riverbankcomputing.com/software/pyqt/)
- [FFmpeg](https://ffmpeg.org/) / FFprobe

## Roadmap

- [ ] Batch file support
- [ ] Hardware encoder detection (NVENC / AMF / QuickSync)
- [ ] Thumbnail timeline
- [ ] Recent files
- [ ] Theme customization
- [ ] Multi-language support

## License

Copyright © 2026 Kashira

**All Rights Reserved.** This software and its source code are protected by
copyright. You may not copy, modify, redistribute, sublicense, publish, or use
any part of this project without prior written permission from the author.
See [LICENSE](LICENSE) for details.

---

<div align="center">

Made by **Kashira** with Python and FFmpeg · Version **1.0.1**

</div>
