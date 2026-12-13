"""Paper studio and dark diagram shots for the narrated edition."""
import math
import re
import subprocess
import wave
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

FPS, RATE = 30, 24000
BLACK, WHITE, GREEN = "#101A17", "#F7F4E9", "#73EEA2"
PAPER, BROWN = "#F6E9D7", "#47372F"
ACTOR = Path(__file__).resolve().parents[1] / "assets" / "host.png"


@lru_cache(maxsize=48)
def font(size, bold=False):
    face = ImageFont.truetype(str(ACTOR.parent/"NotoSansSC.ttf"),size)
    face.set_variation_by_axes([700 if bold else 400])
    return face


def wrap(words, face, width):
    rows, row = [], ""
    for ch in words:
        if row and (ch == "\n" or face.getlength(row + ch) > width):
            rows.append(row)
            row = ""
        if ch != "\n":
            row += ch
    return rows + ([row] if row else [])


def label(d, box, words, size, color, bold=True, center=False):
    x, y, w, h = box
    while size >= 14:
        face = font(size, bold)
        rows = wrap(words, face, w)
        gap = int(size*1.32)
        orphan = len(rows)>1 and len(rows[-1].strip())==1 and size>18
        if rows and len(rows)*gap <= h and not orphan:
            for i, row in enumerate(rows):
                d.text((x+w/2 if center else x, y+i*gap), row, font=face, fill=color,
                       anchor="mt" if center else "lt")
            return
        size -= 2
    raise ValueError("Shorten screen text: " + words)


@lru_cache(maxsize=24)
def actor(size, mouth):
    with Image.open(ACTOR) as im:
        face = im.convert("RGBA")
    if mouth:
        cy = int(face.height*.631)
        cx = int(face.width*.609)
        ImageDraw.Draw(face).ellipse((cx-6, cy-mouth, cx+6, cy+mouth),fill="#865344")
    return face.resize((size,size), Image.Resampling.LANCZOS)


def background(size, dark):
    w,h = size
    rng = np.random.default_rng(39)
    base = np.array((17,27,24) if dark else (246,234,214))
    paper = rng.normal(0,1.6,(h,w,1)) + np.linspace(1,-6,h)[:,None,None]
    img = Image.fromarray(np.clip(base+paper,0,255).astype("uint8"))
    d = ImageDraw.Draw(img)
    if dark:
        for x in range(0,w,52):
            d.line((x,0,x,h),fill="#1C2823")
        for y in range(0,h,52):
            d.line((0,y,w,y),fill="#1C2823")
    else:
        d.rounded_rectangle((16,16,w-17,h-17),radius=19,outline="#B6A792",width=2)
    return img


def studio_layout(img, setting):
    w,h = img.size
    tall = h>w
    available = min(w*.77,h*.44) if tall else min(h*.68,w*.4)
    size = int(available * (.88 if setting=="shelf" else 1))
    right = setting == "shelf" and not tall
    x = int(w*.12 if tall else w*(.54 if right else .06))
    y = int(h*.43 if tall else h*.21)
    return size, right, x, y


def studio_furniture(img, setting):
    d = ImageDraw.Draw(img)
    size, _, x, y = studio_layout(img,setting)
    # A reading desk, shelving and stacked books ground the character in a setting.
    desk = y+size-4
    if setting=="shelf":
        for ky in (.15,.56):
            by=y+int(size*ky)
            for j in range(9):
                bx=x+size*.66+j*12
                d.rounded_rectangle((bx,by+10+(j%3)*8,bx+10,by+61),2,fill=("#C4B09B","#B6BAA2","#C8B697")[j%3])
            d.line((x+size*.62,by+62,x+size*.66+113,by+62),fill="#AC9581",width=4)
    elif setting=="monitor":
        bx=max(32,x-36)
        by=y+size*.50
        d.rounded_rectangle((bx,by,bx+size*.44,by+size*.34),9,fill="#928679")
        d.rectangle((bx+7,by+7,bx+size*.44-7,by+size*.34-8),fill="#344942")
        for j in range(3):
            d.line((bx+12+j*6,by+20+j*17,bx+size*.32,by+20+j*17),fill="#9BBC9C",width=5)
        d.line((bx+size*.20,by+size*.34,bx+size*.20,desk),fill="#928679",width=6)
    else:
        by=desk-9
        for j,col in enumerate(("#A48069","#B5AE92","#ADB8A1")):
            bx=x-17+j*4
            d.rounded_rectangle((bx,by-j*11,bx+83,by+7-j*11),3,fill=col)
    d.rectangle((31,desk,img.width-32,desk+7),fill="#A58970")


def studio(img, shot, phase, mouth, accent=None):
    w,h = img.size
    tall = h>w
    size,right,x,y = studio_layout(img,shot.get("setting","desk"))
    d = ImageDraw.Draw(img)
    character = actor(size,mouth)
    img.paste(character,(x,y+int(2*math.sin(phase*3))),character)
    left,top,width = (46,int(h*.15),w-92) if tall else (int(w*(.07 if right else .49)),int(h*.27),int(w*.43))
    label(d,(left,top,width,160 if tall else 110),shot["focus"],52 if tall else 42,BROWN)
    d.line((left,top+(161 if tall else 114),left+int(60+75*min(1,phase*2)),top+(161 if tall else 114)),fill=accent or "#BC6542",width=5)
    if shot.get("labels"):
        label(d,(left,top+(186 if tall else 135),width,106),"  ·  ".join(shot["labels"]),26,"#675647",False)


def diagram(img, shot, progress, envelope, accent=GREEN):
    w,h = img.size
    tall = h>w
    d = ImageDraw.Draw(img)
    left = 54
    label(d,(left,int(h*.15),w-2*left,int(h*.21)),shot["focus"],52 if tall else 40,WHITE)
    items = shot["labels"]
    if not 1 <= len(items) <= 4:
        raise ValueError("Use one to four short diagram labels")
    mode = shot["kind"]
    top = int(h*(.36 if tall else .42))
    active = min(len(items)-1,int(progress*len(items)))
    if mode == "compare":
        if len(items) != 2:
            raise ValueError("compare requires two labels")
        gap = 16
        width = (w-2*left-gap)//2
        height = int(h*.25)
        for i, text in enumerate(items):
            x = left + i*(width+gap)
            selected = i == int(progress >= .5)
            d.rounded_rectangle((x,top,x+width,top+height),16,fill="#24352D",
                                outline=accent if selected else "#758077",width=4)
            label(d,(x+12,top+height*.29,width-24,height*.65),text,
                  30 if tall else 26,WHITE,center=True)
    elif mode == "library":
        gap = 14
        width = (w-2*left-(len(items)-1)*gap)//len(items)
        height = int(h*.26)
        for i,word in enumerate(items):
            x = left+i*(width+gap)
            y = top-int(6*max(0,1-abs(progress*len(items)-i)))
            d.rounded_rectangle((x,y,x+width,y+height),12,fill="#EEE6D7",outline=accent if i==active else "#738579",width=3)
            cy=y+height//3
            if i%3==0:
                side=min(width//2,height//2)
                thumb=actor(side,0)
                img.paste(thumb,(x+(width-side)//2,cy-side//2),thumb)
            elif i%3==1:
                for k in range(3):
                    bx=x+width*(.23+k*.20)
                    bar=height*(.12+.07*k)
                    d.rectangle((bx,cy+height*.16-bar,bx+width*.12,cy+height*.16),fill="#448362")
            else:
                d.rounded_rectangle((x+width*.20,cy-height*.14,x+width*.80,cy+height*.14),5,outline=BROWN,width=3)
                d.line((x+width*.22,cy-height*.06,x+width*.78,cy-height*.06),fill=BROWN,width=2)
            label(d,(x+5,y+height*.69,width-10,height*.28),word,24,BROWN,center=True)
    elif mode == "mix":
        row = 93 if tall else 52
        for i,word in enumerate(items):
            yy = top+i*row
            label(d,(left,yy,128,row),word,24,WHITE)
            x0,x1 = left+145,w-left
            d.line((x0,yy+16,x1,yy+16), fill="#34443B",width=2)
            for j in range(57):
                xx=x0+(x1-x0)*j/57
                amp=2+16*envelope[min(len(envelope)-1,j*len(envelope)//57)] if i==0 else 2+12*(j%19==0)
                d.line((xx,yy+16-amp,xx,yy+16+amp),fill=accent if j/57<progress else "#586D5C",width=3)
            xx=x0+(x1-x0)*progress
            d.ellipse((xx-4,yy+12,xx+4,yy+20),fill=WHITE)
    elif mode == "timeline":
        row=70 if tall else 42
        for i,word in enumerate(items):
            yy=top+i*row
            label(d,(left,yy,104,row),word,20,WHITE)
            x0,x1=left+110,w-left
            d.rounded_rectangle((x0,yy,x1,yy+row*.67),5,fill="#25352E")
            start=(0,.25,.58,.78)[i]
            end=(1,.58,.78,1)[i] if i>0 else 1
            d.rounded_rectangle((x0+start*(x1-x0),yy+3,x0+end*(x1-x0),yy+row*.67-3),4,fill=("#709A83","#BDAC89","#659AB0","#CE987E")[i])
        play=x0+progress*(x1-x0)
        d.line((play,top-6,play,top+len(items)*row-6),fill=WHITE,width=3)
    else:
        vertical = tall
        gap = 20
        width = w-2*left if vertical else (w-2*left-gap*(len(items)-1))//len(items)
        height = 92 if tall else 91
        for i,word in enumerate(items):
            x = left if vertical else left+i*(width+gap)
            y = top+i*(height+gap) if vertical else top
            if i:
                d.line((x+width/2,y-gap,x+width/2,y) if vertical else (x-gap,y+height/2,x,y+height/2),fill=accent,width=2)
            fill = accent if i==active else "#24352D"
            d.rounded_rectangle((x,y,x+width,y+height),12,fill=fill)
            label(d,(x+9,y+height//3,width-18,height//2),word,26,BLACK if i==active else WHITE,center=True)
    yy = int(h*.80)
    d.line((left,yy,w-left,yy),fill="#314139",width=3)
    d.line((left,yy,left+int((w-2*left)*progress),yy),fill=accent,width=4)


def caption(draw, words, size, keywords=None, emphasis=None):
    w,h = size
    face=font(31 if h>w else 24,True)
    rows=wrap(words,face,w-112)
    if len(rows)>2:
        raise ValueError("Split this spoken beat into shorter sentences: "+words)
    gap=face.size+9
    y=h-(70 if h>w else 37)-(len(rows)-1)*gap
    for i,line in enumerate(rows):
        yy=y+i*gap
        if keywords is not None:
            terms=[k for k in keywords if len(k)>1 and k in line]
            terms.extend(re.findall(r"[A-Za-z0-9]+(?:[. -][A-Za-z0-9]+)*|[一二三四五六七八九十两]+(?:步|小时|分钟|件事)|参考图|口播稿|配音|审核|验收|大纲|工作流|上下文|提示词|分镜|标题|字幕|迭代|校对|素材|排版|交付|测试|标准|规则|动效|透明底|生图包",line))
            term=max(terms,key=len,default="") if emphasis is None else next((x for x in emphasis if x and x in line),"")
            x=(w-face.getlength(line))/2
            segments=line.partition(term) if term else (line,"","")
            for part,color in zip(segments,("white","#ffda78","white")):
                draw.text((x,yy+face.size-6),part,font=face,anchor="ls",fill=color,stroke_width=2,stroke_fill="#261d18")
                x+=face.getlength(part)
            continue
        half=face.getlength(line)/2+10
        draw.rounded_rectangle((w/2-half,yy-6,w/2+half,yy+face.size+5),5,fill="#15201C")
        draw.text((w/2,yy),line,anchor="mt",fill="white",font=face)


import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"yijureel-captions"))
import captions as phrasing

def subtitle_pages(words,limit,levels,clock=None,breaks=None):
    return phrasing.pages(words,limit,levels,clock,FPS,breaks)

def display_pages(beat,limit,levels,clock):
    """Keep subtitle corrections separate from the spoken text and its clock."""
    edits=beat.get("subtitle_edits",[])
    voice=beat["voice"]
    if not edits:
        return subtitle_pages(voice,limit,levels,clock,beat.get("subtitle_breaks"))
    blocks=[]
    pos=0
    for entry in sorted(edits,key=lambda e:e["lo"]):
        a,b=entry["lo"],entry["hi"]
        if not pos<=a<b<=len(voice):raise ValueError("字幕选区重叠，请重新选句")
        if a>pos:blocks.append((pos,a,voice[pos:a]))
        blocks.append((a,b,entry["text"]))
        pos=b
    if pos<len(voice):blocks.append((pos,len(voice),voice[pos:]))
    pages,starts=[],[]
    def frame(k):
        if k==0:return 0
        if k==len(voice):return len(levels)
        return round(clock[k]*FPS) if clock else round(k*len(levels)/len(voice))
    for a,b,text in blocks:
        first,last=frame(a),frame(b)
        if first>=last:raise ValueError("这句的字幕时间不足，请合并相邻短句")
        times=None
        if clock and text==voice[a:b]:
            times=[t-clock[a] for t in clock[a:b+1]]
        lines,offsets=subtitle_pages(text,limit,levels[first:last],times)
        pages.extend(lines)
        starts.extend(first+offset for offset in offsets)
    return pages,starts


def clocks(folder):
    path=folder/"word-clock.json"
    return json.loads(path.read_text('utf8')) if path.exists() else {}

def speech_frames(audio, trim):
    raw=subprocess.check_output(["ffmpeg","-v","error","-i",str(audio),"-ac","1","-ar",str(RATE),"-f","s16le","-"])
    speech=np.frombuffer(raw,dtype="<i2").astype(float)
    if not speech.size or np.max(np.abs(speech))<12:
        raise ValueError("Missing audible narration for "+str(audio))
    # Retain the voice attack and a short breath while removing long TTS tail silences.
    if trim:
        sound=np.flatnonzero(np.abs(speech)>max(12,np.max(np.abs(speech))*.009))
        if sound.size:
            speech=speech[max(0,sound[0]-480):sound[-1]+2881]
    chunk=RATE//FPS
    speech=np.pad(speech,(0,(-len(speech))%chunk))
    levels=np.sqrt(np.mean(speech.reshape(-1,chunk)**2,axis=1))
    return speech, levels


def write_mix(speech, wav, cue, cue_asset=None, events=()):
    mixed=speech.copy()
    tones={"click":(980,.07,-900),"sweep":(290,.25,900),"resolve":(630,.34,0),
           "paper":(250,.21,-180),"type":(700,.26,0),"pop":(460,.13,-850)}
    for event in events:
        hz,duration,glide=tones[event["sound"]]
        start=round(event["start"]*RATE)
        if event.get("file"):
            raw=subprocess.check_output(["ffmpeg","-v","error","-i",event["file"],"-t","0.5","-ac","1","-ar",str(RATE),"-f","s16le","-"])
            sample=np.frombuffer(raw,dtype="<i2").astype(float)[:max(0,len(mixed)-start)]
            if start>=0 and sample.size:
                mixed[start:start+len(sample)]+=sample*(900/max(1,np.max(np.abs(sample))))
            continue
        length=min(round(duration*RATE),len(mixed)-start)
        if start<0 or length<=0:continue
        t=np.arange(length)/RATE
        phase=2*np.pi*(hz*t+glide*t*t)
        signal=np.sin(phase)
        envelope=np.minimum(1,t/.005)*np.exp(-4*t/duration)
        if event["sound"] in ("paper","sweep"):
            noise=np.random.default_rng(91).standard_normal(length)
            signal=.24*np.diff(noise,prepend=noise[0])+.22*signal
            envelope=np.sin(np.pi*t/duration)**1.3
        elif event["sound"]=="resolve":
            signal=.56*signal+.56*np.sin(2*np.pi*945*t)*np.clip((t-.075)/.02,0,1)
        elif event["sound"]=="type":
            envelope=np.zeros_like(t)
            for hit in (0,.071,.164):
                age=np.maximum(0,t-hit)
                envelope+=np.minimum(1,age/.002)*np.exp(-age/.011)
            signal=.52*signal+.48*np.sin(2.65*phase)
        mixed[start:start+length]+=1850*signal*envelope
    if cue:
        if cue_asset:
            data=subprocess.check_output(["ffmpeg","-v","error","-i",cue_asset,"-t","0.5",
                      "-ac","1","-ar",str(RATE),"-f","s16le","-"])
            sample=np.frombuffer(data,dtype="<i2").astype(float)[:len(mixed)]
            if sample.size:
                fade=min(len(sample),RATE//50)
                sample[-fade:]*=np.linspace(1,0,fade)
                mixed[:len(sample)]+=sample*(900/max(1,np.max(np.abs(sample))))
        else:
            length=min(int(RATE*.14),len(mixed))
            t=np.arange(length)/RATE
            mixed[:length]+=650*np.sin(2*np.pi*(550*t+600*t*t))*np.exp(-28*t)*np.minimum(t/.01,1)
    with wave.open(str(wav),"wb") as f:
        f.setparams((1,2,RATE,0,"NONE","not compressed"))
        f.writeframes(np.clip(mixed,-32767,32767).astype("<i2").tobytes())


def produce(story, shot, number, audio, tmp, size, clean=False):
    speech, levels = speech_frames(audio, trim=True)
    spoken_frames = len(levels)
    hold = float(shot.get("hold_after_seconds",0))
    if not math.isfinite(hold) or hold < 0:
        raise ValueError("hold_after_seconds must be finite and nonnegative")
    hold_frames = round(hold*FPS)
    speech = np.pad(speech,(0,hold_frames*(RATE//FPS)))
    levels = np.pad(levels,(0,hold_frames))
    envelope=np.clip(levels/max(1,np.percentile(levels[:spoken_frames],93)),0,1)
    dark=shot["kind"]!="host"
    wav=tmp/"mix.wav"
    write_mix(speech, wav, dark and shot.get("cue", True) and not clean,shot.get("cue_asset"))
    if shot.get("_plate"):
        with Image.open(shot["_plate"]) as image:
            base=image.convert("RGB")
    else:
        base=background(size,dark)
    if not dark:
        studio_furniture(base,shot.get("setting","desk"))
    style=story.get("style", {})
    accent=style.get("accent", GREEN)
    if not clean:
        pages, cuts = subtitle_pages(shot["voice"], style.get("caption_chars",18), levels[:spoken_frames])
    d=ImageDraw.Draw(base)
    w,h=size
    d.text((52,42),story["industry"],font=font(18,True),fill=accent if dark else BROWN,anchor="lt")
    d.text((w-52,42),f"{number:02}",font=font(18),fill=accent if dark else BROWN,anchor="rt")
    asset=None
    if shot["kind"]=="image":
        with Image.open(shot["asset"]) as source:
            asset=ImageOps.contain(source.convert("RGB"),(w-104,int(h*.45)))
    clip=tmp/f"shot-{number:04}.mkv"
    args=["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{w}x{h}","-r",str(FPS),"-i","pipe:0","-i",str(wav),"-c:v","libx264","-preset","veryfast","-pix_fmt","yuv420p","-c:a","pcm_s16le",str(clip)]
    with subprocess.Popen(args,stdin=subprocess.PIPE) as proc:
        try:
            for i,level in enumerate(levels):
                img=base.copy()
                prog=min(1,i/max(1,spoken_frames-1))
                if not dark:
                    studio(img,shot,i/FPS,min(3,int(level/500)),style.get("accent"))
                elif asset is not None:
                    label(ImageDraw.Draw(img),(52,int(h*.15),w-104,int(h*.16)),shot["focus"],38,WHITE)
                    shown=asset
                    if shot.get("motion")=="push":
                        ax,ay=shot.get("anchor",[.5,.5])
                        zoom=1+.16*prog
                        dw,dh=asset.width*(1-1/zoom),asset.height*(1-1/zoom)
                        shown=asset.resize(asset.size,Image.Resampling.BICUBIC,
                            box=(dw*ax,dh*ay,asset.width-dw*(1-ax),asset.height-dh*(1-ay)))
                    img.paste(shown,((w-shown.width)//2,int(h*.35)))
                else:
                    diagram(img,shot,prog,envelope,accent)
                if not clean and i < spoken_frames:
                    caption(ImageDraw.Draw(img),pages[np.searchsorted(cuts,i,side="right")-1],size)
                proc.stdin.write(img.tobytes())
        finally:
            proc.stdin.close()
        if proc.wait():
            raise RuntimeError("Shot encoding failed")
    return clip


def finish_original(source, shot, number, tmp, size, caption_chars):
    """Composite caption pages over the actual clean picture and mix its clean PCM."""
    speech, levels = speech_frames(source, trim=False)
    spoken_frames = len(levels) - round(shot.get("hold_after_seconds",0)*FPS)
    pages, cuts = display_pages(shot,caption_chars,levels[:spoken_frames],shot.get("clock"))
    if spoken_frames < len(levels):
        pages.append("")
        cuts.append(spoken_frames)
    cuts.append(len(levels))
    entries = []
    cue=shot.get("caption_cue",{})
    ticks=[math.ceil(t*FPS-1e-6) for t in cue.get("cueTimes",[])]
    edges=sorted(set(cuts+[tick for tick in ticks if 0<tick<spoken_frames]))
    for i,(first,last) in enumerate(zip(edges,edges[1:])):
        page=int(np.searchsorted(cuts,first,side="right"))-1
        words=pages[page]
        active=int(np.searchsorted(ticks,first,side="right"))-1
        emphasis=None
        if ticks:
            emphasis=[]
            if active>=0:
                label=cue["items"][active]["text"]
                anchor=(cue.get("anchors") or [item["text"] for item in cue["items"]])[active]
                emphasis=[label,anchor]
        layer=Image.new("RGBA",size)
        caption(ImageDraw.Draw(layer),words,size,shot.get("keywords"),emphasis)
        filename=f"caption-{i}.png"
        layer.save(tmp/filename)
        entries.extend([f"file '{filename}'","option framerate 30",f"duration {(last-first)/FPS:.9f}"])
    entries.extend([f"file '{filename}'", "option framerate 30"])
    (tmp/"captions.txt").write_text("\n".join(entries), encoding="ascii")
    write_mix(speech, tmp/"mix.wav", shot["kind"] != "host" and shot.get("cue", True),shot.get("cue_asset"),shot.get("sound_events",[]))
    clip = tmp / f"finished-{number:04}.mkv"
    subprocess.run(["ffmpeg","-v","error","-y","-i",source,"-f","concat","-safe","0",
                    "-i","captions.txt","-i","mix.wav","-filter_complex",
                    "[0:v][1:v]overlay=eof_action=repeat[v]","-map","[v]","-map","2:a",
                    "-c:v","libx264","-preset","veryfast","-pix_fmt","yuv420p",
                    "-c:a","pcm_s16le","-t",f"{len(levels)/FPS:.9f}",clip.name], cwd=tmp, check=True)
    return clip
