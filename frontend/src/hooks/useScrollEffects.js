import { useEffect } from 'react'


const REVEAL_SELECTOR = [
  '.section-heading',
  '.feature-item',
  '.step-item',
  '.privacy-inner',
  '.nearby-section .nearby-heading',
  '.footer-inner',
].join(', ')


const HEADER_SHADOW_AFTER = 8

export function useScrollEffects() {
  useEffect(() => {
    const prefersReducedMotion =
      window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches
    if (prefersReducedMotion) {
      return undefined
    }

    // --- Header shadow ---
    const header = document.querySelector('.site-header')

    function updateHeaderShadow() {
      if (!header) {
        return
      }
      header.classList.toggle('is-scrolled', window.scrollY > HEADER_SHADOW_AFTER)
    }

    updateHeaderShadow()
    window.addEventListener('scroll', updateHeaderShadow, { passive: true })

    // --- Fade-up when sections appear ---
    let observer = null
    if ('IntersectionObserver' in window) {
      observer = new IntersectionObserver(
        (entries) => {
          entries.forEach((entry) => {
            if (entry.isIntersecting) {
              entry.target.classList.add('is-visible')
              observer.unobserve(entry.target)
            }
          })
        },
        { threshold: 0.12, rootMargin: '0px 0px -40px 0px' },
      )

      document.querySelectorAll(REVEAL_SELECTOR).forEach((element) => {
        // Items in the same row or list appear one after another, 90 ms apart.
        const positionInGroup = Array.prototype.indexOf.call(element.parentElement.children, element)
        const delay = Math.min(positionInGroup, 5) * 90
        element.style.setProperty('--reveal-delay', `${delay}ms`)
        element.classList.add('reveal')
        observer.observe(element)
      })
    }

    return () => {
      window.removeEventListener('scroll', updateHeaderShadow)
      if (observer) {
        observer.disconnect()
      }
    }
  }, [])
}
