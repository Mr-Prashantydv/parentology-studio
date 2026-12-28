// Exercise the saved review offline. No live models, providers or remote media.
const {chromium} = require('playwright-core')
const {pathToFileURL} = require('node:url')
const path = require('node:path')
const fs = require('node:fs')
const assert = require('node:assert/strict')
const root = path.resolve(__dirname, '../data/three-agent-review')
const load = name => JSON.parse(fs.readFileSync(path.join(root, name + '.json'), 'utf8'))

async function test() {
  const review = load('review')
  const board = load('storyboard')
  assert(review.matched_preview)
  const chrome = [process.env.CHROME_PATH, 'C:/Program Files/Google/Chrome/Application/chrome.exe',
      'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'].find(p=>p && fs.existsSync(p))
  const browser = await chromium.launch({executablePath:chrome, args:['--mute-audio']})
  try {
    const page = await browser.newPage({offline:true,viewport:{width:1180,height:920}})
    const errors=[]
    page.on('request',req=>{if (!req.url().startsWith('file:')) errors.push(req.url())})
    page.on('pageerror',e=>errors.push(String(e)))
    page.on('console',e=>{if(e.type()==='error') errors.push(e.text())})
    await page.goto(pathToFileURL(path.join(root,'index.html')).href)
    await page.waitForFunction(()=>document.querySelector('video').readyState>=2, null, {timeout:12000})
    const video = page.locator('video')
    const duration = await video.evaluate(v=>v.duration)
    assert.ok(Math.abs(duration-board.checks.seconds)<1/board.checks.fps)
    assert.equal(await page.locator('.scene').count(),board.beats.length)
    assert.equal(await page.locator('.scene em').count(),board.review_flags.length)
    assert(await page.evaluate(()=>Array.from(document.images).every(i=>i.complete && i.naturalWidth>0)))
    const widths=[1180,820,741,600,390,320]
    await page.waitForTimeout(400)
    for (const width of widths) {
      await page.setViewportSize({width, height:920})
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
      if ([1180,390].includes(width))
        await page.screenshot({path:path.join(root,'view-'+width+'.jpg'),quality:88,fullPage:true})
    }
    const seeks=[]
    for(const [index,beat] of board.beats.entries()) {
      if (index===4) await page.setViewportSize({width:1180,height:920})
      await page.locator('.scene').nth(index).click()
      const target=beat.start/board.checks.fps
      await page.waitForFunction(({index,target})=>{
        const v=document.querySelector('video')
        return !v.paused && !v.seeking && v.readyState>=2 && v.currentTime>=target+0.05 &&
          document.querySelectorAll('.scene')[index].getAttribute('aria-current')==='true'
      },{index,target},{timeout:6000})
      const current=await video.evaluate(v=>{v.pause();return v.currentTime})
      assert(current<beat.stop/board.checks.fps)
      seeks.push([beat.beat,Number(current.toFixed(3))])
    }
    assert.deepEqual(errors,[])
    const result={storyboard:review.storyboard_id,offline:true,widths,duration,seeks,errors}
    fs.writeFileSync(path.join(root,'playback-test.json'),JSON.stringify(result,null,2))
    console.log(result)
  } finally {await browser.close()}
}
test().catch(error=>{console.error(error);process.exitCode=1})

