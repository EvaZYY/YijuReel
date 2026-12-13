---
name: yijureel-captions
description: 用中文分词、专名保护和实际人声时间轴安排字幕与卡片高亮。
---

timing.json 保存保护词、提前量和最短切换间隔。由 captions.py 在完整词边界间选择字幕分页。对齐使用本地 Whisper 权重，align.py 将审定稿对应到实际配音，结果按音频哈希保存在 word-clock.json。替换音频后重新对齐。缺少模型时使用停顿估算并在交付时注明。卡片 directions.anchors 按 items 顺序列出原句中的触发短语，不能编造。没有逐项念出的例子用空数组，保持并列。检查读图时间、过快切换、孤立标点和连续高亮。
