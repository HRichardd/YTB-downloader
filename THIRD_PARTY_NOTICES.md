# 第三方组件说明

本项目的 MIT 许可仅适用于原创部分。以下版本对应 v1.0.0 和 v1.0.3 Windows x64 本地构建。随包 licenses 目录收录主要许可文本。组件名称和商标归各自权利人所有。

| 组件 | 版本及用途 | 许可与源码 |
| --- | --- | --- |
| Python | 3.15.2，运行时 | [Python 许可及源码](https://github.com/python/cpython/tree/v3.15.2) |
| PySide6 Essentials、Shiboken6 和 Qt | 6.12.1，动态加载界面库 | LGPL-3.0，见 [Qt 源码](https://download.qt.io/archive/qt/6.12/6.12.1/) 和 [Qt for Python 源码](https://code.qt.io/cgit/pyside/pyside-setup.git/) |
| Pillow | 13.0.0，封面处理 | [Pillow 许可及源码](https://github.com/python-pillow/Pillow/tree/13.0.0) |
| yt-dlp | 2026.12.12，独立下载进程 | [Unlicense 与组件说明](https://github.com/yt-dlp/yt-dlp/tree/2026.12.12) |
| yt-dlp-ejs | 0.9.0，包含 Meriyah 和 Astring | [Unlicense、ISC、MIT](https://github.com/yt-dlp/ejs/tree/0.9.0) |
| Node.js | 26.13.0，JavaScript 运行时 | [Node.js 与内含组件许可](https://github.com/nodejs/node/blob/v26.13.0/LICENSE) |
| FFmpeg、ffprobe | Gyan 2025-05-15 full build，提交 12b853530a，启用 GPL 和 version3 | GPL 版本 3，见 [FFmpeg 上游](https://git.ffmpeg.org/gitweb/ffmpeg.git/commit/12b853530a) 和 [Windows 构建来源](https://www.gyan.dev/ffmpeg/builds/) |
| PyInstaller | 6.22.3，程序打包 | [GPL 与引导程序例外](https://github.com/pyinstaller/pyinstaller/blob/develop/COPYING.txt) |

Qt 动态库位于 _internal 中。可在遵守相应许可的前提下替换兼容库并调试修改。应用通过独立进程调用 FFmpeg、ffprobe、Node.js 和下载器。其他随附许可见 licenses 中的 Python、Pillow、Node.js、setuptools 等文本。

重新分发二进制文件时，请保留许可声明，提供对应版本的完整源码和所需构建资料，并检查构建中实际包含的其他组件。上游项目链接仅用于查找资料。参考 [Qt 开源许可指引](https://www.qt.io/development/open-source-lgpl-obligations) 和 [FFmpeg 许可说明](https://ffmpeg.org/legal.html)。
