#!/usr/bin/env python3
"""
音频文本融合分析脚本

基于时间戳对齐，融合音频特征与文本内容进行综合诊断。

融合分析场景：
1. 重点内容无强调 - 文本含关键词但音频无变化
2. 准备不足段落 - 技术细节段落语速异常/Jitter升高
3. 压力响应 - 被提问时语速/能量变化
4. 自信缺失 - 结论段能量低/F0下降结尾
5. 术语未解释+语速快 - 非技术听众难以跟上
6. 结论模糊+声音弱 - 决策者不确定下一步
7. 风险回避+紧张信号 - 可能隐瞒风险
8. 单调表达 - 内容丰富但F0变化小
9. 填充词掩盖 - 文本无但音频有

用法：
    python fusion_analysis.py <segments_json> <audio_features_json> <text_analysis_json> [output_json]
"""

import json
import sys
import statistics
from pathlib import Path
from dataclasses import dataclass, asdict
from typing import List, Dict, Optional, Tuple


@dataclass
class Diagnosis:
    """诊断结果"""
    time: float  # 时间点（秒）
    time_str: str  # 时间字符串 (HH:MM:SS)
    type: str  # 诊断类型
    severity: str  # 严重程度: high/medium/low
    evidence_audio: str  # 音频证据
    evidence_text: str  # 文本证据
    impact: str  # 影响
    suggestion: str  # 建议


@dataclass
class FusionResult:
    """融合分析结果"""
    diagnoses: List[Diagnosis]
    baseline_metrics: Dict  # 基准指标
    summary: Dict  # 汇总统计


# ============== 关键词定义 ==============

IMPORTANT_KEYWORDS = {
    '风险', '关键', '必须', '重要', '核心', '紧急',
    '严重', '注意', '确认', '决策', '建议', '结论'
}

TECHNICAL_TERMS = {
    'ASIL', 'ISO', 'AUTOSAR', 'BSW', 'ASW', 'RTE',
    'CAN', 'LIN', 'FlexRay', 'Pyro', 'SSM', 'WDT',
    'MCU', 'ADC', 'PWM', 'ISR', 'DMA', 'EEPROM'
}

CONCLUSION_KEYWORDS = {
    '结论', '总结', '建议', '决定', '所以', '因此'
}

RISK_KEYWORDS = {
    '风险', '问题', '隐患', '局限', '不足', '可能的问题'
}


# ============== 辅助函数 ==============

def format_time(seconds: float) -> str:
    """秒数转HH:MM:SS格式"""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def has_keywords(text: str, keywords: set) -> List[str]:
    """检查文本是否包含关键词"""
    found = []
    for kw in keywords:
        if kw in text:
            found.append(kw)
    return found


def calculate_baseline(audio_features: Dict) -> Dict:
    """
    计算基准指标
    用于判断异常段落
    """
    segments = audio_features.get('segments', [])

    if not segments:
        return {
            'speech_rate': 3.0,
            'f0_range': 30.0,
            'energy_mean': 0.02,
            'jitter': 1.0,
            'pause_ratio': 0.2
        }

    # 计算各指标的中位数作为基准
    speech_rates = [s['speech_rate'] for s in segments if s['speech_rate'] > 0]
    f0_ranges = [s['f0_range'] for s in segments if s['f0_range'] > 0]
    energy_means = [s['energy_mean'] for s in segments if s['energy_mean'] > 0]
    jitters = [s['jitter'] for s in segments if s.get('jitter') is not None]
    pause_ratios = [s['pause_ratio'] for s in segments]

    return {
        'speech_rate': statistics.median(speech_rates) if speech_rates else 3.0,
        'f0_range': statistics.median(f0_ranges) if f0_ranges else 30.0,
        'energy_mean': statistics.median(energy_means) if energy_means else 0.02,
        'jitter': statistics.median(jitters) if jitters else 1.0,
        'pause_ratio': statistics.median(pause_ratios) if pause_ratios else 0.2
    }


# ============== 诊断函数 ==============

def diagnose_no_emphasis(seg: Dict, af: Dict, baseline: Dict) -> Optional[Diagnosis]:
    """
    诊断：重点内容无强调
    文本含关键词但音频F0/能量无变化
    """
    keywords = has_keywords(seg['text'], IMPORTANT_KEYWORDS)
    if not keywords:
        return None

    # 检查音频特征
    f0_range = af.get('f0_range', 0)
    energy_std = af.get('energy_std', 0)

    # 如果F0变化低于基准（放宽条件）
    if f0_range < baseline['f0_range'] * 0.8:
        return Diagnosis(
            time=seg['start'],
            time_str=format_time(seg['start']),
            type='重点内容无强调',
            severity='medium',
            evidence_audio=f"F0变化{f0_range:.1f}Hz(基准{baseline['f0_range']:.1f}Hz)",
            evidence_text=f"文本含关键词: {', '.join(keywords[:3])}",
            impact='听众可能忽略关键信息，影响决策质量',
            suggestion='在关键词处提高音调或音量，或稍作停顿后重述'
        )
    return None


def diagnose_unprepared(seg: Dict, af: Dict, baseline: Dict) -> Optional[Diagnosis]:
    """
    诊断：准备不足
    技术细节段落语速异常快/Jitter升高
    """
    # 检查是否是技术方案段落
    if seg.get('type') not in ['技术方案', '数据展示']:
        return None

    speech_rate = af.get('speech_rate', 0)
    jitter = af.get('jitter')

    issues = []

    # 语速过快
    if speech_rate > baseline['speech_rate'] * 1.3:
        issues.append(f"语速{speech_rate:.1f}音节/秒(基准{baseline['speech_rate']:.1f})")

    # Jitter升高
    if jitter and jitter > baseline['jitter'] * 1.5:
        issues.append(f"Jitter {jitter:.2f}%(基准{baseline['jitter']:.2f}%)")

    if issues:
        return Diagnosis(
            time=seg['start'],
            time_str=format_time(seg['start']),
            type='准备不足',
            severity='medium',
            evidence_audio=', '.join(issues),
            evidence_text=f"技术细节段落，长度{len(seg['text'])}字",
            impact='信息传递效率低，显得不专业，降低听众信任度',
            suggestion='提前准备技术细节的标准化表述，制作数据卡片'
        )
    return None


def diagnose_stress_response(seg: Dict, af: Dict, baseline: Dict,
                             prev_seg: Dict = None) -> Optional[Diagnosis]:
    """
    诊断：压力响应
    被提问后的回应语速/能量变化
    """
    # 检查是否是回应段落
    if seg.get('type') != '回应质疑':
        return None

    speech_rate = af.get('speech_rate', 0)
    pause_ratio = af.get('pause_ratio', 0)

    issues = []

    # 语速骤变
    if speech_rate > baseline['speech_rate'] * 1.4:
        issues.append(f"语速骤增至{speech_rate:.1f}音节/秒")
    elif speech_rate < baseline['speech_rate'] * 0.6:
        issues.append(f"语速骤降至{speech_rate:.1f}音节/秒")

    # 停顿过多
    if pause_ratio > baseline['pause_ratio'] * 1.5:
        issues.append(f"停顿占比{pause_ratio*100:.1f}%")

    if issues:
        return Diagnosis(
            time=seg['start'],
            time_str=format_time(seg['start']),
            type='压力响应',
            severity='medium',
            evidence_audio=', '.join(issues),
            evidence_text="回应质疑段落",
            impact='应对压力能力不足，影响方案说服力',
            suggestion='提前预判可能的问题，准备标准回答模板'
        )
    return None


def diagnose_low_confidence(seg: Dict, af: Dict, baseline: Dict) -> Optional[Diagnosis]:
    """
    诊断：自信缺失
    结论段能量低/F0下降结尾
    """
    # 检查是否是结论段落
    if seg.get('type') not in ['结论陈述', '行动号召']:
        return None

    energy_mean = af.get('energy_mean', 0)
    f0_mean = af.get('f0_mean', 0)

    issues = []

    # 能量低
    if energy_mean < baseline['energy_mean'] * 0.7:
        issues.append(f"能量低于基准{(1-energy_mean/baseline['energy_mean'])*100:.0f}%")

    # F0偏低（可能结尾降调）
    if f0_mean < baseline['f0_range'] * 0.5 and baseline['f0_range'] > 0:
        issues.append(f"音调偏低，可能结尾降调")

    if issues:
        return Diagnosis(
            time=seg['start'],
            time_str=format_time(seg['start']),
            type='自信缺失',
            severity='medium',
            evidence_audio=', '.join(issues),
            evidence_text=f"结论段落: {seg['text'][:50]}...",
            impact='缺乏自信，影响决策者信心',
            suggestion='用坚定语气陈述结论，避免结尾降调'
        )
    return None


def diagnose_jargon_fast(seg: Dict, af: Dict, baseline: Dict,
                         text_analysis: Dict) -> Optional[Diagnosis]:
    """
    诊断：术语未解释+语速快
    非技术听众难以跟上
    """
    # 检查文本分析中的听众适配问题
    audience = text_analysis.get('audience_adaptation', {})
    if audience.get('non_technical_clarity') != 'needs_improvement':
        return None

    # 检查是否术语密集
    jargon_count = seg.get('keywords', [])
    if len(jargon_count) < 2:
        return None

    speech_rate = af.get('speech_rate', 0)

    if speech_rate > baseline['speech_rate'] * 1.2:
        return Diagnosis(
            time=seg['start'],
            time_str=format_time(seg['start']),
            type='术语未解释+语速快',
            severity='high',
            evidence_audio=f"语速{speech_rate:.1f}音节/秒(基准{baseline['speech_rate']:.1f})",
            evidence_text=f"段落含{len(jargon_count)}个专业术语",
            impact='非技术背景听众难以理解，影响汇报通过率',
            suggestion='为专业术语添加通俗解释，或放慢语速'
        )
    return None


def diagnose_weak_conclusion(seg: Dict, af: Dict, baseline: Dict,
                             text_analysis: Dict) -> Optional[Diagnosis]:
    """
    诊断：结论模糊+声音弱
    决策者不确定下一步
    """
    # 检查决策支持分析
    decision = text_analysis.get('decision_support', {})
    if decision.get('action_items_clear'):
        return None

    # 检查是否结论段落
    if seg.get('type') not in ['结论陈述', '行动号召']:
        return None

    energy_mean = af.get('energy_mean', 0)

    if energy_mean < baseline['energy_mean'] * 0.8:
        return Diagnosis(
            time=seg['start'],
            time_str=format_time(seg['start']),
            type='结论模糊+声音弱',
            severity='high',
            evidence_audio=f"能量低于基准{(1-energy_mean/baseline['energy_mean'])*100:.0f}%",
            evidence_text="结论段落缺少明确行动项",
            impact='决策者不确定下一步行动，影响决策效率',
            suggestion='明确列出行动项、责任人、时间节点，用坚定语气陈述'
        )
    return None


def diagnose_risk_avoidance(seg: Dict, af: Dict, baseline: Dict,
                            text_analysis: Dict) -> Optional[Diagnosis]:
    """
    诊断：风险回避+紧张信号
    可能隐瞒风险
    """
    # 检查是否有风险说明
    argument = text_analysis.get('argument', {})
    if argument.get('risk_acknowledged'):
        return None

    # 检查是否提到风险相关内容
    risk_keywords = has_keywords(seg['text'], RISK_KEYWORDS)
    if not risk_keywords:
        return None

    jitter = af.get('jitter')
    pause_ratio = af.get('pause_ratio', 0)

    issues = []

    if jitter and jitter > baseline['jitter'] * 1.5:
        issues.append(f"Jitter升高至{jitter:.2f}%")

    if pause_ratio > baseline['pause_ratio'] * 1.5:
        issues.append(f"停顿异常({pause_ratio*100:.1f}%)")

    if issues:
        return Diagnosis(
            time=seg['start'],
            time_str=format_time(seg['start']),
            type='风险回避+紧张信号',
            severity='high',
            evidence_audio=', '.join(issues),
            evidence_text=f"提及{', '.join(risk_keywords)}但整体缺少风险说明",
            impact='可能隐瞒风险，长期影响信任度',
            suggestion='主动说明方案局限和应对预案，增加可信度'
        )
    return None


def diagnose_monotone(seg: Dict, af: Dict, baseline: Dict) -> Optional[Diagnosis]:
    """
    诊断：单调表达
    内容丰富但F0变化小
    """
    # 检查段落长度（太短的不判断）
    if seg.get('subtitle_count', 1) < 2:
        return None

    f0_range = af.get('f0_range', 0)

    # 放宽条件：F0变化低于基准的80%
    if f0_range < baseline['f0_range'] * 0.8:
        return Diagnosis(
            time=seg['start'],
            time_str=format_time(seg['start']),
            type='单调表达',
            severity='low',
            evidence_audio=f"F0变化{f0_range:.1f}Hz(基准{baseline['f0_range']:.1f}Hz)",
            evidence_text=f"段落长度{len(seg['text'])}字",
            impact='表达单调，听众易疲劳，信息传递效率低',
            suggestion='在关键词处变化音调，增加表达力'
        )
    return None


def diagnose_fast_speech(seg: Dict, af: Dict, baseline: Dict) -> Optional[Diagnosis]:
    """
    诊断：语速过快
    语速明显超过基准
    """
    speech_rate = af.get('speech_rate', 0)

    if speech_rate > baseline['speech_rate'] * 1.3:
        return Diagnosis(
            time=seg['start'],
            time_str=format_time(seg['start']),
            type='语速过快',
            severity='low',
            evidence_audio=f"语速{speech_rate:.1f}音节/秒(基准{baseline['speech_rate']:.1f})",
            evidence_text=f"段落类型: {seg.get('type', '未知')}",
            impact='听众难以跟上，理解度下降',
            suggestion='适当放慢语速，在关键点停顿'
        )
    return None


# ============== 主分析函数 ==============

def fusion_analysis(segments: List[Dict], audio_features: Dict,
                    text_analysis: Dict) -> FusionResult:
    """
    执行融合分析
    """
    diagnoses = []
    audio_segments = audio_features.get('segments', [])

    # 计算基准
    baseline = calculate_baseline(audio_features)

    # 遍历段落进行诊断，通过时间戳匹配音频特征
    prev_seg = None
    for i, seg in enumerate(segments):
        # 通过索引匹配音频特征（因为音频特征是按顺序提取的）
        if i < len(audio_segments):
            af = audio_segments[i]
        else:
            af = {}

        if not af:
            continue

        # 执行各项诊断
        diag_funcs = [
            lambda: diagnose_no_emphasis(seg, af, baseline),
            lambda: diagnose_unprepared(seg, af, baseline),
            lambda: diagnose_stress_response(seg, af, baseline, prev_seg),
            lambda: diagnose_low_confidence(seg, af, baseline),
            lambda: diagnose_jargon_fast(seg, af, baseline, text_analysis),
            lambda: diagnose_weak_conclusion(seg, af, baseline, text_analysis),
            lambda: diagnose_risk_avoidance(seg, af, baseline, text_analysis),
            lambda: diagnose_monotone(seg, af, baseline),
            lambda: diagnose_fast_speech(seg, af, baseline),
        ]

        for func in diag_funcs:
            diag = func()
            if diag:
                diagnoses.append(diag)

        prev_seg = seg

    # 按严重程度和时间排序
    severity_order = {'high': 0, 'medium': 1, 'low': 2}
    diagnoses.sort(key=lambda d: (severity_order.get(d.severity, 3), d.time))

    # 汇总统计
    summary = {
        'total_diagnoses': len(diagnoses),
        'by_severity': {
            'high': sum(1 for d in diagnoses if d.severity == 'high'),
            'medium': sum(1 for d in diagnoses if d.severity == 'medium'),
            'low': sum(1 for d in diagnoses if d.severity == 'low'),
        },
        'by_type': {}
    }

    for d in diagnoses:
        summary['by_type'][d.type] = summary['by_type'].get(d.type, 0) + 1

    return FusionResult(
        diagnoses=diagnoses,
        baseline_metrics=baseline,
        summary=summary
    )


def output_json(result: FusionResult, output_file: str = None):
    """
    输出JSON格式
    """
    data = asdict(result)

    if output_file:
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    else:
        print(json.dumps(data, ensure_ascii=False, indent=2))


def main():
    if len(sys.argv) < 4:
        print(__doc__)
        print("\n示例:")
        print("  python fusion_analysis.py segments.json audio.json text.json")
        print("  python fusion_analysis.py segments.json audio.json text.json output.json")
        sys.exit(1)

    segments_json = sys.argv[1]
    audio_json = sys.argv[2]
    text_json = sys.argv[3]

    # 读取数据
    with open(segments_json, 'r', encoding='utf-8') as f:
        segments_data = json.load(f)
    segments = segments_data.get('segments', [])

    with open(audio_json, 'r', encoding='utf-8') as f:
        audio_features = json.load(f)

    with open(text_json, 'r', encoding='utf-8') as f:
        text_analysis = json.load(f)

    # 执行分析
    result = fusion_analysis(segments, audio_features, text_analysis)

    # 输出
    output_file = None
    if len(sys.argv) >= 5:
        output_file = sys.argv[4]

    output_json(result, output_file)


if __name__ == '__main__':
    main()
