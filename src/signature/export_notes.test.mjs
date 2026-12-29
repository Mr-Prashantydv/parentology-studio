import test from 'node:test'
import assert from 'node:assert/strict'
import {mkdtempSync,readFileSync,rmSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import notes from '../../export_notes.cjs'
import {pictureSegments} from './picture.mjs'

const choice={kind:'vegetable_choice',title:'Gajar ya matar?',at:.5,end:3,items:['carrot','peas']}
const wash={kind:'wash_vegetables',title:'Wash together',at:3,end:3.5}
const closeup={kind:'video',title:'Hands',stockId:'123',at:1,duration:1,rate:.8,inPoint:3}
const turn={speaker:'Navnidhi',text:'Gajar ya matar?',duration:4,speed:2,scenes:[choice,wash],cuts:[closeup]}

async function exported(turns,start=0,stop=Infinity,narrationOnly=true){
  const dir=mkdtempSync(join(tmpdir(),'parentology-notes-'))
  try{
    const path=join(dir,'test')
    await notes({turns,narrationOnly},path,start,stop)
    const csv=readFileSync(path+'.csv','utf8')
    assert.ok(csv.startsWith('\uFEFF"Start","End"'))
    return {rows:csv.trimEnd().split('\r\n').slice(1).map(row=>row.slice(1,-1).split('","')),
      captions:readFileSync(path+'.srt','utf8')}
  }finally{
    rmSync(dir,{recursive:true,force:true})
  }
}

test('Footage interrupts an illustration, then the scene resumes on the source clock',async()=>{
  const {rows,captions}=await exported([turn])
  assert.deepEqual(rows,[
    ['00:00:00,000','00:00:00,267','Navnidhi','Motion graphics','','0.000','2'],
    ['00:00:00,267','00:00:00,500','Navnidhi','Illustration · Gajar ya matar?','','0.533','2'],
    ['00:00:00,500','00:00:01,000','Navnidhi','Hands','123','3.000','0.8'],
    ['00:00:01,000','00:00:01,500','Navnidhi','Illustration · Gajar ya matar?','','2.000','2'],
    ['00:00:01,500','00:00:01,767','Navnidhi','Illustration · Wash together','','3.000','2'],
    ['00:00:01,767','00:00:02,000','Navnidhi','Motion graphics','','3.533','2'],
  ])
  assert.equal(captions,(await exported([{...turn,scenes:[]}])).captions)
})

test('A partial export within a later turn trims media at its own playback rate',async()=>{
  const first={...turn,speaker:'Vimal',duration:1,speed:1,cuts:[],scenes:[]}
  const {rows}=await exported([first,turn],30+18,30+48)
  assert.deepEqual(rows,[
    ['00:00:00,000','00:00:00,400','Navnidhi','Hands','123','3.080','0.8'],
    ['00:00:00,400','00:00:00,900','Navnidhi','Illustration · Gajar ya matar?','','2.000','2'],
    ['00:00:00,900','00:00:01,000','Navnidhi','Illustration · Wash together','','3.000','2'],
  ])
})

test('A manual cut across both scenes appears once. Touching cuts leave no sliver.',()=>{
  const cuts=[{kind:'image',at:1.001,duration:2.6},{...closeup,at:0}]
  const segments=pictureSegments({...turn,cuts},true)
  assert.deepEqual(segments.map(s=>[s.first,s.last,s.cut?.kind,s.scene]),[
    [0,15,'video',undefined],[15,54,'image',undefined],[54,60,undefined,undefined]
  ])
  assert.equal(cuts[0].kind,'image')
})

test('Presenter and ordinary narration exports keep their original fallback labels',async()=>{
  const presenter=await exported([turn],0,Infinity,false)
  assert.deepEqual(presenter.rows.map(r=>r[3]),['Navnidhi','Hands','Navnidhi'])
  const narration=await exported([{...turn,scenes:undefined}])
  assert.deepEqual(narration.rows.map(r=>r[3]),['Motion graphics','Hands','Motion graphics'])
})

test('Unrecognized, invalid or subframe cues do not split the fallback picture',async()=>{
  const scenes=[null,{kind:'unknown',at:0,end:1},{...choice,at:2,end:2.001}]
  const {rows}=await exported([{...turn,scenes,cuts:[]}])
  assert.deepEqual(rows.map(r=>r[3]),['Motion graphics'])
})
