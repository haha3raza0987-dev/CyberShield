// Главная страница: быстрая проверка и анимированные счётчики

function qc(e) {
    e.preventDefault();
    var v = document.getElementById('lp-q').value.trim();
    location.href = v ? '/check?t=' + encodeURIComponent(v.slice(0, 3000)) : '/check';
    return false;
}
// Плавно «накручивает» число в элементе id от 0 до to
function cnt(id, to) {
    var el = document.getElementById(id), s = null, d = 900;
    function st(t) {
        if (!s) {
            s = t;
        }
        var p = Math.min((t - s) / d, 1);
        el.textContent = Math.round(to * p);
        if (p < 1) {
            requestAnimationFrame(st);
        }
    }
    requestAnimationFrame(st);
}
fetch('/api/public').then(function (r) {
    return r.json();
}).then(function (d) {
    cnt('lp-a', d.total || 0);
    cnt('lp-b', d.danger || 0);
    cnt('lp-c', d.reports || 0);
}).catch(function () { });
