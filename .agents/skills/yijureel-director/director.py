"""Compile narrated beats to a seekable edit decision list and portable stage assets."""
import base64
import hashlib
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
RULES = json.loads((HERE / "rules.json").read_text("utf-8-sig"))
ART = HERE / "art"


def fingerprint():
    digest = hashlib.sha256()
    for path in [HERE/"director.py", HERE/"stage.js", HERE/"stage.css", HERE/"rules.json", *sorted(ART.glob("*.webp"))]:
        digest.update(path.read_bytes())
    return digest.digest()


def match(mapping, words, fallback):
    return next((key for key, pattern in mapping.items() if re.search(pattern, words, re.I)), fallback)


def data_image(name):
    if name not in {*RULES["rooms"], *RULES["poses"], *RULES["props"], "explain", "fly", "mail"}:
        raise ValueError("未知场景或角色 "+name)
    return "data:image/webp;base64," + base64.b64encode((ART/(name+".webp")).read_bytes()).decode()


def validate_directions(page, count, imported, entities=()):
    hints = page.get("directions")
    if not isinstance(hints, list) or len(hints) != count:
        raise ValueError(f"本段需要 {count} 条 directions，按口播顺序排列")
    used = set()
    for n, hint in enumerate(hints, 1):
        if not isinstance(hint, dict) or hint.get("layout") not in RULES["layouts"]:
            raise ValueError(f"第 {n} 条分镜请选择有效构图")
        kind = hint["layout"]
        if hint.get("room") not in RULES["rooms"] or hint.get("pose", "explain") not in {*RULES["poses"], "explain"}:
            raise ValueError(f"第 {n} 条分镜场景或表情未登记")
        if hint.get("side","left") not in ("left","right"):
            raise ValueError("side 应为 left 或 right")
        title = hint.get("title")
        labels = hint.get("items")
        if not isinstance(title,str) or not title.strip() or len(title)>RULES["quality"]["max_title_chars"]:
            raise ValueError("分镜标题缺失或过长")
        low, high = RULES["layout_items"].get(kind, (1, RULES["quality"]["max_items"]))
        if not isinstance(labels,list) or not low<=len(labels)<=high or any(not isinstance(x,str) or not x.strip() or len(x)>RULES["quality"]["max_label_chars"] for x in labels):
            raise ValueError(f"{kind} 需要 {low} 至 {high} 个简短标签")
        anchors=hint.get("anchors",[])
        if not isinstance(anchors,list) or (anchors and len(anchors)!=len(labels)) or any(not isinstance(a,str) or not a.strip() for a in anchors):
            raise ValueError("anchors 需要按卡片顺序提供原句短语，没有口播对应项时用空数组")
        if kind=="evidence":
            key=hint.get("asset")
            if key not in imported:raise ValueError("请用已导入的本地图片编号")
            used.add(key)
        for key in ("pictures","values"):
            if key not in hint:continue
            values=hint[key]
            if not isinstance(values,list) or len(values)!=len(labels):
                raise ValueError(key+" 应与标签一一对应")
            if key=="pictures" and any(v not in [*RULES["rooms"],*RULES["props"]] for v in values):
                raise ValueError("示例图须为已登记的场景或道具")
            if key=="values" and any(type(v) not in (int,float) or not 0<=v<=1e12 for v in values):
                raise ValueError("图表数值无效")
    if entities and not used.intersection(entities) and not any(h["layout"]=="art" and any("asset:"+key in page.get("svg","") for key in entities) for h in hints):
        raise ValueError("需要一镜展示匹配的真实界面，可使用 evidence 和 entity_assets 里的 asset")


def compile_scene(deck, story, page, parts, fps, get):
    index = parts[0]["scene"] - 1
    scene = story["scenes"][index]
    slide = deck["slides"][-1]
    cuts = slide["cuts"] = []
    assets = deck.setdefault("illustrations", {})
    deck["motion"] = RULES["motion"]
    pinned = story.get("reference_style") or story.get("materials",{}).get("mode","auto") != "auto" or story.get("materials",{}).get("background") or story.get("materials",{}).get("element")
    if not story.get("custom_presenter") and deck["host"]:
        for name in set(RULES["reactions"].values()):
            if name not in deck["poses"]:deck["poses"][name]=[dict(src=data_image(name),ms=1000)]
    for n, (row, beat) in enumerate(zip(parts, scene["beats"])):
        direction = beat.get("visual", {})
        hints = page.get("directions", [])
        if not direction and isinstance(hints,list) and n<len(hints) and isinstance(hints[n],dict):
            direction = hints[n]
        if direction:
            validate_directions({"directions":[direction]},1,story.get("imported_images",{}))
        voice = beat["voice"]
        layout = direction.get("layout", "art")
        if layout not in RULES["layouts"]:
            raise ValueError("未知镜头构图 "+str(layout))
        title = str(direction.get("title") or slide["title"])
        labels = direction.get("items") or beat.get("labels") or [title]
        if not isinstance(labels,list) or len(labels)>6 or any(not isinstance(v,str) for v in labels):
            raise ValueError("镜头需要 1–6 项可见内容")
        if layout!="art" and (len(title)>24 or any(len(v)>RULES["quality"]["max_label_chars"] for v in labels)):
            raise ValueError("镜头标题或标签过长 "+title)
        pose = direction.get("pose") or match(RULES["poses"],voice,"explain")
        room = direction.get("room") or RULES["rooms"][index%len(RULES["rooms"])]
        if room not in RULES["rooms"] or pose not in {*RULES["poses"],"explain"}:
            raise ValueError("场景或姿态未登记")
        if pinned:
            room = slide["backdrop"]
        elif room not in deck["backdrops"]:
            deck["backdrops"][room] = data_image(room)
        if story.get("custom_presenter"):
            pose = pose if pose in deck["poses"] else ("point" if n%2 else "explain")
        elif pose not in deck["poses"] and deck["host"]:
            deck["poses"][pose] = [dict(src=data_image(pose),ms=1000)]
        if layout in ("duo","result","hero"):
            for bird in ("mail","fly"):
                if bird not in assets:assets[bird]=data_image(bird)
        prop=match(RULES["props"], title+voice,"bulb")
        if prop not in assets:assets[prop]=data_image(prop)
        if layout=="layers":
            for scene_name in ("garden","sunset"):
                if scene_name not in assets:assets[scene_name]=data_image(scene_name)
        levels=row["levels"]
        step=max(1,len(levels)//64)
        peaks=[float(max(levels[j:j+step])) for j in range(0,len(levels),step)]
        peak=max(peaks,default=0) or 1
        pictures=direction.get("pictures") or RULES["layout_props"].get(layout,[])
        values=direction.get("values",[])
        tiles=[]
        for k,label in enumerate(labels):
            icon=match(RULES["icons"],label,["sparkles","wand","bookmark","file-check","stack","tool"][k])
            if icon not in assets:assets[icon]=get("tabler/"+icon)
            picture=pictures[k] if k<len(pictures) else ""
            if picture and picture not in assets:assets[picture]=data_image(picture)
            tiles.append(dict(text=label,icon=icon,picture=picture))
        key=direction.get("asset")
        if key and layout=="evidence":
            if key not in story.get("imported_images",{}):
                raise ValueError("请先把真实界面导入当前作品")
            if key not in assets:assets[key]=get(key)
        elif layout=="evidence":
            raise ValueError("真实界面必须指向已导入的本地图片")
        import captions as phrasing
        starts=phrasing.cues(voice,labels,direction,row.get("clock"),row["frames"]/fps)
        cuts.append(dict(anchors=direction.get("anchors",[]),cueTimes=starts,clockSource="whisper" if row.get("clock") else "estimate",start=row["start"]/fps,seconds=row["frames"]/fps,scene=index+1,beat=n+1,
                         room=room,layout=layout,pose=pose,reaction=RULES["reactions"].get(pose,pose) if not story.get("custom_presenter") else "explain",values=values,title=title,items=tiles,asset=key,prop=prop,levels=[round(x/peak,2) for x in peaks],
                         accent=direction.get("accent",""),side=direction.get("side","right" if (index+n)%2 else "left")))


def review(deck):
    cuts=[c for s in deck["slides"] for c in s.get("cuts",[])]
    policy=RULES["quality"]
    stats={k:len({c[k] for c in cuts if c[k]}) for k in ("layout","room","pose")}
    alerts=[]
    for i,cut in enumerate(cuts):
        if cut.get("anchors") and not cut.get("cueTimes"):alerts.append(f"镜头 {i+1} 的逐项口播时间不足或触发词未匹配，已取消轮播")
        if cut["seconds"]<policy["min_cut_seconds"]:alerts.append(f"镜头 {i+1} 过短")
        if i>=policy["max_same_layout"] and len({c["layout"] for c in cuts[i-policy["max_same_layout"]:i+1]})==1:
            alerts.append(f"镜头 {i+1} 连续同构图")
    if len(cuts)>=16:
        for key in stats:
            if stats[key]<policy["minimum_"+key+"s"]:alerts.append(key+" 变化不足")
    return dict(summary=stats,alerts=alerts,cuts=cuts,max_static_seconds=RULES["motion"]["max_static_seconds"])


def insert(html):
    css=(HERE/"stage.css").read_text("utf-8-sig")
    js=(HERE/"stage.js").read_text("utf-8-sig")
    return html.replace("</style>",css+"</style>",1).replace("</script></html>",js+"</script></html>")
