// UI check of the actual portrait gallery. No provider client or paid services.
const path=require('node:path'), assert=require('node:assert/strict')
const {pathToFileURL}=require('node:url')
const {chromium}=require('playwright-core')
const live=process.argv.includes('--live')
const root=path.resolve(__dirname,live?'../data/director-research-live':'../data/visual-reels-05')
const data=require(path.join(root,'results.json'))
;(async()=>{
 const b=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',args:['--mute-audio']})
 try{
   const p=await b.newPage({viewport:{width:1320,height:1020}})
   const errors=[]
   p.on('pageerror',e=>errors.push(e.message))
   await p.goto(pathToFileURL(path.join(root,live?'clips.html':'index.html')).href,{waitUntil:'load'})
   await p.waitForTimeout(850)
   await p.screenshot({path:path.join(root,live?'gallery.png':'review.png')})
   const list=data.items.filter(r=>!r.hold)
   const extras=data.items.filter(r=>r.supplement)
   assert.equal(await p.locator('.matches video').count(),list.length)
   assert.equal(await p.locator('.extras video').count(),extras.length)
   assert.equal(await p.locator('a[href^="#"]').evaluateAll(xs=>xs.filter(x=>!document.getElementById(x.hash.slice(1))).length),0)
   const types=new Set(list.map(r=>r.match))
   await p.locator('[data-filter="best"]').click()
   assert.equal(await p.locator('.matches video:visible').count(),types.size)
   for(const type of types) {
     await p.selectOption('select',type)
     assert.equal(await p.locator('.matches video:visible').count(),1)
   }
   if(list.length>types.size){
     const alt=await p.locator('.matches .asset[data-pick="0"]').first().getAttribute('id')
     await p.locator('a[href="#'+alt+'"]').first().click()
     await p.waitForSelector('#'+alt+':visible')
   }
   await p.selectOption('select','all')
   await p.locator('[data-filter="all"]').click()
   for(const r of [...list,...extras]) {
     const card=p.locator('#'+r.id)
     await card.locator('.jump').click()
     await p.waitForFunction(([id,t])=>{
       const v=document.querySelector('#'+id+' video')
       return v.readyState>=2 && v.currentTime>=t && !v.paused
     },[r.id,r.strongest_sample],{timeout:14000})
     const info=await card.locator('video').evaluate(v=>[v.currentTime,v.videoWidth,v.videoHeight])
     assert.equal(info[1]*16,info[2]*9)
     assert.equal(info[1],r.check.width)
     assert.ok(info[0]-r.strongest_sample<2)
     assert.equal(await p.locator('video').evaluateAll(nodes=>nodes.filter(v=>!v.paused).length),1)
   }
   console.log(list.length,'matches and',extras.length,'extras passed exact ratio, seek, and solo playback checks.')
   await p.locator('.brand').click()
   for (const width of [1024,780,390,320]) {
     await p.setViewportSize({width,height:890})
     assert.equal(await p.locator('body').evaluate(el=>el.scrollWidth),width)
     if(width===390)await p.screenshot({path:path.join(root,live?'gallery-mobile.png':'mobile.png')})
   }
   assert.deepEqual(errors,[])
   console.log('All cue filters, hidden clip links, top picks and layout checks passed.')
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
