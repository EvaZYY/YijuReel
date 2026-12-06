"""Place editorial pauses without changing a character of approved narration."""
import json
import re
from pathlib import Path

RULES = json.loads(Path(__file__).with_name("rules.json").read_text("utf8"))
HOLDS = RULES["holds"]


def marks_for(voice, marks):
    ends = {}
    for mark in marks if isinstance(marks, list) else []:
        if not isinstance(mark, dict):
            continue
        after, kind = mark.get("after"), mark.get("kind")
        if not isinstance(kind, str) or kind not in HOLDS or not isinstance(after, str) or not after.strip():
            continue
        if voice.count(after) != 1:
            continue
        end = voice.index(after) + len(after)
        if end<len(voice) and after[-1] not in "，。？！；：,.?!;…" and voice[end] not in "，。？！；：,.?!;…\r\n":
            continue
        if voice[end-1].isdigit() and re.match(r"[.,]\d",voice[end:]):
            continue
        punctuation = re.match(r'[\s，。？！；：,.?!;…”」』）)]*', voice[end:])
        end += punctuation.end()
        ends[end] = {"after": after, "kind": kind}
    return sorted(ends.items())


def phrasing(voice, marks, cadence, segment):
    start = 0
    parts = []
    for end, mark in marks_for(voice, marks) + [(len(voice), None)]:
        if end == start:
            continue
        units = segment(voice[start:end], cadence)
        parts.extend((text, None) for text in units)
        if mark:
            parts[-1] = (units[-1], mark["kind"])
        start = end
    return parts


def distribute(beats, budget, fps):
    caps = [round(HOLDS[b["pause_kind"]]["seconds"] * fps) for b in beats]
    total = sum(caps)
    usable = min(max(0, budget), total)
    if not total:
        return
    frames = [cap * usable // total for cap in caps]
    remainder = sorted(range(len(caps)), key=lambda i: caps[i] * usable % total, reverse=True)
    for i in remainder[:usable-sum(frames)]:
        frames[i] += 1
    for beat, count in zip(beats, frames):
        beat["hold_after_seconds"] = count / fps
