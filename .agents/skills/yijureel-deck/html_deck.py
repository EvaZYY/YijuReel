"""Compile a declarative scene plan into an offline, narrated HTML presentation."""
import base64
import json
import re
import sqlite3
import subprocess
import sys
import wave
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
import edition

HERE=Path(__file__).resolve().parent
SKILLS=HERE.parent
sys.path.insert(0,str(SKILLS/"yijureel-shot-assets"))
import shot_assets
sys.path.insert(0,str(SKILLS/"yijureel-director"))
import director
TAGS=set("svg g rect circle ellipse line polygon polyline path text image animate animateTransform".split())
ATTRS=set("viewBox x y width height cx cy r rx ry x1 y1 x2 y2 points d fill stroke stroke-width stroke-linecap stroke-linejoin stroke-dasharray stroke-dashoffset opacity fill-opacity stroke-opacity font-size font-weight text-anchor dominant-baseline transform attributeName type from to by values keyTimes begin dur repeatCount href".split())
ANIMATED=set("x y x1 y1 x2 y2 width height cx cy r rx ry points d opacity fill fill-opacity stroke stroke-opacity stroke-width stroke-dashoffset transform".split())

def read(path):
    return json.loads(path.read_text(encoding="utf8"))

def uri(data,mime):
    return "data:"+mime+";base64,"+base64.b64encode(data).decode()

def timing(story,out):
    timestamps=edition.clocks(out)
    clock=0
    rows=[]
    for i,scene in enumerate(story["scenes"],1):
        for j,b in enumerate(scene["beats"],1):
            speech,levels=edition.speech_frames(out/"audio"/f"{i:03}-{j:02}.wav",True)
            hold=round(edition.FPS*b.get("hold_after_seconds",0))
            frames=len(levels)+hold
            rows.append(dict(clock=edition.phrasing.clock_for(out,i,j,b["voice"],timestamps),breaks=b.get("subtitle_breaks"),scene=i,beat=j,start=clock,frames=frames,speech=speech,levels=levels,voice=b["voice"]))
            clock+=frames
    return rows

def asset_reader(db):
    cache={}
    def get(key):
        if key not in cache:
            row=db.execute("SELECT bytes,format FROM asset WHERE id=?",(key,)).fetchone()
            if not row or row[1] not in ("png","jpg","jpeg","webp"):raise ValueError("素材库中找不到图像 "+key)
            cache[key]=uri(row[0],"image/"+row[1].replace("jpg","jpeg"))
        return cache[key]
    return get

def artwork(raw,get,rules):
    if len(raw)>100000 or "<!" in raw:raise ValueError("SVG 格式不受支持")
    svg=ET.fromstring(raw)
    labels=0
    for node in svg.iter():
        node.tag=node.tag.removeprefix("{http://www.w3.org/2000/svg}")
        if node.tag not in TAGS:raise ValueError("不支持的图解元素 "+node.tag)
        for k,v in list(node.attrib.items()):
            if k not in ATTRS: del node.attrib[k];continue
            if any(ch in v for ch in "<>&\\") or "url(" in v.lower():raise ValueError("图解只支持本地素材和颜色")
            if k=="href":
                if node.tag!="image" or not v.startswith("asset:"):raise ValueError("无效图像引用")
                node.set(k,get(v[6:]))
        if node.tag.startswith("animate") and node.get("attributeName") not in ANIMATED:raise ValueError("无效动画属性")
        if node.tag=="text":
            labels+=1
            if len((node.text or "").strip())>rules["label_chars"]:raise ValueError("图解标签过长")
    if svg.tag!="svg" or len(list(svg.iter()))>rules["max_shapes"] or labels>rules["max_labels"]:raise ValueError("图解超出配置预算")
    svg.set("viewBox","0 0 760 350")
    svg.set("xmlns","http://www.w3.org/2000/svg")
    return ET.tostring(svg,encoding="unicode",short_empty_elements=False)

def write_srt(path,slides):
    def stamp(t):
        seconds,ms=divmod(round(t*1000),1000)
        minutes,seconds=divmod(seconds,60)
        hours,minutes=divmod(minutes,60)
        return f"{hours:02}:{minutes:02}:{seconds:02},{ms:03}"
    entries=[]
    for slide in slides:
        for c in slide["captions"]:
            entries.append(f"{len(entries)+1}\n{stamp(c['start'])} --> {stamp(c['end'])}\n{c['text'].strip()}\n")
    path.write_text("\n".join(entries),encoding="utf-8-sig")


def compile_deck(story,out,size,tmp,plates=None,scene_number=None,beat_number=None,skip_capture=False):
    rules=read(HERE/"rules.json")
    plan=read(out/"deck-plan.json")["slides"]
    parts_plan=out/"shot-assets.json"
    scene_cards={p["scene"]:p["card"] for p in read(parts_plan)["scenes"]} if parts_plan.exists() else {}
    if len(plan)!=len(story["scenes"]):raise ValueError("图解数量与定稿段落不一致")
    rows=timing(story,out)
    fps=edition.FPS
    chunk=edition.RATE//fps
    pcm=[]
    for idx,row in enumerate(rows):
        samples=np.pad(row["speech"],(0,row["frames"]*chunk-len(row["speech"])))
        wav=tmp/f"deck-{idx}.wav"
        with wave.open(str(wav),"wb") as f:
            f.setparams((1,2,edition.RATE,0,"NONE","not compressed"));f.writeframes(samples.astype("<i2").tobytes())
        pcm.append(samples.astype("<i2").tobytes())
    mp3=subprocess.run(["ffmpeg","-v","error","-f","s16le","-ar",str(edition.RATE),"-ac","1","-i","pipe:0","-f","mp3","-b:a","80k","pipe:1"],input=b"".join(pcm),capture_output=True,check=True).stdout
    palette=dict(rules["palette"])
    if story.get("reference_style"):
        accent=read(out/story["reference_style"])["style"].get("accent","")
        if re.fullmatch("#[a-fA-F0-9]{6}",accent):palette["accent"]=accent
    nframes=sum(r["frames"] for r in rows)
    deck=dict(customHost=bool(story.get("custom_presenter")),title=story["title"],w=size[0],h=size[1],duration=nframes/fps,palette=palette,
              safe=rules["subtitle_safe_fraction"]*100,slides=[],backdrops={},chapters=[],audio=uri(mp3,"audio/mpeg"),
              hostName="自定义主持人" if story.get("custom_presenter") else "星眸书伴",
              host=uri((out/"presenter.png" if story.get("custom_presenter") else SKILLS/"industry-brief/assets/host.png").read_bytes(),"image/png") if rules["host"] else "")
    options=story.get("materials",{})
    tutorial=any(term in story["title"] for term in rules["atelier_keywords"])
    studio=options.get("set","atelier" if tutorial else "catalog")=="atelier" and options.get("mode","auto")=="auto" and not options.get("background") and not story.get("reference_style")
    if story.get("directed"):
        studio=False
    if studio:
        deck["backdrops"]["atelier"]=uri((HERE/"atelier.webp").read_bytes(),"image/webp")
    deck["poses"]={}
    if rules["host"]:
        for pose in ("explain","point","result"):
            if story.get("custom_presenter"):
                animation=out/"presenter-poses"/pose/"frames.json"
                if animation.is_file():
                    deck["poses"][pose]=[{"src":uri((animation.parent/f"{n}.webp").read_bytes(),"image/webp"),"ms":ms}
                                         for n,ms in enumerate(read(animation))]
            else:
                deck["poses"][pose]=[{"src":uri((HERE/f"host-{pose}.webp").read_bytes(),"image/webp"),"ms":1000}]
    cue_file=out/"visual-brief.json"
    cue_pages={p["scene"]:p.get("cues",[]) for p in read(cue_file)["scenes"]} if cue_file.is_file() else {}
    caption_warnings=[]
    db=sqlite3.connect((SKILLS/"yijureel-materials/assets/catalog.sqlite").as_uri()+"?mode=ro",uri=True)
    try:
        get=shot_assets.reader(out,asset_reader(db))
        deck["readability"]=rules["content_service"]["readability"]
        deck["texture"]=get(rules["texture"])
        for i,s in enumerate(plan,1):
            if not 0<len(s["title"])<=rules["title_chars"]:raise ValueError("分镜标题超出字数")
            parts=[r for r in rows if r["scene"]==i]
            captions=[]
            for r in parts:
                pages,cuts=edition.display_pages(story["scenes"][i-1]["beats"][r["beat"]-1],story.get("style",{}).get("caption_chars",18),r["levels"],r["clock"])
                for text,a,b in zip(pages,cuts,cuts[1:]+[len(r["levels"])]):
                    captions.append(dict(text=text,start=(r["start"]+a)/fps,end=(r["start"]+b)/fps))
                    needed=len(re.sub(r"[\W_]","",text))/rules["content_service"]["readability"]["caption_characters_per_second"]
                    if (b-a+1)/fps<needed:
                        caption_warnings.append(dict(scene=i,text=text,seconds=round((b-a)/fps,2),reason="字幕停留偏短"))
            theme=s.get("theme","field")
            composition=s.get("composition","presenter-right")
            if theme not in rules["themes"] or composition not in rules["compositions"]:raise ValueError("未知的课件配色或构图")
            colors=dict(rules["themes"][theme])
            if story.get("reference_style"):colors["accent"]=palette["accent"]
            chapter=s.get("chapter") or s["title"]
            if not deck["chapters"] or deck["chapters"][-1]!=chapter:
                deck["chapters"].append(chapter)
            chapter_index=len(deck["chapters"])-1
            stage=s.get("stage","detail")
            if stage not in rules["staging"]["modes"]:raise ValueError("未知的镜头层次")
            backdrop=None
            if studio:
                backdrop="atelier"
            elif plates:
                folder,count=plates
                tone="dark" if theme=="blueprint" else "light"
                backdrop=f"{chapter_index%count}-{tone}.jpg"
                if backdrop not in deck["backdrops"]:
                    deck["backdrops"][backdrop]=uri((folder/backdrop).read_bytes(),"image/jpeg")
            deck["slides"].append(dict(theme=theme,composition=composition,colors=colors,title=s["title"],icon=get(s["icon"]),svg=artwork(s["svg"],get,rules),start=parts[0]["start"]/fps,captions=captions,chapter=chapter_index,backdrop=backdrop,stage=stage))
            deck["slides"][-1]["card"]=s.get("card",scene_cards.get(i,""))
            deck["slides"][-1]["gestures"]=[dict(start=c["start"],pose="result" if c.get("sound")=="resolve" or j==len(cue_pages[i])-1 else "point") for j,c in enumerate(cue_pages.get(i,[]))]
            if story.get("directed"):
                director.compile_scene(deck,story,s,parts,fps,get)
        selected=set([rules["texture"],*(s["icon"] for s in plan)])
        if story.get("directed"):
            report=director.review(deck)
            shot_assets.write_json(out/"direction.json",report)
            selected.update("tabler/"+tile["icon"] for cut in report["cuts"] for tile in cut["items"])
        if plates:
            for plate in read(plates[0]/"selection.json")["plates"]:
                selected.update(v for v in plate.values() if v)
        resources=[dict(title="午后版画工作室",source="本项目生成的独立工作室背景",license="项目随包美术")] if studio else []
        if story.get("directed"):
            resources.append(dict(title="纸鹤与工作室场景",source="本项目生成的独立美术",license="项目随包美术"))
        for key in sorted(selected):
            row=db.execute("SELECT pack,source,sha256 FROM asset WHERE id=?",(key,)).fetchone()
            if row:
                resources.append(dict(asset=key,pack=row[0],source=row[1],sha256=row[2],license="MIT" if key.startswith("tabler/") else "CC0-1.0" if key.startswith(("kenney/","haven/")) else "见随包素材许可清单"))
        shot_assets.write_json(out/"stage-assets.json",resources)
    finally:db.close()
    write_srt(out/"captions.srt",deck["slides"])
    shot_assets.write_json(out/"subtitle-readability.json",caption_warnings)
    html=(HERE/"deck.html").read_text("utf8").replace("__PAYLOAD__",json.dumps(deck,ensure_ascii=False).replace("<","\\u003c"))
    if story.get("directed"):
        html=director.insert(html)
    pending_html=tmp/"deck-preview.tmp"
    pending_html.write_text(html,encoding="utf8")
    pending_html.replace(out/"deck.html")
    if skip_capture:return rows
    selected=[r for r in rows if not scene_number or
              (r["scene"]==scene_number and (not beat_number or r["beat"]==beat_number))]
    first=selected[0]["start"]
    count=sum(r["frames"] for r in selected)
    subprocess.run(["node",str(HERE/"capture.mjs"),str(out/"deck.html"),str(tmp/"canvas.mp4"),*map(str,(*size,count,fps,first))],check=True)
    if scene_number:
        report=read(out/"readability.json")
        shot_assets.write_json(out/"readability.json",dict(report,checked_scene=scene_number))
    for row in selected:
        row["capture_start"]=row["start"]-first
    return rows

def shot(tmp,number,rows):
    row=rows[number-1]
    dest=tmp/f"shot-{number:04}.mkv"
    subprocess.run(["ffmpeg","-v","error","-y","-ss",str(row.get("capture_start",row["start"])/edition.FPS),"-i",str(tmp/"canvas.mp4"),"-i",str(tmp/f"deck-{number-1}.wav"),"-map","0:v","-map","1:a","-t",str(row["frames"]/edition.FPS),"-c:v","libx264","-preset","veryfast","-c:a","pcm_s16le",str(dest)],check=True)
    return dest
