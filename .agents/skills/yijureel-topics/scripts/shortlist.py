"""Shortlist verified events within a widening freshness window."""
import argparse
import json
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse


def timestamp(value):
    date = datetime.fromisoformat(value.replace("Z","+00:00"))
    if date.utcoffset() is None:
        raise ValueError("Include a timezone offset in timestamps")
    return date


def web_link(value):
    url = urlparse(value)
    return url.scheme in {"http","https"} and bool(url.hostname)


def shortlist(rows, now):
    groups = {}
    for candidate in rows:
        when = timestamp(candidate["event_at"])
        if not now-timedelta(days=7)<=when<=now:
            continue
        if not all(candidate.get(k) for k in ("event_key","title","audience_question","proof","angle")):
            continue
        if not web_link(candidate["event_url"]):
            continue
        signals = []
        for signal in candidate["signals"]:
            if (signal.get("kind") in {"rising","rank","discussion","coverage"}
                    and signal.get("observation") and signal.get("origin") and web_link(signal["url"])
                    and now-timedelta(days=7)<=timestamp(signal["observed_at"])<=now):
                signals.append(signal)
        if not signals:
            continue
        key = candidate["event_key"].strip().casefold()
        entry = groups.setdefault(key, {**candidate, "signals":[]})
        if when > timestamp(entry["event_at"]):
            entry.update({k:v for k,v in candidate.items() if k!="signals"})
        for signal in signals:
            if signal not in entry["signals"]:
                entry["signals"].append(signal)

    def priority(event):
        signals=event["signals"]
        origins = {s["origin"].strip().casefold() for s in signals}
        tier = 3 if any(s["kind"]=="rising" for s in signals) else (
            2 if len(origins)>1 or any(s["kind"]=="rank" for s in signals) else 1)
        return tier, len(origins), timestamp(event["event_at"])

    for hours in (24,72,168):
        recent = [e for e in groups.values() if timestamp(e["event_at"])>=now-timedelta(hours=hours)]
        if len(recent)>=5 or hours==168:
            return {"as_of":now.isoformat(),"window_hours":hours,
                    "topics":sorted(recent,key=priority,reverse=True)[:5]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidates",type=Path)
    parser.add_argument("--as-of",required=True, help="ISO 8601 with UTC offset")
    args = parser.parse_args()
    print(json.dumps(shortlist(json.loads(args.candidates.read_text(encoding="utf-8-sig")),
                               timestamp(args.as_of)),ensure_ascii=False,indent=2))
