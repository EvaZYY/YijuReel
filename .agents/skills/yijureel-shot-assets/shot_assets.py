"""Materialize reusable artwork and record the exact assets used in a production."""
import base64
import argparse
import hashlib
import json
import math
import re
import sqlite3
from pathlib import Path
from xml.etree import ElementTree as ET

ATELIER=json.loads(Path(__file__).with_name("atelier-parts.json").read_text("utf8"))


def write_json(path, data):
    pending = path.with_suffix(".part")
    pending.write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf8")
    pending.replace(path)


def validate_parts(brief):
    parts = {}
    for part in brief.get("parts", []):
        key = part["id"]
        if not re.fullmatch(r"[a-z][a-z0-9-]{0,47}", key) or key in parts:
            raise ValueError("共享零件编号无效或重复")
        raw = part["svg"]
        if len(raw) > 40000 or "<!" in raw or not part["purpose"].strip():
            raise ValueError("共享零件需要简洁 SVG 和用途")
        root = ET.fromstring(raw)
        bounds=[float(x) for x in root.get("viewBox","").replace(","," ").split()]
        if root.tag.split("}")[-1] != "svg" or len(bounds)!=4 or not all(map(math.isfinite,bounds)) or min(bounds[2:])<=0 or len(list(root.iter())) > 200:
            raise ValueError("共享零件缺少画布或过于复杂")
        for node in root.iter():
            tag = node.tag.split("}")[-1]
            if tag not in "svg g rect path line circle ellipse polygon polyline".split():
                raise ValueError("共享零件只允许静态几何形状")
            node.tag = tag
            for name, value in node.attrib.items():
                if name not in "viewBox x y width height d points cx cy r rx ry x1 x2 y1 y2 fill stroke stroke-width opacity transform stroke-linecap stroke-linejoin".split() or not re.fullmatch(r"[a-zA-Z0-9#.,() +%-]+", value) or "url" in value.lower():
                    raise ValueError("共享零件属性无效")
        root.set("xmlns", "http://www.w3.org/2000/svg")
        parts[key] = ET.tostring(root, encoding="utf-8")
    for page in brief["scenes"]:
        ids = page.get("part_ids", [])
        if not isinstance(ids, list) or any(key not in parts for key in ids):
            raise ValueError("分镜引用了未知零件")
    return parts


def prepare(job, brief, db, imported=None):
    imported=imported or {}
    parts = validate_parts(brief)
    dest = job / "shot-assets"
    dest.mkdir(exist_ok=True)
    assets, pages = {}, []
    for page in brief["scenes"]:
        uses = list(page["materials"])
        for key in page.get("part_ids", []):
            asset = "part/" + key
            data = parts[key]
            digest = hashlib.sha256(data).hexdigest()
            name = digest + ".svg"
            path = dest / name
            if not path.exists():
                path.write_bytes(data)
            assets[asset] = dict(file="shot-assets/" + name, sha256=digest, source="本片原创矢量", license="project-artwork")
            uses.append(dict(asset=asset, purpose=next(p["purpose"] for p in brief["parts"] if p["id"] == key)))
        for item in page["materials"]:
            key = item["asset"]
            if key not in assets:
                if key in imported:
                    assets[key]=imported[key]
                    continue
                if key in ATELIER:
                    data=ATELIER[key]["svg"].encode()
                    digest=hashlib.sha256(data).hexdigest()
                    path=dest/(digest+".svg")
                    if not path.exists():path.write_bytes(data)
                    assets[key]=dict(file="shot-assets/"+path.name,sha256=digest,source="YijuReel Studio",license="MIT",title=key)
                    continue
                row = db.execute("SELECT pack,source,sha256 FROM asset WHERE id=?", (key,)).fetchone()
                if row is None:
                    raise ValueError("素材库缺少 " + key)
                license_id = "MIT" if key.startswith("tabler/") else "CC0-1.0" if key.startswith(("kenney/", "haven/", "kenney_interfacesounds/", "kenney_musicjingles/")) else "见随包素材许可清单"
                assets[key] = dict(pack=row[0], source=row[1], sha256=row[2], license=license_id)
        pages.append(dict(scene=page["scene"], card=page.get("card",page["pattern"]), uses=uses,
                          before=page["before"], after=page["after"], cues=page["cues"]))
    manifest = {"assets":assets,"scenes":pages}
    write_json(job/"shot-assets.json", manifest)
    return manifest


def reader(job, catalog_reader):
    path = job / "shot-assets.json"
    assets = json.loads(path.read_text("utf8"))["assets"] if path.exists() else {}
    def get(key):
        if key.startswith("local/"):
            asset=assets[key]
            digest=asset["sha256"]
            ext=Path(asset["file"]).suffix.lower()
            if not re.fullmatch("[a-f0-9]{64}",digest) or ext not in (".png",".jpg",".jpeg",".webp"):
                raise ValueError("导入图片无效")
            data=(job/"shot-assets"/(digest+ext)).read_bytes()
            if hashlib.sha256(data).hexdigest()!=digest:raise ValueError("导入图片内容已改变")
            return "data:image/"+ext[1:].replace("jpg","jpeg")+";base64,"+base64.b64encode(data).decode()
        if not key.startswith(("part/","atelier/")):
            return catalog_reader(key)
        digest = assets[key]["sha256"]
        if not re.fullmatch("[a-f0-9]{64}", digest):
            raise ValueError("素材校验值无效")
        data = (job / "shot-assets" / (digest+".svg")).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("镜头零件内容已改变")
        return "data:image/svg+xml;base64," + base64.b64encode(data).decode()
    return get


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("brief",type=Path,help="作品的 visual-brief.json")
    args=parser.parse_args()
    job=args.brief.resolve().parent
    brief=json.loads(args.brief.read_text("utf8"))
    catalog=Path(__file__).resolve().parents[1]/"yijureel-materials/assets/catalog.sqlite"
    story_path=job/"story.json"
    story=json.loads(story_path.read_text("utf8")) if story_path.exists() else {}
    db=sqlite3.connect(catalog.as_uri()+"?mode=ro",uri=True)
    try:prepare(job,brief,db,story.get("imported_images",{}))
    finally:db.close()
