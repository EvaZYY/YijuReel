"""Ground visual directions in the approved narration and local asset shortlist."""
import re
from xml.etree import ElementTree as ET


def validate(brief, scenes, rules):
    def require_text(row, fields):
        if not isinstance(row, dict):
            raise ValueError("分镜记录须为 JSON 对象")
        for key in fields:
            if not isinstance(row.get(key), str) or not row[key].strip():
                raise ValueError(f"缺少分镜说明 {key}")

    policy = rules["content_service"]
    require_text(brief, ("throughline",))
    if not isinstance(brief.get("scenes"), list) or len(brief["scenes"]) != len(scenes):
        raise ValueError("分镜资料须与定稿逐段对应")
    for number, (page, source) in enumerate(zip(brief["scenes"], scenes), 1):
        require_text(page, ("question", "subject", "before", "after", "continuity", "host_direction"))
        if type(page.get("scene")) is not int or page["scene"] != number:
            raise ValueError(f"第 {number} 镜段号不符")
        if page.get("pattern") not in policy["patterns"] or page.get("composition") not in rules["compositions"]:
            raise ValueError(f"第 {number} 镜画法或构图不在配置中")
        card = page.get("card")
        if card is not None and (card not in policy["shot_cards"] or policy["shot_cards"][card][0] != page["pattern"]):
            raise ValueError(f"第 {number} 镜的镜头卡与画法不匹配")
        labels = page.get("labels")
        if not isinstance(labels, list) or len(labels) > rules["max_labels"] or any(
                not isinstance(label, str) or not 0 < len(label.strip()) <= rules["label_chars"] for label in labels):
            raise ValueError(f"第 {number} 镜标签超出文字预算")
        if not isinstance(page.get("materials"), list):
            raise ValueError(f"第 {number} 镜需要 materials 数组")
        for material in page["materials"]:
            require_text(material, ("asset", "purpose"))
            if material["asset"] not in source["available_assets"]:
                raise ValueError(f"第 {number} 镜须使用提供的本地素材编号")
        selected={m["asset"] for m in page["materials"]}
        if missing:=set(source.get("entity_assets",[]))-selected:
            raise ValueError(f"第 {number} 镜请展示稿件点名的真实界面素材 "+", ".join(sorted(missing)))
        cues = page.get("cues")
        if not isinstance(cues, list) or (not cues and page["pattern"] not in policy["static_patterns"]):
            raise ValueError(f"第 {number} 镜需要口播触发的动作")
        previous, end = 0, 0
        for cue in cues:
            require_text(cue, ("phrase", "action"))
            if cue.get("sound") not in (None,"click","sweep","resolve","paper","type","pop","silent"):
                raise ValueError("动作音可选 click、sweep、resolve、paper、type、pop、silent")
            beat = cue.get("beat")
            if type(beat) is not int or not max(1, previous) <= beat <= len(source["beats"]):
                raise ValueError(f"第 {number} 镜动作句序有误")
            voice = source["beats"][beat - 1]["voice"]
            pos = voice.find(cue["phrase"], end if beat == previous else 0)
            if pos < 0:
                raise ValueError(f"第 {number} 镜动作须按顺序引用互不重叠的口播原词")
            previous, end = beat, pos + len(cue["phrase"])


def timed_cues(page, beats):
    """Use recorded beat times; intra-beat positions are text-based estimates."""
    result = []
    previous, end = 0, 0
    for cue in page["cues"]:
        beat = beats[cue["beat"] - 1]
        voice = beat["voice"]
        pos = voice.index(cue["phrase"], end if cue["beat"] == previous else 0)
        previous, end = cue["beat"], pos + len(cue["phrase"])
        start = beat["start"] + beat["speech_seconds"] * pos / len(voice)
        result.append(dict(cue, start=round(start, 3)))
    return result


def sound_events(page, defaults):
    cues=page["cues"]
    if page.get("mute"):return []
    events=[]
    actions=[("type","输入|搜索|键入"),("resolve","完成|导出|成功"),("paper","翻页|铺开|展开"),
             ("sweep","切换|推进|扫过|移入"),("click","点击|选中|勾选"),("pop","弹出|贴纸|显现")]
    for i,cue in enumerate(cues):
        sound=cue.get("sound")
        if sound is None:
            if events and cue["start"]-events[-1]["start"]<2:continue
            sound=next((name for name,pattern in actions if re.search(pattern,cue["action"])),None)
            if not sound and i==0:sound=defaults.get(page.get("card"))
        if sound and sound!="silent":
            events.append(dict(start=cue["start"],sound=sound))
    return events

def bind_svg(raw, page, cues):
    """Bind each planned change to a concrete animation before normal SVG sanitization."""
    if not isinstance(raw, str) or len(raw) > 100000 or "<!" in raw:
        raise ValueError("SVG 格式不受支持")
    root = ET.fromstring(raw)
    used, bound = set(), set()
    markers = {str(i + 1): i for i in range(len(cues))}
    for node in root.iter():
        tag = node.tag.rsplit("}", 1)[-1]
        if tag == "image":
            used.add(node.get("href", ""))
        marker = node.attrib.pop("data-cue", None)
        if marker is None:
            continue
        if tag not in ("animate", "animateTransform") or marker not in markers:
            raise ValueError("data-cue 应标在动画元素上并对应本镜动作编号")
        duration = re.fullmatch(r"(\d*\.?\d+)(?:ms|s)?", node.get("dur", ""))
        states = node.get("values", "").split(";")
        if not duration or float(duration[1]) <= 0:
            raise ValueError(f"动作 {marker} 需要正数时长")
        if "values" in node.attrib and len({state.strip() for state in states if state.strip()}) < 2:
            raise ValueError(f"动作 {marker} 的 values 需要不同状态")
        if not any(key in node.attrib for key in ("values", "to", "by")) or (
                "from" in node.attrib and node.get("from") == node.get("to") and "values" not in node.attrib):
            raise ValueError(f"动作 {marker} 需要可观察的目标变化")
        index = markers[marker]
        node.set("begin", f"{cues[index]['start']}s")
        bound.add(index)
    if len(bound) != len(cues):
        raise ValueError("每个口播动作都需要对应主体 SVG 动画的 data-cue 编号")
    missing = [m["asset"] for m in page["materials"] if "asset:" + m["asset"] not in used]
    missing.extend(key for key in page.get("part_ids", []) if "asset:part/"+key not in used)
    if missing:
        raise ValueError("需要在图解中使用已选素材：" + "、".join(missing))
    if page.get("scene")==1 and page.get("card")=="pipeline" and page.get("part_ids"):
        subjects={"asset:part/"+key for key in page["part_ids"]}
        def shown(node,visible=True):
            visible=visible and float(node.get("opacity","1"))>0
            if visible and node.get("href") in subjects:return True
            return any(shown(child,visible) for child in node)
        if not shown(root):
            raise ValueError("首镜流程演示的主体及其父组须在首帧可见，再随口播展示变化")
    return ET.tostring(root, encoding="unicode")
