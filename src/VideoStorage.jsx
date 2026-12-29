import React,{useEffect,useRef,useState} from 'react'
import {Download,HardDrive,Play,RefreshCw,Trash2,X} from 'lucide-react'
import './video-storage.css'

function size(bytes){
  const unit=bytes>=1e9?'GB':bytes>=1e6?'MB':bytes>=1e3?'KB':'B'
  const value=bytes/({GB:1e9,MB:1e6,KB:1e3,B:1}[unit])
  return value.toLocaleString(undefined,{maximumFractionDigits:1})+' '+unit
}

function details(item){
  const quality=item.quality==='test'?'Test':item.quality&&item.quality+'p'
  const duration=item.duration>0&&item.duration.toFixed(1)+'s'
  const date=new Date(item.created*1000).toLocaleString(undefined,{dateStyle:'medium',timeStyle:'short'})
  return [item.opening,quality,duration,date].filter(Boolean).join(' · ')
}

// Release playback and pending range reads when the preview closes, before deletion.
function previewRef(video){
  return ()=>{
    video.pause()
    video.removeAttribute('src')
    video.load()
  }
}

export default function VideoStorage({api,project,onDeleted,refresh=0}){
  const [items,setItems]=useState(null)
  const [reload,setReload]=useState(0)
  const [preview,setPreview]=useState(null)
  const [confirm,setConfirm]=useState(null)
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  const [notice,setNotice]=useState('')
  const trigger=useRef(null),status=useRef(null)

  useEffect(()=>{
    let active=true
    setItems(null)
    setError('')
    setPreview(null)
    setConfirm(null)
    setNotice('')
    api('exports').then(data=>{
      if(active)setItems(data.items.filter(item=>project==null||item.project===project))
    }).catch(err=>{if(active)setError(err.message||'Couldn’t load videos.')})
    return ()=>{active=false}
  },[api,project,reload,refresh])

  function cancel(){
    setConfirm(null)
    setError('')
    trigger.current?.focus()
  }

  async function remove(item){
    if(busy||item.locked||preview||confirm!==item.id)return
    setBusy(true)
    setError('')
    try{
      const result=await api('exports/'+item.id+'/delete',{project:item.project,confirmed:true})
      setItems(list=>list&&list.filter(entry=>entry.id!==item.id))
      setConfirm(null)
      setNotice('Video deleted. Freed '+size(result.freed)+'.')
      status.current?.focus()
    }catch(err){
      setError(err.message||'Couldn’t delete this video.')
      return
    }finally{setBusy(false)}
    onDeleted?.(item)
  }

  if(!items)return <div className="videoStorage">
    {error?<><p role="alert">{error}</p><button type="button" onClick={()=>setReload(n=>n+1)}>Try again</button></>:<p role="status">Loading videos…</p>}
  </div>
  return <div className="videoStorage">
    <div className="vsSummary">
      <HardDrive aria-hidden="true"/>
      <span>{items.length} {items.length===1?'video':'videos'}</span>
      <strong>{size(items.reduce((sum,item)=>sum+item.bytes,0))}</strong>
      <button type="button" disabled={busy} aria-label="Refresh video list" title="Refresh video list" onClick={()=>setReload(n=>n+1)}><RefreshCw/></button>
    </div>
    <div role="status" tabIndex={-1} ref={status}>{notice}</div>
    {!items.length&&<p>No finished videos to manage{project!=null?' for this project':''}.</p>}
    {items.map(item=>{
      const path='/exports/'+item.id
      const playing=preview===item.id,asking=confirm===item.id
      const title=item.title||'Untitled video'
      return <div className="vsEntry" role="group" aria-label={title} key={item.id}>
        <div className="vsHeading"><strong>{title}</strong><span>{size(item.bytes)}</span></div>
        <div className="vsDetails">{details(item)}</div>
        <div className="vsActions">
          <button type="button" disabled={busy} aria-expanded={playing} onClick={()=>{
            setConfirm(null)
            setError('')
            setPreview(playing?null:item.id)
          }}>{playing?<X/>:<Play/>}{playing?'Hide':'Preview'}</button>
          <a href={path+'.mp4'} aria-label="Download MP4" download><Download/>MP4</a>
          {!item.locked&&<button type="button" className="vsDelete" disabled={busy} aria-expanded={asking} onClick={event=>{
            if(asking)return cancel()
            trigger.current=event.currentTarget
            setPreview(null)
            setNotice('')
            setError('')
            setConfirm(item.id)
          }}><Trash2/>Delete</button>}
        </div>
        {item.locked&&<div className="vsDetails">This project is in use. Refresh the list when it finishes to delete this video.</div>}
        {playing&&<>
          <video ref={previewRef} src={path+'.mp4'} aria-label={title} controls playsInline preload="metadata"/>
          {item.files.includes('srt')&&<a href={path+'.srt'} download>Subtitles</a>}
          {item.files.includes('csv')&&<a href={path+'.csv'} download>Shot list</a>}
        </>}
        {asking&&!item.locked&&<div className="vsConfirm" role="group" aria-label="Confirm deletion" onKeyDown={e=>{
          if(e.key==='Escape'&&!busy){e.preventDefault();e.stopPropagation();cancel()}
        }}>
          <strong>Delete this video and free {size(item.bytes)}?</strong>
          <p id={'delete-info-'+item.id}>This also removes any captions, shot list and insights for this video. Your project and source files are kept. This can’t be undone.</p>
          {error&&<p role="alert">{error}</p>}
          <div className="vsActions">
            <button type="button" autoFocus disabled={busy} onClick={cancel}>Cancel</button>
            <button type="button" className="vsRemove" aria-describedby={'delete-info-'+item.id}
              disabled={busy} onClick={()=>remove(item)}>{busy?'Deleting…':'Delete permanently'}</button>
          </div>
        </div>}
      </div>
    })}
  </div>
}
