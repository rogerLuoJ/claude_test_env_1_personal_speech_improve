#!/usr/bin/env python3
"""
音频特征提取脚本

基于语音科学和言语病理学的权威模型，提取以下特征：

A. 韵律特征 (Prosodic Features)
   - F0基频、F0变化范围
   - 语速、语速变化
   - 能量/音量、能量变化

B. 语音质量特征 (Voice Quality Features)
   - Jitter (基频周期扰动)
   - Shimmer (振幅扰动)
   - HNR (谐波噪声比)

C. 时间特征 (Temporal Features)
   - 停顿频率、停顿时长分布
   - 发声占比、平均发声段长度

D. 段落级特征 (Segment-level Features)
   - 按用户发言段落提取特征

依赖：
    pip install librosa numpy scipy parselmouth

用法：
    python audio_features.py <wav_file> [segments_json]
    python audio_features.py <wav_file> --global
"""

import json
import sys
import warnings
from pathlib import Path
from dataclasses import dataclass, asdict
from typing import List, Dict, Optional, Tuple

import numpy as np
import librosa
from scipy import signal

# 抑制librosa警告
warnings.filterwarnings('ignore', category=UserWarning)

# 尝试导入parselmouth（Praat Python接口）
try:
    import parselmouth
    from parselmouth.praat import call
    HAS_PARSELMOUTH = True
except ImportError:
    HAS_PARSELMOUTH = False
    print("警告: parselmouth未安装，Jitter/Shimmer/HNR将不可用", file=sys.stderr)


@dataclass
class AudioFeatures:
    """音频特征"""
    # 基本信息
    duration: float  # 总时长（秒）

    # 韵律特征
    f0_mean: float  # 平均基频（Hz）
    f0_std: float   # 基频标准差
    f0_range: float  # 基频范围（Hz）
    f0_min: float
    f0_max: float

    energy_mean: float  # 平均能量
    energy_std: float   # 能量标准差
    energy_range: float  # 能量范围

    speech_rate: float  # 语速（音节/秒估计）

    # 语音质量特征
    jitter_local: Optional[float]  # Jitter (%)
    shimmer_local: Optional[float]  # Shimmer (%)
    hnr: Optional[float]  # 谐波噪声比（dB）

    # 时间特征
    pause_count: int  # 停顿次数
    long_pause_count: int  # 长停顿次数（>1.5s）
    speech_ratio: float  # 发声占比
    avg_speech_segment: float  # 平均发声段长度


@dataclass
class SegmentFeatures:
    """段落级音频特征"""
    segment_id: int
    start: float
    end: float
    duration: float

    # 韵律特征
    f0_mean: float
    f0_std: float
    f0_range: float
    energy_mean: float
    energy_std: float
    speech_rate: float

    # 语音质量
    jitter: Optional[float]
    shimmer: Optional[float]
    hnr: Optional[float]

    # 时间特征
    pause_count: int
    pause_ratio: float  # 停顿占比


def extract_f0(y: np.ndarray, sr: int) -> Tuple[np.ndarray, np.ndarray]:
    """
    提取F0基频轮廓
    使用pyin算法（比yin更准确）
    """
    f0, voiced_flags, voiced_probs = librosa.pyin(
        y,
        fmin=librosa.note_to_hz('C2'),  # 约65Hz
        fmax=librosa.note_to_hz('C7'),  # 约2093Hz
        sr=sr
    )
    times = librosa.times_like(f0, sr=sr)
    return f0, times


def extract_energy(y: np.ndarray, sr: int, frame_length: int = 2048, hop_length: int = 512) -> Tuple[np.ndarray, np.ndarray]:
    """
    提取能量轮廓
    """
    rms = librosa.feature.rms(y=y, frame_length=frame_length, hop_length=hop_length)[0]
    times = librosa.times_like(rms, sr=sr, hop_length=hop_length)
    return rms, times


def detect_speech_segments(y: np.ndarray, sr: int,
                           frame_length: int = 2048,
                           hop_length: int = 512,
                           threshold_db: float = -40) -> List[Tuple[float, float]]:
    """
    检测语音片段（有声段）
    返回 [(start, end), ...] 列表（秒）
    """
    rms = librosa.feature.rms(y=y, frame_length=frame_length, hop_length=hop_length)[0]
    rms_db = librosa.amplitude_to_db(rms, ref=np.max)

    is_speech = rms_db > threshold_db

    segments = []
    in_speech = False
    start = 0

    for i, speech in enumerate(is_speech):
        time = i * hop_length / sr

        if speech and not in_speech:
            start = time
            in_speech = True
        elif not speech and in_speech:
            segments.append((start, time))
            in_speech = False

    if in_speech:
        segments.append((start, len(y) / sr))

    return segments


def estimate_speech_rate(y: np.ndarray, sr: int) -> float:
    """
    估计语速（音节/秒）
    使用onset检测作为音节边界的近似
    """
    # 使用onset强度作为音节检测的近似
    onset_env = librosa.onset.onset_strength(y=y, sr=sr)
    onset_frames = librosa.onset.onset_detect(onset_envelope=onset_env, sr=sr)

    duration = len(y) / sr
    if duration > 0:
        return len(onset_frames) / duration
    return 0.0


def extract_voice_quality_praat(y: np.ndarray, sr: int) -> Tuple[Optional[float], Optional[float], Optional[float]]:
    """
    使用Praat（通过parselmouth）提取语音质量特征
    返回 (jitter, shimmer, hnr)
    """
    if not HAS_PARSELMOUTH:
        return None, None, None

    try:
        # 创建Praat Sound对象
        sound = parselmouth.Sound(y, sr)

        # 提取Jitter
        point_process = call(sound, "To PointProcess (periodic, cc)", 75, 500)
        jitter = call(point_process, "Get jitter (local)", 0, 0, 0.0001, 0.02, 1.3) * 100  # 转为百分比

        # 提取Shimmer
        shimmer = call([sound, point_process], "Get shimmer (local)", 0, 0, 0.0001, 0.02, 1.3, 1.6) * 100  # 转为百分比

        # 提取HNR
        hnr = call(sound, "To Harmonicity (cc)", 0.01, 75, 0.1, 1.0)
        hnr_value = call(hnr, "Get mean", 0, 0)

        return jitter, shimmer, hnr_value
    except Exception as e:
        print(f"警告: Praat分析失败 - {e}", file=sys.stderr)
        return None, None, None


def analyze_audio(wav_path: str) -> AudioFeatures:
    """
    分析音频文件，提取全局特征
    """
    print(f"正在分析音频: {wav_path}", file=sys.stderr)

    # 加载音频
    y, sr = librosa.load(wav_path, sr=16000)
    duration = len(y) / sr

    # 提取F0
    f0, f0_times = extract_f0(y, sr)
    f0_voiced = f0[~np.isnan(f0)]

    if len(f0_voiced) > 0:
        f0_mean = float(np.mean(f0_voiced))
        f0_std = float(np.std(f0_voiced))
        f0_min = float(np.min(f0_voiced))
        f0_max = float(np.max(f0_voiced))
        f0_range = f0_max - f0_min
    else:
        f0_mean = f0_std = f0_range = f0_min = f0_max = 0.0

    # 提取能量
    energy, energy_times = extract_energy(y, sr)
    energy_mean = float(np.mean(energy))
    energy_std = float(np.std(energy))
    energy_range = float(np.max(energy) - np.min(energy))

    # 语速估计
    speech_rate = estimate_speech_rate(y, sr)

    # 语音质量
    jitter, shimmer, hnr = extract_voice_quality_praat(y, sr)

    # 语音片段检测
    speech_segments = detect_speech_segments(y, sr)

    # 停顿分析
    pause_count = 0
    long_pause_count = 0
    total_speech = 0

    for i, (start, end) in enumerate(speech_segments):
        total_speech += (end - start)
        if i > 0:
            prev_end = speech_segments[i-1][1]
            gap = start - prev_end
            if gap > 0.3:  # 最小停顿阈值
                pause_count += 1
                if gap > 1.5:  # 长停顿阈值
                    long_pause_count += 1

    speech_ratio = total_speech / duration if duration > 0 else 0
    avg_speech_segment = total_speech / len(speech_segments) if speech_segments else 0

    return AudioFeatures(
        duration=duration,
        f0_mean=f0_mean,
        f0_std=f0_std,
        f0_range=f0_range,
        f0_min=f0_min,
        f0_max=f0_max,
        energy_mean=energy_mean,
        energy_std=energy_std,
        energy_range=energy_range,
        speech_rate=speech_rate,
        jitter_local=jitter,
        shimmer_local=shimmer,
        hnr=hnr,
        pause_count=pause_count,
        long_pause_count=long_pause_count,
        speech_ratio=speech_ratio,
        avg_speech_segment=avg_speech_segment
    )


def analyze_segment(y_segment: np.ndarray, sr: int, segment_id: int,
                    start: float, end: float) -> SegmentFeatures:
    """
    分析单个段落的音频特征
    """
    duration = end - start

    # F0
    f0, _ = extract_f0(y_segment, sr)
    f0_voiced = f0[~np.isnan(f0)]

    if len(f0_voiced) > 0:
        f0_mean = float(np.mean(f0_voiced))
        f0_std = float(np.std(f0_voiced))
        f0_range = float(np.max(f0_voiced) - np.min(f0_voiced))
    else:
        f0_mean = f0_std = f0_range = 0.0

    # 能量
    energy, _ = extract_energy(y_segment, sr)
    energy_mean = float(np.mean(energy))
    energy_std = float(np.std(energy))

    # 语速
    speech_rate = estimate_speech_rate(y_segment, sr)

    # 语音质量
    jitter, shimmer, hnr = extract_voice_quality_praat(y_segment, sr)

    # 停顿
    speech_segments = detect_speech_segments(y_segment, sr)
    pause_count = max(0, len(speech_segments) - 1)

    total_speech = sum(end - start for start, end in speech_segments)
    pause_ratio = 1 - (total_speech / duration) if duration > 0 else 0

    return SegmentFeatures(
        segment_id=segment_id,
        start=start,
        end=end,
        duration=duration,
        f0_mean=f0_mean,
        f0_std=f0_std,
        f0_range=f0_range,
        energy_mean=energy_mean,
        energy_std=energy_std,
        speech_rate=speech_rate,
        jitter=jitter,
        shimmer=shimmer,
        hnr=hnr,
        pause_count=pause_count,
        pause_ratio=pause_ratio
    )


def analyze_segments(wav_path: str, segments: List[Dict]) -> List[SegmentFeatures]:
    """
    分析多个段落的音频特征
    """
    print(f"正在分析 {len(segments)} 个段落...", file=sys.stderr)

    # 加载完整音频
    y_full, sr = librosa.load(wav_path, sr=16000)
    duration = len(y_full) / sr

    results = []
    for seg in segments:
        start = seg['start']
        end = seg['end']

        # 边界检查
        if start < 0 or end > duration or start >= end:
            continue

        # 提取段落音频
        start_sample = int(start * sr)
        end_sample = int(end * sr)
        y_segment = y_full[start_sample:end_sample]

        # 分析
        features = analyze_segment(y_segment, sr, seg['id'], start, end)
        results.append(features)

    return results


def output_json(features: AudioFeatures, segments: List[SegmentFeatures] = None,
                output_file: str = None):
    """
    输出JSON格式
    """
    data = {
        'global': asdict(features),
        'segments': [asdict(s) for s in segments] if segments else []
    }

    if output_file:
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    else:
        print(json.dumps(data, ensure_ascii=False, indent=2))


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        print("\n示例:")
        print("  python audio_features.py meeting.wav")
        print("  python audio_features.py meeting.wav --global")
        print("  python audio_features.py meeting.wav segments.json")
        sys.exit(1)

    wav_path = sys.argv[1]

    # 检查文件
    if not Path(wav_path).exists():
        print(f"错误: 文件不存在 - {wav_path}", file=sys.stderr)
        sys.exit(1)

    # 全局分析
    global_features = analyze_audio(wav_path)

    # 段落分析
    segments = None
    if len(sys.argv) >= 3 and not sys.argv[2].startswith('--'):
        segments_json = sys.argv[2]
        with open(segments_json, 'r', encoding='utf-8') as f:
            data = json.load(f)
            segments = data.get('segments', [])
        segments = analyze_segments(wav_path, segments)

    # 输出
    output_file = None
    if '--output' in sys.argv:
        idx = sys.argv.index('--output')
        if idx + 1 < len(sys.argv):
            output_file = sys.argv[idx + 1]

    output_json(global_features, segments, output_file)


if __name__ == '__main__':
    main()
