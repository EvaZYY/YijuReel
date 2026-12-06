---
name: yijureel-video
description: 将已经审定的文章或口播稿转成可重剪的有声原片、逐镜视频和分镜清单。可单独用于文章转视频，也供一句成片的剪辑阶段使用。
---

# 把定稿拍成原片

输入是用户确认的正文、口播和目标秒数。若收到一篇尚未适配的文章，先按[内容创作](../yijureel-story/SKILL.md)提炼适合所选时长的口播，让用户审阅。若用户明确要求逐字使用原稿，保留其措辞。参考片处理和确认顺序见[总入口](../industry-brief/SKILL.md)。

逐段写下观众在这一镜应当看见什么。在人物经历段用 host 保持叙述者一致；在操作段优先用用户授权的真实截图，以 image 的 anchor 对准具体控件；在比较段用 compare 放两个同口径选项；机制段用 flow 把先后或因果做成连续变化。把事实性素材和原创示意图区分清楚。举不出实例时，收窄口播所作的承诺并送回审稿。缺少实拍时，可用已获准的本地图像与原创图解说明，不能将图解描述为现场实拍。

把镜头意图交给[画面](../yijureel-design/SKILL.md)和[剪辑](../yijureel-edit/SKILL.md)落入 story.json，每个 beat 拥有一条配音和一个画面焦点。在定稿段落内可以分句，拼回后的口播和含义要一致。用户上传参考片时，从原片分析中选能回答“这一句怎么拍”的观察；沿用已选画幅与音色，未指定时用星眸书伴、Serena 1.25 倍速。按[素材库](../yijureel-materials/SKILL.md)生成背景底图。所有生成均使用本机 Python、FFmpeg、已有的本地模型和已获授权的免费素材。排除按次收费、免费试用、需充值的接口。

命令中的路径相对本技能目录，作品路径可用绝对路径：

1. `python ../industry-brief/scripts/voice.py <作品>/story.json` 合成口播。已有对应定稿的逐句 WAV 可复用。
2. `python ../industry-brief/scripts/render.py <作品>/story.json --make-originals <作品>/originals` 写入一个新目录，含有干净人声的 original.mp4、可单独剪辑的 shot-*.mkv、记录镜号与帧数的 shots.json。原片保留内容所需的图中文字，叠加字幕、提示音、背景音乐留到精剪。改稿时生成新版本目录以便回溯。
3. 精剪时运行 `python ../industry-brief/scripts/render.py <作品>/story.json --from-originals <作品>/originals`。它读取真实逐镜文件，叠加字幕、提示音和可选的本地音乐，生成 video.mp4、article.html 和 cards。只调字幕长度、提示音或音乐可复用原片。更换口播、人物画面、参考色或素材文件时，重做受影响的原片版本。
4. 把定稿快照、原片清单和最终成片交给[审核优化](../yijureel-review/SKILL.md)。

逐镜保留场景、主体与证据的独立素材。渲染先完成 shot-assets.json 与 deck-plan.json，再生成带旁白的干净镜头。局部画面修订可由工作台生成独立版本，复用源作品未改变的原片及配音。默认浏览器渲染器支持免费本机出片。
