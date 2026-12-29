import {clamp,ease,hookFrames} from './plan.mjs'

// The browser and native compositor both paint this small upper band. Use the
// loaded fonts to measure the quote, preserving case, punctuation and matras.
export const bandHeight=390
const font=size=>`800 ${size}px ReelSans, ReelHindi, "Noto Sans Devanagari", sans-serif`

export function hookLayout(ctx,quote){
  ctx.save()
  ctx.font=font(100)
  const width=text=>ctx.measureText(text).width
  const words=quote.trim().split(/\s+/).flatMap(word=>{
    // An unusually long unspaced token should not shrink an entire title.
    const parts=Math.min(3,Math.ceil(width(word)/2100))
    if(parts<2)return [word+' ']
    const glyphs=Array.from(new Intl.Segmenter('hi').segment(word),g=>g.segment)
    return Array.from({length:parts},(_,i)=>
      glyphs.slice(Math.round(i*glyphs.length/parts),Math.round((i+1)*glyphs.length/parts)).join('')+(i===parts-1?' ':''))
  })
  let best
  for(let count=1;count<=Math.min(3,words.length);count++){
    const rows=[]
    let start=0
    for(let left=count;left>1;left--){
      const target=width(words.slice(start).join('').trim())/left
      let line=words[start++]
      while(start<=words.length-left){
        const next=line+words[start]
        if(Math.abs(width(line.trim())-target)<=Math.abs(width(next.trim())-target))break
        line=next
        start++
      }
      rows.push(line.trim())
    }
    rows.push(words.slice(start).join('').trim())
    const size=Math.min([0,88,76,51][count],86400/Math.max(1,...rows.map(width)))
    // Prefer fewer lines unless the extra break has a real legibility benefit.
    const score=size-4*(count-1)
    if(!best||score>best.score)best={rows,size,score}
  }
  ctx.restore()
  return best
}

export function paintHook(ctx,{rows,size},frame,motion){
  ctx.save()
  const shade=ctx.createLinearGradient(0,0,0,bandHeight)
  shade.addColorStop(0,'#0b0915d9')
  shade.addColorStop(.65,'#0b0915ba')
  shade.addColorStop(1,'#0b091500')
  if(motion)ctx.globalAlpha*=clamp((hookFrames-frame)/6)
  ctx.fillStyle=shade
  ctx.fillRect(0,0,1080,bandHeight)
  ctx.textAlign='center'
  ctx.textBaseline='alphabetic'
  ctx.font=font(size)
  ctx.shadowColor='#070512cf'
  ctx.shadowBlur=9
  ctx.shadowOffsetY=3
  const center=170+(motion?8*(1-ease(frame/7)):0)
  for(const [index,line] of rows.entries()){
    const y=center+size*(.34+1.23*(index-(rows.length-1)/2))
    ctx.fillStyle=index===rows.length-1?'#ffdb80':'#fff8ed'
    ctx.fillText(line,520,y)
  }
  ctx.restore()
}
