// Runs in an offline HyperFrames composition. Only fixed drawings and text nodes.
// Keep important content in x=92..940 and y=235..1060, above the caption band.
export function compose({kind,frames,ticks=[],redFirst=true,text='',choices=[]}) {
  const stage=document.querySelector('main')
  const track=gsap.timeline({paused:true,defaults:{ease:'power3.out'}}), duration=frames/30
  const [first,second,third]=ticks.map(f=>f/30)
  const cream='#fff3d7', ink='#102632', gold='#ffcd5e', mint='#91f5c3'
  function layer(name,markup,left,top,width,height=width){
    const el=document.createElement('div')
    el.id=name
    Object.assign(el.style,{position:'absolute',left:left+'px',top:top+'px',width:width+'px',height:height+'px'})
    el.innerHTML=markup
    stage.appendChild(el)
    return el
  }
  const svg=(content,v='0 0 400 400')=>'<svg width="100%" height="100%" overflow="visible" viewBox="'+v+'" stroke-linecap="round" stroke-linejoin="round">'+content+'</svg>'
  function words(node,phrase,size,minimum=50){
    node.textContent=phrase
    Object.assign(node.style,{font:'900 '+size+'px/1.03 Story, Hindi, sans-serif',color:ink,
      letterSpacing:'-0.045em',textAlign:'center',display:'grid',placeContent:'center',overflowWrap:'anywhere'})
    while(size>minimum && (node.scrollHeight>node.clientHeight+1||node.scrollWidth>node.clientWidth+1)){
      node.style.fontSize=--size+'px'
    }
    if(node.scrollHeight>node.clientHeight+1||node.scrollWidth>node.clientWidth+1)throw Error('Phrase does not fit')
  }
  const star='<path fill="'+gold+'" d="M51 0Q52 49 100 51Q53 55 50 100Q47 54 0 49Q47 46 51 0"/>'
  const glow=layer('light','',-150,60,1380,1190)
  glow.style.background='radial-gradient(ellipse,#38c4a640,transparent 68%)'
  track.to(glow,{y:-100,scale:1.15,duration,ease:'sine.inOut'},0)
  for(const [i,[x,y,w]] of [[80,475,58],[870,236,62],[792,982,43],[194,1000,31],[138,312,33]].entries()){
    const s=layer('spark'+i,svg(star,'0 0 100 100'),x,y,w)
    track.fromTo(s,{scale:.25,opacity:.45,rotation:-18},{rotation:24,scale:1,opacity:1,duration:.85+i*.15,yoyo:true,repeat:4,ease:'sine.inOut'},0)
  }
  function shirt(red){
    const body=red?'#ff5144':'#4498ff',shaded=red?'#bc302d':'#1656b5',light=red?'#ff9481':'#92d7ff'
    return svg(`
      <path d="M163 34C164-11 228-12 230 29Q230 51 200 62L200 89" stroke="${ink}" stroke-width="22" fill="none"/>
      <path d="M163 34C164-11 228-12 230 29Q230 51 200 62L200 89" stroke="#fce7b7" stroke-width="10" fill="none"/>
      <path d="M195 77L58 147Q47 159 60 173L344 170Q356 158 341 146L206 77Z" fill="#bf7036" stroke="${ink}" stroke-width="9"/>
      <path d="M71 151L195 89M208 88L327 151" stroke="${gold}" stroke-width="13"/>
      <path d="M138 110L67 135Q48 139 38 161L4 240L73 276L86 257L77 422Q200 447 323 423L314 252L327 276L396 239L351 150L328 135L263 110Z"
        fill="${body}" stroke="${ink}" stroke-width="10"/>
      <path d="M42 162Q49 144 73 138L146 115L138 143L58 171L19 231Z" fill="${light}"/>
      <path d="M85 246L94 193L118 283L97 395L310 399L314 418Q196 441 83 418Z M314 244L307 176L345 259L329 268Z" fill="${shaded}"/>
      <path d="M22 223L71 248M335 248L380 223M107 408Q212 425 291 408" stroke="${cream}" stroke-width="3" fill="none" stroke-dasharray="8 8"/>
      <path d="M140 110Q201 131 260 110Q241 158 200 174Q159 158 140 110Z" fill="${shaded}"/>
      <path d="M200 170V413" stroke="${shaded}" stroke-width="6"/>
      <path d="M200 170L152 97L120 117L149 201Z M200 170L249 97L282 117L252 201Z" fill="${cream}" stroke="${ink}" stroke-width="7"/>
      ${[203,259,315,371].map(y=>'<circle cx="181" cy="'+y+'" r="8" fill="'+cream+'" stroke="'+ink+'" stroke-width="3"/>').join('')}
      <path d="M232 229H299V292L265 310L232 292Z" fill="${shaded}" stroke="${ink}" stroke-width="5"/>
      <path d="M265 286L248 268C233 248 259 240 265 255C276 238 298 256 282 270Z" fill="${cream}"/>
      <path d="M232 222H299V239H232Z" fill="${light}" stroke="${ink}" stroke-width="5"/>
    `,'0 0 400 440')
  }
  function bubble(message,large=false){
    const node=layer('say',svg(`<path d="M80 0H752Q830 0 830 92V174Q830 246 750 246H545L469 306L464 246H79Q0 246 0 163V78Q0 0 80 0Z"
      fill="${cream}" stroke="${ink}" stroke-width="10"/>`,'0 0 830 310'),103,233,830,310)
    const label=document.createElement('div')
    node.appendChild(label)
    Object.assign(label.style,{position:'absolute',inset:'15px 32px 53px'})
    words(label,message,large?125:102,53)
    node.style.filter='drop-shadow(1px 13px 0px #081b24a8)'
    return node
  }
  if(kind==='pair'||kind==='third'){
    const pair=kind==='pair'
    const rail=layer('rail',svg('<path d="M-60 16H1150" stroke="#062326" stroke-width="33"/><path d="M-60 12H1150" stroke="#ae7347" stroke-width="22"/><path d="M-60 6H1150" stroke="#f2cc94" stroke-width="8"/>','0 0 1080 32'),0,568,1080,32)
    const left=layer('left',shirt(redFirst),102,555,385,424)
    const right=layer('right',shirt(!redFirst),548,555,385,424)
    for(const [i,node] of [left,right].entries()){
      node.style.filter='drop-shadow(10px 20px 1px #04182770)'
      track.fromTo(node,{rotation:i?14:-14,y:-15,scale:.87,transformOrigin:'50% 6%'},
        {rotation:i?-3:3,scale:1,y:0,ease:'elastic.out(1,0.48)',duration:1.35},0)
    }
    if(pair){
      const quote=bubble(text||'?')
      track.fromTo(quote,{rotation:-6,scale:.87},{scale:1,rotation:-2,duration:.5,ease:'back.out(2.4)'},0)
      const reset=Math.max(.4,first-.46)
      if(text){
        for(const [i,x] of [155,600].entries()){
          const cross=layer('cross'+i,svg(`<circle cx="133" cy="133" r="111" fill="#102632a6"/>
            <path d="M55 51L210 205M211 54L53 208" stroke="${cream}" stroke-width="38" fill="none"/>`,'0 0 266 266'),x,700,266)
          track.fromTo(cross,{scale:1.6,opacity:0,rotation:24},{scale:1,opacity:1,rotation:0,duration:.21,ease:'back.out(2)'},.38+i*.32)
          track.to(cross,{scale:0,rotation:-19,duration:.23,ease:'back.in(2)'},reset-.25)
        }
      }
      track.to(quote,{y:-120,opacity:0,scale:.9,duration:.26},reset-.24)
      const ask=layer('ask','?',392,189,250,312)
      words(ask,'?',286)
      ask.style.color=gold
      track.fromTo(ask,{scale:0,rotation:-22},{scale:1,rotation:8,duration:.4,ease:'back.out(2.1)'},reset)
      track.to([left,right,rail],{y:-55,duration:.36},reset)
      for(const [i,t] of [first,second].entries()){
        const focus=i?right:left,rest=i?left:right
        track.to(focus,{scale:1.22,rotation:i?6:-6,y:-55,duration:.33,ease:'back.out(1.9)'},t-.09)
        track.to(rest,{scale:.82,rotation:0,y:-55,duration:.28},t-.09)
      }
    }else{
      const caption=layer('concept','',125,253,770,184)
      words(caption,text,132)
      caption.style.color=cream
      track.fromTo(caption,{y:32,opacity:.45},{y:0,opacity:1,duration:.38},0)
      const idea=layer('idea',svg(`<path d="M92 46Q136 96 181 46L264 100L228 176L201 154L208 294Q139 306 63 294L69 154L42 176L6 100Z"
        fill="#174a49" stroke="${gold}" stroke-width="8" stroke-dasharray="12 15"/>`,'0 0 270 312'),383,550,273,357)
      const mark=document.createElement('div')
      Object.assign(mark.style,{position:'absolute',inset:'72px 15px 0'})
      idea.appendChild(mark)
      words(mark,'?',177)
      mark.style.color=gold
      const reveal=first-.37
      track.to(left,{scale:.73,x:-115,rotation:-7,duration:.55},reveal)
      track.to(right,{scale:.73,x:116,rotation:7,duration:.55},reveal)
      track.to(caption,{y:-27,scale:.93,duration:.5},reveal)
      track.fromTo(idea,{y:95,opacity:0,scale:.3},{opacity:1,scale:1.15,y:0,duration:.45,ease:'back.out(1.7)'},first-.12)
      track.to(mark,{scale:1.14,rotation:9,duration:.38,yoyo:true,repeat:1},first+.31)
    }
  }else if(kind==='choice'){
    const join=layer('join','',368,489,294,212)
    for(const [i,name] of choices.entries()){
      const paper=layer('choice'+i,'',146,267+i*438,740,268)
      Object.assign(paper.style,{background:i?mint:cream,borderRadius:'66px',boxShadow:'0 19px 0 #061d27'})
      words(paper,name,126,65)
      track.fromTo(paper,{scale:.83,rotation:i?-8:9,opacity:.46},
        {opacity:1,scale:1,rotation:i?3:-3,ease:'back.out(2)',duration:.39},Math.max(0,[first,second][i]-.07))
    }
    words(join,text,91)
    join.style.color=gold
    track.fromTo(join,{scale:.4,opacity:.25},{opacity:1,scale:1,duration:.3},Math.max(0,second-.35))
  }else if(kind==='path'){
    // Draw the detours first. Follow the simpler route to the spoken response.
    const paths=[
      'M66 335C386 340 258 16 475 74S548 300 421 185S716 11 799 111',
      'M66 335C289 358 111 646 396 584S311 358 278 520S593 663 793 556'
    ]
    for(const [i,d] of paths.entries()){
      const curl=layer('detour'+i,svg('<path d="'+d+'" stroke="'+(i?'#6fc1ff':'#ff8061')+
        '" fill="none" stroke-width="21" pathLength="1" stroke-dasharray="1"/>','0 0 890 660'),85,321,890,660)
      track.fromTo(curl.firstElementChild.firstElementChild,{attr:{'stroke-dashoffset':.89}},
        {attr:{'stroke-dashoffset':0},duration:Math.max(.38,first*.46),ease:'power2.inOut'},i*.19)
      track.to(curl,{opacity:.25,duration:.35},first*.6)
    }
    const line=layer('shortcut',svg('<path d="M0 30H615M575 2L615 30L575 58" stroke="'+gold+
      '" stroke-width="17" fill="none"/>','0 0 630 60'),149,625,630,60)
    const dot=layer('start',svg('<circle cx="46" cy="46" r="42" fill="'+cream+'"/>','0 0 92 92'),105,609,92)
    track.fromTo(dot,{scale:.74},{scale:1,duration:.45,ease:'back.out(2)'},0)
    track.fromTo(line,{scaleX:0,transformOrigin:'left center'},{scaleX:1,duration:first*.38,ease:'power2.inOut'},first*.57)
    const end=layer('answer','',479,527,451,244)
    Object.assign(end.style,{background:cream,borderRadius:'76px',boxShadow:'0 16px 0 #102632'})
    words(end,text,118)
    track.fromTo(end,{scale:0,rotation:-12},{scale:1,rotation:5,duration:.32,ease:'back.out(1.9)'},first-.12)
  }else if(kind==='load'){
    const title=layer('title','',86,283,850,158)
    words(title,text,120)
    title.style.color=cream
    track.fromTo(title,{scale:.92,y:17},{scale:1,y:0,duration:.32,ease:'back.out(2)'},0)
    const icons=[
      `<path d="M236 55Q148 179 307 255A137 137 0 1 1 236 55Z" fill="${gold}" stroke="${ink}" stroke-width="12"/><path d="M108 188Q127 209 147 184" stroke="${ink}" stroke-width="13" fill="none"/><path d="M250 107H295L250 160H304" stroke="${ink}" stroke-width="15" fill="none"/>`,
      `<path d="M72 180H328Q324 293 200 294Q76 293 72 180Z" fill="#ff8661" stroke="${ink}" stroke-width="14"/><path d="M172 300H228M75 210H322M200 140C164 105 224 139 201 74M142 143Q106 121 146 101M255 141Q289 125 253 94" fill="none" stroke="${ink}" stroke-width="12"/>`,
      `<path d="M193 36L97 228L176 206L159 347L316 138L229 150L274 57Z" fill="#ffbc45" stroke="${ink}" stroke-width="13"/><path d="M92 72L117 105M59 146L85 156M292 261L318 294M309 224L344 233" stroke="${ink}" stroke-width="14"/>`
    ]
    const bar=layer('bar','',130,859,765,91)
    Object.assign(bar.style,{borderRadius:'52px',border:'7px solid '+cream,padding:'12px',display:'flex',gap:'12px',boxSizing:'border-box'})
    for(const [i,t] of [first,second,third].entries()){
      const node=layer('factor'+i,svg('<circle cx="200" cy="200" r="187" fill="'+cream+'" stroke="'+ink+'" stroke-width="14"/>'+icons[i]),95+i*289,520,263)
      node.style.filter='drop-shadow(5px 11px 0px #0a1d2466)'
      track.fromTo(node,{scale:.78,opacity:.14,rotation:-14},{opacity:1,rotation:0,scale:1,duration:.35,ease:'back.out(2)'},t-.05)
      const piece=document.createElement('div')
      Object.assign(piece.style,{background:[mint,gold,'#ff7256'][i],flex:1,borderRadius:'52px'})
      bar.appendChild(piece)
      track.fromTo(piece,{scaleX:0,transformOrigin:'left center'},{scaleX:1,duration:.42},t)
    }
    track.to(bar,{scale:1.07,rotation:-1,duration:.35,yoyo:true,repeat:3,ease:'sine.inOut'},third+.34)
  }else if(kind==='quote'){
    const q=layer('punctuation','',98,185,276,320)
    words(q,'“',350)
    q.style.color=gold
    const label=layer('quote','',108,410,800,526)
    words(label,text,147,62)
    label.style.color=cream
    track.fromTo(label,{y:50,scale:.94,opacity:.3},{scale:1,y:0,opacity:1,duration:.36},0)
    const slash=layer('stroke',svg('<path d="M6 30Q225 0 511 10L225 38" fill="none" stroke="'+mint+'" stroke-width="12"/>','0 0 520 49'),260,973,520,49)
    track.fromTo(slash,{scaleX:0,transformOrigin:'left'},{scaleX:1,duration:.47},.22)
  }else throw Error('Unknown card')
  // A master clock clips long flourishes without rescaling word-synced beats.
  window.__timelines={story:gsap.timeline({paused:true}).to(track,{time:duration,duration,ease:'none'},0)}
}
