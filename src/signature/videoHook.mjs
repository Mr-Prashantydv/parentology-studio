// Derive pictures for playback without overwriting the editor's original cuts.
export const introFrames=p=>p.videoHook?.mode==='intro'?p.videoHook.frames:0

function picture(hook,index,duration,offset){
  return {id:'video-hook-'+index,videoHook:true,title:'Video hook',kind:'video',
    file:hook.file,thumb:hook.thumb,width:1080,height:1920,rate:1,at:0,duration,inPoint:offset/30}
}

export function withCover(p){
  // A rendered card follows the speech clock when the editor changes speed.
  // Ordinary B-roll continues at its own speed. Derive once from the saved rate.
  if(p.turns.some(t=>t.cuts.some(c=>c.card&&c.cardSpeed&&t.speed!==c.cardSpeed))){
    p={...p,turns:p.turns.map(t=>({...t,cuts:t.cuts.map(c=>c.card&&c.cardSpeed?
      {...c,rate:t.speed/c.cardSpeed}:c)}))}
  }
  const hook=p.videoHook
  if(hook?.mode!=='cover')return p
  let used=0
  const turns=p.turns.map((t,index)=>{
    if(used>=hook.frames)return t
    const frame=s=>Math.round(s*30/t.speed)
    const frames=Math.max(1,frame(t.duration))
    const n=Math.min(frames,hook.frames-used)
    const at=n===frames?t.duration:n*t.speed/30
    const cuts=[picture(hook,index,at,used)]
    used+=n
    for(const c of t.cuts){
      const first=frame(c.at),end=c.at+c.duration
      if(n===frames||frame(end)<=n)continue
      // A planned fragment under half a second reads like a flash after the
      // cover. Manual trims are intentional. Keep the underlying cut editable.
      if(c.planned&&first<n&&frame(end)-n<15)continue
      if(first>=n)cuts.push(c)
      else cuts.push({...c,at,duration:end-at,inPoint:(c.inPoint||0)+(n-first)*(c.rate||1)/30})
    }
    return {...t,cuts}
  })
  return {...p,turns}
}

// The renderer and shot list consume a continuous timeline. The editor instead
// offsets its real turns, so transcript edits always target the right speaker.
export function withVideoHook(p){
  const frames=introFrames(p)
  if(!frames)return withCover(p)
  const duration=frames/30
  const intro={id:'video-hook',videoIntro:true,file:p.videoHook.file,speaker:'Video hook',
    duration,speed:1,text:'',words:[],graphics:[],cuts:[picture(p.videoHook,0,duration,0)]}
  return {...p,turns:[intro,...p.turns]}
}
