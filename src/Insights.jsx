import React,{useState} from 'react'
import {Clapperboard,Play} from 'lucide-react'

const windows=[[24,'24 hours'],[72,'72 hours'],[168,'7 days']]
const fields=[['reach','Accounts reached'],['watch','Avg. watch (s)'],['skip','Skip rate (%)'],['saves','Saves'],['shares','Shares']]
const snapshot=(x,hours)=>x.insights?.find(row=>row.hours===hours)
const format=(value,suffix='')=>value==null?'—':value.toLocaleString(undefined,{maximumFractionDigits:2})+suffix
const perThousand=(row,key)=>row?.[key]==null?'—':format(1000*row[key]/row.reach)

function Results({exports,hours}){
 const rows=exports.map(x=>snapshot(x,hours))
 if(!rows.some(Boolean))return <p>No results for this window. Enter the numbers from your published reel.</p>
 const measures=[
  ['Reach',r=>format(r?.reach)],
  ['Avg. watch',r=>format(r?.watch,'s')],
  ['Skip rate',r=>format(r?.skip,'%')],
  ['Saves / 1k',r=>perThousand(r,'saves')],
  ['Shares / 1k',r=>perThousand(r,'shares')]
 ]
 return <>
  <table aria-label="Audience results">
   <thead><tr><th scope="col">{hours===168?'7 days':hours+'h'}</th>{exports.map(x=><th key={x.id} scope="col">{x.opening||'Your reel'}</th>)}</tr></thead>
   <tbody>{measures.map(([label,display])=><tr key={label}><th scope="row">{label}</th>{rows.map((r,i)=><td key={exports[i].id}>{display(r)}</td>)}</tr>)}</tbody>
  </table>
  <p>Rates per 1,000 accounts reached. A dash means no data.{exports.length>1?' Audiences can differ across posts.':''}</p>
 </>
}

function Entry({output,hours,save}){
 const existing=snapshot(output,hours)
 const [values,setValues]=useState(existing||{})
 const empty=!fields.slice(1).some(([key])=>values[key]!=null&&values[key]!=='')
 function submit(e){
  e.preventDefault()
  if(empty)return
  const next={hours}
  for(const [key] of fields)if(values[key]!=null&&values[key]!=='')next[key]=Number(values[key])
  save([...(output.insights||[]).filter(row=>row.hours!==hours),next])
 }
 return <form onSubmit={submit}>
  <div className="resultFields">
   {fields.map(([key,title])=><label key={key}>{title}
    <input type="number" value={values[key]??''} required={key==='reach'} min={key==='reach'?1:0}
     max={key==='skip'?100:Number.MAX_SAFE_INTEGER} step={['skip','watch'].includes(key)?'any':1}
     placeholder={key==='reach'?'Required':'Optional'} onChange={e=>setValues({...values,[key]:e.target.value})}/>
   </label>)}
  </div>
  <button className="dark full" disabled={empty||!values.reach}>{existing?'Update results':'Save results'}</button>
 </form>
}

export default function Insights({p,patch,compare,review,reason,best}){
 const [id,select]=useState(''),[hours,setHours]=useState(24),[score,setScore]=useState('')
 const exports=p.exports.filter(x=>x.quality!=='test')
 const output=exports.find(x=>x.id===id)||exports[0]
 const group=output?.pair?exports.filter(x=>x.pair===output.pair):output?[output]:[]
 return <div className="insights">
  <h3>Opening test</h3>
  {group.length===2?<><p>Only the opening picture changes. Both cuts use the same sound and captions.</p>
   <button className="btn full" onClick={()=>review(group)}><Play/> Watch both openings</button></>:
   <><p>Make two cuts from saved recordings and footage. Keep the original and change only the opening picture between cuts.</p>
    <button className="dark full" disabled={!!reason} onClick={compare}><Clapperboard/>Compare openings</button>
    {reason&&<p>{reason}</p>}</>}
  {output&&<><hr/><h3>Audience results</h3>
   <label>Export<select value={output.id} onChange={e=>select(e.target.value)}>
    {exports.map((x,i)=><option key={x.id} value={x.id}>{x.opening||'Export '+(exports.length-i)} · {x.duration.toFixed(1)}s · {x.quality}p</option>)}
   </select></label>
   <label>Time since posting<select value={hours} onChange={e=>setHours(Number(e.target.value))}>
    {windows.map(([n,title])=><option value={n} key={n}>{title}</option>)}
   </select></label>
   <Results exports={group} hours={hours}/>
   <Entry key={output.id+'-'+hours+JSON.stringify(snapshot(output,hours))} output={output} hours={hours}
    save={insights=>patch({exports:p.exports.map(x=>x.id===output.id?{...x,insights}:x)})}/>
  </>}
  <details>
   <summary>Episode style history</summary>
   <p>Record an episode-wide score to reuse pace and captions. Opening tests are tracked separately.</p>
   <label>Average watched (%)<input type="number" min="0" max="100" value={score} onChange={e=>setScore(e.target.value)}/></label>
   <button className="btn full" disabled={!score||+score<0||+score>100} onClick={()=>{
    patch({metrics:[...p.metrics||[],{rate:+score,title:p.title,hook:p.turns[0].speed,body:p.turns[1]?.speed||1,style:p.style,motion:p.motion,accent:p.accent}]})
    setScore('')
   }}>Record episode score</button>
   {best&&<><h3>Highest episode score</h3><p>{best.title} · {best.rate}% watched<br/>{best.style} · {best.hook}× opening · {best.body}× body</p>
    <button className="btn" onClick={()=>patch({motion:best.motion,style:best.style,accent:best.accent,turns:p.turns.map((x,i)=>({...x,speed:i?best.body:best.hook}))})}>Apply these settings</button></>}
   {p.metrics?.map((r,i)=><p key={i}>{r.rate}% · {r.style} · {r.body}×</p>)}
  </details>
 </div>
}
