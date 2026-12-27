# Third-party notices

This repository contains an original game and pipeline written for this order.
No third-party game assets, source code, audio, datasets, images or font files
are included.  Frames are drawn programmatically with Pillow primitives and
Pillow's bundled Aileron default font.  The external software below is used at
runtime or development/verification time and is **not redistributed** inside
`src/`, `data/` or `evidence/`.

| Component | Version tested | Role | License | Source |
|---|---|---|---|---|
| CPython | 3.14.0 | runtime interpreter | PSF License 2.0 | <https://www.python.org/> |
| Pillow | 12.1.1 | vector drawing, PNG encode/decode, bundled default font | MIT-CMU (HPND-style) | <https://python-pillow.org/> / <https://github.com/python-pillow/Pillow> |
| Aileron Regular | bundled with Pillow 12.1.1 | the only typeface drawn into frames (`ImageFont.load_default(size=...)`) | "No Rights Reserved" (public-domain-style dedication; use, modification and redistribution permitted by the author) | <https://dotcolon.net/fonts/aileron> |
| Tk / Tcl (via Python `tkinter`) | 8.6 / CPython 3.14.0 | optional human-playable window front-end (`scripts/play.py`) | Tcl/Tk BSD-style license | <https://www.tcl.tk/software/tcltk/license.html> |
| FFmpeg | 8.0.1 full build | external tool used by the recorder/verifier to encode and decode the lossless MP4; not needed for gameplay | FFmpeg license (GPL/LGPL depending on build); the x264 encoder is a separate GPL library in the tested build | <https://ffmpeg.org/legal.html> |
| Git | 2.56.1 | provenance (`git_commit`, `git_tag`, clean-tree check); not needed to run the game | GPL v2 (not linked or redistributed) | <https://git-scm.com/> |

Notes:

- No font file is copied into this repository.  Text is rasterised with the
  Aileron Regular font that ships inside the installed Pillow build; the
  author's page states "Aileron is No Rights Reserved" and allows use,
  modification and redistribution.
- Pillow is installed from PyPI or a wheel (`pip install -r requirements.txt`).
  In the tested environment, `pillow-12.1.1.dist-info/licenses/LICENSE` contains
  the combined license texts of Pillow and its wheel components (brotli 1.2.0,
  freetype 2.14.1, harfbuzz 12.3.0, lcms2 2.17, libavif 1.3.0, libjpeg-turbo
  3.1.3, libpng 1.6.53, libwebp 1.6.0, openjpeg 2.5.4, tiff 4.7.1, xz 5.8.2,
  zlib-ng 2.3.2; the exact set varies by wheel build).  This project only calls
  Pillow's Python API and does not link those components directly.
- FFmpeg is not bundled.  Recording uses
  `libx264rgb` lossless RGB (`-qp 0 -pix_fmt rgb24`) in an MP4 container;
  verification decodes the file back to raw RGB with ffmpeg.  Without ffmpeg,
  the game, unit tests, state/input replay and frame re-render checks still
  work (`verify_trajectory.py --no-video`).
- The delivered MP4s are original output content, not copies of FFmpeg or
  x264.  The encoder is used as a tool, exactly as a document editor is used
  to write an original document.
- No real production data, credentials, personal information, account data or
  third-party game assets are included anywhere in this repository.
- Frame pixel hashes and video decoding were recorded under Python 3.14.0,
  Pillow 12.1.1 and FFmpeg 8.0.1 on Windows 11.  A different Pillow/font
  version can produce different pixels; use `verify_trajectory.py --no-render
  --no-video` for state/input/event/hash checks, then re-render in the recorded
  environment.
