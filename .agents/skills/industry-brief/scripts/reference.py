"""Measure a reference and save a timestamped contact sheet for editorial review."""
import argparse
import colorsys
import io
import json
import statistics
import subprocess
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps


def ff(*args):
    return subprocess.check_output(["ffmpeg", "-v", "error", *map(str, args)])


def analyze(video, directory):
    info = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "V:0", "-show_entries",
        "format=duration:stream=width,height", "-of", "json", str(video)]))
    if not info["streams"]:
        raise ValueError("Reference has no video stream")
    duration = float(info["format"]["duration"])
    if duration <= 0:
        raise ValueError("Reference has no measurable duration")
    # Cap the number of tiny frames even for long source files.
    hz = min(4, 6000 / duration)
    raw = ff("-i", video, "-an", "-vf", f"fps={hz},scale=64:36", "-pix_fmt",
             "gray", "-f", "rawvideo", "pipe:1")
    frames = np.frombuffer(raw, np.uint8).reshape(-1, 36, 64)
    cuts = []
    if len(frames) > 1:
        delta = np.abs(np.diff(frames.astype(np.int16), axis=0)).mean(axis=(1, 2))
        for i in np.flatnonzero(delta > 28):
            when = (int(i) + 1) / hz
            if when < duration and when - (cuts[-1] if cuts else 0) >= .65:
                cuts.append(when)
    lengths = np.diff([0, *cuts, duration])
    sheet = Image.new("RGB", (768, 4*156), "#161c19")
    draw = ImageDraw.Draw(sheet)
    hues = Counter()
    luminance=[]
    for i in range(12):
        t = min(max(0, duration-.25), duration*(i+.5)/12)
        data = ff("-ss", t, "-i", video, "-frames:v", 1, "-vf",
                  "scale=250:128:force_original_aspect_ratio=decrease",
                  "-c:v", "png", "-f", "image2pipe", "pipe:1")
        if not data:
            continue
        pic = Image.open(io.BytesIO(data)).convert("RGB")
        luminance.append(float(np.array(pic.convert("L").resize((40,40))).mean())/255)
        x,y = (i%3)*256, (i//3)*156
        sheet.paste(pic, (x+(256-pic.width)//2, y+(130-pic.height)//2))
        draw.text((x+6,y+132), f"{int(t)//60:02}:{t%60:04.1f}", fill="white")
        for r,g,b in np.asarray(ImageOps.contain(pic,(40,40))).reshape(-1,3)/255:
            h,s,v = colorsys.rgb_to_hsv(r,g,b)
            if s > .28 and v > .25:
                hues[int(h*24)%24] += 1
    color = "#73EEA2"
    if hues:
        hue = (hues.most_common(1)[0][0]+.5)/24
        color = "#%02X%02X%02X" % tuple(round(c*255) for c in colorsys.hsv_to_rgb(hue,.46,.96))
    stream = info["streams"][0]
    landscape = stream["width"] > stream["height"]
    median = round(statistics.median(lengths),2) if cuts else None
    profile = {"duration_seconds": duration, "sample_hz": hz, "estimated_cuts": cuts,
               "observations":{"shot_seconds_quartiles":[round(float(v),2) for v in np.percentile(lengths,[25,50,75])],
                               "mean_luminance":round(float(np.mean(luminance)),3) if luminance else None,
                               "sample_times":[round(min(max(0,duration-.25),duration*(i+.5)/12),2) for i in range(12)]},
               "median_shot_seconds": median, "samples": "reference.jpg",
               "style": {"format": "landscape" if landscape else "portrait", "accent": color,
                         "caption_chars": 13 if median and median < 3 else 18}}
    directory.mkdir(parents=True, exist_ok=True)
    sheet.save(directory/"reference.jpg", quality=92)
    (directory/"reference.json").write_text(json.dumps(profile,indent=2),encoding="utf8")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    analyze(args.video,args.output)
