// Smart Attendance - جامعة الحضارة
// 1) Inject CSRF token (from <meta name="csrf-token">) into every POST form.
// 2) Live countdown for elements with class "countdown" and data-expires.
(function () {
  function injectCsrf() {
    var meta = document.querySelector('meta[name="csrf-token"]');
    if (!meta) return;
    var token = meta.getAttribute('content');
    document.querySelectorAll('form').forEach(function (form) {
      if ((form.method || 'get').toLowerCase() === 'post' &&
          !form.querySelector('input[name="csrf_token"]')) {
        var input = document.createElement('input');
        input.type = 'hidden';
        input.name = 'csrf_token';
        input.value = token;
        form.appendChild(input);
      }
    });
  }

  function tickCountdown() {
    document.querySelectorAll('.countdown').forEach(function (el) {
      var exp = el.getAttribute('data-expires');
      if (!exp) return;
      var ms = new Date(exp) - new Date();
      if (ms <= 0) {
        el.textContent = 'انتهت الجلسة ⏰';
        el.style.color = '#c0392b';
        return;
      }
      var s = Math.floor(ms / 1000);
      var m = Math.floor(s / 60); s = s % 60;
      el.textContent = '⏳ متبقي ' + m + ':' + String(s).padStart(2, '0');
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    injectCsrf();
    tickCountdown();
    setInterval(tickCountdown, 1000);
  });
})();
