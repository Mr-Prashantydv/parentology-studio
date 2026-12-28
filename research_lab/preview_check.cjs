// Verify public, free-license stock previews in a silent browser. No media files are saved.
const {chromium}=require('playwright-core')
const fs=require('node:fs'), path=require('node:path'),url=require('node:url')
const out=path.resolve('data/visual-research')
const data=Object.values(JSON.parse(fs.readFileSync(path.join(out,'page-checks.json'),'utf8')))
const clips=data.filter(x=>x.preview&&x.license==='free')
;(async()=>{
 const b=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'})
 try{
 const p=await b.newPage({viewport:{width:1210,height:1190}})
 await p.setContent('<meta name="referrer" content="no-referrer"><style>body{display:grid;grid-template-columns:repeat(3,1fr);background:#eee;font:16px sans-serif}video{width:385px;height:240px;background:#222}</style>')
 const info=await p.evaluate(async clips=>await Promise.all(clips.map(async m=>{
  const node=document.createElement('article'),v=document.createElement('video')
  v.muted=true; v.playsInline=true
  node.append(v,document.createElement('br'),m.url.split('-').at(-1))
  document.body.appendChild(node)
  v.src=m.preview
  const timeout=ms=>new Promise((res,rej)=>setTimeout(()=>rej(new Error('timeout')),ms))
  try{
   await Promise.race([v.play(),timeout(14000)])
   if(m.url.includes('43323'))v.currentTime=5
   await new Promise(res=>setTimeout(res,1050))
   v.pause()
   return {page:m.url,played:v.currentTime>0,duration:v.duration,width:v.videoWidth,height:v.videoHeight}
  }catch(err){return {page:m.url,played:false,error:err.message}}
 })),clips)
 fs.writeFileSync(path.join(out,'playback.json'),JSON.stringify(info,null,2))
 console.log(info.map(x=>[x.page.slice(-7),x.played,x.duration,x.width,x.height]))
 await p.screenshot({path:path.join(out,'playback-check.png')})
 }finally{await b.close()}
})()
