import React from 'react'
import {AbsoluteFill} from 'remotion'

const clamp=x=>Math.max(0,Math.min(1,x))
const ease=x=>1-Math.pow(1-clamp(x),3)
const gold='#ffcf63',coral='#ff6447',milk='#fff9e7',teal='#0d3c35',mint='#a4e5c4'
const shadow='0px 4px 16px #041610b0'
const star='M0 -33 Q4 -6 29 0 Q5 4 0 33 Q-4 5 -29 0 Q-5 -6 0 -33'
function Mark({kind,s,start,end}){
 const dur=end-start,dt=s-start,appear=ease(dt*3.9)*ease((dur-dt)*4),stroke=ease((dt-.03)*1.9)
 if(dt<0||dt>dur)return null
 const trace={strokeDasharray:1,pathLength:1,strokeDashoffset:1-stroke}
 const theta=dt*2.7
 const side=kind==='check'||kind==='question'
 return <svg width="1080" height="640" viewBox="0 0 1080 640" style={{position:'absolute',width:1080,height:640,bottom:665,left:0,overflow:'visible',filter:'drop-shadow(0 5px 7px #06211d54)'}}>
 <g transform={'translate('+(side?752:540)+' '+(492+48*(1-appear)+Math.sin(theta)*5)+') scale('+(appear*(side ? .9 : 1))+')'} fill="none" strokeLinecap="round" strokeLinejoin="round">
 {!side&&<path d="M-564 38 Q-410 -28 -292 22 T-123 7 M124 7 C214 -28 269 84 349 48 S464 -13 560 18" {...trace} stroke={gold} strokeWidth="6"/>}
 <g transform={'rotate('+(-5+3*Math.sin(theta))+')'} stroke={milk} strokeWidth="7">
 {kind==='heart'?<g transform={'scale('+(1+.06*Math.sin(dt*7))+')'}>
 <path d="M0 93 C-29 61 -124 -2 -100 -69 C-83 -122 -24 -108 0 -70 C37 -126 105 -101 104 -43 C103 10 42 60 0 93Z" fill={coral}/>
 <path d="M-77 -45 Q-76 -71 -52 -75" {...trace} strokeWidth="12"/></g>
 :kind==='clock'?<>
 <circle r="103" fill={teal}/><circle r="85" fill={milk} stroke={gold} strokeWidth="5"/>
 {Array.from({length:12},(_,i)=><path key={i} d="M0 -74 V-64" stroke={teal} strokeWidth="5" transform={'rotate('+i*30+')'}/>)}
 <path d="M0 0 V-45" strokeWidth="11" stroke={teal} transform={'rotate('+(300+dt*38)+')'}/>
 <path d="M0 0 V-62" strokeWidth="8" stroke={coral} transform={'rotate('+(22+dt*340)+')'}/><circle r="10" fill={teal} stroke="none"/></>
 :kind==='question'?<>
 <path d="M-91 71 Q-133 26 -98 -46 Q-74 -99 8 -92 Q98 -90 112 -28 Q124 47 52 67 L15 74 L-42 106 L-39 68Z" fill={teal}/>
 <path d="M-36 -36 C-24 -84 49 -66 34 -25 C27 -7 -2 -13 -2 14" strokeWidth="17" stroke={gold} {...trace}/><circle cx="-3" cy="43" r="10" fill={gold} stroke="none"/></>
 :kind==='seed'?<>
 <path d="M2 65 Q24 -21 -27 -73" strokeWidth="12" stroke={mint}/>
 <path d="M8 7 Q-14 -87 103 -78 Q109 -2 8 7ZM-4 -27 Q-77 -12 -104 -95 Q-24 -116 -4 -27Z" fill={mint} stroke={teal}/>
 <path d="M-71 24 H71 L51 107 H-50Z" fill={coral}/></>
 :kind==='speech'?<>
 <path d="M-122 -72 Q-9 -98 95 -73 Q141 -51 109 45 Q81 75 20 67 L-42 107 L-40 69 Q-150 78 -122 -72Z" fill={teal}/>
 {[-1,0,1].map(j=><circle key={j} cx={j*53} cy={-8+Math.sin(dt*9-j)*13} r={12} fill={gold} stroke="none"/>)}</>
 :kind==='check'?<>
 <rect x="-84" y="-100" width="168" height="207" rx="23" fill={milk} stroke={teal}/>
 <path d="M-27 -103 H27" stroke={coral} strokeWidth="31"/>
 <path d="M-46 -2 L-14 33 L53 -43" stroke={teal} strokeWidth="18" {...trace}/>
 <path d="M-40 69 H39" stroke={coral} strokeWidth="10"/></>
 :<><path d={star} fill={gold} stroke={milk} strokeWidth="2" transform={'rotate('+dt*21+') scale(3.3)'}/>
 <path d={star} transform="translate(83 -68) scale(1.15)" fill={mint} strokeWidth="3"/></>}
 </g>
 {[-1,1].map((v,i)=><g key={i} transform={'translate('+v*(162+12*Math.sin(theta))+' '+(-58+i*140)+') scale('+(1.04+.2*Math.sin(2*theta+i))+')'}>
 <path d={star} fill={gold}/><circle cx={v*43} cy="-35" fill={milk} r="7"/></g>)}
 </g></svg>
}
export function Motion({t,s}){
 return (t.graphics||[]).map((g,i)=><Mark key={i} kind={g.kind} s={s/t.speed} start={g.at/t.speed} end={g.end/t.speed}/>)
}

export function Matte({t,s}){
 return <AbsoluteFill style={{background:'radial-gradient(ellipse at 22% 12%,#28745e,#103b32 66%,#102e2a)'}}>
 <svg viewBox="0 0 1080 1920" width="1080" height="1920" style={{width:1080,height:1920}}>
 <g opacity=".37" stroke={mint} fill="none" strokeWidth={3} transform={'translate(0 '+Math.sin(s)*30+')'}>
 {Array.from({length:10},(_,j)=><path key={j} d={'M-20 '+(470+j*32)+'C200 100 690 850 1110 '+(169+j*64)}/>)}
 </g>
 <g transform={'translate(540 663) rotate('+Math.sin(s)*4+')'}><path d={star} transform="scale(4)" fill={gold}/><path d={star} transform="translate(161 -152) scale(1.6)" fill={coral}/></g>
 </svg>
 </AbsoluteFill>
}

export function Captions({f,t,s,p,line,active}){
 const a=line?.[0]?.start||0
 const rise=ease((s-a+.06)*7/t.speed)
 const voice=t.voiceOnly
 return <>
 <AbsoluteFill style={{background:'linear-gradient(180deg,#061d1845 0%,transparent 22%,transparent 39%,#06181333 53%,#041711bc 76%,#0718129c 100%)'}}/>
 {voice&&<div style={{position:'absolute',display:'flex',alignItems:'center',gap:22,top:134,left:73,textShadow:shadow,color:milk,fontWeight:800,fontSize:42,letterSpacing:-1.6}}>
 <svg width="64" height="64" viewBox="0 0 64 64" style={{width:64,height:64}}><rect fill={coral} width="64" height="64" rx="19"/>
 {[0,1,2].map(i=>{let h=18+(i===1?17:0)+6*Math.sin(f*.36+i*2);return <rect fill={milk} key={i} width={6} height={h} x={18+i*11} y={(64-h)/2} rx={3}/>})}</svg>Parentology</div>}
 {voice&&<div style={{position:'absolute',top:136,right:108,display:'flex',justifyContent:'center',alignItems:'center',gap:17}}>
 <div style={{display:'flex',alignItems:'center',gap:16,fontSize:27,letterSpacing:4.2,fontWeight:800,color:milk,background:'#102b27dc',padding:'13px 25px',borderRadius:80}}>
 <span style={{display:'flex',alignItems:'center',gap:4,height:32}}>
 {Array.from({length:6},(_,i)=><i key={i} style={{width:4,height:9+22*Math.abs(Math.sin(f*.28+i*1.1)),background:t.speaker==='Navnidhi'?mint:gold,borderRadius:4}}/>)}</span>
 {t.speaker.toUpperCase()}</div></div>}
 {p.style!=='Off'&&line&&<div style={{position:'absolute',top:voice?1407:1378,left:72,right:72,textAlign:'center',fontSize:p.style==='Punchy'?98:83,fontWeight:800,lineHeight:1.16,letterSpacing:-3.25,color:milk,textShadow:shadow,transform:'translateY(calc(-50% + '+(16*(1-rise))+'px))',textWrap:'balance',overflowWrap:'anywhere'}}>
 {line.map((w,i)=><React.Fragment key={i}><span style={{color:w===active&&p.style!=='Clean'?p.accent:milk,WebkitTextStroke:'2.6px #04161088',paintOrder:'stroke fill'}}>{w.word}</span>{' '}</React.Fragment>)}
 </div>}
 </>
}
