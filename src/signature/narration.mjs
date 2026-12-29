// One scene painter for browser playback, still-image underlays and native export.
// All positions use the 1080 × 1920 canvas and the source speech clock.
import {paintKitchen} from './kitchen.mjs'

const tau=2*Math.PI
const ink='#142f3c', paper='#ffefce', coral='#f56042', sun='#ffc652'
const clamp=x=>Math.max(0,Math.min(1,x))
function spokenPhrase(t,s){
  // Use the recorded word positions, including the lead-in to the first word.
  if(t.words?.length){
    const stop=/[?!।.,]["”’']?$/u
    let first=0,last=t.words.length
    for(let i=1;i<t.words.length;i++){
      if(!stop.test(t.words[i-1].word))continue
      if(t.words[i].start>s+.00001){last=i;break}
      first=i
    }
    return [t.words.slice(first,last).map(w=>w.word).join(' ').toLowerCase(),t.words[first].start||0]
  }
  const lines=t.text.trim().split(/(?<=[?!।.,])\s+/u)
  const part=clamp(s/t.duration)
  const index=Math.min(lines.length-1,Math.floor(part*lines.length))
  return [lines[index].toLowerCase(),index*t.duration/lines.length]
}
function subject(t,phrase,s){
  if(/\b(hug|embrace|cuddle)\b|गले/.test(phrase))return 'offer'
  if(/\b(sit|baith\w*|beside)\b|बैठ/.test(phrase))return 'beside'
  if(/\b(saath|paas|yahin|comfort|together|love|safe|there)\b|साथ|पास|प्यार/.test(phrase))return 'together'
  if(/\b(cry|crying|tears|upset|angry|afraid|worry|ro raha|sad|tantrum)\b|रो रहा|गुस्सा/.test(phrase))return 'rain'
  if(/\b(sleep|bedtime|night|dream|raat|so jao)\b|नींद|रात/.test(phrase))return 'night'
  if(/\b(child|bachcha|school|learn|grow|practice|plant|seeds?)\b|बच्च|स्कूल/.test(phrase))return 'grow'
  if(/\?|\b(say|says|talk|tell|asking|listen|kaho|bolun|jawab)\b|कहो|बोल/.test(phrase))return 'talk'
  return ['talk','together','grow'][(Math.floor(s/3.8)+(t.index||0))%3]
}

export function paintNarration(ctx,t,s,motion=true){
  if(Array.isArray(t.scenes)){
    // Quantize cue boundaries exactly like the player, native cuts and shot list.
    const frame=seconds=>Math.round(seconds*30/(t.speed||1))
    const now=frame(s)
    const scene=t.scenes.find(c=>Number.isFinite(c?.at)&&Number.isFinite(c.end)&&frame(c.at)<=now&&now<frame(c.end))
    if(scene&&paintKitchen(ctx,scene,s,motion))return
  }
  ctx.save()
  const [phrase,start]=spokenPhrase(t,s)
  const time=motion?s:0,scene=subject(t,phrase,s)
  const arrive=motion?1-Math.pow(1-clamp((s-start)/.46),3):1
  const night=scene==='night', rain=scene==='rain', slow=Math.sin(time*1.7)
  const palette=night?['#182451','#515398','#fdac79']:rain?['#174662','#56a9ae','#b3e0c8']:
    scene==='talk'?['#077474','#53b6aa','#f6dfa4']:['#ee774d','#ffb654','#fff2bc']
  const sky=ctx.createLinearGradient(0,0,0,1250)
  palette.forEach((c,i)=>sky.addColorStop(i/2,c))
  ctx.fillStyle=sky
  ctx.fillRect(0,0,1080,1920)
  function disk(x,y,r,color){
    ctx.fillStyle=color;ctx.beginPath();ctx.arc(x,y,r,0,tau);ctx.fill()
  }
  function shape(color,draw){
    ctx.fillStyle=color;ctx.beginPath();draw();ctx.closePath();ctx.fill()
  }
  function line(color,w,draw){
    ctx.lineCap='round';ctx.lineJoin='round';ctx.lineWidth=w
    ctx.strokeStyle=color;ctx.beginPath();draw();ctx.stroke()
  }
  const star=(x,y,r,color)=>shape(color,()=>{
    ctx.moveTo(x,y-r);ctx.quadraticCurveTo(x,y,x+r*.72,y)
    ctx.quadraticCurveTo(x,y,x,y+r);ctx.quadraticCurveTo(x,y,x-r*.72,y)
    ctx.quadraticCurveTo(x,y,x,y-r)
  })
  const heart=(x,y,r,color)=>{
    ctx.save();ctx.translate(x,y);ctx.scale(r,r)
    shape(color,()=>{ctx.moveTo(0,.85);ctx.bezierCurveTo(-2,-.35,-.58,-1.36,0,-.5)
      ctx.bezierCurveTo(.58,-1.36,2,-.35,0,.85)})
    ctx.restore()
  }
  function hill(y,amp,color,k){
    const drift=Math.cos(time*.52+k)*40
    shape(color,()=>{ctx.moveTo(0,y);ctx.bezierCurveTo(300+drift,y-amp,800+drift,y+amp,1080,y-amp*.36)
      ctx.lineTo(1080,1920);ctx.lineTo(0,1920)})
  }
  function plant(x,y,size,flip,colour,leaf){
    ctx.save();ctx.translate(x,y);ctx.scale(flip*size,size);ctx.rotate(.05*slow)
    line(colour,12,()=>{ctx.moveTo(0,20);ctx.quadraticCurveTo(-24,-95,26,-263)})
    for(let i=0;i<5;i++){
      ctx.save();ctx.translate(i*i*1.3-3,-44-i*49)
      ctx.scale(i%2?-1:1,1);ctx.rotate(-.12*i+.045*Math.sin(3*i+time))
      shape(i%2?colour:leaf,()=>{ctx.moveTo(0,0);ctx.quadraticCurveTo(3,-92,104,-77);ctx.quadraticCurveTo(96,0,0,0)})
      ctx.restore()
    }
    ctx.restore()
  }
  function person(x,y,size,face,body,child=false){
    ctx.save();ctx.translate(x,y);ctx.scale(size*face,size)
    const bob=6*Math.sin(time*2+(child?0:1))
    line(ink,55,()=>{ctx.moveTo(-22,-18);ctx.lineTo(90,-76);ctx.lineTo(132,0)})
    line('#f9eba9',28,()=>{ctx.moveTo(123,0);ctx.lineTo(166,0)})
    ctx.translate(0,bob)
    shape(body,()=>{ctx.moveTo(-105,0);ctx.bezierCurveTo(-136,-276,48,-296,89,-71)
      ctx.quadraticCurveTo(125,7,-105,0)})
    ctx.save();ctx.translate(0,-275);ctx.rotate((child?-.13:.1)+.035*slow)
    disk(0,0,86,ink)
    if(!child)disk(-64,-55,48,ink)
    disk(22,9,70,'#ba6040');disk(48,18,54,'#f3a56c')
    disk(95,16,12,'#f3a56c')
    shape(ink,()=>{ctx.moveTo(-56,14);ctx.lineTo(-46,-50)
      ctx.quadraticCurveTo(31,-117,94,-26);ctx.quadraticCurveTo(61,-35,28,-6)
      ctx.lineTo(12,25);ctx.lineTo(-34,29)})
    disk(19,23,16,'#f3a56c');disk(77,8,6,ink)
    if(!rain)line(ink,4,()=>{ctx.moveTo(70,37);ctx.quadraticCurveTo(80,45,89,36)})
    ctx.restore()
    line('#f3a56c',35,()=>{ctx.moveTo(34,-110);ctx.quadraticCurveTo(74,-62,97,-91)})
    line(child?'#eea529':'#c54235',48,()=>{ctx.moveTo(-21,-156);ctx.quadraticCurveTo(0,-93,55,-92)})
    if(!child&&scene==='offer'){
      ctx.save();ctx.translate(4,-153);ctx.rotate(-.19*arrive)
      line('#f3a56c',29,()=>{ctx.moveTo(57,24);ctx.quadraticCurveTo(110,32,150+arrive*15,6-14*arrive)})
      line('#e04c3f',42,()=>{ctx.moveTo(0,0);ctx.lineTo(80,24)})
      ctx.restore()
    }
    ctx.restore()
  }
  const bump=motion?1-Math.exp(-s*6):1
  disk(540,769+slow*8,386,'#fff6d130')
  disk(540,769+slow*6,345,'#fff6d13c')
  disk(540,769+slow*5,307,night?'#fff0bd':rain?'#b3e4db':'#fff4d2')
  if(night)disk(627,689+slow*5,253,'#414882')
  for(let i=0;i<18;i++){
    const x=45+i*199%990,y=170+i*257%710+Math.sin(i+time)*18
    if(Math.abs(x-540)>300||y<440)star(x,y,12+6*Math.sin(i+time*2),paper)
  }
  hill(1080,219,night?'#374064':'#469c87',0)
  hill(1145,-230,'#21716a',2)
  plant(118,1205,1.1,1,'#184e51','#23796a')
  plant(957,1227,1.23,-1,'#165960','#236660')
  if(rain){
    for(let i=0;i<37;i++){
      const x=30+i*273%1040,y=240+(i*187+time*345)%830
      if(y>690&&Math.abs(x-535)<330)continue
      line('#efffff99',6,()=>{ctx.moveTo(x,y);ctx.lineTo(x-11,y+36)})
    }
    person(480,1119,.92,1,sun,true)
    line(ink,14,()=>{ctx.moveTo(626,937);ctx.lineTo(626,629)})
    ctx.save();ctx.translate(619,688+slow*8);ctx.rotate(-.08)
    shape(coral,()=>{ctx.moveTo(-301,41);ctx.bezierCurveTo(-237,-242,237,-242,301,41)
      for(let i=3;i>0;i--)ctx.quadraticCurveTo(200*i-400,-14,200*i-500,41)})
    shape('#ff9660',()=>{ctx.moveTo(-100,41);ctx.quadraticCurveTo(0,-352,100,41);ctx.quadraticCurveTo(0,-14,-100,41)})
    ctx.restore()
  }else if(scene==='grow'){
    plant(515,1075,1.5+bump*.2,1,'#0c6155','#28a375')
    disk(580,572+slow*19,66,sun)
    for(let i=0;i<9;i++)disk(580+90*Math.cos(i*tau/9+slow*.09),572+slow*19+90*Math.sin(i*tau/9+slow*.09),42,coral)
    person(280,1130,.73,1,sun,true)
  }else{
    const talk=scene==='talk', beside=scene==='beside',offer=scene==='offer'
    person(beside?451:360-24*slow,1116,1.04,1,coral)
    person(beside?684-58*arrive:724+34*(1-bump),1116,.72,beside?1:-1,sun,true)
    if(talk){
      ctx.save();ctx.translate(566,635+12*slow)
      shape('#154554',()=>{ctx.moveTo(-184,130);ctx.lineTo(-137,20);ctx.lineTo(-42,51)})
      ctx.fillStyle='#154554';ctx.beginPath();ctx.ellipse(0,-22,195,113,0,0,tau);ctx.fill()
      for(let i=-1;i<=1;i++)disk(78*i,-22-18*Math.sin(time*4-i),22,i===1?sun:paper)
      ctx.restore()
    }else if(beside){
      disk(562,602+22*arrive,80,'#ffb33a')
      for(let i=0;i<3;i++){
        const x=650+64*i+time*5,y=536+52*i+10*slow
        line(ink,6,()=>{ctx.moveTo(x-28,y);ctx.quadraticCurveTo(x-9,y,x,y+12)
          ctx.quadraticCurveTo(x+9,y,x+28,y-4)})
      }
    }else if(!night){
      heart(564,667+slow*14,(offer?111:85)+slow*8-20*(1-arrive),coral)
      if(offer){
        heart(564,667+slow*14,44+arrive*13,paper)
      }
      for(let i=0;i<6;i++){
        const a=3.32+i*.55,rad=(offer?167:138)+13*slow
        line(coral,10,()=>{ctx.moveTo(564+rad*Math.cos(a),665+rad*Math.sin(a))
          ctx.lineTo(564+(rad+28)*Math.cos(a),665+(rad+28)*Math.sin(a))})
      }
    }
  }
  shape('#113e46',()=>{ctx.moveTo(0,1265);ctx.quadraticCurveTo(539,941,1080,1265);ctx.lineTo(1080,1920);ctx.lineTo(0,1920)})
  hill(1510,218,'#0b303b',1)
  hill(1760,-128,'#0b2932',4)
  plant(57,1920,1.52,1,'#155460','#114550')
  plant(1037,1895,1.8,-1,'#164753','#113e46')
  ctx.restore()
}
