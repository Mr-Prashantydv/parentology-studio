const cards = [...document.querySelectorAll('.matches article')]
const filters = document.querySelectorAll('button[data-filter]')
const cue = document.querySelector('select')
let mode = 'all'

function show() {
  for (const b of filters) b.setAttribute('aria-pressed',String(mode === b.dataset.filter))
  for (const card of cards) {
    card.hidden = (mode==='best' && card.dataset.pick!=='1') || (cue.value!=='all' && cue.value!==card.dataset.match)
    if (card.hidden) card.querySelector('video').pause()
  }
}
for (const b of filters) b.addEventListener('click',()=>{mode=b.dataset.filter;show()})
cue.addEventListener('change',show)
function reveal() {
  const target=document.getElementById(location.hash.slice(1))
  if (target?.hidden) {
    mode='all'
    cue.value='all'
    show()
    target.scrollIntoView({block:'start'})
  }
}
window.addEventListener('hashchange',reveal)
reveal()

