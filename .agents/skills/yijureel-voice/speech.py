"""Stable speech settings and a separate pronunciation layer for display copy."""
import hashlib, json, re, subprocess
from pathlib import Path
import numpy as np

CONFIG=json.loads((Path(__file__).with_name('speech.json')).read_text('utf8'))

def spoken(text,settings):
    for key,value in {**CONFIG['pronunciation'],**settings.get('pronunciation',{})}.items():
        text=re.sub(r'(?<![A-Za-z])'+re.escape(key)+r'(?![A-Za-z])',lambda _:value,text,flags=re.I)
    return text.strip().rstrip('，、：；')+'。' if text.strip().endswith(('，','、','：','；')) else text

def batch(model, lines, settings, retry=0):
    import torch
    texts=[spoken(x,settings) for x in lines]
    seed=int(hashlib.sha256('|'.join(texts).encode()).hexdigest()[:8],16)+retry
    torch.manual_seed(seed)
    speaker=settings.get('speaker','Serena')
    speaker,pitch={'Kid-Sun':('Dylan',1.23),'Kid-Moon':('Vivian',1.14)}.get(speaker,(speaker,1.0))
    speed=float(settings.get('speed',1.25))
    if not .5<=speed<=2:raise ValueError('配音速度超出范围')
    with torch.inference_mode():
        waves,rate=model.generate_custom_voice(text=texts,language='Chinese',speaker=speaker,
          temperature=CONFIG['temperature'],subtalker_temperature=CONFIG['sub_temperature'],top_k=25,
          top_p=.9,subtalker_top_k=25,max_new_tokens=max(120,max(map(len,texts))*6))
    assert len(waves)==len(texts)
    for wav in waves:
        pcm=np.asarray(wav,dtype='<f4').reshape(-1)
        if pcm.size<rate*.25 or not np.isfinite(pcm).all() or np.max(np.abs(pcm))<.001:raise ValueError('合成语音无效')
        chain=f'atempo={speed}'
        if pitch!=1:chain=f'asetrate={round(rate*pitch)},aresample={rate},atempo={speed/pitch:.6f}'
        yield pcm,rate,chain

def write_audio(target,pcm,rate,chain):
    tmp=target.with_suffix('.pending.wav')
    subprocess.run(['ffmpeg','-v','error','-y','-f','f32le','-ar',str(rate),'-ac','1','-i','pipe:0','-af',chain,'-c:a','pcm_s16le',str(tmp)],input=pcm.tobytes(),check=True)
    tmp.replace(target)

def loudness(path):
    result=subprocess.run(['ffmpeg','-v','info','-nostats','-i',str(path),'-af','ebur128=framelog=verbose','-f','null','-'],capture_output=True,check=True)
    return float(re.findall(rb'I:\s*([-\d.]+) LUFS',result.stderr)[-1])

def level(src,dest):
    before=loudness(src)
    if not -50<before<0:raise ValueError('语音电平异常，请重新配音')
    gain=CONFIG['target_lufs']-before
    tmp=dest.with_suffix('.level.wav')
    subprocess.run(['ffmpeg','-v','error','-y','-i',str(src),'-af',
        f'volume={gain:.2f}dB,alimiter=limit=0.83:attack=5:release=70:level=false:latency=true','-ar','24000','-ac','1','-c:a','pcm_s16le',str(tmp)],check=True)
    after=loudness(tmp)
    if abs(after-CONFIG['target_lufs'])>1.5:raise ValueError('口播响度超出校准范围')
    tmp.replace(dest)
    return dict(before=before,after=after,gain=round(gain,2))
