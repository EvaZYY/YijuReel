"""Render the illustrated article and narrated portrait video from a shared story."""
import argparse
import hashlib
import os
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from functools import lru_cache
from html import escape
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps
import edition
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"yijureel-materials"/"scripts"))
import materials

W, H, FPS = 720, 1280, 15
PAPER, INK, JADE, LIGHT = "#FAF4E6", "#172F32", "#007668", "#C5E7D2"
font = edition.font


def lines(text, face, width):
    result, line = [], ""
    for char in text:
        if char == "\n" or (line and face.getlength(line + char) > width):
            result.append(line)
            line = ""
        if char != "\n":
            line += char
    if line:
        result.append(line)
    return result


def block(draw, xy, text, size, width, height, bold=False, color=INK):
    x, y = xy
    while size >= 20:
        face = font(size, bold)
        rows = lines(text, face, width)
        if len(rows) * (size + 12) <= height:
            for row in rows:
                draw.text((x, y), row, font=face, fill=color)
                y += size + 12
            return
        size -= 2
    raise ValueError("Shorten on-screen text: " + text)


def card(story, scene, index, plates=None):
    im = Image.new("RGB", (W, 526), PAPER)
    if plates:
        folder,count = plates
        with Image.open(folder/f"{(index-1)%count}-light.jpg") as source:
            im=Image.blend(im,ImageOps.fit(source.convert("RGB"),im.size),.72)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 17, 526), fill=JADE)
    block(d, (52, 34), story["industry"], 24, 460, 58, True, JADE)
    d.text((656, 39), f"{index:02}", font=font(23, True), anchor="ra", fill=JADE)
    d.line((52, 99, 665, 99), fill=INK, width=2)
    block(d, (50, 130), scene["headline"], 54, 616, 158, True)
    block(d, (52, 316), scene["point"], 34, 610, 166)
    return im


def host(draw, mouth, blink):
    skin, hair = "#D89976", "#24363A"
    # Waist-up studio portrait, blazer lapels, round glasses and a speaking mouth.
    draw.ellipse((163, 552, 557, 946), fill="#A4D8BD")
    draw.rounded_rectangle((199, 664, 521, 1040), 130, fill=hair)
    draw.polygon([(301, 900), (421, 900), (439, 978), (361, 1036), (282, 978)], fill=skin)
    draw.polygon([(90, 1117), (127, 1023), (282, 948), (360, 1006),
                  (437, 948), (595, 1023), (630, 1117)], fill="#365B68")
    draw.polygon([(283, 949), (361, 988), (437, 949), (382, 1117), (341, 1117)], fill=PAPER)
    for points in [[(280,950),(238,974),(254,1020),(239,1035),(344,1117)],
                   [(439,950),(482,974),(463,1020),(480,1035),(380,1117)]]:
        draw.polygon(points, fill="#547988")
    draw.ellipse((245, 663, 474, 936), fill=skin)
    draw.pieslice((227, 631, 488, 829), 181, 358, fill=hair)
    draw.polygon([(241,750),(245,704),(411,685),(359,732),(274,766),(249,819)],fill=hair)
    for x in (302, 413):
        draw.arc((x-22,768,x+22,790),200,335,fill=hair,width=5)
        draw.ellipse((x-35,785,x+35,846), outline=INK, width=5)
        if blink:
            draw.line((x-10,814,x+10,814),fill=INK,width=4)
        else:
            draw.ellipse((x-6,803,x+6,819),fill=INK)
    draw.line((337,805,378,805), fill=INK,width=4)
    draw.line([(357,813),(350,848),(363,850)],fill="#B37558",width=3)
    draw.ellipse((336,873-mouth,382,878+mouth),fill="#713F40")
    if mouth > 4:
        draw.line((342,873-mouth+3,376,873-mouth+3),fill=PAPER,width=3)


def run(*args):
    subprocess.run([str(arg) for arg in args], check=True)


def movie(scene, panel, audio, tmp, index):
    pcm = tmp / "speech.wav"
    run("ffmpeg", "-loglevel", "error", "-y", "-i", audio, "-ac", 1, "-ar", 24000, "-c:a", "pcm_s16le", pcm)
    with wave.open(str(pcm)) as wav:
        samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").astype(float)
    if not len(samples) or np.max(np.abs(samples)) < 10:
        raise ValueError(f"Silent narration in scene {index}")
    subtitles = [line for phrase in re.findall(r"[^，。！？；、,!?;]+[，。！？；、,!?;]*", scene["voice"])
                 for line in lines(phrase, font(32, True), 620)]
    if not subtitles:
        raise ValueError("Empty narration")
    # Approximate phrase placement by spoken duration, skipping pauses in the waveform.
    frames = math.ceil(len(samples) / 1600)
    levels = [np.sqrt(np.mean(samples[n*1600:(n+1)*1600]**2)) for n in range(frames)]
    activity = np.cumsum(np.asarray(levels) > max(45, np.percentile(levels, 90)*.04))
    boundaries = np.cumsum([len(s) for s in subtitles]) / sum(map(len, subtitles))
    floor = Image.new("RGB", (W,H), LIGHT)
    floor.paste(panel, (0,0))
    base = ImageDraw.Draw(floor)
    base.rectangle((0,1118,W,H),fill=INK)
    cache = {}
    clip = tmp / f"{index:03}.mp4"
    command = ["ffmpeg","-loglevel","error","-y","-f","rawvideo","-pix_fmt","rgb24",
               "-s",f"{W}x{H}","-r",str(FPS),"-i","pipe:0","-i",str(pcm),
               "-c:v","libx264","-preset","veryfast","-pix_fmt","yuv420p","-c:a","aac",str(clip)]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as process:
        try:
            for n, level in enumerate(levels):
                state = (min(4, int(level/520))*3, n % 61 in (54,55))
                if state not in cache:
                    still = floor.copy()
                    host(ImageDraw.Draw(still), *state)
                    cache[state] = still
                frame = cache[state].copy()
                pos = activity[n] / max(1, activity[-1])
                caption = subtitles[min(len(subtitles)-1, np.searchsorted(boundaries,pos))]
                ImageDraw.Draw(frame).text((W//2,1188), caption, anchor="mm", fill=PAPER, font=font(32,True))
                process.stdin.write(frame.tobytes())
        finally:
            process.stdin.close()
        if process.wait() != 0:
            raise RuntimeError("Video encode failed")
    return clip


def master_audio(source, destination, policy):
    """Level the final mix using measured program loudness, retaining the video packets."""
    target="loudnorm=I={integrated_lufs}:TP={true_peak_dbfs}:LRA={loudness_range}".format(**policy)
    scan=subprocess.run(["ffmpeg","-nostats","-hide_banner","-i",str(source),"-vn","-af",
                         target+":print_format=json","-f","null","-"],capture_output=True,check=True)
    log=scan.stderr.decode("utf8",errors="replace")
    measurement,_=json.JSONDecoder().raw_decode(log[log.rindex("{"):])
    mapping={"measured_I":"input_i","measured_TP":"input_tp","measured_LRA":"input_lra","measured_thresh":"input_thresh","offset":"target_offset"}
    values={flag:float(measurement[key]) for flag,key in mapping.items()}
    if not all(math.isfinite(v) for v in values.values()):
        raise ValueError("无法测量成片响度，请检查音轨")
    filters=target+":"+":".join(f"{flag}={v}" for flag,v in values.items())+":linear=true"
    picture_seconds=subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0",
        "-show_entries","stream=duration","-of","csv=p=0",str(source)],text=True).strip()
    subprocess.run(["ffmpeg","-v","error","-y","-i",str(source),"-map","0:v","-map","0:a",
                    "-c:v","copy","-af",filters,"-ar",str(edition.RATE),"-c:a","aac","-b:a","128k",
                    "-t",picture_seconds,"-movflags","+faststart",str(destination)],check=True)

def render(path, make_originals=None, from_originals=None, reuse_originals=None, changed_scene=None, changed_beat=None, sample=False):
    story = json.loads(path.read_text(encoding="utf-8-sig"))
    out = path.parent
    selection=json.loads((out/"selection.json").read_text("utf8")) if sample else None
    style = {}
    if story.get("reference_style"):
        profile = json.loads((out/story["reference_style"]).read_text(encoding="utf-8-sig"))
        style.update(profile["style"])
    style.update(story.get("style", {}))
    if "accent" in style and not re.fullmatch(r"#[0-9a-fA-F]{6}",style["accent"]):
        raise ValueError("style.accent must be a six-digit hex color")
    if not isinstance(style.get("caption_chars",18),int) or not 8<=style.get("caption_chars",18)<=28:
        raise ValueError("style.caption_chars must be between 8 and 28")
    story["style"] = style
    cards = out / "cards"
    if not make_originals:
        cards.mkdir(exist_ok=True)
    sections = []
    urls = story["sources"]
    edited = any("beats" in scene for scene in story["scenes"])
    if edited and not all(scene.get("beats") for scene in story["scenes"]):
        raise ValueError("Provide beats in every scene of an edited story.")
    layout = story.get("format",style.get("format","portrait"))
    sizes = {"landscape":(960,540),"portrait":(720,1280),
             "landscape-4x3":(960,720),"portrait-3x4":(720,960)}
    if layout not in sizes:
        raise ValueError("Unknown format. Choose one of "+", ".join(sizes))
    size = sizes[layout]
    if (make_originals or from_originals) and not edited:
        raise ValueError("Article-to-original production requires scenes with beats")
    if make_originals and make_originals.exists():
        raise FileExistsError(f"Choose a new directory for this version: {make_originals}")
    shots = []
    inputs = {"size":list(size), "industry":story["industry"], "accent":style.get("accent"),
              "narration":story.get("narration",{}),
              "beats":[{k:v for k,v in b.items() if k not in {"cue","cue_asset","subtitle_edits","sentence_ends"}}
                       for scene in story["scenes"] for b in scene.get("beats",[])]}
    original = json.loads((from_originals/"shots.json").read_text(encoding="utf-8")) if from_originals else None
    deck_plan=out/"deck-plan.json"
    renderer_version=None
    if story.get("custom_presenter"):
        inputs["presenter"]=hashlib.sha256((out/"presenter.png").read_bytes()).hexdigest()
        poses=out/"presenter-poses"
        if poses.is_dir():
            digest=hashlib.sha256()
            for item in sorted(p for p in poses.rglob("*") if p.is_file()):
                digest.update(item.relative_to(poses).as_posix().encode())
                digest.update(item.read_bytes())
            inputs["presenter_poses"]=digest.hexdigest()
    if deck_plan.exists():
        folder=Path(__file__).resolve().parents[2]/"yijureel-deck"
        signature=hashlib.sha256()
        for name in ("rules.json","deck.html","html_deck.py","capture.mjs","atelier.webp","host-explain.webp","host-point.webp","host-result.webp"):
            signature.update((folder/name).read_bytes())
        if story.get("directed"):
            sys.path.insert(0,str(folder.parent/"yijureel-director"))
            import director
            signature.update(director.fingerprint())
            inputs["directed"]=True
        renderer_version=signature.hexdigest()
        inputs["deck_plan"]=hashlib.sha256(deck_plan.read_bytes()).hexdigest()
        timestamps=edition.clocks(out)
        cue_file=out/"direction.json"
        caption_cues=json.loads(cue_file.read_text("utf8"))["cuts"] if from_originals and story.get("directed") and cue_file.exists() else []
        planned_events=[s.get("events",[]) for s in json.loads(deck_plan.read_text("utf8"))["slides"]]
    plates = None
    if edited and (original is None or "materials" in original["inputs"] or "materials" in story):
        cfg = story.get("materials",{})
        own_rooms = (story.get("directed") and deck_plan.exists() and not story.get("reference_style")
                     and cfg.get("mode","auto")=="auto" and not cfg.get("background") and not cfg.get("element"))
        if not own_rooms:
            plates = materials.prepare(story,out,size)
        if plates:
            inputs["materials"] = plates[0].name
    if original is not None:
        if original["inputs"] != inputs:
            raise ValueError("The voice or visual plan has changed. Generate a new original first.")
    if reuse_originals:
        old=json.loads((reuse_originals/"shots.json").read_text("utf8"))
        if not make_originals or not deck_plan.exists() or not changed_scene or not 1<=changed_scene<=len(story["scenes"]):
            raise ValueError("单镜重制需要有效镜号与动态原片")
        # A reading hold may change inside the re-recorded scene. All other
        # timing, audio and artwork inputs must still match the archived shots.
        def stable_inputs(data):
            stable={k:v for k,v in data.items() if k not in ("deck_plan","beats")}
            stable["beats"]=[]
            for i,beat in enumerate(data["beats"]):
                shot=old["shots"][i] if i<len(old["shots"]) else {}
                exempt=set()
                if shot.get("scene")==changed_scene:
                    exempt.add("hold_after_seconds")
                    if changed_beat and shot.get("beat")==changed_beat:
                        exempt.update(("voice","subtitle_breaks"))
                stable["beats"].append({k:v for k,v in beat.items() if k not in exempt})
            return stable
        if stable_inputs(old["inputs"])!=stable_inputs(inputs):
            raise ValueError("声音、画幅或背景已变化，不能复用旧镜头")
        prev=json.loads((reuse_originals.parent/"deck-plan.json").read_text("utf8"))["slides"]
        curr=json.loads(deck_plan.read_text("utf8"))["slides"]
        if len(prev)!=len(curr) or any(a!=b for i,(a,b) in enumerate(zip(prev,curr),1) if i!=changed_scene):
            raise ValueError("其他镜头的画面已变化")
        if not sample and old.get("renderer_version")!=renderer_version:
            # Older pictures may use different global CSS or a different coordinate system.
            # Keep their authored artwork and audio, then record using one consistent renderer.
            reuse_originals=None
    for source in urls:
        if not source["url"].startswith(("https://","http://","file:///")):
            raise ValueError("Expected a source URL")
    with tempfile.TemporaryDirectory(dir=out) as work:
        tmp = Path(work)
        deck_rows=None
        if deck_plan.exists() and make_originals:
            sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"yijureel-deck"))
            import html_deck
            deck_rows=html_deck.compile_deck(story,out,size,tmp,plates=plates,scene_number=changed_scene if reuse_originals else None,
                        beat_number=changed_beat if sample else None,skip_capture=bool(sample and selection["captionsOnly"]))
        clips = []
        ordinal=0
        for i, scene in enumerate(story["scenes"], 1):
            refs = scene["sources"]
            if (not refs and not scene.get("original")) or any(not isinstance(ref,int) or not 1<=ref<=len(urls) for ref in refs):
                raise ValueError(f"Missing or invalid sources in scene {i}")
            img = f"cards/{i:03}.png"
            if from_originals and sample:pass
            elif from_originals and deck_plan.exists():
                shots_here=[s for s in original["shots"] if s["scene"]==i]
                last=shots_here[-1]
                subprocess.run(["ffmpeg","-v","error","-y","-ss",str(max(0,last["frames"]-3)/edition.FPS),"-i",str(from_originals/last["file"]),"-frames:v","1",str(out/img)],check=True)
            elif not make_originals:
                panel = card(story, scene, i,plates)
                panel.save(out / img)
            if edited:
                for j, beat in enumerate(scene["beats"], 1):
                    ordinal+=1
                    if sample and from_originals and (i!=selection["scene"] or (selection["beat"] and j!=selection["beat"])):continue
                    shot = dict(beat)
                    if shot.get("cue_asset"):
                        shot["cue_asset"]=out/shot["cue_asset"]
                    if shot["kind"] not in {"host","flow","library","timeline","mix","image","compare"}:
                        raise ValueError("Unknown shot kind: " + shot["kind"])
                    if shot["kind"] == "image":
                        if shot.get("motion","still") not in ("still","push"):
                            raise ValueError("image.motion must be still or push")
                        anchor=shot.get("anchor",[.5,.5])
                        if len(anchor)!=2 or not all(isinstance(v,(float,int)) and 0<=v<=1 for v in anchor):
                            raise ValueError("Expected normalized image anchor [x,y]")
                        shot["asset"] = out / shot["asset"]
                    number = ordinal
                    if from_originals:
                        if deck_plan.exists():
                            events=planned_events[i-1]
                            offset=sum(s["frames"] for s in original["shots"] if s["scene"]==i and s["beat"]<j)/edition.FPS
                            end=offset+original["shots"][number-1]["frames"]/edition.FPS
                            shot["sound_events"]=[dict(e,start=e["start"]-offset) for e in events if offset<=e["start"]<end]
                            if story.get("event_sound"):
                                for event in shot["sound_events"]:event["file"]=out/story["event_sound"]
                            if story.get("directed"):
                                if caption_cues:shot["caption_cue"]=caption_cues[number-1]
                                shot["clock"]=edition.phrasing.clock_for(out,i,j,shot["voice"],timestamps)
                                shot["keywords"]=list(dict.fromkeys([*shot.get("labels",[]),*shot.get("visual",{}).get("items",[])]))
                        clip = edition.finish_original(from_originals/f"shot-{number:04}.mkv",
                                 shot,number,tmp,size,style.get("caption_chars",18))
                    elif reuse_originals and (i!=changed_scene or (sample and
                          (selection["captionsOnly"] or (changed_beat and j!=changed_beat)))):
                        clip=tmp/f"shot-{number:04}.mkv"
                        try:os.link(reuse_originals/clip.name,clip)
                        except OSError:shutil.copyfile(reuse_originals/clip.name,clip)
                    elif deck_rows is not None:
                        clip=html_deck.shot(tmp,number,deck_rows)
                    else:
                        if plates:
                            folder,count = plates
                            tone = "light" if shot["kind"]=="host" else "dark"
                            shot["_plate"] = folder/f"{(i-1)%count}-{tone}.jpg"
                        clip = edition.produce(story,shot,number,out/"audio"/f"{i:03}-{j:02}.wav",
                                               tmp,size,clean=bool(make_originals))
                    clips.append(clip)
                    if make_originals:
                        frames = int(subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0",
                                     "-count_packets","-show_entries","stream=nb_read_packets",
                                     "-of","csv=p=0",clip],text=True).strip())
                        shots.append({"scene":i,"beat":j,"file":clip.name,"frames":frames,
                                      "voice":shot["voice"],"focus":shot["focus"]})
            else:
                clips.append(movie(scene,panel,out/"audio"/f"{i:03}.wav",tmp,i))
            citations = " ".join(f'<a href="#src-{ref}">[{ref}]</a>' for ref in refs)
            sections.append(f'<h2>{escape(scene["headline"])}</h2><img src="{img}" alt="{escape(scene["point"])}"><p>{escape(scene["body"])} {citations}</p>')
        manifest = tmp/"clips.txt"
        manifest.write_text("".join(f"file '{clip.name}'\n" for clip in clips), encoding="ascii")
        final = tmp/"video.mp4"
        mux = ["ffmpeg","-loglevel","error","-y","-f","concat","-safe","1","-i",manifest.name]
        if edited and story.get("music") and not make_originals:
            if original:
                duration=sum(shot["frames"] for shot in original["shots"])/edition.FPS
            else:
                duration=sum(float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration",
                             "-of","csv=p=0",str(clip)])) for clip in clips)
            fade_in=min(0.8,duration/3)
            fade_out=min(2.0,duration/3)
            mux.extend(["-stream_loop","-1","-i",(out/story["music"]).resolve(),"-filter_complex",
                        f"[1:a]volume=0.07,afade=t=in:d={fade_in},afade=t=out:st={duration-fade_out}:d={fade_out}[bed];"
                        "[0:a]asplit[voice][key];[bed][key]sidechaincompress=threshold=0.04:ratio=3:attack=20:release=220[under];"
                        "[voice][under]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]",
                        "-map","0:v","-map","[a]","-c:v","copy","-c:a","aac"])
        else:
            mux.extend(["-c:v","copy","-c:a","aac" if edited else "copy"])
        if not (make_originals and sample):
            subprocess.run([*mux,"-movflags","+faststart",final.name], cwd=tmp, check=True)
        if make_originals:
            bundle = tmp/"originals"
            bundle.mkdir()
            if not sample:final.rename(bundle/"original.mp4")
            for clip in clips:
                clip.rename(bundle/clip.name)
            (bundle/"shots.json").write_text(json.dumps({"fps":edition.FPS,"inputs":inputs,"shots":shots,"renderer_version":renderer_version},
                        ensure_ascii=False,indent=2),encoding="utf-8")
            bundle.rename(make_originals)
            return
        if edited and deck_plan.exists():
            rules_path=Path(__file__).resolve().parents[2]/"yijureel-deck/rules.json"
            settings=json.loads(rules_path.read_text("utf8"))["audio_master"]
            mastered=tmp/"mastered.mp4"
            master_audio(final,mastered,settings)
            final=mastered
        if sample:
            if selection["beat"]:
                # A single recorded take can contain multiple spoken sentences.
                subprocess.run(["ffmpeg","-v","error","-y","-i",str(final),"-ss",str(selection["start"]),
                    "-t",str(selection["duration"]),"-c:v","libx264","-preset","veryfast","-c:a","aac",
                    "-movflags","+faststart",str(out/"preview.mp4")],check=True)
            else:final.replace(out/"preview.mp4")
            return
        final.replace(out/"video.mp4")
    sources = "".join(f'<li id="src-{i}"><a href="{escape(s["url"])}">{escape(s["title"])}</a></li>' for i,s in enumerate(urls,1))
    title = escape(story["title"])
    page = f'<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title><style>body{{max-width:680px;margin:3em auto;padding:0 20px;font:18px/1.85 system-ui;color:#172f32}}img{{width:100%}}a{{color:#007668}}p{{white-space:pre-line}}</style><article><h1>{title}</h1><p>{escape(story["intro"])}</p>{"".join(sections)}<h2>资料来源</h2><ol>{sources}</ol></article></html>'
    (out/"article.html").write_text(page,encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("story",type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--make-originals",type=Path,help="Create a new clean narrated shot bundle")
    group.add_argument("--from-originals",type=Path,help="Finish a previously generated shot bundle")
    parser.add_argument("--reuse-originals",type=Path)
    parser.add_argument("--scene",type=int)
    parser.add_argument("--beat",type=int)
    parser.add_argument("--sample",action="store_true")
    args = parser.parse_args()
    render(args.story.resolve(), args.make_originals.resolve() if args.make_originals else None,
           args.from_originals.resolve() if args.from_originals else None,args.reuse_originals,args.scene,args.beat,args.sample)
