// Test the local report, including the return trip from gallery to Director.
const path=require('node:path'),assert=require('node:assert/strict')
const {pathToFileURL}=require('node:url')
const {chromium}=require('playwright-core')
const root=path.resolve(__dirname,process.argv.includes('--live')?'../data/director-research-live':'../data/director-research')
const report=require(path.join(root,'review.json'))
const reply=require(path.join(root,'research.json'))
const visuals=require(path.join(root,'results.json'))
;(async()=>{
 const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',args:['--mute-audio']})
 try{
   const page=await browser.newPage({viewport:{width:1320,height:1040}})
   const errors=[]
   page.on('pageerror',e=>errors.push(e.message))
   await page.goto(pathToFileURL(path.join(root,'index.html')).href)
   await page.waitForTimeout(400)
   await page.screenshot({path:path.join(root,'review.png')})
   assert.equal(await page.locator('.flags article').count(),report.unverified.length)
   assert.equal(await page.locator('.beat').count(),reply.sections.length)
   assert.equal(await page.locator('.papers article').count(),reply.sources.length)
   assert.equal(await page.locator('video').count(),report.covered)
   if(process.argv.includes('--live')){
     assert.equal(report.director_mode,'fresh')
     assert.equal(report.research_mode,'fresh')
     const audit=require(path.join(root,'audit.json'))
     assert.equal(audit.sessions.length,2)
     assert.equal(audit.web_actions>0,true)
     assert.ok(audit.checks.every(check=>check.passed))
     assert.equal(await page.locator('a[href="audit.json"]').count(),1)
   }
   const anchors=async()=>assert.equal(await page.locator('a[href^="#"]').evaluateAll(xs=>xs.filter(x=>!document.getElementById(x.hash.slice(1))).length),0)
   await anchors()
   for(const section of reply.sections) {
     if(report.unverified.includes(section.beat)){
       await page.locator('.flags a[href="#line-'+section.beat+'"]').click()
       assert.equal(await page.locator('article:target blockquote').textContent(),section.dialogue)
     }
     for(const cue of section.cues.filter(x=>x.pick)){
       const r=visuals.items.find(x=>x.id===cue.pick)
       const card=page.locator('#'+cue.pick)
       assert.equal(await card.locator('.cue').getAttribute('href'),'#line-'+section.beat)
       await card.locator('.jump').click()
       await page.waitForFunction(([id,t])=>{
         const video=document.querySelector('#'+id+' video')
         return !video.paused && video.readyState>=2 && video.currentTime>=t && video.videoWidth*16===video.videoHeight*9
       },[r.id,r.strongest_sample],{timeout:16000})
       assert.equal(await page.locator('video').evaluateAll(xs=>xs.filter(x=>!x.paused).length),1)
     }
   }
   await page.locator('.brand').click()
   for(const width of [1024,780,390,320]){
     await page.setViewportSize({width,height:900})
     assert.equal(await page.locator('body').evaluate(el=>el.scrollWidth),width)
     if(width===390)await page.screenshot({path:path.join(root,'mobile.png')})
   }
   await page.locator('.all').click()
   await page.waitForURL('**/clips.html')
   await anchors()
   await page.locator('[data-filter="best"]').click()
   assert.equal(await page.locator('.matches video:visible').count(),report.covered)
   await page.locator('.intro a[href="index.html"]').click()
   await page.waitForURL('**/index.html')
   assert.deepEqual(errors,[])
   console.log('Passed navigation, claims, citations, cue links, playback, filters and four display widths.')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})

