---
name: yijureel-deck
description: 把已审定的科普讲稿编排为逐句同步的动态 HTML 课件，用本地素材、讲解员和浏览器录制生成视频。
---

读 rules.json、每段口播的实际秒数和[内容服务](../yijureel-content-service/SKILL.md)生成的 visual-brief.json（工作台请求中为 visual_brief）。按 throughline、各镜的 before/after、host_direction 和 composition 执行，保留相邻镜头的视觉参照。每段生成一张图解，在页内逐步演示变化；引述标注来源简称。

逐项实现 cues。每项至少在一个承载该动作的 animate 或 animateTransform 上标 data-cue="1" 等本镜从 1 起的编号，多件联动用同一编号，显式设定时长和不同的起止状态。工作台把这些标记换成对应 start 秒数；在对话中直接制作 deck-plan.json 时自行将标记绑定为 begin="…s"，再渲染。动作为空的 evidence 页可以是静态。每件规划好的素材都须在图板中以 image href="asset:编号" 使用，页眉 icon 可从候选或 rules.json 的 asset_groups 选。主体用自绘时保持前后位置和尺度可核对。

交付 JSON 对象 slides，顺序、数量与 scenes 相同。每项含 title、chapter、stage、theme、composition、icon（提供的资源编号）、svg。标题和图内标签遵守配置字数，逐字旁白由播放器和字幕承担。SVG 的 viewBox 固定为 0 0 760 350。图表字建议 24–30 个单位，使用所选主题的墨色和强调色。外框标题和主持人由模板绘制。

svg 是声明式 SVG 字符串，可用 svg/g/rect/circle/ellipse/line/polygon/polyline/path/text/image/animate/animateTransform。局部素材用 image href="asset:资源编号"，按实际含义选取。通过 begin/dur/values/fill="freeze" 将位移、色彩、描线或揭示对齐各句时间。使用显式数值与颜色；不要添加脚本、事件处理器、CSS 或外链。一个动作应当改变承载论点的物体。三角框和四边框对比应保持杆长，斜撑应连接相对顶点。不得虚构百分比、实测位移或数据。图形关系优先于装饰。

在作品目录保存 deck-plan.json，使用现有 render.py 的 --make-originals、--from-originals 两阶段即可生成带声音、可手动翻页的 deck.html 和对应视频。复看台词前后至少两帧，验证画面真的发生了讲稿描述的变化。

每页另选 rules.json 中的 theme 与 composition。根据内容需要在全景对比、细节放大、左右换位和宽幅证据板之间切换。保持同一个对象的颜色和运动方向连续。为图形安排铺陈、关键变化和辨认结果的停留；可并行动画互有关联的杆件、数据点和指示箭头。新段落使用有意义的视觉变化。使用一个主体图解和多个依次出现的动作，避免长期停在同一文字框上。每页至少包含一个可观察的动画，只有确需停留阅读的原始证据例外。svg 使用 0–760 / 0–350 坐标，颜色、布局、素材和动画服从对应主题；子元素显式设置文本填色。

每段的 available_assets 是从整库按该段名词、动作和主题检索出的图标、场景、实景及装饰候选。优先选含义准确的元素嵌入主体演示；图片可充当场景，原理用动画叠加。设定的主体色要与页面背景有足够对比。

为新分镜填写 chapter 和 stage。chapter 是顶部章节导航的短名称，字数按 staging.chapter_chars，相邻同一步骤沿用名称。stage 从 staging.modes 选取。工作台把本地背景、主持人和演示对象分层合成；在 scene 镜中把图解疏排在环境上，在 detail 镜中把证据放大。让导航承担定位作用，图内标题用于解释当前问题。登场动作用于建立对象，后续高亮和位移跟随真实配音；一个段落只展示当前能读完的内容。

收到 outline 时依据全文顺序定位本批镜头，只输出 scenes 所列图解。收到 style_examples 时沿用试镜稿的物体身份、语义色和标注方式，允许随叙事阶段更换景别。自动工作流保留通过校验的试镜，正式生成时补齐其余镜头。

开场让主体、关键证据或预测选项在 0 秒可见。尤其检查主体 image 及所有父组的初始 opacity。成品的后续姿态可随口播揭示，初始姿态应当看得见。逐个检查流程卡内是否已有可区分的对象；暂未揭示的步骤可以先隐藏整张卡。

教程可在 story.materials 设 set 为 atelier，使用暖光工作室、纸面浮卡和分层运镜。set 为 catalog 时沿用主题素材库。指定背景或完整参考风格优先。用短促错位揭示、选中抬起、局部推近等页内动作表达操作；精读时保留静止窗口。课件按同一时间轴驱动场景、卡片与讲解员，支持直接拖动定位复核。

工作台“上传形象或动作组”接受 1–3 份静态或动态素材，按文件名排序依次对应讲解、指向、完成。GIF、APNG 和动态 WebP 按帧时长在浏览器和成片中播放。单张静态图保留原形象并使用轻动作。默认星眸书伴的三种姿势沿用专属角色许可。制作时优先让手指朝向操作区域。

共享零件由[镜头素材制作](../yijureel-shot-assets/SKILL.md)生成；在 SVG 中以 image href="asset:part/编号" 使用，通过不同位置或变换表现同一主体。静读页把文字放入可测量的 SVG text。浏览器按采样间隔检查两个方向的图解文字边界及连续可见时间，结果在 readability.json。主动把标题与字幕留在安全区。根据实测配音编排最难解释的一段，将约 15 秒作为有声试片的参考长度。
