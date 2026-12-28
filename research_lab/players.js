let active = null
for (const card of document.querySelectorAll('.reels article')) {
  const video=card.querySelector('video')
  const button=card.querySelector('button.jump')
  function activate() {
    if (active && active!==video) active.pause()
    active=video
  }
  video.addEventListener('play',activate)
  video.addEventListener('error',()=>{video.nextElementSibling.hidden=false;button.disabled=true})
  button.addEventListener('click',async()=>{
    activate()
    try {
      if(video.readyState<1) {
        video.preload='metadata'
        await new Promise((resolve,reject)=>{
          video.addEventListener('loadedmetadata',resolve,{once:true})
          video.addEventListener('error',reject,{once:true})
          video.load()
        })
      }
      if (active!==video || card.hidden) return
      video.currentTime=Number(button.dataset.time)
      await video.play()
    } catch {
      if(active===video) button.textContent='Use player controls'
    }
  })
}

