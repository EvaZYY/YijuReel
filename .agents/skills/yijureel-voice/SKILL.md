---
name: yijureel-voice
description: 统一中文口播音色、读法和逐段响度，识别需要重新配音的段落。
---

由 industry-brief/scripts/voice.py 调用 speech.py。使用 speech.json 配置低随机度和原始人声目标响度，音色、速度沿用作品设置。pronunciation 只改变送入合成器的读法，不改审定稿。先合成完整语义句，再做镜头内断句。按内容固定采样种子。逐段测量并校准，再混入提示音。明显错读只重做对应段，清理该段对齐缓存并重新审核。逐镜对比最终 MP4，响度差超过 3 LU 要查明原因。转写仅用于定位疑点，不作为口音合格证明。
