#!/usr/bin/env python3
"""
Markdown报告转HTML脚本

将report.md转换为精美的HTML报告，包含图表展示和方法论参考。

用法：
    python md_to_html.py <report_md> [output_html]
    python md_to_html.py report.md report.html
"""

import re
import sys
import json
import webbrowser
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Tuple


def parse_report(md_content: str) -> Dict:
    """
    解析report.md内容，提取结构化数据
    """
    data = {
        'basic_info': {},
        'short_term_scores': [],
        'long_term_scores': [],
        'short_term_total': 0,
        'long_term_total': 0,
        'overall_score': 0,
        'segments': [],
        'problems': [],
        'suggestions': {'short_term': [], 'mid_term': [], 'long_term': []},
        'appendix': {
            'speech_distribution': [],
            'audio_stats': [],
            'filler_words': []
        },
        'summary': []
    }

    lines = md_content.split('\n')

    # 解析基本信息
    in_basic_info = False
    for i, line in enumerate(lines):
        if '## 基本信息' in line:
            in_basic_info = True
            continue
        if in_basic_info and line.startswith('## '):
            in_basic_info = False
        if in_basic_info and '|' in line and not line.startswith('|--'):
            cells = [c.strip() for c in line.split('|') if c.strip()]
            if len(cells) >= 2:
                data['basic_info'][cells[0]] = cells[1]

    # 解析短期目标维度评分
    in_short_term = False
    for i, line in enumerate(lines):
        if '### 短期目标维度' in line:
            in_short_term = True
            continue
        if in_short_term and line.startswith('### '):
            in_short_term = False
        if in_short_term and '|' in line and not line.startswith('|--') and not line.startswith('| 维度'):
            cells = [c.strip() for c in line.split('|') if c.strip()]
            if len(cells) >= 3:
                try:
                    score = float(cells[1])
                    data['short_term_scores'].append({
                        'dimension': cells[0],
                        'score': score,
                        'description': cells[2] if len(cells) > 2 else ''
                    })
                except ValueError:
                    pass

    # 解析长期目标维度评分
    in_long_term = False
    for i, line in enumerate(lines):
        if '### 长期目标维度' in line:
            in_long_term = True
            continue
        if in_long_term and line.startswith('### '):
            in_long_term = False
        if in_long_term and '|' in line and not line.startswith('|--') and not line.startswith('| 维度'):
            cells = [c.strip() for c in line.split('|') if c.strip()]
            if len(cells) >= 3:
                try:
                    score = float(cells[1])
                    data['long_term_scores'].append({
                        'dimension': cells[0],
                        'score': score,
                        'description': cells[2] if len(cells) > 2 else ''
                    })
                except ValueError:
                    pass

    # 解析总分
    match = re.search(r'\*\*短期目标得分\*\*:\s*([\d.]+)/10', md_content)
    if match:
        data['short_term_total'] = float(match.group(1))

    match = re.search(r'\*\*长期目标得分\*\*:\s*([\d.]+)/10', md_content)
    if match:
        data['long_term_total'] = float(match.group(1))

    match = re.search(r'\*\*综合评分\*\*:\s*([\d.]+)/10', md_content)
    if match:
        data['overall_score'] = float(match.group(1))

    # 解析关键片段
    segment_pattern = re.compile(r'### 片段(\d+)：(.+?) \[(.+?)\]')
    current_segment = None

    for i, line in enumerate(lines):
        match = segment_pattern.match(line)
        if match:
            if current_segment:
                data['segments'].append(current_segment)
            current_segment = {
                'index': int(match.group(1)),
                'title': match.group(2),
                'time': match.group(3),
                'context': '',
                'behavior_audio': '',
                'behavior_text': '',
                'impact': '',
                'suggestion': ''
            }
        elif current_segment:
            if line.startswith('**情境**：'):
                current_segment['context'] = line.replace('**情境**：', '').strip()
            elif line.startswith('**行为**：'):
                pass
            elif line.startswith('- 音频：'):
                current_segment['behavior_audio'] = line.replace('- 音频：', '').strip()
            elif line.startswith('- 文本：'):
                current_segment['behavior_text'] = line.replace('- 文本：', '').strip()
            elif line.startswith('**影响**：'):
                current_segment['impact'] = line.replace('**影响**：', '').strip()
            elif line.startswith('**建议**：'):
                current_segment['suggestion'] = line.replace('**建议**：', '').strip()

    if current_segment:
        data['segments'].append(current_segment)

    # 解析问题诊断
    problem_pattern = re.compile(r'### 问题(\d+)：(.+?)（(.+?)）')
    current_problem = None

    for i, line in enumerate(lines):
        match = problem_pattern.match(line)
        if match:
            if current_problem:
                data['problems'].append(current_problem)
            current_problem = {
                'index': int(match.group(1)),
                'title': match.group(2),
                'severity': match.group(3),
                'details': []
            }
        elif current_problem and line.startswith('- '):
            current_problem['details'].append(line[2:].strip())

    if current_problem:
        data['problems'].append(current_problem)

    # 解析改进建议
    current_section = None
    current_suggestion = None

    for i, line in enumerate(lines):
        if '### 短期（下次汇报可改进）' in line:
            current_section = 'short_term'
        elif '### 中期（1-3个月提升）' in line:
            current_section = 'mid_term'
        elif '### 长期（职业发展）' in line:
            current_section = 'long_term'
        elif current_section and line.startswith('#### '):
            if current_suggestion:
                data['suggestions'][current_section].append(current_suggestion)
            current_suggestion = {
                'title': line[5:].strip(),
                'content': []
            }
        elif current_suggestion and line.strip() and not line.startswith('---'):
            current_suggestion['content'].append(line.strip())

    if current_suggestion and current_section:
        data['suggestions'][current_section].append(current_suggestion)

    # 解析附录数据
    # 发言时长分布
    in_speech_dist = False
    for i, line in enumerate(lines):
        if '### 发言时长分布' in line:
            in_speech_dist = True
            continue
        if in_speech_dist and line.startswith('### '):
            in_speech_dist = False
        if in_speech_dist and '|' in line and not line.startswith('|--') and not line.startswith('| 时间'):
            cells = [c.strip() for c in line.split('|') if c.strip()]
            if len(cells) >= 4:
                data['appendix']['speech_distribution'].append({
                    'period': cells[0],
                    'count': cells[1],
                    'total': cells[2],
                    'average': cells[3]
                })

    # 音频特征统计
    in_audio_stats = False
    for i, line in enumerate(lines):
        if '### 音频特征统计' in line:
            in_audio_stats = True
            continue
        if in_audio_stats and line.startswith('### '):
            in_audio_stats = False
        if in_audio_stats and '|' in line and not line.startswith('|--') and not line.startswith('| 特征'):
            cells = [c.strip() for c in line.split('|') if c.strip()]
            if len(cells) >= 3:
                data['appendix']['audio_stats'].append({
                    'feature': cells[0],
                    'value': cells[1],
                    'evaluation': cells[2]
                })

    # 填充词统计
    in_filler = False
    for i, line in enumerate(lines):
        if '### 完整填充词统计' in line:
            in_filler = True
            continue
        if in_filler and line.startswith('### '):
            in_filler = False
        if in_filler and '|' in line and not line.startswith('|--') and not line.startswith('| 填充词'):
            cells = [c.strip() for c in line.split('|') if c.strip()]
            if len(cells) >= 2:
                data['appendix']['filler_words'].append({
                    'word': cells[0],
                    'count': cells[1]
                })

    # 解析总结
    in_summary = False
    for i, line in enumerate(lines):
        if '## 总结' in line:
            in_summary = True
            continue
        if in_summary and line.startswith('## '):
            in_summary = False
        if in_summary and re.match(r'\d+\.', line.strip()):
            data['summary'].append(line.strip())

    return data


def generate_html(data: Dict) -> str:
    """
    生成精美的HTML报告
    """
    return f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>会议复盘分析报告</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        :root {{
            --primary-color: #1a365d;
            --secondary-color: #2c5282;
            --accent-color: #3182ce;
            --success-color: #38a169;
            --warning-color: #d69e2e;
            --danger-color: #e53e3e;
            --text-primary: #1a202c;
            --text-secondary: #4a5568;
            --text-muted: #718096;
            --bg-light: #f7fafc;
            --bg-white: #ffffff;
            --border-color: #e2e8f0;
            --shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06);
            --shadow-lg: 0 10px 15px -3px rgba(0, 0, 0, 0.1), 0 4px 6px -2px rgba(0, 0, 0, 0.05);
        }}

        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}

        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, "Noto Sans SC", sans-serif;
            line-height: 1.6;
            color: var(--text-primary);
            background: var(--bg-light);
        }}

        .container {{
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
        }}

        /* Header */
        .header {{
            background: linear-gradient(135deg, var(--primary-color) 0%, var(--secondary-color) 100%);
            color: white;
            padding: 40px;
            border-radius: 12px;
            margin-bottom: 30px;
            box-shadow: var(--shadow-lg);
        }}

        .header h1 {{
            font-size: 2rem;
            font-weight: 700;
            margin-bottom: 10px;
        }}

        .header .subtitle {{
            font-size: 1.1rem;
            opacity: 0.9;
        }}

        /* Cards */
        .card {{
            background: var(--bg-white);
            border-radius: 12px;
            box-shadow: var(--shadow);
            margin-bottom: 24px;
            overflow: hidden;
        }}

        .card-header {{
            background: var(--bg-light);
            padding: 16px 24px;
            border-bottom: 1px solid var(--border-color);
            display: flex;
            align-items: center;
            gap: 12px;
        }}

        .card-header h2 {{
            font-size: 1.25rem;
            font-weight: 600;
            color: var(--primary-color);
        }}

        .card-header .icon {{
            width: 24px;
            height: 24px;
            display: flex;
            align-items: center;
            justify-content: center;
        }}

        .card-body {{
            padding: 24px;
        }}

        /* Info Grid */
        .info-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 16px;
        }}

        .info-item {{
            padding: 16px;
            background: var(--bg-light);
            border-radius: 8px;
            border-left: 4px solid var(--accent-color);
        }}

        .info-item .label {{
            font-size: 0.875rem;
            color: var(--text-muted);
            margin-bottom: 4px;
        }}

        .info-item .value {{
            font-size: 1.125rem;
            font-weight: 600;
            color: var(--text-primary);
        }}

        /* Score Section */
        .score-overview {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
            gap: 24px;
            margin-bottom: 24px;
        }}

        .score-card {{
            background: var(--bg-white);
            border-radius: 12px;
            padding: 24px;
            box-shadow: var(--shadow);
            text-align: center;
        }}

        .score-card .score-title {{
            font-size: 1rem;
            color: var(--text-secondary);
            margin-bottom: 16px;
        }}

        .score-circle {{
            width: 120px;
            height: 120px;
            margin: 0 auto 16px;
            position: relative;
        }}

        .score-circle svg {{
            transform: rotate(-90deg);
        }}

        .score-circle .bg {{
            fill: none;
            stroke: var(--border-color);
            stroke-width: 8;
        }}

        .score-circle .progress {{
            fill: none;
            stroke-width: 8;
            stroke-linecap: round;
            transition: stroke-dashoffset 0.5s ease;
        }}

        .score-circle .score-value {{
            position: absolute;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            font-size: 1.75rem;
            font-weight: 700;
        }}

        .score-card.short-term .progress {{ stroke: var(--accent-color); }}
        .score-card.short-term .score-value {{ color: var(--accent-color); }}
        .score-card.long-term .progress {{ stroke: var(--success-color); }}
        .score-card.long-term .score-value {{ color: var(--success-color); }}
        .score-card.overall .progress {{ stroke: var(--primary-color); }}
        .score-card.overall .score-value {{ color: var(--primary-color); }}

        /* Dimension Tables */
        .dimension-table {{
            width: 100%;
            border-collapse: collapse;
        }}

        .dimension-table th,
        .dimension-table td {{
            padding: 12px 16px;
            text-align: left;
            border-bottom: 1px solid var(--border-color);
        }}

        .dimension-table th {{
            background: var(--bg-light);
            font-weight: 600;
            color: var(--text-secondary);
            font-size: 0.875rem;
        }}

        .dimension-table tr:last-child td {{
            border-bottom: none;
        }}

        .dimension-table tr:hover {{
            background: var(--bg-light);
        }}

        /* Progress Bar */
        .progress-bar {{
            display: flex;
            align-items: center;
            gap: 12px;
        }}

        .progress-bar .bar {{
            flex: 1;
            height: 8px;
            background: var(--border-color);
            border-radius: 4px;
            overflow: hidden;
        }}

        .progress-bar .fill {{
            height: 100%;
            border-radius: 4px;
            transition: width 0.5s ease;
        }}

        .progress-bar .score {{
            min-width: 40px;
            text-align: right;
            font-weight: 600;
        }}

        .fill.score-1-3 {{ background: var(--danger-color); }}
        .fill.score-4-5 {{ background: var(--warning-color); }}
        .fill.score-6-7 {{ background: var(--accent-color); }}
        .fill.score-8-10 {{ background: var(--success-color); }}

        /* Timeline */
        .timeline {{
            position: relative;
            padding-left: 30px;
        }}

        .timeline::before {{
            content: '';
            position: absolute;
            left: 8px;
            top: 0;
            bottom: 0;
            width: 2px;
            background: var(--border-color);
        }}

        .timeline-item {{
            position: relative;
            padding-bottom: 24px;
        }}

        .timeline-item:last-child {{
            padding-bottom: 0;
        }}

        .timeline-item::before {{
            content: '';
            position: absolute;
            left: -26px;
            top: 4px;
            width: 14px;
            height: 14px;
            border-radius: 50%;
            background: var(--accent-color);
            border: 3px solid var(--bg-white);
            box-shadow: var(--shadow);
        }}

        .timeline-item .time {{
            font-size: 0.875rem;
            color: var(--text-muted);
            margin-bottom: 4px;
        }}

        .timeline-item .title {{
            font-weight: 600;
            color: var(--text-primary);
            margin-bottom: 8px;
        }}

        .timeline-item .content {{
            font-size: 0.9375rem;
            color: var(--text-secondary);
        }}

        .timeline-item .content p {{
            margin-bottom: 4px;
        }}

        /* Problem Cards */
        .problem-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
            gap: 20px;
        }}

        .problem-card {{
            background: var(--bg-light);
            border-radius: 8px;
            padding: 20px;
            border-left: 4px solid var(--danger-color);
        }}

        .problem-card.severity-moderate {{
            border-left-color: var(--warning-color);
        }}

        .problem-card .severity {{
            display: inline-block;
            padding: 2px 8px;
            border-radius: 4px;
            font-size: 0.75rem;
            font-weight: 600;
            margin-bottom: 8px;
        }}

        .problem-card .severity.severe {{
            background: #fed7d7;
            color: var(--danger-color);
        }}

        .problem-card .severity.moderate {{
            background: #fefcbf;
            color: #b7791f;
        }}

        .problem-card h4 {{
            font-size: 1rem;
            margin-bottom: 12px;
            color: var(--text-primary);
        }}

        .problem-card ul {{
            list-style: none;
            font-size: 0.875rem;
            color: var(--text-secondary);
        }}

        .problem-card li {{
            padding: 4px 0;
            padding-left: 16px;
            position: relative;
        }}

        .problem-card li::before {{
            content: '•';
            position: absolute;
            left: 0;
            color: var(--accent-color);
        }}

        /* Suggestion Cards */
        .suggestion-section {{
            margin-bottom: 32px;
        }}

        .suggestion-section:last-child {{
            margin-bottom: 0;
        }}

        .suggestion-header {{
            display: flex;
            align-items: center;
            gap: 12px;
            margin-bottom: 16px;
            padding-bottom: 12px;
            border-bottom: 2px solid var(--border-color);
        }}

        .suggestion-header .badge {{
            padding: 4px 12px;
            border-radius: 20px;
            font-size: 0.875rem;
            font-weight: 600;
        }}

        .badge.short-term {{
            background: #bee3f8;
            color: var(--accent-color);
        }}

        .badge.mid-term {{
            background: #c6f6d5;
            color: var(--success-color);
        }}

        .badge.long-term {{
            background: #e9d8fd;
            color: #805ad5;
        }}

        .suggestion-list {{
            display: grid;
            gap: 16px;
        }}

        .suggestion-item {{
            background: var(--bg-light);
            border-radius: 8px;
            padding: 20px;
        }}

        .suggestion-item h4 {{
            font-size: 1rem;
            color: var(--text-primary);
            margin-bottom: 12px;
            display: flex;
            align-items: center;
            gap: 8px;
        }}

        .suggestion-item h4 .number {{
            width: 24px;
            height: 24px;
            background: var(--accent-color);
            color: white;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 0.875rem;
        }}

        .suggestion-item p {{
            font-size: 0.9375rem;
            color: var(--text-secondary);
            margin-bottom: 8px;
        }}

        .suggestion-item .time-investment {{
            display: inline-flex;
            align-items: center;
            gap: 6px;
            padding: 4px 12px;
            background: white;
            border-radius: 4px;
            font-size: 0.875rem;
            color: var(--text-muted);
        }}

        .checklist {{
            list-style: none;
            margin-top: 12px;
        }}

        .checklist li {{
            padding: 6px 0;
            padding-left: 24px;
            position: relative;
            font-size: 0.9375rem;
            color: var(--text-secondary);
        }}

        .checklist li::before {{
            content: '☐';
            position: absolute;
            left: 0;
            color: var(--accent-color);
        }}

        /* Charts */
        .chart-container {{
            margin: 20px 0;
            position: relative;
            height: 300px;
        }}

        .chart-row {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 24px;
        }}

        @media (max-width: 768px) {{
            .chart-row {{
                grid-template-columns: 1fr;
            }}
        }}

        /* Radar Chart */
        .radar-container {{
            height: 350px;
            position: relative;
        }}

        /* Appendix Tables */
        .appendix-table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 0.9375rem;
        }}

        .appendix-table th,
        .appendix-table td {{
            padding: 12px 16px;
            text-align: left;
            border: 1px solid var(--border-color);
        }}

        .appendix-table th {{
            background: var(--primary-color);
            color: white;
            font-weight: 600;
        }}

        .appendix-table tr:nth-child(even) {{
            background: var(--bg-light);
        }}

        /* Filler Words Chart */
        .filler-chart {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
            gap: 12px;
            margin-top: 16px;
        }}

        .filler-item {{
            text-align: center;
            padding: 16px;
            background: var(--bg-light);
            border-radius: 8px;
        }}

        .filler-item .word {{
            font-size: 1.25rem;
            font-weight: 600;
            color: var(--text-primary);
            margin-bottom: 4px;
        }}

        .filler-item .count {{
            font-size: 0.875rem;
            color: var(--text-muted);
        }}

        /* Summary Section */
        .summary-box {{
            background: linear-gradient(135deg, var(--bg-light) 0%, white 100%);
            border-radius: 12px;
            padding: 24px;
            border: 1px solid var(--border-color);
        }}

        .summary-box p {{
            font-size: 1rem;
            color: var(--text-secondary);
            margin-bottom: 16px;
        }}

        .summary-list {{
            list-style: none;
        }}

        .summary-list li {{
            padding: 8px 0;
            padding-left: 28px;
            position: relative;
            color: var(--text-primary);
        }}

        .summary-list li::before {{
            content: attr(data-number);
            position: absolute;
            left: 0;
            width: 20px;
            height: 20px;
            background: var(--accent-color);
            color: white;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 0.75rem;
            font-weight: 600;
        }}

        /* Methodology Section */
        .methodology-section {{
            background: linear-gradient(135deg, #f0f4f8 0%, #e2e8f0 100%);
            border-radius: 12px;
            padding: 24px;
            margin-top: 24px;
        }}

        .methodology-section h3 {{
            color: var(--primary-color);
            margin-bottom: 16px;
            font-size: 1.1rem;
        }}

        .methodology-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 16px;
        }}

        .methodology-card {{
            background: white;
            border-radius: 8px;
            padding: 16px;
            border-left: 3px solid var(--accent-color);
        }}

        .methodology-card h4 {{
            color: var(--primary-color);
            font-size: 0.95rem;
            margin-bottom: 8px;
        }}

        .methodology-card p {{
            font-size: 0.875rem;
            color: var(--text-secondary);
        }}

        .methodology-card .source {{
            font-size: 0.75rem;
            color: var(--text-muted);
            margin-top: 8px;
            font-style: italic;
        }}

        /* Print Styles */
        @media print {{
            body {{
                background: white;
            }}
            .container {{
                max-width: 100%;
            }}
            .card {{
                box-shadow: none;
                border: 1px solid var(--border-color);
            }}
        }}

        /* Responsive */
        @media (max-width: 768px) {{
            .header {{
                padding: 24px;
            }}
            .header h1 {{
                font-size: 1.5rem;
            }}
            .card-body {{
                padding: 16px;
            }}
            .info-grid {{
                grid-template-columns: 1fr;
            }}
            .score-overview {{
                grid-template-columns: 1fr;
            }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <!-- Header -->
        <header class="header">
            <h1>会议复盘分析报告</h1>
            <p class="subtitle">{data['basic_info'].get('会议主题', '会议分析')}</p>
        </header>

        <!-- Basic Info -->
        <div class="card">
            <div class="card-header">
                <span class="icon">📋</span>
                <h2>基本信息</h2>
            </div>
            <div class="card-body">
                <div class="info-grid">
                    {generate_info_items(data['basic_info'])}
                </div>
            </div>
        </div>

        <!-- Score Overview -->
        <div class="score-overview">
            <div class="score-card short-term">
                <div class="score-title">短期目标得分</div>
                <div class="score-circle">
                    <svg width="120" height="120">
                        <circle class="bg" cx="60" cy="60" r="52"></circle>
                        <circle class="progress" cx="60" cy="60" r="52"
                            stroke-dasharray="326.7"
                            stroke-dashoffset="{326.7 * (1 - data['short_term_total'] / 10):.1f}"></circle>
                    </svg>
                    <div class="score-value">{data['short_term_total']:.2f}</div>
                </div>
                <div style="font-size: 0.875rem; color: var(--text-muted);">影响汇报通过率</div>
            </div>
            <div class="score-card long-term">
                <div class="score-title">长期目标得分</div>
                <div class="score-circle">
                    <svg width="120" height="120">
                        <circle class="bg" cx="60" cy="60" r="52"></circle>
                        <circle class="progress" cx="60" cy="60" r="52"
                            stroke-dasharray="326.7"
                            stroke-dashoffset="{326.7 * (1 - data['long_term_total'] / 10):.1f}"></circle>
                    </svg>
                    <div class="score-value">{data['long_term_total']:.1f}</div>
                </div>
                <div style="font-size: 0.875rem; color: var(--text-muted);">影响表达能力</div>
            </div>
            <div class="score-card overall">
                <div class="score-title">综合评分</div>
                <div class="score-circle">
                    <svg width="120" height="120">
                        <circle class="bg" cx="60" cy="60" r="52"></circle>
                        <circle class="progress" cx="60" cy="60" r="52"
                            stroke-dasharray="326.7"
                            stroke-dashoffset="{326.7 * (1 - data['overall_score'] / 10):.1f}"></circle>
                    </svg>
                    <div class="score-value">{data['overall_score']:.1f}</div>
                </div>
                <div style="font-size: 0.875rem; color: var(--text-muted);">满分10分</div>
            </div>
        </div>

        <!-- Charts -->
        <div class="card">
            <div class="card-header">
                <span class="icon">📊</span>
                <h2>评分可视化</h2>
            </div>
            <div class="card-body">
                <div class="chart-row">
                    <div class="radar-container">
                        <canvas id="radarChart"></canvas>
                    </div>
                    <div class="chart-container">
                        <canvas id="barChart"></canvas>
                    </div>
                </div>
            </div>
        </div>

        <!-- Short-term Dimensions -->
        <div class="card">
            <div class="card-header">
                <span class="icon">🎯</span>
                <h2>短期目标维度评分</h2>
            </div>
            <div class="card-body">
                <table class="dimension-table">
                    <thead>
                        <tr>
                            <th>维度</th>
                            <th>评分</th>
                            <th>进度</th>
                            <th>说明</th>
                        </tr>
                    </thead>
                    <tbody>
                        {generate_dimension_rows(data['short_term_scores'])}
                    </tbody>
                </table>
            </div>
        </div>

        <!-- Long-term Dimensions -->
        <div class="card">
            <div class="card-header">
                <span class="icon">📈</span>
                <h2>长期目标维度评分</h2>
            </div>
            <div class="card-body">
                <table class="dimension-table">
                    <thead>
                        <tr>
                            <th>维度</th>
                            <th>评分</th>
                            <th>进度</th>
                            <th>说明</th>
                        </tr>
                    </thead>
                    <tbody>
                        {generate_dimension_rows(data['long_term_scores'])}
                    </tbody>
                </table>
            </div>
        </div>

        <!-- Key Segments -->
        <div class="card">
            <div class="card-header">
                <span class="icon">🎬</span>
                <h2>关键片段分析</h2>
            </div>
            <div class="card-body">
                <div class="timeline">
                    {generate_timeline_items(data['segments'])}
                </div>
            </div>
        </div>

        <!-- Problem Diagnosis -->
        <div class="card">
            <div class="card-header">
                <span class="icon">🔍</span>
                <h2>问题诊断</h2>
            </div>
            <div class="card-body">
                <div class="problem-grid">
                    {generate_problem_cards(data['problems'])}
                </div>
            </div>
        </div>

        <!-- Improvement Suggestions -->
        <div class="card">
            <div class="card-header">
                <span class="icon">💡</span>
                <h2>改进建议</h2>
            </div>
            <div class="card-body">
                {generate_suggestion_sections(data['suggestions'])}
            </div>
        </div>

        <!-- Appendix -->
        <div class="card">
            <div class="card-header">
                <span class="icon">📊</span>
                <h2>附录数据</h2>
            </div>
            <div class="card-body">
                <h3 style="margin-bottom: 16px; color: var(--primary-color);">音频特征统计</h3>
                <table class="appendix-table">
                    <thead>
                        <tr>
                            <th>特征</th>
                            <th>数值</th>
                            <th>评价</th>
                        </tr>
                    </thead>
                    <tbody>
                        {generate_audio_stats_rows(data['appendix']['audio_stats'])}
                    </tbody>
                </table>

                <h3 style="margin: 24px 0 16px; color: var(--primary-color);">填充词统计</h3>
                <div class="filler-chart">
                    {generate_filler_items(data['appendix']['filler_words'])}
                </div>
            </div>
        </div>

        <!-- Methodology Reference -->
        <div class="card">
            <div class="card-header">
                <span class="icon">📚</span>
                <h2>分析方法论参考</h2>
            </div>
            <div class="card-body">
                <div class="methodology-section">
                    <h3>本报告基于以下专业方法论</h3>
                    <div class="methodology-grid">
                        <div class="methodology-card">
                            <h4>SBI反馈框架</h4>
                            <p>情境-行为-影响模型，确保反馈具体、客观、建设性。由Center for Creative Leadership提出。</p>
                            <div class="source">来源: Center for Creative Leadership</div>
                        </div>
                        <div class="methodology-card">
                            <h4>金字塔原理</h4>
                            <p>结论先行、以上统下、归类分组、逻辑递进。用于评估汇报的逻辑结构清晰度。</p>
                            <div class="source">来源: Barbara Minto, McKinsey & Company</div>
                        </div>
                        <div class="methodology-card">
                            <h4>Toulmin论证模型</h4>
                            <p>主张-数据-保证-支撑-反驳-限定六要素模型，用于评估论证质量。</p>
                            <div class="source">来源: Stephen Toulmin</div>
                        </div>
                        <div class="methodology-card">
                            <h4>ELM精细加工模型</h4>
                            <p>中心路径与外周路径双路径说服模型，用于评估听众适配策略。</p>
                            <div class="source">来源: Petty & Cacioppo</div>
                        </div>
                        <div class="methodology-card">
                            <h4>音频特征分析</h4>
                            <p>基于librosa和parselmouth提取F0基频、语速、能量、Jitter、Shimmer等声学特征。</p>
                            <div class="source">来源: 语音信号处理领域标准方法</div>
                        </div>
                        <div class="methodology-card">
                            <h4>时间戳对齐融合</h4>
                            <p>将音频特征与文本内容按时间戳对齐，实现多模态综合诊断。</p>
                            <div class="source">来源: 多模态分析方法</div>
                        </div>
                    </div>
                </div>
            </div>
        </div>

        <!-- Summary -->
        <div class="card">
            <div class="card-header">
                <span class="icon">📝</span>
                <h2>总结</h2>
            </div>
            <div class="card-body">
                <div class="summary-box">
                    <p>本次汇报分析基于音频特征和文本内容的融合诊断，主要发现如下：</p>
                    <ul class="summary-list">
                        {generate_summary_items(data['summary'])}
                    </ul>
                    <p style="margin-top: 16px; padding-top: 16px; border-top: 1px solid var(--border-color);">
                        建议按照<strong>短期→中期→长期</strong>的顺序逐步改进，重点关注评分较低的维度。
                    </p>
                </div>
            </div>
        </div>

        <!-- Footer -->
        <footer style="text-align: center; padding: 24px; color: var(--text-muted); font-size: 0.875rem;">
            <p>会议复盘分析报告 · 生成时间：{datetime.now().strftime('%Y年%m月%d日')}</p>
            <p style="margin-top: 8px;">本报告由Claude Code自动生成，分析方法基于专业方法论</p>
        </footer>
    </div>

    <script>
        // Radar Chart
        const radarCtx = document.getElementById('radarChart').getContext('2d');
        new Chart(radarCtx, {{
            type: 'radar',
            data: {{
                labels: {json.dumps([s['dimension'] for s in data['short_term_scores'] + data['long_term_scores']])},
                datasets: [{{
                    label: '评分',
                    data: {json.dumps([s['score'] for s in data['short_term_scores'] + data['long_term_scores']])},
                    backgroundColor: 'rgba(49, 130, 206, 0.2)',
                    borderColor: 'rgba(49, 130, 206, 1)',
                    borderWidth: 2,
                    pointBackgroundColor: 'rgba(49, 130, 206, 1)',
                    pointBorderColor: '#fff',
                    pointHoverBackgroundColor: '#fff',
                    pointHoverBorderColor: 'rgba(49, 130, 206, 1)'
                }}]
            }},
            options: {{
                responsive: true,
                maintainAspectRatio: false,
                scales: {{
                    r: {{
                        beginAtZero: true,
                        max: 10,
                        ticks: {{
                            stepSize: 2
                        }},
                        pointLabels: {{
                            font: {{
                                size: 11
                            }}
                        }}
                    }}
                }},
                plugins: {{
                    legend: {{
                        display: false
                    }}
                }}
            }}
        }});

        // Bar Chart
        const barCtx = document.getElementById('barChart').getContext('2d');
        new Chart(barCtx, {{
            type: 'bar',
            data: {{
                labels: {json.dumps([s['dimension'] for s in data['short_term_scores'] + data['long_term_scores']])},
                datasets: [{{
                    label: '评分',
                    data: {json.dumps([s['score'] for s in data['short_term_scores'] + data['long_term_scores']])},
                    backgroundColor: {json.dumps([get_score_color(s['score']) for s in data['short_term_scores'] + data['long_term_scores']])},
                    borderColor: {json.dumps([get_score_border_color(s['score']) for s in data['short_term_scores'] + data['long_term_scores']])},
                    borderWidth: 1
                }}]
            }},
            options: {{
                responsive: true,
                maintainAspectRatio: false,
                scales: {{
                    y: {{
                        beginAtZero: true,
                        max: 10
                    }}
                }},
                plugins: {{
                    legend: {{
                        display: false
                    }}
                }}
            }}
        }});

        function get_score_color(score) {{
            if (score >= 8) return 'rgba(56, 161, 105, 0.6)';
            if (score >= 6) return 'rgba(49, 130, 206, 0.6)';
            if (score >= 4) return 'rgba(214, 158, 46, 0.6)';
            return 'rgba(229, 62, 62, 0.6)';
        }}

        function get_score_border_color(score) {{
            if (score >= 8) return 'rgba(56, 161, 105, 1)';
            if (score >= 6) return 'rgba(49, 130, 206, 1)';
            if (score >= 4) return 'rgba(214, 158, 46, 1)';
            return 'rgba(229, 62, 62, 1)';
        }}
    </script>
</body>
</html>'''


def get_score_color(score: float) -> str:
    """获取评分对应的颜色"""
    if score >= 8:
        return 'rgba(56, 161, 105, 0.6)'
    elif score >= 6:
        return 'rgba(49, 130, 206, 0.6)'
    elif score >= 4:
        return 'rgba(214, 158, 46, 0.6)'
    else:
        return 'rgba(229, 62, 62, 0.6)'


def get_score_border_color(score: float) -> str:
    """获取评分对应的边框颜色"""
    if score >= 8:
        return 'rgba(56, 161, 105, 1)'
    elif score >= 6:
        return 'rgba(49, 130, 206, 1)'
    elif score >= 4:
        return 'rgba(214, 158, 46, 1)'
    else:
        return 'rgba(229, 62, 62, 1)'


def get_score_class(score: float) -> str:
    """获取评分对应的CSS类"""
    if score <= 3:
        return 'score-1-3'
    elif score <= 5:
        return 'score-4-5'
    elif score <= 7:
        return 'score-6-7'
    else:
        return 'score-8-10'


def generate_info_items(basic_info: Dict) -> str:
    """生成基本信息项"""
    items = []
    for label, value in basic_info.items():
        items.append(f'''<div class="info-item">
            <div class="label">{label}</div>
            <div class="value">{value}</div>
        </div>''')
    return '\n'.join(items)


def generate_dimension_rows(scores: List[Dict]) -> str:
    """生成维度评分行"""
    rows = []
    for s in scores:
        score = s['score']
        score_class = get_score_class(score)
        rows.append(f'''<tr>
            <td><strong>{s['dimension']}</strong></td>
            <td>{score}</td>
            <td>
                <div class="progress-bar">
                    <div class="bar">
                        <div class="fill {score_class}" style="width: {score * 10}%"></div>
                    </div>
                    <span class="score">{score:.0f}/10</span>
                </div>
            </td>
            <td>{s['description']}</td>
        </tr>''')
    return '\n'.join(rows)


def generate_timeline_items(segments: List[Dict]) -> str:
    """生成时间线项"""
    items = []
    for seg in segments:
        items.append(f'''<div class="timeline-item">
            <div class="time">片段{seg['index']} · {seg['time']}</div>
            <div class="title">{seg['title']}</div>
            <div class="content">
                <p><strong>情境：</strong>{seg['context']}</p>
                <p><strong>行为：</strong>{seg['behavior_audio']}，{seg['behavior_text']}</p>
                <p><strong>建议：</strong>{seg['suggestion']}</p>
            </div>
        </div>''')
    return '\n'.join(items)


def generate_problem_cards(problems: List[Dict]) -> str:
    """生成问题卡片"""
    cards = []
    for p in problems:
        severity_class = '' if p['severity'] == '严重' else 'severity-moderate'
        severity_badge = 'severe' if p['severity'] == '严重' else 'moderate'
        details = '\n'.join([f'<li>{d}</li>' for d in p['details']])
        cards.append(f'''<div class="problem-card {severity_class}">
            <span class="severity {severity_badge}">{p['severity']}</span>
            <h4>{p['title']}</h4>
            <ul>{details}</ul>
        </div>''')
    return '\n'.join(cards)


def generate_suggestion_sections(suggestions: Dict) -> str:
    """生成建议部分"""
    sections = []

    # 短期
    if suggestions['short_term']:
        items = []
        for i, s in enumerate(suggestions['short_term'], 1):
            content = '<br>'.join(s['content'][:3])  # 限制内容长度
            items.append(f'''<div class="suggestion-item">
                <h4><span class="number">{i}</span>{s['title']}</h4>
                <p>{content}</p>
            </div>''')
        sections.append(f'''<div class="suggestion-section">
            <div class="suggestion-header">
                <span class="badge short-term">短期</span>
                <span>下次汇报可改进</span>
            </div>
            <div class="suggestion-list">
                {''.join(items)}
            </div>
        </div>''')

    # 中期
    if suggestions['mid_term']:
        items = []
        for i, s in enumerate(suggestions['mid_term'], 1):
            content = '<br>'.join(s['content'][:3])
            items.append(f'''<div class="suggestion-item">
                <h4><span class="number">{i}</span>{s['title']}</h4>
                <p>{content}</p>
            </div>''')
        sections.append(f'''<div class="suggestion-section">
            <div class="suggestion-header">
                <span class="badge mid-term">中期</span>
                <span>1-3个月提升</span>
            </div>
            <div class="suggestion-list">
                {''.join(items)}
            </div>
        </div>''')

    # 长期
    if suggestions['long_term']:
        items = []
        for i, s in enumerate(suggestions['long_term'], 1):
            content = '<br>'.join(s['content'][:3])
            items.append(f'''<div class="suggestion-item">
                <h4><span class="number">{i}</span>{s['title']}</h4>
                <p>{content}</p>
            </div>''')
        sections.append(f'''<div class="suggestion-section">
            <div class="suggestion-header">
                <span class="badge long-term">长期</span>
                <span>职业发展</span>
            </div>
            <div class="suggestion-list">
                {''.join(items)}
            </div>
        </div>''')

    return '\n'.join(sections)


def generate_audio_stats_rows(stats: List[Dict]) -> str:
    """生成音频统计行"""
    rows = []
    for s in stats:
        rows.append(f'''<tr>
            <td>{s['feature']}</td>
            <td>{s['value']}</td>
            <td>{s['evaluation']}</td>
        </tr>''')
    return '\n'.join(rows)


def generate_filler_items(filler_words: List[Dict]) -> str:
    """生成填充词项"""
    items = []
    for f in filler_words:
        items.append(f'''<div class="filler-item">
            <div class="word">{f['word']}</div>
            <div class="count">{f['count']}</div>
        </div>''')
    return '\n'.join(items)


def generate_summary_items(summary: List[str]) -> str:
    """生成总结项"""
    items = []
    for i, s in enumerate(summary, 1):
        items.append(f'<li data-number="{i}">{s}</li>')
    return '\n'.join(items)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        print("\n示例:")
        print("  python md_to_html.py report.md")
        print("  python md_to_html.py report.md report.html")
        sys.exit(1)

    md_file = sys.argv[1]

    # 确定输出文件
    if len(sys.argv) >= 3:
        html_file = sys.argv[2]
    else:
        html_file = Path(md_file).with_suffix('.html')

    # 读取Markdown文件
    with open(md_file, 'r', encoding='utf-8') as f:
        md_content = f.read()

    # 解析报告
    data = parse_report(md_content)

    # 生成HTML
    html_content = generate_html(data)

    # 写入HTML文件
    with open(html_file, 'w', encoding='utf-8') as f:
        f.write(html_content)

    print(f"HTML报告已生成: {html_file}")

    # 自动打开浏览器
    webbrowser.open(f'file://{Path(html_file).absolute()}')


if __name__ == '__main__':
    main()
