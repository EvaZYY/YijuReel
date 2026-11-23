"""Pick offline production assets once per project and bake reusable background plates."""
import argparse
import hashlib
import io
import json
import os
import random
import secrets
import sqlite3
import tempfile
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "assets/catalog.sqlite"
THEMES = json.loads((ROOT/"themes.json").read_text(encoding="utf-8"))


def catalog():
    return sqlite3.connect(DB.as_uri()+"?mode=ro&immutable=1", uri=True)


def stable_seed(folder):
    target = folder/"seed.txt"
    if not target.exists():
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            seed = Path(tmp)/"seed"
            seed.write_text(secrets.token_hex(12),encoding="ascii")
            try:
                os.link(seed,target)
            except FileExistsError:
                pass
    return target.read_text(encoding="ascii").strip()


def read_image(db,key):
    row = db.execute("SELECT kind,bytes FROM asset WHERE id=?",(key,)).fetchone()
    if not row:
        raise ValueError(f"Unknown material: {key}")
    with Image.open(io.BytesIO(row[1])) as source:
        return source.copy()


def select_theme(story, requested):
    if requested:
        if requested not in THEMES:
            raise ValueError("Unknown material theme: "+requested)
        return requested
    topic = (story["title"]+" "+story["industry"]).casefold()
    scores = {k:sum(term.casefold() in topic for term in theme["words"])
              for k,theme in THEMES.items()}
    return max(scores,key=scores.get) if any(scores.values()) else "general"


def shuffled(rng, candidates):
    options = list(candidates)
    rng.shuffle(options)
    return options


def plate(size,dark,picture,texture,icon,colors):
    w,h = size
    base = colors[1 if dark else 0]
    img = Image.new("RGB",size,base)
    if picture is not None:
        background = ImageOps.fit(picture.convert("RGB"),size,method=Image.Resampling.LANCZOS)
        img = Image.blend(img,background,.25 if dark else .32)
    if texture is not None:
        tile = texture.convert("RGBA")
        tile.thumbnail((100,100))
        strip = Image.new("RGBA",(w,round(h*.11)))
        for y in range(0,strip.height,tile.height):
            for x in range(0,w,tile.width):
                strip.paste(tile,(x,y))
        band = img.crop((0,0,w,strip.height)).convert("RGBA")
        band = Image.blend(band,Image.alpha_composite(band,strip),.13)
        img.paste(band.convert("RGB"),(0,0))
    if icon is not None:
        mask=icon.getchannel("A") if "A" in icon.getbands() else icon.convert("L")
        side=round(min(w,h)*.065)
        mask=mask.resize((side,side),Image.Resampling.LANCZOS)
        color = colors[2] if dark else colors[1]
        x,y=round(w*.79),round(h*.027)
        img.paste(color,(x,y,x+side,y+side),mask.point(lambda x:x*0.67))
    return img


def prepare(story,out,size):
    cfg=story.get("materials",{})
    fixed=cfg.get("background")
    fixed_element=cfg.get("element")
    mode=cfg.get("mode","custom" if fixed or fixed_element else
                 ("reference" if story.get("reference_style") else "auto"))
    if mode not in {"reference","custom","auto","classic"}:
        raise ValueError("Invalid materials.mode")
    if mode in {"classic","reference"} and not (fixed or fixed_element):
        return None
    if mode=="custom" and not (fixed or fixed_element):
        raise ValueError("Custom materials require a background or element")
    auto=mode=="auto" and not (fixed or fixed_element)
    folder=out/"materials"
    folder.mkdir(exist_ok=True)
    seed=str(cfg["seed"]) if "seed" in cfg else (stable_seed(folder) if auto else "")
    theme=select_theme(story,cfg.get("theme")) if auto else "general"
    signature={"version":2,"theme":theme,"size":size,"seed":seed,"mode":mode,
               "visuals":{k:hashlib.sha256((out/v).read_bytes()).hexdigest()
                          for k,v in (("background",fixed),("element",fixed_element)) if v}}
    key=hashlib.sha256(json.dumps(signature,sort_keys=True).encode()).hexdigest()[:20]
    dest=folder/key
    if not dest.exists():
        rng=random.Random(seed)
        spec=THEMES[theme]
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            batch=Path(tmp)/"plates"
            batch.mkdir()
            db=catalog() if auto else None
            try:
                photos=shuffled(rng,["haven/"+x for x in spec["photos"]])
                candidates=set()
                for name in (spec["icons"] if auto else ()):
                    prefix="tabler/"+name
                    candidates.update(r[0] for r in db.execute(
                        "SELECT id FROM asset WHERE id=? OR (id>=? AND id<?)",
                        (prefix,prefix+"-",prefix+".")) if not r[0].endswith(("-off","-filled")))
                icons=shuffled(rng,sorted(candidates))
                if theme in {"nature","education","culture","travel"} and auto:
                    scenes=[r[0] for r in db.execute("SELECT id FROM asset WHERE kind='scene' AND pack='Background Elements Remastered' ORDER BY id")]
                    photos.insert(1,rng.choice(scenes))
                if theme in {"nature","education"} and auto:
                    leaves=[r[0] for r in db.execute("SELECT id FROM asset WHERE pack='Foliage Sprites' ORDER BY id")]
                    icons.insert(1,rng.choice(leaves))
                textures=shuffled(rng,[r[0] for r in db.execute(
                    "SELECT id FROM asset WHERE pack=? AND kind='texture' ORDER BY id",(spec["texture"],))]) if auto else []
                colors=rng.choice(spec["colors"])
                rows=[]
                for i in range(3 if auto else 1):
                    photo=photos[i%len(photos)] if auto else None
                    icon=icons[i%len(icons)] if auto else None
                    texture=textures[i%len(textures)] if auto else None
                    pic=read_image(db,photo) if auto else None
                    mask=read_image(db,icon) if auto else None
                    pattern=read_image(db,texture) if auto else None
                    if fixed:
                        with Image.open(out/fixed) as im:
                            pic=ImageOps.exif_transpose(im).convert("RGB")
                    for dark in (False,True):
                        if fixed:
                            img=ImageOps.fit(pic,size,method=Image.Resampling.LANCZOS)
                            # Reserve contrast for foreground text while retaining the requested subject.
                            img=Image.blend(img,Image.new("RGB",size,colors[int(dark)]),.50)
                        else:
                            img=plate(size,dark,pic,pattern,mask,colors)
                        if fixed_element:
                            with Image.open(out/fixed_element) as im:
                                overlay=im.convert("RGBA")
                            overlay.thumbnail((size[0]//6,size[1]//7))
                            img.paste(overlay,(size[0]-overlay.width-size[0]//12,size[1]//10),overlay)
                        img.save(batch/f"{i}-{'dark' if dark else 'light'}.jpg",quality=89)
                    rows.append({"background":fixed or photo,"element":fixed_element or icon,"texture":texture})
            finally:
                if db is not None:
                    db.close()
            (batch/"selection.json").write_text(json.dumps({**signature,"plates":rows},
                      ensure_ascii=False,indent=2),encoding="utf-8")
            try:
                batch.rename(dest)
            except OSError:
                if not (dest/"selection.json").is_file():raise
    record=json.loads((dest/"selection.json").read_text(encoding="utf-8"))
    return dest, len(record["plates"])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="cmd",required=True)
    search=sub.add_parser("search")
    search.add_argument("text",nargs="?",default="")
    search.add_argument("--kind",choices=("photo","scene","texture","element","icon","particle","sound","jingle"))
    search.add_argument("--limit",type=int,default=30)
    export=sub.add_parser("export")
    export.add_argument("id")
    export.add_argument("output",type=Path)
    args=parser.parse_args()
    db=catalog()
    if args.cmd=="search":
        rows=db.execute("SELECT id,kind,pack FROM asset WHERE (id LIKE ? OR source LIKE ?) AND (? IS NULL OR kind=?) ORDER BY id LIMIT ?",
                        ("%"+args.text+"%","%"+args.text+"%",args.kind,args.kind,max(1,args.limit)))
        for row in rows:print(*row,sep="\t")
    else:
        row=db.execute("SELECT kind,format,bytes FROM asset WHERE id=?",(args.id,)).fetchone()
        if not row:parser.error("Unknown asset ID")
        if args.output.suffix.lower()!="."+row[1]:parser.error("Use the original extension: ."+row[1])
        args.output.parent.mkdir(parents=True,exist_ok=True)
        if row[0]=="icon":
            mask=Image.open(io.BytesIO(row[2]))
            rgba=Image.new("RGBA",mask.size,"#243932")
            rgba.putalpha(mask)
            rgba.save(args.output)
        else:
            args.output.write_bytes(row[2])
    db.close()
