"use strict";
const $=id=>document.getElementById(id);
const safe=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const names=["创作选题","制作参数","审阅稿件","风格与生成","作品交付"];
const voices={"女声":["Serena","Vivian","Ono_Anna","Sohee"],"男声":["Uncle_Fu","Dylan","Eric","Ryan","Aiden"],"合成童声":["Kid-Sun","Kid-Moon"]};
const voiceNotes={Serena:"温柔普通话",Vivian:"明亮普通话",Ono_Anna:"日语音色",Sohee:"韩语音色",Uncle_Fu:"沉稳普通话",Dylan:"北京话",Eric:"四川话",Ryan:"英语音色",Aiden:"清亮英语", "Kid-Sun":"少年感","Kid-Moon":"童话感"};
const defaults=()=>({step:0,mode:"custom",topic:"",sourceBody:"",industry:"",topics:[],ratio:"16:9",seconds:60,voice:"Serena",ref:"",rights:false,verbatim:false,room:""});
let s=defaults();
try{
 const old=JSON.parse(localStorage.getItem("yj-studio-v1"));
 if(old){
   Object.assign(s,old);
   if(!("sourceBody" in old)&&(/[\r\n]/.test(s.topic)||s.topic.length>150)){
     s.sourceBody=s.topic;
     s.topic=s.topic.trim().split(/\r?\n/)[0].slice(0,150);
   }
 }
}catch{}
let busy=false;
let library=[];
fetch("/library").then(r=>r.ok?r.json():[]).then(items=>{library=items;if(s.step===3&&!busy&&!document.getElementById("channelStyle")?.value)show()}).catch(()=>{});
const inputSnapshot=()=>({title:s.topic,body:s.sourceBody,source:s.source||""});
if(s.draft&&!s.reviewOriginal)s.reviewOriginal=inputSnapshot();
let savedLocally=false;
const persist=()=>{try{localStorage.setItem("yj-studio-v1",JSON.stringify(s));savedLocally=true}catch{savedLocally=false}};
function note(t,err=false){
 const status=$("status");
 status.textContent=t;status.className=err?"error":"";
 if(err)status.scrollIntoView({block:"nearest"});
}
const btn=(id,text,cls="")=>'<button id="'+id+'" class="'+cls+'">'+text+'</button>';
const paths={
 folder:'M3 7V5a1 1 0 011-1h6l2 3h8a1 1 0 011 1v11a1 1 0 01-1 1H4a1 1 0 01-1-1V7h10',
 plus:'M5 12h14M12 5v14',monitor:'M4 4h16q2 0 2 2v9q0 2-2 2H4q-2 0-2-2V6q0-2 2-2M8 21h8m-4-4v4',
 expand:'M4 9V4h5m6 0h5v5M4 15v5h5m6 0h5v-5',left:'M15 6l-6 6 6 6',right:'M9 6l6 6-6 6',close:'M6 6l12 12M6 18L18 6',
 upload:'M12 16V3M6 9l6-6 6 6M4 15v5h16v-5',clock:'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M12 7v5l3 2',
 frame:'M3 5h18v14H3z',sound:'M3 10v4m4-8v12m5-15v18m5-14v10m4-7v4',
 refresh:'M20 11a8 8 0 1 0-2 7m2-13v6h-6',check:'M4 12l5 5L20 6', pen:'M4 20l1-5L17 3l4 4L9 19zM14 6l4 4',
 hot:'M12 22C1 22 2 11 7 8q-1 4 2 5 6-5 3-11C23 9 24 22 12 22ZM12 22q-5-2 0-7 5 5 0 7',
 pin:'M8 4h8l-1 6 4 4H5l4-4zM12 14v7',play:'M7 4l13 8-13 8z',trash:'M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15m-8 4v7m4-7v7',
 arrow:'M4 12h16m-6-6 6 6-6 6',download:'M12 3v13m-5-5 5 5 5-5M4 17v4h16v-4',
 cloud:'M6 18a5 5 0 0 1-1-10 7 7 0 0 1 13 1 4.6 4.6 0 0 1 0 9m-10-3 3 3 5-6'
};
const icon=k=>'<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" fill="none"><path d="'+paths[k]+'"/></svg>';
document.querySelectorAll('[data-icon]').forEach(el=>el.insertAdjacentHTML('afterbegin',icon(el.dataset.icon)));
const rooms={night:"雨夜书房",attic:"阁楼时光",garden:"花园午后",craft:"手作工坊",sunset:"落日余晖",hall:"长廊"};
const keys=Object.keys(rooms);
let room=s.room||"night";
function preview(){
 const el=$("monitor");
 const pinned=s.room===room&&!s.ref;
 el.style.backgroundImage='url(/art/'+room+')';
 const [w,h]=s.ratio.split(":").map(Number);
 el.style.aspectRatio=w+'/'+h;el.style.width=Math.min(100,100*w/h/1.78)+'%';
 $("ratio").textContent=s.ratio;
 $("room-name").textContent=rooms[room]+(s.ref?" · 参考片优先":pinned?" · 已固定":s.room?" · 当前固定"+rooms[s.room]:" · 自动选景");
 $("pin").innerHTML=icon(pinned?"check":"pin")+(pinned?"恢复自动":"固定此景");
 $("pin").disabled=busy||!!s.ref||s.step===4;
 $("dots").innerHTML=keys.map(k=>'<button aria-label="'+rooms[k]+'" data-room="'+k+'" class="'+(k===room?'on':'')+'"></button>').join("");
}
$("monitor").onclick=e=>{
 const b=e.target.closest("button");if(!b)return;
 room=b.dataset.room||keys[(keys.indexOf(room)+(b.matches('.prev')?-1:1)+keys.length)%keys.length];preview()
};
$("pin").onclick=()=>{s.room=s.room===room?"":room;common()};
$("expand").onclick=()=>{$("viewer").showModal();$("zoom").append($("monitor"));preview()};
$("viewer").querySelector("button").onclick=()=>$("viewer").close();
$("viewer").onclose=()=>$("screen").append($("monitor"));
async function health(){
 let ok=false;
 try{ok=(await (await fetch('/health',{cache:'no-store',signal:AbortSignal.timeout(5000)})).json()).online}catch{}
 $("online").textContent=ok?"本地服务在线":"本地服务离线";$("online").classList.toggle("connected",!!ok);
}
health();setInterval(health,30000);
const foot=(action,text,back=true)=>'<div class="foot">'+(back?btn("back","← 上一步","link"):'<small>第 1 步，共 5 步</small>')+btn(action,text+icon("arrow"),"primary")+'</div>';
function common(){
 persist();
 $("steps").innerHTML=names.map((x,i)=>'<button data-step="'+i+'" class="'+(i===s.step?"now":i<s.step?"past":"")+'" '+(i>=s.step||busy?'disabled':'')+(i===s.step?' aria-current="step"':'')+'><span>'+(i<s.step?icon('check'):i+1)+'</span>'+x+'</button>').join("");
 for(const [id,v] of Object.entries({format:s.ratio,seconds:s.step===4?s.report.measured_seconds+" 秒":s.verbatim?"随稿件":s.seconds+" 秒",speaker:s.voice+" · 1.25×"}))$(id).lastChild.textContent=v;
 $("reset").disabled=busy;updatePresenter();
 document.body.classList.toggle('busy',busy);
 if($("count"))$("count").textContent=s.sourceBody.length+" / 12000";
 if($("verbatim")){$("verbatim").disabled=!s.sourceBody.trim();$("verbatim").checked=!!s.verbatim}
 preview();
}
for(const k of ["format","seconds","speaker"])$(k).append(document.createTextNode(" "));

function updatePresenter(){
 const image=document.querySelector("#monitor img");
 const src=s.presenter?"/presenters/"+s.presenter+".png":"/art/wave";
 const name=s.presenter?"自定义主持人":"星眸书伴";
 if(image.getAttribute("src")!==src)image.src=src;
 if(document.querySelector(".portrait img").getAttribute("src")!==src)document.querySelector(".portrait img").src=src;
 image.alt=name;$("host-name").textContent=name;
 $("default-license").hidden=!!s.presenter;
 $("default-presenter").hidden=!s.presenter;
 $("pick-presenter").disabled=$("default-presenter").disabled=busy||s.step===4;
}
const field=(id,label,value,area=false)=>'<label class="lbl" for="'+id+'">'+label+'</label>'+(area?'<textarea id="'+id+'">'+safe(value)+'</textarea>':'<input id="'+id+'" value="'+safe(value)+'">');
const editor=$("editor");
function rhythmNotes(scene){
 const marks=(scene.rhythm||[]).filter(mark=>scene.voice.split(mark.after).length===2);
 return marks.map(mark=>"“"+mark.after+"”后"+mark.label).join(" · ");
}
function originalPane(){
 const original=s.reviewOriginal||inputSnapshot();
 const first=original.firstDraft;
 const body=original.body||first||"本次仅提交了标题。";
 return '<section class="original-pane"><h3>原稿</h3><h4>'+safe(original.title)+'</h4>'+
   (first&&!original.body?'<p class="hint">仅提供了标题，下方保留首次生成的正文供对照。</p>':'')+
   '<p class="original-body">'+safe(body)+'</p>'+
   (original.source?'<a href="'+safe(original.source)+'" target="_blank" rel="noopener">选题来源 ↗</a>':'')+'</section>';
}
function show(){
 $("draft-deck").hidden=true;
 common();note("");let v="";
 document.querySelector(".grid").classList.toggle("review-layout",s.step===2||s.step===4);
 document.querySelector(".grid").classList.toggle("starting",s.step===0&&s.mode==="custom"||s.step===1);
 if(s.step===0){
 v='<div class="asidehead"><h2>开始创作</h2><small class="saved">'+icon('cloud')+(savedLocally?'已保存到本机':'当前草稿未保存')+'</small></div><div class="modes">'+['custom','hot'].map((m,i)=>'<button data-mode="'+m+'" class="mode '+(s.mode===m?'active':'')+'">'+icon(i?'hot':'pen')+(i?'发现热点':'自定义选题')+'</button>').join("")+'</div>';
 if(s.mode==="custom")v+='<label class="lbl" for="topic">视频标题 <em>*</em></label><input id="topic" required maxlength="150" value="'+safe(s.topic)+'" placeholder="用一句话描述你想讲的主题"><div class="lbl between"><label for="sourceBody">正文 <small>选填</small></label><button id="import" class="link">'+icon('upload')+'导入文稿</button><input type="file" hidden id="file" accept=".txt,.md,text/plain,text/markdown"></div><div class="writing"><textarea id="sourceBody" maxlength="12000" placeholder="粘贴口播稿、文章或笔记，也可以留空让 Codex 根据标题起草。">'+safe(s.sourceBody)+'</textarea><small id="count"></small></div><label class="switch"><input type="checkbox" role="switch" id="verbatim">保留原稿 <small>按原文配音，时长随稿件调整</small></label>'+foot("next","下一步",false);
 else v+=field("industry","想关注哪个行业？",s.industry)+'<p class="hint">留空将跨行业检索，展示最多 5 个附来源的选题。</p>'+btn("discover","查找热点","primary")+'<div class="results">'+s.topics.map((x,i)=>'<button data-topic="'+i+'">'+safe(x.title)+'<small>'+safe(x.reason)+'</small></button><a href="'+safe(x.url)+'" target="_blank" rel="noopener">查看来源 ↗</a>').join("")+'</div>';
 }else if(s.step===1){
 v='<h2>设定制作参数</h2><p class="hint">'+safe(s.topic.slice(0,100))+'</p>'+(s.verbatim?'<p class="notice">已保留原稿，时长以实际配音为准。</p>':'<label class="lbl" for="duration">目标时长 <small>15–300 秒</small></label><input id="duration" type="number" min="15" max="300" value="'+s.seconds+'">')+' <div class="lbl">视频画幅</div><div class="choices">'+["16:9","9:16","4:3","3:4"].map(x=>'<button data-ratio="'+x+'" class="'+(s.ratio===x?'active':'')+'"><i style="aspect-ratio:'+x.replace(":","/")+'"></i>'+x+'</button>').join("")+'</div><label class="lbl" for="voice">讲解音色</label><select id="voice">'+Object.entries(voices).map(([k,vs])=>'<optgroup label="'+k+'">'+vs.map(x=>'<option value="'+x+'" '+(x===s.voice?'selected':'')+'>'+x+' · '+voiceNotes[x]+'</option>').join("")+'</optgroup>').join("")+'</select><label class="lbl">试听 · 1.25 倍速</label><audio controls src="/voice/'+s.voice+'"></audio>'+foot("draft",s.verbatim?"核对原稿":"生成审阅稿");
 }else if(s.step===2){
 const d=s.draft;v='<h2>审阅稿件</h2><div class="review-columns">'+originalPane()+'<section class="revision-pane"><h3>修改稿</h3>'+field("title","作品标题",d.title)+field("intro","图文导语",d.intro,true)+d.scenes.map((x,i)=>'<div class="scene">'+field("head"+i,"第 "+(i+1)+" 段 · 小标题",x.headline)+field("voice"+i,"口播",x.voice,true)+'<p class="hint" id="rhythm'+i+'">'+safe(rhythmNotes(x))+'</p>'+field("body"+i,"图文正文",x.body,true)+field("labels"+i,"图解关键词（用顿号分隔）",(x.labels||[]).join("、"))+'</div>').join("")+'<div class="links">'+d.sources.map((x,i)=>'<p><a href="'+safe(x.url)+'" target="_blank" rel="noopener">['+(i+1)+'] '+safe(x.title)+'</a></p>').join("")+'</div>'+field("feedback","给 Codex 的修改意见",s.feedback||"")+btn("revise","按意见改稿")+'</section></div>'+foot("approve","通过稿件");
 }else if(s.step===3){
 v='<h2>选择参考风格</h2><p class="hint">默认按主题搭配素材，也可上传视频参考配色和字幕节奏。</p><label class="lbl" for="ref">参考视频（可选，最大 200 MB）</label><input id="ref" type="file" accept="video/*"><p class="hint">'+(s.ref?safe(s.refName)+'　'+btn("clearref","移除"):'当前使用默认剪辑风格')+'</p><p class="notice"><label><input id="rights" type="checkbox" '+(s.rights?'checked':'')+'> '+(s.presenter?'我拥有上传形象的使用权，或已获得相应用途的授权。':'我确认本次为非商业测试，或已取得星眸书伴的商用许可。')+'</label></p>'+foot("render","生成视频与图文");
 }else{
 const prefix="/job/"+s.product+"/";
 v='<div class="result"><h2>'+safe(s.draft.title)+'</h2><p class="hint">'+Number(s.report.measured_seconds).toFixed(1)+' 秒 · '+safe(s.ratio)+' · '+safe(s.voice)+'</p><video controls playsinline src="'+prefix+'video.mp4"></video>'+downloads(prefix,!!s.report.captions)+
   ((s.report.warnings||[]).length?'<details class="review-notes"><summary>制作提醒 · '+s.report.warnings.length+'</summary><p class="hint">'+safe(s.report.warnings.join("；"))+'</p></details>':'')+
   (s.presenter?'':'<small>星眸书伴仅供非商业测试，商用需授权。</small>')+'</div>';
 }
 editor.innerHTML=v;common();
 if(s.step===3){
   const section=document.createElement("details");
   section.className="advanced";
   let saved="";try{saved=localStorage.getItem("yj-channel-style")||""}catch{}
   section.open=!!(s.channelStyle||s.assets?.length||saved);
   section.innerHTML='<summary>更多选项 <small>频道偏好、补充素材与镜头卡</small></summary><a href="/shot-cards" target="_blank" rel="noopener">预览讲解镜头卡 ↗</a>'+field("channelStyle","频道画面偏好（可选）",s.channelStyle??saved,true)+
     '<label><input type="checkbox" id="remember-channel" '+(s.remember?'checked':'')+'> 将这段偏好用于以后的作品</label>';
   if(library.length)section.insertAdjacentHTML("beforeend",'<label class="lbl" for="library-assets">本机补充素材（可多选）</label><select multiple id="library-assets">'+library.map(item=>'<option value="'+safe(item.id)+'" '+(s.assets?.includes(item.id)?'selected':'')+'>'+safe(item.title)+' · '+safe(item.license)+'</option>').join("")+'</select>');
   editor.querySelector(".notice").before(section);
 }
 if(s.step===4)mountEditor(editor.querySelector("video"),"/job/"+s.product+"/");
}
let busyTimer;
function lock(on,task={}){
 clearInterval(busyTimer);
 busy=on;common();editor.inert=on;
 editor.setAttribute("aria-busy",String(on));
 const button=$(task.action||({topics:"discover",draft:s.step===2?"revise":"draft"})[task.kind]||task.kind);
 if(!button)return;
 if(!on){
   if(button.dataset.idleText)button.innerHTML=button.dataset.idleText;
   button.classList.remove("is-loading");
   button.disabled=false;
   return;
 }
 const wording={draft:"正在生成审阅稿",revise:"正在修改稿件",discover:"正在查找热点",render:"正在生成作品"};
 const label=wording[button.id];
 if(!label)return;
 button.dataset.idleText=button.innerHTML;
 button.classList.add("is-loading");
 button.disabled=true;
 const started=task.started||Date.now();
 const tick=()=>{button.textContent=label+" · "+Math.max(0,Math.floor((Date.now()-started)/1000))+" 秒"};
 tick();busyTimer=setInterval(tick,1000);
}
async function post(path,body,raw=false){const r=await fetch(path,{method:"POST",headers:raw?{}:{"Content-Type":"application/json"},body:raw?body:JSON.stringify(body)});if(!r.ok)throw Error((await r.json().catch(()=>({}))).error||"请求失败");return r.json()}
const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
async function poll(task){
 for(;;){
   let response;
   try{response=await fetch("/job/"+task.id+"/status",{cache:"no-store",signal:AbortSignal.timeout(12000)})}catch{}
   if(!response||response.status>=500){
     note("暂时连不上工作台，正在恢复进度查询。草稿已保留。");
     await wait(3000);continue;
   }
   if(!response.ok)throw Error("工作台找不到这次任务。请重新提交。");
   const j=await response.json();
   if(task.kind==="render"&&(j.deckReady||j.pilotReady)&&j.state==="working"){
     $("draft-deck").href="/job/"+task.id+(j.deckReady?"/deck.html?preview":"/pilot.html");
     $("draft-deck").textContent=j.deckReady?"预览有声分镜 ↗":"查看首批试镜图解 ↗";
     $("draft-deck").hidden=false;
   }
   if(j.state==="error")throw Error(j.message);
   if(j.state==="done"){
     if(task.kind==="topics")s.topics=j.result;
     else if(task.kind==="draft"){
       if(task.action!=="revise"&&!(s.step===2&&!task.action)){
         s.reviewOriginal=task.original||inputSnapshot();
         if(!s.reviewOriginal.body)s.reviewOriginal.firstDraft=[j.result.intro,...j.result.scenes.map(x=>x.body)].join("\n\n");
       }
       s.draft=j.result;s.step=2;s.feedback="";
     }else{s.report=j.result;s.product=task.id;s.step=4;loadWorks().catch(()=>{})}
     delete s.pending;go(s.step);
     if(task.kind==="topics"&&!s.topics.length)note("近期没有可核实的候选，试试其他行业。");
     return;
   }
   note(j.message+(task.kind==="render"?"　·　已用 "+Math.max(0,Math.floor((Date.now()-task.started)/1000))+" 秒，刷新后可继续查看":""));await wait(1600);
 }
}
async function runTask(task,payload){
 lock(true,task);
 note(task.id?"正在恢复任务进度…":"正在提交…");
 try{
   if(!task.id){
     const result=await post("/"+task.kind,payload);
     task.id=result.id;s.pending=task;persist();
   }
   await poll(task);
 }catch(e){delete s.pending;note(e.message,true)}
 finally{lock(false,task)}
}
function job(kind,payload,action=kind){
 const task={kind,action,started:Date.now()};
 if(action==="draft")task.original=inputSnapshot();
 return runTask(task,payload);
}
function go(step){s.step=step;show();window.scrollTo({top:0,behavior:"smooth"})}
editor.addEventListener("input",e=>{if(e.target.closest(".line-editor"))return;const k=e.target.id,v=e.target.value;if(["topic","sourceBody","industry","feedback","channelStyle"].includes(k)){
 s[k]=v;if(k==="sourceBody"&&!v.trim())s.verbatim=false;if(k==="topic")s.source="";
 }else if(k==="verbatim")s.verbatim=e.target.checked;
 else if(k==="remember-channel")s.remember=e.target.checked;
 else if(k==="library-assets")s.assets=Array.from(e.target.selectedOptions,o=>o.value);else if(k==="duration")s.seconds=Number(v);else if(["title","intro"].includes(k))s.draft[k]=v;else if(k==="rights")s.rights=e.target.checked;else{const m=/^(voice|head|body|labels)(\d+)$/.exec(k);if(m){const scene=s.draft.scenes[+m[2]];if(m[1]==="labels")scene.labels=v.split("、");else scene[{voice:"voice",head:"headline",body:"body"}[m[1]]]=v;if(m[1]==="voice")$("rhythm"+m[2]).textContent=rhythmNotes(scene)}}common()});
editor.addEventListener("change",async e=>{if(e.target.id==="file"){
 const f=e.target.files[0];if(!f)return;
 try{
 if(f.size>120000)throw Error("请选择不超过 12000 字的 TXT 或 Markdown 文稿");
 const body=await f.text();if(body.length>12000||!body.trim()||body.includes("\uFFFD")||body.includes("\0"))throw Error("请导入 1–12000 字的 UTF-8 纯文本文稿");
 if(s.sourceBody.trim()&&!confirm("用导入的文稿替换现有正文？"))return;
 s.sourceBody=body;s.verbatim=true;s.source="";if(!s.topic.trim())s.topic=f.name.replace(/\.[^.]+$/,"").slice(0,150);show();
 }catch(err){note(err.message,true)}finally{e.target.value=""}
 }if(e.target.id==="voice"){s.voice=e.target.value;show();$("voice").focus({preventScroll:true})}if(e.target.id==="ref"){const f=e.target.files[0];if(!f)return;lock(true);try{if(f.size>200*1024**2)throw Error("请选择小于 200 MB 的视频");note("正在复制到本地项目…");const r=await post("/upload",f,true);s.ref=r.id;s.refName=f.name;show()}catch(ex){note(ex.message,true)}finally{lock(false)}}});
document.addEventListener("click",async e=>{const b=e.target.closest("button");if(!b||busy)return;
 if(b.dataset.step!==undefined)return go(+b.dataset.step);
 if(b.dataset.mode){s.mode=b.dataset.mode;return show()}
 if(b.dataset.topic!==undefined){const x=s.topics[+b.dataset.topic];s.topic=x.title;s.source=x.url;s.sourceBody="";s.verbatim=false;s.mode="custom";show();return $("sourceBody").focus()}
 if(b.dataset.ratio){s.ratio=b.dataset.ratio;return show()}
 switch(b.id){
 case "import":$("file").click();break;
 case "reset":if(confirm("开始新作品？当前页面的草稿将重置。")){s=defaults();room="night";$("presenter-status").textContent="";show()}break;
 case "back":go(s.step-1);break;
 case "next":if(s.verbatim)s.seconds=60;if(!s.topic.trim()){note("请填写标题。",true);return $("topic").focus()}go(1);break;
 case "discover":await job("topics",{industry:s.industry},"discover");break;
 case "draft":case "revise":if(!Number.isInteger(s.seconds)||s.seconds<15||s.seconds>300)return note("时长可选 15 至 300 秒。",true);
 if(b.id==="revise"&&!s.feedback?.trim())return note("请填写修改意见。",true);
 await job("draft",{verbatim:s.verbatim,title:s.topic,body:s.sourceBody,source:s.source||"",seconds:s.seconds,...(b.id==="revise"?{previous:s.draft,feedback:s.feedback}:{})},b.id);break;
 case "approve":if(![s.draft.title,s.draft.intro,...s.draft.scenes.flatMap(x=>[x.headline,x.voice,x.body])].every(x=>x.trim()))return note("请补全稿件。",true);go(3);break;
 case "clearref":s.ref="";s.refName="";show();break;
 case "render":{
   if(!s.rights)return note("请确认本次角色使用范围。",true);
   s.channelStyle=$("channelStyle").value.trim();
   if(s.channelStyle.length>600)return note("频道偏好请控制在 600 字以内。",true);
   if($("remember-channel").checked){try{localStorage.setItem("yj-channel-style",s.channelStyle)}catch{return note("无法保存频道偏好，请取消勾选后重试。",true)}}
   const libraryAssets=Array.from($("library-assets")?.selectedOptions||[],o=>o.value);
   await job("render",{verbatim:s.verbatim,room:s.room,draft:s.draft,seconds:s.seconds,ratio:s.ratio,voice:s.voice,reference:s.ref,presenter:s.presenter||"",presenterPoses:s.presenterPoses||[],channelStyle:s.channelStyle,libraryAssets,testRights:s.rights});break;
 }
 }});
function setPresenter(id,poses=[]){
 s.presenterPoses=poses;
 s.presenter=id;s.rights=false;
 show();
}
$("pick-presenter").onclick=()=>$("presenter-file").click();
$("default-presenter").onclick=()=>{setPresenter("");$("presenter-status").textContent="已恢复星眸书伴。"};
$("presenter-file").onchange=async event=>{
 const files=Array.from(event.target.files).sort((a,b)=>a.name.localeCompare(b.name,'zh-CN',{numeric:true}));
 if(!files.length)return;
 event.target.value="";
 lock(true);
 const status=$("presenter-status");
 status.textContent="正在载入主持人形象…";
 try{
   if(files.length>3||files.some(f=>f.size>10*1024**2))throw Error("请选择 1–3 张图片，每张最多 10 MB。");
   const poses=[];
   for(const file of files)poses.push((await post("/upload-presenter",file,true)).id);
   setPresenter(poses[0],poses);status.textContent="已选用 "+poses.length+" 个主持人动作。";
 }catch(error){status.textContent=error.message}
 finally{lock(false)}
};
function timecode(t){
 const n=Math.round(t*1000);
 return Math.floor(n/60000)+":"+String(Math.floor(n/1000)%60).padStart(2,"0")+"."+String(n%1000).padStart(3,"0");
}
const watch=$("watch");
watch.querySelector('button').onclick=()=>watch.close();
watch.onclose=()=>{if(watch.open)return;const v=watch.querySelector('video');if(!v)return;v.pause();v.removeAttribute('src');v.load();$("watch-body").replaceChildren()};
$("works-list").addEventListener("click",e=>{
 const a=e.target.closest(".cover");
 if(!a||e.ctrlKey||e.metaKey||e.shiftKey)return;
 e.preventDefault();
 openWork(a.href,a.closest(".workrow").querySelector("strong").textContent);
});
function openWork(url,title,at=null){
 if(watch.open)watch.close();
 $("watch-name").textContent=title;
 const video=document.createElement("video");
 video.controls=true;video.playsInline=true;video.src=url;
 $("watch-body").replaceChildren(video);
 watch.showModal();mountEditor(video,new URL(".",url).href);
 if(at===null)video.play().catch(()=>{});
 else video.currentTime=at;
}
function openLineLink(){
 const link=/^#edit\/([0-9a-f]{32})\/(\d{1,5}(?:\.\d{1,3})?)$/.exec(location.hash);
 if(!link||s.pending)return;
 const url="/job/"+link[1]+"/video.mp4",at=Number(link[2]);
 const current=s.step===4&&s.product===link[1]&&editor.querySelector("video");
 if(current){
   current.pause();current.currentTime=at;current.scrollIntoView({block:"start"});
 }else{
   const cover=document.querySelector('a.cover[href="'+url+'"]');
   if(!cover){openWork(new URL(url,location.href).href,"逐句精修",at);return}
   openWork(cover.href,cover.closest(".workrow").querySelector("strong").textContent,at);
 }
}
window.addEventListener("hashchange",openLineLink);
show();if(s.pending)runTask(s.pending);

let worksRequest=0;
async function loadWorks(){
 const request=++worksRequest;
 const res=await fetch("/works",{cache:"no-store"});if(!res.ok)throw Error("作品列表暂时无法刷新");
 const works=await res.json();
 if(request!==worksRequest)return;
 if(!works.length){$("works-list").innerHTML='<p class="hint">完成第一部作品后，可以在这里回看和下载。</p>';return}
 $("works-list").innerHTML=works.map(w=>{
   const base="/job/"+w.id+"/";
   return '<article class="workrow"><a class="cover" href="'+base+'video.mp4" target="_blank" aria-label="播放 '+safe(w.title)+'"><img loading="lazy" alt="" src="'+(w.cover?base+'cards/001.png':'/art/night')+'"><span>'+icon("play")+'</span>'+(w.seconds?'<time>'+Math.floor(w.seconds/60)+':'+String(Math.floor(w.seconds%60)).padStart(2,"0")+'</time>':'')+'</a><div><strong title="'+safe(w.title)+'">'+safe(w.title)+'</strong><div class="actions"><small>'+safe(w.date)+'</small>'+
     (w.deck?'<a download href="'+base+'article.zip">图文</a>':'')+
     (w.captions?'<a download href="'+base+'captions.srt?download=1">字幕</a>':'')+
     '<a class="download-video" download href="'+base+'video.mp4?download=1">'+icon("download")+'视频</a>'+
     '<button class="delete-work icon" data-delete="'+safe(w.id)+'" title="删除" aria-label="删除《'+safe(w.title)+'》">'+icon("trash")+'</button></div></div></article>';
 }).join("");
}
const worksMessage=document.createElement("p");
worksMessage.setAttribute("role","status");
$("works-list").before(worksMessage);
const deleteDialog=$("delete-dialog");
let deleteTarget;
$("works-list").addEventListener("click",event=>{
 const button=event.target.closest("button[data-delete]");
 if(busy&&button?.dataset.delete===s.product){worksMessage.textContent="正在使用这部作品，请在生成完成后再删除。";return}
 if(!button)return;
 const title=button.closest(".workrow").querySelector("strong").textContent;
 deleteTarget={button,id:button.dataset.delete,title};
 $("delete-description").textContent="《"+title+"》的视频、图文及项目文件将移至本机作品回收站。";
 deleteDialog.returnValue="cancel";
 deleteDialog.showModal();
});
deleteDialog.addEventListener("close",async()=>{
 const target=deleteTarget;
 deleteTarget=null;
 if(deleteDialog.returnValue!=="delete"||!target)return;
 const {button,id,title}=target;
 button.disabled=true;button.classList.add("is-loading");button.textContent="删除中";
 worksMessage.textContent="";
 try{
   const response=await fetch("/works/"+id,{method:"DELETE"});
   if(!response.ok)throw Error((await response.json().catch(()=>({}))).error||"删除失败，请重试");
   ++worksRequest;
   button.closest(".workrow")?.remove();
   if(s.product===id){
     delete s.product;delete s.report;
     if(s.step===4)go(3);else persist();
   }
   worksMessage.textContent="《"+title+"》已移至本机作品回收站。";
   await loadWorks();
 }catch(error){
   worksMessage.textContent+=(worksMessage.textContent?" ":"")+error.message;
   button.disabled=false;button.classList.remove("is-loading");button.textContent="删除";
 }
});
loadWorks().then(openLineLink).catch(e=>{worksMessage.textContent=e.message});

$("refresh").onclick=async()=>{const b=$("refresh");b.disabled=true;worksMessage.textContent="正在更新…";try{await loadWorks();worksMessage.textContent=""}catch(e){worksMessage.textContent=e.message}finally{b.disabled=false}};

function downloads(base,hasSrt=true){
 return '<div class="exports">'+
   (hasSrt?'<a download href="'+base+'captions.srt?download=1">'+icon("download")+'下载字幕</a>':'')+
   '<a download href="'+base+'video.mp4?download=1">'+icon("download")+'下载视频</a>'+
   '<a download href="'+base+'article.zip">'+icon("download")+'下载图文</a></div>';
}
async function mountEditor(player,base){
 const product=new URL(base,location.href).pathname.split('/')[2];
 const inWatch=!!player.closest('#watch');
 const box=document.createElement("section");
 box.className="line-editor";
 player.after(box);
 let rows;
 try{
   const r=await fetch(base+"lines",{cache:"no-store"});
   if(!r.ok)throw Error();
   rows=await r.json();
 }catch{box.textContent="暂时无法获取逐句时间轴，请刷新重试。";return}
 if(!box.isConnected)return;
 if(!rows.length){box.remove();return}
 if(inWatch)box.insertAdjacentHTML('afterend',downloads(base));
 const storage="yj-edit-v2-"+product;
 let state={drafts:{},mode:"line"};
 try{state=JSON.parse(localStorage.getItem(storage))||state}catch{}
 function save(){try{localStorage.setItem(storage,JSON.stringify(state))}catch{}}
 const scenes=[];
 rows.forEach(row=>{
   if(scenes.at(-1)?.scene!==row.scene)scenes.push({...row,text:row.headline});
   scenes.at(-1).end=row.end;
 });
 const format=t=>timecode(t).slice(0,-2);
 const find=q=>box.querySelector(q);
 let list=[],index=-1,locked=false;
 box.innerHTML=`
 <div class="edit-nav">
  <div class="edit-tabs" role="group" aria-label="修改模式">
   <button data-scope="line">逐句精修</button><button data-scope="scene">整段画面调整</button>
  </div>
  <span class="line-time"></span>
 </div>
 <div class="sentences" aria-label="选择片段"></div>
 <div class="edit-fields">
  <label class="caption-field"><b>字幕</b><textarea aria-label="字幕" rows="3" maxlength="180"></textarea></label>
  <div class="voice-field">
    <div class="voice-heading"><b>语音</b>
     <label>语速 <input type="range" min="0.7" max="1.6" step="0.05" value="1" aria-label="相对当前语速"><output>1.00×</output></label>
    </div>
    <textarea aria-label="语音修改意见" rows="3" maxlength="600" placeholder="例如，用标准普通话读，语气自然一些"></textarea>
  </div>
  <label class="visual-field"><b>画面</b><textarea aria-label="画面修改意见" rows="3" maxlength="600"></textarea></label>
 </div>
 <div class="edit-actions">
   <span role="status" class="edit-status"></span>
   <button class="link review-again" hidden>查看预览</button>
   <button class="primary edit-submit">片段修改</button>
 </div>
 <dialog class="clip-dialog" aria-label="片段预览">
  <div class="asidehead"><h2>片段预览</h2><small>原片未修改</small></div>
  <video controls playsinline></video>
  <div class="edit-actions"><button class="edit-continue">继续修改</button><button class="primary edit-merge">确认合入原片</button></div>
 </dialog>`;
 const caption=find(".caption-field textarea"),voice=find(".voice-field textarea"),visual=find(".visual-field textarea"),speed=find("input"),out=find("output");
 const track=find(".sentences"),status=find(".edit-status"),submit=find(".edit-submit"),review=find(".review-again");
 const dialog=find("dialog"),sample=find("dialog video");
 const isLine=()=>state.mode==="line";
 const current=()=>list[index];
 const draft=()=>state.drafts[state.mode+"-"+index]??={};
 function message(t,bad=false){status.textContent=t;status.classList.toggle("failed",bad)}
 function help(){
    message(isLine()?"只处理改动项，语速相对当前录音调整。":"只调整所选段落的画面，保留字幕和语音。");
    review.hidden=!draft().preview;
 }
 function center(){
   const b=track.children[index];if(b)track.scrollLeft=b.offsetLeft-(track.clientWidth-b.offsetWidth)/2;
 }
 function focus(i,force=false){
   if(locked||(!force&&index===i)||!list[i])return;
   track.children[index]?.removeAttribute("aria-current");
   index=i;
   track.children[i].setAttribute("aria-current","true");
   if(player.paused||!track.matches(":hover"))center();
   const x=current(),d=draft();
   find(".line-time").textContent=(i+1)+" / "+list.length+"　"+format(x.start)+" – "+format(x.end);
   caption.value=d.caption??x.caption;voice.value=d.voice||"";visual.value=d.visual||"";
   speed.value=d.speed??1;out.textContent=Number(speed.value).toFixed(2)+"×";help();
 }
 const at=()=>Math.max(0,list.findLastIndex(x=>x.start<=player.currentTime+.0001));
 function changeMode(mode,position){
   state.mode=mode;save();
   box.querySelectorAll("[data-scope]").forEach(b=>b.setAttribute("aria-pressed",String(mode===b.dataset.scope)));
   find(".edit-fields").classList.toggle("whole",!isLine());
   visual.placeholder=isLine()?"例如，这一镜改成左右对比，减少文字":"描述这段画面需要如何统一调整，例如，使用暖色书房，重点步骤用图示呈现";
   list=isLine()?rows:scenes;
   track.innerHTML=list.map((r,i)=>'<button data-clip="'+i+'"><time>'+(isLine()?format(r.start):'第 '+r.scene+' 段')+'</time>'+safe(isLine()?r.caption:r.text)+'</button>').join("");
   focus(position??at(),true);
 }
 function stop(){player.pause()}
 function follow(){if(!locked)focus(at())}
 for(const event of ["timeupdate","seeked","loadedmetadata","ended"])player.addEventListener(event,follow);
 player.addEventListener("pause",()=>{follow();center()});
 track.onclick=e=>{
   const b=e.target.closest("button");if(!b||locked)return;
   stop();focus(+b.dataset.clip);player.currentTime=current().start+.005;
 };
 find(".edit-tabs").onclick=e=>{
   const b=e.target.closest("button");if(!b||locked||b.dataset.scope===state.mode)return;
   stop();changeMode(b.dataset.scope);
 };
 find(".edit-fields").onfocusin=stop;
 find(".edit-fields").oninput=()=>{
   const d=draft();
   Object.assign(d,{caption:caption.value,speed:Number(speed.value),voice:voice.value,visual:visual.value});
   out.textContent=d.speed.toFixed(2)+"×";delete d.preview;save();help();
 };
 function showPreview(){
   const id=draft().preview;if(!id)return;
   stop();sample.src="/job/"+id+"/preview.mp4";
   dialog.showModal();sample.play().catch(()=>{});
 }
 dialog.onclose=()=>{sample.pause();sample.removeAttribute("src");sample.load()};
 find(".edit-continue").onclick=()=>dialog.close();
 review.onclick=showPreview;
 function lock(on){
   locked=on;player.inert=on;
   box.querySelectorAll("button,textarea,input").forEach(btn=>btn.disabled=on);
   submit.classList.toggle("is-loading",on);box.setAttribute("aria-busy",String(on));
 }
 async function execute(kind,existing){
   if(locked)return;
   if(busy)return message("请等待当前任务完成。",true);
   stop();
   const x=current(),d=draft();
   const payload=kind==="clip-preview"?{product,scope:state.mode,scene:x.scene,visual:visual.value.trim(),
     ...(isLine()?{beat:x.beat,lo:x.lo,hi:x.hi,caption:caption.value.trim(),speed:Number(speed.value),voice:voice.value.trim()}:{} )
   }:{product,preview:d.preview};
   if(!existing&&kind==="clip-preview"){
     if(isLine()&&!payload.caption)return message("字幕不能为空。",true);
     if(!payload.visual&&(!isLine()||(!payload.voice&&payload.speed===1&&payload.caption===x.caption)))
       return message(isLine()?"请修改字幕、语速或填写修改意见。":"请填写画面修改意见。",true);
   }
   lock(true);
   let task=existing;
   try{
     message("正在提交…");
     if(!task){
       const response=await post("/"+kind,payload);
       task=state.task={id:response.id,index,kind,started:Date.now()};save();
     }
     while(box.isConnected){
       let r;
       try{r=await fetch("/job/"+task.id+"/status",{cache:"no-store",signal:AbortSignal.timeout(12000)})}catch{}
       if(!r||r.status>=500){message("正在恢复进度查询…");await wait(3000);continue}
       if(!r.ok)throw Error("任务不存在，请重新提交。");
       const report=await r.json();
       if(report.state==="error")throw Error(report.message);
       if(report.state==="done"){
         delete state.task;
         if(kind==="clip-preview"){
           d.preview=task.id;save();review.hidden=false;
           message("片段已生成，确认前不会改变原片。");
           lock(false);showPreview();
         }else{
           delete state.drafts[state.mode+"-"+index];save();
           const id=task.id,target=report.result.revision.at+.005;
           if(location.hash.startsWith("#edit/"))history.replaceState(null,"","#edit/"+id+"/"+target.toFixed(3));
           if(!inWatch){
             s.product=id;s.report=report.result;go(4);
             editor.querySelector("video").currentTime=target;note("片段已合入完整版，原版本已保留。");
           }else{
             openWork(new URL("/job/"+id+"/video.mp4",location.href).href,"已合入 · "+$("watch-name").textContent.replace(/^已合入 · /,""),target);
           }
           loadWorks().catch(()=>{});
         }
         return;
       }
       message(report.message+" · "+Math.floor((Date.now()-task.started)/1000)+" 秒");await wait(1300);
     }
   }catch(err){delete state.task;save();message(err.message,true)}
   finally{lock(false)}
 }
 submit.onclick=()=>execute("clip-preview");
 find(".edit-merge").onclick=()=>{dialog.close();execute("clip-apply")};
 changeMode(state.mode,state.task?.index);
 if(state.task){player.currentTime=current().start+.005;execute(state.task.kind,state.task)}
}
