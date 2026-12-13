
if(d.slides.some(slide=>slide.cuts?.length)){
  const layer=document.createElement('div');
  layer.id='cinema';
  stage.insertBefore(layer,q('.sub'));
  const baseFrame=window.drawFrame;
  const baseRead=window.readFrame;
  const preload=[];
  for(const src of [...Object.values(d.illustrations),...Object.values(d.poses).flat().map(f=>f.src)]){
    const img=new Image();img.src=src;preload.push(img);
  }
  window.directorReady=Promise.all(preload.map(im=>im.decode()));
  let current,tiles=[],set,bird,heading;
  function element(parent,tag,css,text){
    const node=document.createElement(tag);node.className=css;
    if(text)node.textContent=text;
    parent.append(node);return node;
  }
  function compose(cut,slide){
    current=cut;
    const kind=cut.layout;
    const solo=['timeline','compare','steps','gallery','desk','sequence','quote','evidence','layers','slide','subtitle'].includes(kind);
    const fullArt=kind==='art'&&(slide.composition==='wide'||cut.beat%3===0);
    stage.classList.add('directed');
    stage.classList.toggle('reading',!['hero','result','duo'].includes(kind));
    stage.classList.toggle('without-host',solo||fullArt||!d.host);
    stage.classList.toggle('draw-art',kind==='art');
    stage.classList.toggle('on-right',cut.side==='right');
    for(const [key,im] of backdrops)im.hidden=key!==cut.room;
    layer.replaceChildren();
    element(layer,'div','scene-index',d.chapters[slide.chapter]);
    set=element(layer,'section','set '+kind);
    heading=element(set,'h1','',cut.title);
    const group=element(set,'div','group');
    if(['hero','duo','result','focus','stack'].includes(kind)){
      const object=element(set,'img','object');
      object.src=d.illustrations[cut.prop];
    }
    if(kind==='timeline')element(group,'div','playhead');
    if(kind==='waveform'||kind==='timeline'){
      const sound=element(set,'div','wave');
      for(const peak of cut.levels)element(sound,'i','').style.height=(6+peak*94)+'%';
    }
    if(kind==='layers'){
      const plates=element(set,'div','plates');
      element(plates,'img','land').src=d.illustrations.garden;
      element(plates,'img','land alt').src=d.illustrations.sunset;
      if(d.host)element(plates,'img','actor').src=d.poses.explain?.[0].src||d.host;
    }
    if(kind==='slide'){
      const demo=element(set,'div','demo');
      element(demo,'div','headline',cut.items[0].text);
      element(demo,'div','copy',cut.items.slice(1).map(x=>x.text).join(' · '));
      element(demo,'img','').src=d.illustrations[cut.prop];
    }
    if(kind==='meter')element(element(set,'div','gauge'),'i','level');
    if(kind==='evidence')element(set,'img','screenshot').src=d.illustrations[cut.asset];
    tiles=cut.items.map(item=>{
      const cell=element(group,'div','tile'+(kind==='quote'?'':' paper'));
      const im=element(cell,'img',item.picture?'vignette':'');
      im.src=d.illustrations[item.picture||item.icon];
      if(cut.values?.length)element(element(cell,'div','range'),'i','bar');
      element(cell,'span','',item.text);
      return cell;
    });
    bird=['duo','hero','result'].includes(kind)?element(layer,'img','crane'):null;
    if(bird)bird.src=d.illustrations[kind==='result'?'fly':'mail'];
  }
  const clamp=v=>Math.max(0,Math.min(v,1));
  window.drawFrame=function(time){
    baseFrame(time);
    const page=d.slides[active];
    const cut=page.cuts.findLast(c=>c.start<=time+.00001)||page.cuts[0];
    if(current!==cut)compose(cut,page);
    const age=Math.max(0,time-cut.start),p=clamp(age/cut.seconds);
    const motion=d.motion;
    const side=cut.side==='right'?-1:1;
    const reveal=1-(1-clamp(age/motion.enter))**3;
    const times=cut.cueTimes||[];
    const index=times.findLastIndex(start=>age>=start);
    set.classList.toggle('timed',times.length>0);
    set.classList.toggle('numeric',!!cut.values?.length);
    heading.style.transform='translateY('+((1-reveal)*10)+'px)';
    tiles.forEach((cell,i)=>{
      const delay=cut.layout==='chat'?(times[i]??i*cut.seconds*.55/tiles.length):Math.min(motion.stagger,cut.seconds*.24/tiles.length)*i;
      const z=clamp((age-delay)/motion.enter),e=(1-z)**3;
      const activeTile=i===index&&['timeline','steps','split','stack','desk','gallery','focus','sequence','compare','chat'].includes(cut.layout);
      cell.classList.toggle('chosen',activeTile);
      const elapsed=activeTile?age-times[i]:0;
      const lift=activeTile?-5*clamp(elapsed/.13):0;
      if(cut.values?.length)cell.querySelector('.bar').style.transform='scaleX('+(cut.values[i]/Math.max(1,...cut.values)*(1-(1-clamp(age/1.1))**3))+')';
      if(cut.layout==='quote'){
        const line=cell.querySelector('span');
        line.style.clipPath='inset(0 '+(100*(1-clamp((age-delay)/Math.min(.62,cut.seconds*.27))))+'% 0 0)';
      }
      const tilt=cut.layout==='gallery'?(i%2?3:-3)*(activeTile?.15:1):0;
      cell.style.opacity=i===0?1:clamp(z*2);
      cell.style.transform='translate('+(-side*e*18)+'px,'+(e*24+lift)+'px) rotate('+tilt+'deg) scale('+(1-e*.08)+')';
    });
    if(cut.layout==='timeline'){
      const position=times.length?(index<0?0:(index+clamp((age-times[index])/((times[index+1]??cut.seconds)-times[index])))/times.length):p;
      q('.playhead').style.left=(2+position*96)+'%';
    }
    if(cut.layout==='waveform'||cut.layout==='timeline'){
      const bars=set.querySelectorAll('.wave i');
      bars.forEach((bar,i)=>bar.style.background=i/bars.length<=p?'#f8c069':'#fff7df80');
    }
    if(cut.layout==='slide'){
      q('.demo .headline').style.fontSize=(1.65-.58*clamp((p-.2)*3))+'em';
      q('.demo img').style.opacity=clamp((p-.3)*5);
      q('.demo .copy').style.opacity=clamp((p-.48)*5);
    }
    if(cut.layout==='layers'){
      const actor=set.querySelector('.actor');
      if(actor)actor.style.transform='translateX('+(-90+clamp(p*2)*90)+'%)';
      set.querySelector('.land.alt').style.clipPath='inset(0 '+(100*(1-clamp((p-.47)*3)))+'% 0 0)';
    }
    if(cut.layout==='folder')tiles.forEach((cell,i)=>{
      const z=clamp((p-.45-i*.1)*5);
      cell.style.transform='translateY('+(-z*22)+'px) rotate('+((i-1)*z*5)+'deg)';
    });
    if(cut.layout==='subtitle')tiles.forEach((cell,i)=>cell.style.color=i===index?'#ffcb52':'white');
    const object=set.querySelector('.object');
    if(object)object.style.transform='translateY('+((1-reveal)*12+Math.sin(age*2.2)*3)+'px) rotate('+(-6+reveal*4)+'deg)';
    if(bird){
      const x=side*(Math.min(age,2)*-32+35), y=Math.sin(age*2.4)*6-25*Math.sin(Math.PI*p);
      bird.style.transform='translate('+x+'px,'+y+'px) rotate('+Math.sin(age*2)*4+'deg)';
      bird.style.left=side===-1?'4%':'auto';
    }
    if(cut.layout==='meter')q('.level').style.transform='scaleX('+(.06+.94*clamp(p*1.45))+')';
    if(cut.layout==='evidence')q('.screenshot').style.transform='scale('+(1+.055*clamp(p*2))+')';
    if(d.host){
      const react=cut.seconds>=motion.minimum_reaction_seconds && p>motion.reaction_at;
      const pose=react?cut.reaction:cut.pose;
      narrator.classList.toggle('legacy',!d.customHost&&['explain','point','result'].includes(pose));
      const frames=d.poses[pose]||d.poses.explain;
      if(frames?.length){
        let ms=age*1000%frames.reduce((sum,f)=>sum+f.ms,0);
        for(const frame of frames){if(ms<frame.ms){if(narrator.src!==frame.src)narrator.src=frame.src;break}ms-=frame.ms}
      }
      narrator.style.transform='translateX('+(-side*(1-reveal)*16)+'px) translateY('+Math.sin(age*3)*1.7+'px)';
    }
    scenery.style.transform='scale('+(1.02+.022*p)+') translateX('+(side*(p-.5)*1.2)+'%)';
  };
  window.readFrame=function(){
    if(current.layout==='art')return baseRead();
    const bounds=stage.getBoundingClientRect();
    return [heading,...tiles].filter(node=>node.offsetWidth).map((node,i)=>{
      const r=node.getBoundingClientRect();
      const label=node.querySelector('span')||node;
      const box=label.getBoundingClientRect();
      return {scene:active+1,layout:d.w>d.h?'横屏':'竖屏',index:current.beat*100+i,text:node.textContent,
        visible:node.checkVisibility({opacityProperty:true}),fits:r.left>=bounds.left&&r.right<=bounds.right&&r.top>=bounds.top&&r.bottom<bounds.bottom-bounds.height*.1&&box.left>=r.left-2&&box.right<=r.right+2&&box.bottom<=r.bottom+2&&label.scrollWidth<=label.clientWidth+2};
    });
  };
  window.drawFrame(0);
}
