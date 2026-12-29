// Use normal browser playback. Only the visible, licensed stock previews and
// attributed Commons thumbnails are sampled. News stays in the publisher's player.
const {chromium}=require('playwright-core')
const fs=require('node:fs'), path=require('node:path')
const {check}=require('./news_check.cjs')

async function sample(browser,item,folder){
  const page=await browser.newPage({viewport:{width:400,height:400}})
  const isVideo=item.kind==='broll', tag=isVideo?'video':'img'
  let src=isVideo?item.preview:item.image
  const local=isVideo && item.publisher==='Parentology archive'
  if(local){
    if(!/^\.\.\/media\/[-a-zA-Z0-9_.]+\.mp4$/.test(src))throw Error('Invalid archive path')
    const file=path.resolve(__dirname,'../data/media',path.basename(src))
    if(!fs.lstatSync(file).isFile())throw Error('Expected local video')
    src=require('node:url').pathToFileURL(file).href
    const base=path.join(folder,'archive-preview.html')
    fs.writeFileSync(base,'<!doctype html><meta charset="utf-8"><title>Local review</title>')
    await page.goto(require('node:url').pathToFileURL(base).href,{waitUntil:'domcontentloaded',timeout:10000})
  }
  const url=new URL(src)
  if(!local && (url.protocol!=='https:' || (isVideo?!(url.host==='assets.mixkit.co' || 
      (url.host==='upload.wikimedia.org' && url.pathname.startsWith('/wikipedia/commons/') && url.pathname.endsWith('.webm'))):
      !['thumb.wikimedia.org','upload.wikimedia.org'].includes(url.host))))throw Error('Invalid media source')
  const info={id:item.id,samples:[],played:false}
  try{
    await page.setContent('<meta name="referrer" content="no-referrer"><style>body{margin:0;background:white}img,video{display:block;max-width:392px;max-height:392px}</style><'+tag+' muted playsinline></'+tag+'>')
    const el=page.locator(tag)
    Object.assign(info,await el.evaluate(async (node,{src,isVideo})=>{
      const timeout=new Promise((_,reject)=>setTimeout(()=>reject(Error('Load timeout')),15000))
      node.src=src
      if(!isVideo){
        await Promise.race([node.decode(),timeout])
        return {width:node.naturalWidth,height:node.naturalHeight}
      }
      node.muted=true
      await Promise.race([node.play(),timeout])
      await new Promise(res=>setTimeout(res,800))
      node.pause()
      const decoded=node.getVideoPlaybackQuality().totalVideoFrames
      return {width:node.videoWidth,height:node.videoHeight,decoded,seconds:node.duration,
        played:node.currentTime>0.12 && decoded>=3 && node.readyState>=2 && Number.isFinite(node.duration)}
    },{src,isVideo}))
    if(!info.width || !info.height || (isVideo&&!info.played))throw Error('Insufficient decoded media')
    for (const fraction of isVideo?(item.reel?[.08,.28,.50,.72,.92]:[.12,.48,.82]):[0]){
      const t=isVideo?await el.evaluate(async (v,f)=>{
        await new Promise((resolve,reject)=>{
          const id=setTimeout(()=>reject(Error('Seek timeout')),14000)
          v.onseeked=()=>{clearTimeout(id);resolve()}
          v.currentTime=v.duration*f
        })
        await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))
        return Math.round(v.currentTime*100)/100
      },fraction):0
      const name=item.id+'-'+info.samples.length+'.png'
      await el.screenshot({path:path.join(folder,name),timeout:5500})
      info.samples.push({file:name,time:t})
    }
  }catch(e){info.error=e.message.split('\n')[0].slice(0,130)}
  finally{await page.close()}
  return info
}
async function pool(list,n,callback){
  const result=[]
  let cursor=0
  await Promise.all(Array.from({length:n},async()=>{
    while(cursor<list.length){
      const pos=cursor++
      result[pos]=await callback(list[pos])
    }
  }))
  return result
}
async function main(){
  const folder=path.resolve(process.argv[2])
  const jobs=JSON.parse(fs.readFileSync(path.join(folder,'jobs.json'),'utf8'))
  if(jobs.some(j=>!/^v\d+$/.test(j.id) || j.hold))throw Error('Unexpected media job')
  const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe',args:['--mute-audio']})
  try{
    const [assets,news]=await Promise.all([
      pool(jobs.filter(j=>j.kind!=='news'),3,j=>sample(browser,j,folder)),
      pool(jobs.filter(j=>j.kind==='news'),3,async j=>{
        if(!j.url.startsWith('https://www.channelnewsasia.com/watch/')&&!/^https:\/\/globalnews.ca\/video\/embed\/\d+\/$/.test(j.url))throw Error('Invalid publisher')
        return {id:j.id,...await check(browser,j)}
      })
    ])
    console.log('Playback confirmed:',assets.filter(x=>x.played).length,'stock,',news.filter(x=>x.played).length,'news. Frames:',assets.reduce((s,x)=>s+x.samples.length,0))
    fs.writeFileSync(path.join(folder,'checks.json'),JSON.stringify([...assets,...news]))
  }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1})

