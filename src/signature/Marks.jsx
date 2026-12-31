import React from 'react'
import {clamp,ease,markPosition} from './plan.mjs'

export const ink='#fff8ed'
const star='M0 -46 Q5 -4 39 0 Q4 4 0 46 Q-3 4 -41 0 Q-3 -4 0 -46'
const trace=f=>({pathLength:1,strokeDasharray:1,strokeDashoffset:1-clamp(f)})

function Symbol({kind,t,color}){
 const f=ease(t/.43),paint=trace(f)
 switch(kind){
  case 'part1':case 'part2': return <>
    <rect x="-93" y="-44" width="186" height="88" rx="44" fill="#102632" strokeWidth="3"/>
    {[1,2].map(n=><g key={n} transform={'translate('+(n===1?-40:40)+' 0)'}>
      <circle r="34" fill={kind==='part'+n?'#ffcd5e':'#102632'} stroke="none"/>
      <text y="15" textAnchor="middle" fontFamily="ReelSans" fontWeight="800" fontSize="44" fill={kind==='part'+n?'#102632':ink} stroke="none">{n}</text>
    </g>)}
  </>
  case 'kite': return <>
    <path d="M-424 42 C-227 89 -256 -64 -137 -3 C-88 24 -198 42 -142 4 Q-90 -39 0 2" strokeWidth="3.2"/>
    <g transform={'translate(0 '+Math.sin(t*4)*8+') rotate('+(14+10*Math.cos(t*4))+')'}>
      <path d="M-2 -80 L63 -11 L0 63 L-61 -11Z" fill="#f83547" strokeWidth="3"/>
      <path d="M-2 -78 L0 63 L-60 -11Z" fill="#ff6055" stroke="none"/>
      <path d="M-2 -78 L0 62 M-58 -10 Q-7 -67 60 -11" strokeWidth="2.5"/>
      <path d="M-22 37 L20 37 L0 61Z" fill="#ffcc57" stroke="none"/>
      <path d={star} fill={ink} transform="translate(0 -12) scale(.45)"/>
    </g>
    <path d={star} transform="translate(100 -38) scale(.35)" stroke="none" fill="#ffcf57"/>
    <path d={star} transform="translate(-80 -51) scale(.22)" fill={ink}/>
  </>
  case 'question': return <g transform="rotate(13)">
    <path d="M-41 -36 Q-38 -90 3 -89 C50 -86 60 -34 13 -14 Q-4 -6 -7 19" strokeWidth="12" stroke={color} {...paint}/>
    <circle cx="-9" cy="47" r={9*ease((t-.14)/.17)} fill={ink} stroke="none"/>
    {[0,1,2].map(i=><path key={i} strokeWidth="4" d={'M'+(44+i*4)+' '+(-63+i*20)+'L'+(53+24*f)+' '+(-91+34*i)}/>)}
  </g>
  case 'clock': return <>
    <circle r={53} {...paint}/><circle r="5" stroke={color} fill={color}/>
    <path d="M0 0 V-28" stroke={color} transform="rotate(-37)"/>
    <path d="M0 0 V-41" transform={'rotate('+t*295+')'}/>
    {[0,1,2].map(i=><path key={i} d={'M'+(-117+12*i)+' '+(i*14-18)+'H-69'} stroke={color} strokeWidth="3.5" {...paint}/>)}
  </>
  case 'people': return <>
    {[-1,1,0].map(i=><g key={i} transform={'translate('+i*58+' '+(i?0:18)+') scale('+(i?1:.67)+')'} stroke={i?ink:color}>
      <circle cy="-33" r="15" {...paint}/>
      <path d="M-28 31 Q-32 -7 0 -7 Q28 -8 28 31" {...paint}/>
    </g>)}
    <path d="M-106 40 Q-31 60 99 36" strokeWidth="3" stroke={color} {...paint}/>
    <path d={star} fill={color} stroke="none" transform="translate(94 -53) scale(.29)"/>
  </>
  case 'broken':
  case 'heart': return <g transform={'scale('+(kind==='heart'?1+.1*Math.sin(t*7):1)+')'}>
    <path d="M-3 41 C-130 -33 -41 -84 0 -44 C43 -91 117 -23 -3 41Z" strokeWidth="6" {...paint}/>
    {kind==='broken'?<path d="M-3 -41 L13 -16 L-12 0 L5 13 L-10 46" strokeWidth="6" stroke={color} {...trace(ease((t-.27)/.22))}/>:
     <g fill={color} stroke="none"><path d={star} transform="translate(64 -46) scale(.47)"/><path d={star} transform="translate(-76 -9) scale(.31)"/></g>}
  </g>
  case 'book': return <>
    <path d="M-64 -37 Q-15 -41 0 -19 Q22 -40 63 -37 L63 27 Q31 19 0 38 Q-28 21 -64 28Z M0 -17 L0 34" {...paint}/>
    <path d="M-45 -15 L-22 -12 M-45 0 L-22 2" stroke={color} strokeWidth="4" {...trace(ease((t-.21)/.36))}/>
  </>
  case 'check': return [-1,0,1].map(i=><g key={i} transform={'translate('+i*64+' 0)'}>
    <rect x="-22" y="-25" width="46" height="49" rx="6" strokeWidth="3.7"/>
    <path d="M-11 0 L0 11 L24 -17" stroke={color} strokeWidth="6" {...trace(ease((t-(i+1)*.13)/.24))}/>
  </g>)
  case 'speech': return <>
    <path d="M-66 32 Q-80 -14 -63 -34 Q-31 -59 34 -48 Q79 -44 72 0 Q73 35 34 38 L-6 38 L-39 61 L-34 37 Q-56 40 -66 32Z" {...paint}/>
    {[-1,0,1].map(i=><circle key={i} cx={i*28} cy={-5+6*Math.sin(t*9-i)} r="7" stroke="none" fill={color}/>)}
  </>
  case 'seed': return <>
    <path d="M-48 44 Q-2 33 48 44 M0 37 Q6 -19 -23 -40" {...paint}/>
    <path d="M1 9 Q11 -49 61 -43 Q51 3 1 9Z M-4 -13 Q-50 -9 -59 -62 Q-11 -64 -4 -13Z" stroke={color} {...paint}/>
  </>
  default: return [-1,0,1].map(i=><path key={i} d={star} fill={i?ink:color} stroke="none"
    transform={'translate('+i*62+' '+(i*i*31-18)+') rotate('+t*14+') scale('+(i ? .55 : 1)+')'}/>)
 }
}

export function Marks({t,s,color,captionY}){
 // When cues overlap, the latest one takes the stage. Keep marks clear of
 // both the caption block and the Reels control strip.
 const g=t.graphics?.findLast(v=>v.at<=s&&s<v.end)
 if(!g)return null
 const elapsed=(s-g.at)/t.speed,left=(g.end-s)/t.speed
 const u=clamp(elapsed/.24)
 const scale=(1+(u-1)**2*(2.35*u-1))*ease(left/.17)
 const {x,y:anchor,scale:factor}=markPosition(t,g)
 if(!factor)return null
 const y=(anchor??captionY*1920-342)+8*Math.sin(4*elapsed)+33*(1-ease(elapsed/.28))
 return <svg viewBox="0 0 1080 1920" style={{position:'absolute',width:1080,height:1920,left:0,top:0,pointerEvents:'none'}}>
  <g transform={'translate('+x+' '+y+') scale('+scale*factor+') rotate('+(-4+2.5*Math.cos(4*elapsed))+')'}
   style={{filter:'drop-shadow(0 3px 4px #0a071b99)'}} fill="none" stroke={ink} strokeWidth="5" strokeLinecap="round" strokeLinejoin="round">
    <Symbol kind={g.kind} t={elapsed} color={color}/>
  </g>
 </svg>
}
