import { useLayoutEffect } from 'react'
import gsap from 'gsap'
import Lenis from 'lenis'
import 'lenis/dist/lenis.css'

export function usePageMotion(root, page, modal) {
  useLayoutEffect(() => {
    const media = gsap.matchMedia()
    media.add('(prefers-reduced-motion: no-preference)', () => {
      const q = gsap.utils.selector(root)
      const line = gsap.timeline({defaults:{ease:'power3.out',duration:.56}})
      if(q('.word').length) line.from(q('.word'), {y:11,opacity:.74,stagger:.045})
      if(q('.enter').length) line.from(q('.enter'), {y:10,opacity:.78,stagger:.065},.07)
      if(q('.hostPhoto').length) line.from(q('.hostPhoto'),{scale:1.04,duration:.84,stagger:.052},0)
    })
    return () => media.revert()
  }, [page, root])
  useLayoutEffect(() => {
    if(modal) return
    const media = gsap.matchMedia()
    media.add('(prefers-reduced-motion: no-preference) and (pointer: fine)', () => {
      const scroll = new Lenis({duration:.58,autoRaf:true, prevent: node => ['TEXTAREA','DIALOG','SELECT'].includes(node.tagName)})
      return () => scroll.destroy()
    })
    return () => media.revert()
  }, [modal])
}

export function useLookChange(node, look) {
  useLayoutEffect(() => {
    if(!node.current) return
    const media = gsap.matchMedia()
    media.add('(prefers-reduced-motion: no-preference)', () => {
      gsap.from(node.current.querySelectorAll('.portraitPhoto'), {opacity:.65, y:6, duration:.38, stagger:.04,ease:'power2.out'})
    })
    return () => media.revert()
  }, [node,look])
}
