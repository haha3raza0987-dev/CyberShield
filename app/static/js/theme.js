// Переключатель светлой / тёмной темы. Выбор хранится в localStorage («theme»).
// Саму тему применяет маленький скрипт в <head> (base.html), чтобы страница не мигала.
(function () {
    var root = document.documentElement;
    var btn = document.getElementById('theme-btn');
    if (!btn) return;

    function current() { return root.getAttribute('data-theme') === 'light' ? 'light' : 'dark'; }
    function apply(theme) {
        root.setAttribute('data-theme', theme);
        var m = document.querySelector('meta[name="theme-color"]');
        if (m) m.setAttribute('content', theme === 'light' ? '#f2f4fa' : '#07060f');
        btn.setAttribute('aria-pressed', theme === 'light' ? 'true' : 'false');
    }
    apply(current());

    btn.addEventListener('click', function () {
        var next = current() === 'light' ? 'dark' : 'light';
        root.classList.add('theme-anim');
        apply(next);
        try { localStorage.setItem('theme', next); } catch (e) { }
        setTimeout(function () { root.classList.remove('theme-anim'); }, 400);
    });
})();
