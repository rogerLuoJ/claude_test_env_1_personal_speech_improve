---
name: personal-speech-improvement
description: 分析飞书会议录制视频和转录文本，生成专业会议复盘报告。基于音频特征分析（语速、音高、能量、语音质量）和文本内容分析（金字塔原理、论证质量、听众适配、决策促成），通过音频文本融合分析识别汇报表现短板，提供针对性训练计划。当用户请求"会议复盘"、"演讲分析"、"汇报改进"、"会议表现分析"或提供MP4/SRT会议文件时使用。
---

# 会议复盘分析

分析飞书会议录制视频和转录文本，生成专业会议复盘报告，帮助提升汇报能力。

## 输入要求

- **MP4视频文件**：飞书会议录制
- **SRT字幕文件**：飞书自动生成的转录文本
- **用户姓名**：指定分析对象（可选，默认分析主要发言人）

## 分析流程

```
1. 解析SRT字幕
   ↓
2. 提取音频（MP4→WAV）
   ↓
3. 音频特征提取
   ↓
4. 文本内容分析
   ↓
5. 音频文本融合分析
   ↓
6. 生成Markdown报告
   ↓
7. 生成HTML报告并自动打开浏览器
```

## 分析维度

### 音频特征

详细说明见 [references/audio-features-guide.md](references/audio-features-guide.md)

| 类别 | 特征 | 分析意义 |
|------|------|----------|
| 韵律特征 | F0基频、F0范围、语速、能量 | 表现力、强调检测、压力识别 |
| 语音质量 | Jitter、Shimmer、HNR | 紧张度、声带稳定性 |
| 时间特征 | 停顿频率、发声占比 | 流畅度、信息密度 |

### 文本内容

详细说明见 [references/text-analysis-guide.md](references/text-analysis-guide.md)

| 模型 | 维度 | 分析意义 |
|------|------|----------|
| 金字塔原理 | 结构完整性 | 逻辑清晰度 |
| Toulmin模型 | 论证质量 | 说服力 |
| ELM模型 | 听众适配 | 理解度 |
| 决策框架 | 决策促成 | 行动效率 |

### 融合分析

基于时间戳对齐，融合音频和文本进行综合诊断：

| 场景 | 文本信号 | 音频信号 | 诊断 |
|------|----------|----------|------|
| 重点无强调 | 含关键词 | F0无变化 | 听众忽略关键信息 |
| 准备不足 | 技术细节 | 语速加快、Jitter升高 | 专业可信度下降 |
| 压力响应 | 回应质疑 | 语速骤变、长停顿 | 方案说服力下降 |
| 自信缺失 | 结论陈述 | 能量低、降调结尾 | 决策者信心下降 |

## 反馈框架

详细说明见 [references/feedback-frameworks.md](references/feedback-frameworks.md)

使用SBI框架输出反馈：
- **情境**：时间戳 + 上下文
- **行为**：音频证据 + 文本证据
- **影响**：对沟通效果的影响

## 报告模板

```markdown
# 会议复盘分析报告

## 基本信息
- 会议主题：[从字幕推断]
- 会议时长：[总时长]
- 分析对象：[用户姓名]
- 发言时长：[用户发言总时长]

## 量化评分

| 维度 | 评分(1-10) | 说明 |
|------|-----------|------|
| 逻辑结构 | | |
| 听众适配 | | |
| 决策促成 | | |
| 论证质量 | | |
| 表达流畅度 | | |
| 声音表现力 | | |
| 自信度 | | |
| 应变能力 | | |
| **综合评分** | | |

## 关键片段分析

### 片段1：[类型] [时间范围]

**情境**：[上下文]

**行为**：
- 音频：[具体特征]
- 文本：[具体内容]

**影响**：[对沟通效果的影响]

**建议**：[改进建议]

## 改进建议

### 短期（下次汇报可改进）
1. [具体建议]

### 中期（1-3个月提升）
1. [训练方案]

### 长期（职业发展）
1. [发展方向]
```

## 训练计划

详细说明见 [references/training-plans.md](references/training-plans.md)

基于诊断结果生成个性化训练计划：
- **短期**：术语卡片法、结尾三要素检查、关键词标记法
- **中期**：金字塔原理练习、录音自检、语调变化训练
- **长期**：结构化思维培养、压力暴露训练、公众演讲训练

## 技术依赖

### Python包

```bash
pip install librosa numpy scipy parselmouth
```

### 系统工具

- **ffmpeg**：音频提取

Windows安装：
```bash
winget install ffmpeg
```

### HTML报告依赖

HTML报告使用Chart.js进行图表渲染，通过CDN自动加载，无需额外安装。

## 脚本使用

### 1. 解析SRT字幕

```bash
python scripts/parse_srt.py <srt_file> [speaker_name] --output segments.json
python scripts/parse_srt.py <srt_file> --list-speakers
```

### 2. 提取音频

```bash
python scripts/extract_audio.py <mp4_file> [output.wav]
```

### 3. 音频特征分析

```bash
python scripts/audio_features.py <wav_file> segments.json --output audio.json
```

### 4. 文本内容分析

```bash
python scripts/text_analysis.py segments.json --output text.json
```

### 5. 融合分析

```bash
python scripts/fusion_analysis.py segments.json audio.json text.json --output diagnosis.json
```

### 6. 生成HTML报告

```bash
python scripts/md_to_html.py report.md [output.html]
```

该脚本会：
- 解析Markdown报告内容
- 生成包含图表的精美HTML报告
- 自动在浏览器中打开报告

HTML报告特性：
- **可视化图表**：雷达图、柱状图展示评分分布
- **方法论参考**：展示SBI、金字塔原理等专业方法论来源
- **响应式设计**：支持桌面和移动设备浏览
- **打印友好**：支持打印输出

## 汇报目的

**短期目的**：
- 提高听众（包括非技术背景和技术背景的同事领导）的理解度
- 提高汇报通过率
- 达成决策

**长期目的**：
- 提高表达能力
- 提升自信
- 建立专业形象
