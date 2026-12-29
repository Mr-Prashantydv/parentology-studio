import lookNames from '../studioLooks.json'
export { lookNames }
export const presenters = ['Vimal', 'Navnidhi']
export function portraitFile(look, speaker) {
  return Object.hasOwn(lookNames, look) && presenters.includes(speaker)
    ? 'studio-' + look + '-' + speaker.toLowerCase() + '.png'
    : speaker[0] + '1.thumb.jpg'
}
export const portrait = (look, speaker) => '/media/' + portraitFile(look, speaker)
