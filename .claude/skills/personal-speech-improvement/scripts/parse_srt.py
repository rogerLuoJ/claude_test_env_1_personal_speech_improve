#!/usr/bin/env python3
"""
SRT字幕解析脚本

功能：
- 解析SRT格式字幕文件
- 提取时间戳、说话人、文本内容
- 按说话人筛选发言片段
- 合并连续发言为完整段落
- 输出JSON格式结构化数据

用法：
    python parse_srt.py <srt_file> [speaker_name]
    python parse_srt.py <srt_file> --list-speakers
"""

import re
import sys
import json
from dataclasses import dataclass, asdict
from typing import List, Dict, Optional
from pathlib import Path


@dataclass
class Subtitle:
    """单条字幕"""
    index: int
    start: float  # 秒
    end: float    # 秒
    speaker: str
    text: str
    type: str = "陈述"  # 陈述/提问/回应


@dataclass
class Segment:
    """合并后的发言段落"""
    id: int
    start: float
    end: float
    speaker: str
    text: str
    subtitle_count: int
    type: str
    keywords: List[str]


def parse_timestamp(ts: str) -> float:
    """
    解析SRT时间戳 '00:02:46,090' -> 秒数
    """
    match = re.match(r'(\d{2}):(\d{2}):(\d{2}),(\d{3})', ts)
    if not match:
        return 0.0
    h, m, s, ms = match.groups()
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000


def format_timestamp(seconds: float) -> str:
    """
    秒数 -> 'HH:MM:SS' 格式
    """
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def classify_utterance(text: str) -> str:
    """
    分类话语类型：陈述/提问/回应
    """
    text = text.strip()

    # 提问特征
    question_patterns = [
        r'\?$',  # 以问号结尾
        r'吗[？?]?$',
        r'呢[？?]?$',
        r'是不是',
        r'能不能',
        r'可不可以',
        r'怎么样',
        r'为什么',
        r'什么原因',
        r'如何',
    ]
    for pattern in question_patterns:
        if re.search(pattern, text):
            return "提问"

    # 回应特征（以"对"、"好"、"行"开头，或包含"回答"、"回应"）
    response_patterns = [
        r'^对[，。、]',
        r'^好的?[，。、]',
        r'^行[，。、]',
        r'^是[，。、]',
        r'^没问题',
        r'^这个(问题)?',
        r'我来(回答|解释)',
    ]
    for pattern in response_patterns:
        if re.search(pattern, text):
            return "回应"

    return "陈述"


def extract_keywords(text: str) -> List[str]:
    """
    提取关键词（用于后续融合分析）
    """
    keywords = []

    # 重点关键词
    important_patterns = [
        r'风险', r'关键', r'必须', r'重要', r'核心',
        r'紧急', r'严重', r'注意', r'确认', r'决策'
    ]

    # 技术术语模式
    tech_patterns = [
        r'[A-Z]{2,}-?\d*',  # ASIL-D, ISO 26262等
        r'\d+位',
        r'\d+ms',
        r'\d+%',
    ]

    for pattern in important_patterns + tech_patterns:
        matches = re.findall(pattern, text)
        keywords.extend(matches)

    return list(set(keywords))


def parse_srt(content: str) -> List[Subtitle]:
    """
    解析SRT内容为结构化数据
    """
    # SRT格式：序号 -> 时间戳 -> 文本 -> 空行
    pattern = r'(\d+)\n(\d{2}:\d{2}:\d{2},\d{3}) --> (\d{2}:\d{2}:\d{2},\d{3})\n(.+?)(?=\n\n|\Z)'
    matches = re.findall(pattern, content, re.DOTALL)

    subtitles = []
    for idx, start, end, text in matches:
        # 提取说话人（格式："说话人: 文本" 或 "姓名: 文本"）
        speaker_match = re.match(r'^([^:]+):\s*(.*)$', text.strip(), re.DOTALL)
        if speaker_match:
            speaker = speaker_match.group(1).strip()
            text_content = speaker_match.group(2).strip()
        else:
            speaker = "未知"
            text_content = text.strip()

        # 分类话语类型
        utterance_type = classify_utterance(text_content)

        subtitles.append(Subtitle(
            index=int(idx),
            start=parse_timestamp(start),
            end=parse_timestamp(end),
            speaker=speaker,
            text=text_content,
            type=utterance_type
        ))

    return subtitles


def merge_segments(subtitles: List[Subtitle], gap_threshold: float = 2.0) -> List[Segment]:
    """
    合并连续发言为完整段落

    gap_threshold: 超过此间隔（秒）则视为新段落
    """
    if not subtitles:
        return []

    segments = []
    current_segment = None
    segment_id = 0

    for sub in subtitles:
        if current_segment is None:
            # 开始新段落
            current_segment = {
                'start': sub.start,
                'end': sub.end,
                'speaker': sub.speaker,
                'texts': [sub.text],
                'subtitle_count': 1,
                'type': sub.type,
                'keywords': extract_keywords(sub.text)
            }
        elif (sub.speaker == current_segment['speaker'] and
              sub.start - current_segment['end'] <= gap_threshold):
            # 继续当前段落
            current_segment['end'] = sub.end
            current_segment['texts'].append(sub.text)
            current_segment['subtitle_count'] += 1
            current_segment['keywords'].extend(extract_keywords(sub.text))
        else:
            # 保存当前段落，开始新段落
            segments.append(Segment(
                id=segment_id,
                start=current_segment['start'],
                end=current_segment['end'],
                speaker=current_segment['speaker'],
                text=' '.join(current_segment['texts']),
                subtitle_count=current_segment['subtitle_count'],
                type=current_segment['type'],
                keywords=list(set(current_segment['keywords']))
            ))
            segment_id += 1
            current_segment = {
                'start': sub.start,
                'end': sub.end,
                'speaker': sub.speaker,
                'texts': [sub.text],
                'subtitle_count': 1,
                'type': sub.type,
                'keywords': extract_keywords(sub.text)
            }

    # 保存最后一个段落
    if current_segment:
        segments.append(Segment(
            id=segment_id,
            start=current_segment['start'],
            end=current_segment['end'],
            speaker=current_segment['speaker'],
            text=' '.join(current_segment['texts']),
            subtitle_count=current_segment['subtitle_count'],
            type=current_segment['type'],
            keywords=list(set(current_segment['keywords']))
        ))

    return segments


def filter_by_speaker(segments: List[Segment], speaker: str) -> List[Segment]:
    """
    按说话人筛选段落
    """
    return [s for s in segments if speaker in s.speaker or s.speaker in speaker]


def get_speaker_stats(segments: List[Segment]) -> Dict[str, dict]:
    """
    统计各说话人发言情况
    """
    stats = {}
    for seg in segments:
        if seg.speaker not in stats:
            stats[seg.speaker] = {
                'segment_count': 0,
                'total_duration': 0.0,
                'total_chars': 0,
                'types': {'陈述': 0, '提问': 0, '回应': 0}
            }
        stats[seg.speaker]['segment_count'] += 1
        stats[seg.speaker]['total_duration'] += seg.end - seg.start
        stats[seg.speaker]['total_chars'] += len(seg.text)
        stats[seg.speaker]['types'][seg.type] += 1

    return stats


def output_json(segments: List[Segment], output_file: str = None):
    """
    输出JSON格式
    """
    data = {
        'segments': [asdict(s) for s in segments],
        'stats': get_speaker_stats(segments)
    }

    if output_file:
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    else:
        print(json.dumps(data, ensure_ascii=False, indent=2))


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    srt_file = sys.argv[1]

    # 读取SRT文件
    with open(srt_file, 'r', encoding='utf-8') as f:
        content = f.read()

    # 解析字幕
    subtitles = parse_srt(content)

    # 合并段落
    segments = merge_segments(subtitles)

    # 列出说话人
    if '--list-speakers' in sys.argv:
        stats = get_speaker_stats(segments)
        print("发现的说话人：")
        for speaker, data in stats.items():
            duration = data['total_duration']
            print(f"  - {speaker}: {data['segment_count']}个段落, "
                  f"{int(duration//60)}分{int(duration%60)}秒, "
                  f"{data['total_chars']}字")
        sys.exit(0)

    # 按说话人筛选
    if len(sys.argv) >= 3 and not sys.argv[2].startswith('--'):
        speaker = sys.argv[2]
        segments = filter_by_speaker(segments, speaker)
        print(f"筛选说话人: {speaker}, 共{len(segments)}个段落", file=sys.stderr)

    # 输出JSON
    output_file = None
    if '--output' in sys.argv:
        idx = sys.argv.index('--output')
        if idx + 1 < len(sys.argv):
            output_file = sys.argv[idx + 1]

    output_json(segments, output_file)


if __name__ == '__main__':
    main()
