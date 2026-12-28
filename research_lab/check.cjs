const {chromium}=require('playwright-core')
const {pathToFileURL}=require('node:url')
const path=require('node:path')
const assert=require('node:assert/strict')
;(async()=>{
 const b=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'})
 const root=path.resolve('data/research-review')
 try{
  const p=await b.newPage({viewport:{width:1310,height:952}})
  p.on('pageerror',e=>console.log('Page error',e.message.slice(0,140)))
  p.on('requestfailed',r=>console.log(r.failure(), r.url().split('/').at(-1)))
  p.on('response',r=>{if(r.url().startsWith('https:'))console.log(r.status(),r.url().split('/').at(-1))})
  await p.goto(pathToFileURL(path.join(root,'index.html')).href,{waitUntil:'domcontentloaded'})
  await p.waitForLoadState('load',{timeout:12000}).catch(()=>{})
  console.log('Photos',await p.locator('img').evaluateAll(all=>all.map(i=>i.naturalWidth)))
  await p.screenshot({path:path.join(root,'verify.png')})
  assert.equal(await p.locator('img').evaluateAll(images=>images.filter(el=>el.naturalWidth>0).length),4)
  await p.locator('#photos .photos').screenshot({path:path.join(root,'visual-references.png')})
  await p.locator('#expand').click()
  assert.equal(await p.locator('.beat[open]').count(),8)
  assert.equal(await p.locator('a[href^="#"]').evaluateAll(list=>list.filter(a=>!document.getElementById(a.hash.slice(1))).length),0)
  for(const v of await p.locator('video').all()){
   console.log('clip',await v.evaluate(async el=>{await el.play();el.pause();return el.duration}))
  }
  await p.setViewportSize({width:390,height:840})
  console.log('Mobile width',await p.locator('body').evaluate(el=>el.scrollWidth))
 }finally{await b.close()}
})().catch(e=>{console.log(e);process.exit(1)})
