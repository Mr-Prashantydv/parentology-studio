// Native export companion to Overlay.jsx and Marks.jsx, in 1080 x 1920 space.
import {createRequire} from 'node:module'
import {fileURLToPath} from 'node:url'
import {captionGroups,clamp,ease,markPosition,openingFrame} from './plan.mjs'
import {hookLayout,paintHook} from './hook.mjs'

const require=createRequire(import.meta.url)
const {GlobalFonts,Path2D}=require('@napi-rs/canvas')
for(const [file,name] of [['anton','ReelDisplay'],['dm-sans','ReelSans'],['fraunces','ReelStory']]){
  GlobalFonts.registerFromPath(fileURLToPath(new URL('./fonts/'+file+'.woff2',import.meta.url)),name)
}
GlobalFonts.registerFromPath(require.resolve('@fontsource/noto-sans-devanagari/files/noto-sans-devanagari-devanagari-800-normal.woff2'),'ReelHindi')

const ink='#fff8ed',rad=Math.PI/180
const star='M0 -46 Q5 -4 39 0 Q4 4 0 46 Q-3 4 -41 0 Q-3 -4 0 -46'
const faces={anton:'ReelDisplay',sans:'ReelSans',serif:'ReelStory'}
const paths=new Map()
function shape(d){
  if(!paths.has(d))paths.set(d,new Path2D(d))
  return paths.get(d)
}

function symbol(ctx,kind,t,c){
  const f=ease(t/.43)
  const path=(d,color=ink,w=5,progress=1,len=450)=>{
    if(progress<=0)return
    ctx.strokeStyle=color
    ctx.lineWidth=w
    if(progress<1)ctx.setLineDash([progress*len,2000])
    ctx.stroke(shape(d))
    if(progress<1)ctx.setLineDash([])
  }
  const fill=(d,color)=>{ctx.fillStyle=color;ctx.fill(shape(d))}
  const circle=(x,y,r,color)=>{
    ctx.beginPath();ctx.arc(x,y,r,0,2*Math.PI);ctx.fillStyle=color;ctx.fill()
  }
  const shift=(x,y,z=1,a=0)=>{ctx.save();ctx.translate(x,y);ctx.rotate(a*rad);ctx.scale(z,z)}
  const sparkle=(x,y,z,color,a)=>{shift(x,y,z,a);fill(star,color);ctx.restore()}
  switch(kind){
    case 'part1':case 'part2':{
      const pill='M-49 -44H49A44 44 0 0 1 49 44H-49A44 44 0 0 1-49 -44Z'
      fill(pill,'#102632')
      path(pill,ink,3)
      ctx.textAlign='center'
      ctx.font='800 44px ReelSans'
      for(const n of [1,2]){
        const active=kind==='part'+n,x=n===1?-40:40
        circle(x,0,34,active?'#ffcd5e':'#102632')
        ctx.fillStyle=active?'#102632':ink
        ctx.fillText(String(n),x,15)
      }
      break
    }
    case 'kite':
      path('M-424 42 C-227 89 -256 -64 -137 -3 C-88 24 -198 42 -142 4 Q-90 -39 0 2',ink,3.2)
      shift(0,Math.sin(t*4)*8,1,14+10*Math.cos(t*4))
      fill('M-2 -80 L63 -11 L0 63 L-61 -11Z','#f83547')
      path('M-2 -80 L63 -11 L0 63 L-61 -11Z',ink,3)
      fill('M-2 -78 L0 63 L-60 -11Z','#ff6055')
      path('M-2 -78 L0 62 M-58 -10 Q-7 -67 60 -11',ink,2.5)
      fill('M-22 37 L20 37 L0 61Z','#ffcc57')
      sparkle(0,-12,.45,ink);ctx.restore()
      sparkle(100,-38,.35,'#ffcf57');sparkle(-80,-51,.22,ink)
      break
    case 'question':
      ctx.rotate(13*rad)
      path('M-41 -36 Q-38 -90 3 -89 C50 -86 60 -34 13 -14 Q-4 -6 -7 19',c,12,f,240)
      circle(-9,47,9*ease((t-.14)/.17),ink)
      for(let i=0;i<3;i++){
        ctx.beginPath();ctx.moveTo(44+i*4,-63+i*20);ctx.lineTo(53+24*f,-91+34*i)
        ctx.lineWidth=4;ctx.strokeStyle=ink;ctx.stroke()
      }
      break
    case 'clock':
      ctx.beginPath();ctx.arc(0,0,53,0,f*2*Math.PI);ctx.strokeStyle=ink;ctx.lineWidth=5;ctx.stroke()
      circle(0,0,7,c)
      shift(0,0,1,-37);path('M0 0 V-28',c);ctx.restore()
      shift(0,0,1,t*295);path('M0 0 V-41');ctx.restore()
      for(let i=0;i<3;i++)path('M'+(-117+12*i)+' '+(i*14-18)+'H-69',c,3.5,f,48)
      break
    case 'people':
      for(const i of [-1,1,0]){
        shift(i*58,i?0:18,i?1:.67)
        const col=i?ink:c
        ctx.beginPath();ctx.arc(0,-33,15,0,2*Math.PI*f);ctx.strokeStyle=col;ctx.lineWidth=5;ctx.stroke()
        path('M-28 31 Q-32 -7 0 -7 Q28 -8 28 31',col,5,f,120)
        ctx.restore()
      }
      path('M-106 40 Q-31 60 99 36',c,3,f,215)
      sparkle(94,-53,.29,c)
      break
    case 'broken':
    case 'heart': {
      const z=kind==='heart'?1+.1*Math.sin(t*7):1
      ctx.scale(z,z)
      path('M-3 41 C-130 -33 -41 -84 0 -44 C43 -91 117 -23 -3 41Z',ink,6,f,355)
      if(kind==='broken')path('M-3 -41 L13 -16 L-12 0 L5 13 L-10 46',c,6,ease((t-.27)/.22),126)
      else {sparkle(64,-46,.47,c);sparkle(-76,-9,.31,c)}
      break
    }
    case 'book':
      path('M-64 -37 Q-15 -41 0 -19 Q22 -40 63 -37 L63 27 Q31 19 0 38 Q-28 21 -64 28Z M0 -17 L0 34',ink,5,f,455)
      path('M-45 -15 L-22 -12 M-45 0 L-22 2',c,4,ease((t-.21)/.36),26)
      break
    case 'check':
      for(const i of [-1,0,1]){
        shift(i*64,0)
        ctx.beginPath();ctx.roundRect(-22,-25,46,49,6);ctx.strokeStyle=ink;ctx.lineWidth=3.7;ctx.stroke()
        path('M-11 0 L0 11 L24 -17',c,6,ease((t-(i+1)*.13)/.24),55)
        ctx.restore()
      }
      break
    case 'speech':
      path('M-66 32 Q-80 -14 -63 -34 Q-31 -59 34 -48 Q79 -44 72 0 Q73 35 34 38 L-6 38 L-39 61 L-34 37 Q-56 40 -66 32Z',ink,5,f,435)
      for(const i of [-1,0,1])circle(i*28,-5+6*Math.sin(t*9-i),7,c)
      break
    case 'seed':
      path('M-48 44 Q-2 33 48 44 M0 37 Q6 -19 -23 -40',ink,5,f,110)
      path('M1 9 Q11 -49 61 -43 Q51 3 1 9Z M-4 -13 Q-50 -9 -59 -62 Q-11 -64 -4 -13Z',c,5,f,190)
      break
    default:
      for(const i of [-1,0,1])sparkle(i*62,i*i*31-18,i ? .55 : 1,i?ink:c,t*14)
  }
}

function mark(ctx,g,t,s,color,top){
  const elapsed=(s-g.at)/t.speed,left=(g.end-s)/t.speed
  const u=clamp(elapsed/.24)
  const placement=markPosition(t,g)
  const z=(1+(u-1)**2*(2.35*u-1))*ease(left/.17)*placement.scale
  if(z<.01)return
  ctx.save()
  ctx.translate(placement.x,(placement.y??top-342)+8*Math.sin(4*elapsed)+33*(1-ease(elapsed/.28)))
  ctx.scale(z,z);ctx.rotate(rad*(-4+2.5*Math.cos(4*elapsed)))
  ctx.shadowColor='#0a071b99';ctx.shadowBlur=6;ctx.shadowOffsetY=4
  symbol(ctx,g.kind,elapsed,color)
  ctx.restore()
}

function paintRows(ctx,p,group){
  const single=group.rows.length===1
  return group.rows.map(row=>{
    const big=group.hero&&row.includes(group.focus)
    const family=big?(p.font||(group.italic?'serif':'anton')):'sans'
    const text=row.map(w=>family==='anton'?w.word.toUpperCase():w.word)
    const font=size=>size+'px '+(faces[family]||faces.sans)+', ReelHindi'
    ctx.font=font(100)
    const size=Math.min(big?(p.style==='Punchy'?139:125):single?93:78,82000/Math.max(1,ctx.measureText(text.join(' ')).width))
    ctx.font=font(size)
    const space=ctx.measureText(' ').width
    const tokens=row.map((w,i)=>({
      text:text[i],start:w.start,width:ctx.measureText(text[i]).width,
      emphasis:p.style!=='Clean'&&group.highlights.includes(w)
    }))
    const width=tokens.reduce((n,w)=>n+w.width+space,-space)
    return {big,font:font(size),tokens,size,space,width,height:1.23*size}
  })
}

function caption(ctx,p,t,s,color,top,group,rows){
  const height=rows.reduce((n,r)=>n+r.height+9,-9)
  let y=top-height/2
  ctx.textAlign='center';ctx.textBaseline='alphabetic'
  for(const [j,r] of rows.entries()){
    const entry=p.motion ? ease(((s-group.start)/t.speed+.055-j*.026)/.18) : 1
    ctx.save()
    const scale=.965+.035*entry
    ctx.translate(518,y+r.height/2+(1-entry)*27)
    ctx.scale(scale,scale);if(r.big)ctx.rotate(-1.3*entry*rad)
    ctx.font=r.font
    let x=-r.width/2
    for(const w of r.tokens){
      const elapsed=(s-w.start)/t.speed
      const pop=p.motion ? Math.sin(Math.PI*clamp((elapsed+.03)/.21)) : 0
      ctx.save()
      ctx.translate(x+w.width/2,-4.8*pop);ctx.scale(1+.025*pop,1+.025*pop)
      ctx.shadowColor='#090514d7';ctx.shadowBlur=13;ctx.shadowOffsetY=5
      ctx.fillStyle=w.emphasis?color:ink
      ctx.fillText(w.text,0,r.size*(r.big&&r.font.includes('ReelDisplay') ? .43 : .35))
      if(w.emphasis&&(r.big||rows.length===1)&&p.motion&&elapsed>0){
        ctx.shadowColor='transparent';ctx.shadowBlur=0
        ctx.translate(-.49*w.width,r.height/2-12);ctx.scale(.98*w.width/320,22/24)
        ctx.setLineDash([550*ease(elapsed/.16),1200])
        ctx.strokeStyle=color;ctx.lineWidth=6.5
        ctx.stroke(shape('M1 10 Q127 0 319 7 Q164 6 96 17'))
      }
      ctx.restore()
      x+=w.width+r.space
    }
    ctx.restore()
    y+=r.height+9
  }
}

export function makePainter(ctx,p){
  const cache=new Map(),lines=new WeakMap()
  let hook
  const y=Math.min(.75,Math.max(.59,p.captionY??.716))
  const top=y*1920
  const shade=ctx.createLinearGradient(0,0,0,1920)
  for(const [stop,color] of [[y-.28,'#00000000'],[y-.17,'#08071327'],[y-.06,'#0c071986'],[y+.05,'#0c0917b9'],[1,'#0c0b155c']]){
    shade.addColorStop(stop,color)
  }
  return function paint(t,s,frames){
    ctx.save();ctx.lineJoin='round';ctx.lineCap='round'
    const key=t.index??t
    if(!cache.has(key))cache.set(key,captionGroups(t,t.words||[],p.style))
    const group=cache.get(key).findLast(row=>row.start<=s+t.speed/60)
    const hue=p.palette||['#ff5b5d','#69e2f5','#ffcf57']
    const part=(t.from+30*(group?.start??s)/t.speed)/Math.max(1,frames)
    const color=!p.palette&&p.accent&&p.accent!=='#ffcb50'?p.accent:
      part<.15?hue[0]:part>.79?hue[2]:group?.italic||part>.4&&part<.62?hue[0]:hue[1]
    if(p.style!=='Off'){
      ctx.fillStyle=shade;ctx.fillRect(0,Math.floor(top-.28*1920),1080,1920)
    }
    const frame=openingFrame(p,t,s)
    if(frame!==null){
      hook??=hookLayout(ctx,p.openingHook)
      paintHook(ctx,hook,frame,p.motion)
    }else{
      const g=p.motion&&t.graphics?.findLast(v=>v.at<=s&&s<v.end)
      if(g)mark(ctx,g,t,s,color,top)
    }
    if(p.style!=='Off'&&group){
      if(!lines.has(group))lines.set(group,paintRows(ctx,p,group))
      caption(ctx,p,t,s,color,top,group,lines.get(group))
    }
    ctx.restore()
  }
}
