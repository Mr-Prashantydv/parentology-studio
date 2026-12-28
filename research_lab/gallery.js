const filters = document.querySelectorAll('button[data-filter]')
const clips = document.querySelectorAll('.clips-grid article')
function selectFormat(value) {
  for (const button of filters) button.setAttribute('aria-pressed', String(button.dataset.filter === value))
  for (const card of clips) {
    card.hidden = value !== 'all' && card.dataset.shape !== value
    if (card.hidden) card.querySelector('video').pause()
  }
}
for (const button of filters) button.addEventListener('click', () => selectFormat(button.dataset.filter))
for (const video of document.querySelectorAll('video')) {
  video.addEventListener('play', () => {
    for (const other of document.querySelectorAll('video')) if (other !== video) other.pause()
  })
  const fail = () => video.nextElementSibling.hidden = false
  if (video.error) fail()
  video.addEventListener('error', fail)
}
function reveal() {
  const target = document.getElementById(location.hash.slice(1))
  if (target?.hidden) {
    selectFormat('all')
    target.scrollIntoView({block:'start'})
  }
}
window.addEventListener('hashchange', reveal)
reveal()

