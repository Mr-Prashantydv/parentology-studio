import React,{useState,useRef,useEffect} from 'react'
import {Check,Clapperboard,Download,ArrowRight,LoaderCircle} from 'lucide-react'
import {labels,stamp} from './tools'
import ModelPicker from './ModelPicker'
import {lookNames} from './studioPortrait'

export function CreativeReview({report,seek}){
 if(!report||!Array.isArray(report.cues)||!Array.isArray(report.changes)||!Array.isArray(report.checks))return null
 return <details className="creativeReview">
  <summary>Creative review <small>{report.checks.length?report.checks.length+' to check':'View notes'}</small></summary>
  <p>At export · {report.cards} HyperFrames {report.cards===1?'scene':'scenes'} · longest hold {report.longestHold}s</p>
  {report.checks.map((v,i)=><p className="reviewCheck" key={i}>{String(v)}</p>)}
  {report.cues.map((cue,i)=>Number.isInteger(cue?.at)&&<div key={i} className="reviewCue">
    {seek?<button onClick={()=>seek(cue.at)} aria-label={'Go to '+cue.label+' at '+stamp(cue.at)}>{stamp(cue.at)}</button>:<time>{stamp(cue.at)}</time>}
    <span>{String(cue.label)}</span></div>)}
  {report.changes.length>0&&<><b>Editor changes</b>{report.changes.map((item,i)=><p key={i}>{String(item)}</p>)}</>}
  <p>Timing and script checks run locally. Add viewer results in Insights after publishing.</p>
 </details>
}

export function OutputReview({outputs,openEditor}){
 const [selected,setSelected]=useState(0)
 const current=outputs[selected]||outputs[0],paired=outputs.length===2
 if(!current)return <p>This video is no longer saved.</p>
 return <>
  {paired&&<>
   <div className="openingSwitch" role="group" aria-label="Choose opening">
    {outputs.map((item,i)=><button key={item.id} aria-pressed={i===selected}
     onClick={()=>setSelected(i)}>{item.opening}</button>)}
   </div>
   <p>Picture changes for the first {current.openerSeconds} seconds. Sound and captions stay the same.</p>
  </>}
  <video key={current.id} className="cutPreview" aria-label={current.opening||'Finished cut'} src={current.url} controls playsInline preload="auto"/>
  <div className="row outputActions">
   {openEditor&&<button className="primary" onClick={openEditor}>{paired?'View results':'Open in editor'}<ArrowRight/></button>}
   <a className="btn" href={current.url} download><Download/>{current.opening} MP4</a>
  </div>
  {current.subtitles&&<div className="row"><a href={current.subtitles} download>Subtitles</a><a href={current.shots} download>Shot list</a></div>}
 </>
}

export default function MakeReel({api,source,provider,model,onRun,onFinish,initial,close}){
 const [run,setRun]=useState(initial),[mode,setMode]=useState('automatic')
 const [discover,setDiscover]=useState(true),[err,setErr]=useState('')
 const [alt,chooseAlt]=useState(provider==='codex'?'claude':'codex'),[waiting,W]=useState(false)
 const [backup,setBackup]=useState('')
 const guard=useRef(false)
 function receive(next){setRun(next);onRun(next)}
 useEffect(()=>{
  if(run?.status!=='working')return
  let off=false,timer
  async function poll(){
   try{
    const next=await api('productions/'+run.id)
    if(!off){setErr('');receive(next)}
   }catch(e){if(!off){setErr('Reconnecting to this reel…');timer=setTimeout(poll,2500)}}
  }
  timer=setTimeout(poll,850)
  return ()=>{off=true;clearTimeout(timer)}
 },[run])
 async function send(action,extra={}){
  if(guard.current)return
  guard.current=true;W(true);setErr('')
  try{
   const next=run?await api('productions/'+run.id+'/decision',{action,token:run.approval?.token,confirmed:action==='approve',...extra}):
    await api('productions',{...source,mode,webResearch:mode==='assisted',voice:'presenter',provider,model:mode==='assisted'?model:'',editStyle:'signature',discover,quality:'1080'})
   receive(next)
   if(next.status==='cancelled')close()
  }catch(e){setErr(e.message)}
  finally{guard.current=false;W(false)}
 }
 const a=run?.approval,status=run?.status
 const stop=<button disabled={waiting} onClick={()=>send('cancel')}>Stop this run</button>
 return <div className="maker">
 {!run?<><p className="lead">{source.title||'New episode'}</p>
 <p>Make a new vertical edit from these lines. Your original stays intact. The studio reuses matching presenter takes and available Magnific clips.</p>
 <details className="more"><summary>Planning options</summary>
 <label className="discover"><input type="checkbox" checked={mode==='assisted'} onChange={e=>setMode(e.target.checked?'assisted':'automatic')}/> Plan with {labels[provider]} · approve each agent</label>
 <label className="discover"><input type="checkbox" checked={discover} onChange={e=>setDiscover(e.target.checked)}/> Offer Magnific searches for missing footage</label>
 </details>
 {source.studioLook&&<p>Studio · {lookNames[source.studioLook]} · 9:16</p>}
 <p>Every new HeyGen take, stock request or model call needs approval.</p>
 <button className="primary full" disabled={waiting} onClick={()=>send('start')}><Clapperboard/>Start reel</button></>:<>
 <div className="row"><b>{run.title}{run.voice==='narration'?' · Voice only':run.studioLook?' · '+lookNames[run.studioLook]:''}</b>{status==='working'&&<LoaderCircle className="spin"/>}</div>
 {status==='working'&&<><p>{run.message}</p><div className="meter"><i style={{width:(run.percent?65+run.percent*.34:run.route.length*14+7)+'%'}}/></div><p>You can close this window. Keep the studio running.</p></>}
 {a&&<div className="permit" key={a.token}><h3>{a.title}</h3><p>{a.detail}</p>{a.excerpt&&<blockquote>{a.excerpt}</blockquote>}<p>{a.billing}</p>
 <button className="primary full" disabled={waiting} onClick={()=>send('approve')}>{a.action}<ArrowRight/></button>
 {a.skip&&<button className="btn full" disabled={waiting} onClick={()=>send('skip')}>{a.skip}</button>}
 {a.upload&&<label className="btn full">Use a recording instead<input type="file" hidden accept="video/mp4,video/webm" onChange={async e=>{
 const file=e.target.files?.[0];if(!file||waiting)return
 try{W(true);const form=new FormData();form.append('file',file);form.append('role','speaker')
 const result=await api('upload',form);await send('upload',{file:result.file})}catch(e){setErr(e.message)}finally{W(false)}
 }}/></label>}{stop}</div>}
 {status==='failed'&&<><p role="alert">{run.issue}</p>
 {['stock','license'].includes(run.stage)&&<button disabled={waiting} className="dark full" onClick={()=>send('skip')}>Finish with saved footage</button>}
 {['director','research','creative'].includes(run.stage)&&<>
 <button disabled={waiting} className="dark full" onClick={()=>send('local')}>Continue with local planning</button>
 {run.mode==='assisted'&&<><label>Backup provider<select aria-label="Backup provider" value={alt} onChange={e=>{chooseAlt(e.target.value);setBackup('')}}>
 {Object.entries(labels).map(([v,label])=><option key={v} value={v}>{label}</option>)}</select>
 </label><ModelPicker key={alt} api={api} provider={alt} model={backup} onChange={setBackup}/>
 <button className="btn" disabled={waiting} onClick={()=>send('switch',{provider:alt,model:backup})}>Review switch</button></>}</>}
 <button disabled={waiting} className="btn full" onClick={()=>send('resume')}>Resume with approval checks</button>{stop}</>}
 {status==='done'&&<><h3><Check size={17}/> {run.outputs?.length===2?'Both cuts are ready':'Your cut is ready'}</h3>
 <OutputReview outputs={run.outputs?.length?run.outputs:[run.output]} openEditor={()=>onFinish(run)}/>
 <CreativeReview report={run.creativeReview}/>
 {run.counts&&run.outputs?.length!==2&&<p>{run.counts.shots} cutaways · {run.counts.graphics} motion cues · {run.counts.sources} sources</p>}
 {Array.from(new Set(run.warnings)).slice(0,4).map(w=><p key={w}>{w}</p>)}
 </>}
 </>}
 {err&&<p role="alert">{err}</p>}
 </div>
}
