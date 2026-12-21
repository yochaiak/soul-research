// SPDX-License-Identifier: AGPL-3.0-only
// Switch among examples already in the page. Without scripts all three remain visible.
(() => {
  const controls = document.querySelector('[data-c34-controls]')
  const output = document.getElementById('c34-output')
  const status = document.getElementById('c34-announcement')
  if (!controls || !output || !status) return
  const buttons = Array.from(controls.querySelectorAll('[data-c34-view]'))
  const cards = Array.from(output.querySelectorAll('[data-c34-result]'))
  const keys = ['win', 'tie', 'loss']
  if (buttons.length !== keys.length || cards.length !== keys.length ||
      keys.some((key, i) => buttons[i].dataset.c34View !== key || cards[i].dataset.c34Result !== key)) return

  function select(index) {
    const previous = output.dataset.current
    buttons.forEach((button, i) => button.setAttribute('aria-pressed', String(i === index)))
    cards.forEach((card, i) => { card.hidden = i !== index })
    output.dataset.current = keys[index]
    if (previous && previous !== keys[index]) {
      const card = cards[index]
      status.textContent = [
        card.querySelector('.c34-tag').textContent,
        card.querySelector('[data-c34-summary]').textContent,
        ...Array.from(card.querySelectorAll('.c34-bar'), row =>
          row.querySelector('span').textContent + ' ' + row.querySelector('strong').textContent)
      ].join('. ')
    }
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
