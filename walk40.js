// SPDX-License-Identifier: AGPL-3.0-only
// Enhance the five recorded steps in place. Without scripts all remain visible.
(() => {
  const controls = document.querySelector('[data-c40-controls]')
  const output = document.getElementById('c40-output')
  const status = document.getElementById('c40-announcement')
  if (!controls || !output || !status) return
  const buttons = Array.from(controls.querySelectorAll('[data-c40-view]'))
  const cards = Array.from(output.querySelectorAll('[data-c40-result]'))
  const keys = ['first', 'repeat', 'proof', 'conflict', 'overflow']
  if (buttons.length !== keys.length || cards.length !== keys.length ||
      keys.some((key, i) => buttons[i].dataset.c40View !== key || cards[i].dataset.c40Result !== key)) return

  function select(index) {
    const card = cards[index]
    buttons.forEach((button, i) => button.setAttribute('aria-pressed', String(i === index)))
    cards.forEach((item, i) => { item.hidden = i !== index })
    if (output.dataset.current && output.dataset.current !== keys[index]) {
      status.textContent = [
        buttons[index].textContent,
        card.querySelector('[data-c40-summary]').textContent,
        ...Array.from(card.querySelectorAll('.c40-description,.c40-path'), el => el.innerText.replace(/\s+/g, ' '))
      ].join('. ')
    }
    output.dataset.current = keys[index]
  }
  buttons.forEach((button, index) => {
    button.addEventListener('click', () => select(index))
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
      select(next)
    })
  })
  select(0)
  controls.hidden = false
})()
