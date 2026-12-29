import test from 'node:test'
import assert from 'node:assert/strict'
import {createCanvas} from '@napi-rs/canvas'
import {paintNarration} from './narration.mjs'

const choice={at:1.5,end:4.2,kind:'vegetable_choice',items:['carrot','peas']}
const wash={...choice,at:4.2,end:5.8,kind:'wash_vegetables'}
const turn={text:'Which one?',duration:6}
function pixels(s,scenes,motion=true,speed=1){
  const canvas=createCanvas(108,192),ctx=canvas.getContext('2d')
  ctx.scale(.1,.1)
  const before=ctx.getTransform()
  paintNarration(ctx,{...turn,scenes,speed},s,motion)
  assert.deepEqual(ctx.getTransform(),before)
  const rgba=ctx.getImageData(0,0,108,192).data
  assert.ok(rgba.every((v,i)=>i%4!==3||v===255),'The whole frame must be opaque')
  return Buffer.from(rgba)
}

test('Produce scenes take over only inside their frame interval',()=>{
  const scenes=[choice,wash]
  for(const s of [0,44/30,5.8,5.99])assert.ok(pixels(s,scenes).equals(pixels(s)))
  assert.ok(!pixels(1.5,scenes).equals(pixels(1.5)))
  assert.ok(pixels(4.2,scenes).equals(pixels(4.2,[wash])))
  assert.ok(!pixels(4.2,scenes).equals(pixels(4.2)))
  assert.ok(pixels(2,[null,{...choice,kind:'unknown'}]).equals(pixels(2)))
})

test('Round non-integer timing to video frames and clamp a slightly early first frame',()=>{
  for(const speed of [.9,1,1.3]){
    const step=speed/30
    const cue={...choice,at:35.3*step,end:66.6*step}
    assert.ok(pixels(34*step,[cue],true,speed).equals(pixels(34*step)))
    assert.ok(pixels(35*step,[cue],true,speed).equals(pixels(choice.at,[choice])))
    assert.ok(!pixels(66*step,[cue],true,speed).equals(pixels(66*step)))
    assert.ok(pixels(67*step,[cue],true,speed).equals(pixels(67*step)))
  }
})

test('Motion is reproducible from local elapsed time and respects the motion switch',()=>{
  for(const scene of [choice,wash]){
    const a=scene.at+.2,b=scene.at+.6
    assert.ok(!pixels(a,[scene]).equals(pixels(b,[scene])))
    assert.ok(pixels(a,[scene],false).equals(pixels(b,[scene],false)))
    assert.ok(pixels(a,[scene]).equals(pixels(.2,[{...scene,at:0}])))
  }
})

test('Both illustrations draw the selected produce and have a safe fallback',()=>{
  const kinds=['carrot','peas','apple','orange','tomato','broccoli','banana','potato','cucumber','greens']
  for(const scene of [choice,wash]){
    const render=items=>pixels(scene.at+.7,[{...scene,items}],false)
    const unique=new Set(kinds.map(item=>render([item]).toString('base64')))
    assert.equal(unique.size,kinds.length)
    assert.ok(!render(['peas','carrot']).equals(render(['carrot','peas'])))
    assert.ok(render(['other']).equals(render([])))
    assert.ok(render(null).equals(render(['greens'])))
  }
})
