const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
;(async()=>{
 const b=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'})
 try{
 const page=await b.newPage({viewport:{width:1366,height:768}})
 page.setDefaultTimeout(5000)
 let p,op
 const errors=[]
 page.on('pageerror',err=>errors.push(err.message))
 page.on('dialog',d=>d.accept())
 await page.route('**/api/save',async r=>{p=r.request().postDataJSON();await r.fulfill({json:{ok:true}})})
 await page.route('**/api/jobs',async r=>{let body=r.request().postDataJSON();op=body.op;assert.ok(body.confirmed);await r.fulfill({json:{id:'mock'}})})
 await page.route('**/api/jobs/mock',async r=>r.fulfill({json:{status:'done',result:op==='research'?{summary:'Test result',sources:[{url:'https://example.org',title:'Test'}],shots:[{turn:1,query:'Father and son',assetId:asset.id,at:1,explanation:'Test explanation'}]}:{speed:1.2,reason:'Test reason'}}}))
 const state=await (await page.request.get('http://127.0.0.1:17945/api/state')).json()
 const asset=state.library[0]
 await page.goto('http://127.0.0.1:17945/')
 const btn=name=>page.getByRole('button',{name,exact:true}).first().click()
 await btn('Research');await btn('Research script');await btn('Insert matching local footage')
 await page.waitForTimeout(250);assert.equal(p.turns[0].cuts.length,1)
 await page.locator('.comment textarea').fill('faster please');await btn('Save note');await btn('Suggest edit');await btn('Apply suggestion')
 await page.waitForTimeout(250);assert.equal(p.turns[0].speed,1.2);assert.equal(p.notes[0].done,true)
 await btn('Undo');await page.waitForTimeout(250);assert.equal(p.turns[0].speed,1)
 await btn('Script');await page.locator('.tabs button').first().click()
 await page.setViewportSize({width:390,height:820});await page.waitForTimeout(500);await page.screenshot({path:'data/mobile-final.png'})
 assert.deepEqual(errors,[]);console.log('Research, shot selection, critique, revision and undo passed with local fixtures')
 }finally{await b.close()}
})().catch(e=>{console.error(e.message);process.exit(1)})
