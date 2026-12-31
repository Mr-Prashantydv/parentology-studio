/** Sequential local video compositor. Frame timing and camera geometry are shared with the player. */
import {spawn} from 'node:child_process'
import {once} from 'node:events'
import {readFileSync,mkdtempSync,writeFileSync,rmSync} from 'node:fs'
import {resolve,join} from 'node:path'
import {createCanvas,loadImage} from '@napi-rs/canvas'
import {hostCamera,framing,clamp} from './src/signature/plan.mjs'
import {makePainter} from './src/signature/draw.mjs'
import notes from './export_notes.cjs'
import {withVideoHook,introFrames} from './src/signature/videoHook.mjs'
import {paintNarration} from './src/signature/narration.mjs'

const [id,quality,frame,second,split]=process.argv.slice(2)
if(!/^[0-9a-f]{16}$/.test(id)||!['1080','720','test'].includes(quality))throw Error('Invalid job')
const p=JSON.parse(readFileSync('data/jobs/'+id+'.json','utf8'))
const ff=process.platform==='win32'?resolve('node_modules/ffmpeg-static/ffmpeg.exe'):'ffmpeg'
const dest=resolve('data/exports/'+id)
const fps=30, w=quality==='1080'?1080:720,h=w*16/9
let total=0,percent=0
const turns=withVideoHook(p).turns.map((t,index)=>{
  const from=total,frames=Math.max(1,Math.round(t.duration*fps/t.speed))
  total+=frames
  return {...t,index:index-(introFrames(p)?1:0),from,frames,end:total}
})
let start=quality==='test'?Math.min(Math.max(0,Number(frame)),Math.max(0,total-150)):0
let stop=quality==='test'?Math.min(start+150,total):total
const canvas=createCanvas(w,h),ctx=canvas.getContext('2d')
ctx.scale(w/1080,w/1080)
ctx.imageSmoothingEnabled=true
ctx.imageSmoothingQuality='high'
const paint=makePainter(ctx,p)
function spawnFF(args,read){
  const child=spawn(ff,['-nostdin','-y','-v','error','-filter_threads','1',...args],{
    stdio:read?['ignore','pipe','inherit']:['pipe','ignore','inherit'],windowsHide:true})
  child.done=once(child,'exit')
  child.stdin?.on('error',e=>{console.error(e.message)})
  return child
}

// Decode one uninterrupted take at a time. Short bounded buffers avoid a
// browser process and decode cache per active layer.
async function* jpegs(source){
  let parts=[],previous=false
  for await(const chunk of source){
    let pos=0
    while(pos<chunk.length){
      const cross=pos===0&&previous&&chunk[0]===0xd9
      const next=cross?-1:chunk.indexOf(EOI,pos)
      if(!cross&&next<0){
        parts.push(chunk.subarray(pos))
        previous=chunk.at(-1)===255
        break
      }
      parts.push(chunk.subarray(pos,next+2))
      yield Buffer.concat(parts)
      parts=[];previous=false;pos=next+2
    }
  }
}
const EOI=Buffer.from([255,217])
async function sequence(out,t,cut,first,last,lead=false){
  const a=Math.max(first,start),b=Math.min(last,stop)
  if(a>=b)return
  if(p.narrationOnly&&(!cut||cut.kind==='image')){
    let image
    if(cut){
      if(!/^[\w-]+\.(?:webp|png|jpg|jpeg)$/.test(cut.file))throw Error('Invalid image')
      image=await loadImage(resolve('data/media',cut.file))
    }
    for(let n=a;n<b;n++){
      const s=(n-t.from)*t.speed/fps
      paintNarration(ctx,t,s,p.motion)
      if(image){
        const zoom=(cut.zoom||1)+(p.motion ? .093*clamp((n-first)*t.speed/(fps*cut.duration)):0)
        const pos=framing({...cut,width:image.width,height:image.height},zoom)
        ctx.drawImage(image,pos.left,pos.top,pos.width,pos.height)
      }
      await writeFrame(out,t,s,n+1)
    }
    return
  }
  const media=cut||t
  if(!/^[\w-]+\.(mp4|webm)$/.test(media.file))throw Error('Missing local video')
  const rate=cut?cut.rate||1:t.speed
  if(!Number.isFinite(rate)||(cut?.card?(rate<.25||rate>4):(rate<.5||rate>2)))throw Error('Invalid video rate')
  const seek=cut?(cut.inPoint||0)+(a-first)*rate/fps:(a-t.from)*rate/fps
  const filter=['setpts=(PTS-STARTPTS)/'+rate,'fps=30:round=near','tpad=stop_mode=clone:stop_duration=0.16',
    cut?'eq=contrast=1.045:saturation=1.035:brightness=0.003':'eq=contrast=1.035:saturation=1.07:brightness=0.012',
    'scale=min(1920\\,iw):min(1920\\,ih):force_original_aspect_ratio=decrease:force_divisible_by=2','setsar=1']
  const decoder=spawnFF(['-ss',String(seek),'-threads','2','-i',resolve('data/media',media.file),'-map','0:v:0','-an',
      '-vf',filter.join(','),'-frames:v',String(b-a),'-c:v','mjpeg','-q:v','2','-threads','2','-f','image2pipe','-'],true)
  let n=a
  try{
    for await(const data of jpegs(decoder.stdout)){
      const pic=await loadImage(data)
      const s=(n-t.from)*t.speed/fps
      const asset=media.width&&media.height?media:{...media,width:pic.width,height:pic.height}
      const pos=cut?framing(asset,(cut.zoom||1)+(p.motion&&!lead&&!cut.videoHook&&!cut.card ? .038*clamp((n-first)*t.speed/(fps*cut.duration)):0)):
        hostCamera(asset,s,p.motion)
      ctx.drawImage(pic,pos.left,pos.top,pos.width,pos.height)
      await writeFrame(out,t,s,++n)
    }
    if((await decoder.done)[0]!==0||n!==b)throw Error('Unexpected frame count '+n+' wanted '+b)
  }finally{if(decoder.exitCode===null)decoder.kill()}
}
async function writeFrame(out,t,s,n){
  if(!t.videoIntro)paint(t,s,total)
  if(out.stdin.destroyed)throw Error('Encoder stopped')
  if(!out.stdin.write(canvas.data()))await once(out.stdin,'drain')
  const progress=Math.floor(100*(second?n/total:(n-start)/(stop-start)))
  if(progress>percent){percent=progress;console.log(progress)}
}
async function encode(path,lead){
  const output=spawnFF(['-f','rawvideo','-pix_fmt','rgba','-s',w+'x'+h,'-framerate','30','-i','pipe:0','-an',
    '-c:v','libx264','-threads','3','-preset','veryfast','-crf','17','-pix_fmt','yuv420p',
    ...(second?['-bf','0']:[]),'-movflags','+faststart',path],false)
  try{
    if(lead)await sequence(output,turns[0],lead,0,stop,true)
    else for(const t of turns){
      let cursor=t.from
      const at=s=>t.from+Math.round(s*fps/t.speed)
      for(const c of [...t.cuts].sort((a,b)=>a.at-b.at)){
        const first=at(c.at),last=Math.min(t.end,at(c.at+c.duration))
        if(first<cursor||last<first)throw Error('Overlapping cuts')
        await sequence(output,t,null,cursor,first)
        await sequence(output,t,c,first,last)
        cursor=last
      }
      await sequence(output,t,null,cursor,t.end)
    }
    output.stdin.end()
    if((await output.done)[0]!==0)throw Error('Video encoder failed')
  }finally{if(output.exitCode===null)output.kill()}
}
async function main(){
  if(!second){
    await encode(dest+'.mp4')
    return notes(p,dest,start,stop)
  }
  const boundary=Number(split)
  if(!/^[0-9a-f]{16}$/.test(second)||second===id||quality!=='1080'||!Number.isInteger(boundary)||
     boundary<1||boundary>=turns[0].frames)throw Error('Invalid opening comparison')
  const alternate=JSON.parse(readFileSync('data/jobs/'+second+'.json','utf8'))
  const temp=mkdtempSync(resolve('data/jobs/openings-'))
  try{
    // Encode the body once. Joining two independent H.264 segments avoids
    // rate-control and reference-frame differences after the switch.
    stop=boundary
    await encode(join(temp,'host.mp4'))
    await encode(join(temp,'child.mp4'),alternate.turns[0].cuts[0])
    start=boundary;stop=total
    await encode(join(temp,'body.mp4'))
    for(const [name,project,key] of [['host',p,id],['child',alternate,second]]){
      const file=join(temp,name+'.txt'),base=resolve('data/exports/'+key)
      writeFileSync(file,"file '"+name+".mp4'\nfile 'body.mp4'\n")
      const job=spawnFF(['-f','concat','-safe','1','-i',file,'-c','copy','-movflags','+faststart',base+'.mp4'],true)
      if((await job.done)[0]!==0)throw Error('Could not assemble the opening comparison')
      await notes(project,base,0,total)
    }
  }finally{rmSync(temp,{recursive:true,force:true})}
}
main().catch(e=>{console.error(e);process.exitCode=1})
