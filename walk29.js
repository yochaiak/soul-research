// SPDX-License-Identifier: AGPL-3.0-only
// Select one of two recorded worlds. Both remain readable without JavaScript.
(() => {
  const controls = document.querySelector('[data-c29-controls]')
  const output = document.getElementById('c29-output')
  const status = document.getElementById('c29-announcement')
  if (!controls || !output || !status) return
  const buttons = Array.from(controls.querySelectorAll('[data-c29-view]'))
  const panels = Array.from(output.querySelectorAll('[data-c29-result]'))
  const keys = ['primary', 'replication']
  if (buttons.length !== keys.length || panels.length !== keys.length ||
      keys.some((key, i) => buttons[i].dataset.c29View !== key || panels[i].dataset.c29Result !== key)) return

  function show(index) {
    const previous = output.dataset.current
    buttons.forEach((button, i) => button.setAttribute('aria-pressed', String(i === index)))
    panels.forEach((panel, i) => { panel.hidden = i !== index })
    output.dataset.current = keys[index]
    if (previous && previous !== keys[index]) {
      status.textContent = buttons[index].textContent + '. ' + panels[index].querySelector('[data-c29-summary]').textContent
    }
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
