import React,{useLayoutEffect,useMemo,useRef,useState} from 'react'
import {AbsoluteFill,useDelayRender} from 'remotion'
import {captionGroups,clamp,ease,openingFrame} from './plan.mjs'
import {bandHeight,hookLayout,paintHook} from './hook.mjs'
import {Marks,ink} from './Marks'
import './fonts.css'

const faces={
  anton:{family:'ReelDisplay',weight:400,style:'normal'},
  serif:{family:'ReelStory',weight:900,style:'italic'},
  sans:{family:'ReelSans',weight:800,style:'normal'}
}
const font=(face,size)=>face.style+' '+face.weight+' '+size+'px '+face.family+', "Noto Sans Devanagari", sans-serif'

// Wait for the local fonts before measuring lines. Browser and headless
// renderer must agree on widths, especially when Hindi and English mix.
function useMetrics(){
  const {delayRender,continueRender,cancelRender}=useDelayRender()
  const [metrics,setMetrics]=useState(null)
  useLayoutEffect(()=>{
    if(metrics)return
    const handle=delayRender('Loading local caption fonts')
    let active=true
    Promise.all([
      ...Object.values(faces).map(face=>document.fonts.load(font(face,80),'Parentology')),
      document.fonts.load('800 80px "Noto Sans Devanagari"','बच्चे')
    ]).then(()=>{
      if(active)setMetrics(document.createElement('canvas').getContext('2d'))
    }).catch(err=>{if(active)cancelRender(err)})
    return ()=>{active=false;continueRender(handle)}
  },[metrics,delayRender,continueRender,cancelRender])
  return metrics
}

function Hook({quote,frame,motion}){
  const metrics=useMetrics()
  const canvas=useRef(null)
  const layout=useMemo(()=>metrics&&hookLayout(metrics,quote),[metrics,quote])
  useLayoutEffect(()=>{
    if(!layout)return
    const ctx=canvas.current.getContext('2d')
    ctx.clearRect(0,0,1080,bandHeight)
    paintHook(ctx,layout,frame,motion)
  },[layout,frame,motion])
  return <canvas ref={canvas} width={1080} height={bandHeight} aria-label={quote}
      style={{position:'absolute',top:0,left:0,width:1080,height:bandHeight,pointerEvents:'none'}}/>
}

function Scratch({color,elapsed}){
  return <svg viewBox="0 0 320 24" preserveAspectRatio="none"
    style={{position:'absolute',left:'1%',bottom:'-10px',width:'98%',height:22,overflow:'visible'}}>
    <path d="M1 10 Q127 0 319 7 Q164 6 96 17" fill="none" stroke={color} strokeWidth="6.5"
      strokeLinejoin="round" strokeLinecap="round" pathLength="1" strokeDasharray="1" strokeDashoffset={1-ease(elapsed/.16)}/>
  </svg>
}

function Caption({group,p,t,s,color,top}){
  const ctx=useMetrics()
  if(!ctx||!group)return null
  const clean=p.style==='Clean',single=group.rows.length===1
  return <div style={{position:'absolute',top,left:78,right:122,transform:'translateY(-50%)',
      textAlign:'center',color:ink,textShadow:'0 5px 16px #090514c7, 0 1px 5px #09051494'}}>
    {group.rows.map((row,j)=>{
      const big=group.hero&&row.includes(group.focus)
      const family=big?(p.font||(group.italic?'serif':'anton')):'sans'
      const face=faces[family]||faces.sans
      const text=row.map(w=>family==='anton'?w.word.toUpperCase():w.word)
      ctx.font=font(face,100)
      const width=ctx.measureText(text.join(' ')).width
      const size=Math.min(big?(p.style==='Punchy'?139:125):single?93:78,82000/Math.max(1,width))
      const entry=p.motion ? ease(((s-group.start)/t.speed+.055-j*.026)/.18) : 1
      const angle=big ? -1.3*entry : 0
      return <div key={j} style={{fontFamily:face.family+', "Noto Sans Devanagari", sans-serif',fontSize:size,
          fontStyle:face.style,fontWeight:face.weight,lineHeight:1.23,whiteSpace:'nowrap',marginTop:j?9:0,
          transform:'translateY('+(1-entry)*27+'px) scale('+(.965+.035*entry)+') rotate('+angle+'deg)'}}>
        {row.map((w,i)=>{
          const emphasis=!clean&&group.highlights.includes(w)
          const elapsed=(s-w.start)/t.speed
          const pop=p.motion ? Math.sin(Math.PI*clamp((elapsed+.03)/.21)) : 0
          return <React.Fragment key={i}>{i>0?' ':''}
            <span style={{display:'inline-block',position:'relative',color:emphasis?color:ink,
                transform:'translateY('+(-4.8*pop)+'px) scale('+(1+.025*pop)+')'}}>
              {text[i]}
              {emphasis&&(big||single)&&p.motion&&elapsed>0&&<Scratch color={color} elapsed={elapsed}/>}
            </span>
          </React.Fragment>
        })}
      </div>
    })}
  </div>
}

function colorAt(p,t,group,s,frames){
  const hue=p.palette||['#ff5b5d','#69e2f5','#ffcf57']
  const part=(t.from+30*(group?.start??s)/t.speed)/Math.max(1,frames)
  if(!p.palette&&p.accent&&p.accent!=='#ffcb50')return p.accent
  if(part<.15)return hue[0]
  if(part>.79)return hue[2]
  if(group?.italic||part>.4&&part<.62)return hue[0]
  return hue[1]
}

export function Overlay({t,p,s,words,frames}){
  const groups=useMemo(()=>captionGroups(t,words,p.style),[t,words,p.style])
  const group=groups.findLast(row=>row.start<=s+t.speed/60)
  const captionY=Math.min(.75,Math.max(.59,p.captionY??.716))
  const color=colorAt(p,t,group,s,frames)
  const frame=openingFrame(p,t,s)
  return <>
    {p.style!=='Off'&&<AbsoluteFill style={{background:'linear-gradient(180deg,transparent '+(captionY*100-28)+'%,#08071327 '+(captionY*100-17)+'%,#0c071986 '+(captionY*100-6)+'%,#0c0917b9 '+(captionY*100+5)+'%,#0c0b155c 100%)'}}/>}
    {frame!==null?<Hook quote={p.openingHook} frame={frame} motion={p.motion}/>:
      p.motion&&<Marks t={t} s={s} color={color} captionY={captionY}/>}
    {p.style!=='Off'&&<Caption group={group} p={p} t={t} s={s} color={color} top={captionY*1920}/>}
  </>
}
