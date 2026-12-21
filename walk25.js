// SPDX-License-Identifier: AGPL-3.0-only
// Switch among the three recorded totals. Without JS all three are visible.
(() => {
  const group = document.querySelector('[data-c25-controls]')
  const output = document.getElementById('c25-output')
  if (!group || !output) return
  const buttons = Array.from(group.querySelectorAll('[data-c25-view]'))
  const panels = Array.from(output.querySelectorAll('[data-c25-result]'))
  const keys = ['prefix', 'packet', 'late']
  if (buttons.length !== keys.length || panels.length !== keys.length ||
      keys.some((k, i) => buttons[i].dataset.c25View !== k || panels[i].dataset.c25Result !== k)) return

  function select(key) {
    for (const b of buttons) b.setAttribute('aria-pressed', String(b.dataset.c25View === key))
    for (const p of panels) p.hidden = p.dataset.c25Result !== key
    output.dataset.current = key
  }
  buttons.forEach((button, index) => {
    button.addEventListener('click', () => select(keys[index]))
    button.addEventListener('keydown', e => {
      if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return
      const to = { ArrowLeft: (index + 2) % 3, ArrowRight: (index + 1) % 3, Home: 0, End: 2 }
      if (!Object.prototype.hasOwnProperty.call(to, e.key)) return
      e.preventDefault()
      buttons[to[e.key]].focus()
      select(keys[to[e.key]])
    })
  })
  select(keys[0])
  group.hidden = false
})()
