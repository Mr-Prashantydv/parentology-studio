// Exercise the review entirely in a private headless browser. No model, editor or production jobs.
const {chromium}=require('playwright-core')
const path=require('node:path'),assert=require('node:assert/strict'),fs=require('node:fs')
const {pathToFileURL}=require('node:url')
const v3=process.argv.includes('--v3')||process.argv.includes('--v3-local')
const revised=v3||process.argv.includes('--v2')
const revision=v3?(process.argv.includes('--v3-local')?'-v3-local':'-v3'):revised?'-v2':''
const root=path.join(__dirname,'..','data','creative-storyboard'+revision)
const plan=require(path.join(root,'storyboard.json')),file=pathToFileURL(path.join(root,'index.html')).href
const images=plan.beats.flatMap(b=>b.shots.filter(s=>s.kind!=='presenter'))
const shots=plan.beats.flatMap(b=>b.shots)
const widths=[1080,800,760,390,320]
const errors=[],requests=new Set()
async function open(browser,offline=false){
 const page=await browser.newPage({viewport:{width:1080,height:960}})
 page.setDefaultTimeout(12000)
 page.on('pageerror',e=>errors.push(e.message))
 await page.route('**/*',r=>{
   const url=new URL(r.request().url())
   if(url.protocol==='file:')return r.continue()
   if(url.origin!=='https://assets.mixkit.co'){errors.push('Unexpected network origin '+url.origin);return r.abort()}
   requests.add(url.href)
   return offline?r.abort():r.continue()
 })
 await page.goto(file)
 return page
}
async function continuous(page,opening=false){
 const limit=opening?(plan.motion?.stop||plan.pacing.after.opening_stop):plan.checks.frames
 await page.evaluate(limit=>{
   window.log={seen:[],spoken:[],inserts:[],captionIds:[],late:[],icons:[]}
   const monitor=()=>{
     const log=window.log,frame=Number(document.querySelector('#seek').value)
     const remember=(arr,val)=>{if(!arr.includes(val))arr.push(val)}
     const scene=document.querySelector('#count').textContent
     const curr=document.querySelector('.shot.current')
     if(curr)remember(log.seen,Number(curr.dataset.jump))
     const videos=[...document.querySelectorAll('#players video')]
     const voice=videos.find(v=>!v.muted&&!v.paused)
     if(voice)remember(log.spoken,voice.dataset.key+'@'+voice.playbackRate)
     if(videos.filter(v=>!v.muted&&!v.paused).length>1)log.late.push('simultaneous voices')
     const clip=videos.find(v=>v.dataset.key.startsWith('clip:')&&v.classList.contains('visible'))
     if(clip&&!clip.paused&&clip.muted)remember(log.inserts,clip.dataset.key)
     if(!document.querySelector('#overlay').hidden)remember(log.inserts,'graphic')
     const badge=document.querySelector('#accent')
     if(badge?.children.length)remember(log.icons,badge.dataset.id)
     if(scene)remember(log.captionIds,Number(document.querySelector('#caption').dataset.start))
     const controls=document.querySelector('.controls')
     if(scene&&controls.getBoundingClientRect().bottom>innerHeight)remember(log.late,scene)
     if(frame<limit-1)requestAnimationFrame(monitor)
   }
   requestAnimationFrame(monitor)
 },limit)
 const t=Date.now()
 await page.click(opening?'#short':'#play')
 try{
   await page.waitForFunction(last=>Number(document.querySelector('#seek').value)===last&&document.querySelector('#toggle').getAttribute('aria-label')==='Play',limit-1,{timeout:70000})
 }catch(e){
   console.error('Preview diagnostics',await page.evaluate(()=>({frame:document.querySelector('#seek').value,
       state:document.querySelector('#playing').textContent,seen:window.log.seen,
       sources:[...document.querySelectorAll('video.visible')].map(v=>[v.dataset.key,v.paused,v.currentTime,v.readyState,v.error?.message])})),errors)
   throw e
 }
 const result=await page.evaluate(()=>window.log)
 result.elapsed=(Date.now()-t)/1000
 console.log('Continuous preview',JSON.stringify(result))
 assert.deepEqual(result.seen,shots.filter(s=>s.start<limit).map(s=>s.start))
 assert.deepEqual(result.spoken,plan.recordings.map(r=>r.id+'@'+r.speed))
 assert.deepEqual(result.inserts,images.filter(s=>s.start<limit).map(s=>s.asset||'graphic'))
 assert.deepEqual(result.captionIds,plan.beats.flatMap(b=>b.captions.filter(c=>c.start<limit).map(c=>c.start)))
 if(v3)assert.deepEqual(result.icons,plan.motion.cues.map(c=>c.key+'-'+c.start))
 else if(revised)assert.deepEqual(result.icons,['name-0','question-90','name-227','pair-409'])
 assert.deepEqual(result.late,[])
 assert.ok(Math.abs(result.elapsed-limit/plan.checks.fps)<3)
 if(opening)assert.deepEqual(await page.locator('video').evaluateAll(ns=>ns.filter(n=>n.dataset.key.startsWith('clip:')).map(n=>n.dataset.key)),v3?[]:['clip:v16'])
 await page.keyboard.press('Escape')
 return result
}
async function verifyOpening(page){
 const list=shots.filter(s=>s.start<(plan.motion?.stop||plan.pacing.after.opening_stop))
 assert.equal(await page.locator('.open-card').count(),list.length)
 const stats=await page.locator('#stats').innerHTML()
 await page.setViewportSize({width:v3?936:852,height:900})
 await page.evaluate(motion=>{document.body.classList.add('sheet');document.querySelector('#stats').innerHTML=motion?'<span>First 16s</span><span>6 motion cues</span><span>9:16</span>':'<span>First 23.33s</span><span>9 shots</span><span>9:16</span>'},v3)
 await page.screenshot({fullPage:true,path:path.join(root,'opening.png')})
 await page.evaluate(stats=>{document.body.classList.remove('sheet');document.querySelector('#stats').innerHTML=stats},stats)
 for(const width of widths){
   await page.setViewportSize({width,height:850})
   assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width)
   if(width===390)await page.screenshot({path:path.join(root,'opening-mobile.png')})
 }
 await page.setViewportSize({width:1080,height:960})
 for(const s of list){
   await page.locator('[data-at="'+s.start+'"]').click()
   if(v3){
     const cue=plan.motion.cues.find(c=>c.start===s.start)
     await page.evaluate(f=>seek(f),s.start)
     assert.equal(await page.locator('#seek').getAttribute('max'),'479')
     assert.equal(await page.locator('#shotReason').textContent(),cue.reason)
     const go=async f=>page.evaluate(f=>{seek(f);return document.querySelector('#accent').innerHTML},f)
     const initial=await go(cue.start+2),pose=await go(cue.still)
     assert.notEqual(initial,pose)
     assert.equal(await page.locator('#accent svg').getAttribute('data-cue'),cue.key)
     assert.ok(await page.evaluate(()=>{
       const r=id=>document.querySelector(id).getBoundingClientRect()
       const svg=r('#accent svg'),cap=r('#caption'),stage=r('#stage')
       return svg.bottom<cap.top&&svg.top>=stage.top+.44*stage.height
     }),'Motion or subtitles outside safe area for '+cue.key)
     if(cue.key==='growth')await page.screenshot({path:path.join(root,'preview.png')})
     if(cue.key==='return')assert.equal(await go(cue.stop),'')
     await go(cue.start)
     assert.equal(await go(cue.still),pose)
     await page.emulateMedia({reducedMotion:'reduce'})
     assert.equal(await go(cue.start+4),await go(cue.still))
     await page.emulateMedia({reducedMotion:'no-preference'})
     await page.keyboard.press('Escape')
     continue
   }
   assert.equal(await page.locator('#seek').inputValue(),String(s.start))
   assert.equal(await page.locator('#shotReason').textContent(),s.purpose)
   assert.equal(await page.locator('#accent').getAttribute('data-id'),s.overlay+'-'+s.start)
   assert.equal(await page.locator('#seek').getAttribute('max'),'699')
   if(s.overlay==='pair'){
      await page.waitForFunction(()=>document.querySelector('video.visible')?.readyState>=2)
      await page.screenshot({path:path.join(root,'preview.png')})
   }
   if(s.overlay_stop){
     await page.locator('#seek').evaluate((node,f)=>{node.value=f;node.dispatchEvent(new Event('input'))},s.overlay_stop)
     assert.equal(await page.locator('#accent>*').count(),0)
   }
   if(s.view==='push'||s.view==='release'){
     const scale=()=>page.locator('video.visible').first().evaluate(v=>new DOMMatrix(getComputedStyle(v).transform).a)
     const start=await scale()
     await page.locator('#seek').evaluate((node,f)=>{node.value=f;node.dispatchEvent(new Event('input'))},s.stop-1)
     const end=await scale()
     assert.ok(s.view==='push'?end-start>.2:start-end>.2)
   }
   await page.keyboard.press('Escape')
 }
 assert.equal(requests.size,v3?0:1)
 await page.click('#showFull')
 await page.evaluate(()=>scrollTo(0,0))
 console.log('Opening checks passed for framing, original dialogue anchors, shot notes, graphic windows and media scope.')
}
async function verifyPages(browser){
 const page=await open(browser)
 assert.equal(requests.size,0,'All contact-sheet images should be local')
 assert.equal(await page.locator('.card').count(),plan.beats.length)
 assert.equal(await page.locator('.flag').count(),plan.review_flags.length)
 assert.equal(await page.locator('.cut').count(),images.length)
 assert.ok(await page.locator('img').evaluateAll(ns=>ns.every(x=>x.naturalWidth>=300&&x.src.includes('/frames/'))))
 if(revised)await verifyOpening(page)
 await page.evaluate(()=>document.body.classList.add('sheet'))
 await page.screenshot({fullPage:true,path:path.join(root,'storyboard.png')})
 await page.evaluate(()=>document.body.classList.remove('sheet'))
 for(const width of widths){
   await page.setViewportSize({width,height:width===1080?920:800})
   assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width)
   if(width===390){
     await page.evaluate(()=>scrollTo(0,0))
     await page.screenshot({path:path.join(root,'mobile.png')})
   }
   await page.locator('.card').nth(6).click()
   await page.waitForFunction(()=>document.querySelector('video.visible')?.readyState>=2)
   const layout=await page.evaluate(()=>{
     const d=document.querySelector('dialog'),stage=document.querySelector('#stage').getBoundingClientRect()
     return [d.scrollWidth===d.clientWidth,document.querySelector('.controls').getBoundingClientRect().bottom<=innerHeight,
       Math.abs(stage.width/stage.height-9/16)<.002,innerWidth<=760||d.scrollHeight<=d.clientHeight+1]
   })
   assert.ok(layout.every(Boolean),'Layout '+width+': '+layout)
   await page.getByRole('button',{name:'Close',exact:true}).click()
 }
 await page.setViewportSize({width:1230,height:920})
 for(const [i,b] of plan.beats.entries()){
   await page.locator('.card').nth(i).click()
   assert.equal(await page.locator('#dialogue').textContent(),b.dialogue)
   assert.equal(await page.locator('#shots .shot').count(),b.shots.length)
   assert.equal(await page.locator('#source .warn').count(),b.sensitive?1:0)
   for(const [j,s] of b.shots.entries()){
     await page.locator('.shot').nth(j).click()
     await page.waitForFunction(k=>{
       const v=document.querySelector('video.visible[data-key="'+k+'"]')
       return v?.readyState>=2&&!v.seeking
     },s.asset||s.host)
     assert.equal(await page.locator('#seek').inputValue(),String(s.start))
     assert.equal(await page.locator('#overlay .branch').isVisible(),s.kind==='graphic')
     if(s.kind==='cutaway'){
       const v=page.locator('video[data-key="'+s.asset+'"]')
       const [w,h,t,muted]=await v.evaluate(v=>[v.videoWidth,v.videoHeight,v.currentTime,v.muted])
       assert.ok(w*16===h*9&&muted&&Math.abs(t-s.source_in/plan.checks.fps)<.10)
     }
     if(i===4&&j===0)await page.screenshot({path:path.join(root,'detail.png')})
     if(i===6&&j===1)await page.screenshot({path:path.join(root,'detail7.png')})
   }
   await page.keyboard.press('Escape')
 }
 await page.locator('.card').first().click()
 await page.keyboard.press('ArrowRight')
 assert.equal(await page.locator('#sceneTitle').textContent(),plan.beats[1].title)
 await page.keyboard.press('ArrowLeft')
 assert.equal(await page.locator('#sceneTitle').textContent(),plan.beats[0].title)
 await page.click('#toggle')
 await page.waitForFunction(()=>Number(document.querySelector('#seek').value)>5)
 await page.click('#sound')
 assert.equal(await page.locator('video').evaluateAll(ns=>ns.every(v=>v.muted)),true)
 await page.click('#toggle')
 await page.click('#close')
 assert.ok(await page.locator('video').evaluateAll(ns=>ns.every(v=>v.paused)))
 await page.close()
 console.log('Passed all scenes, shot seeks, source times, flags, navigation, sound and five viewport sizes.')
}
async function fallback(browser){
 const page=await open(browser,true)
 await page.locator('.cut').first().click()
 await page.waitForFunction(()=>document.querySelector('#playing').textContent.includes('fallback')&&document.querySelector('video.visible')?.readyState>=2)
 assert.equal(await page.locator('video.visible').getAttribute('data-key'),images[0].host)
 await page.click('#toggle')
 await page.waitForFunction(f=>Number(document.querySelector('#seek').value)>f+6,images[0].start)
 assert.equal(await page.locator('video.visible').getAttribute('data-key'),images[0].host)
 await page.close()
 console.log('Offline presenter fallback passed.')
}
;(async()=>{
 const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',args:['--mute-audio']})
 try{
   await verifyPages(browser)
   await fallback(browser)
   let playback,opening
   if(!process.argv.includes('--quick')){
     if(revised){
       const first=await open(browser)
       opening=await continuous(first,true)
       await first.close()
     }
     const page=await open(browser)
     playback=await continuous(page)
     await page.close()
   }
   assert.deepEqual(errors,[])
   assert.deepEqual([...requests].sort(),Object.values(plan.assets).map(a=>a.preview).sort())
   if(playback)fs.writeFileSync(path.join(root,'playback-test.json'),JSON.stringify({
      storyboard:require(path.join(root,'audit.json')).storyboard_id,viewports:widths,offline_fallback:true,
      ...playback,opening,providers:[],stock_previews:requests.size
   },null,2))
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
