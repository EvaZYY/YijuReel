"use strict";
const $=id=>document.getElementById(id);
const safe=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const names=["选题","制作参数","审阅稿件","风格与生成","作品交付"];
const voices={"女声":["Serena","Vivian","Ono_Anna","Sohee"],"男声":["Uncle_Fu","Dylan","Eric","Ryan","Aiden"],"合成童声":["Kid-Sun","Kid-Moon"]};
const voiceNotes={Serena:"温柔普通话",Vivian:"明亮普通话",Ono_Anna:"日语音色",Sohee:"韩语音色",Uncle_Fu:"沉稳普通话",Dylan:"北京话",Eric:"四川话",Ryan:"英语音色",Aiden:"清亮英语", "Kid-Sun":"少年感","Kid-Moon":"童话感"};
const defaults=()=>({step:0,mode:"custom",topic:"",sourceBody:"",industry:"",topics:[],ratio:"16:9",seconds:60,voice:"Serena",ref:"",rights:false});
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
const persist=()=>{try{localStorage.setItem("yj-studio-v1",JSON.stringify(s))}catch{/* Current session stays editable when storage is unavailable. */}};
function note(t,err=false){
 const status=$("status");
 status.textContent=t;status.className=err?"error":"";
 if(err)status.scrollIntoView({block:"nearest"});
}
const btn=(id,text,cls="")=>'<button id="'+id+'" class="'+cls+'">'+text+'</button>';
const foot=(action,text,back=true)=>'<div class="foot">'+(back?btn("back","← 上一步","link"):'<span class="count">01 / 05</span>')+btn(action,text+"　→","primary")+'</div>';
function common(){persist();$("steps").innerHTML=names.map((x,i)=>'<button data-step="'+i+'" class="'+(i===s.step?"now":i<s.step?"past":"")+'" '+(i>=s.step||busy?'disabled':'')+'><span>0'+(i+1)+'</span>'+x+'</button>').join("");$("ratio").textContent=s.ratio;$("seconds").textContent=s.seconds+" 秒";$("speaker").textContent=s.voice+" · 1.25×";$("reset").disabled=busy;updatePresenter()}
function updatePresenter(){
 const image=document.querySelector("#monitor img");
 const src=s.presenter?"/presenters/"+s.presenter+".png":"/host.png";
 const name=s.presenter?"自定义主持人":"星眸书伴";
 if(image.getAttribute("src")!==src)image.src=src;
 image.alt=name;document.querySelector("#monitor .caption strong").textContent=name;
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
 document.querySelector(".grid").classList.toggle("review-layout",s.step===2);
 if(s.step===0){
 v='<h2>选择创作起点</h2><p class="hint">带来你的想法，或让 Codex 为你寻找近期热点。</p><div class="modes">'+['custom','hot'].map((m,i)=>'<button data-mode="'+m+'" class="mode '+(s.mode===m?'active':'')+'"><strong>'+(i?'◎　发现热点':'✎　自定义选题')+'</strong><span>'+(i?'按行业查找近期话题':'从一句话、文章或脚本开始')+'</span></button>').join("")+'</div>';
 if(s.mode==="custom")v+='<label class="lbl" for="topic">标题（必填）</label><input id="topic" required maxlength="150" value="'+safe(s.topic)+'" placeholder="例如：为什么满月时不一定会发生月食？"><label class="lbl" for="sourceBody">正文（可选）</label><textarea id="sourceBody" maxlength="12000" placeholder="粘贴文章、脚本或笔记；留空会根据标题起草。">'+safe(s.sourceBody)+'</textarea>'+foot("next","设定制作参数",false);
 else v+=field("industry","想关注哪个行业？",s.industry)+'<p class="hint">留空将跨行业检索，展示最多 5 个附来源的选题。</p>'+btn("discover","查找热点","primary")+'<div class="results">'+s.topics.map((x,i)=>'<button data-topic="'+i+'">'+safe(x.title)+'<small>'+safe(x.reason)+'</small></button><a href="'+safe(x.url)+'" target="_blank" rel="noopener">查看来源 ↗</a>').join("")+'</div>';
 }else if(s.step===1){
 v='<h2>设定制作参数</h2><p class="hint">'+safe(s.topic.slice(0,100))+'</p><label class="lbl" for="duration">目标时长（秒）</label><input id="duration" type="number" min="15" max="300" value="'+s.seconds+'"><div class="lbl">视频画幅</div><div class="choices">'+["16:9","9:16","4:3","3:4"].map(x=>'<button data-ratio="'+x+'" class="'+(s.ratio===x?'active':'')+'">'+x+'</button>').join("")+'</div><label class="lbl" for="voice">讲解音色</label><select id="voice">'+Object.entries(voices).map(([k,vs])=>'<optgroup label="'+k+'">'+vs.map(x=>'<option value="'+x+'" '+(x===s.voice?'selected':'')+'>'+x+' · '+voiceNotes[x]+'</option>').join("")+'</optgroup>').join("")+'</select><label class="lbl">试听 · 1.25 倍速</label><audio controls src="/voice/'+s.voice+'"></audio>'+foot("draft","生成审阅稿");
 }else if(s.step===2){
 const d=s.draft;v='<h2>审阅稿件</h2><div class="review-columns">'+originalPane()+'<section class="revision-pane"><h3>修改稿</h3>'+field("title","作品标题",d.title)+field("intro","图文导语",d.intro,true)+d.scenes.map((x,i)=>'<div class="scene">'+field("head"+i,"第 "+(i+1)+" 段 · 小标题",x.headline)+field("voice"+i,"口播",x.voice,true)+'<p class="hint" id="rhythm'+i+'">'+safe(rhythmNotes(x))+'</p>'+field("body"+i,"图文正文",x.body,true)+field("labels"+i,"图解关键词（用顿号分隔）",(x.labels||[]).join("、"))+'</div>').join("")+'<div class="links">'+d.sources.map((x,i)=>'<p><a href="'+safe(x.url)+'" target="_blank" rel="noopener">['+(i+1)+'] '+safe(x.title)+'</a></p>').join("")+'</div>'+field("feedback","给 Codex 的修改意见",s.feedback||"")+btn("revise","按意见改稿")+'</section></div>'+foot("approve","通过稿件");
 }else if(s.step===3){
 v='<h2>选择参考风格</h2><p class="hint">默认按主题搭配素材，也可上传视频参考配色和字幕节奏。</p><label class="lbl" for="ref">参考视频（可选，最大 200 MB）</label><input id="ref" type="file" accept="video/*"><p class="hint">'+(s.ref?safe(s.refName)+'　'+btn("clearref","移除"):'当前使用默认剪辑风格')+'</p><p class="notice"><label><input id="rights" type="checkbox" '+(s.rights?'checked':'')+'> '+(s.presenter?'我拥有上传形象的使用权，或已获得相应用途的授权。':'我确认本次为非商业测试，或已取得星眸书伴的商用许可。')+'</label></p>'+foot("render","生成视频与图文");
 }else{
 const prefix="/job/"+s.product+"/";v='<div class="result"><h2>'+safe(s.draft.title)+'</h2><p class="hint">实测 '+s.report.measured_seconds+' 秒 · '+safe(s.ratio)+' · '+safe(s.voice)+'</p><video controls playsinline src="'+prefix+'video.mp4"></video><a class="download-video" download href="'+prefix+'video.mp4?download=1">↓ 下载视频到本地</a>'+(s.report.deck?'<a target="_blank" href="'+prefix+'deck.html">播放动态课件 ↗</a>':'')+'<a target="_blank" href="'+prefix+'article.html">阅读配套图文 ↗</a><a download href="'+prefix+'article.zip">下载图文包 ↓</a><a download href="'+prefix+'originals/original.mp4">下载有声原片 ↓</a><a target="_blank" href="'+prefix+'audit.json">审核报告 ↗</a><p class="hint">'+safe((s.report.warnings||[]).join("；"))+'</p><p class="notice">'+(s.presenter?'本片使用自定义主持人。':'使用星眸书伴的作品仅供非商业测试，商用须另行获许可。')+'</p></div>'}
 editor.innerHTML=v;
 if(s.step===3){
   const section=document.createElement("section");
   const saved=localStorage.getItem("yj-channel-style")||"";
   section.innerHTML='<a href="/shot-cards" target="_blank" rel="noopener">预览讲解镜头卡 ↗</a>'+field("channelStyle","频道画面偏好（可选）",s.channelStyle??saved,true)+
     '<label><input type="checkbox" id="remember-channel"> 将这段偏好用于以后的作品</label>';
   if(library.length)section.insertAdjacentHTML("beforeend",'<label class="lbl" for="library-assets">本机补充素材（可多选）</label><select multiple id="library-assets">'+library.map(item=>'<option value="'+safe(item.id)+'">'+safe(item.title)+' · '+safe(item.license)+'</option>').join("")+'</select>');
   editor.querySelector(".foot").before(section);
 }
 if(s.step===4&&s.report?.deck){
   const controls=document.createElement("section");
   controls.innerHTML='<label class="lbl" for="edit-scene">调整单个镜头</label><select id="edit-scene">'+
     s.draft.scenes.map((scene,i)=>'<option value="'+(i+1)+'">第 '+(i+1)+' 镜 · '+safe(scene.headline)+'</option>').join("")+'</select>'+
     field("shot-note","只修改画面或动效","")+btn("revise-shot","生成新版本");
   editor.append(controls);
 }
}
let busyTimer;
function lock(on,task={}){
 clearInterval(busyTimer);
 busy=on;common();editor.inert=on;
 editor.setAttribute("aria-busy",String(on));
 const button=$(task.action||({topics:"discover",draft:s.step===2?"revise":"draft"})[task.kind]||task.kind);
 if(!button)return;
 if(!on){
   if(button.dataset.idleText)button.textContent=button.dataset.idleText;
   button.classList.remove("is-loading");
   button.disabled=false;
   return;
 }
 const wording={draft:"正在生成审阅稿",revise:"正在修改稿件",discover:"正在查找热点",render:"正在生成作品","revise-shot":"正在修改镜头"};
 const label=wording[button.id];
 if(!label)return;
 button.dataset.idleText=button.textContent;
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
   note(j.message);await wait(1600);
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
editor.addEventListener("input",e=>{const k=e.target.id,v=e.target.value;if(["topic","sourceBody","industry","feedback"].includes(k))s[k]=v;else if(k==="duration")s.seconds=Number(v);else if(["title","intro"].includes(k))s.draft[k]=v;else if(k==="rights")s.rights=e.target.checked;else{const m=/^(voice|head|body|labels)(\d+)$/.exec(k);if(m){const scene=s.draft.scenes[+m[2]];if(m[1]==="labels")scene.labels=v.split("、");else scene[{voice:"voice",head:"headline",body:"body"}[m[1]]]=v;if(m[1]==="voice")$("rhythm"+m[2]).textContent=rhythmNotes(scene)}}common()});
editor.addEventListener("change",async e=>{if(e.target.id==="voice"){s.voice=e.target.value;show()}if(e.target.id==="ref"){const f=e.target.files[0];if(!f)return;lock(true);try{if(f.size>200*1024**2)throw Error("请选择小于 200 MB 的视频");note("正在复制到本地项目…");const r=await post("/upload",f,true);s.ref=r.id;s.refName=f.name;show()}catch(ex){note(ex.message,true)}finally{lock(false)}}});
document.addEventListener("click",async e=>{const b=e.target.closest("button");if(!b||busy)return;
 if(b.dataset.step!==undefined)return go(+b.dataset.step);
 if(b.dataset.mode){s.mode=b.dataset.mode;return show()}
 if(b.dataset.topic!==undefined){const x=s.topics[+b.dataset.topic];s.topic=x.title;s.source=x.url;s.sourceBody="";s.mode="custom";show();return $("sourceBody").focus()}
 if(b.dataset.ratio){s.ratio=b.dataset.ratio;return show()}
 switch(b.id){
 case "reset":if(confirm("开始新作品？当前页面的草稿将重置。")){s=defaults();$("presenter-status").textContent="";show()}break;
 case "back":go(s.step-1);break;
 case "next":if(!s.topic.trim()){note("请填写标题。",true);return $("topic").focus()}go(1);break;
 case "discover":await job("topics",{industry:s.industry},"discover");break;
 case "draft":case "revise":if(!Number.isInteger(s.seconds)||s.seconds<15||s.seconds>300)return note("时长可选 15 至 300 秒。",true);
 if(b.id==="revise"&&!s.feedback?.trim())return note("请填写修改意见。",true);
 await job("draft",{title:s.topic,body:s.sourceBody,source:s.source||"",seconds:s.seconds,...(b.id==="revise"?{previous:s.draft,feedback:s.feedback}:{})},b.id);break;
 case "approve":if(![s.draft.title,s.draft.intro,...s.draft.scenes.flatMap(x=>[x.headline,x.voice,x.body])].every(x=>x.trim()))return note("请补全稿件。",true);go(3);break;
 case "clearref":s.ref="";s.refName="";show();break;
 case "render":{
   if(!s.rights)return note("请确认本次角色使用范围。",true);
   s.channelStyle=$("channelStyle").value.trim();
   if(s.channelStyle.length>600)return note("频道偏好请控制在 600 字以内。",true);
   if($("remember-channel").checked)localStorage.setItem("yj-channel-style",s.channelStyle);
   const libraryAssets=Array.from($("library-assets")?.selectedOptions||[],o=>o.value);
   await job("render",{draft:s.draft,seconds:s.seconds,ratio:s.ratio,voice:s.voice,reference:s.ref,presenter:s.presenter||"",presenterPoses:s.presenterPoses||[],channelStyle:s.channelStyle,libraryAssets,testRights:s.rights});break;
 }
 case "revise-shot":{
   const feedback=$("shot-note").value.trim();
   if(!feedback||feedback.length>600)return note("请用 1 至 600 字说明本镜改动。",true);
   await job("revise-shot",{product:s.product,scene:Number($("edit-scene").value),feedback});break;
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
show();if(s.pending)runTask(s.pending);

let worksRequest=0;
async function loadWorks(){
 const request=++worksRequest;
 const res=await fetch("/works",{cache:"no-store"});if(!res.ok)throw Error("作品列表暂时无法刷新");
 const works=await res.json();
 if(request!==worksRequest)return;
 $("works").hidden=!works.length&&!worksMessage.textContent;
 $("works-list").innerHTML=works.map(w=>{
   const base="/job/"+w.id+"/";
   return '<div class="workrow"><strong>'+safe(w.title)+'</strong><div>'+
     (w.deck?'<a href="'+base+'deck.html" target="_blank">动态课件 ↗</a>':'')+
     '<a href="'+base+'video.mp4" target="_blank">播放视频</a><a class="download-video" download href="'+base+'video.mp4?download=1">↓ 下载视频到本地</a>'+
     '<button class="delete-work" data-delete="'+safe(w.id)+'" aria-label="删除《'+safe(w.title)+'》">删除</button></div></div>';
 }).join("");
}
const worksMessage=document.createElement("p");
worksMessage.setAttribute("role","status");
$("works-list").before(worksMessage);
const deleteDialog=$("delete-dialog");
let deleteTarget;
$("works-list").addEventListener("click",event=>{
 const button=event.target.closest("button[data-delete]");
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
loadWorks().catch(()=>{});
