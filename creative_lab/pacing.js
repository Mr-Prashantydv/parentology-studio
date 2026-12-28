// Framing uses the original source frame. The same crop function drives the stills and the player.
function scaleAt(view,frame,start,stop){
 const k=Math.min(1,Math.max(0,(frame-start)/Math.max(1,stop-start-1)))
 const t=k*k*(3-2*k)
 return ({close:1.22,natural:1,push:1+.22*t,release:1.22-.22*t})[view]||1
}
function viewName(view){
 return {natural:'Medium shot',close:'Close-up',release:'Ease out',push:'Push in',detail:'B-roll'}[view]||'Presenter'
}
function badge(name,speaker){
 if(name==='name')return '<span class="speaker-label">'+esc(speaker)+'</span>'
 if(name==='question')return '<svg class="ask" aria-hidden="true" viewBox="0 0 70 86"><path d="M18 26 C19 3 58 2 58 26 C58 43 38 41 38 58" stroke="#ffcb50" stroke-linecap="round" stroke-width="9" fill="none"/><circle cx="38" cy="74" r="5.3" fill="#ffcb50"/></svg>'
 if(name==='pair')return '<svg class="duo" aria-hidden="true" viewBox="0 0 104 75"><rect x="0" y="0" width="104" height="75" rx="23" fill="#241e1c" fill-opacity=".78"/><g fill="none" stroke="#ffcf59" stroke-width="4.4" stroke-linecap="round"><circle cx="32" cy="27" r="10"/><path d="M15 56 Q15 44 32 44 Q49 44 49 56"/><circle cx="72" cy="27" r="10"/><path d="M55 56 Q55 44 72 44 Q89 44 89 56"/></g></svg>'
 return ''
}
function applyFraming(s,b,video,at){
 const calm=motion&&matchMedia('(prefers-reduced-motion: reduce)').matches
 const k=scaleAt(s.view,calm?s.start:at,s.start,s.stop)
 video.style.transform='scale('+k.toFixed(4)+')'
 const accent=$('accent')
 if(motion&&at<motion.stop){
   const cue=motion.cues.find(g=>contains(g,at))
   const id=cue?cue.key+'-'+cue.start:'none-'+s.start
   const sample=cue&&calm?cue.still:at
   if(accent.dataset.sample!==String(sample)||accent.dataset.id!==id){
      accent.innerHTML=cue?motionGraphic(sample):''
      accent.dataset.id=id
      accent.dataset.sample=sample
      accent.style.opacity='1'
   }
   const reason=$('shotReason')
   if(reason.dataset.id!==id){
      reason.textContent=cue?cue.reason:'Hold the speaker in a clean frame.'
      reason.dataset.id=id
   }
   return
 }
 const icon=at>=s.overlay_start&&at<s.overlay_stop?s.overlay:'none'
 const id=icon+'-'+s.start
 if(accent.dataset.id!==id){
    accent.innerHTML=badge(icon,b.speaker)
    accent.dataset.id=id
 }
 if(icon!=='none'){
    const edge=Math.min(at-s.overlay_start+1,s.overlay_stop-at)
    accent.style.opacity=String(running?Math.min(1,edge/4):1)
 }
 const reason=$('shotReason')
 if(reason.dataset.id!==String(s.start)){
   reason.textContent=s.purpose
   reason.dataset.id=s.start
 }
}
const firstShots=beats.slice(0,3).flatMap(b=>b.shots).filter(s=>!motion||s.start<motion.stop)
const {before,after}=board.pacing
const finish=motion?motion.stop:after.opening_stop
const highlights={1:'Set up the question',11:'Land the question',16:'Open up the comparison',27:'Hand over to Navnidhi',
 36:'Let the reply breathe',41:'Stay with the reply',50:'Introduce two parents',56:'Follow the child’s view',
 62:'Show an everyday task',67:'Who carries the work?',74:'Lead into the clock'}
document.title='Shared Parenting · Storyboard 0'+board.revision+' · Parentology'
document.body.classList.add('revised')
document.querySelector('.byline').lastChild.textContent=' Creative  /  V'+board.revision
document.querySelector('.eyebrow').textContent='Revised storyboard  /  For editorial review'
$('play').outerHTML='<div class="playset"><button class="primary" id="short"><span>▶</span> Play opening · '+(finish/fps).toFixed(1)+'s</button>'+
 '<button class="secondary" id="play"><span>▶</span> Play full · '+checks.seconds+'s</button></div>'
$('play').onclick=()=>openAt(0,true)
$('short').onclick=()=>openAt(0,true,finish)
$('shots').insertAdjacentHTML('afterend','<div id="shotReason"></div>')
document.querySelector('.legend').insertAdjacentHTML('beforebegin',
 '<section id="changes"><div><b>'+before.opening_shots+' → '+after.opening_shots+'</b><span>opening shots</span></div>'+
 '<div><b>'+seconds(before.first_cutaway_frame)+'s → '+seconds(after.first_cutaway_frame)+'s</b><span>first B-roll</span></div>'+
 '<div><b>'+seconds(before.longest_opening_shot_frames)+'s → '+seconds(after.longest_opening_shot_frames)+'s</b><span>longest opening shot</span></div>'+
 '<a href="../creative-storyboard/index.html" target="_blank" rel="noopener">Compare with V1 ↗</a></section>'+
 '<div class="views"><button id="showOpening" aria-pressed="true">First '+(finish/fps).toFixed(1)+' seconds</button>'+
 '<button id="showFull" aria-pressed="false">All '+beats.length+' scenes</button></div>')
$('grid').insertAdjacentHTML('beforebegin','<section id="opening" aria-label="Opening shots"></section>')
if(motion)setupMotionPage()
$('opening').innerHTML=firstShots.map((s,i)=>{
 const f=opener[i]
 const g=motion?.cues[i]
 const overlay={name:'Name',pair:'Two figures',question:'Question mark'}[s.overlay]
 const speaker=media[s.host].speaker
 const label=g?speaker+' · '+viewName(s.view):viewName(s.view)+(overlay&&s.overlay!=='name'?' · '+overlay:'')
 return '<button class="open-card" data-at="'+s.start+'" title="'+esc(s.purpose)+'" aria-label="Shot '+(i+1)+', '+esc(s.purpose)+'">'+
  '<span class="picture">'+still(f)+(g?motionGraphic(f.frame):badge(f.overlay,speaker))+
  '<span class="number">'+num(i+1)+'</span><span class="cap">'+caption(f.caption)+'</span>'+
  '<span class="tag">'+esc(label)+'</span></span>'+
  '<span class="cardtitle">'+esc(g?g.title:highlights[s.first_word]||viewName(s.view))+'</span>'+
  '<span class="time">'+range(g||s)+'</span></button>'
}).join('')
document.querySelectorAll('[data-at]').forEach(n=>n.onclick=()=>openAt(Number(n.dataset.at),!!motion,finish))
function showOpening(on){
 $('showOpening').setAttribute('aria-pressed',String(on))
 $('showFull').setAttribute('aria-pressed',String(!on))
 $('opening').hidden=!on
 $('grid').hidden=on
 document.body.classList.toggle('first',on)
 $('hint').textContent=on?(motion?'Select a drawing to play from that moment.':'Select a shot to see its timing and editorial purpose.'):'Select a scene for the shot list and original dialogue.'
}
$('showOpening').onclick=()=>showOpening(true)
$('showFull').onclick=()=>showOpening(false)
showOpening(true)

