import test from 'node:test'
import assert from 'node:assert/strict'
import {createCanvas} from '@napi-rs/canvas'
import {captionGroups,framing,hostCamera,openingFrame,markPosition} from './plan.mjs'
import {bandHeight,hookLayout,paintHook} from './hook.mjs'
import {makePainter} from './draw.mjs'
import {paintNarration} from './narration.mjs'

test('Narration scenes cover the whole frame and animate without footage or portraits',()=>{
  const canvas=createCanvas(108,192),ctx=canvas.getContext('2d')
  ctx.scale(.1,.1)
  const frames=new Set()
  for(const text of ['Tears','Together','School','Night','What?','Pause','Hug','Beside']){
    for(const s of [0,1.3,3.99]){
      ctx.clearRect(0,0,1080,1920)
      paintNarration(ctx,{text,duration:4},s)
      const rgba=ctx.getImageData(0,0,108,192).data
      assert.ok(rgba.every((v,i)=>i%4!==3||v===255))
      frames.add(canvas.toBuffer('image/png').toString('base64'))
    }
  }
  assert.ok(frames.size>=21)
})

test('Speech timestamps choose the illustration. Extra marks stay clear of the subject.',()=>{
  const canvas=createCanvas(108,192),ctx=canvas.getContext('2d')
  ctx.scale(.1,.1)
  const t={voiceOnly:true,cuts:[],duration:3,text:'Hug, sit?',words:[{word:'Hug,',start:0},{word:'sit?',start:2.3}]}
  function still(s){
    paintNarration(ctx,t,s,false)
    return canvas.toBuffer('image/png')
  }
  assert.deepEqual(still(0),still(2.2))
  assert.notDeepEqual(still(2.2),still(2.3))
  const g={kind:'heart',at:0,end:1}
  assert.equal(markPosition(t,g).scale,0)
  t.cuts=[{kind:'video',at:0,duration:2}]
  assert.ok(markPosition(t,g).y<350)
})

const turn={
  text:'Listen first. Give बच्चे your full attention.',
  duration:3.6,speed:1.3,cuts:[],width:1920,height:1080,
  graphics:[{kind:'heart',at:.3,end:2.7,focus:6}]
}
const exact=turn.text.split(' ').map((word,i)=>({word:word.replace(/\.$/,''),start:i*.48,end:i*.48+.33}))

test('Opening quote uses the first 66 output frames, including short speaker turns',()=>{
  const p={openingHook:'What should I say?'}
  for(const openingHook of [undefined,'','   ',null,42]){
    assert.equal(openingFrame({openingHook},{from:0,speed:1},0),null)
  }
  for(const [from,speed,end] of [[0,1.3,13],[13,.95,36],[36,1.15,73],[73,1,88]]){
    for(let i=from;i<end;i++){
      assert.equal(openingFrame(p,{from,speed},(i-from)*speed/30),i<66?i:null)
    }
  }
})

test('Mixed-language quotes keep the original words and fit the upper band',()=>{
  const ctx=createCanvas(1080,1920).getContext('2d')
  for(const quote of ['Why?', '‘Chup ho jao’ ki jagah kya bolun?', 'बच्चे को “stop crying” कहने से पहले क्या करें?',
    'What happens when you miss the first sign that a child is trying to tell you?', 'W'.repeat(78)]){
    const layout=hookLayout(ctx,quote)
    assert.equal(layout.rows.join(quote.includes(' ')?' ':''),quote)
    assert.ok(layout.rows.length<=3&&layout.size>=31)
    const calls=[]
    ctx.fillText=(line,x,y)=>{
      const m=ctx.measureText(line)
      assert.ok(x-m.width/2>=80&&x+m.width/2<=960)
      assert.ok(y-m.actualBoundingBoxAscent>=45&&y+m.actualBoundingBoxDescent<bandHeight-80)
      calls.push(line)
    }
    paintHook(ctx,layout,0,true)
    assert.deepEqual(calls,layout.rows)
  }
})

test('Native export keeps captions intact, suppresses competing marks and restores them on frame 66',()=>{
  const openingHook='Can I help?'
  const t={...turn,from:0,speed:1,index:0}
  const shot=(frame,openingHook,graphics=t.graphics)=>{
    const canvas=createCanvas(360,640),ctx=canvas.getContext('2d')
    ctx.scale(1/3,1/3)
    makePainter(ctx,{openingHook,motion:true,style:'Punchy'})({...t,graphics},frame/30,108)
    return canvas.data()
  }
  const band=360*bandHeight/3*4
  assert.ok(shot(0,openingHook).subarray(0,band).some(Boolean))
  assert.ok(!shot(0).subarray(0,band).some(Boolean))
  assert.deepEqual(shot(20,openingHook).subarray(band),shot(20,undefined,[]).subarray(band))
  assert.deepEqual(shot(20,''),shot(20))
  assert.deepEqual(shot(66,openingHook),shot(66))
  assert.ok(!shot(66,openingHook).equals(shot(66,undefined,[])))
})

test('Captions always use the script, even with missing or incomplete timestamps',()=>{
  for(const words of [exact,[],exact.slice(1)]){
    const groups=captionGroups(turn,words,'Highlight')
    const shown=groups.flatMap(g=>g.rows.flat())
    assert.equal(shown.map(w=>w.word).join(' '),turn.text)
    assert.ok(shown.every((w,i)=>w.start>=0&&w.start<turn.duration&&(!i||w.start>shown[i-1].start)))
    if(words===exact) assert.deepEqual(shown.map(w=>w.start),exact.map(w=>w.start))
  }
})

test('One-based caption direction overrides preserve word order and emphasis',()=>{
  const custom={...turn,captionBreaks:[1,3,5],heroes:[4],emphasis:[2,6]}
  const groups=captionGroups(custom,exact,'Highlight')
  assert.deepEqual(groups.map(g=>g.start),[0,.96,1.92])
  assert.deepEqual(groups.map(g=>g.hero),[false,true,false])
  assert.equal(groups[1].focus.word,'बच्चे')
  assert.deepEqual(groups.flatMap(g=>g.highlights.map(w=>w.word)),['first.','full'])
  assert.equal(captionGroups(custom,exact,'Clean').some(g=>g.hero),false)
})

test('Full-bleed framing keeps edge subjects visible and cuts cameras on the original clock',()=>{
  for(const focusX of [0,.5,1])for(const width of [480,1080,1920])for(const z of [1,1.14,1.28]){
    const box=framing({width,height:1920,focusX,focusY:focusX},z)
    assert.ok(box.left<=0&&box.top<=0)
    assert.ok(box.width+box.left>=1079.99&&box.height+box.top>=1919.99)
  }
  const t={...turn,camera:[{at:0,zoom:1,focusX:.43},{at:1.3,zoom:1.12,focusX:.55}]}
  assert.equal(hostCamera(t,1.29,true).height,1920)
  assert.ok(Math.abs(hostCamera(t,1.3,true).height-1920*1.12)<.01)
  assert.deepEqual(hostCamera(turn,0,false),hostCamera(turn,1.1,false))
})
