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


sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"yijureel-voice"))
import speech

def qwen_writer(settings):
    model=local_qwen()
    def write(temp,words):
        raw=temp.with_suffix(".raw.wav")
        for retry in range(2):
            speech.write_audio(raw,*next(speech.batch(model,[words],settings,retry)))
            import wave
            with wave.open(str(raw)) as f:
                seconds=f.getnframes()/f.getframerate()
            if seconds>=.4 and seconds<max(4,len(words)*.46) and seconds>len(words)/18:break
        else:raise ValueError("口播时长异常，请复核读法 "+words[:20])
        result=speech.level(raw,temp)
        raw.unlink()
        return result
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
    report=folder/"levels.json"
    levels=json.loads(report.read_text("utf8")) if report.exists() else {}
    for i, scene in enumerate(story["scenes"], 1):
        segments = [(f"{i:03}-{j:02}", b["voice"]) for j,b in enumerate(scene.get("beats", []),1)]
        for name, words in segments or [(f"{i:03}", scene["voice"])]:
            target = folder / f"{name}.wav"
            key=hashlib.sha256(json.dumps([speech.CONFIG,settings,words],sort_keys=True,ensure_ascii=False).encode()).hexdigest()
            active[name]=key
            if target.exists() and takes.get(name)==key:
                continue
            if write is None:write=qwen_writer(settings)
            temp = target.with_suffix(".part.wav")
            levels[name]=write(temp, words)
            report.write_text(json.dumps(levels),"utf8")
            temp.replace(target)
            takes[name]=key
            pending=index.with_suffix(".tmp")
            pending.write_text(json.dumps(takes),"utf8");pending.replace(index)
    pending=index.with_suffix(".tmp")
    pending.write_text(json.dumps(active),"utf8");pending.replace(index)


if __name__ == "__main__":
    synthesize(Path(sys.argv[1]).resolve())
