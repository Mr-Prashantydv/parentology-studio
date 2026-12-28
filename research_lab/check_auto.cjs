const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
const {chromium}=require('playwright-core')
const {pathToFileURL}=require('node:url')
const root=path.resolve('data/visual-auto')
const data=require(path.join(root,'results.json'))
;(async()=>{
 const b=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',args:['--mute-audio']})
 try{
  const p=await b.newPage({viewport:{width:1300,height:910}})
  const errors=[]
  p.on('pageerror',e=>errors.push(e.message))
  await p.goto(pathToFileURL(path.join(root,'index.html')).href,{waitUntil:'load'})
  await p.screenshot({path:path.join(root,'review.png')})
  assert.equal(await p.locator('.asset').count(),data.items.filter(r=>!r.hold).length)
  assert.equal(await p.locator('img').evaluateAll(xs=>xs.filter(x=>x.naturalWidth>0).length),data.shortlisted.photo)
  assert.equal(await p.locator('a[href^="#"]').evaluateAll(xs=>xs.filter(x=>!document.getElementById(x.hash.slice(1))).length),0)
  for(const button of await p.locator('.jump').all()){
    await button.click()
    const t=Number(await button.getAttribute('data-time'))
    const v=button.locator('xpath=ancestor::article').locator('video')
    await p.waitForFunction(([v,t])=>v.currentTime>=t && !v.paused && v.readyState>=2,[await v.elementHandle(),t],{timeout:12000})
    const time=await v.evaluate(v=>v.currentTime)
    assert.ok(time-t<2)
    assert.equal(await p.locator('video').evaluateAll(xs=>xs.filter(v=>!v.paused).length),1)
  }
  console.log('All seek buttons and solo playback passed',await p.locator('.jump').count())
  for(const format of ['9:16','16:9','all']){
    await p.locator('[data-filter="'+format+'"]').click()
    console.log(format,await p.locator('video:visible').count())
  }
  await p.locator('.stills').screenshot({path:path.join(root,'photos.png')})
  await p.locator('.brand').click()
  for(const width of [760,390,320]){
    await p.setViewportSize({width,height:844})
    assert.equal(await p.locator('body').evaluate(el=>el.scrollWidth),width)
    if(width===390)await p.screenshot({path:path.join(root,'mobile.png')})
  }
  assert.deepEqual(errors,[])
  console.log('All anchors, image loads and layout checks passed')
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
