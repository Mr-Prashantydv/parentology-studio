import React,{useState,useRef,useEffect,useMemo} from 'react'
import {createRoot} from 'react-dom/client'
import {Player} from '@remotion/player'
import {Reel,layout,length,fps} from './Reel'
import {Modal,Edit,Script,Timeline,Face,turn,labels,savedProvider,people,src,id,stamp,time} from './tools'
import {LogOut,FileText,Search,Images,Captions,ChartNoAxesCombined,Settings2,Plus,Undo2,Redo2,ArrowUpRight,ArrowRight,ChevronDown,Download,Check,Upload,Clock,ClipboardCheck,Scan,MonitorPlay,PanelLeft,MessageSquare,Trash2,SlidersHorizontal,FolderOpen,Play,X,LoaderCircle,AudioLines,Film,Maximize,NotebookPen,BookOpen,SendHorizontal,Clapperboard,ChevronRight,NotebookTabs} from 'lucide-react'
import './studio.css'
import MakeReel,{OutputReview,CreativeReview} from './MakeReel'
import Insights from './Insights'
import './maker.css'
import Composer from './Composer'
import ModelPicker from './ModelPicker'
import VideoStorage from './VideoStorage'
import VideoHook from './VideoHook'
import {lookNames} from './studioPortrait'
const tools=[['Script',FileText],['Research',Search],['B-roll',Images],['Captions',Captions],['Insights',ChartNoAxesCombined]]
let csrf=''
async function api(route,body){
 const r=await fetch('/api/'+route,body?{method:'POST',headers:{'X-Studio':'1',...(csrf?{'X-Studio-CSRF':csrf}:{}),...(body instanceof FormData?{}:{'Content-Type':'application/json'})},body:body instanceof FormData?body:JSON.stringify(body)}:{})
 if(r.status===401){location.replace('/signin');throw Error('Please sign in again.')}
 if(!r.headers.get('Content-Type')?.includes('json'))throw Error('Studio request failed ('+r.status+')')
 const d=await r.json();if(route==='state')csrf=d.csrf||'';if(d.error)throw Error(d.error);return d
}
const sleep=ms=>new Promise(r=>setTimeout(r,ms))
const empty={speaker:'Vimal',text:''}
function placeCuts(p,lib){
 const used=new Set()
 let count=0
 const turns=p.turns.map((t,i)=>{
   const cuts=[...t.cuts]
   for(const shot of p.research.shots.filter(s=>s.turn===i+1)){
     const item=lib.find(x=>x.id===shot.assetId)
     const at=Math.max(0,Number(shot.at)||0),duration=Math.min(t.duration-at,item?.duration||0,3.5*t.speed)
     if(!item||used.has(item.id)||duration<.65||cuts.some(c=>c.at+c.duration>at&&c.at<at+duration))continue
     used.add(item.id);count++;cuts.push({...item,at,duration,id:id()})
   }
   return {...t,cuts:cuts.sort((a,b)=>a.at-b.at)}
 })
 return {turns,count}
}
function attach(t,v){
 const ratio=v.duration/t.duration
 const cuts=t.cuts.map(c=>({...c,at:c.at*ratio,duration:Math.min(c.duration,c.duration*ratio)}))
 return {...v,cuts,voiceOnly:!!v.voiceOnly,narrator:v.narrator,takeKey:v.takeKey,performance:v.performance,
  graphics:t.graphics?.map(g=>({...g,at:g.at*ratio,end:g.end*ratio}))}
}
function Studio({state}){
 const savedText=state.hosted?'Saved':'Saved locally'
 async function signOut(){
  try{stop();await queue.current;await api('signout',{});location.replace('/signin')}
  catch(error){E(error.message)}
 }
 const [projects,P]=useState(state.projects),[lib,L]=useState(state.library)
 const [source,setSource]=useState(null),[run,setRun]=useState(state.productions?.find(r=>r.project===new URLSearchParams(location.search).get('episode'))||null)
 const [reviewOutputs,setReviewOutputs]=useState([])
 const [exportRevision,newExport]=useState(0)
 useEffect(()=>{
  const key=localStorage.studioRun
  if(key&&!run)api('productions/'+key).then(v=>{if(v.status!=='cancelled'&&v.project===p.id)setRun(cur=>cur||v)}).catch(()=>{})
 },[])
 function track(v){
  if(v.status==='cancelled'){delete localStorage.studioRun;setRun(null)}
  else{localStorage.studioRun=v.id;setRun(v)}
 }
 const making=useRef(false)
 async function make(source){
  if(making.current)return
  making.current=true
  try{
   stop();await queue.current
   if(source.compareOpenings){
    track(await api('productions',{project:p.id,mode:'automatic',compareOpenings:true,discover:false,quality:'1080'}))
   }else if(source.script){
    const next=await api('productions',{...source,provider,model:source.mode==='assisted'?model:'',
      editStyle:'signature',voice:'presenter',quality:'1080'})
    track(next)
   }else if(run)track(await api('productions/'+run.id))
   else setSource(source)
   M('Make reel')
  }catch(e){E(e.message)}
  finally{making.current=false}
 }
 async function finish(v){
  try{
   const fresh=await api('state'),project=fresh.projects.find(x=>x.id===v.project)
   if(!project)throw Error('Could not load the finished project.')
   P(fresh.projects);L(fresh.library);delete localStorage.studioRun;setRun(fresh.productions?.find(r=>r.project===project.id)||null);setSource(null)
   switchTo(project)
   window.history.replaceState(null,'','/?episode='+project.id)
   if(v.outputs?.length===2)A('Insights')
  }catch(e){E(e.message)}
 }
 const [p,set]=useState(projects.find(x=>x.id===new URLSearchParams(location.search).get('episode'))||projects.find(x=>x.id===localStorage.last)||projects[0]||{title:'New episode',id:'',turns:[turn('Vimal','Paste your script')],notes:[],exports:[]})
 const player=useRef(),queue=useRef(Promise.resolve()),undo=useRef([]),redo=useRef([]),inFlight=useRef(false)
 const [panel,A]=useState('Script'),[modal,M]=useState(''),[frame,F]=useState(0),[playing,PlayState]=useState(false),[saved,S]=useState(savedText),[busy,B]=useState(''),[err,E]=useState(''),[note,N]=useState(''),[editing,D]=useState(),[query,Q]=useState(''),[results,R]=useState([]),[report,H]=useState(''),[text,T]=useState(''),[suggestion,G]=useState(null),[quality,U]=useState('test'),[statuses,W]=useState({}),[provider,V]=useState(savedProvider),[model,K]=useState(localStorage['model-'+provider]||''),[rename,Z]=useState(''),[tab,J]=useState('Edit')
 const turns=layout(p),total=length(p),t=turns.find(x=>x.end>frame)||turns.at(-1),at=Math.max(0,(frame-t.from)*t.speed/fps),draft=p.turns.some(x=>!x.file)
 const best=projects.flatMap(x=>x.metrics||[]).sort((a,b)=>b.rate-a.rate)[0]
 const inputProps=useMemo(()=>({p,url:location.origin+src}),[p])
 const save=next=>{
  set(next);P(a=>[next,...a.filter(x=>x.id!==next.id)]);localStorage.last=next.id;S('Saving…')
  const req=queue.current.then(()=>api('save',next)).then(()=>{if(req===queue.current)S(savedText)}).catch(e=>{S('Save failed');E(e.message)})
  queue.current=req
 }
 // Files are persisted by the server. Undo and redo apply only to the edit.
 function changeExports(project,change){
  const sync=doc=>doc.id===project?{...doc,exports:change(doc.exports||[])}:doc
  set(sync);P(all=>all.map(sync))
  undo.current=undo.current.map(sync)
  redo.current=redo.current.map(sync)
 }
 function onExport(result){
  changeExports(p.id,items=>[result,...items.filter(item=>item.id!==result.id)])
  newExport(n=>n+1)
 }
 function onDeleted(item){
  const pair=p.exports.find(x=>x.id===item.id)?.pair
  changeExports(item.project,items=>items.filter(x=>x.id!==item.id).map(x=>{
   if(!pair||x.pair!==pair)return x
   const {pair:removed,openerSeconds,...single}=x
   return single
  }))
  setReviewOutputs([])
  if(run?.status==='done'&&run.project===item.project){delete localStorage.studioRun;setRun(null)}
 }
 function patch(d){undo.current=[...undo.current.slice(-24),p];redo.current=[];save({...p,...d})}
 function update(d,extra={},i=t.index){patch({...extra,turns:p.turns.map((v,j)=>j===i?{...v,...d}:v)})}
 function history(from,to){if(from.current.length){to.current.push(p);save(from.current.pop());seek(0)}}
 function seek(f){f=Math.max(0,Math.min(f,total-1));player.current?.seekTo(f);F(f)}
 const stop=()=>player.current?.pause()
 function open(m){stop();if(m==='New episode'){queue.current.then(()=>location.assign('/'));return}M(m);if(m==='Models')api('providers').then(W).catch(e=>E(e.message));if(m==='Export')U('test');}
 function switchTo(v,fresh=false){stop();undo.current=[];redo.current=[];if(fresh)save(v);else set(v);localStorage.last=v.id;window.history.replaceState(null,'','/?episode='+v.id);M('');A('Script');J('Edit');F(0);N('');Q('');R([]);H('');T('');G(null);E('')}
 useEffect(()=>{
  const r=player.current,up=e=>F(e.detail.frame),yes=()=>PlayState(true),no=()=>PlayState(false)
  r.addEventListener('frameupdate',up);r.addEventListener('play',yes);r.addEventListener('pause',no);r.addEventListener('ended',no)
  return ()=>{r.removeEventListener('frameupdate',up);r.removeEventListener('play',yes);r.removeEventListener('pause',no);r.removeEventListener('ended',no)}
 },[p.id])
 useEffect(()=>{if(frame>=total)seek(total-1)},[total])
 useEffect(()=>{const key=e=>{if(modal||busy||['INPUT','TEXTAREA','SELECT','BUTTON'].includes(e.target.tagName))return
 if(e.code==='Space'){e.preventDefault();player.current.toggle()}if(e.key==='ArrowLeft')seek(frame-30);if(e.key==='ArrowRight')seek(frame+30)}
 window.addEventListener('keydown',key);return()=>window.removeEventListener('keydown',key)})
 useEffect(()=>{if(playing)document.querySelector('.passage.active')?.scrollIntoView({block:'nearest'})},[playing,t.index,Math.floor(frame/20)])
 async function job(payload,message,done){
  if(inFlight.current||message&&!confirm(message))return
  inFlight.current=true;stop();E('');B('Starting…')
  try{
   if(payload.op==='export')await queue.current
   const j=await api('jobs',{...payload,confirmed:!!message,project:p.id})
   while(true){await sleep(850);const v=await api('jobs/'+j.id);if(v.status==='done'){done(v.result);break}B(v.message)}
  }catch(e){E(e.message)}finally{inFlight.current=false;B('')}
 }
 const modelCall=(op,input,cb)=>job({op,provider,model,input},'Send '+(op==='research'?'the episode script and library titles for web research':'this turn and edit note')+' to '+labels[provider]+'? This uses your signed-in plan. Extra usage may be billed.',cb)
 function addCut(item){
   const duration=Math.min(item.duration,t.duration-at)
   if(duration<.1){E('Move earlier in this turn to insert a cut.');return}
   update({cuts:[...t.cuts.filter(c=>c.at+c.duration<=at||c.at>=at+duration),{...item,id:id(),at,duration}].sort((a,b)=>a.at-b.at)})
   T('');J('Edit')
 }
 function mediaFile(e,role){
  const f=e.target.files[0];if(!f)return
  const form=new FormData();form.append('file',f);form.append('role',role);stop();B('Checking local file…')
  api('upload',form).then(v=>{if(role==='speaker'){update(attach(t,{...v,words:[]}));M('')}else L(a=>[v,...a])}).catch(e=>E(e.message)).finally(()=>B(''));e.target.value=''
 }
 function search(op){stop();
  H('');R([])
  job({op,query},op==='magnific'?'Search your Magnific account for stock footage? Downloads require separate approval.':null,v=>{R(v);H(v.length?'Select a result to import it.':op==='commons'?'No public-domain match. Try Magnific next.':'No stock match. Try another search or upload your own footage.')})
 }
 function importItem(x){
  const msg=x.source==='Magnific'?'Download this Magnific clip? Reported credit cost is '+x.cost+'. Check usage rights before publishing.':null
  job({op:'import',item:x},msg,v=>{L(a=>[v,...a]);addCut(v);H('Imported and inserted.');R([])})
 }
 function saveNote(){
  if(!note.trim())return
  patch({notes:[{text:note.trim(),turn:t.id,at,id:id(),done:false},...p.notes]});N('');J('Review')
 }
 function propose(n){
  const i=turns.findIndex(x=>x.id===n.turn);if(i<0)return
  seek(turns[i].from+Math.round(n.at*fps/turns[i].speed))
  modelCall('revise',{note:n.text,turn:turns[i].text,speed:turns[i].speed,captionStyle:p.style,at:n.at},v=>{G({data:v,n,i});M('Suggested edit')})
 }
 function apply(){
  const {data:v,n,i}=suggestion,orig=p.turns[i],change={},extra={}
  if(typeof v.speed==='number')change.speed=Math.max(.75,Math.min(1.5,v.speed))
  if(typeof v.zoom==='number')change.zoom=Math.max(1,Math.min(1.35,v.zoom))
  if(['Clean','Punchy','Off','Highlight'].includes(v.style))extra.style=v.style
  if(typeof v.motion==='boolean')extra.motion=v.motion
  if(v.removeCut||v.explanation){
   change.cuts=orig.cuts.filter(c=>c.at+c.duration<=n.at||c.at>=n.at+(v.explanation?3:.01))
   if(typeof v.explanation==='string')change.cuts.push({at:n.at,duration:Math.min(3,orig.duration-n.at),kind:'text',text:v.explanation.slice(0,90),id:id()})
  }
  if(v.query){R([]);Q(String(v.query));A('B-roll');H('Review the suggested search before choosing footage.')}
  if(Object.keys(change).length||Object.keys(extra).length)update(change,{...extra,notes:p.notes.map(k=>k.id===n.id?{...k,done:!v.query}:k)},i)
  M('')
 }
 const upload=(role,label)=><label className="btn"><Upload/>{label}<input type="file" hidden accept={role==='speaker'?'video/mp4,video/webm':'image/jpeg,image/png,image/webp,video/mp4,video/webm'} onChange={e=>mediaFile(e,role)}/></label>
 const feedback=<><div className="row"><h3>Feedback</h3><button className="link" onClick={()=>J('Review')}>{p.notes.length} notes</button></div><div className="comment"><textarea rows="2" value={note} placeholder="What would you change here?" onFocus={stop} onChange={e=>N(e.target.value)}/><div className="row"><small><Clock/>{stamp(frame)}</small><button title="Save note" aria-label="Save note" disabled={!note.trim()} onClick={saveNote}><SendHorizontal/></button></div></div></>
 const settings=<button className="ghost" onClick={()=>open('Models')}><Settings2/>{labels[provider]}</button>
 const card=(x,i)=><div key={i}><button className="asset" key={i} onClick={()=>x.file?addCut(x):importItem(x)}><img src={x.file?src+x.thumb:x.preview} alt="" loading="lazy"/><span>{x.title}</span><small>{x.source} {x.cost!=null?String(x.cost)+' cr':''}</small></button>{x.link&&<a href={x.link} target="_blank" rel="noreferrer">Source ↗</a>}</div>
 const missing=p.turns.filter(x=>!x.file)
 const compareReason=p.videoHook?'Remove the video hook before comparing openings.':run?'Finish the current reel first.':!p.id||p.turns.some(x=>!x.file||x.voiceOnly)?
  'Attach a presenter recording to each turn first.':saved!==savedText?'Save the latest edit before comparing.':''
 function remake(){
  stop();queue.current.then(()=>location.assign('/?remake='+encodeURIComponent(p.id)))
 }
 function generateHost(){
  if(!p.studioLook){remake();return}
  const turn={speaker:t.speaker,text:t.text}
  if(p.studioLook){turn.studioLook=p.studioLook;turn.performance={expression:'auto',...t.performance,aspectRatio:'9:16'}}

  const preference=' using the '+lookNames[p.studioLook]+' portrait and narration uploaded to HeyGen in 9:16'
  job({op:'heygen',turn},'Spend HeyGen subscription credits on voice and Avatar 6 for this entire '+t.speaker+' turn'+preference+' (approximately '+Math.ceil(t.duration)+' seconds)? Cost varies. This is a production take.',v=>{update(attach(t,v));M('')})
 }
 return <><div className="studio" inert={!!busy||!!modal}>
 <header><button className="brand" title="Back to Create" onClick={()=>open('New episode')}><div className="logo"><i/><i/><i/></div>Parentology<span>Studio</span></button><em/><button className="project" onClick={()=>{Z(p.title);open('Episodes')}}><FolderOpen/>{p.title}<ChevronDown/></button><button className="icon" aria-label="New episode" onClick={()=>open('New episode')}><Plus/></button><div className="spacer"/><small className="saved"><Check/>{saved}</small><button aria-label="Undo" disabled={!undo.current.length} onClick={()=>history(undo,redo)}><Undo2/></button><button aria-label="Redo" disabled={!redo.current.length} onClick={()=>history(redo,undo)}><Redo2/></button><em/><button className="btn autoReel" aria-label={run?'Reel status':'Make reel'} disabled={!run&&!p.id} onClick={()=>(!run&&!p.studioLook?remake():make({project:p.id,title:p.title,studioLook:p.studioLook}))}><Clapperboard/><span>{run?'Reel status':'Make reel'}</span></button><button className="primary" onClick={()=>open('Export')}><Download/> Export</button>{state.hosted&&<button aria-label="Sign out" title="Sign out" onClick={signOut}><LogOut/></button>}</header>
 <main><nav>{tools.map(([name,I])=><button key={name} className={panel===name?'selected':''} onClick={()=>A(name)}><I/>{name}</button>)}<div className="spacer"/><button onClick={()=>open('Models')}><Settings2/>Models</button></nav>
 <aside className="left">
 {panel==='Script'?<Script p={p} current={t} frame={frame} seek={seek} edit={s=>{D(s);open('Edit turn')}} add={()=>{D(empty);open('Add turn')}}/>:<><div className="row heading"><h2>{panel}</h2>{panel==='Research'&&settings}</div><div className="scroll page">
 {panel==='Research'&&<><p>Check the script against web sources and plan visual explanations. Spoken lines stay intact.</p><button className="dark full" onClick={()=>modelCall('research',{script:p.turns.map(({speaker,text,duration},i)=>({speaker,text,duration,turn:i+1})),library:lib.map(({title,id})=>({title,id}))},v=>patch({research:v}))}><Search/>Research script</button>
 {p.research&&<><h3>Brief</h3><p>{String(p.research.summary)}</p> {p.research.flags?.map(f=><section className="reviewFlag" key={f.turn}><b>Check turn {f.turn}</b><p>{f.reason}</p></section>)}{p.research.sources.map((x,i)=><section key={i}><a href={x.url} target="_blank" rel="noreferrer">{String(x.title)} ↗</a><p>{String(x.finding)}</p>{x.visualUrl&&/^https:\/\//.test(x.visualUrl)&&<><a target="_blank" rel="noreferrer" href={x.visualUrl}>Review image source ↗</a><p>{x.rights||'Check usage rights before publishing.'}</p></>}</section>)}<h3>Shot plan</h3><button className="btn" onClick={()=>{const plan=placeCuts(p,lib);if(plan.count)patch({turns:plan.turns});else E('No new matching local clips. Search each suggested shot below.')}}>Insert matching local footage</button>{Array.isArray(p.research.shots)&&p.research.shots.map((x,i)=>{const s=turns[x.turn-1];if(!s)return null
 const jump=()=>seek(s.from+Math.round(Math.min(s.duration-.2,Math.max(0,+x.at||0))*fps/s.speed))
 return <section key={i}><b>{x.turn} · {String(x.query)}</b><p>{String(x.explanation)}</p><div className="row"><button className="btn" onClick={()=>{jump();Q(String(x.query));A('B-roll');H('');R([]);job({op:'commons',query:String(x.query)},null,items=>{R(items);H(items.length?'Select a public-domain image or try Magnific.':'No Commons result. Try Magnific stock.')})}}>Find footage</button><button className="btn" onClick={()=>{jump();T(String(x.explanation).slice(0,90));J('Edit')}}>Use text</button></div></section>})}</>}</>}
 {panel==='B-roll'&&p.editStyle==='signature'&&<button className="btn vhEntry" onClick={()=>open('Video hook')}><Film/>Video hook<small>{p.videoHook?'Review':'Add'}</small><ArrowRight/></button>}
 {panel==='B-roll'&&<><h3>Find a visual</h3><input placeholder="Father reading with daughter" value={query} onChange={e=>{Q(e.target.value);R([]);H("")}}/><div className="stack">{[['commons','Search Commons'],['magnific','Magnific stock']].map(([op,title],i)=><button className="btn" disabled={!query.trim()} key={op} onClick={()=>search(op)}>{i+1}. {title}<ArrowRight/></button>)}</div>
 <p>{report||'Try Commons or Magnific, or import your own footage. Check usage rights before publishing.'}</p><div className="assets">{results.map(card)}</div><div className="row"><h3>Library</h3>{upload('asset','Import')}</div><p>Click to insert at {stamp(frame)}. Overlapping cuts are replaced.</p><div className="assets">{lib.map(card)}</div></>}
 {panel==='Captions'&&<><h3>Caption style</h3>{['Highlight','Punchy','Clean','Off'].map(s=><button className={'style '+(s===p.style?'chosen':'')} key={s} onClick={()=>patch({style:s})}>{s}<span style={{fontSize:s==='Punchy'?24:19}}>Time <strong style={{color:s==='Clean'?'white':p.accent}}>{s==='Off'?'—':'together'}</strong></span></button>)}<h3>Word highlight</h3><div className="colors">{['#ffcb50','#b0fa71','#78e6ff','#ff987c','#ffffff'].map(c=><button aria-label={c} key={c} style={{background:c}} onClick={()=>patch({accent:c,palette:undefined})}>{p.accent===c&&<Check/>}</button>)}</div><p>HeyGen timestamps follow the narration. Imported clips and storyboards use estimated word timing.</p>{p.editStyle==='signature'&&<label>Sound effects on export <select value={p.sound||'soft'} onChange={e=>patch({sound:e.target.value})}><option value="none">Off</option><option value="soft">Subtle</option><option value="bold">Bold</option></select></label>}</>}
 {panel==='Insights'&&<Insights key={p.id} p={p} patch={patch} best={best} reason={compareReason}
  compare={()=>make({compareOpenings:true})} review={items=>{setReviewOutputs(items);open('Compare openings')}}/>}
 </div></>}
 </aside>
 <div className="canvas"><div className="badge"><span/> {draft?'Storyboard':'Preview'}</div><div className="ratio">9:16</div><div className="screen"><Player key={p.id} ref={player} component={Reel} inputProps={inputProps} durationInFrames={total} compositionWidth={1080} compositionHeight={1920} fps={fps} style={{width:'100%',height:'100%'}} clickToPlay doubleClickToFullscreen numberOfSharedAudioTags={4} acknowledgeRemotionLicense={false}/></div><button title="Fullscreen" className="expand" onClick={()=>player.current.requestFullscreen()}><Maximize/></button></div>
 <aside className="right"><div className="tabs"><button className={tab==='Edit'?'sel':''} onClick={()=>J('Edit')}><SlidersHorizontal/> Edit</button><button className={tab==='Review'?'sel':''} onClick={()=>J('Review')}><MessageSquare/> Review {p.notes.length||''}</button></div>
 <div className="scroll page">{tab==='Edit'?<>
 <div className="row host">{p.narrationOnly?<AudioLines/>:<Face look={p.studioLook} name={t.speaker}/>}<div><b>{t.speaker}</b><small>{p.narrationOnly?(t.file?'HeyGen voice':'Needs narration'):t.voiceOnly?'Local narration':t.file?'Video & voice':'Needs a take'}</small></div>
 {p.narrationOnly?<button className="btn" onClick={remake}>{t.file?'New cut':'Create voice'}</button>:<button className="btn" onClick={()=>open('Host take')}>{t.file?'Replace':'Create'}</button>}</div>
 <div className="row"><label>Speed</label><select value={t.speed} onChange={e=>{stop();update({speed:+e.target.value});F(t.from);player.current.seekTo(t.from)}}>{[...new Set([.75,.9,1,1.1,1.2,1.25,1.3,1.4,1.5,t.speed])].sort().map(x=><option value={x} key={x}>{x}×</option>)}</select></div>
 {!p.narrationOnly&&<div className="row"><label>Framing</label><input type="range" min="1" max="1.35" step=".01" value={t.zoom||1} onChange={e=>update({zoom:+e.target.value})}/><small>{Math.round((t.zoom||1)*100)}%</small></div>}
 <div className="row"><label>{p.narrationOnly?'Animate visuals':'Auto punch-in'}</label><button aria-label={p.narrationOnly?'Animate visuals':'Toggle auto punch-in'} className={'toggle '+(p.motion?'on':'')} onClick={()=>patch({motion:!p.motion})}><i/></button></div>
 {p.narrationOnly&&<small>Illustrations cover any time between cutaways.</small>}
 <hr/><div className="row"><h3>Cutaways</h3><small>{stamp(frame)}</small></div><div className="row cutBtns"><button className="btn" onClick={()=>A('B-roll')}><Images/>B-roll</button><button className="btn" onClick={()=>{stop();T(text||' ')}}><NotebookPen/> Explain</button></div>
 {text&&<><input autoFocus maxLength="90" placeholder="Explain a key idea…" value={text} onChange={e=>T(e.target.value||' ')}/><div className="row"><button onClick={()=>T('')}>Cancel</button><button className="btn" disabled={!text.trim()} onClick={()=>addCut({kind:'text',text:text.trim(),duration:3})}>Insert text</button></div></>}
 {t.cuts.map(c=><div key={c.id} className="row cut"><button onClick={()=>seek(t.from+Math.round(c.at*fps/t.speed))}>{c.thumb&&<img src={src+c.thumb}/>}{time(t.from+c.at*fps/t.speed)} · {(c.title||c.text).slice(0,20)}</button><button title="Remove cut" onClick={()=>update({cuts:t.cuts.filter(x=>x.id!==c.id)})}><X/></button></div>)}
 <hr/>{feedback}</>:<><CreativeReview report={p.storyboard?.review} seek={n=>seek(Math.min(n,total-1))}/>{feedback}<hr/>{settings}{!p.notes.length&&<p>Pause at any moment and leave a note. Ask the selected model to suggest a revision, then review it before applying.</p>}{p.notes.map(n=>{const s=turns.find(x=>x.id===n.turn);if(!s)return null;const f=s.from+Math.round(n.at*fps/s.speed);return <section className="note" key={n.id}><button className="link" onClick={()=>seek(f)}><Clock/>{stamp(f)} · {s.speaker}</button><p>{n.text}</p><div className="row"><button className="btn" onClick={()=>propose(n)}>Suggest edit</button><button onClick={()=>patch({notes:p.notes.map(x=>x.id===n.id?{...x,done:!n.done}:x)})}>{n.done?'Reopen':'Resolve'}</button></div></section>})}</>}</div></aside></main>
 <Timeline p={p} frame={frame} seek={seek} play={()=>player.current.toggle()} playing={playing} back={()=>seek(frame-t.from>10?t.from:turns[t.index-1]?.from||0)} next={()=>seek(t.end)}/></div>
 {modal&&<Modal title={modal} close={()=>M('')}>
 {modal==='Video hook'&&<VideoHook api={api} script={p.turns.map(x=>x.speaker+': '+x.text).join('\n\n')} host="Both" current={p.videoHook} onSelect={v=>{patch({videoHook:v,...(v?.mode==='intro'?{openingHook:undefined}:{})});M('');seek(0)}}/>}

 {modal==='Make reel'&&<MakeReel api={api} source={source} provider={provider} model={model} onRun={track} initial={run} onFinish={finish} close={()=>M('')}/>}
 {modal==='Compare openings'&&<div className="maker"><OutputReview outputs={reviewOutputs}/></div>}
 {modal==='Episodes'&&<><div className="row"><input value={rename} onChange={e=>Z(e.target.value)}/><button className="btn" disabled={!rename.trim()} onClick={()=>{patch({title:rename.trim()});M('')}}>Rename</button></div>{projects.map(x=><button key={x.id} className="episode" onClick={()=>{stop();queue.current.then(()=>location.assign('/?episode='+x.id))}}><Film/>{x.title}<small>{stamp(length(x))}</small></button>)}<button className="dark" onClick={()=>open('New episode')}><Plus/> New episode</button></>}
 {modal.endsWith('turn')&&<Edit t={editing} save={(name,txt)=>{if(editing.id){if(name!==editing.speaker||txt!==editing.text){const x=turn(name,txt);if(p.narrationOnly)x.voiceOnly=true;if(p.studioLook)x.studioLook=p.studioLook;patch({openingHook:undefined,turns:p.turns.map(v=>v.id===editing.id?{...x,id:v.id,speed:v.speed}:v),research:null})}}else patch({turns:[...p.turns,{...turn(name,txt,p.turns.length),...(p.narrationOnly?{voiceOnly:true}:p.studioLook?{studioLook:p.studioLook}:{})}],research:null});M('')}} remove={editing.id&&p.turns.length>1?()=>{patch({openingHook:undefined,turns:p.turns.filter(x=>x.id!==editing.id),notes:p.notes.filter(n=>n.turn!==editing.id),research:null});M('');seek(0)}:null}/>}
 {modal==='Models'&&<><p>Choose your subscription. Each request needs your approval. The studio never switches accounts automatically.</p>{Object.entries(labels).map(([key,label])=><button className={'episode '+(provider===key?'chosen':'')} key={key} onClick={()=>{localStorage.provider=key;V(key);K(localStorage['model-'+key]||'')}}>{provider===key&&<Check/>}{label}<small>{statuses[key]||'Checking…'}</small></button>)}<ModelPicker key={provider} api={api} provider={provider} model={model} onChange={value=>{K(value);localStorage['model-'+provider]=value}}/><p>Extra usage may be billed. Sign in to Codex or Claude Code on the computer running the studio. Media services bill separately.</p><h3>Media accounts</h3>{['heygen','magnific'].map(k=>state.hosted?<div key={k} className="episode">{k==='heygen'?'HeyGen':'Magnific'}<small>{statuses[k]||'Checking…'} · Managed on host</small></div>:<button className="episode" key={k} onClick={()=>job({op:'authorize',provider:k},'Open '+k+' in your browser to reconnect this local app? No generation is requested.',()=>open('Models'))}>{k==='heygen'?'HeyGen':'Magnific'}<small>{statuses[k]||'Checking…'} · Reconnect</small></button>)}<button className="dark" onClick={()=>M('')}>Done</button></>}
 {modal==='Host take'&&<><div className="row host"><Face look={p.studioLook} name={t.speaker}/><b>{t.speaker}</b><small>{Math.ceil(t.duration)}s estimated</small></div>
 <p>{t.text}</p><p>Import a recording or use the selected studio portrait and voice in HeyGen.</p>
 {p.studioLook?<p>{lookNames[p.studioLook]} · 9:16 · Selected portrait and Hindi voice</p>:<p>Import a recording of this line with audio. You can replace it later.</p>}
 <div className="row">{upload('speaker','Import MP4')}{(p.studioLook||state.studioLooks?.length>0)&&<button className="primary" onClick={generateHost}>{p.studioLook?'Generate take':'Choose studio'}</button>}</div></>}
 {modal==='Suggested edit'&&<><p>{String(suggestion.data.reason||'Review these changes.')}</p>{Object.entries(suggestion.data).filter(([k])=>k!=='reason').map(([k,v])=><p key={k}><b>{k}</b> · {String(v)}</p>)}<button className="primary" onClick={apply}>Apply suggestion</button></>}
 {modal==='Export'&&<><p>Local export · H.264 + AAC · No generation credits</p>{missing.length?<p>Import or generate {missing.length} missing speaker take(s) before exporting. Select a turn and choose Create.</p>:<>{[['test','5-second test from playhead','720p'],['720','Full episode · '+stamp(total),'720p'],['1080','Full episode · '+stamp(total),'1080p']].map(([k,title,q])=><button key={k} className={'episode '+(quality===k?'chosen':'')} onClick={()=>U(k)}>{quality===k&&<Check/>}{title}<small>{q}</small></button>)}<button className="primary" onClick={()=>job({op:'export',quality,p,frame},null,onExport)}><Clapperboard/> Render MP4</button></>}<VideoStorage api={api} project={p.id} refresh={exportRevision} onDeleted={onDeleted}/></>}
 </Modal>}
 {busy&&<div className="shade"><div className="busy"><LoaderCircle/>{busy}</div></div>}
 {err&&<div className="error">{err}<button onClick={()=>E('')}><X/></button></div>}
 </>
}
window.addEventListener('pageshow',e=>{if(e.persisted&&csrf)location.reload()})
api('state').then(state=>{
 const root=createRoot(document.querySelector('#root'))
 if(!state.signature||(!state.openings&&!state.hosted&&location.port==='17949')){
  root.render(<main className="legacy"><h2>Parentology Studio</h2><p>This window is connected to the previous version. Use the desktop shortcut to start the updated editor.</p><a className="primary" href="http://127.0.0.1:17951/">Open updated studio</a></main>)
 }else if(!new URLSearchParams(location.search).has('new')&&new URLSearchParams(location.search).has('episode')&&state.projects.some(p=>p.id===new URLSearchParams(location.search).get('episode')))root.render(<Studio state={state}/>)
 else root.render(<Composer state={state} api={api}/>)
}).catch(e=>document.querySelector('#root').innerText=e.message)

