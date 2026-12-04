// VKH Hub – small client helpers. Everything else is server-rendered via htmx.
(function () {
  // ── theme ────────────────────────────────────────────────────────────────
  try {
    var t = localStorage.getItem('vkh-theme');
    if (t) document.documentElement.dataset.theme = t;
  } catch (e) {}
  window.toggleTheme = function () {
    var root = document.documentElement;
    var dark = root.dataset.theme ? root.dataset.theme === 'dark'
                                  : matchMedia('(prefers-color-scheme: dark)').matches;
    root.dataset.theme = dark ? 'light' : 'dark';
    try { localStorage.setItem('vkh-theme', root.dataset.theme); } catch (e) {}
  };

  // ── toast ────────────────────────────────────────────────────────────────
  var timer;
  window.showToast = function (msg) {
    var el = document.getElementById('toast');
    if (!el) return;
    el.textContent = msg; el.classList.add('show');
    clearTimeout(timer); timer = setTimeout(function () { el.classList.remove('show'); }, 2200);
  };
  document.addEventListener('toast', function (e) {
    var d = e.detail; showToast(typeof d === 'string' ? d : (d && d.value) || 'Uloženo ✓');
  });
  document.addEventListener('htmx:responseError', function (e) {
    showToast('Chyba: ' + (e.detail.xhr.responseText || e.detail.xhr.status).toString().slice(0, 120));
  });

  // ── clipboard ────────────────────────────────────────────────────────────
  function fallbackCopy(text) {
    var ta = document.createElement('textarea');
    ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
    document.body.appendChild(ta); ta.select();
    try { document.execCommand('copy'); } finally { ta.remove(); }
  }
  window.copyText = function (text, msg) {
    var done = function () { showToast(msg || 'Zkopírováno ✓'); };
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(done, function () { fallbackCopy(text); done(); });
    } else { fallbackCopy(text); done(); }
  };
  window.copyFrom = function (id, msg) {
    var el = document.getElementById(id);
    copyText(el.value !== undefined && el.tagName !== 'PRE' ? el.value : el.textContent, msg);
  };
  // Copy rendered HTML (paste into Gmail keeps formatting) + plain HTML source fallback.
  window.copyRich = function (url) {
    fetch(url).then(function (r) { return r.text(); }).then(function (html) {
      if (window.ClipboardItem && navigator.clipboard && window.isSecureContext) {
        var item = new ClipboardItem({
          'text/html': new Blob([html], { type: 'text/html' }),
          'text/plain': new Blob([html], { type: 'text/plain' })
        });
        navigator.clipboard.write([item]).then(function () { showToast('Newsletter zkopírován – vložte do e-mailu ✓'); },
                                               function () { copyText(html, 'HTML zkopírováno ✓'); });
      } else { copyText(html, 'HTML zkopírováno ✓'); }
    });
  };
  window.copyUrl = function (url, msg) {
    fetch(url).then(function (r) { return r.text(); }).then(function (t) { copyText(t, msg); });
  };

  // ── keep open editors open across list re-renders ───────────────────────
  var openIds = [], focusInfo = null;
  document.addEventListener('htmx:beforeSwap', function (e) {
    var tgt = e.detail.target;
    if (!tgt || tgt.id !== 'event-list') return;
    openIds = Array.prototype.map.call(tgt.querySelectorAll('details.ev[open]'), function (d) { return d.id; });
    var a = document.activeElement, det = a && a.closest && a.closest('details.ev');
    focusInfo = (det && a.name) ? { det: det.id, name: a.name, s: a.selectionStart, e: a.selectionEnd } : null;
  });
  document.addEventListener('htmx:afterSwap', function (e) {
    var tgt = e.detail.target;
    if (!tgt || tgt.id !== 'event-list') return;
    openIds.forEach(function (id) { var d = document.getElementById(id); if (d) d.open = true; });
    if (focusInfo) {
      var det = document.getElementById(focusInfo.det);
      var el = det && det.querySelector('[name="' + focusInfo.name + '"]');
      if (el) { el.focus(); try { el.setSelectionRange(focusInfo.s, focusInfo.e); } catch (x) {} }
      focusInfo = null;
    }
    var focus = tgt.querySelector('[data-open-now]');
    if (focus) { focus.open = true; focus.scrollIntoView({ block: 'center', behavior: 'smooth' }); }
  });

  // ── newsletter preview ───────────────────────────────────────────────────
  function fit(frame) {
    try { frame.style.height = (frame.contentDocument.documentElement.scrollHeight + 20) + 'px'; } catch (e) {}
  }
  document.addEventListener('previewChanged', function () {
    var f = document.getElementById('preview-frame');
    if (f) f.src = f.dataset.src + '?_=' + Date.now();
  });
  document.addEventListener('DOMContentLoaded', function () {
    var f = document.getElementById('preview-frame');
    if (f) f.addEventListener('load', function () { fit(f); });
  });

  // Unsaved-change guard: htmx saves on change/after typing; warn if a request is in flight.
  var inflight = 0;
  document.addEventListener('htmx:beforeRequest', function () { inflight++; });
  document.addEventListener('htmx:afterRequest', function () { inflight = Math.max(0, inflight - 1); });
  window.addEventListener('beforeunload', function (e) { if (inflight > 0) { e.preventDefault(); e.returnValue = ''; } });
})();
