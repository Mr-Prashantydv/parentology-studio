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
  const captions=[], shots=[['Start','End','Presenter','Picture','Stock ID','Source in (s)','Playback rate']]
  let offset=0
  for (const t of p.turns) {
    const frames=Math.max(1,Math.round(t.duration*30/t.speed))
    const frame=s=>Math.min(frames,Math.round(30*s/t.speed))
    const groups=captionGroups(t,t.words||[],p.style)
    for(const [i,group] of groups.entries()) {
      const a=Math.max(start,offset+frame(group.start)),b=Math.min(stop,offset+frame(groups[i+1]?.start??t.duration))
      if(b<=a)continue
      captions.push([captions.length+1,stamp(a-start)+' --> '+stamp(b-start),
        ...group.rows.map(line=>line.map(v=>v.word).join(' '))].join('\n')+'\n')
    }
    function shot(first,last,c) {
      const a=Math.max(start,offset+first),b=Math.min(stop,offset+last)
      if(b<=a)return
      const rate=c?(c.rate||1):t.speed
      const trim=(c?c.inPoint||0:first*t.speed/30)+(a-offset-first)*rate/30
      shots.push([stamp(a-start),stamp(b-start),t.speaker,c?.title||c?.text||(p.narrationOnly?'Motion graphics':t.speaker),c?.stockId||'',trim.toFixed(3),rate])
    }
    let current=0
    for(const cut of [...t.cuts].sort((a,b)=>a.at-b.at)){
      const first=frame(cut.at),last=frame(cut.at+cut.duration)
      shot(current,first)
      shot(first,last,cut)
      current=last
    }
    shot(current,frames)
    offset+=frames
  }
  fs.writeFileSync(path+'.srt',captions.join('\n'))
  fs.writeFileSync(path+'.csv','\uFEFF'+shots.map(r=>r.map(field).join(',')).join('\r\n')+'\r\n')
}
