// SPDX-License-Identifier: AGPL-3.0-only
// Select one of two recorded groups. Both remain readable without JavaScript.
(() => {
  const controls = document.querySelector('[data-c33-controls]')
  const output = document.getElementById('c33-output')
  const status = document.getElementById('c33-announcement')
  if (!controls || !output || !status) return
  const buttons = Array.from(controls.querySelectorAll('[data-c33-view]'))
  const panels = Array.from(output.querySelectorAll('[data-c33-result]'))
  const keys = ['primary', 'replication']
  if (buttons.length !== keys.length || panels.length !== keys.length ||
      keys.some((key, i) => buttons[i].dataset.c33View !== key || panels[i].dataset.c33Result !== key)) return

  function show(index) {
    const previous = output.dataset.current
    // Restoring a panel from the keyboard keeps focus on the selected button.
    buttons.forEach((button, i) => button.setAttribute('aria-pressed', String(i === index)))
    panels.forEach((panel, i) => { panel.hidden = i !== index })
    output.dataset.current = keys[index]
    if (previous && previous !== keys[index]) {
      status.textContent = [
        buttons[index].textContent,
        panels[index].querySelector('[data-c33-summary]').textContent,
        panels[index].querySelector('.c33-explanation').textContent
      ].join(' ')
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
