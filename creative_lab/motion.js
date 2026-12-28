// Draw at an absolute frame, so a jump or a pause never restarts an effect.
function setupMotionPage(){
 document.body.classList.add('motion-page')
 document.querySelector('.eyebrow').textContent='Motion storyboard / First 16 seconds'
 $('changes').innerHTML='<p>'+esc(motion.rationale)+'</p><a href="../creative-storyboard-v2/index.html" target="_blank" rel="noopener">Compare with V2 ↗</a>'
 $('short').innerHTML='<span>▶</span> Play first 16s'
 $('showOpening').textContent='6 motion cues'
 $('model').textContent=board.mode==='local'?'Saved V2 · Local motion':'Codex CLI'
}
function motionGraphic(frame){
 const cue=motion.cues.find(c=>frame>=c.start&&frame<c.stop)
 if(!cue)return ''
 const t=frame-cue.start,hit=cue.focus-cue.start,n=cue.stop-cue.start,variant=cue.variant
 const clamp=x=>Math.max(0,Math.min(1,x))
 const ramp=(a,b,q=t)=>clamp((q-a)/(b-a))
 const ease=(a,b,q)=>{const p=ramp(a,b,q);return p*p*(3-2*p)}
 const out=(a,b,q)=>1-Math.pow(1-ramp(a,b,q),3)
 const alpha=out(-1,6)*(1-ease(n-7,n))
 const gold='#ffd15d',white='#fff4d6',red='#ff674e',dark='#47232b',aqua='#74dcc6'
 const pt=n=>Number(n.toFixed(2))
 const group=(x,y,inner,sx=1,sy=sx,angle=0,opacity=1)=>`<g transform="translate(${pt(x)} ${pt(y)}) rotate(${pt(angle)}) scale(${pt(sx)} ${pt(sy)})" opacity="${pt(opacity)}">${inner}</g>`
 const path=(d,fill,stroke='none',width=2)=>`<path d="${d}" fill="${fill}" stroke="${stroke}" stroke-width="${width}"/>`
 const trace=(d,p=1,color=gold,width=3)=>p<=0?'':`<path d="${d}" fill="none" stroke="${color}" stroke-width="${width}" pathLength="1" stroke-dasharray="1 1" stroke-dashoffset="${pt(1-clamp(p))}"/>`
 const dot=(x,y,r,c)=>`<circle cx="${pt(x)}" cy="${pt(y)}" r="${pt(r)}" fill="${c}"/>`
 const star=(x,y,r,delay,c=gold)=>group(x,y,path('M0 -12 Q1 -1 10 0 Q1 1 0 12 Q-1 1 -10 0 Q-1 -1 0 -12Z',c),
      r/12*out(delay,delay+7)*(.88+.12*Math.sin((t-delay)*.25)))
 const heart=path('M0 34 C-5 29 -36 10 -36 -11 C-36 -32 -12 -38 0 -21 C14 -39 36 -31 36 -11 C36 10 9 26 0 34Z',red,white,3)+
       path('M-20 14 Q17 28 33 -11 Q34 5 0 32Z','#e8433b')+
       trace('M-26 -9 Q-25 -18 -17 -19',1,'#fff6ca',4.5)+dot(-25,-3,1.7,white)
 // One open palm, with a cuff and separate thumb, mirrored for the return.
 const palm=(sleeve)=>path('M-75 0 L-47 -16 C-35 -23 -26 -22 -11 -16 L10 -10 C20 -7 19 3 10 4 L-9 1 L6 5 Q15 7 24 2 L52 -12 Q67 -18 70 -10 C72 -6 67 -2 64 0 L29 22 Q15 30 -3 28 L-38 23 L-63 33Z','#ffbd82',dark,3.7)+
        path('M-43 16 Q-6 22 15 20 Q27 18 65 -6 L28 20 Q16 28 -1 26 L-37 21 L-61 31Z','#ed9057')+
        trace('M-28 -1 Q-19 -4 -10 0 L6 5 Q16 8 25 2',1,dark,2.8)+
        trace('M-10 -12 L8 -6',1,'#ffedbf',3)+
        path('M-90 -1 L-65 -11 L-47 32 L-75 43Z',sleeve,dark,3.5)+
        trace('M-70 -4 L-56 32',1,white,2.3)+dot(-73,18,3,dark)
 const twinkle=(x,y,s,delay)=>star(x-54*s,y-9*s,10*s,delay)+star(x+53*s,y-28*s,8*s,delay+3,white)+star(x+45*s,y+6*s,5*s,delay+5)
 const line=(d,p,c=gold,w=3.5)=>trace(d,p,'#542c2780',w+3)+trace(d,p,c,w)
 const quotes=(x,y,right=false,k=1)=>group(x,y,[0,15].map(i=>group(i,0,
        path('M-4 3 C-4 -9 3 -16 10 -18 L12 -14 Q4 -10 4 -5 C16 -4 14 10 5 11 C0 12 -4 8 -4 3Z',gold))).join(''),k,k,right?180:0)
 let art=''
 if(cue.key==='care'){
   const land=out(4,hit),arrive=out(0,Math.min(hit,20)),dx=180,dy=57-29*(1-land)-2*Math.sin(t*.13)
   art+=line('M-5 112 C26 112 43 72 57 85 S38 118 66 120 Q94 120 117 104',out(0,18))
   art+=group(181-50*(1-arrive),107+16*(1-arrive),palm(aqua),.98,.98,-6,arrive)
   art+=group(dx,dy,heart,land*.93,land*.93,-10*(1-land))
   if(variant==='halo')art+=trace('M127 68 C107 4 228 -20 233 55',ease(hit-18,hit+8),gold,2.8)
   art+=twinkle(180,53,1,hit-8)
   if(t<38)art+=group(52,65,'<text x="0" y="0" fill="#fff9df" font-size="19" font-weight="700" text-anchor="middle">Vimal</text>'+trace('M-24 6 Q-3 3 24 7',out(0,12)),1,1,0,out(-1,6)*(1-ease(26,37)))
 }else if(cue.key==='question'){
   const body='M2 106 C58 110 81 53 113 78 C134 95 94 118 101 71 C107 19 145 7 181 12'
   art+=line(body,out(0,hit-4),gold,3)
   const q='M149 37 C151 -1 211 0 211 36 C211 66 170 60 173 81'
   art+=trace(q,out(1,hit),dark,18)+trace(q,out(1,hit),gold,12)
   const pop=out(hit-7,hit+1)
   art+=variant==='dot'?group(174,111,heart,.51*pop):dot(174,110,9*pop,gold)+group(174,110,`<circle r="${10+25*ease(hit,hit+17)}" stroke="${white}" stroke-width="2.7" fill="none"/>`,1,1,0,1-ease(hit,hit+17))
   art+=star(238,32,12,hit-5)+star(223,72,7,hit,white)+star(126,58,7,hit-6)
   art+=trace('M209 91 Q234 98 241 95 Q258 89 249 80 Q237 73 238 91 Q241 118 362 99',out(hit,hit+17),white,2.4)
 }else if(cue.key==='growth'){
   const grow=ease(7,hit)
   art+=line('M3 121 C57 101 72 144 117 128 C160 112 213 145 271 123 Q312 108 357 121',out(0,22),gold,3)
   art+=group(180,115,trace('M0 6 Q-14 -38 3 -83',grow,dark,9)+trace('M0 6 Q-14 -38 3 -83',grow,'#a5ebac',5))
   const leaf=(x,y,angle,scale,fill)=>group(x,y,path('M0 0 Q-29 -32 0 -57 Q29 -30 0 0Z',fill,dark,2.6)+trace('M0 0 Q-4 -15 1 -39',1,'#fffadd',2.5),scale,scale,angle)
   art+=leaf(174,87,-58,ease(8,hit*.73)*1.13,aqua)+leaf(172,73,62,ease(15,hit*.87)*1.12,'#8dde86')
   art+=leaf(179,48,-34,ease(hit*.48,hit)*.87,'#b5ed9d')+leaf(180,43,34,ease(hit*.57,hit+2)*.85,aqua)
   art+=group(180,114,path('M-32 -9 H32 L25 22 Q0 29 -25 22Z','#ed7850',dark,3.2)+path('M-35 -15 H35 V-3 H-35Z','#ffba74',dark,3.2)+group(0,10,heart,.26))
   if(variant==='water'){
      const drop=ease(0,22)
      art+=group(197-20*drop,7+91*drop,path('M0 -17 Q21 11 0 13 Q-20 11 0 -17Z',aqua,white,2),.95,.95,9,1-ease(16,23))
   }else{
      const light=dot(0,0,14,gold)+Array.from({length:8},(_,i)=>group(0,0,trace('M0 -19 V-24',1,gold,3),1,1,45*i)).join('')
      art+=group(250,38+15*(1-grow),light,grow,grow,20*grow)
   }
   art+=star(111,42,10,hit-14)+star(250,83,8,hit-7,white)+star(98,60,4,hit)
 }else if(cue.key==='reply'){
   const intro=out(-1,Math.min(12,hit)),spread=out(0,hit)
   const tag='<text text-anchor="middle" fill="#fff6df" font-family="Georgia,serif" font-size="43" font-style="italic" font-weight="bold">Navnidhi</text>'
   art+=quotes(72-32*spread,54,false,.82*intro)+quotes(288+32*spread,81,true,.82*intro)
   art+=group(180,89+8*(1-intro),tag,1,1,0,intro)
   art+=line(variant==='signature'?'M46 109 Q128 94 261 105 C291 108 275 120 253 111 Q267 98 320 104':'M87 107 Q179 95 277 108',ease(0,hit),gold,3.4)
   art+=star(292,41,10,hit-4)+star(73,101,6,hit-6,white)
 }else if(cue.key==='voice'){
   const amps=cue.amplitude
   const length=33,mid=16,step=6.5
   const heights=Array.from({length},(_,i)=>{
     const j=Math.max(0,Math.min(n-1,t+i-mid))
     const amplitude=(amps[j]*2+(amps[Math.max(0,j-1)]||0)+(amps[Math.min(n-1,j+1)]||0))/400
     return 2+(8+amplitude*35)*Math.sin(Math.PI*i/(length-1))*out(-3,Math.min(12,hit))
   })
   art+=quotes(37,55,false,.82)+quotes(323,96,true,.82)
   if(variant==='trace'){
     const coords=heights.map((h,i)=>[180+(i-mid)*step,77+h*(i%2?1:-1)*.66])
     art+=trace('M'+coords.map(p=>p.join(' ')).join(' L'),1,white,2.2)
     art+=dot(180,coords[mid][1],6,gold)
   }else{
     art+=heights.map((h,i)=>trace(`M${180+(i-mid)*step} ${pt(77-h)} v${pt(2*h)}`,1,Math.abs(i-mid)<4?gold:white,4)).join('')
   }
 }else if(cue.key==='return'){
   const arrive=out(0,hit),bloom=ease(3,hit+2)
   const dual=variant==='cradle'
   const l=dual?'M-8 127 Q25 139 56 112':'M-12 102 C98 53 116 149 180 111'
   art+=line(l,arrive,aqua,4)+group(360,0,line(l,arrive,gold,4),-1,1)
   if(dual){
      art+=group(111-54*(1-arrive),94+23*(1-arrive),palm(aqua),.87,.87,12,arrive)
      art+=group(249+54*(1-arrive),94+23*(1-arrive),palm(gold),-.87,.87,-12,arrive)
   }
   art+=group(180,54-14*(1-bloom),heart,bloom*1.07)
   art+=twinkle(180,54,.95,hit-6)
 }else if(typeof storyDrawing==='function'){
   art=storyDrawing({cue,t,hit,n,group,path,trace,line,dot,star,heart,palm,twinkle,pt,gold,white,red,dark,aqua,ease,out,ramp})
 }
 return `<svg class="ink" aria-hidden="true" data-cue="${cue.key}" viewBox="0 0 360 154" fill="none" stroke-linecap="round" stroke-linejoin="round" opacity="${pt(alpha)}">${art}</svg>`
}

