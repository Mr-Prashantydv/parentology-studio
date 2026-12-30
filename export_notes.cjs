const fs = require('fs')
function stamp(frame) {
  const ms=Math.round(frame*1000/30)
  const pad=(v,n=2)=>String(v).padStart(n,'0')
  return pad(Math.floor(ms/3600000))+':'+pad(Math.floor(ms/60000)%60)+':'+pad(Math.floor(ms/1000)%60)+','+pad(ms%1000,3)
}
function field(v) {
  const s=String(v??'')
  const escaped=/^[\s]*[=+\-@]/.test(s)?"'"+s:s
  return '"'+escaped.replaceAll('"','""')+'"'
}
module.exports = async function notes(p,path,start,stop){
  const {captionGroups}=await import('./src/signature/plan.mjs')
  const {pictureSegments,sceneLabel}=await import('./src/signature/picture.mjs')
  const captions=[], shots=[['Start','End','Presenter','Picture','Stock ID','Source in (s)','Playback rate']]
  let offset=0
  const {withVideoHook}=await import('./src/signature/videoHook.mjs')
  for (const t of withVideoHook(p).turns) {
    const frames=Math.max(1,Math.round(t.duration*30/t.speed))
    const frame=s=>Math.min(frames,Math.round(30*s/t.speed))
    const groups=t.videoIntro?[]:captionGroups(t,t.words||[],p.style)
    for(const [i,group] of groups.entries()) {
      const a=Math.max(start,offset+frame(group.start)),b=Math.min(stop,offset+frame(groups[i+1]?.start??t.duration))
      if(b<=a)continue
      captions.push([captions.length+1,stamp(a-start)+' --> '+stamp(b-start),
        ...group.rows.map(line=>line.map(v=>v.word).join(' '))].join('\n')+'\n')
    }
    for(const {first,last,cut:c,scene} of pictureSegments(t,p.narrationOnly)){
      const a=Math.max(start,offset+first),b=Math.min(stop,offset+last)
      if(b<=a)continue
      const rate=c?(c.rate||1):t.speed
      const trim=(c?c.inPoint||0:first*t.speed/30)+(a-offset-first)*rate/30+(c?.videoHook?p.videoHook.start/30:0)
      const picture=scene?'Illustration · '+sceneLabel(scene):c?.title||c?.text||(p.narrationOnly?'Motion graphics':t.speaker)
      shots.push([stamp(a-start),stamp(b-start),t.speaker,picture,c?.stockId||'',trim.toFixed(3),rate])
    }
    offset+=frames
  }
  fs.writeFileSync(path+'.srt',captions.join('\n'))
  fs.writeFileSync(path+'.csv','\uFEFF'+shots.map(r=>r.map(field).join(',')).join('\r\n')+'\r\n')
}
