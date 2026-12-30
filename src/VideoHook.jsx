import React,{useEffect,useRef,useState} from 'react'
import {Film,Link2,LoaderCircle,Play,Pause,Volume2,VolumeX,Upload,Check} from 'lucide-react'
import './videoHook.css'

const seconds=n=>(n/30).toFixed(2).replace(/0$/,'')+'s'
const interval=({start,frames})=>seconds(start)+' – '+seconds(start+frames)

export default function VideoHook({api,script,host,current,onSelect}){
 const [view,setView]=useState(current?'saved':'link')
 const [url,setUrl]=useState(''),[file,setFile]=useState(null),[rights,confirm]=useState(false)
 const [busy,setBusy]=useState(''),[error,setError]=useState('')
 const [match,setMatch]=useState(null),[selection,setSelection]=useState(null),[mode,setMode]=useState('cover')
 const [muted,setMuted]=useState(false),[playing,setPlaying]=useState(false)
 const audible=match?.previewAudio??match?.audio
 const alive=useRef(true),player=useRef(null)
 useEffect(()=>{alive.current=true;return ()=>{alive.current=false}},[])
 const switchView=next=>{setError('');setView(next);confirm(false);setFile(null);setUrl('');setMatch(null)}
 async function find(){
   if(busy)return
   setError('')
   if(file&&file.size>120*1024**2){setError('Choose a video under 120 MB.');return}
   const data=new FormData()
   data.append('host',host);data.append('script',script);data.append('permission',rights?'yes':'')
   if(view==='link'){data.append('url',url.trim());data.append('previewVoice',rights?'yes':'no')}
   else data.append('video',file)
   setBusy(view==='link'?'Checking the reel':'Uploading the video')
   try{
     const task=await api('video-hooks',data)
     for(let i=0;i<720&&alive.current;i++){
       await new Promise(resolve=>setTimeout(resolve,1200))
       if(!alive.current)return
       const result=await api('video-hooks/'+task.id)
       if(result.status==='error')throw Error(result.message)
       if(result.status==='ready'){
         setMatch(result);setSelection(result.picks[0]);setMode('cover');setMuted(false);setPlaying(false)
         setFile(null);setUrl('');return
       }
       setBusy(result.message)
     }
     throw Error('Matching took too long. Try a shorter video.')
   }catch(e){setFile(null);setError(e.message)}finally{setBusy('')}
 }
 async function save(){
   if(busy)return
   setError('');setBusy('Saving your opening')
   try{
     const clip=await api('video-hooks/'+match.id+'/clip',{start:selection.start,frames:selection.frames,mode})
     if(alive.current)onSelect(clip)
   }catch(e){setError(e.message)}finally{setBusy('')}
 }
 function cue(pick,play=false){
   const el=player.current
   if(!el)return
   el.pause()
   el.currentTime=pick.start/30
   if(play){
     el.muted=!audible||muted
     el.play().catch(e=>{
       if(e.name!=='AbortError')setError('Could not play the preview. Press Play selection to retry.')
     })
   }
 }
 function playSelection(){
   if(player.current&&!player.current.paused)player.current.pause()
   else cue(selection,true)
 }
 function pick(moment,play=false){setSelection(moment);cue(moment,play)}
 function trimControls(field){
   const adjust=(e,play)=>pick({...selection,[field]:e.currentTarget.valueAsNumber},play)
   return {
     onChange:e=>adjust(e,false),
     onPointerUp:e=>adjust(e,true),
     onKeyUp:e=>{if(/^(Arrow|Home|End|Page)/.test(e.key))adjust(e,true)}
   }
 }
 function checkEnd(){
   const el=player.current
   if(el&&!el.paused&&el.currentTime>=(selection.start+selection.frames)/30)el.pause()
 }
 useEffect(()=>{
   if(!match||busy)return
   let id
   const tick=()=>{checkEnd();id=requestAnimationFrame(tick)}
   id=requestAnimationFrame(tick)
   return ()=>cancelAnimationFrame(id)
 },[selection,match,busy])
 const link=view==='link'
 return <div className="vhPanel">
 {busy?<div className="vhWait" role="status"><LoaderCircle/><strong>{busy}…</strong><p>Keep this window open. Matching runs on the studio server without generation credits.</p></div>:
 view==='saved'?<>
   <video className="vhSaved" controls playsInline src={'/media/'+current.file} muted={current.mode!=='intro'}/>
   <p>Selected {interval(current)} · {current.mode==='intro'?'Clip audio before the script':'Opening visual over your first line'}</p>
   <div className="vhRow"><button onClick={()=>switchView('link')}>Replace video</button><button onClick={()=>onSelect(null)}>Remove hook</button></div>
 </>:match?<>
   <div className="vhReview">
    <div className="vhPlayer"><video ref={player} playsInline muted={!audible||muted} preload="auto" src={'/api/video-hooks/'+match.id+'/preview'}
      onLoadedMetadata={()=>cue(selection)} onTimeUpdate={checkEnd} onClick={playSelection}
      onPlay={()=>setPlaying(true)} onPause={()=>setPlaying(false)} onEnded={()=>setPlaying(false)}/>
     <button onClick={playSelection}>{playing?<><Pause/>Pause</>:<><Play/>Play selection</>}</button></div>
    <div className="vhChoices"><strong>AI picks</strong>
     {match.picks.map((p,i)=><button key={p.start} aria-pressed={selection.start===p.start&&selection.frames===p.frames} onClick={()=>pick(p,true)}>
       <span>{i===0?'Best match':'Option '+(i+1)}</span><small>{interval(p)}</small></button>)}
    </div>
   </div>
   {audible?<div className="vhSound">
     <button onClick={()=>setMuted(v=>!v)} aria-label={muted?'Unmute preview':'Mute preview'}>{muted?<VolumeX/>:<Volume2/>}{muted?'Muted':'Sound on'}</button>
     <small>Release a slider to replay the selection.</small>
   </div>:<p>No preview audio available. You can upload a copy with sound.</p>}
   <label>Start <output>{seconds(selection.start)}</output><input type="range" min="0" max={match.total-selection.frames} value={selection.start}
      disabled={match.total===selection.frames} {...trimControls('start')}/></label>
   <label>Length <output>{seconds(selection.frames)}</output><input type="range" min="30" max={Math.min(150,match.total-selection.start)}
      disabled={match.total-selection.start===30} value={selection.frames} {...trimControls('frames')}/></label>
   {match.audio?<label>Final video audio<select value={mode} onChange={e=>{cue(selection);setMode(e.target.value)}}>
     <option value="cover">Play narration over the clip</option><option value="intro">Play clip sound before the script</option></select></label>:
     <p>{audible?'The Reel’s voice plays only in this preview. ':''}Your narration plays over the clip in the final video.</p>}
   {mode==='intro'&&<p>Clip audio adds {seconds(selection.frames)} before the first line. The opening quote stays off.</p>}
   <div className="vhRow"><button onClick={()=>switchView(view)}>Start over</button><button className="vhPrimary" onClick={save}><Check/>Use this moment</button></div>
 </>:<>
   <p>Find the moment that best matches your script. Preview the AI pick and fine-tune the cut.</p>
   <div className="vhRow"><button aria-pressed={link} onClick={()=>switchView('link')}><Link2/>Reel link</button><button aria-pressed={!link} onClick={()=>switchView('upload')}><Upload/>Upload video</button></div>
   {link?<><label>Public video link<input type="url" placeholder="https://www.instagram.com/reel/…" value={url} maxLength={8192} onChange={e=>setUrl(e.target.value)}/></label>
    <p>Public Instagram and Facebook reels or direct HTTPS video links. Original speech plays in the trim preview when available. If the site blocks downloads, upload your copy.</p></>:
    <label>Choose a video<input type="file" accept=".mp4,.mov,.webm" onChange={e=>setFile(e.target.files[0]||null)}/></label>}
   <p>MP4, MOV or WebM · 1 second to 3 minutes · Up to 120 MB. The preview is cropped to 9:16.</p>
   <label className="vhCheck"><input type="checkbox" checked={rights} onChange={e=>confirm(e.target.checked)}/>
    <span>I have permission to use this video{link?' and preview its original sound. It contains no protected music':', including its preview audio and any audio I keep'}.</span></label>
   {!script.trim()&&<p role="status">Add your script first so the AI can match it.</p>}
   <button className="vhPrimary" onClick={find} disabled={!script.trim()||!rights||!(link?url.trim():file)}><Film/>Find best moment</button>
 </>}
 {error&&<p role="alert">{error}</p>}
 </div>
}
