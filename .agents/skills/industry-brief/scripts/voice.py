"""Generate beat-aligned Mandarin narration with local Qwen CustomVoice."""
import json
import hashlib
import os
import subprocess
import sys
from pathlib import Path
from functools import lru_cache


def project_cache():
    root = next((p for p in Path(__file__).resolve().parents if (p / ".skill-build").is_dir()), None)
    return root / ".skill-build" if root else Path.cwd()


@lru_cache(maxsize=1)
def local_qwen():
    cache = project_cache()
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ.setdefault("NUMBA_CACHE_DIR", str(cache / "numba-cache"))
    os.environ.setdefault("NUMBA_DISABLE_JIT", "1")
    runtime = cache / "qwen-runtime"
    if runtime.is_dir():
        sys.path.insert(0, str(runtime))
    import torch
    from qwen_tts import Qwen3TTSModel

    model_dir = Path(os.environ.get("QWEN_TTS_MODEL_DIR", cache / "Qwen3-TTS-0.6B"))
    if not (model_dir / "speech_tokenizer/model.safetensors").is_file():
        raise FileNotFoundError(f"Missing local Qwen CustomVoice model: {model_dir}")
    gpu = torch.cuda.is_available()
    return Qwen3TTSModel.from_pretrained(str(model_dir), device_map="cuda:0" if gpu else "cpu",
            dtype=torch.bfloat16 if gpu and torch.cuda.is_bf16_supported() else torch.float32,
            attn_implementation="sdpa", local_files_only=True)


def qwen_writer(settings):
    import numpy as np
    import torch
    model = local_qwen()
    speaker = settings.get("speaker","Serena")
    # Synthetic character presets reuse adult speakers; keep final tempo independent of pitch.
    speaker, pitch = {"Kid-Sun": ("Dylan", 1.23), "Kid-Moon": ("Vivian", 1.14)}.get(speaker, (speaker, 1.0))
    speed = float(settings.get("speed",1.25))
    if not 0.5 <= speed <= 2:
        raise ValueError("Qwen tempo must be between 0.5 and 2.")

    def write(temp, words):
        with torch.inference_mode():
            waves, rate = model.generate_custom_voice(text=words, language="Chinese", speaker=speaker,
                    max_new_tokens=max(120, len(words)*10))
        pcm = np.asarray(waves[0], dtype="<f4").reshape(-1)
        if not pcm.size or not np.isfinite(pcm).all() or np.max(np.abs(pcm)) < .001:
            raise ValueError("Qwen produced empty or silent audio")
        audio_filter = f"atempo={speed}"
        if pitch != 1:
            audio_filter = f"asetrate={round(rate*pitch)},aresample={rate},atempo={speed/pitch:.6f}"
        subprocess.run(["ffmpeg","-v","error","-y","-f","f32le","-ar",str(rate),"-ac","1",
                        "-i","pipe:0","-af",audio_filter,"-c:a","pcm_s16le",str(temp)],
                       input=pcm.tobytes(),check=True)
    return write


def synthesize(path):
    story = json.loads(path.read_text(encoding="utf-8-sig"))
    folder = path.parent / "audio"
    folder.mkdir(exist_ok=True)
    settings = story.get("narration", {})
    engine = settings.get("engine","qwen")
    if engine != "qwen":
        raise ValueError("The bundled voice menu uses the local qwen engine.")
    write=None
    index=folder/"takes.json"
    takes=json.loads(index.read_text("utf8")) if index.exists() else {}
    active={}
    for i, scene in enumerate(story["scenes"], 1):
        segments = [(f"{i:03}-{j:02}", b["voice"]) for j,b in enumerate(scene.get("beats", []),1)]
        for name, words in segments or [(f"{i:03}", scene["voice"])]:
            target = folder / f"{name}.wav"
            key=hashlib.sha256(json.dumps([settings,words],sort_keys=True,ensure_ascii=False).encode()).hexdigest()
            active[name]=key
            if target.exists() and takes.get(name)==key:
                continue
            if write is None:write=qwen_writer(settings)
            temp = target.with_suffix(".part.wav")
            write(temp, words)
            temp.replace(target)
            takes[name]=key
            pending=index.with_suffix(".tmp")
            pending.write_text(json.dumps(takes),"utf8");pending.replace(index)
    pending=index.with_suffix(".tmp")
    pending.write_text(json.dumps(active),"utf8");pending.replace(index)


if __name__ == "__main__":
    synthesize(Path(sys.argv[1]).resolve())
