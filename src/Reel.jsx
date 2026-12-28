import React from 'react'
import {AbsoluteFill, Sequence, OffthreadVideo, Img, useCurrentFrame, interpolate} from 'remotion'
import '@fontsource-variable/manrope'
import '@fontsource/noto-sans-devanagari/800.css'

export const fps=30
export function layout(p){
 let end=0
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
 for(const w of words(t)){
  if(row.length && (row.map(k=>k.word).join(' ').length+w.word.length>29 || row.length>=n)){rows.push(row);row=[]}
  row.push(w)
  if(/[.?!।]$/.test(w.word)){rows.push(row);row=[]}
 }
 if(row.length)rows.push(row)
 return rows
}
const cover={width:'100%',height:'100%',objectFit:'cover'}
function Cut({cut,url,speed}){
 const f=useCurrentFrame(),zoom=1+0.07*f*speed/(fps*cut.duration)
 if(cut.kind==='text')return <div style={{background:'#fff9ed',padding:'34px 48px',lineHeight:1.25,fontSize:61,fontWeight:800,color:'#211e1a',margin:'170px 65px 0',borderLeft:'16px solid #fa623f',borderRadius:25,transform:'translateY('+interpolate(f,[0,7],[26,0],{extrapolateRight:'clamp'})+'px)',overflowWrap:'anywhere'}}>{cut.text}</div>
 return cut.kind==='image'? <Img style={{...cover,transform:'scale('+zoom+')'}} src={url+cut.file}/>:
 <OffthreadVideo src={url+cut.file} muted pauseWhenBuffering style={cover} playbackRate={speed}/>
}
function Speaker({t,url,p}){
 const f=useCurrentFrame(),s=f*t.speed/fps
 const line=phrases(t,p.style==='Punchy'?3:5).filter(row=>row[0].start<=s+0.025).at(-1)
 const active=line?.filter(w=>w.start<=s+0.025).at(-1)
 const zoom=1.012*(t.zoom||1)*(p.motion && Math.floor(s/3.8)%2?1.085:1)
 const style={...cover,objectPosition:t.speaker==='Vimal'?'53% center':'48% center',transformOrigin:'50% 30%', transform:'scale('+zoom+')'}
 return <AbsoluteFill style={{background:'#191919',overflow:'hidden',fontFamily:'Manrope Variable,Noto Sans Devanagari,sans-serif'}}>
 {t.file?<OffthreadVideo pauseWhenBuffering src={url+t.file} playbackRate={t.speed} style={style}/>:<><Img src={url+t.speaker[0]+'1.thumb.jpg'} style={style}/><div style={{position:'absolute',top:70,left:66,padding:'18px 32px',borderRadius:65,color:'white',fontSize:39,background:'#171717ca'}}>Storyboard · {t.speaker}</div></>}
 {t.cuts.map(c=><Sequence key={c.id} from={Math.round(c.at*fps/t.speed)} durationInFrames={Math.max(1,Math.round(c.duration*fps/t.speed))}><Cut cut={c} url={url} speed={t.speed}/></Sequence>)}
 {p.style!=='Off' && line && <AbsoluteFill style={{background:'linear-gradient(transparent 54%,#0c070557 83%,#00000035)'}}>
 <div style={{position:'absolute',left:58,right:58,top:'72%',textAlign:'center',fontSize:p.style==='Punchy'?88:71,fontWeight:800,lineHeight:1.22,letterSpacing:'-2px',textShadow:'0 4px 14px #0009',color:'white',transform:'translateY(-50%)',overflowWrap:'anywhere'}}>
 {line.map((w,i)=><React.Fragment key={i}><span style={{color:w===active&&p.style!=='Clean'?p.accent:'white',WebkitTextStroke:'2px #141312b5',paintOrder:'stroke fill'}}>{w.word}</span>{' '}</React.Fragment>)}
 </div></AbsoluteFill>}
 </AbsoluteFill>
}
export function Reel({p,url}){
 return <AbsoluteFill>{layout(p).map(t=><Sequence from={t.from} durationInFrames={t.frames} key={t.id} premountFor={15}><Speaker t={t} p={p} url={url}/></Sequence>)}</AbsoluteFill>
}

