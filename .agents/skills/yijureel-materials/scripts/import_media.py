"""Import an authorized local image, cue or music file into the optional offline library."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

TYPES={"image":{".png",".jpg",".jpeg",".webp"},"music":{".wav",".mp3",".flac",".ogg"},"sound":{".wav",".mp3",".flac",".ogg"}}
LICENSES=("CC0-1.0","CC-BY-4.0","user-authorized")
INTERFACES=Path(__file__).resolve().parents[1]/"interfaces"

def register(library, path, kind, title, source, license_id, author, entity=""):
    ext=path.suffix.lower()
    if ext not in TYPES[kind] or license_id not in LICENSES or not title.strip() or not source.strip():
        raise ValueError("请核对素材类型、名称、来源和授权")
    if license_id!="user-authorized" and urlsplit(source).scheme not in ("https","http"):
        raise ValueError("CC 素材须填写原始资源页面")
    if license_id=="CC-BY-4.0" and not author.strip():
        raise ValueError("CC BY 须记录署名")
    data=path.read_bytes()
    if kind=="image":
        from PIL import Image
        with Image.open(path) as img:
            if img.format not in {"PNG","JPEG","WEBP"} or img.width*img.height>16000000:raise ValueError("图片格式或尺寸不支持")
            img.verify()
    else:
        import subprocess
        codec=subprocess.check_output(["ffprobe","-v","error","-select_streams","a:0","-show_entries","stream=codec_name","-of","csv=p=0",str(path)],text=True)
        if not codec.strip():raise ValueError("素材没有可用音轨")
    digest=hashlib.sha256(data).hexdigest()
    folder=library/digest
    folder.mkdir(parents=True,exist_ok=True)
    target=folder/("asset"+ext)
    target.write_bytes(data)
    item=dict(id=digest,kind=kind,title=title,source=source,author=author,license=license_id,file=target.name)
    if entity.strip() and kind=="image":
        item["entity"]=entity.strip()
    tmp=folder/"record.tmp"
    tmp.write_text(json.dumps(item,ensure_ascii=False),"utf8")
    tmp.replace(folder/"record.json")
    return item

def records(folder):
    items=[]
    for f in sorted(folder.glob("*/record.json")):
        item=json.loads(f.read_text("utf8"))
        if re.fullmatch("[0-9a-f]{64}",f.parent.name) and item.get("id")==f.parent.name and item.get("kind") in TYPES and item.get("license") in LICENSES and item.get("file") in {"asset"+s for s in TYPES[item["kind"]]}:
            items.append(item)
    return items

def matching_images(items, text):
    found={}
    for item in items:
        entity=item.get("entity","")
        if item["kind"]!="image" or not entity:continue
        term=re.escape(entity)
        if entity.isascii():
            term=r"(?<![a-z0-9])"+term+r"(?![a-z0-9])"
        if re.search(term,text,re.IGNORECASE):
            found.setdefault(entity.casefold(),item["id"])
    return list(found.values())

def inventory(folder):
    local=records(folder)
    bundled=json.loads((INTERFACES/"index.json").read_text("utf8"))
    return local+[dict(item,bundled=True) for item in bundled if not any(v["id"]==item["id"] for v in local)]

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("file",type=Path)
    p.add_argument("--kind",choices=TYPES,required=True)
    p.add_argument("--title",required=True)
    p.add_argument("--source",required=True)
    p.add_argument("--license",choices=LICENSES,required=True)
    p.add_argument("--author",default="")
    p.add_argument("--entity",default="",help="启用按软件或网站全名匹配稿件，例如 Pinterest")
    p.add_argument("--library",type=Path,default=Path.cwd()/".studio/library")
    a=p.parse_args()
    print(register(a.library,a.file,a.kind,a.title,a.source,a.license,a.author,a.entity)["id"])
