// Exercise only the static report and free stock previews, with no app or LLM session.
const {chromium} = require('playwright-core')
const path = require('node:path'), {pathToFileURL}=require('node:url')
const assert=require('node:assert/strict')
const dir=path.resolve(__dirname,'../data/visual-research')
;(async()=>{
 const b=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',args:['--mute-audio']})
 try{
  const p=await b.newPage({viewport:{width:1310,height:946}})
  const errors=[]
  p.on('pageerror',e=>errors.push(e.message))
  p.on('response',r=>{if(r.status()>=400)errors.push(r.status()+' '+r.url())})
  await p.goto(pathToFileURL(path.join(dir,'index.html')).href,{waitUntil:'load',timeout:35000})
  await p.screenshot({path:path.join(dir,'review.png')})
  assert.equal(await p.locator('img').evaluateAll(xs=>xs.filter(x=>x.naturalWidth>0).length),4)
  assert.equal(await p.locator('.asset').count(),31)
  assert.equal(await p.locator('.beat').count(),8)
  assert.equal(await p.locator('video').count(),12)
  assert.deepEqual(await p.locator('a[href^="#"]').evaluateAll(xs=>xs.filter(a=>!document.getElementById(a.hash.slice(1))).map(a=>a.hash)),[])
  await p.locator('[data-filter="9:16"]').click()
  assert.equal(await p.locator('video:visible').count(),3)
  await p.locator('#bag .cue').click()
  await p.locator('#beat7 a[href="#shoes"]').click()
  await p.waitForSelector('#shoes:visible')
  assert.equal(await p.locator('video:visible').count(),12)
  await p.locator('[data-filter="16:9"]').click()
  assert.equal(await p.locator('video:visible').count(),9)
  await p.locator('[data-filter="all"]').click()
  await p.locator('.brand').click()
  await p.locator('video').first().evaluate(v=>v.play())
  await p.locator('video').nth(1).evaluate(v=>v.play())
  assert.equal(await p.locator('video').first().evaluate(v=>v.paused),true)
  for(const el of await p.locator('video').all()){
    const ok=await el.evaluate(async v=>{
      await Promise.race([v.play(),new Promise((_,reject)=>setTimeout(()=>reject(Error('Preview timed out')),15000))])
      await new Promise(resolve=>setTimeout(resolve,420))
      v.pause()
      return v.videoWidth>0 && v.currentTime>0 && v.getVideoPlaybackQuality().totalVideoFrames>0
    })
    assert.ok(ok, await el.getAttribute('aria-label'))
  }
  console.log('Played all 12 previews and loaded 4 photographs. All 31 cards, 8 beats, anchors, format filters and solo playback passed.')
  await p.locator('.stills').screenshot({path:path.join(dir,'photo-review.png')})
  for(const width of [1024,768,390,320]){
    await p.setViewportSize({width,height:844})
    await p.evaluate(()=>window.scrollTo(0,0))
    assert.equal(await p.locator('body').evaluate(el=>el.scrollWidth),width)
    if(width===390)await p.screenshot({path:path.join(dir,'mobile.png')})
  }
  console.log('Tablet and phone width checks passed.')
  assert.deepEqual(errors,[])
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
