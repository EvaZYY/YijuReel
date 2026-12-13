"""Forced alignment of the exact approved copy with a local Whisper checkpoint."""
import os,json,sys,hashlib,re,subprocess
from pathlib import Path
import numpy as np
from scipy.ndimage import median_filter
from scipy.signal import resample_poly
import soundfile as sf

def dynamic_path(cost):
    n,m=cost.shape
    best=np.full((n+1,m+1),np.inf);best[0,0]=0
    step=np.zeros((n,m),np.uint8)
    for i in range(n):
        for j in range(m):
            choices=(best[i,j],best[i+1,j],best[i,j+1]+.2)
            move=min(range(3),key=choices.__getitem__)
            best[i+1,j+1]=cost[i,j]+choices[move];step[i,j]=move
    starts=np.zeros(n,dtype=int)
    i,j=n-1,m-1
    while i>=0 and j>=0:
        starts[i]=j
        move=step[i,j]
        if move!=1:i-=1
        if move!=2:j-=1
    return starts

def align(job,checkpoint,transcribe=False):
    import torch
    from transformers import WhisperForConditionalGeneration, WhisperFeatureExtractor
    from tokenizers import Tokenizer
    torch.set_num_threads(4)
    proc=WhisperFeatureExtractor.from_pretrained(str(checkpoint),local_files_only=True)
    tok=Tokenizer.from_file(str(checkpoint/'tokenizer.json'))
    model=WhisperForConditionalGeneration.from_pretrained(str(checkpoint),local_files_only=True,attn_implementation='eager').eval()
    heads=model.generation_config.alignment_heads
    prefix=[tok.token_to_id('<|'+x+'|>') for x in ['startoftranscript','zh','transcribe','notimestamps']]
    def timing(path,text):
        x,sr=sf.read(path,dtype='float32')
        nz=np.flatnonzero(abs(x)>max(12/32768,abs(x).max()*.009))
        x=x[max(0,nz[0]-480):nz[-1]+2881]
        duration=len(x)/sr
        if duration>29.8:raise ValueError('长句请先按停顿拆分')
        x=resample_poly(x,16000,sr)
        features=proc(x,sampling_rate=16000,return_tensors='pt').input_features
        enc=tok.encode(text,add_special_tokens=False)
        ids=prefix+enc.ids
        with torch.inference_mode():
            encoded=model.model.encoder(features)
            outputs=model.model.decoder(input_ids=torch.tensor([ids]),encoder_hidden_states=encoded.last_hidden_state,output_attentions=True,use_cache=False)
            weights=torch.stack([outputs.cross_attentions[l][0,h,len(prefix)-1:,:max(1,round(duration*50))] for l,h in heads]).float().numpy()
            heard=''
            if transcribe:
                gen=model.generate(encoder_outputs=encoded,language='zh',task='transcribe',max_new_tokens=100,do_sample=False)
                heard=tok.decode(gen[0].tolist(),skip_special_tokens=True)
        z=(weights-weights.mean(axis=1,keepdims=True))/(weights.std(axis=1,keepdims=True)+1e-6)
        score=median_filter(z,size=(1,1,7)).mean(axis=0)
        starts=dynamic_path(-score)
        anchors={}
        for (a,b),frame in zip(enc.offsets,starts):
            anchors.setdefault(a,frame*.02)
        anchors[0]=0.;anchors[len(text)]=duration
        points=sorted(anchors)
        times=np.interp(np.arange(len(text)+1),points,[anchors[a] for a in points])
        return dict(text=text,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),times=times.round(3).tolist(),heard=heard)
    story=json.loads((job/'script.json' if (job/'script.json').exists() else job/'story.json').read_text('utf-8-sig'))
    dst=job/'word-clock.json'
    data=json.loads(dst.read_text('utf8')) if dst.exists() else {}
    for i,s in enumerate(story['scenes'],1):
        for j,b in enumerate(s['beats'],1):
            k=f'{i:03}-{j:02}'
            f=job/'audio'/(k+'.wav')
            if data.get(k,{}).get('sha256')==hashlib.sha256(f.read_bytes()).hexdigest() and data[k]['text']==b['voice'] and (not transcribe or data[k]['heard']):continue
            row=data[k]=timing(f,b['voice'])
            temp=dst.with_suffix('.pending')
            temp.write_text(json.dumps(data,ensure_ascii=False),'utf8');temp.replace(dst)
            print(k,row['heard'],flush=True)
if __name__=='__main__':align(Path(sys.argv[1]),Path(sys.argv[2]),'--transcribe' in sys.argv)
