#!/usr/bin/env python3
"""
音频提取脚本

功能：
- 从MP4视频提取WAV音频
- 检测ffmpeg可用性
- 提供Windows安装指引

用法：
    python extract_audio.py <mp4_file> [output_wav]
"""

import subprocess
import sys
import shutil
from pathlib import Path


def check_ffmpeg() -> bool:
    """
    检查ffmpeg是否可用
    """
    return shutil.which('ffmpeg') is not None


def get_ffmpeg_install_guide() -> str:
    """
    返回ffmpeg安装指南
    """
    return """
ffmpeg未安装。请按以下步骤安装：

Windows (使用winget):
    winget install ffmpeg

Windows (使用scoop):
    scoop install ffmpeg

Windows (使用chocolatey):
    choco install ffmpeg

macOS:
    brew install ffmpeg

Linux (Ubuntu/Debian):
    sudo apt install ffmpeg

Linux (CentOS/RHEL):
    sudo yum install ffmpeg

安装后请重启终端。
"""


def extract_audio(mp4_path: str, wav_path: str = None, sample_rate: int = 16000) -> str:
    """
    从MP4提取WAV音频

    参数：
        mp4_path: MP4文件路径
        wav_path: 输出WAV路径（可选，默认与MP4同名）
        sample_rate: 采样率（默认16kHz，适合语音分析）

    返回：
        输出WAV文件路径
    """
    # 检查ffmpeg
    if not check_ffmpeg():
        print("错误: ffmpeg未安装", file=sys.stderr)
        print(get_ffmpeg_install_guide())
        sys.exit(1)

    # 检查输入文件
    mp4_file = Path(mp4_path)
    if not mp4_file.exists():
        print(f"错误: 文件不存在 - {mp4_path}", file=sys.stderr)
        sys.exit(1)

    # 确定输出路径
    if wav_path is None:
        wav_path = str(mp4_file.with_suffix('.wav'))

    # 构建ffmpeg命令
    # -vn: 忽略视频流
    # -acodec pcm_s16le: 16位PCM编码
    # -ar 16000: 16kHz采样率
    # -ac 1: 单声道
    cmd = [
        'ffmpeg',
        '-i', str(mp4_file),
        '-vn',
        '-acodec', 'pcm_s16le',
        '-ar', str(sample_rate),
        '-ac', '1',
        '-y',  # 覆盖已存在的文件
        wav_path
    ]

    print(f"正在提取音频: {mp4_path} -> {wav_path}", file=sys.stderr)

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=True
        )
        print(f"音频提取成功: {wav_path}", file=sys.stderr)
        return wav_path
    except subprocess.CalledProcessError as e:
        print(f"错误: 音频提取失败", file=sys.stderr)
        print(e.stderr, file=sys.stderr)
        sys.exit(1)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        print("\n示例:")
        print("  python extract_audio.py meeting.mp4")
        print("  python extract_audio.py meeting.mp4 output.wav")
        sys.exit(1)

    mp4_path = sys.argv[1]
    wav_path = sys.argv[2] if len(sys.argv) >= 3 else None

    extract_audio(mp4_path, wav_path)


if __name__ == '__main__':
    main()
