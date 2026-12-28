import React,{useState,useRef} from 'react'
import {X,Plus,ChevronDown,Check,ArrowRight,Play,Pause,SkipBack,SkipForward,Minus,AudioLines,Film,Clock,Trash2,Download} from 'lucide-react'
import {layout,length,fps,phrases} from './Reel'
export const id=()=>crypto.randomUUID().replaceAll('-','').slice(0,16)
export const src='/media/'
export const time=f=>[Math.floor(f/1800),Math.floor(f/30)%60].map(v=>String(v).padStart(2,'0')).join(':')
export const stamp=f=>time(f)+'.'+Math.floor(f%30/3)
export const people=['Vimal','Navnidhi']
export const labels={codex:'Codex CLI',claude:'Claude CLI',openai:'OpenAI API',anthropic:'Anthropic API'}
export const turn=(speaker,text,i=0)=>({speaker,text,zoom:1,speed:i?1.3:1,id:id(),duration:Math.max(1.6,text.split(/\s+/).length/2.65),cuts:[]})
export function parse(script,first){
 const entries=[]
 for(let line of script.trim().split(/\r?\n/)){
  line=line.trim()
  if(!line)continue
  const m=line.match(/^\*{0,2}(Vimal|Sir|Navnidhi|Psychologist|Navneeti)\s*\*{0,2}:\*{0,2}\s*/i)
  if(m)entries.push([/vimal|sir/i.test(m[1])?'Vimal':'Navnidhi',line.slice(m[0].length)])
  else if(entries.length)entries.at(-1)[1]+='\n'+line
  else entries.push([first,line])
 }
 return entries.filter(x=>x[1]).map(([s,text],i)=>turn(s,text,i))
}
export function Face({name}){return <img alt="" className="face" src={src+name[0]+'1.thumb.jpg'}/>}
export function Modal({title,close,children}){
 return <div className="shade" onMouseDown={e=>{if(e.target===e.currentTarget)close()}}><section className="modal"><div className="row"><h2>{title}</h2><button className="icon" aria-label="Close" onClick={close}><X/></button></div>{children}</section></div>
}
export function NewProject({create,best}){
 const [title,T]=useState(''),[script,S]=useState(''),[host,H]=useState('Vimal'),[use,U]=useState(!!best)
 const turns=parse(script,host)
 return <><label>Episode title</label><input placeholder="Untitled episode" value={title} onChange={e=>T(e.target.value)}/>
 <div className="row"><label>Script</label><select value={host} onChange={e=>H(e.target.value)}>{people.map(n=><option key={n} value={n}>Default · {n}</option>)}</select></div>
 <textarea autoFocus rows={9} value={script} onChange={e=>S(e.target.value)} placeholder={'Vimal: Paste the opening question here.\nNavnidhi: Paste the answer here.\n\nUse a name at the start of each new turn.'}/>
 <p>Speaker labels also accept Sir and Psychologist. You can review the timed storyboard before generating audio or video.</p>
 {best&&<label><input type="checkbox" checked={use} onChange={e=>U(e.target.checked)}/> Use highest-retention edit settings ({best.rate}%)</label>}
 <div className="row"><small>{turns.length} speaking turns</small><button className="primary" disabled={!turns.length||turns.length>120} onClick={()=>create({id:id(),title:title.trim()||'Untitled episode',turns:turns.map((t,i)=>({...t,speed:use?(i?best.body:best.hook):t.speed})),style:use?best.style:'Highlight',motion:use?best.motion:true,accent:use?best.accent:'#ffcb50',notes:[],exports:[]})}>Create storyboard <ArrowRight/></button></div></>
}
export function Edit({t,save,remove}){
 const [name,N]=useState(t.speaker),[text,T]=useState(t.text)
 return <><label>Host</label><select value={name} onChange={e=>N(e.target.value)}>{people.map(n=><option key={n}>{n}</option>)}</select><label>Spoken text</label><textarea rows={8} value={text} onChange={e=>T(e.target.value)}/>{t.file&&<p>Changing the words or speaker detaches this take. The original file stays in the project folder. Undo restores the link.</p>}<div className="row">{remove?<button onClick={remove}><Trash2/> Remove turn</button>:<span/>}<button className="primary" disabled={!text.trim()} onClick={()=>save(name,text.trim())}>Save turn</button></div></>
}
export function Script({p,current,frame,seek,edit,add}){
 return <><div className="row heading"><h2>Script</h2><button className="ghost" onClick={add}><Plus/> Add turn</button></div>
 <div className="scroll transcript">{layout(p).map(t=>{
 const groups=[]
 for(const row of phrases(t,4)){
   const prev=groups.at(-1)
   if(!prev||prev.text.length>140||/[.?!।]$/.test(prev.text))groups.push({start:row[0].start,text:''})
   const g=groups.at(-1);g.text=(g.text+' '+row.map(w=>w.word).join(' ')).trim()
 }
 return <section key={t.id}><div className="row host"><Face name={t.speaker}/><b>{t.speaker}</b><small>{time(t.from)}</small><button className="edit" onClick={()=>edit(t)}>Edit</button></div>
 {groups.map((g,i)=>{
 const active=t.id===current.id&&frame>=t.from+Math.floor(g.start*fps/t.speed)&&(!groups[i+1]||frame<t.from+Math.floor(groups[i+1].start*fps/t.speed))
 return <button className={'passage '+(active?'active':'')} key={i} onClick={()=>seek(t.from+Math.floor(g.start*fps/t.speed))}>{g.text}</button>})}
 </section>})}</div></>
}
export function Timeline({p,frame,seek,play,playing,back,next}){
 const [zoom,Z]=useState(1),ref=useRef()
 const total=length(p),turns=layout(p),pct=n=>100*n/total+'%',pos=e=>{const r=ref.current.getBoundingClientRect();seek(Math.floor((e.clientX-r.left)/r.width*total))}
 const step=[1,2,5,10,15,30,60,120,300,600].find(v=>v*30>=total/(Math.min(12,window.innerWidth/72)*zoom))||1800
 return <div className="timeline"><div className="row transport"><b>Timeline</b><div className="row playback"><button aria-label="Previous turn" onClick={back}><SkipBack/></button><button aria-label={playing?'Pause':'Play'} className="play" onClick={play}>{playing?<Pause/>:<Play/>}</button><button aria-label="Next turn" onClick={next}><SkipForward/></button><span>{stamp(frame)} <small>/ {stamp(total)}</small></span></div>
 <div className="row zoom"><button aria-label="Zoom out" onClick={()=>Z(Math.max(1,zoom-.5))}><Minus/></button><input type="range" min="1" max="5" step=".5" value={zoom} onChange={e=>Z(+e.target.value)}/><button aria-label="Zoom in" onClick={()=>Z(Math.min(5,zoom+.5))}><Plus/></button></div></div>
 <div className="tracks"><div className="trackIcons"><Film/><AudioLines/></div><div className="tScroll"><div ref={ref} className="track" style={{width:100*zoom+'%'}} onPointerDown={e=>{e.currentTarget.setPointerCapture(e.pointerId);pos(e)}} onPointerMove={e=>{if(e.buttons===1)pos(e)}}>
 <div className="ruler">{Array.from({length:Math.ceil((total*.966)/(step*30))},(_,i)=><small key={i} style={{left:pct(i*step*30)}}>{time(i*step*30)}</small>)}</div>
 {turns.map(t=><React.Fragment key={t.id}><div className="strip" style={{left:pct(t.from),width:pct(t.frames),backgroundImage:'url('+src+(t.thumb||t.speaker[0]+'1.thumb.jpg')+')'}}><span>{t.speaker}</span>
 {t.cuts.map(c=><div key={c.id} className="mini" style={{left:100*c.at/t.duration+'%',width:100*c.duration/t.duration+'%',backgroundImage:c.thumb?'url('+src+c.thumb+')':''}}/>)}</div>
 <div className={'wave '+(t.index%2?'blue':'')} style={{left:pct(t.from),width:pct(t.frames)}}>{t.wave?<svg width="100%" height="100%" preserveAspectRatio="none" viewBox={'0 0 '+t.wave.length+' 100'}><path d={t.wave.map((v,i)=>'M'+i+' '+(50-v/2)+'v'+v).join(' ')} stroke="currentColor" strokeWidth=".72"/></svg>:<small>Awaiting voice</small>}</div></React.Fragment>)}
 <div className="cursor" style={{left:pct(frame)}}/></div></div></div></div>
}

