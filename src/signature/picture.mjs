// Source seconds become half-open frame ranges on the viewer's clock.
// A cut may interrupt an illustration. Only split the uncovered intervals,
// keeping the cut and its original trim intact in both timeline and shot list.
export function pictureSegments(t,narrationOnly){
  const frames=Math.max(1,Math.round(30*t.duration/t.speed))
  const frame=s=>Math.min(frames,Math.round(30*s/t.speed))
  const scenes=narrationOnly&&Array.isArray(t.scenes)?t.scenes.filter(s=>
    Number.isFinite(s?.at)&&Number.isFinite(s.end)&&
    (s.kind==='wash_vegetables'||s.kind==='vegetable_choice')):[]
  const segments=[]
  let cursor=0,index=0
  function append(last,cut,scene){
    if(last<=cursor)return
    segments.push({first:cursor,last,cut,scene})
    cursor=last
  }
  function gap(until){
    while(index<scenes.length&&cursor<until){
      const scene=scenes[index]
      const start=frame(scene.at),end=frame(scene.end)
      if(start>=until)break
      if(end>Math.max(cursor,start)){
        append(start)
        append(Math.min(end,until),undefined,scene)
      }
      if(end>until)break
      index++
    }
    append(until)
  }
  for(const cut of [...t.cuts].sort((a,b)=>a.at-b.at)){
    const first=frame(cut.at),last=frame(cut.at+cut.duration)
    if(last<=first)continue
    gap(first)
    append(last,cut)
  }
  gap(frames)
  return segments
}

export function sceneLabel(scene){
  if(typeof scene.title==='string'&&scene.title.trim())return scene.title.trim()
  return scene.kind==='wash_vegetables'?'Wash vegetables':'Vegetable choice'
}
