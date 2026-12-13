import {spawn} from 'node:child_process';
import {mkdtemp,readFile,rm,access,writeFile,rename} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join,dirname} from 'node:path';
import {pathToFileURL} from 'node:url';
import {once} from 'node:events';
const [file,out,width,height,frames,fps,offset='0']=process.argv.slice(2);
const candidates=[process.env.YIJUREEL_BROWSER,...['PROGRAMFILES(X86)','PROGRAMFILES','LOCALAPPDATA'].flatMap(k=>process.env[k]?[join(process.env[k],'Microsoft/Edge/Application/msedge.exe'),join(process.env[k],'Google/Chrome/Application/chrome.exe')]:[]),'/usr/bin/chromium','/usr/bin/google-chrome'];
let browser;
for(const path of candidates.filter(Boolean)){try{await access(path);browser=path;break}catch{}}
if(!browser)throw Error('请安装 Edge 或 Chrome，或设置 YIJUREEL_BROWSER。');
const profile=await mkdtemp(join(tmpdir(),'yiju-deck-'));
const edge=spawn(browser,['--headless','--disable-gpu','--no-first-run','--disable-extensions','--remote-debugging-port=0','--user-data-dir='+profile,'about:blank'],{windowsHide:true,stdio:'ignore'});
const closed=once(edge,'exit');
let encoder,ws;
try{
 let port;
 for(let i=0;i<200&&!port;i++){try{port=(await readFile(join(profile,'DevToolsActivePort'),'utf8')).split(/\s/)[0]}catch{await new Promise(r=>setTimeout(r,100))}}
 if(!port)throw Error('浏览器未启动');
 const tabs=await(await fetch('http://127.0.0.1:'+port+'/json/list')).json();
 ws=new WebSocket(tabs.find(x=>x.type==='page').webSocketDebuggerUrl);
 await once(ws,'open');let id=0;const pending=new Map();
 ws.onmessage=e=>{const m=JSON.parse(e.data);if(pending.has(m.id)){pending.get(m.id)(m);pending.delete(m.id)}};
 async function send(method,params={}){const key=++id;let timer;try{const m=await new Promise((ok,no)=>{pending.set(key,ok);timer=setTimeout(()=>no(Error('浏览器超时 '+method)),30000);ws.send(JSON.stringify({id:key,method,params}))});if(m.error||m.result?.exceptionDetails)throw Error(JSON.stringify(m.error||m.result.exceptionDetails));return m.result}finally{clearTimeout(timer);pending.delete(key)}}
 await send('Emulation.setDeviceMetricsOverride',{width:+width,height:+height,deviceScaleFactor:1,mobile:false});
 await send('Page.navigate',{url:pathToFileURL(file).href+'?capture'});
 let ready=false;
 for(let i=0;i<150&&!ready;i++){ready=(await send('Runtime.evaluate',{expression:'typeof window.drawFrame==="function" && document.readyState==="complete"'})).result.value;if(!ready)await new Promise(r=>setTimeout(r,100))}
 if(!ready)throw Error('动态课件未加载');
 await send('Runtime.evaluate',{expression:'window.directorReady?.then(()=>true)',awaitPromise:true});
 encoder=spawn('ffmpeg' ,['-v','error','-y','-f','image2pipe','-framerate',fps,'-c:v','mjpeg','-i','pipe:0','-c:v','libx264','-preset','veryfast','-pix_fmt','yuv420p',out],{windowsHide:true,stdio:['pipe','ignore','inherit']});
 const finished=once(encoder,'exit');encoder.stdin.on('error',()=>{});
 const policy=(await send('Runtime.evaluate',{expression:'window.readPolicy',returnByValue:true})).result.value;
 const stride=Math.max(1,Math.round(fps*(policy?.sample_seconds||0.25)));
 const readings=new Map();
 for(let i=0;i<+frames;i++){
   const sample=policy && (i%stride===0 || i===+frames-1);
   const result=await send('Runtime.evaluate',{expression:'window.drawFrame('+ (i+Number(offset))+'/'+fps+')'+(sample?';window.readFrame()':''),returnByValue:!!sample});
   if(sample)for(const label of result.result.value){
     const key=label.layout+'-'+label.scene+'-'+label.index;
     const row=readings.get(key)||{layout:label.layout,scene:label.scene,text:label.text,hold:0,longest:0,cropped:false,last:-stride};
     row.hold=label.visible&&label.fits?(row.hold&&i-row.last<=stride?row.hold+(i-row.last)/fps:1/fps):0;
     row.longest=Math.max(row.hold,row.longest);
     row.cropped ||= label.visible&&!label.fits;
     row.last=i;readings.set(key,row);
   }
   const frame=await send('Page.captureScreenshot',{format:'jpeg',quality:92,optimizeForSpeed:true});
   await new Promise((ok,no)=>encoder.stdin.write(Buffer.from(frame.data,'base64'),e=>e?no(e):ok()));
 }
 encoder.stdin.end();if((await finished)[0]!==0)throw Error('视频编码失败');
 if(policy){
   const report={width:+width,height:+height,firstFrame:+offset,frames:+frames,labels:readings.size,warnings:[]};
   for(const row of readings.values()){
     if(row.cropped||row.longest<Math.max(policy.min_label_seconds,row.text.length/policy.characters_per_second))
       report.warnings.push({layout:row.layout,scene:row.scene,text:row.text,seconds:+row.longest.toFixed(2),reason:row.cropped?'文字越界':'读图停留偏短'});
   }
   const target=join(dirname(file),'readability.json');
   await writeFile(target+'.tmp',JSON.stringify(report,null,2));await rename(target+'.tmp',target);
 }
}finally{if(encoder&&encoder.exitCode===null)encoder.kill();if(ws?.readyState===1){ws.send(JSON.stringify({id:999999,method:'Browser.close'}));ws.close()}await Promise.race([closed,new Promise(r=>setTimeout(r,1200))]);if(edge.exitCode===null)edge.kill();await rm(profile,{recursive:true,force:true,maxRetries:3,retryDelay:250}).catch(()=>{})}
