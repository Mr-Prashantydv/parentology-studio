'use strict'
const $=id=>document.getElementById(id)
const {board,media,frames,model,papers,opener=[]}=JSON.parse($('data').textContent)
const revised=board.revision>=2
const motion=board.motion
const {beats,checks}=board
const {fps,frames:total}=checks
const esc=value=>String(value).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const num=i=>String(i).padStart(2,'0')
const seconds=f=>(f/fps).toFixed(2)
const duration=s=>seconds(s.stop-s.start)+'s'
const range=s=>seconds(s.start)+' – '+seconds(s.stop)+'s'
const contains=(s,f)=>f>=s.start&&f<s.stop
const inserts=b=>b.shots.filter(s=>s.kind!=='presenter')
const paths=$('paths').innerHTML
const caption=c=>c.text.split(' ').map((w,i)=>c.highlight.includes(i)?'<mark>'+esc(w)+'</mark>':esc(w)).join(' ')
const still=f=>'<img src="'+esc(f.file)+'" alt="'+esc(media[f.media].title||media[f.media].speaker)+'" data-poster="'+esc(media[f.media].poster)+'"'+(revised?' style="transform:scale('+scaleAt(f.view,f.frame,f.at,f.until)+')"':'')+'>'
const clipName=s=>s.kind==='presenter'?media[s.host].speaker:s.kind==='cutaway'?media[s.asset].title:'Question mark over '+media[s.host].speaker
const typeName=s=>s.kind==='cutaway'?'B-roll':s.kind==='graphic'?'Graphic concept':revised?viewName(s.view):'Presenter'
const linkTo=b=>'../director-research-live/index.html#line-'+b.beat
document.addEventListener('error',e=>{
 const node=e.target
 if(node.tagName==='IMG'&&node.dataset.poster){
   const url=node.dataset.poster
   delete node.dataset.poster
   node.src=url
 }
},true)
$('model').textContent=({codex:'Codex CLI',claude:'Claude CLI',local:'Local draft',hosts:'Presenter fallback'})[board.mode]
$('model').title=model
$('stats').innerHTML=[checks.seconds+' sec','9:16',beats.length+' scenes','Vimal & Navnidhi'].map(t=>'<span>'+esc(t)+'</span>').join('')
$('flags').textContent=checks.review_flags+' claims to review ↘'
$('grid').innerHTML=beats.map((b,i)=>{
 const f=frames[i].at(-1)
 const clips=inserts(b).filter(s=>s.kind==='cutaway')
 const label=clips.length===0?(f.kind==='graphic'?'Graphic concept':b.speaker):clips.length===1?'B-roll':'B-roll × '+clips.length
 const inset=frames[i].length>1?'<span class="inset">'+still(frames[i][0])+'</span>':''
 return '<button class="card" data-scene="'+i+'" aria-label="Review scene '+b.beat+', '+esc(b.title)+'">'+
  '<span class="picture">'+still(f)+(f.kind==='graphic'?paths:'')+inset+(motion&&f.frame<motion.stop?motionGraphic(f.frame):revised?badge(f.overlay,b.speaker):'')+
  '<span class="number">'+num(b.beat)+'</span>'+(b.sensitive?'<span class="flag">Review</span>':'')+
  '<span class="cap">'+caption(f.caption)+'</span><span class="tag">'+esc(label)+'</span></span>'+
  '<span class="cardtitle">'+esc(b.title)+'</span><span class="time">'+range(b)+'</span></button>'
}).join('')
const extras=beats.flatMap((b,i)=>inserts(b).map((s,j)=>({s,f:frames[i][j]})))
$('cuts').innerHTML=extras.map(({s,f})=>'<button class="cut" data-frame="'+s.start+'"><span class="small">'+still(f)+(s.kind==='graphic'?paths:'')+
 '</span><span><span class="meta">'+range(s)+' &nbsp; · &nbsp; '+typeName(s)+'</span><strong>'+esc(clipName(s))+'</strong></span><span class="jump">↗</span></button>').join('')||'<p>Both presenters stay on camera for their entire turns.</p>'
$('questions').innerHTML=(board.gaps.length?board.gaps.map((q,i)=>'<p class="question"><b>'+num(i+1)+'</b><span>'+esc(q)+'</span></p>'):
 board.review_flags.map(x=>'<p class="question"><b>'+num(x.beat)+'</b><span>'+esc(x.message)+'</span></p>')).join('')
$('rights').textContent=board.pending_assets.length?
 'The '+board.pending_assets.length+' stock shots use muted previews. Check rights and obtain originals before publishing. If a preview is unavailable, the presenter stays on screen.':
 'Only existing presenter recordings are required.'
document.querySelectorAll('[data-scene]').forEach(n=>n.onclick=()=>openAt(beats[+n.dataset.scene].start))
document.querySelectorAll('[data-frame]').forEach(n=>n.onclick=()=>openAt(+n.dataset.frame))
$('play').onclick=()=>openAt(0,true)

// Both original recordings are the clock. Cutaways are silent overlays synced to it.
// Native previews are loaded only on opening the player. Nothing is exported or posted.
const videos=new Map()
let frame=0,scene=-1,active=null,running=false,muted=false,ended=false,over=null,loop=0
let sequence=0,limit=total
$('seek').max=total-1
$('overlay').innerHTML=paths
function preparePlayer(){
 const shots=beats.flatMap(inserts)
 for(const [key,a] of Object.entries(media)){
   if(videos.has(key))continue
   if(!key.startsWith('host:')&&!shots.some(s=>s.asset===key&&s.start<limit))continue
   const v=document.createElement('video')
   const host=key.startsWith('host:')
   v.playsInline=true
   v.preload='auto'
   v.muted=!host||muted
   if(host)v.poster=a.poster
   v.style.objectPosition=(a.position||'50%')+' center'
   v.dataset.key=key
   if(!host){
     const s=shots.find(x=>x.asset===key)
     v.addEventListener('loadedmetadata',()=>{if(!v.currentTime)v.currentTime=s.source_in/fps},{once:true})
   }else{
     v.onended=()=>{if(running&&active===v)advance(a.stop)}
     v.onloadedmetadata=()=>{if(active===v&&!running)align(v,a,frame)}
     v.onerror=()=>{if(active===v){pause();$('playing').textContent='The presenter recording is unavailable.'}}
   }
   v.src=a.preview
   videos.set(key,v)
   $('players').append(v)
 }
}
function align(v,a,f){
 const t=(f-a.start)*a.speed/fps
 v.playbackRate=a.speed
 v.muted=muted
 v.currentTime=Math.max(0,Math.min(t,a.duration-.002))
}
function sceneDetails(i){
 const b=beats[i]
 scene=i
 $('count').textContent=(limit<total?'Opening · ':'Scene ')+num(i+1)+' / '+num(limit<total?3:beats.length)
 $('prev').disabled=i===0
 $('next').disabled=b.stop>=limit
 $('sceneInfo').textContent=b.speaker+'  /  '+range(b)
 $('sceneTitle').textContent=b.title
 $('dialogue').textContent=b.dialogue
 $('shots').innerHTML=b.shots.map((s,j)=>'<button data-jump="'+s.start+'" class="shot"><span>'+seconds(s.start)+'s</span>'+
 '<span><b>'+esc(clipName(s))+'</b><small>'+typeName(s)+' · '+duration(s)+'</small></span><span>▶</span></button>').join('')
 for(const n of $('shots').children)n.onclick=()=>seek(+n.dataset.jump,running)
 const decisions=b.cues.map(q=>'<p><b>'+esc(q.label)+'</b> · '+esc(q.reason)+'</p>').join('')
 const direction=motion&&b.start<motion.stop?
    '<h3>Motion direction</h3>'+motion.cues.filter(g=>contains(b,g.start)).map(g=>'<p><b>'+esc(g.title)+'</b> · '+esc(g.reason)+'</p>').join(''):
    '<h3>Direction</h3><p>'+esc(b.treatment)+'</p><p>'+esc(b.reason)+'</p>'
 $('thinking').innerHTML=direction+
 (decisions?'<details><summary>Visual choices ('+b.cues.length+')</summary>'+decisions+'</details>':'')
 const links=inserts(b).filter(s=>s.kind==='cutaway').map(s=>{
   const a=media[s.asset]
  return '<p><a href="'+esc(a.url)+'" target="_blank" rel="noopener">'+esc(a.publisher)+' · '+esc(a.title)+' ↗</a><br>'+
    (s.observed?esc(s.observed)+'<br>Research cue · '+esc(s.original_cue)+' → everyday care<br>':'')+
    'Source '+seconds(s.source_in)+'–'+seconds(s.source_out)+'s · '+esc(a.rights)+'<br>Confirm rights and obtain original. Fallback to '+esc(b.speaker)+'.</p>'
 }).join('')
 $('source').innerHTML='<div class="advice '+(b.sensitive?'warn':'')+'"><b>'+(b.sensitive?'Needs review':'Research note')+'</b><p>'+esc(b.caution)+'</p>'+
  '<a href="'+linkTo(b)+'" target="_blank" rel="noopener" title="'+esc(b.sources.map(k=>papers[k]).join(' / '))+'">Read the evidence · '+b.sources.map(esc).join(', ')+' ↗</a></div>'+links
 $('details').scrollTop=0
 if(!running)$('viewer').scrollTop=0
}
function setCut(s,force){
 const v=s.kind==='cutaway'?videos.get(s.asset):null
 const changed=over!==v
 if(changed&&over){over.pause();over.classList.remove('visible')}
 over=v
 if(!v)return
 const t=(s.source_in+frame-s.start)/fps
 if(force||changed||Math.abs(v.currentTime-t)>.16){
   if(!v.seeking&&v.readyState>=1)v.currentTime=t
 }
 if(running&&v.paused&&!v.error&&v.readyState>=2)v.play().catch(()=>{})
 if(!running&&!v.paused)v.pause()
 v.classList.toggle('visible',v.readyState>=2&&!v.error&&Math.abs(v.currentTime-t)<.24)
}
function draw(force=false){
 const i=beats.findIndex(b=>contains(b,frame))
 if(i!==scene)sceneDetails(i)
 const b=beats[i],s=b.shots.find(x=>contains(x,frame))
 setCut(s,force)
 if(revised)applyFraming(s,b,active,frame)
 $('overlay').hidden=s.kind!=='graphic'
 const c=b.captions.find(x=>contains(x,frame))
 if($('caption').dataset.start!==String(c.start)){
    $('caption').innerHTML=caption(c)
    $('caption').dataset.start=c.start
 }
 $('seek').value=frame
 $('clock').textContent=(frame/fps).toFixed(1)+' / '+(limit/fps).toFixed(1)+'s'
 $('playing').textContent=over?(over.classList.contains('visible')?'Muted stock preview · '+media[s.asset].publisher:'Presenter fallback · preview unavailable'):(s.kind==='graphic'?'Graphic concept · '+b.speaker:b.speaker+' · original recording')
 for(const n of $('shots').children)n.classList.toggle('current',Number(n.dataset.jump)===s.start)
}
function pause(){
 running=false
 sequence++
 cancelAnimationFrame(loop)
 for(const v of videos.values())v.pause()
 $('toggle').textContent='▶'
 $('toggle').setAttribute('aria-label','Play')
}
function advance(f){
 if(f>=limit){
   pause();ended=true;frame=limit-1;draw()
 }else seek(f,true)
}
function tick(){
 if(!$('viewer').open)return
 if(running&&active){
    const a=media[active.dataset.key]
    const f=a.start+Math.floor(active.currentTime*fps/a.speed)
    if(f>=Math.min(limit,a.stop)||active.ended){advance(Math.min(limit,a.stop));return}
    if(!active.seeking&&active.readyState>=2&&f>=frame)frame=f
 }
 if(running||over)draw()
 loop=requestAnimationFrame(tick)
}
function seek(f,play=false){
 pause()
 frame=Math.min(limit-1,Math.max(0,f))
 ended=false
 const a=board.recordings.find(x=>contains(x,frame))
 active?.classList.remove('visible')
 active=videos.get(a.id)
 active.classList.add('visible')
 align(active,media[a.id],frame)
 running=play
 draw(true)
 if(play){
   const id=sequence
   $('toggle').textContent='Ⅱ'
   $('toggle').setAttribute('aria-label','Pause')
   active.play().catch(()=>{if(sequence===id){pause();$('playing').textContent='Press play to continue the recording.'}})
 }
 loop=requestAnimationFrame(tick)
}
function openAt(f,play=false,end=total){
 limit=end
 $('seek').max=limit-1
 scene=-1
 preparePlayer()
 $('viewer').showModal()
 $('viewer').scrollTop=0
 seek(f,play)
}
$('toggle').onclick=()=>running?pause():seek(ended?0:frame,true)
$('seek').oninput=e=>seek(Number(e.target.value),running)
$('prev').onclick=()=>seek(beats[scene-1].start,running)
$('next').onclick=()=>seek(beats[scene+1].start,running)
$('close').onclick=()=>$('viewer').close()
$('viewer').onclose=()=>{pause();scene=-1}
$('sound').onclick=()=>{
 muted=!muted
 for(const [key,video] of videos)video.muted=!key.startsWith('host:')||muted
 $('sound').textContent=muted?'Unmute':'Mute'
 $('sound').setAttribute('aria-label',muted?'Unmute original voices':'Mute original voices')
}
$('viewer').addEventListener('keydown',e=>{
 if(e.target===$('seek'))return
 if(e.key==='ArrowRight'&&scene<beats.length-1)$('next').click()
 if(e.key==='ArrowLeft'&&scene>0)$('prev').click()
 if(e.code==='Space'&&e.target.tagName!=='BUTTON'){e.preventDefault();$('toggle').click()}
})
