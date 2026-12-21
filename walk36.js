// SPDX-License-Identifier: AGPL-3.0-only
// Enhance the two recorded comparisons in place. Without scripts both remain visible.
(() => {
  const controls = document.querySelector('[data-c36-controls]')
  const output = document.getElementById('c36-output')
  const status = document.getElementById('c36-announcement')
  if (!controls || !output || !status) return
  const buttons = Array.from(controls.querySelectorAll('[data-c36-view]'))
  const cards = Array.from(output.querySelectorAll('[data-c36-result]'))
  const keys = ['aliases', 'near']
  if (buttons.length !== keys.length || cards.length !== keys.length ||
      keys.some((key, i) => buttons[i].dataset.c36View !== key || cards[i].dataset.c36Result !== key)) return

  function select(index) {
    const previous = output.dataset.current
    const card = cards[index]
    buttons.forEach((button, i) => button.setAttribute('aria-pressed', String(i === index)))
    cards.forEach((item, i) => { item.hidden = i !== index })
    output.dataset.current = keys[index]
    if (previous && previous !== keys[index]) {
      status.textContent = [
        card.querySelector('.c36-tag').textContent,
        card.querySelector('[data-c36-summary]').textContent,
        ...Array.from(card.querySelectorAll('.c36-route'), row => [
          row.querySelector('strong').textContent,
          row.dataset.queries + ' queries',
          ...Array.from(row.querySelectorAll('.c36-measure'), node =>
            node.querySelector('span').textContent + ' ' + node.querySelector('b').textContent)
        ].join(', '))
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
