// SPDX-License-Identifier: AGPL-3.0-only
// Only switch between recorded pairs. Keep all pairs readable without scripts.
(() => {
  const controls = document.querySelector('[data-c35-controls]')
  const output = document.getElementById('c35-output')
  const status = document.getElementById('c35-announcement')
  if (!controls || !output || !status) return
  const buttons = Array.from(controls.querySelectorAll('[data-c35-view]'))
  const cards = Array.from(output.querySelectorAll('[data-c35-result]'))
  const keys = ['first', 'second', 'third']
  if (buttons.length !== keys.length || cards.length !== keys.length ||
      keys.some((key, i) => buttons[i].dataset.c35View !== key || cards[i].dataset.c35Result !== key)) return

  function select(index) {
    const previous = output.dataset.current
    buttons.forEach((button, i) => button.setAttribute('aria-pressed', String(i === index)))
    cards.forEach((card, i) => { card.hidden = i !== index })
    output.dataset.current = keys[index]
    if (previous && previous !== keys[index]) {
      const card = cards[index]
      status.textContent = [
        card.querySelector('.c35-tag').textContent,
        card.querySelector('[data-c35-summary]').textContent,
        ...Array.from(card.querySelectorAll('.c35-bar'), row =>
          [row.querySelector('span'), row.querySelector('strong'), row.querySelector('small')]
            .map(part => part.textContent).join(' '))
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
