# YouTube 下载助手

Windows 中文桌面工具，支持按画质下载单个公开视频、单独保存封面，以及离线合并本地音视频。

[下载 Windows 版](https://github.com/HRichardd/YTB-downloader/releases/latest) · [使用说明](使用说明.md) · [反馈问题](https://github.com/HRichardd/YTB-downloader/issues)

## 快速开始

1. 从 Releases 下载名称以 `win-x64.zip` 结尾的附件，完整解压到可写目录。GitHub 自动生成的 Source code 包只包含源码。
2. 双击 **YouTube下载助手.exe**。请保留同目录的 `_internal` 和 `tools`，无需另装 Python。
3. 在「视频下载」粘贴地址，按回车解析，选中画质和音轨。首次使用请点「浏览…」选择输出目录，再点「开始下载」。

![视频下载页，已选择 720p 和日语原声](docs/video.png)

画质和音轨由视频实际提供。默认优先原声，带时间定位的链接仍下载完整视频。一次运行一个任务，切换页签不影响正在进行的任务。三个页面分别记忆输出目录。

<details>
<summary>封面下载 · 查看界面</summary>

可直接粘贴地址或沿用视频页结果。选择版本后查看实际像素尺寸，按原图、JPG 或 PNG 保存，无需下载视频。

![封面预览及格式选项](docs/cover.png)
</details>

<details>
<summary>音视频合并 · 查看界面</summary>

选择视频和音频，程序读取轨道信息并推荐容器。默认直接封装，兼容 MP4 模式按需转码。可以替换原声、添加可切换音轨或按毫秒调整同步。

![本地文件合并和偏移设置](docs/merge.png)
</details>

截图使用合成素材和演示数据。请仅下载有权保存的内容。当前版本面向公开视频及已结束的回放，可手动加载本次运行使用的登录文件，不支持批量播放列表或进行中直播录制。

## 从源码运行

以下命令在 Windows x64 的 PowerShell 中执行，起始位置为仓库根目录。开发环境使用 CPython 3.15.2。先安装 [FFmpeg 与 ffprobe](https://ffmpeg.org/download.html) 和 [Node.js](https://nodejs.org/)，将三个可执行文件放入 `tools` 或加入 PATH。FFmpeg 需支持 libx264、libvpx-vp9 和 libopus 以运行完整测试。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r src\requirements.txt

# 构建供 GUI 调用的独立下载器
Push-Location src
..\.venv\Scripts\python.exe -m PyInstaller --distpath ..\tools downloader.spec
Pop-Location

.\.venv\Scripts\python.exe src\main.py
```

## 离线测试

测试脚本生成临时画面和音频，默认无需网络或个人素材。界面测试使用独立配置。添加 `--screenshots` 会更新 docs 里的三张截图。

```powershell
$env:PYTHONPATH = "$PWD\src"
.\.venv\Scripts\python.exe tests\check.py
.\.venv\Scripts\python.exe tests\ui.py
```

如需实测联网下载，运行 `tests\check.py --online "视频地址"`，使用自己有权下载的短视频。该选项会下载最高可用画质，校验后自动清理临时文件。

## 一键打包 Windows x64 便携版

本机环境已准备好时，双击仓库根目录的 **一键打包.cmd**，输入版本号（例如 `1.0.3`）并回车。成功后自动打开 `release\v1.0.3\`。同版本再次构建会使用带序号的新目录。版本号用于文件名和发布说明。

换电脑后先按「从源码运行」创建 .venv 并安装 requirements.txt 中的依赖。把 **Windows x64** 的 ffmpeg.exe、ffprobe.exe 和 node.exe 放进仓库根目录的 tools 文件夹。打包时即使 PATH 里已有这些工具，也需要放入指定目录。无需手动构建下载器。脚本优先使用 .venv 下的 Python，否则使用系统 python。旧开发环境会加载 src/lib 和 src/qt，下次更新依赖时请同步检查这两个目录。

打包工具重新构建下载器和主程序，检查四个命令行工具、校验 ZIP 并生成 SHA-256。也可以在项目根目录运行 `.\一键打包.cmd 1.0.3`，此时不会自动打开文件夹。

### 手动发布到 GitHub

1. 将源码、打包脚本、licenses 和说明文档提交到仓库。确认没有个人登录文件。不要提交 build 或 release 目录。
2. 完整解压新 ZIP，试运行主程序。核对[第三方组件说明](THIRD_PARTY_NOTICES.md)与 licenses 内的文本。依赖变化时同步更新许可和脚本中的 LICENSES 清单。脚本不会准备第三方源码或构建资料。
3. 在 GitHub Releases 新建发布，标签使用对应版本号（例如 `v1.0.3`），指向本次提交。复制 RELEASE_NOTES.md 的内容并补充本版改动。
4. 将同一目录的 **win-x64.zip** 和 **SHA256SUMS.txt** 作为附件上传，另按组件许可提供对应源码及构建材料。打包脚本只在本地生成文件。


## 手动构建 Windows 应用

先完成上面的下载器构建，再执行以下命令。

```powershell
Push-Location src
..\.venv\Scripts\python.exe -m PyInstaller 'YouTube下载助手.spec'
Pop-Location
```

GUI 输出到 `src/dist/YouTube下载助手/`。将 `tools/downloader/` 放入成品目录下的 `tools/`，并在该目录放置 ffmpeg.exe、ffprobe.exe 和 node.exe。分发前请核对对应版本的许可、源码和构建材料，保留许可文本。详见[第三方组件说明](THIRD_PARTY_NOTICES.md)。

## 许可证

本项目原创代码采用 [MIT 许可证](LICENSE)。第三方依赖分别遵循各自许可。
