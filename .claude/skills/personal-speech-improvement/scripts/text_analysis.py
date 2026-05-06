#!/usr/bin/env python3
"""
文本内容分析脚本

基于传播学、修辞学、认知心理学的权威模型，评估汇报文本质量：

A. 结构分析模型 - 金字塔原理 (Minto Pyramid)
B. 论证质量分析 - Toulmin论证模型
C. 听众适配分析 - ELM精细加工可能性模型
D. 语言质量分析 - 可读性指标
E. 决策促成分析 - 决策质量评估框架
F. 段落级内容分类

用法：
    python text_analysis.py <segments_json> [output_json]
"""

import json
import re
import sys
from pathlib import Path
from dataclasses import dataclass, asdict, field
from typing import List, Dict, Optional, Tuple
from collections import Counter


# ============== 专业术语库 ==============

AUTOSAR_TERMS = {
    # AUTOSAR架构术语
    'AUTOSAR', 'BSW', 'ASW', 'RTE', 'SWC', 'ARXML',
    'CAN', 'LIN', 'FlexRay', 'Ethernet',
    'COM', 'DCM', 'DEM', 'OS', 'MCAL',
    'WdgM', 'BswM', 'EcuM', 'ComM',

    # 功能安全术语
    'ASIL', 'ASIL-A', 'ASIL-B', 'ASIL-C', 'ASIL-D',
    'ISO 26262', '功能安全', '安全目标', '安全机制',
    'FMEA', 'FTA', '危害分析',

    # BMS相关术语
    'BMS', 'SOC', 'SOH', 'SOE', 'SOP',
    'Pyro', 'fuse', '点爆', '看门狗', 'WDT',
    'SSM', 'reset', '复位',

    # 通用技术术语
    'MCU', 'DSP', 'ADC', 'DAC', 'PWM',
    'ISR', '中断', 'DMA', 'FIFO',
    'EEPROM', 'Flash', 'RAM', 'ROM',
}

FILLER_WORDS = {
    '嗯', '啊', '呃', '这个', '那个', '就是说', '然后呢',
    '对吧', '是吧', '其实', '实际上', '怎么说呢',
    '基本上', '大概', '可能', '应该', '算是'
}

IMPORTANT_KEYWORDS = {
    '风险', '关键', '必须', '重要', '核心', '紧急',
    '严重', '注意', '确认', '决策', '建议', '结论',
    '问题', '方案', '影响', '改动', '变更'
}


# ============== 数据结构 ==============

@dataclass
class StructureAnalysis:
    """结构分析结果"""
    pyramid_score: float  # 金字塔原理评分 (0-10)
    opening_complete: bool  # 开场完整性
    closing_complete: bool  # 结尾完整性
    mece_violations: List[str]  # MECE违反项
    conclusion_first: bool  # 结论先行
    logic_flow_score: float  # 逻辑递进评分


@dataclass
class ArgumentAnalysis:
    """论证质量分析结果"""
    data_sufficiency: float  # 数据充分性 (0-1)
    causal_chain_complete: bool  # 因果链完整性
    risk_acknowledged: bool  # 风险诚实度
    objections_anticipated: bool  # 反驳预判
    evidence_count: int  # 证据数量


@dataclass
class AudienceAdaptation:
    """听众适配分析结果"""
    technical_depth: str  # sufficient/insufficient/excessive
    non_technical_clarity: str  # clear/needs_improvement/unclear
    decision_clarity: str  # clear/unclear
    jargon_count: int  # 术语数量
    jargon_explained: int  # 已解释术语数量
    analogy_count: int  # 类比数量
    issues: List[str]  # 问题列表


@dataclass
class LanguageQuality:
    """语言质量分析结果"""
    total_chars: int  # 总字数
    sentence_count: int  # 句子数
    avg_sentence_length: float  # 平均句长
    jargon_density: float  # 术语密度
    filler_word_count: int  # 填充词数量
    filler_word_rate: float  # 填充词频率
    redundancy_rate: float  # 冗余表达率
    persuasion_patterns: List[str]  # 说服力模式


@dataclass
class DecisionSupport:
    """决策促成分析结果"""
    problem_defined: bool  # 问题定义清晰
    solution_complete: bool  # 方案完整
    options_presented: bool  # 选项呈现
    action_items_clear: bool  # 行动项清晰
    expectations_managed: bool  # 预期管理


@dataclass
class SegmentAnalysis:
    """段落分析结果"""
    id: int
    start: float
    end: float
    type: str  # 背景介绍/技术方案/风险说明/数据展示/结论陈述/行动号召/回应质疑
    text: str
    issues: List[str]
    strengths: List[str]
    keywords: List[str]


@dataclass
class TextAnalysisResult:
    """文本分析完整结果"""
    structure: StructureAnalysis
    argument: ArgumentAnalysis
    audience_adaptation: AudienceAdaptation
    language: LanguageQuality
    decision_support: DecisionSupport
    segments: List[SegmentAnalysis]


# ============== 分析函数 ==============

def classify_segment(text: str, position_ratio: float) -> str:
    """
    分类段落类型

    position_ratio: 段落在整个汇报中的位置比例 (0-1)
    """
    text_lower = text.lower()

    # 开场段落（前20%）
    if position_ratio < 0.2:
        if any(kw in text for kw in ['背景', '问题', '现象', '情况']):
            return '背景介绍'

    # 结尾段落（后20%）
    if position_ratio > 0.8:
        if any(kw in text for kw in ['结论', '建议', '下一步', '后续', '计划']):
            return '结论陈述'
        if any(kw in text for kw in ['行动', '安排', '责任', '时间']):
            return '行动号召'

    # 中间段落
    if any(kw in text for kw in ['方案', '实现', '修改', '改动', '变更']):
        return '技术方案'
    if any(kw in text for kw in ['风险', '问题', '隐患', '局限', '不足']):
        return '风险说明'
    if re.search(r'\d+%|\d+个|\d+次|\d+ms|\d+秒', text):
        return '数据展示'
    if any(kw in text for kw in ['回答', '解释', '澄清', '回应']):
        return '回应质疑'

    return '陈述'


def detect_jargon(text: str) -> Tuple[List[str], List[str]]:
    """
    检测专业术语
    返回 (所有术语, 已解释术语)
    """
    found_terms = []
    explained_terms = []

    for term in AUTOSAR_TERMS:
        if term.lower() in text.lower():
            found_terms.append(term)

            # 检查是否有解释（括号说明、冒号说明、"即"、"也就是"等）
            patterns = [
                rf'{term}[（(]([^)）]+)[)）]',  # 括号解释
                rf'{term}[：:]\s*[^，。]+',  # 冒号解释
                rf'{term}[即是也就是]\s*[^，。]+',  # 即/也就是解释
            ]
            for pattern in patterns:
                if re.search(pattern, text, re.IGNORECASE):
                    explained_terms.append(term)
                    break

    return found_terms, explained_terms


def detect_analogies(text: str) -> List[str]:
    """
    检测类比/比喻
    """
    analogies = []

    patterns = [
        r'像[^，。]+一样',
        r'相当于[^，。]+',
        r'类似于[^，。]+',
        r'好比[^，。]+',
        r'就像[^，。]+',
        r'可以理解为[^，。]+',
    ]

    for pattern in patterns:
        matches = re.findall(pattern, text)
        analogies.extend(matches)

    return analogies


def detect_data_evidence(text: str) -> List[str]:
    """
    检测数据证据
    """
    evidence = []

    patterns = [
        r'\d+(?:\.\d+)?%',  # 百分比
        r'\d+(?:\.\d+)?(?:ms|s|秒|分钟|小时)',  # 时间
        r'\d+(?:\.\d+)?(?:次|个|条|项)',  # 数量
        r'测试覆盖率',
        r'通过率',
        r'成功率',
    ]

    for pattern in patterns:
        matches = re.findall(pattern, text)
        evidence.extend(matches)

    return evidence


def detect_filler_words(text: str) -> Tuple[int, List[str]]:
    """
    检测填充词
    """
    found = []
    for filler in FILLER_WORDS:
        count = text.count(filler)
        if count > 0:
            found.extend([filler] * count)
    return len(found), found


def detect_persuasion_patterns(text: str) -> List[str]:
    """
    检测说服力语言模式
    """
    patterns = []

    # 权威引用
    if re.search(r'根据[^，。]+标准|按照[^，。]+规范|依据[^，。]+要求', text):
        patterns.append('权威引用')

    # 数据支撑
    if detect_data_evidence(text):
        patterns.append('数据支撑')

    # 因果连接
    if re.search(r'因此|所以|导致|造成|使得|从而', text):
        patterns.append('因果连接')

    # 对比强调
    if re.search(r'改进前[^改]*改进后|之前[^之]*之后|对比|相比', text):
        patterns.append('对比强调')

    # 行动号召
    if re.search(r'建议|推荐|应该|需要|必须', text):
        patterns.append('行动号召')

    return patterns


def analyze_structure(segments: List[Dict]) -> StructureAnalysis:
    """
    分析结构（金字塔原理）
    """
    if not segments:
        return StructureAnalysis(0, False, False, [], False, 0)

    total_segments = len(segments)
    texts = [s['text'] for s in segments]
    all_text = ' '.join(texts)

    # 结论先行检查
    first_segment = texts[0] if texts else ''
    conclusion_keywords = ['结论', '方案', '建议', '决定', '结果']
    conclusion_first = any(kw in first_segment for kw in conclusion_keywords)

    # 开场完整性（前20%段落应包含背景、问题）
    opening_segments = segments[:max(1, total_segments // 5)]
    opening_text = ' '.join(s['text'] for s in opening_segments)
    has_background = any(kw in opening_text for kw in ['背景', '问题', '现象', '原因', '情况'])
    has_overview = any(kw in opening_text for kw in ['方案', '今天', '汇报', '讲'])
    opening_complete = has_background and has_overview

    # 结尾完整性（后20%段落应包含结论、行动项）
    closing_segments = segments[-max(1, total_segments // 5):]
    closing_text = ' '.join(s['text'] for s in closing_segments)
    has_conclusion = any(kw in closing_text for kw in ['结论', '总结', '以上'])
    has_action = any(kw in closing_text for kw in ['下一步', '后续', '计划', '安排', '时间'])
    closing_complete = has_conclusion and has_action

    # MECE检查（简化版：检查是否有明显重叠）
    mece_violations = []
    topics = []
    for seg in segments:
        if seg.get('type') == '技术方案':
            # 提取主题词
            words = seg['text'].split()[:10]
            topics.append(' '.join(words))

    # 逻辑递进评分
    logic_flow_score = 7.0  # 默认值
    if conclusion_first:
        logic_flow_score += 1
    if opening_complete:
        logic_flow_score += 0.5
    if closing_complete:
        logic_flow_score += 0.5
    logic_flow_score = min(10, logic_flow_score)

    # 金字塔原理综合评分
    pyramid_score = (
        (2.0 if conclusion_first else 0) +
        (2.0 if opening_complete else 1.0) +
        (2.0 if closing_complete else 1.0) +
        logic_flow_score * 0.4
    )

    return StructureAnalysis(
        pyramid_score=round(pyramid_score, 1),
        opening_complete=opening_complete,
        closing_complete=closing_complete,
        mece_violations=mece_violations,
        conclusion_first=conclusion_first,
        logic_flow_score=round(logic_flow_score, 1)
    )


def analyze_argument(segments: List[Dict]) -> ArgumentAnalysis:
    """
    分析论证质量（Toulmin模型）
    """
    all_text = ' '.join(s['text'] for s in segments)

    # 数据充分性
    evidence_list = detect_data_evidence(all_text)
    evidence_count = len(evidence_list)
    data_sufficiency = min(1.0, evidence_count / 10)  # 10个数据点为满分

    # 因果链完整性
    causal_keywords = ['因为', '所以', '导致', '原因', '结果', '影响']
    causal_count = sum(1 for kw in causal_keywords if kw in all_text)
    causal_chain_complete = causal_count >= 3

    # 风险诚实度
    risk_keywords = ['风险', '问题', '隐患', '局限', '不足', '可能的问题']
    risk_acknowledged = any(kw in all_text for kw in risk_keywords)

    # 反驳预判
    objection_keywords = ['可能有人会问', '可能会质疑', '有人可能担心', '潜在问题']
    objections_anticipated = any(kw in all_text for kw in objection_keywords)

    return ArgumentAnalysis(
        data_sufficiency=round(data_sufficiency, 2),
        causal_chain_complete=causal_chain_complete,
        risk_acknowledged=risk_acknowledged,
        objections_anticipated=objections_anticipated,
        evidence_count=evidence_count
    )


def analyze_audience_adaptation(segments: List[Dict]) -> AudienceAdaptation:
    """
    分析听众适配（ELM模型）
    """
    all_text = ' '.join(s['text'] for s in segments)
    total_chars = len(all_text)

    # 术语分析
    jargon, jargon_explained = detect_jargon(all_text)
    jargon_count = len(jargon)
    jargon_explained_count = len(set(jargon_explained))

    # 类比分析
    analogies = detect_analogies(all_text)
    analogy_count = len(analogies)

    # 术语密度
    jargon_density = jargon_count / (total_chars / 100) if total_chars > 0 else 0

    # 技术深度评估
    if jargon_density > 0.1:
        technical_depth = "excessive"  # 术语过多
    elif jargon_density > 0.03:
        technical_depth = "sufficient"  # 适中
    else:
        technical_depth = "insufficient"  # 技术细节不足

    # 非技术听众清晰度
    explanation_ratio = jargon_explained_count / jargon_count if jargon_count > 0 else 1.0
    if explanation_ratio > 0.7 and analogy_count > 0:
        non_technical_clarity = "clear"
    elif explanation_ratio > 0.4:
        non_technical_clarity = "needs_improvement"
    else:
        non_technical_clarity = "unclear"

    # 决策清晰度
    decision_keywords = ['决策', '确认', '批准', '同意', '通过']
    has_decision = any(kw in all_text for kw in decision_keywords)
    action_keywords = ['下一步', '后续', '计划', '安排']
    has_action = any(kw in all_text for kw in action_keywords)
    decision_clarity = "clear" if (has_decision or has_action) else "unclear"

    # 问题列表
    issues = []
    if jargon_count > 0 and jargon_explained_count < jargon_count * 0.5:
        unexplained = set(jargon) - set(jargon_explained)
        if unexplained:
            issues.append(f"术语'{list(unexplained)[:3]}'未解释")

    if analogy_count == 0 and jargon_count > 5:
        issues.append("缺少类比帮助非技术听众理解")

    if not has_action:
        issues.append("缺少明确的后续行动项")

    return AudienceAdaptation(
        technical_depth=technical_depth,
        non_technical_clarity=non_technical_clarity,
        decision_clarity=decision_clarity,
        jargon_count=jargon_count,
        jargon_explained=jargon_explained_count,
        analogy_count=analogy_count,
        issues=issues
    )


def analyze_language_quality(segments: List[Dict]) -> LanguageQuality:
    """
    分析语言质量
    """
    all_text = ' '.join(s['text'] for s in segments)
    total_chars = len(all_text)

    # 句子分析
    sentences = re.split(r'[。！？；\n]', all_text)
    sentences = [s.strip() for s in sentences if s.strip()]
    sentence_count = len(sentences)

    avg_sentence_length = total_chars / sentence_count if sentence_count > 0 else 0

    # 术语密度
    jargon, _ = detect_jargon(all_text)
    jargon_density = len(jargon) / (total_chars / 100) if total_chars > 0 else 0

    # 填充词
    filler_count, filler_list = detect_filler_words(all_text)
    duration_minutes = sum(s['end'] - s['start'] for s in segments) / 60
    filler_rate = filler_count / duration_minutes if duration_minutes > 0 else 0

    # 冗余表达（简化检测）
    redundancy_patterns = [
        r'就是说[^。]{0,20}就是说',  # 重复"就是说"
        r'然后[^。]{0,20}然后',  # 重复"然后"
        r'这个[^。]{0,20}这个',  # 重复"这个"
    ]
    redundancy_count = 0
    for pattern in redundancy_patterns:
        redundancy_count += len(re.findall(pattern, all_text))
    redundancy_rate = redundancy_count * 10 / total_chars if total_chars > 0 else 0

    # 说服力模式
    persuasion_patterns = []
    for seg in segments:
        patterns = detect_persuasion_patterns(seg['text'])
        persuasion_patterns.extend(patterns)
    persuasion_patterns = list(set(persuasion_patterns))

    return LanguageQuality(
        total_chars=total_chars,
        sentence_count=sentence_count,
        avg_sentence_length=round(avg_sentence_length, 1),
        jargon_density=round(jargon_density, 3),
        filler_word_count=filler_count,
        filler_word_rate=round(filler_rate, 2),
        redundancy_rate=round(redundancy_rate, 3),
        persuasion_patterns=persuasion_patterns
    )


def analyze_decision_support(segments: List[Dict]) -> DecisionSupport:
    """
    分析决策促成
    """
    all_text = ' '.join(s['text'] for s in segments)

    # 问题定义
    problem_keywords = ['问题', '现象', '背景', '原因', '影响']
    problem_defined = sum(1 for kw in problem_keywords if kw in all_text) >= 2

    # 方案完整
    solution_keywords = ['方案', '修改', '改动', '变更', '实现']
    solution_complete = any(kw in all_text for kw in solution_keywords)

    # 选项呈现
    options_keywords = ['方案A', '方案B', '选项', '备选', '对比', '或者']
    options_presented = any(kw in all_text for kw in options_keywords)

    # 行动项清晰
    action_keywords = ['下一步', '后续', '计划', '安排', '时间', '责任']
    action_items_clear = sum(1 for kw in action_keywords if kw in all_text) >= 2

    # 预期管理
    expectation_keywords = ['预期', '效果', '风险', '注意', '可能']
    expectations_managed = any(kw in all_text for kw in expectation_keywords)

    return DecisionSupport(
        problem_defined=problem_defined,
        solution_complete=solution_complete,
        options_presented=options_presented,
        action_items_clear=action_items_clear,
        expectations_managed=expectations_managed
    )


def analyze_segments(segments: List[Dict]) -> List[SegmentAnalysis]:
    """
    分析每个段落
    """
    results = []
    total = len(segments)

    for i, seg in enumerate(segments):
        position_ratio = i / total if total > 0 else 0
        seg_type = classify_segment(seg['text'], position_ratio)

        # 检测问题
        issues = []
        strengths = []

        # 术语检查
        jargon, explained = detect_jargon(seg['text'])
        if len(jargon) > 2 and len(explained) < len(jargon) * 0.3:
            issues.append(f"术语密集但缺少解释")

        # 填充词检查
        filler_count, _ = detect_filler_words(seg['text'])
        if filler_count > 3:
            issues.append(f"填充词过多({filler_count}次)")

        # 数据支撑检查
        if seg_type in ['技术方案', '结论陈述']:
            evidence = detect_data_evidence(seg['text'])
            if not evidence:
                issues.append("缺少数据支撑")
            else:
                strengths.append("有数据支撑")

        # 关键词
        keywords = []
        for kw in IMPORTANT_KEYWORDS:
            if kw in seg['text']:
                keywords.append(kw)

        results.append(SegmentAnalysis(
            id=seg['id'],
            start=seg['start'],
            end=seg['end'],
            type=seg_type,
            text=seg['text'][:200] + '...' if len(seg['text']) > 200 else seg['text'],
            issues=issues,
            strengths=strengths,
            keywords=keywords
        ))

    return results


def analyze_text(segments_json: str) -> TextAnalysisResult:
    """
    执行完整文本分析
    """
    # 读取段落数据
    with open(segments_json, 'r', encoding='utf-8') as f:
        data = json.load(f)

    segments = data.get('segments', [])

    # 执行各项分析
    structure = analyze_structure(segments)
    argument = analyze_argument(segments)
    audience = analyze_audience_adaptation(segments)
    language = analyze_language_quality(segments)
    decision = analyze_decision_support(segments)
    segment_analysis = analyze_segments(segments)

    return TextAnalysisResult(
        structure=structure,
        argument=argument,
        audience_adaptation=audience,
        language=language,
        decision_support=decision,
        segments=segment_analysis
    )


def output_json(result: TextAnalysisResult, output_file: str = None):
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
    if len(sys.argv) < 2:
        print(__doc__)
        print("\n示例:")
        print("  python text_analysis.py segments.json")
        print("  python text_analysis.py segments.json output.json")
        sys.exit(1)

    segments_json = sys.argv[1]

    # 检查文件
    if not Path(segments_json).exists():
        print(f"错误: 文件不存在 - {segments_json}", file=sys.stderr)
        sys.exit(1)

    # 执行分析
    result = analyze_text(segments_json)

    # 输出
    output_file = None
    if len(sys.argv) >= 3:
        output_file = sys.argv[2]

    output_json(result, output_file)


if __name__ == '__main__':
    main()
