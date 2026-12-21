// SPDX-License-Identifier: AGPL-3.0-only
// Switch between cumulative views of one sealed 96-input comparison.
(() => {
  const controls = document.querySelector('[data-c26-controls]')
  const output = document.getElementById('c26-output')
  if (!controls || !output) return
  const buttons = Array.from(controls.querySelectorAll('[data-c26-view]'))
  const panels = Array.from(output.querySelectorAll('[data-c26-result]'))
  const keys = ['update', 'exchange', 'readout']
  if (buttons.length !== keys.length || panels.length !== keys.length ||
      keys.some((key, i) => buttons[i].dataset.c26View !== key || panels[i].dataset.c26Result !== key)) return

  function show(index) {
    buttons.forEach((button, i) => button.setAttribute('aria-pressed', String(i === index)))
    panels.forEach((panel, i) => { panel.hidden = i !== index })
    output.dataset.current = keys[index]
  }

  buttons.forEach((button, index) => {
    button.addEventListener('click', () => show(index))
    button.addEventListener('keydown', event => {
      if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return
      let next
      switch (event.key) {
        case 'ArrowLeft': next = (index + keys.length - 1) % keys.length; break
        case 'ArrowRight': next = (index + 1) % keys.length; break
        case 'Home': next = 0; break
        case 'End': next = keys.length - 1; break
        default: return
      }
      event.preventDefault()
      buttons[next].focus()
      show(next)
    })
  })
  show(0)
  controls.hidden = false
})()
