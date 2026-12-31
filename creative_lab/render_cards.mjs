// Render silent vertical inserts with the local HyperFrames runtime.
// No HTTP server, profile, provider credentials or model-supplied HTML.
import {createRequire} from 'node:module'
import {readFileSync,existsSync} from 'node:fs'
import {resolve} from 'node:path'
import {spawn} from 'node:child_process'
import {once} from 'node:events'
import {chromium} from 'playwright-core'
import {compose} from './cards.mjs'

const require=createRequire(import.meta.url)
const font=name=>'data:font/woff2;base64,'+readFileSync(require.resolve(name)).toString('base64')
const latin=font('@fontsource-variable/dm-sans/files/dm-sans-latin-wght-normal.woff2')
const hindi=font('@fontsource/noto-sans-devanagari/files/noto-sans-devanagari-devanagari-700-normal.woff2')
const runtime=require.resolve('@hyperframes/core/runtime')
const browserPath=[process.env.CHROME_PATH,'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe','/usr/bin/chromium'].find(p=>p&&existsSync(p))
const ff=process.platform==='win32'?resolve('node_modules/ffmpeg-static/ffmpeg.exe'):'ffmpeg'
const scene=JSON.parse(readFileSync(0,'utf8'))
const {frames}=scene
const name=process.argv[2]
if(!browserPath||!/^hf-[a-f0-9]{16}\.mp4$/.test(name)||!Number.isInteger(frames)||frames<45||frames>205||
  typeof scene.text!=='string'||scene.text.length>80)throw Error('Invalid card or missing browser')

async function draw(browser){
  const page=await browser.newPage({viewport:{width:1080,height:1920},serviceWorkers:'block',offline:true})
  await page.route('**/*',route=>route.abort())
  let fault
  page.on('pageerror',e=>{fault=e})
  await page.setContent(`<!doctype html><html><head><style>
    @font-face{font-family:Story;src:url(${latin});font-weight:100 1000}
    @font-face{font-family:Hindi;src:url(${hindi});font-weight:900}
    body{margin:0;background:#102632}
    main{position:relative;width:1080px;height:1920px;overflow:hidden;
      background:radial-gradient(circle at 50% 36%,#145151 0%,#0b3138 41%,#0c1c2a 75%)}
    main:after{content:'';position:absolute;inset:0;
      background:radial-gradient(#ffe6aa0c 1.9px,transparent 2px) 0 0 / 13px 13px}
    </style></head><body><main data-composition-id="story" data-width="1080" data-height="1920"
      data-start="0" data-duration="${frames/30}"></main></body></html>`)
  await page.addScriptTag({path:require.resolve('gsap/dist/gsap.min.js')})
  await page.evaluate(()=>Promise.all([document.fonts.load('900 90px Story'),document.fonts.load('900 90px Hindi')]).then(()=>true))
  await page.evaluate(compose,scene)
  await page.addScriptTag({path:runtime})
  await page.waitForFunction(()=>window.__playerReady && typeof window.__player?.renderSeek==='function',null,{timeout:5000})
  const cdp=await page.context().newCDPSession(page)
  const child=spawn(ff,['-nostdin','-v','error','-n','-f','image2pipe','-framerate','30','-c:v','mjpeg','-i','pipe:0',
    '-an','-c:v','libx264','-pix_fmt','yuv420p','-threads','2','-preset','veryfast','-crf','15','-movflags','+faststart',
    resolve('data/media',name)],{stdio:['pipe','ignore','inherit'],windowsHide:true})
  const done=once(child,'exit')
  child.stdin.on('error',e=>{fault=e})
  try{
    for(let n=0;n<frames;n++){
      await page.evaluate(async n=>{
        await window.__player.renderSeek(n/30)
        if(Math.abs(window.__player.getTime()-n/30)>.018||Math.abs(window.__timelines.story.time()-n/30)>.018)
          throw Error('Motion clock drift')
      },n)
      if(fault)throw fault
      const {data}=await cdp.send('Page.captureScreenshot',{format:'jpeg',quality:96,optimizeForSpeed:true})
      if(!child.stdin.write(Buffer.from(data,'base64')))await once(child.stdin,'drain')
    }
    child.stdin.end()
    if((await done)[0]!==0)throw Error('Video encoder failed')
  }finally{if(child.exitCode===null)child.kill()}
}

const browser=await chromium.launch({executablePath:browserPath,headless:true})
try{await draw(browser)}finally{await browser.close()}
