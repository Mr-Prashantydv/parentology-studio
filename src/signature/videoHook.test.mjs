import test from 'node:test'
import assert from 'node:assert/strict'
import {introFrames,withCover,withVideoHook} from './videoHook.mjs'
import {pictureSegments} from './picture.mjs'

const sample=mode=>({videoHook:{file:'hook.mp4',start:84,frames:90,mode},turns:[
  {speaker:'Vimal',duration:2,speed:2,cuts:[{at:0,duration:2}]},
  {speaker:'Navnidhi',duration:4,speed:1,cuts:[{at:1,duration:2,rate:1.5,inPoint:2},{at:3,duration:1}]}
]})

test('the cover runs continuously across turns and original edits can be restored',()=>{
  const p=sample('cover'),before=structuredClone(p)
  const [first,second]=withVideoHook(p).turns
  assert.equal(introFrames(p),0)
  assert.equal(first.cuts.length,1)
  assert.equal(second.cuts[0].inPoint,1)
  assert.equal(second.cuts[1].inPoint,3.5)
  assert.deepEqual(pictureSegments(second,true).map(x=>[x.first,x.last]),[[0,60],[60,90],[90,120]])
  assert.deepEqual(p,before)
})

test('audio intro inserts a standalone clip and preserves speech indexes in the editor',()=>{
  const p=sample('intro')
  assert.equal(withCover(p),p)
  assert.equal(introFrames(p),90)
  const out=withVideoHook(p)
  assert.equal(out.turns[0].duration,3)
  assert.equal(out.turns[0].videoIntro,true)
  assert.deepEqual(out.turns.slice(1),p.turns)
})

test('no hook leaves legacy cuts alone',()=>{
  const p=sample('cover')
  delete p.videoHook
  assert.equal(withVideoHook(p),p)
})
