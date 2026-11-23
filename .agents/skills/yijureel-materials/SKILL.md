---
name: yijureel-materials
description: 为图文和视频按主题搭配离线场景、纹理、图标、装饰、粒子与声音，可换一组、指定背景或完全跟随参考片。
---

# 制作时选素材

从标题与行业确定主要场景。科技和金融用棚拍、建筑或工业空间承托信息；旅行、自然优先环境与地貌；教育优先温和的插画和纹理。素材是构图材料。新闻事件、产品界面、实验结果仍需单独核实证据，情境代图标明示意。

| 用户意图 | story.json 中的选择 |
|---|---|
| 常规新作 | 顶层 `materials: {"mode":"auto"}`。按主题取背景、纹理、图形，选定后在同一作品目录复用。 |
| 换一组 | 为 `materials.seed` 填一个新值并重制原片。同一值可复现；换回旧值可恢复。 |
| 指定图片或元素 | `"materials":{"mode":"custom","background":"assets/studio.jpg","element":"assets/leaf.png"}`。二者可单独使用。背景居中裁切到画幅并调明暗，元素支持透明 PNG。 |
| 仅借鉴参考片节奏 | 保留 reference_style，同时显式设 `materials.mode=auto`；镜头构图尊重已选画幅。 |
| 完全参考 | `materials.mode=reference`，使用参考风格和独立绘制的匹配背景；已获准使用的背景可填 background。跳过随机搭配。 |
| 纸纹与网格 | `materials.mode=classic`。书桌、书架、显示器可用主持人镜头的 setting 单独选择。 |

可用主题包括 transport、technology、science、nature、travel、business、culture、education、sports、health、food 和 general。关键词不够明确时在 materials.theme 显式指定。每个作品预制至多三套明暗底图；字幕、角色、证据图、提示音保持独立，既有节拍沿用原片。修改背景后选择新的原片版本目录。

## 独立取用

以下命令相对本技能目录。search 可按英文名称和 kind 选 photo、scene、texture、element、icon、particle、sound、jingle。export 导出一个文件，图片可以用作背景、装饰或镜头 asset；音效可导入 beat 的 cue_asset，在图解镜头启用 cue 后随该镜播放；短音乐可作为已选的本地 music，在旁白下低声混合。页面和图卡也可使用同一组素材。

```text
python scripts/materials.py search parking --kind photo
python scripts/materials.py search studio/
python scripts/materials.py export studio/monitor assets/monitor.png
python scripts/materials.py export studio/cue assets/cue.wav
```

作品的 materials 子目录保存选中素材编号、画幅、配色种子和可复用底图。资源授权见[许可清单](licenses/NOTICE.md)。
