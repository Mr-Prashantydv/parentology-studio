// Local review export. Only allow the already-reviewed, muted stock preview URLs.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
const {chromium}=require('playwright-core'),{pathToFileURL}=require('node:url')
const {execFileSync,spawn}=require('node:child_process'),{once}=require('node:events')
const project=path.join(__dirname,'..'),data=path.join(project,'data')
const root=path.join(data,'creative-storyboard-v4'),intro=path.join(data,'creative-storyboard-v3','opening.mp4')
const ff=path.join(project,'node_modules','ffmpeg-static','ffmpeg.exe')
const probe=path.join(project,'node_modules','ffprobe-static','bin','win32','x64','ffprobe.exe')
const plan=require(path.join(root,'storyboard.json')),audit=require(path.join(root,'audit.json'))
const output=path.join(root,'Shared-Parenting-full-preview.mp4')
const finalTemp=path.join(root,'assembling-'+process.pid+'.mp4')
const width=720,height=1280,fps=plan.checks.fps,stop=plan.checks.frames
const {assets}=plan
const samples=[489,533,584,630,683,732,769,831,873,915,963,996,1054,1096,1141,1204,1242,1292,1337,1393,1443,1506]
const limits=[480,748,1034,1304,1524]
const css=['board.css','pacing.css','motion.css'].map(s=>fs.readFileSync(path.join(__dirname,s),'utf8')).join('\n')+
 '#stage{width:720px;height:1280px;border-radius:0}html,body{overflow:hidden;background:#151414}'+
 '#stage .ink[data-cue="crayon"]{width:43%;height:10.4%;left:0;top:39%}'+
 '#stage .ink[data-cue="ellipsis"]{width:75%;height:17%;left:12.5%;top:45.5%}'
const resources=['motion.js','full_motion.js'].map(s=>fs.readFileSync(path.join(__dirname,s),'utf8')).join('\n')
const stats=(f)=>JSON.parse(execFileSync(probe,['-v','error','-show_entries','stream=codec_name,width,height,duration,nb_frames,avg_frame_rate,start_time','-of','json',f],{encoding:'utf8',windowsHide:true})).streams
const cmd=args=>execFileSync(ff,['-loglevel','error','-nostdin','-y',...args],{windowsHide:true,stdio:['ignore','ignore','inherit']})
const shots=plan.beats.flatMap(b=>b.shots)
const sources=new Map([['host:n1',pathToFileURL(path.join(data,'media','N1.mp4')).href],
  ...Object.entries(assets).map(([id,a])=>[id,a.preview])])
assert.deepEqual([plan.revision,fps,stop,plan.execute,audit.opening_frames],[4,30,1524,false,480])
assert.equal(plan.checks.types.cutaway,8)
assert.ok(Object.values(assets).every(v=>new URL(v.preview).origin==='https://assets.mixkit.co'))
const sampleDir=path.join(root,'frames')
fs.mkdirSync(sampleDir,{recursive:true})
async function stage(browser,start,stop){
 const page=await browser.newPage({viewport:{width,height},deviceScaleFactor:1,reducedMotion:'no-preference'})
 const portion=shots.filter(s=>s.start<stop&&s.stop>start)
 const keys=[...new Set(portion.map(s=>s.kind==='cutaway'?s.asset:s.host))]
 const urls=keys.map(k=>[k,sources.get(k)])
 const allowed=new Set(urls.map(x=>x[1])),errors=[]
 page.on('pageerror',e=>errors.push(e.message))
 await page.route('**/*',r=>{
    const url=r.request().url()
    if(url.startsWith('file:')||allowed.has(url))return r.continue()
    errors.push('Unexpected URL '+url);return r.abort()
 })
 await page.goto(pathToFileURL(path.join(root,'audit.json')).href)
 await page.setContent('<!doctype html><meta charset="utf-8"><style>'+css+'</style><body class="revised motion-page"><div id="stage"><div id="players"></div><div id="accent"></div><div class="cap" id="caption"></div></div></body>')
 await page.addScriptTag({content:resources})
 await page.evaluate(({urls,plan})=>{
   window.motion=plan.motion
   const dict=new Map(),players=document.querySelector('#players')
   for(const [id,url] of urls){
     const v=document.createElement('video')
     v.preload='auto';v.playsInline=true;v.muted=true;v.src=url
     v.style.objectPosition=id==='host:n1'?'48% center':'50% center'
     v.dataset.key=id
     players.append(v);dict.set(id,v)
   }
   const inRange=(s,f)=>s.start<=f&&f<s.stop
   const caption=document.querySelector('#caption'),accent=document.querySelector('#accent')
   let old=null,oldCap=null
   window.place=async f=>{
     const b=plan.beats.find(b=>inRange(b,f))
     const s=b.shots.find(s=>inRange(s,f))
     const rec=plan.recordings.find(r=>r.id===s.host)
     const stock=s.kind==='cutaway',key=stock?s.asset:s.host
     const v=dict.get(key)
     const time=(stock?s.source_in+f-s.start:(f-rec.start)*rec.speed)/plan.checks.fps
     if(old!==v){old?.classList.remove('visible');v.classList.add('visible');old=v}
     if(time<0||time>=v.duration||v.error)throw Error('Unavailable source at frame '+f+' '+key)
     if(Math.abs(v.currentTime-time)>.0001)v.currentTime=time
     const u=(f-s.start)/Math.max(1,s.stop-s.start-1),k=u*u*(3-2*u)
     const scale=({close:1.22,push:1+.22*k,release:1.22-.22*k})[s.view]||1
     v.style.transform='scale('+scale.toFixed(4)+')'
     const cap=b.captions.find(c=>inRange(c,f))
     if(oldCap!==cap){
        caption.replaceChildren()
        cap.text.split(' ').forEach((w,i)=>{
          if(i)caption.append(' ')
          if(cap.highlight.includes(i)){const mark=document.createElement('mark');mark.textContent=w;caption.append(mark)}
          else caption.append(w)
        })
        oldCap=cap
     }
     accent.innerHTML=motionGraphic(f)
     if(v.seeking||v.readyState<2)await new Promise((resolve,reject)=>{
        const fail=setTimeout(()=>reject(Error('Seek timeout '+key+' at '+f)),15000)
        const check=()=>{
          if(v.readyState>=2&&!v.seeking){clearTimeout(fail);v.removeEventListener('seeked',check);v.removeEventListener('loadeddata',check);resolve()}
        }
        v.addEventListener('seeked',check);v.addEventListener('loadeddata',check);check()
     })
     if(Math.abs(v.currentTime-time)>.003||v.error||!v.videoHeight)throw Error('Source did not seek to frame '+f)
     const graphic=accent.querySelector('svg')
     const safe=!graphic||graphic.getBoundingClientRect().bottom<caption.getBoundingClientRect().top+1
     if(!safe)throw Error('Caption overlap at '+f)
     return {key,motif:graphic?.dataset.cue,caption:cap.start,shot:s.start}
   }
 },{urls,plan})
 await page.waitForFunction(()=>[...document.querySelectorAll('video')].every(v=>v.readyState>=2||v.error),null,{timeout:28000})
 const meta=await page.locator('video').evaluateAll(ns=>ns.map(v=>({key:v.dataset.key,w:v.videoWidth,h:v.videoHeight,error:v.error?.message,muted:v.muted})))
 for(const m of meta)assert.ok(!m.error&&m.h>0&&m.muted&&(m.key==='host:n1'||m.w*16===m.h*9),JSON.stringify(m))
 const box=await page.locator('#stage').boundingBox()
 assert.deepEqual(box,{x:0,y:0,width,height})
 return {page,errors,meta}
}
async function piece(browser,start,stop,proof){
 const {page,errors,meta}=await stage(browser,start,stop)
 let render,done
 const file=path.join(root,'segment-'+start+'.mp4')
 const seen=new Set(),motifs=new Set(),caps=new Set(),shotIds=new Set()
 try{
  if(!proof){
    render=spawn(ff,['-loglevel','error','-nostdin','-y','-f','image2pipe','-framerate','30','-vcodec','mjpeg','-i','pipe:0',
      '-an','-c:v','libx264','-threads','2','-preset','veryfast','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart',file],
      {windowsHide:true,stdio:['pipe','ignore','inherit']})
    done=once(render,'close')
  }
  for(let f=start;f<stop;f++){
    if(proof&&!samples.includes(f))continue
    const item=await page.evaluate(f=>window.place(f),f)
    seen.add(item.key);caps.add(item.caption);shotIds.add(item.shot)
    if(item.motif)motifs.add(item.motif)
    const raw=await page.screenshot({type:'jpeg',quality:94,scale:'css',timeout:18000})
    if(samples.includes(f))fs.writeFileSync(path.join(sampleDir,'frame-'+f+'.jpg'),raw)
    if(render&&!render.stdin.write(raw))await once(render.stdin,'drain')
  }
  if(render){
   render.stdin.end()
   assert.equal((await done)[0],0)
   assert.equal(Number(stats(file)[0].nb_frames),stop-start)
  }
  assert.deepEqual(errors,[])
  console.log(start,stop,[...seen],[...motifs])
  return {start,stop,meta,sources:[...seen],motifs:[...motifs],captions:[...caps],shots:[...shotIds]}
 }finally{
  if(render&&render.exitCode===null)render.kill()
  await page.close()
 }
}
async function sheet(browser){
 const page=await browser.newPage({viewport:{width:1080,height:1360}})
 await page.goto(pathToFileURL(path.join(root,'audit.json')).href)
 await page.setContent('<body style="margin:0;background:#171717;display:grid;grid-template-columns:repeat(6,180px);align-content:start;color:white;font:14px/20px Consolas">'+samples.map(f=>'<div><img src="./frames/frame-'+f+'.jpg" width="180" height="320" style="display:block">'+(f/30).toFixed(2)+' s</div>').join('')+'</body>')
 await page.screenshot({path:path.join(root,'continuation.jpg'),type:'jpeg',quality:92})
 await page.close()
}
function assemble(parts){
 assert.deepEqual(parts.flatMap(p=>p.motifs),plan.motion.cues.filter(c=>c.start>=480).map(c=>c.key))
 assert.deepEqual(parts.flatMap(p=>p.shots),shots.filter(s=>s.stop>480).map(s=>s.start))
 assert.deepEqual(parts.flatMap(p=>p.captions),plan.beats.flatMap(b=>b.captions).filter(c=>c.stop>480).map(c=>c.start))
 assert.deepEqual(parts.flatMap(p=>p.sources).filter(k=>k.startsWith('clip:')).sort(),Object.keys(assets).sort())
 cmd(['-i',intro,'-map','0:v:0','-an','-c:v','copy',path.join(root,'segment-0.mp4')])
 const partsFile=path.join(root,'segments.txt')
 fs.writeFileSync(partsFile,["file 'segment-0.mp4'",...parts.map(p=>"file 'segment-"+p.start+".mp4'")].join('\n')+'\n')
 const [v,n]=plan.recordings,perFrame=48000/fps
 // Measured this pair after speed adjustment at -21.2 and -28.3 LUFS. Use fixed gains
 // for the original takes, preserving dynamics and leaving room for AAC peak overshoot.
 const gainDB={Vimal:2.7,Navnidhi:9.8}
 const sound=['[1:a]aresample=48000,volume='+gainDB.Vimal+'dB,apad,atrim=end_sample='+v.stop*perFrame+',asetpts=PTS-STARTPTS[a]',
   '[2:a]aresample=48000,atempo='+n.speed+',volume='+gainDB.Navnidhi+'dB,apad,atrim=end_sample='+(stop-n.start)*perFrame+',asetpts=PTS-STARTPTS[b]',
   '[a][b]concat=n=2:v=0:a=1,afade=t=out:st=50.765:d=0.035[mix]'].join(';')
 cmd(['-f','concat','-safe','1','-i',partsFile,'-i',path.join(data,'media','V1.mp4'),'-i',path.join(data,'media','N1.mp4'),
   '-filter_complex',sound,'-map','0:v:0','-map','[mix]','-c:v','copy','-c:a','aac','-b:a','160k','-movflags','+faststart',finalTemp])
 const [video,audio]=stats(finalTemp)
 assert.deepEqual([video.width,video.height,video.avg_frame_rate,Number(video.nb_frames),audio.codec_name],[720,1280,'30/1',stop,'aac'])
 assert.ok(Math.abs(Number(video.duration)-stop/fps)<.002&&Math.abs(Number(audio.duration)-stop/fps)<.025)
 const openingHash=f=>execFileSync(ff,['-v','error','-i',f,'-map','0:v:0','-frames:v','480','-f','hash','-'],{windowsHide:true,encoding:'utf8'}).trim()
 assert.equal(openingHash(intro),openingHash(finalTemp),'Changed opening picture')
 fs.renameSync(finalTemp,output)
 fs.writeFileSync(path.join(root,'preview-test.json'),JSON.stringify({storyboard:audit.storyboard_id,video,audio,parts,opening_identical:true,
   total_clips:Object.keys(assets).length,all_stock_audio_muted:true,gainDB,provider_calls:0},null,2))
 console.log('Readied',output,video.duration,audio.duration)
}
;(async()=>{
 if(process.argv.includes('--remix')){
   const proof=JSON.parse(fs.readFileSync(path.join(root,'preview-test.json'),'utf8'))
   assert.equal(proof.storyboard,audit.storyboard_id)
   assert.deepEqual(proof.parts.map(x=>[x.start,x.stop]),limits.slice(1).map((v,i)=>[limits[i],v]))
   for(const p of proof.parts)assert.equal(Number(stats(path.join(root,'segment-'+p.start+'.mp4'))[0].nb_frames),p.stop-p.start)
   assemble(proof.parts)
   return
 }
 const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',args:['--mute-audio','--disable-background-timer-throttling','--disable-renderer-backgrounding']})
 const proof=process.argv.includes('--proof')
 try{
   const pending=await Promise.allSettled(limits.slice(0,-1).map((start,i)=>piece(browser,start,limits[i+1],proof)))
   for(const it of pending)if(it.status==='rejected')console.error(it.reason)
   assert.ok(pending.every(it=>it.status==='fulfilled'),'Render halted before export')
   await sheet(browser)
   if(!proof)assemble(pending.map(it=>it.value))
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
