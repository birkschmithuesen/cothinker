/* CoThinker — InScribe production: the script view's edit forms (issue #87)
 * Copyright (C) 2026 the CoThinker contributors
 * AGPL-3.0, see LICENSE.
 *
 * Authored here, not extracted. One delegated submit handler (the tab is replaced
 * whenever its content changes): posts the scene text of one language to `chat/edit`. */
(function () {
  document.addEventListener('submit', function (ev) {
    var form = ev.target.closest ? ev.target.closest('form.tb-edit-form') : null;
    if (!form) { return; }
    ev.preventDefault();
    var panel = form.closest('details.tb-edit');
    var note = form.querySelector('.tb-edit-note');
    function say(text) { note.textContent = text; note.hidden = false; }
    fetch('chat/edit', {
      method: 'POST', cache: 'no-store',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        scene: parseInt(form.getAttribute('data-scene'), 10),
        language: form.getAttribute('data-language'),
        text: form.querySelector('textarea').value
      })
    }).then(function (r) {
      // "saved" only when the piece answered that it stored the text
      return r.ok ? r.json().then(function (d) { return d && d.stored === true; },
                                  function () { return false; }) : false;
    }).then(function (stored) {
      say(panel.getAttribute(stored ? 'data-saved' : 'data-error'));
    }).catch(function () { say(panel.getAttribute('data-error')); });
  });
})();
