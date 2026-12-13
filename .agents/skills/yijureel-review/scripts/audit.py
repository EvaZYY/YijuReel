"""Measure a YijuReel delivery against the approved copy and its clean shots."""
import argparse
import json
import re
import subprocess
from html.parser import HTMLParser
from pathlib import Path


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


class Article(HTMLParser):
    def __init__(self):
        super().__init__()
        self.words = []
        self.images = []
        self.links = []

    def handle_data(self, data):
        self.words.append(data)

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "img":
            self.images.append(values.get("src", ""))
        if tag == "a":
            self.links.append(values.get("href", ""))


def voice(scene):
    return "".join(beat["voice"] for beat in scene["beats"]) if scene.get("beats") else scene["voice"]


def audit(path, approved_file, originals):
    story, approved = read(path), read(approved_file)
    root = path.parent
    errors, warnings = [], []
    for key in ("title", "intro", "industry", "sources", "target_seconds", "duration_mode"):
        if story.get(key) != approved.get(key):
            errors.append(f"定稿字段已变更: {key}")
    if len(story["scenes"]) != len(approved["scenes"]):
        errors.append("定稿段落数量不一致")
    for i, (scene, draft) in enumerate(zip(story["scenes"],approved["scenes"]), 1):
        for key in ("headline", "body", "point", "sources", "original"):
            if scene.get(key) != draft.get(key):
                errors.append(f"第 {i} 段与定稿不一致: {key}")
        if voice(scene) != voice(draft):
            errors.append(f"第 {i} 段口播与定稿不一致")

    article = Article()
    article.feed((root/"article.html").read_text(encoding="utf-8"))
    words = "".join(article.words)
    for expected in [story["title"], story["intro"], *(s[k] for s in story["scenes"]
                      for k in ("headline", "body"))]:
        if expected not in words:
            errors.append(f"图文缺少文案: {expected[:32]}")
    for item in story["sources"]:
        if item["url"] not in article.links:
            errors.append(f"图文缺少来源: {item['title']}")
    expected_images = [f"cards/{n:03}.png" for n in range(1,len(story["scenes"])+1)]
    if article.images != expected_images or not all((root/p).is_file() for p in expected_images):
        errors.append("图文配图缺失、错序或数量异常")

    media = root/"video.mp4"
    probe = json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams",
                       "-show_format","-of","json",media],encoding="utf-8"))
    seconds = float(probe["format"]["duration"])
    streams = {s["codec_type"]:s for s in probe["streams"]}
    if not {"audio", "video"} <= streams.keys():
        errors.append("成片缺少音频流或视频流")
    peak = None
    reading_file=root/"readability.json"
    if reading_file.exists():
        for row in read(reading_file)["warnings"]:
            warnings.append(f"第 {row['scene']} 镜 {row.get('layout','')}「{row['text']}」{row['reason']}（{row['seconds']} 秒）")
    subtitles=root/"subtitle-readability.json"
    if subtitles.exists():
        for row in read(subtitles):
            warnings.append(f"第 {row['scene']} 镜「{row['text']}」{row['reason']}（{row['seconds']} 秒）")
    if story.get("directed"):
        direction=root/"direction.json"
        if not direction.exists():
            errors.append("缺少导演时间轴")
        else:
            report=read(direction)
            warnings.extend(report["alerts"])
            # Sample the actual picture above the subtitle band, independent of the planned cuts.
            import numpy as np
            samples=subprocess.check_output(["ffmpeg","-v","error","-i",str(media),"-vf",
                "fps=2,crop=iw:trunc(ih*0.82/2)*2:0:0,scale=96:48,format=gray","-f","rawvideo","-"])
            frames=np.frombuffer(samples,dtype=np.uint8).reshape(-1,48,96).astype(float)
            still=0
            for n,frame_data in enumerate(frames):
                if frame_data.std()<3:
                    warnings.append(f"{n/2:.1f} 秒画面接近纯色")
                still=still+1 if n and np.abs(frame_data-frames[n-1]).mean()<.65 else 0
                if still==round(report.get("max_static_seconds",8.5)*2):
                    warnings.append(f"{n/2:.1f} 秒前画面长时间静止")
            if len(report["cuts"])!=sum(len(s["beats"]) for s in story["scenes"]):
                errors.append("分镜与口播段数不符")
    loudness=None
    if "audio" in streams:
        levels = subprocess.run(["ffmpeg","-hide_banner","-nostats","-i",media,"-vn","-af",
                     "ebur128,volumedetect","-f","null","-"],capture_output=True,check=True).stderr
        match = re.search(rb"max_volume:\s*([-\d.]+) dB", levels)
        peak = float(match[1]) if match else None
        integrated=re.findall(rb"I:\s*([-\d.]+) LUFS",levels)
        if integrated:loudness=float(integrated[-1])
        if peak is None or peak < -60:
            errors.append("音轨电平极低或未能测量")
    target = approved.get("target_seconds")
    mode = approved.get("duration_mode","approximate")
    if target is not None:
        if not isinstance(target,(int,float)) or target <= 0:
            errors.append("目标秒数须大于零")
        elif mode in ("maximum","exact"):
            # Allow one 30 fps frame and AAC container rounding.
            delta = seconds-target
            if (abs(delta) if mode == "exact" else delta) > .06:
                errors.append(f"实测 {seconds:.3f}s 超出 {mode} 时长要求 {target}s")
        elif abs(seconds-target) > max(1,target*.1):
            warnings.append(f"实测 {seconds:.3f}s 偏离约定的 {target}s，复核节奏及稿长")
    manifest = read(originals/"shots.json")
    fps = manifest["fps"]
    frame = 0
    timeline = []
    expected = [(i,j,b) for i,s in enumerate(story["scenes"],1) for j,b in enumerate(s["beats"],1)]
    if len(manifest["shots"]) != len(expected):
        errors.append("原片与成片计划镜数不一致")
    for shot, (i,j,beat) in zip(manifest["shots"],expected):
        if (shot["scene"],shot["beat"],shot["voice"],shot["focus"]) != (i,j,beat["voice"],beat["focus"]):
            errors.append(f"原片镜头与脚本不一致: {i}-{j}")
        end = frame + shot["frames"]
        timeline.append({"scene":i,"beat":j,"start":round(frame/fps,3),
                         "end":round(end/fps,3),"focus":beat["focus"]})
        frame = end
    if abs(seconds-frame/fps) > .12:
        errors.append("逐镜时间线与成片总时长不一致")
    speech_stats={}
    if story.get("directed") and timeline and "audio" in streams:
        import numpy as np
        raw=subprocess.check_output(["ffmpeg","-v","error","-i",str(media),"-vn","-ar","24000","-ac","1","-f","s16le","-"])
        segments=[]
        for row in timeline:
            audio=raw[round(row["start"]*24000)*2:round(row["end"]*24000)*2]
            log=subprocess.run(["ffmpeg","-hide_banner","-nostats","-f","s16le","-ar","24000","-ac","1","-i","pipe:0",
                "-af","ebur128=framelog=verbose","-f","null","-"],input=audio,capture_output=True,check=True).stderr
            segments.append(float(re.findall(rb"I:\s*([-\d.]+) LUFS",log)[-1]))
        jumps=abs(np.diff(segments))
        speech_stats=dict(segment_lufs=segments,max_jump=round(float(max(jumps,default=0)),2),jumps_over_3=int(sum(jumps>3)))
        for idx in np.flatnonzero(jumps>3):
            warnings.append(f"{timeline[idx+1]['start']} 秒处相邻镜头响度差 {jumps[idx]:.1f} LU")
    return {"voice_check":speech_stats,"technical_status":"fail" if errors else "warning" if warnings else "pass",
            "target_seconds":target,"measured_seconds":seconds,"peak_dbfs":peak,"integrated_lufs":loudness,
            "errors":errors,"warnings":warnings,"timeline":timeline,
            "editorial_review":"需实看片听音并核对证据、开头承诺和字幕可读性"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("story", type=Path)
    for name in ("approved","originals","report"):
        parser.add_argument("--"+name,type=Path,required=True)
    args = parser.parse_args()
    try:
        result = audit(args.story,args.approved,args.originals)
    except (OSError, KeyError, ValueError, subprocess.CalledProcessError) as exc:
        result = {"technical_status":"fail","errors":[str(exc)]}
    args.report.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(result["technical_status"],args.report)
    raise SystemExit(int(result["technical_status"] == "fail"))
