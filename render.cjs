const {bundle}=require('@remotion/bundler')
const {renderMedia,selectComposition}=require('@remotion/renderer')
const fs=require('fs'), path=require('path')
;(async()=>{
 const [id,port,quality,frame]=process.argv.slice(2)
 const inputProps={p:JSON.parse(fs.readFileSync('data/jobs/'+id+'.json','utf8')),url:process.env.PARENTOLOGY_RENDER_URL||'http://127.0.0.1:'+port+'/media/'}
 const browserExecutable=[process.env.CHROME_PATH,'C:/Program Files/Google/Chrome/Application/chrome.exe','C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe','/usr/bin/chromium'].find(f=>f&&fs.existsSync(f))
 const serveUrl=await bundle({entryPoint:path.resolve('src/render.jsx'),enableCaching:process.platform==='win32'})
 const config={serveUrl,inputProps,browserExecutable,chromiumOptions:{gl:'swangle'}}
 const composition=await selectComposition({...config,id:'Parentology'})
 let last=0; const start=Math.min(Number(frame||0),Math.max(0,composition.durationInFrames-150)); const range=quality==="test"?{frameRange:[start,Math.min(start+149,composition.durationInFrames-1)]}:{}
 const concurrency=process.platform==='win32'?Math.min(4,require('node:os').availableParallelism()):null
 await renderMedia({...config,...range,composition,codec:'h264',audioCodec:'aac',pixelFormat:'yuv420p',outputLocation:path.resolve('data/exports/'+id+'.mp4'),scale:quality==='1080'?1:2/3,crf:19,concurrency,
 onProgress:({progress})=>{const n=Math.floor(progress*100);if(n>last){last=n;console.log(n)}}})
 if(inputProps.p.editStyle==='signature') {
   const [first,last]=range.frameRange||[0,composition.durationInFrames-1]
   await require('./export_notes.cjs')(inputProps.p,path.resolve('data/exports/'+id),first,last+1)
 }
})().catch(e=>{console.error(String(e).replaceAll(process.env.PARENTOLOGY_RENDER_URL||'http://127.0.0.1:','[media]/'));process.exit(1)})

