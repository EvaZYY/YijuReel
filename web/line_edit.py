"""Sentence-level edits. A take is staged separately and applied only after confirmation."""
import hashlib
import json
import math
from pathlib import Path
import re
import secrets
import shutil
import sys

SKILLS=Path(__file__).resolve().parents[1]/".agents/skills"
def read(path):
    return json.loads(path.read_text("utf-8-sig"))

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def key(i,j):
    return f"{i:03}-{j:02}"

def clock(parent,i,j,voice):
    path=parent/"word-clock.json"
    if not path.exists():return None
    import captions
    return captions.clock_for(parent,i,j,voice,read(path))

def lines(parent):
    if not all((parent/f).is_file() for f in ("story.json","deck-plan.json","audit.json","video.mp4","originals/shots.json")):
        return []
    story=read(parent/"story.json")
    if not story.get("directed"):return []
    output=[]
    for row in read(parent/"audit.json")["timeline"]:
        i,j=row["scene"],row["beat"]
        scene=story["scenes"][i-1]
        beat=scene["beats"][j-1]
        voice=beat["voice"]
        start,end=row["start"],row["end"]
        breaks=[0]
        times=clock(parent,i,j,voice)
        if times:
            for hit in re.finditer(r'[。！？!?]+[”」）’"]*\s*',voice):
                pos=hit.end()
                if pos<len(voice) and times[pos]-times[breaks[-1]]>.22 and end-start-times[pos]>.22:
                    breaks.append(pos)
        breaks.append(len(voice))
        if times and beat.get("sentence_ends"):breaks=[0]+beat["sentence_ends"]
        for a,b in zip(breaks,breaks[1:]):
            subtitle=next((e["text"] for e in beat.get("subtitle_edits",[]) if e["lo"]==a and e["hi"]==b),voice[a:b])
            output.append(dict(scene=i,beat=j,lo=a,hi=b,text=voice[a:b],caption=subtitle,headline=scene["headline"],
                          start=round(start+times[a],3) if a else start,
                          end=round(start+times[b],3) if b<len(voice) else end))
    return output

def prepare(job,parent,req,progress,ask,save,short,run):
    scope=req.get("scope","line")
    i=req.get("scene")
    if scope not in ("scene","line") or type(i)!=int:raise ValueError("请选择要修改的片段")
    whole=scope=="scene"
    selected=[r for r in lines(parent) if r["scene"]==i and
              (whole or (r["beat"],r["lo"],r["hi"])==(req.get("beat"),req.get("lo"),req.get("hi")))]
    if not selected:raise ValueError("找不到对应片段，请重新打开作品")
    row=selected[0]
    j,a,b=row["beat"],row["lo"],row["hi"]
    story=read(job/"story.json")
    scene=story["scenes"][i-1]
    beat=scene["beats"][j-1]
    text=beat["voice"]
    slide=read(job/"deck-plan.json")["slides"][i-1]
    source=job/"audio"/(key(i,j)+".wav")
    def note(k):
        v=req.get(k,"")
        return short(v,600) if v else ""
    visual=note("visual")
    voice="" if whole else note("voice")
    speed=1.0 if whole else float(req.get("speed",1))
    if not .7<=speed<=1.6:raise ValueError("请选择 0.7 至 1.6 倍的相对语速")
    new_caption=row["caption"] if whole else short(req.get("caption",row["caption"]),180)
    audio=bool(voice or speed!=1)
    if not (visual or audio or new_caption!=row["caption"]):raise ValueError("请至少修改一项")
    if new_caption!=row["caption"]:
        edits=[v for v in beat.get("subtitle_edits",[]) if (v["lo"],v["hi"])!=(a,b)]
        if new_caption!=text[a:b]:edits.append(dict(lo=a,hi=b,text=new_caption))
        if edits:beat["subtitle_edits"]=edits
        else:beat.pop("subtitle_edits",None)
    # Keep phrase boundaries stable through changes of speaking speed.
    if audio:
        beat["sentence_ends"]=[r["hi"] for r in lines(parent) if r["scene"]==i and r["beat"]==j]
    indices=range(len(scene["beats"])) if whole else [j-1]
    directions={}
    if visual or voice:
        progress("AI 正在按修改意见编排片段")
        payload=dict(voice_note=voice,visual_note=visual,selected=text[a:b],caption=new_caption,
                     context=[scene["beats"][n]["voice"] for n in indices])
        instruction='只返回 JSON 对象。'
        if voice:
            instruction+=' spoken 仅返回 selected 的普通话配音读法，按语音意见优化读音或断句，保留原意，没要求改词就沿用原文；不要前后文或解释。pace 为相对语速 0.8 至 1.2，默认 1。'
        if visual:
            sys.path.insert(0,str(SKILLS/"yijureel-director"))
            import director
            payload.update(current=[slide["directions"][n] for n in indices],rules=director.RULES)
            instruction+=' directions 为按 visual_note 修改后的镜头数组，须与 current 一一对应，保留片段原意。每镜返回 layout、room、pose、side、title、items、anchors，可选 pictures、values。side 仅允许 left 或 right。遵守 layout_items 数量。标题 ≤20 字，每项 ≤12 字，anchors 为空或按顺序逐字摘自对应 context，和 items 等长。不要用 art 和 evidence。'
        answer=ask(job,instruction,payload)
        if visual:
            hints=answer.get("directions",[])
            if isinstance(hints,list):
                for hint,prior in zip(hints,payload["current"]):
                    if isinstance(hint,dict) and hint.get("side") not in ("left","right"):
                        hint["side"]="left" if prior.get("side")=="left" else "right"
            director.validate_directions({"directions":hints},len(indices),{})
            for n,h in zip(indices,hints):
                if h["layout"] in ("art","evidence"):raise ValueError("画面方案未使用内置构图，请重试")
                directions[n]={k:h[k] for k in ("layout","room","pose","side","title","items","anchors","pictures","values") if k in h}
    if audio:
        times=clock(job,i,j,text)
        if (a or b<len(text)) and (not times or times[b]-times[a]<.08):
            raise ValueError("选区过短，暂时无法单独配音")
        options=dict(settings=story["narration"],left=times[a] if a else None,right=times[b] if b<len(text) else None)
        if voice:
            pace=speed if speed!=1 else max(.8,min(1.2,float(answer.get("pace",1))))
            spoken=short(answer["spoken"],min(100,(b-a)*2+8))
            options.update(spoken=spoken,pace=pace)
        else:options.update(speedOnly=speed)
        save(job/"take.json",options)
        shutil.copyfile(source,job/"source.wav")
        progress("正在重录这句口播" if voice else "正在调整原声速度")
        run([sys.executable,"-B","-X","utf8",str(Path(__file__).resolve()),str(job)],timeout=900)
    save(job/"story.json",story)
    if audio or directions:
        update_timing(job,story,i,j,directions,audio,progress,save,run)
    selection=dict(parent=parent.name,scene=i,beat=None if whole else j,lo=a,hi=b,
                   at=row["start"],captionsOnly=not (audio or visual),mode=scope)
    save(job/"selection.json",selection)
    return selection

def update_timing(job,story,i,j,directions,audio,progress,save,run):
    sys.path.insert(0,str(SKILLS/"industry-brief/scripts"))
    import edition
    from voice import project_cache
    import os
    deck=read(job/"deck-plan.json")
    slide=deck["slides"][i-1]
    scene=story["scenes"][i-1]
    original=read(job/"previous"/"originals"/"shots.json")
    shots=[r for r in original["shots"] if r["scene"]==i]
    fps=original["fps"]
    start=0
    offset=0
    events=[]
    for n,(shot,beat) in enumerate(zip(shots,scene["beats"])):
        old=shot["frames"]/fps
        duration=old
        voice=beat["voice"]
        hint=slide["directions"][n]
        changed=n in directions or (audio and n+1==j)
        if changed:
            previous=edition.phrasing.cues(voice,hint["items"],hint,clock(job,i,n+1,voice),old)
            if n in directions:
                hint=slide["directions"][n]=directions[n]
            if audio and n+1==j:
                progress("同步口播、字幕和动效")
                name=key(i,j)
                wav=job/"audio"/(name+".wav")
                shutil.copyfile(job/"preview.wav",wav)
                takes=job/"audio"/"takes.json"
                if takes.exists():save(takes,dict(read(takes),**{name:"reviewed:"+digest(wav)}))
                levels=job/"audio"/"levels.json"
                if levels.exists():
                    import speech
                    save(levels,dict(read(levels),**{name:dict(after=speech.loudness(wav),reviewed=True)}))
                checkpoint=Path(os.environ.get("YIJUREEL_WHISPER",project_cache()/"whisper-base-asr"))
                if (checkpoint/"model.safetensors").exists():
                    run([sys.executable,"-B","-X","utf8",str(SKILLS/"yijureel-captions/align.py"),str(job),str(checkpoint)],timeout=1200)
                elif (job/"word-clock.json").exists():
                    data=read(job/"word-clock.json")
                    data.pop(name,None)
                    save(job/"word-clock.json",data)
                _,levels=edition.speech_frames(wav,True)
                duration=(len(levels)+round(fps*beat.get("hold_after_seconds",0)))/fps
            now=edition.phrasing.cues(voice,hint["items"],hint,clock(job,i,n+1,voice),duration)
        for event in slide.get("events",[]):
            t=event["start"]-start
            if not -.00001<=t<old-.00001:continue
            if changed and event["sound"]=="click" and any(abs(t-u)<.04 for u in previous[1:]):continue
            events.append(dict(event,start=offset+max(0,t)*duration/old))
        if changed:
            for t in now[1:]:
                if all(abs(e["start"]-offset-t)>.12 for e in events):
                    events.append(dict(start=offset+t,sound="click"))
        start+=old
        offset+=duration
    slide["events"]=sorted(events,key=lambda e:e["start"])
    save(job/"deck-plan.json",deck)

def sample_bounds(job,selection,save):
    shots=read(job/"originals"/"shots.json")
    fps=shots["fps"]
    selected=[s for s in shots["shots"] if s["scene"]==selection["scene"] and
              (not selection["beat"] or s["beat"]==selection["beat"])]
    start=0.
    end=sum(s["frames"] for s in selected)/fps
    if selection["beat"]:
        t=selected[0]
        a,b=selection["lo"],selection["hi"]
        times=clock(job,t["scene"],t["beat"],t["voice"])
        if a or b<len(t["voice"]):
            if not times:raise ValueError("这句话缺少有效的对齐时间")
            start=times[a]
            if b<len(t["voice"]):end=times[b]
    if end-start<.08:raise ValueError("片段过短，请换一句重试")
    at=sum(s["frames"] for s in shots["shots"] if (s["scene"],s["beat"])<(selected[0]["scene"],selected[0]["beat"]))/fps
    selection.update(start=start,duration=end-start,at=at+start)
    save(job/"selection.json",selection)


def synth(job):
    sys.path.insert(0,str(SKILLS/"industry-brief/scripts"))
    import voice
    import numpy as np
    import soundfile as sf
    config=read(job/"take.json")
    left,right=config["left"],config["right"]
    base,rate=sf.read(job/"source.wav")
    if base.ndim!=1:raise ValueError("原声采样格式不匹配")
    def audible(x):
        return np.flatnonzero(abs(x)>max(12/32768,abs(x).max()*.009))
    nz=audible(base)
    offset=max(0,nz[0]-480)
    a=0 if left is None else min(len(base),offset+round(left*rate))
    b=len(base) if right is None else min(len(base),offset+round(right*rate))
    if b-a<rate*.065:raise ValueError("选区过短，请扩大选区")
    if "speedOnly" in config:
        import subprocess
        trim=f"atrim=start_sample={a}:end_sample={b}"
        subprocess.run(["ffmpeg","-v","error","-y","-i",str(job/"source.wav"),"-af",
                        trim+f',asetpts=PTS-STARTPTS,atempo={config["speedOnly"]}',"-c:a","pcm_s16le",str(job/"preview.wav")],check=True)
    else:
        settings=config["settings"].copy()
        settings["speed"]=float(settings.get("speed",1.25))*config["pace"]
        words=config["spoken"]
        model=voice.local_qwen()
        raw=job/"raw.wav"
        for _ in range(3):
            voice.speech.write_audio(raw,*next(voice.speech.batch(model,[words],settings,1+secrets.randbelow(1000000))))
            duration=sf.info(raw).duration
            if max(.25,len(words)/18)<duration<min(29,max(3,len(words)*.46)):break
        else:raise ValueError("重录时长异常，请换一种说法或扩大选区")
        voice.speech.level(raw,job/"preview.wav")
    if left is None and right is None:return
    take,sr=sf.read(job/"preview.wav")
    if sr!=rate:raise ValueError("原声采样格式不匹配")
    if "speedOnly" not in config:
        nz=audible(take)
        take=take[max(0,nz[0]-240):nz[-1]+720].copy()
    fade=min(round(rate*.006),len(take)//3)
    if a:take[:fade]*=np.linspace(0,1,fade)
    if b<len(base):take[-fade:]*=np.linspace(1,0,fade)
    sf.write(job/"preview.wav",np.concatenate([base[:a],take,base[b:]]),rate,subtype="PCM_16")


if __name__=="__main__":
    synth(Path(sys.argv[1]))
