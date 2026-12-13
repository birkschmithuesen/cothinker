/* CoThinker — InScribe production: the script view's edit forms (issue #87)
 * Copyright (C) 2026 the CoThinker contributors
 * AGPL-3.0, see LICENSE.
 *
 * Authored here, not extracted. One delegated submit handler (the tab is replaced
 * whenever its content changes): posts the scene text of one language to `chat/edit`. */
(function () {
  function send(form, body, doneKey) {
    var panel = form.closest('details.tb-edit');
    var note = form.querySelector('.tb-edit-note');
    function say(text) { note.textContent = text; note.hidden = false; }
    body.scene = parseInt(form.getAttribute('data-scene'), 10);
    body.language = form.getAttribute('data-language');
    fetch('chat/edit', {
      method: 'POST', cache: 'no-store',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body)
    }).then(function (r) {
      // "saved" only when the piece answered that it stored the text; a conflict note
      // (a text run is busy) is shown as the piece worded it
      return r.json().then(function (d) { return r.ok ? d && d.stored === true : (d && d.note) || false; },
                           function () { return false; });
    }).then(function (result) {
      say(result === true ? panel.getAttribute(doneKey)
          : (typeof result === 'string' ? result : panel.getAttribute('data-error')));
    }).catch(function () { say(panel.getAttribute('data-error')); });
  }
  document.addEventListener('submit', function (ev) {
    var form = ev.target.closest ? ev.target.closest('form.tb-edit-form') : null;
    if (!form) { return; }
    ev.preventDefault();
    send(form, { text: form.querySelector('textarea').value }, 'data-saved');
  });
  // Finalise: cleans the stored text of this language (no text travels)
  document.addEventListener('click', function (ev) {
    var button = ev.target.closest ? ev.target.closest('button[data-action="finalize"]') : null;
    var form = button ? button.closest('form.tb-edit-form') : null;
    if (!form) { return; }
    send(form, { finalize: true }, 'data-finalised');
  });
})();
