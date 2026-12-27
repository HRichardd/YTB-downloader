"""Build a local portable Windows release. Never contacts GitHub."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
APP = "YouTube下载助手"
LICENSES = """Apache-2.0 Astring GPL-3.0 LGPL-3.0 Meriyah Node.js pillow-LICENSE
pyinstaller-COPYING.txt Python setuptools-LICENSE yt_dlp-LICENSE yt_dlp_ejs-LICENSE""".split()


def build(version):
    if not re.fullmatch(r"v?[0-9]{1,5}\.[0-9]{1,5}\.[0-9]{1,5}", version):
        raise ValueError("请输入三段版本号，例如 1.0.3")
    tag = "v" + version.removeprefix("v")
    if sys.platform != "win32" or sys.maxsize <= 2**32:
        raise RuntimeError("请使用 Windows x64 Python")
    base = ROOT / "build"
    base.mkdir(exist_ok=True)
    releases = ROOT / "release"
    releases.mkdir(exist_ok=True)
    extras = [Path(name) for name in ("LICENSE", "使用说明.md", "THIRD_PARTY_NOTICES.md")]
    extras += [Path("licenses") / (name + ".txt") for name in LICENSES]
    extras += [Path("tools") / (name + ".exe") for name in ("ffmpeg", "ffprobe", "node")]
    for rel in extras:
        if not (ROOT / rel).is_file():
            raise FileNotFoundError(f"缺少 {rel}，请查看 README 的打包步骤")
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(str(SRC / d) for d in ("lib", "qt") if (SRC / d).is_dir())
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        tmp = Path(tmp)
        dist = tmp / "dist"
        for step, name in enumerate(("downloader", APP), 1):
            print(f"[{step}/4] 正在构建 {name}，请稍候…", flush=True)
            subprocess.run([sys.executable, "-m", "PyInstaller", "--log-level", "ERROR",
                            "--distpath", dist, "--workpath", tmp / "work", name + ".spec"],
                           cwd=SRC, env=env, check=True)
        print("[3/4] 检查工具并压缩便携版…", flush=True)
        app = dist / APP
        for rel in extras:
            (app / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel, app / rel)
        tools = app / "tools"
        (dist / "downloader").rename(tools / "downloader")
        for exe, flag in (("downloader/downloader", "--version"), ("node", "--version"),
                          ("ffmpeg", "-version"), ("ffprobe", "-version")):
            subprocess.run([tools / (exe + ".exe"), flag], stdout=subprocess.DEVNULL,
                           check=True, timeout=45, cwd=app)
        out = tmp / "output"
        out.mkdir()
        archive = out / f"YTB-downloader-{tag}-win-x64.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=3) as z:
            for path in sorted(app.rglob("*")):
                if path.is_file():
                    z.write(path, path.relative_to(dist))
        print("[4/4] 校验压缩包并生成发布说明…", flush=True)
        with zipfile.ZipFile(archive) as z:
            bad = z.testzip()
            if bad:
                raise RuntimeError(f"校验失败 {bad}")
            z.getinfo(f"{APP}/{APP}.exe")
        with archive.open("rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        (out / "SHA256SUMS.txt").write_text(f"{digest}  {archive.name}\n", encoding="ascii")
        notes = f"""## YouTube 下载助手 {tag}

下载 **{archive.name}**，完整解压后双击 **{APP}.exe**。请保留同目录的 tools 和 _internal，无需安装 Python。

支持选择画质和音轨、保存封面和本地音视频合并。请仅下载有权保存的内容。登录文件仅供本人使用，请勿上传或分享。

使用 PowerShell 运行 `Get-FileHash .\\{archive.name} -Algorithm SHA256`，与 SHA256SUMS.txt 比对。
"""
        (out / "RELEASE_NOTES.md").write_text(notes, encoding="utf-8")
        dest = releases / tag
        i = 1
        while dest.exists():
            i += 1
            dest = releases / f"{tag}-{i}"
        out.rename(dest)
    print(f"打包成功！\n{dest}\n上传 ZIP 和 SHA256SUMS.txt，发布说明可从 RELEASE_NOTES.md 复制。")
    return dest


if __name__ == "__main__":
    try:
        interactive = len(sys.argv) == 1
        result = build(input("请输入版本号（例如 1.0.3）> ").strip() if interactive else sys.argv[1])
    except Exception as exc:
        sys.exit(f"打包失败，{exc}")
    if interactive:
        os.startfile(result)
