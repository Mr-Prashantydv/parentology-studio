// Check the publishers' own players. Count only moving frames with the expected runtime.
const {chromium} = require('playwright-core')
const fs = require('node:fs'), path = require('node:path')
const dir = path.resolve(__dirname, '../data/visual-research')
const length = s => {
  const [, h,m,v] = s.match(/^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$/)
  return Number(h||0)*3600+Number(m||0)*60+Number(v||0)
}
async function check(browser, item) {
  const page = await browser.newPage({viewport:{width:960,height:720}})
  const result = {page:item.url, played:false}
  try {
    const response=await page.goto(item.url,{waitUntil:'domcontentloaded',timeout:20000})
    result.status=response.status()
    if (!response.ok()) return result
    await page.waitForTimeout(3700)
    const play=page.getByRole('button',{name:/^play( video)?$/i}).first()
    if (await play.isVisible()) await play.click({timeout:3000}).catch(()=>{})
    for (let i=0;i<18;i++){
      await page.waitForTimeout(2000)
      for(const frame of page.frames()){
        if(frame!==page.mainFrame() && !frame.url().startsWith('https://globalnews.ca/video/embed/')) continue
        const clips=await frame.locator('video').evaluateAll(list=>list.map(v=>({
          time:v.currentTime,seconds:v.duration,width:v.videoWidth,frames:v.getVideoPlaybackQuality().totalVideoFrames,
          active:!v.paused && v.readyState>=2
        }))).catch(()=>[])
        const match=clips.find(v=>v.active && v.time>2 && v.frames>10 && v.width>0 && Math.abs(v.seconds-length(item.video.duration))<2)
        if (match) return {...result,played:true,...match}
      }
    }
  }catch(e){result.error=e.name}
  finally{await page.close()}
  return result
}
module.exports={check}
if(require.main===module)(async()=>{
 const pages = Object.values(require(path.join(dir,'page-checks.json')))
 const news = pages.filter(m=>m.video?.duration && ['www.channelnewsasia.com','globalnews.ca','www.cbsnews.com'].includes(new URL(m.url).hostname))
 const b=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',args:['--mute-audio']})
 try {
   const results=await Promise.all(news.map(item=>check(b,item)))
   fs.writeFileSync(path.join(dir,'news-playback.json'),JSON.stringify(results,null,2))
   console.log(results)
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})

