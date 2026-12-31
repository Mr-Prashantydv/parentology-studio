import React from 'react'
import {portraitFile} from './studioPortrait'
import {Motion,Matte,Captions} from './Motion'
import {Overlay} from './signature/Overlay'
import {clamp,framing as crop,hostCamera} from './signature/plan.mjs'
import {AbsoluteFill, Sequence, OffthreadVideo, Img, Audio, useCurrentFrame, interpolate} from 'remotion'
import {paintNarration} from './signature/narration.mjs'
import {introFrames,withCover} from './signature/videoHook.mjs'
import '@fontsource-variable/manrope'
import '@fontsource/noto-sans-devanagari/800.css'

export const fps=30
export function layout(p){
 let end=introFrames(p)
 return p.turns.map((turn,index)=>{
   const from=end, frames=Math.max(1,Math.round(fps*turn.duration/turn.speed))
   end+=frames
   return {...turn,from,frames,end,index}
 })
}
export const length=p=>layout(p).at(-1).end
export function words(turn){
 if(turn.words?.length)return turn.words
 const tokens=turn.text.trim().split(/\s+/)
 let t=0,total=tokens.reduce((a,b)=>a+b.length+3,0)
 return tokens.map(word=>{let start=t;t+=(word.length+3)*turn.duration/total;return {word,start,end:t}})
}
export function phrases(t,n=4){
 const rows=[]
 let row=[]
 const speech=words(t)
 for(const [index,w] of speech.entries()){
  if(t.graphics&&row.length>=2&&/^(when|because|if|while|but)$/i.test(w.word)&&speech.length-index>=3){
   rows.push(row);row=[]
  }
  if(row.length && (row.map(k=>k.word).join(' ').length+w.word.length>29 || row.length>=n)){rows.push(row);row=[]}
  row.push(w)
  if(/[.?!।]["”’']?$/.test(w.word)){rows.push(row);row=[]}
 }
 if(row.length)rows.push(row)
 if(t.graphics){
  // Avoid flashing one word on its own at the end of a sentence.
  for(let i=rows.length-1;i>0;i--){
   const before=rows[i-1],after=rows[i]
   if(/[.?!।]["”’']?$/.test(before.at(-1).word))continue
   if(after.length===1&&[...before,...after].map(w=>w.word).join(' ').length<=26){
    before.push(...after);rows.splice(i,1)
   }else if(after.length<3&&before.length>=4){
    after.unshift(before.pop())
   }
  }
 }
 return rows
}
const cover={width:'100%',height:'100%',objectFit:'cover'}
// Fit brief gaps at the ends of planned cutaways without cutting speech, looping
// footage or changing the trim stored by the editor. Manual edits keep their timing.
export function playbackCuts(t){
 if(!t.voiceOnly)return t.cuts
 return t.cuts.map((c,i)=>{
  if(!c.planned||c.kind!=='video')return c
  const span=(t.cuts[i+1]?.at??t.duration)-c.at
  const gap=span-c.duration
  if(gap<=0||gap>Math.min(.42*t.speed,.18*c.duration))return c
  return {...c,duration:span,fit:c.duration/span}
 })
}
function Cut({cut,url,speed,framing,trim,signature,motion,narration}){
 const f=useCurrentFrame(),zoom=framing+0.056*f*speed/(fps*cut.duration)
 if(cut.kind==='text')return <div style={{background:'#fff9ed',padding:'34px 48px',lineHeight:1.25,fontSize:61,fontWeight:800,color:'#211e1a',margin:'170px 65px 0',borderLeft:'16px solid #fa623f',borderRadius:25,transform:'translateY('+interpolate(f,[0,7],[26,0],{extrapolateRight:'clamp'})+'px)',overflowWrap:'anywhere'}}>{cut.text}</div>
 if(signature){
   const progress=clamp(f*speed/(fps*cut.duration))
   const push=motion&&!cut.videoHook&&!cut.card?(cut.kind==='image' ? .093 : .038)*progress:0
   const style={...crop(cut,(cut.zoom||1)+push),filter:'contrast(1.045) saturate(1.035)'}
   if(cut.kind==='image')return <Img style={style} src={url+cut.file}/>
   const start=Math.max(0,Math.round((cut.inPoint||0)*fps))
   // While the preview seeks to the trim, keep the same subject on screen.
   // A transparent video layer would briefly expose the unrelated gap art.
   return <>
     {narration&&<AbsoluteFill aria-hidden="true" style={{backgroundColor:'#162e32'}}>
       {cut.thumb&&<img src={url+cut.thumb} alt="" style={style}/>}
     </AbsoluteFill>}
     <OffthreadVideo muted pauseWhenBuffering trimBefore={start} src={url+cut.file} style={style} playbackRate={(cut.rate||1)*(cut.fit||1)}/>
   </>
 }
 return cut.kind==='image'? <Img style={{...cover,transform:'scale('+zoom+')'}} src={url+cut.file}/>:
 <OffthreadVideo src={url+cut.file} muted trimBefore={trim} pauseWhenBuffering style={{...cover,transform:cut.planned?'scale('+zoom+')':'none'}} playbackRate={speed*(cut.fit||1)}/>
}
function closingTrim(t,p,c){
 if(!c.planned||!t.voiceOnly||t.index!==p.turns.length-1||c.at!==0)return 0
 const choice=p.storyboard?.choices?.[t.index]
 if(choice?.graphic!=='heart')return 0
 const source=p.research?.media?.find(v=>v.id===choice.assetId&&v.title===c.title)
 if(!source)return 0
 return Math.floor(fps*Math.min(2.5,Math.max(0,source.duration-c.duration-.08)))
}
export function NarrationArt({t,s,motion=true}){
 const canvas=React.useRef(null)
 React.useLayoutEffect(()=>{paintNarration(canvas.current.getContext('2d'),t,s,motion)},[t,s,motion])
 return <canvas ref={canvas} width={1080} height={1920} style={{width:'100%',height:'100%',position:'absolute',inset:0}}/>
}
function Speaker({t,url,p,frames}){
 const f=useCurrentFrame(),s=f*t.speed/fps
 const signature=p.editStyle==='signature'
 const tokens=React.useMemo(()=>signature?words(t):null,[signature,t])
 const line=signature?null:phrases(t,p.style==='Punchy'?3:t.graphics?4:5).filter(row=>row[0].start<=s+0.025).at(-1)
 const active=line?.filter(w=>w.start<=s+0.025).at(-1)
 const zoom=1.012*(t.zoom||1)*(p.motion && Math.floor(s/3.8)%2?1.085:1)
 const style=signature&&!p.narrationOnly&&t.file?{...hostCamera(t,s,p.motion),filter:'contrast(1.035) saturate(1.07) brightness(1.015)'}:
   {...cover,objectPosition:t.speaker==='Vimal'?'53% center':'48% center',transformOrigin:'50% 30%', transform:'scale('+zoom+')'}
 return <AbsoluteFill style={{background:'#191919',overflow:'hidden',fontFamily:'Manrope Variable,Noto Sans Devanagari,sans-serif'}}>
 {p.narrationOnly?<><NarrationArt t={t} s={s} motion={p.motion}/>{t.file&&<Audio src={url+t.file} playbackRate={t.speed}/>}</>:t.file?<OffthreadVideo pauseWhenBuffering src={url+t.file} playbackRate={t.speed} style={style}/>:<><Img src={url+portraitFile(p.studioLook,t.speaker)} style={style}/><div style={{position:'absolute',top:70,left:66,padding:'18px 32px',borderRadius:65,color:'white',fontSize:39,background:'#171717ca'}}>Storyboard · {t.speaker}</div></>}
 {t.voiceOnly&&!p.narrationOnly&&<Matte t={t} s={s}/>}
 {(p.narrationOnly?t.cuts:playbackCuts(t)).map(c=><Sequence key={c.id} from={Math.round(c.at*fps/t.speed)} durationInFrames={Math.max(1,Math.round((c.at+c.duration)*fps/t.speed)-Math.round(c.at*fps/t.speed))} premountFor={signature?10:0}>
 <Cut cut={c} url={url} speed={t.speed} trim={closingTrim(t,p,c)} framing={t.voiceOnly&&!p.narrationOnly&&c.planned?t.zoom||1:1} signature={signature} motion={p.motion} narration={p.narrationOnly}/>
 </Sequence>)}
 {signature&&<Overlay t={t} p={p} s={s} words={tokens} frames={frames}/>}
 {!signature&&t.graphics&&<Captions f={f} t={t} p={p} s={s} line={line} active={active}/>}
 {!signature&&p.motion&&t.graphics&&<Motion t={t} s={s}/>}
 {!t.graphics&&p.style!=='Off' && line && <AbsoluteFill style={{background:'linear-gradient(transparent 54%,#0c070557 83%,#00000035)'}}>
 <div style={{position:'absolute',left:58,right:58,top:'72%',textAlign:'center',fontSize:p.style==='Punchy'?88:71,fontWeight:800,lineHeight:1.22,letterSpacing:'-2px',textShadow:'0 4px 14px #0009',color:'white',transform:'translateY(-50%)',overflowWrap:'anywhere'}}>
 {line.map((w,i)=><React.Fragment key={i}><span style={{color:w===active&&p.style!=='Clean'?p.accent:'white',WebkitTextStroke:'2px #141312b5',paintOrder:'stroke fill'}}>{w.word}</span>{' '}</React.Fragment>)}
 </div></AbsoluteFill>}
 </AbsoluteFill>
}
export function Reel({p,url}){
 const turns=React.useMemo(()=>layout(withCover(p)),[p.turns,p.videoHook])
 return <AbsoluteFill>
 {introFrames(p)>0&&<Sequence from={0} durationInFrames={introFrames(p)}><OffthreadVideo pauseWhenBuffering src={url+p.videoHook.file} style={cover}/></Sequence>}
 {turns.map(t=><Sequence from={t.from} durationInFrames={t.frames} key={t.id} premountFor={15}><Speaker t={t} p={p} url={url} frames={turns.at(-1).end}/></Sequence>)}</AbsoluteFill>
}

