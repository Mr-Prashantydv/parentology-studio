import React, {useEffect, useRef, useState} from 'react'
import {labels, savedProvider} from './tools'
import MakeReel from './MakeReel'
import ModelPicker from './ModelPicker'
import VideoStorage from './VideoStorage'
import VideoHook from './VideoHook'
import {Film} from 'lucide-react'
import I from './StudioIcon'
import {lookNames, presenters, portrait} from './studioPortrait'
import {usePageMotion, useLookChange} from './studioMotion'
import {paintNarration} from './signature/narration.mjs'
import '@fontsource-variable/dm-sans'
import './compose.css'

const sample = "Vimal: Bachcha ro raha hai. ‘Chup ho jao’ ki jagah kya bolun?\n\nNavnidhi: Kaho, ‘Main yahin hoon. Ek hug chahiye, ya bas paas baithun?’"
const pages={create:'Create', projects:'Projects', avatars:'Avatars'}
const currentPage=()=>Object.hasOwn(pages,location.hash.slice(1))?location.hash.slice(1):'create'
const clock = n => Math.floor(n/60)+':'+String(n%60).padStart(2,'0')
const projectUrl = p => '/?episode='+encodeURIComponent(p.id)
const files = p => p.turns.flatMap(t=>t.cuts||[]).map(x=>x.thumb).filter(Boolean)
function recentItems(projects) {
  // Keep revisions together in Projects. Show different stories on the home page.
  const seen=new Set()
  return projects.filter(p=>{
    const key=p.title.split(' · ')[0].trim().toLowerCase()+'|'+(p.narrationOnly?'voice':p.studioLook||'')
    if (seen.has(key)) return false
    seen.add(key)
    return true
  }).slice(0,3)
}
function Title({text}){
  return <h1 aria-label={text}>{text.split(' ').map((word,i)=><React.Fragment key={i}>{i?' ':''}<span className="word" aria-hidden="true">{word}</span></React.Fragment>)}</h1>
}
function Photo({look,name,small=false,thumbnail=false}) {
  const [failed,setFailed]=useState(''),[useOriginal,fallback]=useState('')
  if(!look)return null
  const src=portrait(look,name)
  const preview=(small||thumbnail)&&useOriginal!==src
  if(failed===src)return <span className="photoMissing">{name} · Image unavailable</span>
  return <img className={small?'speakerFace':'hostPhoto'} src={preview?src.replace('.png','.thumb.jpg'):src}
    alt={small?'':name+' · '+lookNames[look]} onError={()=>preview?fallback(src):setFailed(src)}/>
}
function LookPicker({look,available,onSelect}) {
  return <div className="lookSwitch" role="group" aria-label="Studio look">
    {available.map(key=><button key={key} aria-pressed={look===key} aria-label={lookNames[key]}
       title={lookNames[key]} onClick={()=>onSelect(key)}>
       <span className="miniPair">{presenters.map(name=><Photo key={name} name={name} look={key} small/>)}</span>
    </button>)}
  </div>
}
function StudioPair({look,enlarge,tall=false,thumbnail=false}){
  const el=useRef(null)
  useLookChange(el,look)
  return <div ref={el} className={'studioPair'+(tall?' fullPortraits':'')}>
   {presenters.map(name=><div className="hostFrame" key={look+name}>
     <div className="portraitPhoto"><Photo look={look} name={name} thumbnail={thumbnail}/></div>
     <div className="hostName"><i aria-hidden="true"/>{name}</div>
   </div>)}
   {enlarge&&<button className="growPhoto" aria-label={'Enlarge '+lookNames[look]+' portraits'} onClick={enlarge}><I name="expand"/></button>}
  </div>
}
function VoiceSample({text}){
 const ref=useRef(null)
 useEffect(()=>{
   const ctx=ref.current.getContext('2d')
   ctx.save()
   ctx.scale(.3,.3)
   paintNarration(ctx,{text,duration:3},1,false)
   ctx.restore()
 },[text])
 return <canvas ref={ref} width="324" height="576"/>
}
function VoicePreview(){
 return <div className="voicePreview">
   <div className="voiceScenes" aria-hidden="true">
     {['Rain and tears','Together','Bedtime'].map(text=><VoiceSample key={text} text={text}/>)}
   </div>
   <div><h3>HeyGen voices, no avatars</h3>
   <p>Vimal and Navnidhi narrate over footage and photos. Animated illustrations fill any gaps.</p></div>
 </div>
}
function Connections({api}){
 const [state,set]=useState(null)
 async function check(){
   set('checking')
   try { set(await api('providers')) } catch { set('error') }
 }
 return <div className="connections">
   <button className="plainAction" type="button" disabled={state==='checking'} onClick={check}>
     {state==='checking'?'Checking sign-ins…':'Check connections'} <I name="arrow"/>
   </button>
   <div role="status">
     {state==='error'&&<p>Couldn’t read sign-ins. Check the studio connection and try again.</p>}
     {state&&typeof state==='object'&&<dl>
       {Object.entries({...labels,heygen:'HeyGen',magnific:'Magnific'}).map(([key,name])=>
         <div key={key}><dt>{name}</dt><dd>{state[key]||'Unavailable'}</dd></div>)}
     </dl>}
   </div>
 </div>
}
function BrowserSessions({api}){
 const [others,count]=useState(null),[message,report]=useState(''),[busy,pending]=useState(false)
 async function check(){
   pending(true)
   try{
     const result=await api('sessions')
     count(result.others)
     report(result.others===0?'Only this browser is signed in.':
       (result.others===1?'1 other session is active.':result.others+' other sessions are active.')+
       ' Signing them out keeps this browser connected. Running jobs will continue.')
   }catch{report('Couldn’t check sessions. Try again.')}
   finally{pending(false)}
 }
 async function revoke(){
   pending(true)
   try{
     const {revoked}=await api('sessions/revoke-others',{confirmed:true})
     report(!revoked?'No other sessions were active.':
       (revoked===1?'Signed out 1 other session.':'Signed out '+revoked+' other sessions.'))
   }catch{report('Couldn’t confirm sign-out. Check the sessions again.')}
   finally{count(null);pending(false)}
 }
 return <div className="connections">
   {!(others>0)&&<button className="plainAction" type="button" disabled={busy} onClick={check}>
     {busy?'Checking sessions…':'Check browser sessions'} <I name="arrow"/>
   </button>}
   <div role="status">{message&&<p>{message}</p>}</div>
   {others>0&&<>
     <button type="button" className="plainAction" onClick={revoke} disabled={busy}>
       {busy?'Signing out…':'Sign out other sessions'}
     </button>
     <button type="button" className="plainAction" onClick={()=>{count(null);report('')}} disabled={busy}>Cancel</button>
   </>}
 </div>
}
function ShowDialog({title,close,wide,children}){
  const ref=useRef(null)
  useEffect(()=>{
    const dialog=ref.current
    const prev=document.body.style.overflow
    dialog.showModal()
    document.body.style.overflow='hidden'
    return ()=>{dialog.close(); document.body.style.overflow=prev}
  },[])
  return <dialog ref={ref} className={'studioDialog'+(wide?' wideDialog':'')} aria-labelledby="dialogHeadline" data-lenis-prevent
    onCancel={e=>{e.preventDefault();close()}} onClick={e=>{if(e.target===ref.current) close()}}>
   <div><div className="topline dialogTop"><h2 id="dialogHeadline">{title}</h2><button aria-label="Close" onClick={close}><I name="close"/></button></div>{children}</div>
  </dialog>
}
function Projects({projects,runs,openRun,recent=false}) {
  const [search,setSearch]=useState('')
  const list=recent?recentItems(projects):projects.filter(p=>p.title.toLowerCase().includes(search.trim().toLowerCase()))
  const used=new Set()
  return <div className="projectList enter">
    {recent?<div className="topline"><h2>Recent projects</h2><a href="#projects">View all <I name="arrow"/></a></div>:
      <div className="projectSearch"><I name="search"/><input type="search" placeholder="Search projects" aria-label="Search projects" value={search} onChange={e=>setSearch(e.target.value)}/></div>}
    <div className="projectGrid">{list.map(p=>{
      const thumbs=files(p)
      const chosen=thumbs.find(x=>!used.has(x))||thumbs[0]
      const img=chosen?'/media/'+chosen:null
      const studio=p.studioLook&&Object.hasOwn(lookNames,p.studioLook)
      used.add(chosen)
      const run=runs.find(x=>x.project===p.id)
      const last=p.exports?.[0], seconds=Math.round(last?.duration||p.turns.reduce((s,t)=>s+t.duration/t.speed,0))
      const contents=<><div className="recentArt">{studio?<span className="miniPair">{[...new Set(p.turns.map(t=>t.speaker))].map(name=><Photo key={name} name={name} look={p.studioLook} small/>)}</span>:img?<img src={img} alt="" loading="lazy" onError={e=>e.target.style.visibility='hidden'}/>:<I name="blank"/>}
        <span>{clock(seconds)}</span></div><span className="projectCopy"><strong>{p.title}</strong>
        <span>{run?run.status==='working'?'In progress':'Review needed':last?'Exported':'Draft'}{p.narrationOnly?' · Voice only':p.studioLook?' · '+lookNames[p.studioLook]:''}</span></span><I name="arrow"/></>
      return run?<button className="projectItem" key={p.id} onClick={()=>openRun(run)}>{contents}</button>:
        <a className="projectItem" key={p.id} href={projectUrl(p)}>{contents}</a>
    })}</div>
    {!list.length&&<p className="emptyProjects">{search?'No projects match your search.':'Your projects will appear here after you create your first reel.'}</p>}
  </div>
}
function Logo() {
  return <a href="#create" className="studioBrand" aria-label="Parentology home">
   <svg aria-hidden="true" viewBox="0 0 40 40" fill="none"><path d="M6 12C6 5 13 2 19 5L33 13Q42 19 33 26L18 35Q6 41 6 28Z" fill="currentColor"/>
    <path d="M14 16v8m5-12v16m5-12v8m5-6v4" stroke="#fff" strokeLinecap="round" strokeWidth="2.55"/></svg>
   <span>Parentology</span>
  </a>
}
function usePreview(script,host,api){
 const [answer,update]=useState(null)
 useEffect(()=>{
   let current=true
   if(!script.trim()){ update(null);return }
   const timer=setTimeout(async()=>{
    try {const data=await api('script-preview',{script,host});if(current)update({script,host,data})}
    catch(e){if(current)update({script,host,error:e.message})}
   },270)
   return ()=>{current=false;clearTimeout(timer)}
 },[script,host,api])
 return answer?.script===script&&answer.host===host?answer:{pending:!!script.trim()}
}

export default function Composer({state,api}){
 const root=useRef(),input=useRef(),file=useRef(),guard=useRef(false)
 const [page,setPage]=useState(currentPage),[modal,show]=useState(''),[err,error]=useState(''),[busy,wait]=useState(false)
 const [data,setData]=useState(state),[status,setStatus]=useState(null),[runs,setRuns]=useState(state.productions||[])
 const available=(data.studioLooks||[]).filter(k=>Object.hasOwn(lookNames,k))
 const [selection,choose]=useState(()=>localStorage.lastLook)
 const look=available.includes(selection)?selection:available[0]
 const parent=state.projects.find(p=>p.id===new URLSearchParams(location.search).get('remake'))
 const [narration,chooseVoice]=useState(()=>!!parent?.narrationOnly)
 const [videoHook,setVideoHook]=useState(()=>parent?.videoHook||null)
 const canProduce=!!look||narration
 const [script,setScript]=useState(()=>parent?[...parent.turns.map(t=>t.speaker+': '+t.text),...(parent.directions||[])].join('\n\n'):'')
 const [host,setHost]=useState('Both'),[title,setTitle]=useState(parent?parent.title.slice(0,79)+' · New cut':'')
 const [hook,setHook]=useState('auto'),[showPhoto,setPhoto]=useState('')
 const [provider,setProvider]=useState(savedProvider)
 const [model,setModel]=useState(localStorage['model-'+provider]||'')
 const [planning,plan]=useState(()=>['full','local','web'].includes(localStorage.studioPlanning)?localStorage.studioPlanning:'web')
 const [discover,stock]=useState(localStorage.offerStock!=='no')
 const [useMetrics,metrics]=useState(false)
 const preview=usePreview(script,host,api),brief=preview.data
 const valid=!!(brief&&!busy)
 const words=brief?.wordCount??(script.trim()?script.trim().split(/\s+/).length:0)
 const best=data.projects.flatMap(p=>p.metrics||[]).sort((a,b)=>b.rate-a.rate)[0]
 usePageMotion(root,page,modal)
 useEffect(()=>{
   const change=()=>{show('');setPage(currentPage());window.scrollTo(0,0)}
   window.addEventListener('hashchange',change)
   return ()=>window.removeEventListener('hashchange',change)
 },[])
 // Keep minimized approvals attached to the correct project while a run advances.
 const working=runs.filter(r=>r.status==='working').map(r=>r.id).join(',')
 useEffect(()=>{
   if(!working||modal==='run')return
   let off=false,timer
   const poll=async()=>{
    try{
     const results=await Promise.all(working.split(',').map(k=>api('productions/'+k)))
     if(off)return
     if(results.some(r=>r.status!=='working')){
       const fresh=await api('state')
       if(!off){setData(fresh);setRuns(fresh.productions||[])}
     }
    }catch{ /* A temporarily unavailable local server can be polled again. */ }
    if(!off)timer=setTimeout(poll,3500)
   }
   timer=setTimeout(poll,2200)
   return ()=>{off=true;clearTimeout(timer)}
 },[working,modal,api])
 function setLook(k){
   if(!available.includes(k))return
   localStorage.lastLook=k;choose(k);chooseVoice(false)
 }
 function changeScript(text){error('');setScript(text);setHook('auto');if(!text.trim()){setHost('Both');setTitle('');setVideoHook(null)}}
 function previewLook(key){setPhoto(key);show('preview')}
 async function insertText(load) {
   if(busy)return
   const target=input.current, start=target.selectionStart, end=target.selectionEnd
   try{
     const added=(await load()).replace(/\r\n?/g,'\n')
     if(!added.trim())throw Error('No text found. Paste your script into the text box.')
     if(added.length+script.length-(end-start)>40000)throw Error('Use up to 40,000 characters.')
     changeScript(script.slice(0,start)+added+script.slice(end))
     requestAnimationFrame(()=>{target.focus();target.setSelectionRange(start+added.length,start+added.length)})
   }catch(e){error(e.message)}
 }
 async function openRun(run){
   try{const current=await api('productions/'+run.id);track(current)
     if(current.status!=='cancelled')show('run')
     else reload()
   }catch(e){error(e.message)}
 }
 function track(run){
   setStatus(run)
   setRuns(items=>[run,...items.filter(x=>x.id!==run.id)].filter(x=>['working','waiting','failed'].includes(x.status)))
 }
 async function reload(){
   try {const fresh=await api('state');setData(fresh);setRuns(fresh.productions||[])}
   catch(e){error(e.message)}
 }
 function close(){
   if(modal==='run')reload()
   show('')
 }
 async function start(draft=false){
   if(guard.current||!valid)return
   guard.current=true;wait(true);error('')
   const source={title,script,host,videoHook,hook:videoHook?.mode==='intro'?'none':hook,useMetrics,...(narration?{voice:'narration'}:look?{studioLook:look}:{recordingsOnly:true})}
   try{
     if(draft||!canProduce){
       const p=await api('studio-drafts',source)
       location.assign(projectUrl(p))
       return
     }
     const run=await api('productions',{...source,editStyle:'signature',provider,model:planning==='local'?'':model,
       mode:planning==='full'?'assisted':'automatic',webResearch:planning!=='local',quality:'1080',discover,
       ...(!narration?{voice:'presenter',performance:{expression:'auto',aspectRatio:'9:16'}}:{})})
     track(run);show('run');reload()
   }catch(e){error(e.message)}
   finally{guard.current=false;wait(false)}
 }
 function settings(){
   return <div className="optionFields">
    <label>Planning<select value={planning} onChange={e=>{localStorage.studioPlanning=e.target.value;plan(e.target.value)}}>
     <option value="web">Automatic edit with web research</option>
     <option value="full">Live Director, Research and Creative</option>
     <option value="local">Local planning and saved sources</option>
    </select></label>
    {planning!=='local'&&<><label>Planning provider<select value={provider} onChange={e=>{const k=e.target.value;setProvider(k);localStorage.provider=k;setModel(localStorage['model-'+k]||'')}}>{Object.entries(labels).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label>
      <ModelPicker key={provider} api={api} provider={provider} model={model}
        onChange={value=>{setModel(value);localStorage['model-'+provider]=value}}/></>}
    <label className="checkRow"><input type="checkbox" checked={discover} onChange={e=>{localStorage.offerStock=e.target.checked?'yes':'no';stock(e.target.checked)}}/>Offer stock searches for missing visuals</label>
    {best&&<label className="checkRow"><input type="checkbox" checked={useMetrics} onChange={e=>metrics(e.target.checked)}/>Use timing and captions from the highest retention edit</label>}
    <p>Each model request, new HeyGen take and stock order needs approval. Your subscription may charge for extra usage.</p>
    <button className="plainAction" type="button" onClick={()=>show('storage')}><I name="blank"/>Manage videos<I name="arrow"/></button>
    <Connections api={api}/>
    {state.hosted&&<BrowserSessions api={api}/>}
    <button className="mainCTA" onClick={close}>Done</button>
   </div>
 }
 const pending=runs[0]
 return <div className="composer" ref={root}>
 <div className="appBar"><div className="appFrame">
   <Logo/>
   <div className="appNav" role="navigation" aria-label="Studio navigation">
    {Object.entries(pages).map(([key,text])=><a href={'#'+key} key={key} aria-current={page===key?'page':undefined}><I name={key}/>{text}</a>)}
   </div>
   <div className="utility"><button aria-label="How it works" title="How it works" onClick={()=>show('help')}><I name="question"/></button>
    <button title="Settings" aria-label="Settings" onClick={()=>show('settings')}><I name="settings"/></button>
    {state.hosted&&<button title="Sign out" aria-label="Sign out" onClick={async()=>{try{await api('signout',{});location.replace('/signin')}catch(e){error(e.message)}}}><I name="logout"/></button>}
   </div>
 </div></div>
 <div className="workArea" role="main">
 {pending&&<button className="pendingRow" onClick={()=>openRun(pending)}><I name="clock"/><span>{pending.title}{pending.voice==='narration'?' · Voice only':pending.studioLook?' · '+lookNames[pending.studioLook]:''}</span><b>{pending.status==='working'?'In progress':'Review needed'}</b><I name="arrow"/></button>}
 {err&&<div role="alert" className="composerAlert">{err}<button aria-label="Dismiss" onClick={()=>error('')}><I name="close"/></button></div>}
 {page==='create'?<>
  <div className="intro"><Title text="Create a reel"/><p>{parent?'Choose a format for this script. Your original project stays intact.':'Paste your script, choose a format, and we’ll handle the edit.'}</p></div>
  <div className="workspace">
   <div className="scriptPane enter">
    <div className="topline"><h2><I name="script"/>Your script</h2>
      {!script.trim()?<button className="sampleBtn" onClick={()=>{changeScript(sample);input.current.focus()}}><I name="sample"/>Try a sample</button>:
       <button className="sampleBtn" onClick={()=>{setHost('Both');changeScript('');input.current.focus()}}><I name="clear"/>Clear</button>}
    </div>
    <div className="writingBox">
     <div className="writingArea"><textarea ref={input} maxLength={40000} aria-label="Episode script" aria-describedby="intakeStatus" spellCheck={false} placeholder="Paste or type your script here…" value={script} onChange={e=>changeScript(e.target.value)}/>
      {!script&&<div className="example" aria-hidden="true"><p><b>Vimal:</b> What should I say when my child cries?</p><p><b>Navnidhi:</b> Try saying, “I’m right here with you.”</p></div>}
     </div>
     <div className="writingTools">
      <button onClick={()=>insertText(async()=>{try{return await navigator.clipboard.readText()}catch{input.current.focus();throw Error('Use Ctrl+V or your device’s Paste command in the script box.')}})}><I name="paste"/>Paste</button>
      <button onClick={()=>file.current.click()} title="Import .txt, .md, .srt or .vtt"><I name="importFile"/>Import</button>
      <input hidden ref={file} type="file" accept=".txt,.md,.srt,.vtt,text/plain,text/markdown,text/vtt" onChange={e=>{
        const f=e.target.files?.[0];e.target.value=''
        if(f)insertText(async()=>{if(f.size>200000||!/[.](txt|md|srt|vtt)$/i.test(f.name))throw Error('Choose a text, Markdown, SRT or VTT script up to 40,000 characters.');return f.text()})
      }}/>
      <span className="wordCount">{words} word{words===1?'':'s'}<i/> <I name="clock"/>{brief?'~':''}{clock(brief?.seconds||0)}</span>
     </div>
    </div>
    <div className="intakeStatus" id="intakeStatus" aria-live="polite">
      {preview.error?<div className="speakerFix"><span>{preview.error}</span>{preview.error.includes('unlabelled')&&presenters.map(n=><button key={n} onClick={()=>setHost(n)}>{n}</button>)}</div>:
       brief?<button className="detected" onClick={()=>show('speakers')}>{brief.speakers.map(n=><span key={n}><Photo name={n} look={!narration&&look} small/>{n} · {brief.counts[n]}</span>)}Review lines <I name="arrow"/></button>:
        <span><I name="avatars"/>{preview.pending?'Checking speakers…':'Vimal and Navnidhi are detected automatically.'}</span>}
    </div>
   </div>
   <div className="castPane enter">
    <div className="topline">
     {data.narrationReady||narration?<div className="formatChoice" role="group" aria-label="Reel format">
       <button aria-pressed={!narration} onClick={()=>chooseVoice(false)}>{look?'Avatars':'Recordings'}</button>
       <button aria-pressed={narration} onClick={()=>chooseVoice(true)}>Voice only</button>
     </div>:<h2><I name="avatars"/>Studio look</h2>}
     {look&&!narration&&<a href="#avatars" className="currentLook" title="Browse all looks"><I name={look}/>{lookNames[look]}<I name="arrow"/></a>}
    </div>
    {narration?<VoicePreview/>:look?<><StudioPair look={look} enlarge={()=>previewLook(look)}/>
      <LookPicker look={look} available={available} onSelect={setLook}/></>:
      <div className="recordingStart"><I name="script"/><h3>Use your recordings</h3>
       <p>Open a storyboard, choose a speaker’s line and import an MP4. Studio looks appear here once the private portraits are installed.</p>
      </div>}
   </div>
   <div className="actionPane enter">
    <button className="vhEntry" data-active={!!videoHook} onClick={()=>show('videoHook')}>
     {videoHook?<img src={'/media/'+videoHook.thumb} alt=""/>:<Film/>}Video hook
     <small>{videoHook?(videoHook.frames/30).toFixed(1)+'s · Review':'Reel link or upload'}</small><I name="arrow"/>
    </button>
    <div className="optionStrip">
     <button disabled={videoHook?.mode==='intro'} onClick={()=>show('hook')}><I name="hook"/>{videoHook?.mode==='intro'?'Quote off':hook==='auto'?'Auto hook':hook==='none'?'No hook':'Selected hook'}<I name="arrowDown"/></button>
     {canProduce&&<button onClick={()=>show('settings')}><I name="web"/>{planning==='local'?'Saved sources':'Web research'}<I name="arrowDown"/></button>}
     <button aria-label="Episode options" title="Episode options" onClick={()=>show('options')}><I name="tune"/></button>
    </div>
    <button className="mainCTA" disabled={busy||!!preview.pending} onClick={()=>{
      if(!valid){input.current.focus();if(!script.trim())error('Paste your script or try the sample first.');return}
      start()
    }}><I name="spark"/>{busy?'Preparing…':canProduce?'Create reel':'Create storyboard'}<I name="arrow"/></button>
    <span className="gateNote"><I name="approve"/> {canProduce?'You’ll approve any credit use first.':'Your storyboard uses no credits.'}</span>
   </div>
  </div>
  {data.projects.length>0&&<Projects recent projects={data.projects} runs={runs} openRun={openRun}/>}
 </>:page==='projects'?<>
  <div className="intro topline projectHeader"><Title text="Projects"/><div>
    <button className="plainAction" onClick={()=>show('storage')}><I name="blank"/>Manage videos</button>
    <a className="newReel" href="#create"><I name="add"/>New reel</a>
  </div></div>
  <Projects projects={data.projects} runs={runs} openRun={openRun}/>
 </>:<>
  <div className="intro"><Title text="Avatars"/><p>Choose a matched pair for Vimal and Navnidhi. Your script stays in place.</p></div>
  <div className="lookLibrary">{available.map(k=><div key={k} className="enter" data-selected={!narration&&look===k}><div className="topline"><h2><I name={k}/>{lookNames[k]}</h2>
    <button className="selectLook" aria-label={'Use '+lookNames[k]} aria-pressed={!narration&&look===k} onClick={()=>{setLook(k);location.hash='create'}}>{!narration&&look===k?'Selected':'Use look'}<I name={!narration&&look===k?'check':'arrow'}/></button></div>
    <StudioPair look={k} enlarge={()=>previewLook(k)} thumbnail tall/></div>)}</div>
    {!available.length&&<p>The approved studio portraits are missing from private media.</p>}
 </>}
 </div>
 {modal&&<ShowDialog key={modal} wide={modal==='preview'} close={close} title={{preview:lookNames[showPhoto],options:'Episode options',settings:'Settings',storage:'Manage videos',help:'How it works',hook:'Opening hook',videoHook:'Video hook',speakers:'Speaker review',run:'Reel status'}[modal]}>
  {modal==='videoHook'&&<VideoHook api={api} script={script} host={host} current={videoHook} onSelect={v=>{setVideoHook(v);close()}}/>}
  {modal==='storage'&&<VideoStorage api={api} onDeleted={reload}/>}
  {modal==='preview'&&<StudioPair look={showPhoto} tall/>}
  {modal==='settings'&&settings()}
  {modal==='options'&&<div className="optionFields">
    <label>Episode title <span>optional</span><input maxLength={90} value={title} placeholder="Use the opening words" onChange={e=>setTitle(e.target.value)}/></label>
    <label>Speaker for unlabelled text<select value={host} onChange={e=>{setHost(e.target.value);setHook('auto')}}><option value="Both">Detect from labels</option>{presenters.map(n=><option key={n}>{n}</option>)}</select></label>
    <p>Speaker labels always take priority. Open a storyboard to make changes in the full editor without starting a production.</p>
    <button className="plainAction" disabled={!valid} onClick={()=>{close();start(true)}}>Create storyboard <I name="arrow"/></button>
    <button className="mainCTA" onClick={close}>Done</button>
  </div>}
  {modal==='hook'&&<div className="optionFields">
   <p>Show a short quote at the start of the reel. Spoken lines stay in their original order.</p>
   {[{text:'auto',name:'Automatically pick a question'},...(brief?.hooks||[]).map(h=>({...h,name:h.text})),{text:'none',name:'No opening quote'}].map(item=>
     <button key={item.text} className="hookChoice" aria-pressed={hook===item.text} onClick={()=>{setHook(item.text);close()}}>
      <span>{item.speaker&&<small>{item.speaker} · Line {item.turn}</small>}{item.name}</span>{hook===item.text&&<I name="check"/>}</button>)}
   <p>{!brief?'Paste a script to see suggestions.':!brief.hooks.length?'No short quotes found. The reel will open on the first spoken line.':'Auto uses a short question when available. Otherwise the reel starts with the first line.'}</p>
  </div>}
  {modal==='speakers'&&brief&&<div className="optionFields">
    <p>{brief.turnCount} speaking {brief.turnCount===1?'turn':'turns'} · About {clock(brief.seconds)}</p>
    {brief.turns.map((t,i)=><div className="speechRow" key={i}><Photo name={t.speaker} look={!narration&&look} small/><div><b>{t.speaker}</b><p>{t.text}</p></div></div>)}
    {brief.directions.length>0&&<p>Editing notes · {brief.directions.join(' · ')}</p>}
    <button className="plainAction" onClick={()=>{close();input.current?.focus()}}>Back to script</button>
  </div>}
  {modal==='help'&&<div className="optionFields">
    <h3>1. Paste your script</h3><p>Start each speaker on a new line with “Vimal:” or “Navnidhi:”. Paste the whole conversation or import a text file. Select the speaker count to check the lines.</p>
    <h3>2. Choose the format</h3><p>Show the hosts on camera with Avatars, or choose Voice only for a narrated reel with footage, photos and graphics. Matching recordings are reused. A new voice needs your approval for each line.</p>
    <h3>3. Create and review</h3><p>Approve web research to check sources and find visuals, or use local planning. We’ll ask before each paid request. You can also import your own takes. Finished reels are ready for review in Projects.</p>
    <button className="mainCTA" onClick={close}>Got it</button>
    <small>Solar icons by 480 Design · <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noreferrer">CC BY 4.0</a></small>
  </div>}
  {modal==='run'&&status&&<MakeReel key={status.id} initial={status} api={api} provider={provider} model={model} onRun={track} onFinish={r=>location.assign('/?episode='+r.project)} close={close}/>}
 </ShowDialog>}
 </div>
}
