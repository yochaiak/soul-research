// SPDX-License-Identifier: AGPL-3.0-only
// Enhance the three recorded selections in place. Without scripts all remain visible.
(() => {
  const controls = document.querySelector('[data-c38-controls]')
  const output = document.getElementById('c38-output')
  const status = document.getElementById('c38-announcement')
  if (!controls || !output || !status) return
  const buttons = Array.from(controls.querySelectorAll('[data-c38-view]'))
  const cards = Array.from(output.querySelectorAll('[data-c38-result]'))
  const keys = ['p', 'r', 't']
  if (buttons.length !== keys.length || cards.length !== keys.length ||
      keys.some((key, i) => buttons[i].dataset.c38View !== key || cards[i].dataset.c38Result !== key)) return

  function select(index) {
    const card = cards[index]
    buttons.forEach((button, i) => button.setAttribute('aria-pressed', String(i === index)))
    cards.forEach((item, i) => { item.hidden = i !== index })
    if (output.dataset.current && output.dataset.current !== keys[index]) {
      status.textContent = [
        buttons[index].textContent,
        card.querySelector('[data-c38-summary]').textContent,
        card.querySelector('.c38-spec').textContent,
        card.querySelector('.c38-description').textContent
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

// Replay the recorded contradiction and rewind the display. The earlier copy stays visible.
;(() => {
  const button = document.getElementById('c38-toggle')
  const holder = document.getElementById('c38-states')
  if (!holder || !button) return
  const before = holder.querySelector('[data-c38-state="before"]')
  const after = holder.querySelector('[data-c38-state="after"]')
  if (!before || !after) return
  const initial = button.textContent
  function show(conflict) {
    before.hidden = conflict
    after.hidden = !conflict
    button.textContent = conflict ? 'Restore R · earlier view' : initial
    holder.dataset.current = conflict ? 'after' : 'before'
  }
  button.addEventListener('click', () => show(!before.hidden))
  show(false)
  button.hidden = false
})()
