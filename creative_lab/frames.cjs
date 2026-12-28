// Capture the nine small review stills from the original recordings and selected public previews.
const {chromium}=require('playwright-core')
const {pathToFileURL}=require('node:url')
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
const suffix=process.argv.includes('--v3-local')?'-v3-local':process.argv.includes('--v3')?'-v3':process.argv.includes('--v2')?'-v2':''
const root=path.join(__dirname,'..','data','creative-storyboard'+suffix)
const file=pathToFileURL(path.join(root,'index.html')).href
const raw=fs.readFileSync(path.join(root,'index.html'),'utf8').split('id="data">')[1].split('</script>')[0]
const {frames,media,opener=[]}=JSON.parse(raw)
async function capture(browser,key,targets){
 const page=await browser.newPage({viewport:{width:360,height:640}})
 try{
   await page.route('https://**',r=>new URL(r.request().url()).hostname==='assets.mixkit.co'?r.continue():r.abort())
   await page.goto(pathToFileURL(path.join(root,'audit.json')).href)
   await page.setContent('<body style="margin:0;background:black"><video muted playsinline preload="auto" style="display:block;width:360px;height:640px;object-fit:cover"></video></body>')
   const url=new URL(media[key].preview,file)
   assert.ok((url.protocol==='file:'&&url.href.startsWith(new URL('../media/',file).href))||url.origin==='https://assets.mixkit.co')
   const v=page.locator('video')
   await v.evaluate((x,[s,p])=>{x.style.objectPosition=p+' center';x.src=s},[url.href,media[key].position||'50%'])
   await page.waitForFunction(()=>document.querySelector('video').readyState>=2||document.querySelector('video').error,null,{timeout:22000})
   const meta=await v.evaluate(x=>[x.videoWidth,x.videoHeight,x.duration,x.error?.message])
   assert.ok(!meta[3]&&meta[0]>0&&(key.startsWith('host:')||meta[0]*16===meta[1]*9),key+' · '+meta)
   for(const f of targets){
     assert.match(f.file,/^frames\/[a-f\d]{12}\.jpg$/)
     assert.ok(f.source_time<meta[2])
     await v.evaluate((x,t)=>{x.currentTime=t},f.source_time)
     await page.waitForFunction(t=>{const x=document.querySelector('video');return x.readyState>=2&&!x.seeking&&Math.abs(x.currentTime-t)<.05},f.source_time,{timeout:15000})
     await page.waitForTimeout(90)
     await v.screenshot({path:path.join(root,f.file),quality:93,type:'jpeg'})
     console.log(key,meta[0]+'x'+meta[1],f.source_time.toFixed(3),f.file)
   }
 }finally{await page.close()}
}
;(async()=>{
 const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',args:['--mute-audio']})
 try{
   fs.mkdirSync(path.join(root,'frames'),{recursive:true})
   const unique=new Map([...frames.flat(),...opener].map(f=>[f.file,f]))
   for(const f of unique.values()){
     assert.match(f.file,/^frames\/[a-f\d]{12}\.jpg$/)
     const source=path.join(root,'..',suffix.startsWith('-v3')?'creative-storyboard-v2':'creative-storyboard',f.file)
     const target=path.join(root,f.file)
     if(!fs.existsSync(target)&&fs.existsSync(source))fs.copyFileSync(source,target)
   }
   const wanted=[...unique.values()].filter(f=>process.argv.includes('--refresh')||!fs.existsSync(path.join(root,f.file)))
   const jobs=[...new Set(wanted.map(f=>f.media))].map(k=>capture(browser,k,wanted.filter(f=>k===f.media)))
   const failures=(await Promise.allSettled(jobs)).filter(x=>x.status==='rejected')
   for(const fail of failures)console.error(fail.reason)
   assert.equal(failures.length,0,'Missing keyframes. Original posters will be used for those scenes.')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
