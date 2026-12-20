// Offline display of the four stored requests. A displayed quote must match
// the exact UTF-16 slice of its own current attachment and form-feed section.
(() => {
  'use strict';
  const records = window.docRecords;
  const parent = document.querySelector('.rr');
  if (!parent) return;
  const field = id => parent.querySelector('#rr-' + id);
  const choices = [...parent.querySelectorAll('button[data-case]')];
  const modes = [...parent.querySelectorAll('button[data-mode]')];
  const node = (tag, body, cls) => {
    const x = document.createElement(tag);
    if (body != null) x.textContent = body;
    if (cls) x.className = cls;
    return x;
  };
  const bilingual = (tag, body, lang) => {
    const el = node(tag, body);
    el.lang = lang;
    el.dir = lang === 'he' ? 'rtl' : 'ltr';
    return el;
  };
  const valid = turn => turn && typeof turn.question === 'string' &&
    Array.isArray(turn.documents) && ['current', 'old'].every(mode => {
      const record = turn[mode];
      return record && Number.isFinite(record.ms) && Number.isInteger(record.calls) &&
        Array.isArray(record.quotes) && record.quotes.length > 0 &&
        record.quotes.every(q => {
          const doc = turn.documents[q.attachment];
          if (!doc || doc.name !== q.name || !q.text || !Number.isInteger(q.section) ||
              !Number.isInteger(q.start) || q.start < 0) return false;
          const section = doc.text.split('\f')[q.section];
          return section != null && section.slice(q.start, q.start + q.text.length) === q.text;
        });
    });
  if (!Array.isArray(records) || records.length !== choices.length ||
      !choices.every(btn => valid(records.find(t => t.id === btn.dataset.case)))) {
    field('fallback').firstChild.textContent = 'The saved passages could not be verified. Inspect the ';
    field('fallback').lastChild.textContent = ' directly.';
    return;
  }

  let chosen = choices[0].dataset.case;
  let mode = 'current';
  function draw(){
    const turn = records.find(t => t.id === chosen);
    const language = turn.id === 'h01' ? 'he' : 'en';
    const passages = turn[mode].quotes;
    const direct = mode === 'current';
    const selected = records.indexOf(turn) + 1;
    choices.forEach(btn => btn.setAttribute('aria-pressed', String(btn.dataset.case === chosen)));
    modes.forEach(btn => btn.setAttribute('aria-pressed', String(btn.dataset.mode === mode)));
    field('request-label').textContent = 'Question 0' + selected + ' / ' + (language === 'he' ? 'Hebrew' : 'English');
    const prompt = field('request');
    prompt.lang = language;
    prompt.dir = language === 'he' ? 'rtl' : 'ltr';
    prompt.textContent = turn.question;

    for (const arm of ['old','current']) {
      const {ms, calls} = turn[arm];
      field(arm+'-time').textContent = ms < 1000 ? ms.toFixed(3)+' ms' : (ms/1000).toFixed(3)+' s';
      field(arm+'-calls').textContent = calls + ' model calls';
    }
    field('documents').dataset.view = mode;
    const unit = direct ? 'line' : 'section';
    field('legend').textContent = passages.length + ' cited ' + unit + (passages.length === 1 ? '' : 's');
    field('remark').textContent = direct ?
      (passages.length === 2 ? 'One request asked for two fields. The recorded lookup cited one exact line in each file.' :
      'The lookup cited only the requested line. The surrounding text stays visible here for context.') :
      (language === 'he' ? 'The model quoted the correct value. It also cited an unrelated title and used one unmatched reference marker.' :
      'The model quoted the requested value correctly. Its source reference covered a wider section.');

    const leaves = document.createDocumentFragment();
    turn.documents.forEach((doc, index) => {
      const sheet = node('div',null,'rr-sheet');
      const label = node('div',null,'rr-sheet-head');
      label.append(bilingual('bdi',doc.name,language), node('span','File 0' + (index+1)));
      sheet.append(label);
      doc.text.split('\f').forEach((text, section) => {
        const part = node('div',null,'rr-part');
        part.append(node('p','Section ' + section));
        const source = bilingual('pre',null,language);
        let last = 0;
        const quotes = passages.filter(q => q.attachment === index && q.section === section)
          .sort((a,b) => a.start - b.start);
        for (const q of quotes) {
          const mark = node('mark',q.text);
          mark.dataset.start = String(q.start);
          mark.dataset.section = String(section);
          mark.dataset.attachment = String(index);
          source.append(text.slice(last,q.start),mark);
          last = q.start + q.text.length;
        }
        source.append(text.slice(last));
        if (source.textContent !== text) throw Error('The displayed source differs from its record.');
        part.append(source);
        sheet.append(part);
      });
      leaves.append(sheet);
    });
    field('pages').replaceChildren(leaves);
    field('spans').replaceChildren(...passages.map(q => {
      const item = node('li');
      item.append(bilingual('bdi',q.name,language), ' · Section ' + q.section + ' · ',
        node('code','[' + q.start + ', ' + (q.start + q.text.length) + ')'));
      return item;
    }));
    field('announcement').textContent = 'Question '+selected+'. '+
      (direct?'Exact lookup. ':'Local model. ') + field('legend').textContent + '. ' +
      field(mode+'-time').textContent + '. ' + field(mode+'-calls').textContent + '.';
  }
  choices.forEach(btn => btn.addEventListener('click',() => {
    if (chosen !== btn.dataset.case) { chosen = btn.dataset.case; draw(); }
  }));
  modes.forEach(btn => btn.addEventListener('click',() => {
    if (mode !== btn.dataset.mode) { mode = btn.dataset.mode; draw(); }
  }));
  draw();
  field('fallback').hidden = true;
  field('reader').hidden = false;
})();
