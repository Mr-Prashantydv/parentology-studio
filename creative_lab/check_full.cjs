// Verify the delivered file, not a composition or a proxy. Offline and fully muted.
const path=require('node:path'),{pathToFileURL}=require('node:url')
const fs=require('node:fs'),assert=require('node:assert/strict'),{chromium}=require('playwright-core')
const root=path.join(__dirname,'..','data','creative-storyboard-v4'),plan=require(path.join(root,'storyboard.json'))
;(async()=>{
 const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',args:['--mute-audio']})
 try{
   const page=await browser.newPage({viewport:{width:1240,height:960},offline:true})
   const errors=[]
   page.on('pageerror',e=>errors.push(e.message))
   page.on('requestfailed',r=>{if(r.failure()?.errorText!=='net::ERR_ABORTED')errors.push(r.url())})
   await page.goto(pathToFileURL(path.join(root,'index.html')).href)
   await page.waitForFunction(()=>document.querySelector('video').readyState>=1)
   await page.waitForTimeout(800)
   const v=page.locator('video')
   assert.equal(await page.locator('#chapters button').count(),7)
   assert.ok(await page.locator('img').evaluateAll(nodes=>nodes.every(n=>n.complete&&n.naturalWidth>0)))
   assert.deepEqual(await v.evaluate(v=>[v.videoWidth,v.videoHeight,+v.duration.toFixed(2)]),[720,1280,50.8])
   for(const w of [1240,880,740,390,320]){
     await page.setViewportSize({width:w,height:w===1240?960:840})
     assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),w)
     const size=await v.boundingBox()
     assert.ok(size.width>140&&Math.abs(size.width/size.height-.5625)<.003,JSON.stringify(size))
     if([390,1240].includes(w))await page.screenshot({path:path.join(root,'review-'+w+'.jpg'),quality:90})
   }
   await page.setViewportSize({width:1240,height:960})
   const jumps=[['#new',480],...([0,227,480,649,793,1034,1304].map((n,i)=>['#chapters button:nth-child('+(i+1)+')',n]))]
   for(const [sel,start] of jumps){
     await page.click(sel)
     await page.waitForFunction(f=>{const v=document.querySelector('video');return v.readyState>=2&&!v.paused&&!v.seeking&&Math.abs(v.currentTime-f/30)<.33},start,{timeout:4000})
     await v.evaluate(v=>v.pause())
   }
   await v.evaluate((v,plan)=>{
     const shots=plan.beats.flatMap(b=>b.shots),captions=plan.beats.flatMap(b=>b.captions)
     const motion=plan.motion.cues
     const stats=window.stats={shots:[],captions:[],motifs:[],gaps:[],frames:0,stalls:0}
     const record=(f,items,key)=>{
       const x=items.find(x=>f>=x.start&&f<x.stop)
       if(x&&!stats[key].includes(x.start))stats[key].push(x.start)
     }
     v.addEventListener('stalled',()=>stats.stalls++)
     let last=-1
     const monitor=(_,m)=>{
       const f=Math.round(m.mediaTime*30)
       if(f>last+5)stats.gaps.push([last,f])
       last=f;stats.frames++
       record(f,shots,'shots');record(f,captions,'captions');record(f,motion,'motifs')
       if(f+1<plan.checks.frames)v.requestVideoFrameCallback(monitor)
     }
     v.currentTime=0
     v.requestVideoFrameCallback(monitor)
   },plan)
   console.log('Seven scene shortcuts, start at 16s, metadata, visible images and five screen widths passed.')
   await page.click('#all')
   await page.waitForFunction(()=>document.querySelector('video').ended,null,{timeout:78000})
   const stats=await page.evaluate(()=>({...window.stats,audioBytes:document.querySelector('video').webkitAudioDecodedByteCount}))
   console.log(stats)
   assert.equal(stats.shots.length,plan.checks.shot_count)
   assert.equal(stats.captions.length,plan.checks.caption_count)
   assert.equal(stats.motifs.length,plan.motion.cues.length)
   assert.ok(stats.audioBytes>0)
   assert.deepEqual(errors,[])
   fs.writeFileSync(path.join(root,'playback-test.json'),JSON.stringify({storyboard:require(path.join(root,'audit.json')).storyboard_id,
      gainDB:require(path.join(root,'preview-test.json')).gainDB,
      offline:true,chapters:7,widths:[1240,880,740,390,320],...stats},null,2))
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
