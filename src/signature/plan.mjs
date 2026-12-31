// All edit points are in the presenter's original seconds. Only motion curves
// and reading-time estimates run on the viewer's clock.
export const clamp = x => Math.min(1,Math.max(0,x))
export const ease = x => 1-(1-clamp(x))**3

// Both players supply source seconds within this turn and the rounded start
// frame of the turn. The title belongs to the episode, including across cuts.
export const hookFrames=66
export function openingFrame(p,t,s){
  if(typeof p.openingHook!=='string'||!p.openingHook.trim())return null
  const frame=t.from+Math.round(s*30/t.speed)
  return frame>=0&&frame<hookFrames?frame:null
}

const stop = /[.!?।]["”’']?$/u
const pause = /[,:;…]["”’']?$/u
const connect = /^(?:but|so|if|because|when|while|agar|lekin|phir|jab|aur|magar|ki|kyun|ya|sirf|लेकिन|अगर|फिर|और|क्यों)$/iu
const continuation = /^(?:ka|ke|ko|bhi|ho|hi|hain|hoon|hai|ne|mein|se|का|को|के|है|में|भी|ही|से)$/iu
const light = /^(?:a|as|is|it|are|we|you|he|she|the|and|in|on|at|of|with|that|this|for|to|or|ek|hi|ke|ka|ki|ko|bhi|toh|mein|kaise|hai|hain|yeh|woh|raha|aur|is|kar|ya|है|के|में|का|और|भी|ही|की)$/iu
const warm = /^(?:love|hug|hurt|worry|pain|alone|trust|afraid|tears|feel|saath|pyaar|pyar|darr|akela|udaas|pasand|irritating|dil|प्यार|डर|साथ)$/iu
const plain = s => s.replace(/[^\p{L}\p{M}0-9]/gu,'')
const lineSize = row => row.map(w=>w.word).join(' ').length

function spoken(t,words){
  const text=t.text.trim().split(/\s+/)
  // The script owns every displayed token, even when a service drops punctuation.
  if(words.length===text.length && words.every((w,i)=>Number.isFinite(w.start) && w.start>=0 &&
    w.start<t.duration && (!i||w.start>=words[i-1].start))){
    return words.map((w,i)=>({word:text[i],start:w.start}))
  }
  const unit=t.duration/text.reduce((a,w)=>a+w.length+3,0)
  let start=0
  return text.map(word=>{
    const w={word,start}
    start+=(word.length+3)*unit
    return w
  })
}

// Find brief readable groups globally so a single trailing word doesn't flash
// for one frame. Prefer clause and sentence boundaries, even when turns run long.
export function captionGroups(t,words,style){
  const speech=spoken(t,words),n=speech.length
  const cost=Array(n+1).fill(Infinity),next=Array(n)
  cost[n]=0
  for(let i=n-1;i>=0;i--){
    let chars=0
    for(let end=i+1;end<=Math.min(n,i+6);end++){
      const last=speech[end-1].word,count=end-i
      chars+=last.length+(count>1?1:0)
      if(chars>30&&count>1)break
      const span=((speech[end]?.start??t.duration)-speech[i].start)/t.speed
      const silence=(speech[end]?.start-words[end-1]?.end)/t.speed
      const terminal=end===n||stop.test(last)
      const boundary=terminal ? 0 : pause.test(last) ? .3 : connect.test(speech[end].word) ? .45 : 1.85
      const dangling=!terminal && (/^(?:the|a|to|of|and|aur|ek|ki|ka|ke|but|agar|kyun|और|एक)$/i.test(last)
        || continuation.test(plain(speech[end].word)))
      const target=style==='Punchy'?3.1:4
      const loss=cost[end]+boundary+2.1*Number(dangling)+.39*(count-target)**2+
        .05*Math.max(0,chars-22)**2+1.2*(span-1.15)**2+48*Math.max(0,.70-span)**2+
        .025*Math.max(0,chars-19*span)**2
      if(loss<cost[i]){cost[i]=loss;next[i]=end}
      if(stop.test(last)||silence>.29||pause.test(last)&&count>=3)break
    }
  }
  const custom=t.captionBreaks?.filter(k=>Number.isInteger(k)&&k>1&&k<=n)
  if(t.captionBreaks?.includes(1)){
    let from=0
    for(const k of [...new Set(custom)].sort((a,b)=>a-b)){
      next[from]=k-1
      from=k-1
    }
    next[from]=n
  }
  const result=[]
  const accents=new Set(t.emphasis??(t.graphics||[]).map(g=>g.focus))
  const heroes=t.heroes&&new Set(t.heroes)
  for(let i=0;i<n;i=next[i]){
    const group=speech.slice(i,next[i])
    const rank=group.map(({word},j)=>{
      const s=plain(word)
      return (accents.has(i+j+1)?30:0)+(warm.test(s)?4:0)+(light.test(s)?-7:0)+Math.min(s.length,9)
    })
    const focus=rank.indexOf(Math.max(...rank))
    const expressive=style!=='Clean'
    const chosen=group.find((w,j)=>heroes?.has(i+j+1))
    const hero=expressive&&(heroes ? !!chosen : i===0||style==='Punchy'||accents.has(i+focus+1)||result.length%3===2||group.some(w=>w.word.includes('?')))
    const italic=hero&&warm.test(plain(group[focus].word))
    let rows=[group]
    if(group.length>1&&lineSize(group)>(hero?16:18)){
      let best=Infinity
      for(let j=1;j<group.length;j++){
        const a=group.slice(0,j),b=group.slice(j)
        const width=lineSize(a),other=lineSize(b)
        const score=(hero ? .4 : 1)*Math.abs(width-other)+
          (hero?Math.abs((focus<j?width:other)-12):0)+
          (light.test(plain(a.at(-1).word))?3:0)+
          (group.length>=3&&Math.min(width,other)<=3?7:0)+
          (/^(?:main|hum|mein|paas|मैं|हम|पास)$/iu.test(plain(a.at(-1).word))?6:0)+
          (/^(?:raha|rahi|rahe|रहा|रही|रहे)$/iu.test(plain(b[0].word))?8:0)+
          (/^[‘“"']/u.test(b[0].word)?-6:0)+
          (continuation.test(plain(b[0].word))?5:0)
        if(score<best){best=score;rows=[a,b]}
      }
    }
    const highlights=t.emphasis ? group.filter((w,j)=>accents.has(i+j+1)) : [group[focus]]
    result.push({start:group[0].start,rows,focus:chosen||group[focus],highlights,hero,italic})
  }
  return result
}

export function framing(item,zoom){
  const x=clamp(item.focusX??.5),y=clamp(item.focusY??.5)
  const z=Math.max(1,zoom)
  const style={position:'absolute',objectFit:'cover'}
  if(!(item.width>0 && item.height>0))return {...style,width:'100%',height:'100%',
    objectPosition:(100*x)+'% '+(100*y)+'%',transform:'scale('+z+')'}
  // Centre the focal point in a 9:16 window, clamped to the original edges.
  const scale=z*Math.max(1080/item.width,1920/item.height)
  const width=item.width*scale,height=item.height*scale
  return {...style,width,height,
    left:Math.min(0,Math.max(1080-width,540-x*width)),
    top:Math.min(0,Math.max(1920-height,960-y*height))}
}

export function hostCamera(t,s,motion){
  const base=t.zoom||1
  const camera=t.camera?.findLast(k=>k.at<=s)
  if(camera){
    const z=camera.zoom??base
    return framing({...t,focusX:camera.focusX??t.focusX,focusY:camera.focusY??t.focusY??(.19+.31/z)},z)
  }
  if(!motion)return framing(t,base)
  const last=t.cuts.filter(c=>c.kind!=='text'&&c.at+c.duration<=s)
  const cut=last.at(-1)
  const since=(s-(cut?cut.at+cut.duration:0))/t.speed
  const push=ease(since/3.3)
  const beat=t.graphics?.findLast(g=>g.at<=s&&(s-g.at)/t.speed<2)
  const age=beat?(s-beat.at)/t.speed:0
  const accent=beat&&beat.kind!=='kite'?ease(age/.3)*ease((2-age)/.55):0
  const z=base*(1+.038*push+(last.length%2 ? .037 : 0)+.048*accent)
  // Keep eyes high in the frame when punching in on a wide studio recording.
  const focusY=t.focusY??(.19+.31/z)
  return framing({...t,focusY},z)
}

// Keep drawn accents away from the central face on vertical cutaways.
// Place the entire cue once so a camera change never makes the drawing jump.
export function markPosition(t,g){
  if(g.kind==='part1'||g.kind==='part2')return {x:215,y:252,scale:1.15}
  const stock=t.cuts.some(c=>c.kind!=='text'&&c.at<g.end&&c.at+c.duration>g.at)
  // Narrated scenes already carry their own artwork. Keep the additional
  // accents above subjects on cutaways, away from faces and captions.
  if(t.voiceOnly){
    if(!stock&&['heart','speech','question','seed','people'].includes(g.kind))return {x:0,scale:0}
    return {x:g.kind==='kite'?702:195,y:250,scale:1.16}
  }
  if(!stock)return {x:g.kind==='question'?739:506,scale:1.5}
  if(g.kind==='kite')return {x:735,scale:1.26}
  if(g.kind==='question')return {x:798,scale:1.22}
  return {x:206,scale:1.20}
}
