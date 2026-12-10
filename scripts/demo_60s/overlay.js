// Presenter layer on top of the app: a caption, a pointer and outlines. It sits in its own closed
// shadow root, takes no clicks and never changes the app's text, values or styles.
(() => {
  if (window.__demo || window.top !== window) return
  const host = document.createElement('div')
  host.style.cssText = 'position:fixed;inset:0;z-index:2147483647;pointer-events:none'
  const root = host.attachShadow({ mode: 'closed' })
  root.innerHTML = `<style>
    *{box-sizing:border-box;font-family:"Archivo Variable",Segoe UI,sans-serif}
    #cap{position:fixed;top:6px;left:256px;display:none;align-items:center;gap:12px;height:44px;padding:0 16px;border-radius:8px;
      background:#f8fafc;color:#0b1220;font-size:19px;font-weight:650;box-shadow:0 4px 18px #0008;white-space:nowrap}
    #tag{padding:3px 9px;border-radius:5px;color:#fff;font-size:13px;font-weight:700;letter-spacing:.03em}
    .box{position:fixed;border:3px solid #fbbf24;border-radius:8px;box-shadow:0 0 0 4px #fbbf2440;transition:opacity .2s}
    #ptr{position:fixed;left:0;top:0;width:26px;height:26px;opacity:0;transition:transform .32s cubic-bezier(.3,.1,.2,1),opacity .2s}
    #ring{position:fixed;width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;border:3px solid #fbbf24;opacity:0}
  </style><div id="cap"><span id="tag"></span><span id="txt"></span></div><div id="boxes"></div><div id="ring"></div>
  <svg id="ptr" viewBox="0 0 24 24"><path d="M4 2l15 12-7 1 4 7-3 1.500-4-7-5 5z" fill="#fff" stroke="#0b1220" stroke-width="1.500"/></svg>`
  const $ = (id) => root.getElementById(id)
  const COLOUR = { LIVE: '#047857', 'RECORDED AI': '#6d28d9', PREPARED: '#b45309' }
  let targets = []
  const tick = () => {
    const kids = $('boxes').children
    targets.forEach((el, i) => {
      const r = el.getBoundingClientRect()
      kids[i].style.cssText = `left:${r.left - 6}px;top:${r.top - 6}px;width:${r.width + 12}px;height:${r.height + 12}px;opacity:${el.isConnected && r.width ? 1 : 0}`
    })
    requestAnimationFrame(tick)
  }
  window.__demo = {
    caption(tag, text) {
      $('cap').style.display = 'flex'
      $('tag').textContent = tag
      $('tag').style.background = COLOUR[tag] || '#334155'
      $('txt').textContent = text
    },
    mark(els) {
      targets = els
      $('boxes').innerHTML = '<div class="box"></div>'.repeat(els.length)
    },
    point(x, y) {
      $('ptr').style.opacity = 1
      $('ptr').style.transform = `translate(${x - 4}px,${y - 2}px)`
    },
    click(x, y) {
      $('ring').style.left = `${x}px`
      $('ring').style.top = `${y}px`
      $('ring').animate([{ opacity: 1, transform: 'scale(.3)' }, { opacity: 0, transform: 'scale(1.2)' }], 450)
    },
  }
  const put = () => { document.documentElement.appendChild(host); tick() }
  document.documentElement ? put() : addEventListener('DOMContentLoaded', put)
})()
