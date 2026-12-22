/* G&R Appliance Repair demo. Client-side only: no network calls, nothing stored or sent. */
(function () {
  'use strict';
  function $(id) { return document.getElementById(id); }

  var reqForm = $('request-form');
  if (reqForm) {
    reqForm.addEventListener('submit', function (e) {
      e.preventDefault();
      var name = $('req-name').value.trim();
      var phone = $('req-phone').value.trim();
      if (!name || !phone) { $('request-error').hidden = false; return; }
      $('request-error').hidden = true;
      $('request-summary').textContent = 'Thanks, ' + name + '. Your ' + $('req-appliance').value.toLowerCase() + ' request is in.';
      reqForm.hidden = true;
      var c = $('request-confirm'); c.hidden = false; c.focus();
    });
    $('request-reset').addEventListener('click', function () {
      reqForm.reset();
      $('request-confirm').hidden = true;
      reqForm.hidden = false;
      $('req-name').focus();
    });
  }

  var bookForm = $('book-form');
  if (bookForm) {
    var labels = bookForm.querySelectorAll('#day-options .pickopt span');
    var chosen = {};
    var base = new Date();
    for (var i = 0; i < labels.length; i++) {
      var d = new Date(base.getFullYear(), base.getMonth(), base.getDate() + i + 1);
      labels[i].textContent = d.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' });
      labels[i].parentNode.querySelector('input').setAttribute('data-label', d.toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric' }));
    }
    function refresh() {
      var day = bookForm.querySelector('input[name=day]:checked');
      var win = bookForm.querySelector('input[name=window]:checked');
      chosen.day = day ? day.getAttribute('data-label') : '';
      chosen.win = win ? win.value : '';
      $('book-submit').disabled = !(chosen.day && chosen.win);
    }
    bookForm.addEventListener('change', refresh);
    bookForm.addEventListener('submit', function (e) {
      e.preventDefault();
      refresh();
      if ($('book-submit').disabled) { return; }
      $('book-summary').textContent = chosen.day + ', ' + chosen.win.toLowerCase() + ' window.';
      bookForm.hidden = true;
      var c = $('book-confirm'); c.hidden = false; c.focus();
    });
    $('book-reset').addEventListener('click', function () {
      bookForm.reset(); refresh();
      $('book-confirm').hidden = true;
      bookForm.hidden = false;
    });
    refresh();
  }
})();
