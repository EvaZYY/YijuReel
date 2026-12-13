"""Cut at linguistic boundaries. Use the same spoken clock for captions and cues."""
import re, json, math, logging, hashlib
from pathlib import Path
import numpy as np
from functools import lru_cache
ROOT=Path(__file__).parent
RULES=json.loads((ROOT/'timing.json').read_text('utf8'))
STOPS='，。！？、：；,.!?:;—'
PROTECTED=re.compile('|'.join([re.escape(x) for x in sorted(RULES['terms'],key=len,reverse=True)])+
    r'|[a-zA-Z0-9]+(?:[._/-][A-Za-z0-9]+)*(?: [A-Za-z0-9]+(?:[._/-][A-Za-z0-9]+)*)*(?:倍速|分钟|小时|秒|%|元|倍)?|[一二三四五六七八九十两百千万]+(?:步|件事|分钟|小时|秒|倍|次|处)',re.I)

@lru_cache(None)
def segmenter():
    import jieba
    jieba.setLogLevel(logging.ERROR)
    return jieba.Tokenizer()

def boundaries(text):
    bounds={0,len(text)}
    for _,a,b in segmenter().tokenize(text):
        bounds.add(a);bounds.add(b)
    for m in PROTECTED.finditer(text):
        bounds.add(m.start());bounds.add(m.end())
        bounds.difference_update(range(m.start()+1,m.end()))
    return sorted(i for i in bounds if i==len(text) or i==0 or (text[i] not in STOPS+' ”）】' and text[i-1] not in '“（【'))

def split(text,limit):
    if not text:raise ValueError('Empty narration')
    points=boundaries(text)
    best={0:(0,[])}
    for end in points[1:]:
        options=[]
        for start in reversed(points[:points.index(end)]):
            s=text[start:end].strip()
            if not s:continue
            length=len(s)
            if length>limit and options:break
            cost=8+((length-min(13,limit))*.22)**2+max(0,length-limit)**2*4
            cost+=max(0,6-length)**2*1.9
            if end<len(text) and s[-1] not in STOPS:
                cost+=12
                if s.endswith(('的','把','让','给','和','要','再','从','到','一','用','在','为','将','第','有','还','去','就','个','这','那','并','是','跟','或者','根据','以及','只要','一个','自己','直接')):cost+=12
                if text[end:].startswith(('的','了','吗','呢','着','们','来着','就行','以及')):cost+=11
                if text[end:].startswith(('再把','然后','接着','就能','可以','就是','不要','直接','让','把','有','以及','先','才能','不需要','其实','或者','最后','比如','希望','需要')):cost-=7
            if s.endswith(('所以','因为','那些','这种','一份','专属','导出','幻觉','每月','来建','做成','后面')):cost+=15
            if any(c in s[:-1] for c in '。！？'):cost+=18
            options.append((best[start][0]+cost,best[start][1]+[text[start:end]]))
        if options:best[end]=min(options,key=lambda x:x[0])
    return best[len(text)][1]

def clock_for(folder,i,j,words,clocks):
    key=f'{i:03}-{j:02}'
    data=clocks.get(key,{})
    if data.get('text')!=words:return None
    if data.get('sha256')!=hashlib.sha256((folder/'audio'/(key+'.wav')).read_bytes()).hexdigest():return None
    values=data.get('times',[])
    if len(values)!=len(words)+1 or any(a>b for a,b in zip(values,values[1:])):return None
    return values

def pages(words,limit,levels,clock=None,fps=30,breaks=None):
    lines=split(words,limit)
    if breaks:
        legal=set(boundaries(words))
        if sorted(set(breaks))!=breaks or not all(i in legal and 0<i<len(words) for i in breaks):
            raise ValueError("字幕断点不能切开保护词")
        lines=[words[a:b] for a,b in zip([0]+breaks,breaks+[len(words)])]
    n=len(levels)
    if len(lines)>n:raise ValueError('口播太短，无法分屏')
    bounds=[0]
    pos=0
    weights=[max(.1,len(re.sub('[^a-zA-Z0-9\u4e00-\u9fff]','',line))) for line in lines]
    minimum=[max(1,math.ceil(w*fps/13)) for w in weights]
    if sum(minimum)>n:minimum=[1]*len(lines)
    for k,line in enumerate(lines[:-1]):
        pos+=len(line)
        estimate=round(n*sum(weights[:k+1])/sum(weights))
        if clock:target=round(clock[pos]*fps)-1
        else:
            lo=max(0,estimate-4);hi=min(n,estimate+5)
            target=lo+int(np.argmin(levels[lo:hi])) if hi>lo else estimate
        bounds.append(max(bounds[-1]+minimum[k],min(target,n-sum(minimum[k+1:]))))
    return lines,bounds

def cues(words,items,direction,clock,seconds):
    anchors=direction.get("anchors")
    if anchors is None:anchors=items
    if not anchors or len(anchors)!=len(items):return []
    points=[];cursor=0
    for label in anchors:
        if not label:continue
        i=words.lower().find(label.lower(),cursor)
        if i<0:return []
        cursor=i+len(label)
        time=clock[i] if clock else seconds*i/len(words)
        points.append(max(0,round(time-RULES['lead'],3)))
    if len(points)!=len(items) or any(b-a<RULES['min_switch'] for a,b in zip(points,points[1:])):return []
    if seconds-points[-1]<RULES['min_switch']:return []
    return points
