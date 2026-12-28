// A 16s local proof of the existing shots. Only the two original presenter files are read.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
const {spawn,execFileSync}=require('node:child_process'),{once}=require('node:events')
const {chromium}=require('playwright-core'),{pathToFileURL}=require('node:url')
const project=path.resolve(__dirname,'..')
const root=path.join(project,'data',process.argv.includes('--local')?'creative-storyboard-v3-local':'creative-storyboard-v3')
const plan=require(path.join(root,'storyboard.json')),audit=require(path.join(root,'audit.json'))
const media=path.join(project,'data','media')
const ff=path.join(project,'node_modules/ffmpeg-static/ffmpeg.exe')
const probe=path.join(project,'node_modules/ffprobe-static/bin/win32/x64/ffprobe.exe')
const temp=path.join(root,'preview-'+process.pid+'.mp4')
const output=path.join(root,'opening.mp4')
const {fps}=plan.checks,stop=plan.motion.stop
const [vimal,navnidhi]=plan.recordings
const width=720,height=1280
assert.deepEqual([fps,stop,vimal.id,navnidhi.id,vimal.speed,navnidhi.speed],[30,480,'host:v1','host:n1',1,1.3])
const samples=48000/fps
const audio=['[1:a]aresample=48000,apad,atrim=end_sample='+vimal.stop*samples+',asetpts=PTS-STARTPTS[a]',
 '[2:a]aresample=48000,atempo='+navnidhi.speed+',apad,atrim=end_sample='+(stop-navnidhi.start)*samples+',asetpts=PTS-STARTPTS[b]',
 '[a][b]concat=n=2:v=0:a=1,afade=t=out:st=15.96:d=0.04[mix]'].join(';')
;(async()=>{
 const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',args:['--mute-audio']})
 let render
 try{
  const page=await browser.newPage({viewport:{width,height},deviceScaleFactor:1,reducedMotion:'no-preference'})
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  await page.route('**/*',r=>{
    if(r.request().url().startsWith('file:'))return r.continue()
    errors.push('Unexpected external media')
    return r.abort()
  })
  await page.goto(pathToFileURL(path.join(root,'index.html')).href)
  await page.addStyleTag({content:'html,body{margin:0!important;overflow:hidden!important}main,.dialogbar,.controls,#playing,#details{display:none!important}dialog[open],.workspace,.preview,#stage{display:block!important;width:720px!important;height:1280px!important;min-height:0!important;max-height:none!important;max-width:none!important;aspect-ratio:auto!important;padding:0!important;border-radius:0!important;margin:0!important;box-shadow:none!important;overflow:hidden!important}'})
  await page.evaluate(()=>openAt(0,false,480))
  await page.waitForFunction(()=>[...document.querySelectorAll('video')].length===2&&[...document.querySelectorAll('video')].every(v=>v.readyState>=2))
  const rect=await page.locator('#stage').boundingBox()
  assert.deepEqual(rect,{x:0,y:0,width,height})
  render=spawn(ff,['-loglevel','error','-nostdin','-f','image2pipe','-framerate',String(fps),'-vcodec','mjpeg','-i','pipe:0',
    '-i',path.join(media,'V1.mp4'),'-i',path.join(media,'N1.mp4'),'-filter_complex',audio,'-map','0:v','-map','[mix]',
    '-c:v','libx264','-preset','veryfast','-crf','17','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-movflags','+faststart',
    '-t','16','-n',temp],{windowsHide:true,stdio:['pipe','ignore','inherit']})
  const done=once(render,'close')
  const samplesToCheck=new Set([0,62,116,209,284,359,437,479])
  const seen=new Set()
  for(let i=0;i<stop;i++){
    const state=await page.evaluate(async i=>{
      const record=board.recordings.find(s=>contains(s,i))
      if(active.dataset.key!==record.id)seek(i)
      frame=i
      const time=(i-record.start)*record.speed/fps
      if(Math.abs(active.currentTime-time)>.0001)active.currentTime=time
      draw(true)
      if(active.seeking)await new Promise(resolve=>active.addEventListener('seeked',resolve,{once:true}))
      return [active.dataset.key,Math.abs(active.currentTime-time),$('accent').querySelector('svg')?.dataset.cue]
    },i)
    if(state[2])seen.add(state[2])
    assert.equal(state[0],i<vimal.stop?vimal.id:navnidhi.id)
    assert.ok(state[1]<.002)
    const image=await page.screenshot({type:'jpeg',quality:94,scale:'css',timeout:10000})
    if(samplesToCheck.has(i))fs.writeFileSync(path.join(root,'frames','test-'+i+'.jpg'),image)
    if(!render.stdin.write(image))await once(render.stdin,'drain')
  }
  render.stdin.end()
  assert.equal((await done)[0],0)
  assert.deepEqual(errors,[])
  assert.deepEqual([...seen],plan.motion.cues.map(c=>c.key))
  const technical=JSON.parse(execFileSync(probe,['-v','error','-show_entries','stream=codec_name,width,height,duration,nb_frames,avg_frame_rate','-of','json',temp],{windowsHide:true,encoding:'utf8'}))
  const [v,a]=technical.streams
  assert.deepEqual([v.width,v.height,Number(v.nb_frames),v.avg_frame_rate,a.codec_name],[width,height,stop,'30/1','aac'])
  assert.ok(Math.abs(Number(v.duration)-16)<.002&&Math.abs(Number(a.duration)-16)<.03)
  fs.renameSync(temp,output)
  fs.writeFileSync(path.join(root,'preview-test.json'),JSON.stringify({storyboard:audit.storyboard_id,frames:stop,network:0,graphics:[...seen],...technical},null,2))
  console.log('Verified local opening',JSON.stringify(technical))
 }finally{
  if(render&&render.exitCode===null)render.kill()
  await browser.close()
 }
})().catch(e=>{console.error(e);process.exitCode=1})
